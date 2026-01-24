//! Keysmith - Secure credential identity layer for the agentic future
//!
//! Core library providing encrypted credential storage, health monitoring,
//! and approval flows for AI agent integrations.

pub mod approval;
pub mod audit;
pub mod cli;
pub mod health;
pub mod integration;
pub mod providers;
pub mod sync;
pub mod vault;

pub use vault::Vault;

/// Result type alias using anyhow for error handling
pub type Result<T> = anyhow::Result<T>;

/// Application version
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

/// Default vault location
pub fn default_vault_path() -> std::path::PathBuf {
    dirs::home_dir()
        .expect("Could not find home directory")
        .join(".keysmith")
}

/// Default config location
pub fn default_config_path() -> std::path::PathBuf {
    default_vault_path().join("config.toml")
}

/// Default vault database location
pub fn default_db_path() -> std::path::PathBuf {
    default_vault_path().join("vault.db")
}
