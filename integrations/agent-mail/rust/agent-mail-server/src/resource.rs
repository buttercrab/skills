use std::{fmt, str::FromStr};

use thiserror::Error;

const PROJECTS: &str = "agent-mail://projects";

#[derive(Clone, Debug, PartialEq, Eq, Hash)]
pub enum Resource {
    Projects,
    Inbox {
        project: String,
        identity: String,
    },
    Message {
        project: String,
        mail_id: String,
        identity: String,
    },
}

#[derive(Debug, Error)]
pub enum ResourceError {
    #[error("not an Agent Mail resource URI")]
    Unknown,
    #[error("inbox resource requires identity query")]
    InboxWithoutIdentity,
    #[error("message resource requires identity query")]
    MessageWithoutIdentity,
    #[error("invalid percent encoding")]
    PercentEncoding,
    #[error("invalid utf-8")]
    Utf8,
}

impl Resource {
    pub fn identity(&self) -> Option<&str> {
        match self {
            Resource::Projects => None,
            Resource::Inbox { identity, .. } | Resource::Message { identity, .. } => Some(identity),
        }
    }
}

impl FromStr for Resource {
    type Err = ResourceError;

    fn from_str(uri: &str) -> Result<Self, Self::Err> {
        if uri == PROJECTS {
            return Ok(Resource::Projects);
        }
        let Some(rest) = uri
            .strip_prefix(PROJECTS)
            .and_then(|rest| rest.strip_prefix('/'))
        else {
            return Err(ResourceError::Unknown);
        };
        if let Some((project, query)) = rest.split_once("/inbox?") {
            let identity =
                query_param(query, "identity").ok_or(ResourceError::InboxWithoutIdentity)?;
            return Ok(Resource::Inbox {
                project: decode_component(project)?,
                identity,
            });
        }
        if let Some((project, rest)) = rest.split_once("/messages/") {
            let (mail_id, query) = rest
                .split_once('?')
                .ok_or(ResourceError::MessageWithoutIdentity)?;
            let identity =
                query_param(query, "identity").ok_or(ResourceError::MessageWithoutIdentity)?;
            return Ok(Resource::Message {
                project: decode_component(project)?,
                mail_id: decode_component(mail_id)?,
                identity,
            });
        }
        Err(ResourceError::Unknown)
    }
}

impl fmt::Display for Resource {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Resource::Projects => f.write_str(PROJECTS),
            Resource::Inbox { project, identity } => write!(
                f,
                "{PROJECTS}/{}/inbox?identity={}",
                encode_component(project),
                encode_component(identity)
            ),
            Resource::Message {
                project,
                mail_id,
                identity,
            } => write!(
                f,
                "{PROJECTS}/{}/messages/{}?identity={}",
                encode_component(project),
                encode_component(mail_id),
                encode_component(identity)
            ),
        }
    }
}

fn query_param(query: &str, name: &str) -> Option<String> {
    query.split('&').find_map(|pair| {
        let (key, value) = pair.split_once('=')?;
        if key == name {
            decode_component(value).ok()
        } else {
            None
        }
    })
}

fn encode_component(value: &str) -> String {
    let mut encoded = String::new();
    for byte in value.bytes() {
        if byte.is_ascii_alphanumeric() || matches!(byte, b'-' | b'.' | b'_' | b'~') {
            encoded.push(char::from(byte));
        } else {
            encoded.push_str(&format!("%{byte:02X}"));
        }
    }
    encoded
}

fn decode_component(value: &str) -> Result<String, ResourceError> {
    let mut bytes = Vec::new();
    let raw = value.as_bytes();
    let mut i = 0;
    while i < raw.len() {
        if raw[i] == b'%' {
            if i + 2 >= raw.len() {
                return Err(ResourceError::PercentEncoding);
            }
            let hex = std::str::from_utf8(&raw[i + 1..i + 3])
                .map_err(|_| ResourceError::PercentEncoding)?;
            let byte = u8::from_str_radix(hex, 16).map_err(|_| ResourceError::PercentEncoding)?;
            bytes.push(byte);
            i += 3;
        } else {
            bytes.push(raw[i]);
            i += 1;
        }
    }
    String::from_utf8(bytes).map_err(|_| ResourceError::Utf8)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn display_round_trips_through_from_str() {
        for resource in [
            Resource::Projects,
            Resource::Inbox {
                project: "mail smoke/ü".into(),
                identity: "agent-1".into(),
            },
            Resource::Message {
                project: "p".into(),
                mail_id: "m?1&x".into(),
                identity: "a b".into(),
            },
        ] {
            assert_eq!(resource.to_string().parse::<Resource>().unwrap(), resource);
        }
    }

    #[test]
    fn rejects_malformed_uris_with_their_reason() {
        for (uri, expected) in [
            ("agent-mail://elsewhere", "not an Agent Mail resource URI"),
            (
                "agent-mail://projects/p/inbox",
                "not an Agent Mail resource URI",
            ),
            (
                "agent-mail://projects/p/inbox?who=a",
                "inbox resource requires identity query",
            ),
            (
                "agent-mail://projects/p/messages/m",
                "message resource requires identity query",
            ),
            (
                "agent-mail://projects/%zz/inbox?identity=a",
                "invalid percent encoding",
            ),
            (
                "agent-mail://projects/%FF/inbox?identity=a",
                "invalid utf-8",
            ),
        ] {
            assert_eq!(
                uri.parse::<Resource>().unwrap_err().to_string(),
                expected,
                "{uri}"
            );
        }
    }
}
