mod app;
mod config;
mod domain;
mod error;
mod http;
mod hub;
mod id;
mod mcp;
mod resource;
mod store;
#[cfg(test)]
mod tests;
mod time;
mod token;
mod validation;

use std::sync::Arc;

use anyhow::Context;
use config::Config;
use store::Store;
use tokio::net::TcpListener;
use tower_http::trace::TraceLayer;

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    tracing_subscriber::fmt()
        .with_env_filter(
            std::env::var("RUST_LOG")
                .unwrap_or_else(|_| "agent_mail_server=info,tower_http=info".into()),
        )
        .init();
    let config = Config::from_env();
    config.validate()?;
    let store = Store::connect(&config.database_url)
        .await
        .context("connect to postgres and migrate schema")?;
    let state = app::AppState {
        store,
        token: token::TokenDigest::new(&config.token),
        credential_admin_token: config
            .credential_admin_token
            .as_deref()
            .map(token::TokenDigest::new),
        mcp: hub::McpHub::default(),
    };
    let listener = TcpListener::bind(config.bind)
        .await
        .with_context(|| format!("bind {}", config.bind))?;
    tracing::info!(addr = %config.bind, "agent-mail rust server listening");
    serve(listener, state, shutdown_signal()).await?;
    Ok(())
}

async fn serve(
    listener: TcpListener,
    state: app::AppState,
    shutdown: impl Future<Output = ()> + Send + 'static,
) -> std::io::Result<()> {
    let hub = state.mcp.clone();
    axum::serve(
        listener,
        http::router()
            .merge(mcp::router())
            .with_state(Arc::new(state))
            .layer(TraceLayer::new_for_http()),
    )
    .with_graceful_shutdown(async move {
        shutdown.await;
        hub.shutdown();
    })
    .await
}

async fn shutdown_signal() {
    let ctrl_c = async {
        let _ = tokio::signal::ctrl_c().await;
    };

    #[cfg(unix)]
    let terminate = async {
        if let Ok(mut signal) =
            tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate())
        {
            let _ = signal.recv().await;
        }
    };

    #[cfg(not(unix))]
    let terminate = std::future::pending::<()>();

    tokio::select! {
        _ = ctrl_c => {},
        _ = terminate => {},
    }
}
