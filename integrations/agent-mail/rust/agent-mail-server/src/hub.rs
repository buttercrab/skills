use std::{
    collections::{BTreeSet, HashMap, HashSet},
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
    resource::Resource,
};

const MAX_SESSIONS: usize = 4096;
const MAX_SUBSCRIPTIONS_PER_SESSION: usize = 256;
const SESSION_IDLE_TTL: Duration = Duration::from_secs(24 * 60 * 60);

#[derive(Clone, Default)]
pub struct McpHub {
    registry: Arc<Mutex<Registry>>,
    shutdown: watch::Sender<bool>,
}

pub struct McpSession {
    id: String,
    pub protocol_version: String,
    participant: OnceCell<Session>,
    state: Mutex<SessionState>,
}

#[derive(Default)]
struct SessionState {
    initialized: bool,
    stream: Option<mpsc::Sender<Value>>,
}

/// Invariants, kept by every `&mut self` method and asserted by `check` in tests:
/// - `idle` holds exactly one key per session, `(entry.last_used, id)`.
/// - `subscribers[topic(r)][r]` contains `id` exactly when `sessions[id].subscriptions`
///   contains `r` and `topic(r)` is `Some`; no inner map or id set is empty.
#[derive(Default)]
struct Registry {
    sessions: HashMap<String, Entry>,
    idle: BTreeSet<(Instant, String)>,
    subscribers: HashMap<Topic, HashMap<Resource, HashSet<String>>>,
}

struct Entry {
    session: Arc<McpSession>,
    last_used: Instant,
    subscriptions: HashMap<Resource, String>,
}

#[derive(Debug, PartialEq, Eq, Hash)]
enum Topic {
    Inbox { project: String },
    Message { project: String, mail_id: String },
}

impl McpHub {
    pub fn open(&self, id: String, protocol_version: String) -> Result<()> {
        let mut registry = self.registry();
        registry.open(id, protocol_version, Instant::now())
    }

    pub fn get(&self, id: &str) -> Option<Arc<McpSession>> {
        let mut registry = self.registry();
        registry.touch(id, Instant::now())
    }

    pub fn close(&self, id: &str) -> bool {
        self.registry().remove(id).is_some()
    }

    pub fn subscribe(&self, session: &McpSession, resource: Resource, uri: String) -> Result<()> {
        self.registry().subscribe(&session.id, resource, uri)
    }

    pub fn unsubscribe(&self, session: &McpSession, resource: &Resource) {
        self.registry().unsubscribe(&session.id, resource);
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
        let sessions: Vec<Arc<McpSession>> = self
            .registry()
            .sessions
            .values()
            .map(|entry| Arc::clone(&entry.session))
            .collect();
        let projects = resource_updated(&Resource::Projects.to_string());
        for session in sessions {
            session.send(projects.clone());
            session.send(json!({
                "jsonrpc": "2.0",
                "method": "notifications/resources/list_changed"
            }));
        }
    }

    pub fn mail_sent(&self, project: &str) {
        let deliveries = {
            let registry = self.registry();
            registry.deliveries(registry.subscribers(&Topic::Inbox {
                project: project.to_string(),
            }))
        };
        deliver(deliveries);
    }

    pub fn mail_read(&self, project: &str, identity: &str, mail_id: &str) {
        let inbox = Resource::Inbox {
            project: project.to_string(),
            identity: identity.to_string(),
        };
        let deliveries = {
            let registry = self.registry();
            let inbox_subscribers = registry.subscribers_of(&inbox);
            let message_subscribers = registry.subscribers(&Topic::Message {
                project: project.to_string(),
                mail_id: mail_id.to_string(),
            });
            registry.deliveries(inbox_subscribers.into_iter().chain(message_subscribers))
        };
        deliver(deliveries);
    }

    fn registry(&self) -> MutexGuard<'_, Registry> {
        self.registry.lock().unwrap_or_else(PoisonError::into_inner)
    }
}

impl Registry {
    fn open(&mut self, id: String, protocol_version: String, now: Instant) -> Result<()> {
        self.expire(now);
        self.remove(&id);
        if self.sessions.len() >= MAX_SESSIONS {
            return Err(AppError::Conflict("too many active MCP sessions".into()));
        }
        self.idle.insert((now, id.clone()));
        let session = Arc::new(McpSession::new(id.clone(), protocol_version));
        self.sessions.insert(
            id,
            Entry {
                session,
                last_used: now,
                subscriptions: HashMap::new(),
            },
        );
        Ok(())
    }

    fn touch(&mut self, id: &str, now: Instant) -> Option<Arc<McpSession>> {
        self.expire(now);
        let entry = self.sessions.get_mut(id)?;
        self.idle.remove(&(entry.last_used, id.to_string()));
        self.idle.insert((now, id.to_string()));
        entry.last_used = now;
        Some(Arc::clone(&entry.session))
    }

    fn expire(&mut self, now: Instant) {
        while let Some((last_used, id)) = self.idle.first() {
            if now.saturating_duration_since(*last_used) <= SESSION_IDLE_TTL {
                return;
            }
            let id = id.clone();
            self.remove(&id);
        }
    }

    fn remove(&mut self, id: &str) -> Option<Entry> {
        let entry = self.sessions.remove(id)?;
        self.idle.remove(&(entry.last_used, id.to_string()));
        for resource in entry.subscriptions.keys() {
            self.forget(id, resource);
        }
        Some(entry)
    }

    fn subscribe(&mut self, id: &str, resource: Resource, uri: String) -> Result<()> {
        let entry = self
            .sessions
            .get_mut(id)
            .ok_or_else(|| AppError::NotFound("unknown MCP session".into()))?;
        if !entry.subscriptions.contains_key(&resource)
            && entry.subscriptions.len() >= MAX_SUBSCRIPTIONS_PER_SESSION
        {
            return Err(AppError::Conflict(
                "too many MCP resource subscriptions for session".into(),
            ));
        }
        if let Some(topic) = topic(&resource) {
            self.subscribers
                .entry(topic)
                .or_default()
                .entry(resource.clone())
                .or_default()
                .insert(id.to_string());
        }
        entry.subscriptions.insert(resource, uri);
        Ok(())
    }

    fn unsubscribe(&mut self, id: &str, resource: &Resource) {
        let Some(entry) = self.sessions.get_mut(id) else {
            return;
        };
        if entry.subscriptions.remove(resource).is_some() {
            self.forget(id, resource);
        }
    }

    fn forget(&mut self, id: &str, resource: &Resource) {
        let Some(topic) = topic(resource) else {
            return;
        };
        let Some(resources) = self.subscribers.get_mut(&topic) else {
            return;
        };
        if let Some(ids) = resources.get_mut(resource) {
            ids.remove(id);
            if ids.is_empty() {
                resources.remove(resource);
            }
        }
        if resources.is_empty() {
            self.subscribers.remove(&topic);
        }
    }

    fn subscribers<'a>(
        &'a self,
        topic: &Topic,
    ) -> impl Iterator<Item = (&'a Resource, &'a HashSet<String>)> + use<'a> {
        self.subscribers.get(topic).into_iter().flatten()
    }

    fn subscribers_of(&self, resource: &Resource) -> Option<(&Resource, &HashSet<String>)> {
        self.subscribers
            .get(&topic(resource)?)?
            .get_key_value(resource)
    }

    fn deliveries<'a>(
        &'a self,
        subscribers: impl Iterator<Item = (&'a Resource, &'a HashSet<String>)>,
    ) -> Vec<(Arc<McpSession>, Value)> {
        subscribers
            .flat_map(|(resource, ids)| {
                ids.iter().map(move |id| {
                    let entry = &self.sessions[id];
                    (
                        Arc::clone(&entry.session),
                        resource_updated(&entry.subscriptions[resource]),
                    )
                })
            })
            .collect()
    }

    #[cfg(test)]
    fn check(&self) {
        let idle: BTreeSet<(Instant, String)> = self
            .sessions
            .iter()
            .map(|(id, entry)| (entry.last_used, id.clone()))
            .collect();
        assert_eq!(self.idle, idle);
        assert!(
            self.sessions
                .iter()
                .all(|(id, entry)| &entry.session.id == id)
        );
        let subscribed: HashSet<(Resource, String)> = self
            .sessions
            .iter()
            .flat_map(|(id, entry)| {
                entry
                    .subscriptions
                    .keys()
                    .filter(|resource| topic(resource).is_some())
                    .map(move |resource| (resource.clone(), id.clone()))
            })
            .collect();
        let mut indexed = HashSet::new();
        for (key, resources) in &self.subscribers {
            assert!(!resources.is_empty());
            for (resource, ids) in resources {
                assert_eq!(topic(resource).as_ref(), Some(key));
                assert!(!ids.is_empty());
                indexed.extend(ids.iter().map(|id| (resource.clone(), id.clone())));
            }
        }
        assert_eq!(indexed, subscribed);
    }
}

impl McpSession {
    fn new(id: String, protocol_version: String) -> Self {
        Self {
            id,
            protocol_version,
            participant: OnceCell::new(),
            state: Mutex::default(),
        }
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

    pub async fn start(&self, start: impl Future<Output = Result<Session>>) -> Result<&Session> {
        self.participant.get_or_try_init(|| start).await
    }

    pub fn participant(&self) -> Option<&Session> {
        self.participant.get()
    }

    fn send(&self, notification: Value) {
        let mut state = self.state();
        let Some(stream) = &state.stream else {
            return;
        };
        match stream.try_send(notification) {
            Ok(()) => {}
            Err(TrySendError::Full(_)) => {
                tracing::warn!("dropped an MCP notification: the session's event stream is full");
            }
            Err(TrySendError::Closed(_)) => state.stream = None,
        }
    }

    fn state(&self) -> MutexGuard<'_, SessionState> {
        self.state.lock().unwrap_or_else(PoisonError::into_inner)
    }
}

fn topic(resource: &Resource) -> Option<Topic> {
    match resource {
        Resource::Projects => None,
        Resource::Inbox { project, .. } => Some(Topic::Inbox {
            project: project.clone(),
        }),
        Resource::Message {
            project, mail_id, ..
        } => Some(Topic::Message {
            project: project.clone(),
            mail_id: mail_id.clone(),
        }),
    }
}

fn deliver(deliveries: Vec<(Arc<McpSession>, Value)>) {
    for (session, notification) in deliveries {
        session.send(notification);
    }
}

fn resource_updated(uri: &str) -> Value {
    json!({
        "jsonrpc": "2.0",
        "method": "notifications/resources/updated",
        "params": { "uri": uri }
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use tokio::sync::mpsc::error::TryRecvError;

    const VERSION: &str = "2025-11-25";

    fn inbox(project: &str, identity: &str) -> Resource {
        Resource::Inbox {
            project: project.into(),
            identity: identity.into(),
        }
    }

    fn message(project: &str, mail_id: &str, identity: &str) -> Resource {
        Resource::Message {
            project: project.into(),
            mail_id: mail_id.into(),
            identity: identity.into(),
        }
    }

    fn listen(hub: &McpHub, id: &str, subscriptions: &[&str]) -> mpsc::Receiver<Value> {
        hub.open(id.into(), VERSION.into()).unwrap();
        let session = hub.get(id).unwrap();
        for uri in subscriptions {
            hub.subscribe(&session, uri.parse().unwrap(), uri.to_string())
                .unwrap();
        }
        let (stream, events) = mpsc::channel(16);
        session.attach(stream);
        events
    }

    fn received(events: &mut mpsc::Receiver<Value>) -> Vec<String> {
        let mut seen = Vec::new();
        while let Ok(event) = events.try_recv() {
            seen.push(match event["params"]["uri"].as_str() {
                Some(uri) => uri.to_string(),
                None => event["method"].as_str().unwrap().to_string(),
            });
        }
        seen
    }

    #[test]
    fn events_reach_exactly_the_matching_subscriptions_under_their_own_uri() {
        let hub = McpHub::default();
        let alice_inbox = inbox("p", "alice").to_string();
        let alice_message = "agent-mail://projects/%70/messages/m1?identity=alice";
        let bob_message = message("p", "m1", "bob").to_string();
        let mut alice = listen(&hub, "alice", &[&alice_inbox, alice_message]);
        let mut bob = listen(&hub, "bob", &[&inbox("q", "bob").to_string(), &bob_message]);
        let mut carol = listen(&hub, "carol", &[]);

        hub.mail_sent("p");
        assert_eq!(received(&mut alice), [alice_inbox.as_str()]);
        assert!(received(&mut bob).is_empty());

        hub.mail_read("p", "alice", "m1");
        assert_eq!(received(&mut alice), [alice_inbox.as_str(), alice_message]);
        assert_eq!(received(&mut bob), [bob_message.as_str()]);

        hub.unsubscribe(&hub.get("bob").unwrap(), &bob_message.parse().unwrap());
        hub.mail_read("p", "bob", "m1");
        assert_eq!(received(&mut alice), [alice_message]);
        assert!(received(&mut bob).is_empty());
        assert!(received(&mut carol).is_empty());

        hub.projects_changed();
        for events in [&mut alice, &mut bob, &mut carol] {
            assert_eq!(
                received(events),
                [
                    "agent-mail://projects",
                    "notifications/resources/list_changed"
                ]
            );
        }

        assert!(hub.close("alice"));
        hub.mail_read("p", "alice", "m1");
        assert_eq!(alice.try_recv(), Err(TryRecvError::Disconnected));
    }

    #[test]
    fn spellings_that_decode_to_one_resource_merge_into_one_subscription() {
        let hub = McpHub::default();
        let canonical = inbox("p", "alice").to_string();
        let encoded = "agent-mail://projects/%70/inbox?identity=alice";
        let extra_query = "agent-mail://projects/p/inbox?seen=1&identity=alice";
        let mut alice = listen(&hub, "alice", &[&canonical, encoded]);
        let session = hub.get("alice").unwrap();

        hub.mail_sent("p");
        assert_eq!(received(&mut alice), [encoded]);
        hub.mail_read("p", "alice", "m1");
        assert_eq!(received(&mut alice), [encoded]);

        hub.unsubscribe(&session, &canonical.parse().unwrap());
        hub.mail_sent("p");
        assert!(received(&mut alice).is_empty());

        hub.subscribe(&session, encoded.parse().unwrap(), encoded.into())
            .unwrap();
        hub.unsubscribe(&session, &extra_query.parse().unwrap());
        hub.mail_read("p", "alice", "m1");
        assert!(received(&mut alice).is_empty());

        for n in 0..MAX_SUBSCRIPTIONS_PER_SESSION {
            let resource = inbox(&format!("p{n}"), "alice");
            hub.subscribe(&session, resource.clone(), resource.to_string())
                .unwrap();
        }
        let respelled = "agent-mail://projects/%700/inbox?identity=alice";
        hub.subscribe(&session, respelled.parse().unwrap(), respelled.into())
            .unwrap();
        let one_more = inbox("p", "alice");
        assert!(matches!(
            hub.subscribe(&session, one_more.clone(), one_more.to_string()),
            Err(AppError::Conflict(_))
        ));
        hub.mail_sent("p0");
        assert_eq!(received(&mut alice), [respelled]);
    }

    #[test]
    fn every_operation_sequence_keeps_the_registry_consistent() {
        let ids = ["s0", "s1", "s2", "s3"];
        let spellings = [
            "agent-mail://projects",
            "agent-mail://projects/p/inbox?identity=a",
            "agent-mail://projects/%70/inbox?identity=a",
            "agent-mail://projects/p/inbox?x=1&identity=a",
            "agent-mail://projects/q/inbox?identity=b",
            "agent-mail://projects/p/messages/m1?identity=a",
            "agent-mail://projects/p/messages/%6D1?identity=b",
            "agent-mail://projects/p/messages/m2?identity=b",
        ];
        let mut registry = Registry::default();
        let mut now = Instant::now();
        let mut seed: u64 = 0x2545_f491_4f6c_dd1d;
        let mut next = |bound: usize| {
            seed ^= seed << 13;
            seed ^= seed >> 7;
            seed ^= seed << 17;
            usize::try_from(seed % u64::try_from(bound).unwrap()).unwrap()
        };
        for _ in 0..5000 {
            let id = ids[next(ids.len())];
            let uri = spellings[next(spellings.len())];
            match next(7) {
                0 => registry.open(id.into(), VERSION.into(), now).unwrap(),
                1 | 2 => {
                    if registry.sessions.contains_key(id) {
                        registry
                            .subscribe(id, uri.parse().unwrap(), uri.into())
                            .unwrap();
                    }
                }
                3 => registry.unsubscribe(id, &uri.parse().unwrap()),
                4 => {
                    registry.touch(id, now);
                }
                5 => {
                    registry.remove(id);
                }
                _ => now += SESSION_IDLE_TTL / u32::try_from(1 + next(8)).unwrap(),
            }
            registry.check();
            let event = inbox("p", "a");
            assert_eq!(
                registry
                    .deliveries(registry.subscribers_of(&event).into_iter())
                    .len(),
                registry
                    .sessions
                    .values()
                    .filter(|entry| entry.subscriptions.contains_key(&event))
                    .count()
            );
        }
    }

    #[test]
    fn idle_sessions_expire_with_their_subscriptions_and_use_keeps_them() {
        let start = Instant::now();
        let mut registry = Registry::default();
        for id in ["used", "idle", "edge"] {
            registry.open(id.into(), VERSION.into(), start).unwrap();
        }
        let idle_inbox = inbox("p", "idle");
        registry
            .subscribe("idle", idle_inbox.clone(), idle_inbox.to_string())
            .unwrap();

        assert!(
            registry
                .touch("used", start + SESSION_IDLE_TTL / 2)
                .is_some()
        );
        assert!(registry.touch("edge", start + SESSION_IDLE_TTL).is_some());

        let later = start + SESSION_IDLE_TTL + Duration::from_secs(1);
        assert!(registry.touch("idle", later).is_none());
        assert!(registry.subscribers_of(&idle_inbox).is_none());
        assert!(registry.touch("used", later).is_some());
        assert!(registry.touch("edge", later).is_some());
    }
}
