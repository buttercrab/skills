use std::process::Command;

#[test]
fn help_does_not_print_secret_environment_values() {
    let output = Command::new(env!("CARGO_BIN_EXE_agent-mail-server"))
        .arg("--help")
        .env("AGENT_MAIL_DATABASE_URL", "postgres://u:db-secret@h/d")
        .env("AGENT_MAIL_TOKEN", "admin-secret")
        .env("AGENT_MAIL_CREDENTIAL_ADMIN_TOKEN", "credential-secret")
        .output()
        .unwrap();
    assert!(output.status.success());
    let help = String::from_utf8(output.stdout).unwrap();
    assert!(help.contains("AGENT_MAIL_TOKEN"), "{help}");
    for secret in ["db-secret", "admin-secret", "credential-secret"] {
        assert!(!help.contains(secret), "{help}");
    }
}
