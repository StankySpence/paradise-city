//! Vault module - encrypted credential storage
//!
//! Provides SQLCipher-backed encrypted storage with macOS Keychain
//! integration for master key management.

mod crypto;
mod keychain;
mod storage;

pub use crypto::Crypto;
pub use keychain::Keychain;
pub use storage::Storage;

use crate::audit::AuditLog;
use crate::Result;
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use std::path::PathBuf;
use uuid::Uuid;

/// Credential types supported by Keysmith
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum CredentialType {
    ApiKey,
    OAuthToken,
    Password,
    Certificate,
    SshKey,
    Custom(String),
}

impl std::fmt::Display for CredentialType {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::ApiKey => write!(f, "api_key"),
            Self::OAuthToken => write!(f, "oauth_token"),
            Self::Password => write!(f, "password"),
            Self::Certificate => write!(f, "certificate"),
            Self::SshKey => write!(f, "ssh_key"),
            Self::Custom(s) => write!(f, "custom:{}", s),
        }
    }
}

impl std::str::FromStr for CredentialType {
    type Err = anyhow::Error;

    fn from_str(s: &str) -> Result<Self> {
        match s {
            "api_key" => Ok(Self::ApiKey),
            "oauth_token" => Ok(Self::OAuthToken),
            "password" => Ok(Self::Password),
            "certificate" => Ok(Self::Certificate),
            "ssh_key" => Ok(Self::SshKey),
            s if s.starts_with("custom:") => Ok(Self::Custom(s[7..].to_string())),
            _ => Ok(Self::Custom(s.to_string())),
        }
    }
}

/// Health status of a credential
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Default)]
#[serde(rename_all = "snake_case")]
pub enum HealthStatus {
    #[default]
    Unknown,
    Healthy,
    Expiring,
    Expired,
    Revoked,
    Error(String),
}

impl std::fmt::Display for HealthStatus {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Unknown => write!(f, "unknown"),
            Self::Healthy => write!(f, "healthy"),
            Self::Expiring => write!(f, "expiring"),
            Self::Expired => write!(f, "expired"),
            Self::Revoked => write!(f, "revoked"),
            Self::Error(e) => write!(f, "error: {}", e),
        }
    }
}

/// A stored credential
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Credential {
    pub id: String,
    pub provider: String,
    pub credential_type: CredentialType,
    pub label: Option<String>,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub last_used_at: Option<DateTime<Utc>>,
    pub expires_at: Option<DateTime<Utc>>,
    pub health_status: HealthStatus,
    pub last_health_check: Option<DateTime<Utc>>,
    pub metadata: Option<serde_json::Value>,
}

impl Credential {
    pub fn new(provider: impl Into<String>, credential_type: CredentialType) -> Self {
        let now = Utc::now();
        Self {
            id: Uuid::new_v4().to_string(),
            provider: provider.into(),
            credential_type,
            label: None,
            created_at: now,
            updated_at: now,
            last_used_at: None,
            expires_at: None,
            health_status: HealthStatus::Unknown,
            last_health_check: None,
            metadata: None,
        }
    }

    pub fn with_label(mut self, label: impl Into<String>) -> Self {
        self.label = Some(label.into());
        self
    }

    pub fn with_expiry(mut self, expires_at: DateTime<Utc>) -> Self {
        self.expires_at = Some(expires_at);
        self
    }

    pub fn with_metadata(mut self, metadata: serde_json::Value) -> Self {
        self.metadata = Some(metadata);
        self
    }
}

/// Vault status
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VaultStatus {
    pub initialized: bool,
    pub locked: bool,
    pub credential_count: usize,
    pub healthy_count: usize,
    pub warning_count: usize,
    pub error_count: usize,
    pub last_unlock: Option<DateTime<Utc>>,
}

/// Main vault interface
pub struct Vault {
    storage: Storage,
    crypto: Crypto,
    keychain: Keychain,
    audit: AuditLog,
    path: PathBuf,
    unlocked: bool,
}

impl Vault {
    /// Create or open a vault at the given path
    pub fn open(path: PathBuf) -> Result<Self> {
        let db_path = path.join("vault.db");
        let keychain = Keychain::new();
        let crypto = Crypto::new();
        let audit = AuditLog::new(path.join("audit.log"));

        // Check if vault exists
        let exists = db_path.exists();

        if exists {
            // Try to get the master key from keychain
            let key = keychain.get_master_key()?;
            let storage = Storage::open(&db_path, &key)?;

            Ok(Self {
                storage,
                crypto,
                keychain,
                audit,
                path,
                unlocked: true,
            })
        } else {
            // Create a placeholder - will need init
            Ok(Self {
                storage: Storage::new_uninit(),
                crypto,
                keychain,
                audit,
                path,
                unlocked: false,
            })
        }
    }

    /// Initialize a new vault with a master key
    pub fn init(&mut self) -> Result<()> {
        if self.storage.is_initialized() {
            anyhow::bail!("Vault already initialized");
        }

        // Ensure directory exists
        std::fs::create_dir_all(&self.path)?;

        // Generate and store master key
        let key = self.crypto.generate_key();
        self.keychain.store_master_key(&key)?;

        // Initialize storage
        let db_path = self.path.join("vault.db");
        self.storage = Storage::open(&db_path, &key)?;
        self.storage.init_schema()?;
        self.unlocked = true;

        self.audit
            .log("init", None, None, "success", Some("Vault initialized"))?;

        Ok(())
    }

    /// Check if vault is initialized
    pub fn is_initialized(&self) -> bool {
        self.storage.is_initialized()
    }

    /// Check if vault is unlocked
    pub fn is_unlocked(&self) -> bool {
        self.unlocked
    }

    /// Unlock the vault (triggers biometric if needed)
    pub fn unlock(&mut self) -> Result<()> {
        if self.unlocked {
            return Ok(());
        }

        let key = self.keychain.get_master_key()?;
        let db_path = self.path.join("vault.db");
        self.storage = Storage::open(&db_path, &key)?;
        self.unlocked = true;

        self.audit
            .log("unlock", None, None, "success", Some("Vault unlocked"))?;

        Ok(())
    }

    /// Lock the vault
    pub fn lock(&mut self) -> Result<()> {
        self.storage.close();
        self.unlocked = false;

        self.audit
            .log("lock", None, None, "success", Some("Vault locked"))?;

        Ok(())
    }

    /// Get vault status
    pub fn status(&self) -> Result<VaultStatus> {
        if !self.storage.is_initialized() {
            return Ok(VaultStatus {
                initialized: false,
                locked: true,
                credential_count: 0,
                healthy_count: 0,
                warning_count: 0,
                error_count: 0,
                last_unlock: None,
            });
        }

        let stats = self.storage.get_health_stats()?;

        Ok(VaultStatus {
            initialized: true,
            locked: !self.unlocked,
            credential_count: stats.total,
            healthy_count: stats.healthy,
            warning_count: stats.expiring,
            error_count: stats.error,
            last_unlock: Some(Utc::now()), // TODO: track actual unlock time
        })
    }

    /// Store a credential
    pub fn set(
        &mut self,
        provider: &str,
        value: &str,
        credential_type: CredentialType,
        label: Option<&str>,
    ) -> Result<Credential> {
        self.ensure_unlocked()?;

        // Encrypt the value
        let encrypted = self.crypto.encrypt(value.as_bytes(), &self.get_key()?)?;

        // Create credential
        let mut cred = Credential::new(provider, credential_type);
        if let Some(l) = label {
            cred = cred.with_label(l);
        }

        // Store
        self.storage.store_credential(&cred, &encrypted)?;

        self.audit.log(
            "set",
            Some(&cred.id),
            Some(provider),
            "success",
            label,
        )?;

        Ok(cred)
    }

    /// Get a credential value
    pub fn get(&mut self, provider: &str) -> Result<String> {
        self.ensure_unlocked()?;

        let (cred, encrypted) = self.storage.get_credential(provider)?;

        // Decrypt
        let decrypted = self.crypto.decrypt(&encrypted, &self.get_key()?)?;
        let value = String::from_utf8(decrypted)?;

        // Update last used
        self.storage.update_last_used(&cred.id)?;

        self.audit.log(
            "get",
            Some(&cred.id),
            Some(provider),
            "success",
            None,
        )?;

        Ok(value)
    }

    /// List all credentials (without values)
    pub fn list(&self) -> Result<Vec<Credential>> {
        if !self.storage.is_initialized() {
            return Ok(vec![]);
        }
        self.storage.list_credentials()
    }

    /// Delete a credential
    pub fn delete(&mut self, provider: &str) -> Result<()> {
        self.ensure_unlocked()?;

        let cred = self.storage.get_credential_metadata(provider)?;
        self.storage.delete_credential(provider)?;

        self.audit.log(
            "delete",
            Some(&cred.id),
            Some(provider),
            "success",
            None,
        )?;

        Ok(())
    }

    /// Update health status for a credential
    pub fn update_health(&mut self, provider: &str, status: HealthStatus) -> Result<()> {
        self.ensure_unlocked()?;
        self.storage.update_health(provider, status)?;
        Ok(())
    }

    /// Get credentials that are expiring soon
    pub fn get_expiring(&self, days: i64) -> Result<Vec<Credential>> {
        if !self.storage.is_initialized() {
            return Ok(vec![]);
        }
        self.storage.get_expiring_credentials(days)
    }

    fn ensure_unlocked(&self) -> Result<()> {
        if !self.unlocked {
            anyhow::bail!("Vault is locked. Run 'ks unlock' first.");
        }
        Ok(())
    }

    fn get_key(&self) -> Result<Vec<u8>> {
        self.keychain.get_master_key()
    }
}
