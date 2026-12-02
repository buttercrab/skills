use axum::http::{HeaderMap, header};

use crate::{
    domain::Participant,
    error::{AppError, Result},
    hub::McpHub,
    store::Store,
    token::TokenDigest,
};

#[derive(Clone)]
pub struct AppState {
    pub store: Store,
    pub token: TokenDigest,
    pub credential_admin_token: Option<TokenDigest>,
    pub mcp: McpHub,
}

pub fn authorize(state: &AppState, headers: &HeaderMap) -> Result<()> {
    authorize_bearer(headers, &state.token)
}

fn authorize_bearer(headers: &HeaderMap, expected: &TokenDigest) -> Result<()> {
    if expected.matches(bearer_token(headers)?) {
        Ok(())
    } else {
        Err(AppError::Unauthorized)
    }
}

pub async fn authorize_participant(state: &AppState, headers: &HeaderMap) -> Result<Participant> {
    let token = bearer_token(headers)?;
    state.store.participant_for_token(token).await
}

fn bearer_token(headers: &HeaderMap) -> Result<&str> {
    let value = headers
        .get(header::AUTHORIZATION)
        .ok_or(AppError::Unauthorized)?;
    let text = value.to_str().map_err(|_| AppError::Unauthorized)?;
    text.strip_prefix("Bearer ").ok_or(AppError::Unauthorized)
}

pub fn authorize_credential_admin(state: &AppState, headers: &HeaderMap) -> Result<()> {
    let Some(expected) = &state.credential_admin_token else {
        return Err(AppError::Forbidden);
    };
    authorize_bearer(headers, expected)
}

#[cfg(test)]
mod tests {
    use super::*;
    use axum::http::HeaderValue;

    fn headers_with(authorization: &str) -> HeaderMap {
        let mut headers = HeaderMap::new();
        headers.insert(
            header::AUTHORIZATION,
            HeaderValue::from_str(authorization).unwrap(),
        );
        headers
    }

    #[test]
    fn authorize_bearer_accepts_only_the_exact_token() {
        let expected = &TokenDigest::new("s3cret-token");
        assert!(authorize_bearer(&headers_with("Bearer s3cret-token"), expected).is_ok());
        for presented in [
            "Bearer s3cret-tokem",
            "Bearer s3cret-toke",
            "Bearer s3cret-token2",
            "Bearer ",
            "bearer s3cret-token",
            "s3cret-token",
        ] {
            assert!(
                matches!(
                    authorize_bearer(&headers_with(presented), expected),
                    Err(AppError::Unauthorized)
                ),
                "{presented}"
            );
        }
        assert!(matches!(
            authorize_bearer(&HeaderMap::new(), expected),
            Err(AppError::Unauthorized)
        ));
    }
}
