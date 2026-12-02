use std::{net::SocketAddr, sync::Arc, time::Duration};

use serde_json::{Value, json};
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::{TcpListener, TcpStream},
    sync::Notify,
    task::JoinHandle,
};

use crate::{http::AppState, hub::McpHub, store::Store, token::TokenDigest};

const TOKEN: &str = "test-token";
const BOUND: Duration = Duration::from_secs(10);

struct Server {
    client: Client,
    database: TcpListener,
    stop: Arc<Notify>,
    task: JoinHandle<std::io::Result<()>>,
}

#[derive(Clone, Copy)]
struct Client {
    addr: SocketAddr,
}

struct Reply {
    status: u16,
    session_id: Option<String>,
    body: String,
}

impl Server {
    async fn start() -> Server {
        let database = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let store = Store::connect_lazy(&format!(
            "postgres://agent:mail@{}/agent_mail",
            database.local_addr().unwrap()
        ))
        .unwrap();
        let state = AppState {
            store,
            token: TokenDigest::new(TOKEN),
            credential_admin_token: None,
            mcp: McpHub::default(),
        };
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let client = Client {
            addr: listener.local_addr().unwrap(),
        };
        let stop = Arc::new(Notify::new());
        let stopped = Arc::clone(&stop);
        let task = tokio::spawn(crate::serve(listener, state, async move {
            stopped.notified().await;
        }));
        Server {
            client,
            database,
            stop,
            task,
        }
    }

    async fn database_connection(&self) -> TcpStream {
        let (connection, _) = tokio::time::timeout(BOUND, self.database.accept())
            .await
            .expect("the server never reached the database")
            .unwrap();
        connection
    }

    async fn stop(mut self) -> std::io::Result<()> {
        self.stop.notify_one();
        tokio::time::timeout(BOUND, &mut self.task)
            .await
            .expect("graceful shutdown did not finish")
            .unwrap()
    }
}

impl Drop for Server {
    fn drop(&mut self) {
        self.task.abort();
    }
}

impl Client {
    async fn initialize(self) -> String {
        let reply = self
            .post(
                None,
                json!({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25"}}),
            )
            .await;
        let session_id = reply.session_id.expect("initialize returns a session id");
        let initialized = self
            .post(
                Some(&session_id),
                json!({"jsonrpc":"2.0","method":"notifications/initialized"}),
            )
            .await;
        assert_eq!(initialized.status, 202);
        session_id
    }

    async fn post(self, session_id: Option<&str>, body: Value) -> Reply {
        let body = body.to_string();
        let session_header = session_id
            .map(|id| format!("MCP-Session-Id: {id}\r\n"))
            .unwrap_or_default();
        let request = format!(
            "POST /mcp HTTP/1.1\r\nHost: 127.0.0.1\r\nAuthorization: Bearer {TOKEN}\r\nContent-Type: application/json\r\nAccept: application/json, text/event-stream\r\n{session_header}Content-Length: {}\r\nConnection: close\r\n\r\n{body}",
            body.len()
        );
        let mut stream = TcpStream::connect(self.addr).await.unwrap();
        stream.write_all(request.as_bytes()).await.unwrap();
        let mut response = String::new();
        stream.read_to_string(&mut response).await.unwrap();
        let (head, body) = response.split_once("\r\n\r\n").unwrap();
        let status = head
            .split(' ')
            .nth(1)
            .and_then(|code| code.parse().ok())
            .unwrap();
        let session_id = head.lines().find_map(|line| {
            let (name, value) = line.split_once(':')?;
            name.eq_ignore_ascii_case("mcp-session-id")
                .then(|| value.trim().to_string())
        });
        Reply {
            status,
            session_id,
            body: body.to_string(),
        }
    }

    async fn open_events(self, session_id: &str) -> TcpStream {
        let request = format!(
            "GET /mcp HTTP/1.1\r\nHost: 127.0.0.1\r\nAuthorization: Bearer {TOKEN}\r\nAccept: text/event-stream\r\nMCP-Session-Id: {session_id}\r\n\r\n"
        );
        let mut stream = TcpStream::connect(self.addr).await.unwrap();
        stream.write_all(request.as_bytes()).await.unwrap();
        let mut received = Vec::new();
        while !String::from_utf8_lossy(&received).contains("message") {
            let mut chunk = [0; 1024];
            let read = tokio::time::timeout(BOUND, stream.read(&mut chunk))
                .await
                .expect("the event stream never sent its first event")
                .unwrap();
            assert_ne!(read, 0, "the event stream closed before its first event");
            received.extend_from_slice(&chunk[..read]);
        }
        assert!(String::from_utf8_lossy(&received).starts_with("HTTP/1.1 200"));
        stream
    }
}

#[tokio::test]
async fn a_start_waiting_on_the_database_does_not_block_other_sessions() {
    let server = Server::start().await;
    let client = server.client;
    let slow = client.initialize().await;
    let other = client.initialize().await;

    let start = tokio::spawn(async move {
        client
            .post(
                Some(&slow),
                json!({"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"agent_mail_start","arguments":{"role":"slow"}}}),
            )
            .await
    });
    let _database = server.database_connection().await;

    let reply = tokio::time::timeout(
        BOUND,
        client.post(
            Some(&other),
            json!({"jsonrpc":"2.0","id":3,"method":"tools/list"}),
        ),
    )
    .await
    .expect("another session waited on a start that is waiting on the database");
    assert_eq!(reply.status, 200);
    assert!(reply.body.contains("agent_mail_start"), "{}", reply.body);
    client.open_events(&other).await;

    start.abort();
}

#[tokio::test]
async fn shutdown_ends_open_event_streams() {
    let server = Server::start().await;
    let session = server.client.initialize().await;
    let mut events = server.client.open_events(&session).await;

    server.stop().await.unwrap();

    let mut rest = Vec::new();
    tokio::time::timeout(BOUND, events.read_to_end(&mut rest))
        .await
        .expect("the event stream stayed open after shutdown")
        .unwrap();
}
