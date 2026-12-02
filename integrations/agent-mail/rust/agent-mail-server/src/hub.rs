use std::{
    collections::{HashMap, HashSet},
    sync::{Arc, Mutex, MutexGuard, PoisonError},
    time::{Duration, Instant},
};

use serde_json::{Value, json};
use tokio::sync::{
    OnceCell,
    mpsc::{self, error::TrySendError},
    watch,
};

use crate::{
    domain::Session,
    error::{AppError, Result},
    resource::{PROJECTS_URI, inbox_uri, parse_inbox_uri, parse_message_uri},
};

const MAX_SESSIONS: usize = 4096;
const MAX_SUBSCRIPTIONS_PER_SESSION: usize = 256;
const SESSION_IDLE_TTL: Duration = Duration::from_secs(24 * 60 * 60);

#[derive(Clone, Default)]
pub struct McpHub {
    sessions: Arc<Mutex<HashMap<String, Arc<McpSession>>>>,
    shutdown: watch::Sender<bool>,
}

pub struct McpSession {
    pub protocol_version: String,
    participant: OnceCell<Session>,
    state: Mutex<SessionState>,
}

struct SessionState {
    initialized: bool,
    subscriptions: HashSet<String>,
    stream: Option<mpsc::Sender<Value>>,
    last_used: Instant,
}

impl McpHub {
    pub fn open(&self, id: String, protocol_version: String) -> Result<()> {
        let mut sessions = self.sessions();
        prune_expired(&mut sessions);
        if sessions.len() >= MAX_SESSIONS {
            return Err(AppError::Conflict("too many active MCP sessions".into()));
        }
        sessions.insert(id, Arc::new(McpSession::new(protocol_version)));
        Ok(())
    }

    pub fn get(&self, id: &str) -> Option<Arc<McpSession>> {
        let mut sessions = self.sessions();
        prune_expired(&mut sessions);
        sessions.get(id).cloned()
    }

    pub fn close(&self, id: &str) -> bool {
        self.sessions().remove(id).is_some()
    }

    pub fn shutdown(&self) {
        self.shutdown.send_replace(true);
    }

    pub fn closed(
        &self,
    ) -> impl Future<Output = std::result::Result<(), watch::error::RecvError>> + use<> {
        let mut shutdown = self.shutdown.subscribe();
        async move { shutdown.wait_for(|closed| *closed).await.map(|_| ()) }
    }

    pub fn projects_changed(&self) {
        self.notify(|_| {
            vec![
                resource_updated(PROJECTS_URI),
                json!({
                    "jsonrpc": "2.0",
                    "method": "notifications/resources/list_changed"
                }),
            ]
        });
    }

    pub fn mail_sent(&self, project: &str) {
        self.notify(|subscriptions| {
            subscriptions
                .iter()
                .filter(|uri| {
                    matches!(parse_inbox_uri(uri), Ok(Some((sub_project, _))) if sub_project == project)
                })
                .map(|uri| resource_updated(uri))
                .collect()
        });
    }

    pub fn mail_read(&self, project: &str, identity: &str, mail_id: &str) {
        let inbox = inbox_uri(project, identity);
        self.notify(|subscriptions| {
            let messages = subscriptions.iter().filter(|uri| {
                matches!(
                    parse_message_uri(uri),
                    Ok(Some((sub_project, sub_mail_id, _)))
                        if sub_project == project && sub_mail_id == mail_id
                )
            });
            subscriptions
                .get(&inbox)
                .into_iter()
                .chain(messages)
                .map(|uri| resource_updated(uri))
                .collect()
        });
    }

    fn notify(&self, notifications_for: impl Fn(&HashSet<String>) -> Vec<Value>) {
        let sessions: Vec<Arc<McpSession>> = self.sessions().values().cloned().collect();
        for session in sessions {
            session.send(&notifications_for);
        }
    }

    fn sessions(&self) -> MutexGuard<'_, HashMap<String, Arc<McpSession>>> {
        self.sessions.lock().unwrap_or_else(PoisonError::into_inner)
    }
}

impl McpSession {
    fn new(protocol_version: String) -> Self {
        Self {
            protocol_version,
            participant: OnceCell::new(),
            state: Mutex::new(SessionState {
                initialized: false,
                subscriptions: HashSet::new(),
                stream: None,
                last_used: Instant::now(),
            }),
        }
    }

    pub fn touch(&self) {
        self.state().last_used = Instant::now();
    }

    pub fn attach(&self, stream: mpsc::Sender<Value>) {
        self.state().stream = Some(stream);
    }

    pub fn mark_initialized(&self) {
        self.state().initialized = true;
    }

    pub fn is_initialized(&self) -> bool {
        self.state().initialized
    }

    pub fn subscribe(&self, uri: String) -> Result<()> {
        let mut state = self.state();
        if !state.subscriptions.contains(&uri)
            && state.subscriptions.len() >= MAX_SUBSCRIPTIONS_PER_SESSION
        {
            return Err(AppError::Conflict(
                "too many MCP resource subscriptions for session".into(),
            ));
        }
        state.subscriptions.insert(uri);
        Ok(())
    }

    pub fn unsubscribe(&self, uri: &str) {
        self.state().subscriptions.remove(uri);
    }

    pub async fn start(&self, start: impl Future<Output = Result<Session>>) -> Result<&Session> {
        self.participant.get_or_try_init(|| start).await
    }

    pub fn participant(&self) -> Option<&Session> {
        self.participant.get()
    }

    fn send(&self, notifications_for: &impl Fn(&HashSet<String>) -> Vec<Value>) {
        let mut state = self.state();
        let Some(stream) = &state.stream else {
            return;
        };
        for notification in notifications_for(&state.subscriptions) {
            match stream.try_send(notification) {
                Ok(()) => {}
                Err(TrySendError::Full(_)) => {
                    tracing::warn!(
                        "dropped an MCP notification: the session's event stream is full"
                    );
                }
                Err(TrySendError::Closed(_)) => {
                    state.stream = None;
                    return;
                }
            }
        }
    }

    fn state(&self) -> MutexGuard<'_, SessionState> {
        self.state.lock().unwrap_or_else(PoisonError::into_inner)
    }
}

fn prune_expired(sessions: &mut HashMap<String, Arc<McpSession>>) {
    sessions.retain(|_, session| session.state().last_used.elapsed() <= SESSION_IDLE_TTL);
}

fn resource_updated(uri: &str) -> Value {
    json!({
        "jsonrpc": "2.0",
        "method": "notifications/resources/updated",
        "params": { "uri": uri }
    })
}
