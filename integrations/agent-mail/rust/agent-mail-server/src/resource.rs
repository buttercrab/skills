use crate::error::{AppError, Result};

pub const PROJECTS_URI: &str = "agent-mail://projects";

pub fn parse_inbox_uri(uri: &str) -> Result<Option<(String, String)>> {
    let Some(rest) = uri.strip_prefix("agent-mail://projects/") else {
        return Ok(None);
    };
    let Some((project, query)) = rest.split_once("/inbox?") else {
        return Ok(None);
    };
    let identity = query_param(query, "identity")
        .ok_or_else(|| AppError::BadRequest("inbox resource requires identity query".into()))?;
    Ok(Some((decode_component(project)?, identity)))
}

pub fn parse_message_uri(uri: &str) -> Result<Option<(String, String, String)>> {
    let Some(rest) = uri.strip_prefix("agent-mail://projects/") else {
        return Ok(None);
    };
    let Some((project, rest)) = rest.split_once("/messages/") else {
        return Ok(None);
    };
    let Some((mail_id, query)) = rest.split_once('?') else {
        return Err(AppError::BadRequest(
            "message resource requires identity query".into(),
        ));
    };
    let identity = query_param(query, "identity")
        .ok_or_else(|| AppError::BadRequest("message resource requires identity query".into()))?;
    Ok(Some((
        decode_component(project)?,
        decode_component(mail_id)?,
        identity,
    )))
}

pub fn inbox_uri(project: &str, identity: &str) -> String {
    format!(
        "agent-mail://projects/{}/inbox?identity={}",
        encode_component(project),
        encode_component(identity)
    )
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

fn decode_component(value: &str) -> Result<String> {
    let mut bytes = Vec::new();
    let raw = value.as_bytes();
    let mut i = 0;
    while i < raw.len() {
        if raw[i] == b'%' {
            if i + 2 >= raw.len() {
                return Err(AppError::BadRequest("invalid percent encoding".into()));
            }
            let hex = std::str::from_utf8(&raw[i + 1..i + 3])
                .map_err(|_| AppError::BadRequest("invalid percent encoding".into()))?;
            let byte = u8::from_str_radix(hex, 16)
                .map_err(|_| AppError::BadRequest("invalid percent encoding".into()))?;
            bytes.push(byte);
            i += 3;
        } else {
            bytes.push(raw[i]);
            i += 1;
        }
    }
    String::from_utf8(bytes).map_err(|_| AppError::BadRequest("invalid utf-8".into()))
}
