use std::{convert::Infallible, sync::Arc};

use axum::{
    Json, Router,
    body::Bytes,
    extract::State,
    http::{HeaderMap, HeaderValue, StatusCode, header},
    response::{
        IntoResponse, Response,
        sse::{Event, KeepAlive, Sse},
    },
    routing::get,
};
use futures_util::StreamExt;
use serde::Deserialize;
use serde_json::{Value, json};
use tokio::sync::mpsc;
use tokio_stream::wrappers::ReceiverStream;

use crate::{
    app::{AppState, authorize},
    domain::{SendMessage, Session, StartParticipant},
    error::{AppError, Result},
    hub::McpSession,
    id,
    resource::{Resource, ResourceError},
};

const PROTOCOL_VERSION: &str = "2025-11-25";
const SUPPORTED_PROTOCOL_VERSIONS: &[&str] = &["2025-11-25", "2025-06-18", "2025-03-26"];
const MCP_SESSION_ID: &str = "mcp-session-id";
const MCP_PROTOCOL_VERSION: &str = "mcp-protocol-version";

#[derive(Debug, Deserialize)]
struct RpcRequest {
    id: Option<Value>,
    method: String,
    #[serde(default)]
    params: Value,
}

pub fn router() -> Router<Arc<AppState>> {
    Router::new().route("/mcp", get(mcp_get).post(mcp_post).delete(mcp_delete))
}

async fn mcp_get(State(state): State<Arc<AppState>>, headers: HeaderMap) -> Response {
    if let Err(err) = authorize_mcp(&state, &headers) {
        return err.into_response();
    }
    let Some(session_id) = header_text(&headers, MCP_SESSION_ID) else {
        return (StatusCode::BAD_REQUEST, "missing MCP-Session-Id").into_response();
    };
    if !accepts(&headers, "text/event-stream") {
        return (StatusCode::BAD_REQUEST, "missing Accept: text/event-stream").into_response();
    }

    let session = match find_session(&state, &session_id, &headers) {
        Ok(session) => session,
        Err(err) => return err.into_response(),
    };
    let (tx, rx) = mpsc::channel(256);
    session.attach(tx);

    let initial = tokio_stream::once(Ok::<Event, Infallible>(
        Event::default().event("message").data(""),
    ));
    let messages = ReceiverStream::new(rx).map(|message| {
        Ok::<Event, Infallible>(
            Event::default()
                .json_data(message)
                .unwrap_or_else(|_| Event::default().event("message").data("{}")),
        )
    });
    let stream = initial.chain(messages).take_until(state.mcp.closed());

    Sse::new(stream)
        .keep_alive(KeepAlive::default())
        .into_response()
}

async fn mcp_post(State(state): State<Arc<AppState>>, headers: HeaderMap, body: Bytes) -> Response {
    if let Err(err) = authorize_mcp(&state, &headers) {
        return err.into_response();
    }
    let input: Value = match serde_json::from_slice(&body) {
        Ok(value) => value,
        Err(err) => return json_rpc_http(None, rpc_error(None, -32700, &err.to_string())),
    };
    if let Err(err) = validate_rpc_shape(&input) {
        return json_rpc_http(None, rpc_error(None, err.code, &err.message));
    }
    let request: RpcRequest = match serde_json::from_value(input) {
        Ok(value) => value,
        Err(err) => return json_rpc_http(None, rpc_error(None, -32600, &err.to_string())),
    };

    let result = if request.method == "initialize" {
        initialize(&state, &request).map(|(reply, session_id)| Some((reply, Some(session_id))))
    } else {
        let Some(session_id) = header_text(&headers, MCP_SESSION_ID) else {
            return (StatusCode::BAD_REQUEST, "missing MCP-Session-Id").into_response();
        };
        let session = match find_session(&state, &session_id, &headers) {
            Ok(session) => session,
            Err(err) => return err.into_response(),
        };
        handle_rpc(&state, &session, &request)
            .await
            .map(|reply| reply.map(|reply| (reply, None)))
    };
    if request.id.is_none() {
        return StatusCode::ACCEPTED.into_response();
    }
    match result {
        Ok(Some((reply, new_session_id))) => {
            let mut response = json_rpc_http(request.id, reply);
            if let Some(id) = new_session_id {
                response
                    .headers_mut()
                    .insert(MCP_SESSION_ID, HeaderValue::from_str(&id).unwrap());
            }
            response
        }
        Ok(None) => json_rpc_http(request.id.clone(), rpc_result(request.id, json!({}))),
        Err(err) => json_rpc_http(request.id.clone(), rpc_app_error(request.id, err)),
    }
}

async fn mcp_delete(State(state): State<Arc<AppState>>, headers: HeaderMap) -> Response {
    if let Err(err) = authorize_mcp(&state, &headers) {
        return err.into_response();
    }
    let Some(session_id) = header_text(&headers, MCP_SESSION_ID) else {
        return (StatusCode::BAD_REQUEST, "missing MCP-Session-Id").into_response();
    };
    if state.mcp.close(&session_id) {
        StatusCode::NO_CONTENT.into_response()
    } else {
        (StatusCode::NOT_FOUND, "unknown MCP session").into_response()
    }
}

enum SessionError {
    Unknown,
    Rejected(AppError),
}

impl IntoResponse for SessionError {
    fn into_response(self) -> Response {
        match self {
            SessionError::Unknown => (StatusCode::NOT_FOUND, "unknown MCP session").into_response(),
            SessionError::Rejected(err) => err.into_response(),
        }
    }
}

fn find_session(
    state: &AppState,
    session_id: &str,
    headers: &HeaderMap,
) -> std::result::Result<Arc<McpSession>, SessionError> {
    let session = state.mcp.get(session_id).ok_or(SessionError::Unknown)?;
    validate_session_protocol(&session.protocol_version, headers)
        .map_err(SessionError::Rejected)?;
    Ok(session)
}

fn initialize(state: &AppState, request: &RpcRequest) -> Result<(Value, String)> {
    let protocol_version = requested_protocol_version(&request.params);
    let id = id::session_id().map_err(|err| AppError::BadRequest(err.to_string()))?;
    state.mcp.open(id.clone(), protocol_version.clone())?;
    Ok((
        rpc_result(
            request.id.clone(),
            json!({
                "protocolVersion": protocol_version,
                "capabilities": {
                    "tools": {},
                    "resources": { "subscribe": true, "listChanged": true }
                },
                "serverInfo": {
                    "name": "agent-mail",
                    "title": "Agent Mail",
                    "version": env!("CARGO_PKG_VERSION")
                },
                "instructions": "Use tools only for mutations. Read inboxes and messages through MCP resources; resource reads do not mark mail read."
            }),
        ),
        id,
    ))
}

async fn handle_rpc(
    state: &AppState,
    session: &McpSession,
    request: &RpcRequest,
) -> Result<Option<Value>> {
    if !matches!(
        request.method.as_str(),
        "notifications/initialized" | "ping"
    ) {
        require_initialized(session)?;
    }
    match request.method.as_str() {
        "notifications/initialized" => {
            session.mark_initialized();
            Ok(None)
        }
        "ping" => Ok(Some(rpc_result(request.id.clone(), json!({})))),
        "tools/list" => Ok(Some(rpc_result(
            request.id.clone(),
            json!({ "tools": tool_list() }),
        ))),
        "tools/call" => {
            let name = required_string(&request.params, "name")?;
            let args = request
                .params
                .get("arguments")
                .cloned()
                .unwrap_or_else(|| json!({}));
            let output = call_tool(state, session, &name, args).await?;
            Ok(Some(rpc_result(
                request.id.clone(),
                json!({
                    "content": [{
                        "type": "text",
                        "text": serde_json::to_string_pretty(&output).unwrap()
                    }]
                }),
            )))
        }
        "resources/list" => Ok(Some(rpc_result(
            request.id.clone(),
            resource_list(state, session).await?,
        ))),
        "resources/templates/list" => Ok(Some(rpc_result(
            request.id.clone(),
            json!({ "resourceTemplates": resource_templates() }),
        ))),
        "resources/read" => {
            let uri = required_string(&request.params, "uri")?;
            let output = read_resource(state, session, &uri).await?;
            Ok(Some(rpc_result(request.id.clone(), output)))
        }
        "resources/subscribe" => {
            let uri = required_string(&request.params, "uri")?;
            let resource = parse_resource(&uri, || {
                AppError::BadRequest(format!("resource is not subscribable: {uri}"))
            })?;
            require_resource_identity(session, &resource)?;
            state.mcp.subscribe(session, resource, uri)?;
            Ok(Some(rpc_result(request.id.clone(), json!({}))))
        }
        "resources/unsubscribe" => {
            let uri = required_string(&request.params, "uri")?;
            if let Ok(resource) = uri.parse() {
                state.mcp.unsubscribe(session, &resource);
            }
            Ok(Some(rpc_result(request.id.clone(), json!({}))))
        }
        _ => Ok(Some(rpc_error(
            request.id.clone(),
            -32601,
            &format!("method not found: {}", request.method),
        ))),
    }
}

fn require_initialized(session: &McpSession) -> Result<()> {
    if session.is_initialized() {
        Ok(())
    } else {
        Err(AppError::BadRequest(
            "send notifications/initialized before using MCP tools or resources".into(),
        ))
    }
}

async fn call_tool(
    state: &AppState,
    session: &McpSession,
    name: &str,
    args: Value,
) -> Result<Value> {
    match name {
        "agent_mail_start" => {
            let role = required_string(&args, "role")?.trim().to_string();
            let started = session
                .start(state.store.start(StartParticipant {
                    identity: None,
                    role: role.clone(),
                }))
                .await?;
            if started.role != role {
                return Err(AppError::Conflict(format!(
                    "MCP session already started as role {:?}",
                    started.role
                )));
            }
            Ok(serde_json::to_value(started).unwrap())
        }
        "agent_mail_project_add" => {
            let alias = required_string(&args, "alias")?;
            let root = optional_string(&args, "root").unwrap_or_default();
            let project = state.store.add_project(&alias, &root).await?;
            state.mcp.projects_changed();
            Ok(serde_json::to_value(project).unwrap())
        }
        "agent_mail_send" => {
            let identity = session_participant(session)?.identity.clone();
            let project = required_string(&args, "project")?;
            let to = required_string(&args, "to")?;
            let subject = required_string(&args, "subject")?;
            let body = required_string(&args, "body")?;
            let message = state
                .store
                .send(SendMessage {
                    sender_identity: identity,
                    project,
                    to_kind: String::new(),
                    to,
                    subject,
                    body,
                    idempotency_key: String::new(),
                })
                .await?;
            state.mcp.mail_sent(&message.project);
            Ok(serde_json::to_value(message).unwrap())
        }
        "agent_mail_mark_read" => {
            let identity = &session_participant(session)?.identity;
            let project = required_string(&args, "project")?;
            let mail_id = required_string(&args, "mail_id")?;
            state.store.mark_read(&project, &mail_id, identity).await?;
            state.mcp.mail_read(&project, identity, &mail_id);
            Ok(json!({ "marked_read": mail_id }))
        }
        _ => Err(AppError::BadRequest(format!("unknown tool: {name}"))),
    }
}

async fn resource_list(state: &AppState, session: &McpSession) -> Result<Value> {
    let mut resources = vec![json!({
        "uri": Resource::Projects.to_string(),
        "name": "projects",
        "title": "Agent Mail Projects",
        "mimeType": "application/json"
    })];
    if let Some(participant) = session.participant() {
        for project in state.store.projects().await? {
            resources.push(json!({
                "uri": Resource::Inbox {
                    project: project.alias.clone(),
                    identity: participant.identity.clone(),
                }
                .to_string(),
                "name": format!("{} inbox", project.alias),
                "title": format!("{} inbox", project.alias),
                "mimeType": "application/json"
            }));
        }
    }
    Ok(json!({ "resources": resources }))
}

async fn read_resource(state: &AppState, session: &McpSession, uri: &str) -> Result<Value> {
    let resource = parse_resource(uri, || {
        AppError::NotFound(format!("unknown resource URI {uri:?}"))
    })?;
    require_resource_identity(session, &resource)?;
    let value = match resource {
        Resource::Projects => json!({ "projects": state.store.projects().await? }),
        Resource::Inbox { project, identity } => {
            serde_json::to_value(state.store.inbox(&project, &identity).await?).unwrap()
        }
        Resource::Message {
            project,
            mail_id,
            identity,
        } => {
            serde_json::to_value(state.store.message(&project, &mail_id, &identity).await?).unwrap()
        }
    };
    Ok(json!({
        "contents": [{
            "uri": uri,
            "mimeType": "application/json",
            "text": serde_json::to_string_pretty(&value).unwrap()
        }]
    }))
}

fn tool_list() -> Value {
    json!([
        {
            "name": "agent_mail_start",
            "description": "Start this MCP session as an Agent Mail participant with the given role. The generated identity is bound to this MCP session.",
            "inputSchema": {
                "type": "object",
                "properties": { "role": { "type": "string" } },
                "required": ["role"],
                "additionalProperties": false
            }
        },
        {
            "name": "agent_mail_project_add",
            "description": "Create or update an Agent Mail project namespace. Re-adding the same alias updates root metadata.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "alias": { "type": "string" },
                    "root": { "type": "string" }
                },
                "required": ["alias"],
                "additionalProperties": false
            }
        },
        {
            "name": "agent_mail_send",
            "description": "Send mail from this MCP session identity. Recipient is inferred as identity, role, or all-agents broadcast.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "project": { "type": "string" },
                    "to": { "type": "string" },
                    "subject": { "type": "string" },
                    "body": { "type": "string" }
                },
                "required": ["project", "to", "subject", "body"],
                "additionalProperties": false
            }
        },
        {
            "name": "agent_mail_mark_read",
            "description": "Mark delivered mail read for this MCP session identity.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "project": { "type": "string" },
                    "mail_id": { "type": "string" }
                },
                "required": ["project", "mail_id"],
                "additionalProperties": false
            }
        }
    ])
}

fn resource_templates() -> Value {
    json!([
        {
            "uriTemplate": "agent-mail://projects/{alias}/inbox?identity={identity}",
            "name": "project-inbox",
            "title": "Agent Mail project inbox",
            "description": "Unread Agent Mail for an identity in a project.",
            "mimeType": "application/json"
        },
        {
            "uriTemplate": "agent-mail://projects/{alias}/messages/{mail_id}?identity={identity}",
            "name": "project-message",
            "title": "Agent Mail message",
            "description": "Full Agent Mail message body for delivered mail.",
            "mimeType": "application/json"
        }
    ])
}

fn session_participant(session: &McpSession) -> Result<&Session> {
    session.participant().ok_or_else(|| {
        AppError::BadRequest("call agent_mail_start before using session-scoped tools".into())
    })
}

fn parse_resource(uri: &str, unknown: impl FnOnce() -> AppError) -> Result<Resource> {
    uri.parse().map_err(|err| match err {
        ResourceError::Unknown => unknown(),
        err => AppError::BadRequest(err.to_string()),
    })
}

fn require_resource_identity(session: &McpSession, resource: &Resource) -> Result<()> {
    let Some(requested_identity) = resource.identity() else {
        return Ok(());
    };
    if session_participant(session)?.identity == requested_identity {
        Ok(())
    } else {
        Err(AppError::Forbidden)
    }
}

fn required_string(params: &Value, name: &str) -> Result<String> {
    params
        .get(name)
        .and_then(Value::as_str)
        .map(str::to_string)
        .ok_or_else(|| AppError::BadRequest(format!("missing string parameter {name:?}")))
}

fn optional_string(params: &Value, name: &str) -> Option<String> {
    params.get(name).and_then(Value::as_str).map(str::to_string)
}

fn rpc_result(id: Option<Value>, result: Value) -> Value {
    json!({ "jsonrpc": "2.0", "id": id, "result": result })
}

fn rpc_error(id: Option<Value>, code: i64, message: &str) -> Value {
    json!({ "jsonrpc": "2.0", "id": id, "error": { "code": code, "message": message } })
}

fn rpc_app_error(id: Option<Value>, err: AppError) -> Value {
    let (_, message) = err.render();
    rpc_error(id, -32000, &message)
}

fn json_rpc_http(_id: Option<Value>, body: Value) -> Response {
    (StatusCode::OK, Json(body)).into_response()
}

fn header_text(headers: &HeaderMap, name: &str) -> Option<String> {
    headers
        .get(name)
        .and_then(|value| value.to_str().ok())
        .map(str::to_string)
}

fn accepts(headers: &HeaderMap, expected: &str) -> bool {
    headers
        .get(header::ACCEPT)
        .and_then(|value| value.to_str().ok())
        .is_some_and(|value| {
            value
                .split(',')
                .any(|part| part.trim().starts_with(expected))
        })
}

fn authorize_mcp(state: &AppState, headers: &HeaderMap) -> Result<()> {
    validate_origin(headers)?;
    authorize(state, headers)
}

fn validate_origin(headers: &HeaderMap) -> Result<()> {
    let Some(origin) = headers
        .get(header::ORIGIN)
        .and_then(|value| value.to_str().ok())
    else {
        return Ok(());
    };
    if origin == "https://agent-mail.cc"
        || origin == "http://127.0.0.1"
        || origin == "http://localhost"
        || origin.starts_with("http://127.0.0.1:")
        || origin.starts_with("http://localhost:")
    {
        Ok(())
    } else {
        Err(AppError::Forbidden)
    }
}

struct RpcShapeError {
    code: i64,
    message: String,
}

fn validate_rpc_shape(input: &Value) -> std::result::Result<(), RpcShapeError> {
    let Some(object) = input.as_object() else {
        return Err(RpcShapeError {
            code: -32600,
            message: "JSON-RPC request must be an object".into(),
        });
    };
    if object.get("jsonrpc").and_then(Value::as_str) != Some("2.0") {
        return Err(RpcShapeError {
            code: -32600,
            message: "JSON-RPC request must include jsonrpc \"2.0\"".into(),
        });
    }
    if object.get("method").and_then(Value::as_str).is_none() {
        return Err(RpcShapeError {
            code: -32600,
            message: "JSON-RPC request must include a string method".into(),
        });
    }
    if let Some(id) = object.get("id")
        && !(id.is_string() || id.is_number())
    {
        return Err(RpcShapeError {
            code: -32600,
            message: "JSON-RPC id must be a string or number".into(),
        });
    }
    Ok(())
}

fn requested_protocol_version(params: &Value) -> String {
    params
        .get("protocolVersion")
        .and_then(Value::as_str)
        .filter(|version| SUPPORTED_PROTOCOL_VERSIONS.contains(version))
        .unwrap_or(PROTOCOL_VERSION)
        .to_string()
}

fn validate_session_protocol(session_version: &str, headers: &HeaderMap) -> Result<()> {
    let Some(version) = header_text(headers, MCP_PROTOCOL_VERSION) else {
        return Ok(());
    };
    if SUPPORTED_PROTOCOL_VERSIONS.contains(&version.as_str())
        && (session_version.is_empty() || version == session_version)
    {
        Ok(())
    } else {
        Err(AppError::BadRequest(
            "unsupported MCP-Protocol-Version for session".into(),
        ))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn validates_json_rpc_shape_and_error_classification() {
        assert!(validate_rpc_shape(&json!({"jsonrpc":"2.0","method":"ping"})).is_ok());
        assert_eq!(
            validate_rpc_shape(&json!({"jsonrpc":"2.0"}))
                .unwrap_err()
                .code,
            -32600
        );
        assert_eq!(
            validate_rpc_shape(&json!({"jsonrpc":"2.0","method":1}))
                .unwrap_err()
                .code,
            -32600
        );
        assert_eq!(
            validate_rpc_shape(&json!({"jsonrpc":"2.0","method":"ping","id":null}))
                .unwrap_err()
                .code,
            -32600
        );
    }

    #[test]
    fn rpc_app_error_hides_database_errors() {
        let reply = rpc_app_error(
            Some(json!(7)),
            AppError::Database(sqlx::Error::Protocol(
                "relation \"mail_secret\" does not exist".into(),
            )),
        );
        assert_eq!(
            reply,
            json!({"jsonrpc":"2.0","id":7,"error":{"code":-32000,"message":"internal server error"}})
        );
    }

    #[test]
    fn rpc_app_error_keeps_request_errors() {
        let reply = rpc_app_error(Some(json!(7)), AppError::BadRequest("missing uri".into()));
        assert_eq!(
            reply,
            json!({"jsonrpc":"2.0","id":7,"error":{"code":-32000,"message":"missing uri"}})
        );
    }
}
