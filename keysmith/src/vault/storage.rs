//! SQLCipher storage backend
//!
//! Encrypted SQLite database for credential storage.

use chrono::{DateTime, Utc};
use rusqlite::{params, Connection, OptionalExtension};

use super::{Credential, CredentialType, HealthStatus};
use crate::Result;

/// Health statistics
#[derive(Debug, Default)]
pub struct HealthStats {
    pub total: usize,
    pub healthy: usize,
    pub expiring: usize,
    pub expired: usize,
    pub error: usize,
    pub unknown: usize,
}

/// SQLCipher storage backend
pub struct Storage {
    conn: Option<Connection>,
}

impl Storage {
    /// Create an uninitialized storage (placeholder)
    pub fn new_uninit() -> Self {
        Self { conn: None }
    }

    /// Open or create a database at the given path with encryption key
    pub fn open(path: &std::path::Path, key: &[u8]) -> Result<Self> {
        let conn = Connection::open(path)?;

        // Set encryption key for SQLCipher
        let key_hex = hex::encode(key);
        conn.pragma_update(None, "key", &format!("x'{}'", key_hex))?;

        // Verify we can read the database
        conn.pragma_query(None, "cipher_version", |_| Ok(()))?;

        Ok(Self { conn: Some(conn) })
    }

    /// Initialize database schema
    pub fn init_schema(&self) -> Result<()> {
        let conn = self.conn()?;

        conn.execute_batch(
            r#"
            CREATE TABLE IF NOT EXISTS credentials (
                id TEXT PRIMARY KEY,
                provider TEXT NOT NULL UNIQUE,
                credential_type TEXT NOT NULL,
                encrypted_value BLOB NOT NULL,
                label TEXT,
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL,
                last_used_at INTEGER,
                expires_at INTEGER,
                health_status TEXT DEFAULT 'unknown',
                last_health_check INTEGER,
                health_error TEXT,
                metadata TEXT
            );

            CREATE TABLE IF NOT EXISTS providers (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                spec TEXT NOT NULL,
                updated_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS health_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                credential_id TEXT NOT NULL,
                timestamp INTEGER NOT NULL,
                status TEXT NOT NULL,
                latency_ms INTEGER,
                error TEXT,
                FOREIGN KEY (credential_id) REFERENCES credentials(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS goals (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                created_at INTEGER NOT NULL,
                archived INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS goal_credentials (
                goal_id TEXT NOT NULL,
                credential_id TEXT NOT NULL,
                required INTEGER DEFAULT 1,
                PRIMARY KEY (goal_id, credential_id),
                FOREIGN KEY (goal_id) REFERENCES goals(id) ON DELETE CASCADE,
                FOREIGN KEY (credential_id) REFERENCES credentials(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_credentials_provider ON credentials(provider);
            CREATE INDEX IF NOT EXISTS idx_credentials_health ON credentials(health_status);
            CREATE INDEX IF NOT EXISTS idx_health_history_cred ON health_history(credential_id);
            CREATE INDEX IF NOT EXISTS idx_health_history_time ON health_history(timestamp);
            "#,
        )?;

        Ok(())
    }

    /// Check if storage is initialized
    pub fn is_initialized(&self) -> bool {
        self.conn.is_some()
    }

    /// Close the database connection
    pub fn close(&mut self) {
        self.conn = None;
    }

    /// Store a credential
    pub fn store_credential(&self, cred: &Credential, encrypted_value: &[u8]) -> Result<()> {
        let conn = self.conn()?;

        // Check if provider already exists
        let existing: Option<String> = conn
            .query_row(
                "SELECT id FROM credentials WHERE provider = ?1",
                [&cred.provider],
                |row| row.get(0),
            )
            .optional()?;

        if let Some(existing_id) = existing {
            // Update existing
            conn.execute(
                r#"
                UPDATE credentials SET
                    credential_type = ?1,
                    encrypted_value = ?2,
                    label = ?3,
                    updated_at = ?4,
                    expires_at = ?5,
                    metadata = ?6
                WHERE id = ?7
                "#,
                params![
                    cred.credential_type.to_string(),
                    encrypted_value,
                    cred.label,
                    cred.updated_at.timestamp(),
                    cred.expires_at.map(|t| t.timestamp()),
                    cred.metadata.as_ref().map(|m| m.to_string()),
                    existing_id,
                ],
            )?;
        } else {
            // Insert new
            conn.execute(
                r#"
                INSERT INTO credentials (
                    id, provider, credential_type, encrypted_value, label,
                    created_at, updated_at, expires_at, metadata
                ) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9)
                "#,
                params![
                    cred.id,
                    cred.provider,
                    cred.credential_type.to_string(),
                    encrypted_value,
                    cred.label,
                    cred.created_at.timestamp(),
                    cred.updated_at.timestamp(),
                    cred.expires_at.map(|t| t.timestamp()),
                    cred.metadata.as_ref().map(|m| m.to_string()),
                ],
            )?;
        }

        Ok(())
    }

    /// Get a credential by provider
    pub fn get_credential(&self, provider: &str) -> Result<(Credential, Vec<u8>)> {
        let conn = self.conn()?;

        let row = conn.query_row(
            r#"
            SELECT id, provider, credential_type, encrypted_value, label,
                   created_at, updated_at, last_used_at, expires_at,
                   health_status, last_health_check, metadata
            FROM credentials WHERE provider = ?1
            "#,
            [provider],
            |row| {
                Ok((
                    row.get::<_, String>(0)?,
                    row.get::<_, String>(1)?,
                    row.get::<_, String>(2)?,
                    row.get::<_, Vec<u8>>(3)?,
                    row.get::<_, Option<String>>(4)?,
                    row.get::<_, i64>(5)?,
                    row.get::<_, i64>(6)?,
                    row.get::<_, Option<i64>>(7)?,
                    row.get::<_, Option<i64>>(8)?,
                    row.get::<_, Option<String>>(9)?,
                    row.get::<_, Option<i64>>(10)?,
                    row.get::<_, Option<String>>(11)?,
                ))
            },
        )?;

        let cred = Credential {
            id: row.0,
            provider: row.1,
            credential_type: row.2.parse()?,
            label: row.4,
            created_at: DateTime::from_timestamp(row.5, 0)
                .unwrap_or_else(Utc::now),
            updated_at: DateTime::from_timestamp(row.6, 0)
                .unwrap_or_else(Utc::now),
            last_used_at: row.7.and_then(|t| DateTime::from_timestamp(t, 0)),
            expires_at: row.8.and_then(|t| DateTime::from_timestamp(t, 0)),
            health_status: row
                .9
                .map(|s| parse_health_status(&s))
                .unwrap_or_default(),
            last_health_check: row.10.and_then(|t| DateTime::from_timestamp(t, 0)),
            metadata: row.11.and_then(|s| serde_json::from_str(&s).ok()),
        };

        Ok((cred, row.3))
    }

    /// Get credential metadata only (no encrypted value)
    pub fn get_credential_metadata(&self, provider: &str) -> Result<Credential> {
        let conn = self.conn()?;

        let row = conn.query_row(
            r#"
            SELECT id, provider, credential_type, label,
                   created_at, updated_at, last_used_at, expires_at,
                   health_status, last_health_check, metadata
            FROM credentials WHERE provider = ?1
            "#,
            [provider],
            |row| {
                Ok((
                    row.get::<_, String>(0)?,
                    row.get::<_, String>(1)?,
                    row.get::<_, String>(2)?,
                    row.get::<_, Option<String>>(3)?,
                    row.get::<_, i64>(4)?,
                    row.get::<_, i64>(5)?,
                    row.get::<_, Option<i64>>(6)?,
                    row.get::<_, Option<i64>>(7)?,
                    row.get::<_, Option<String>>(8)?,
                    row.get::<_, Option<i64>>(9)?,
                    row.get::<_, Option<String>>(10)?,
                ))
            },
        )?;

        Ok(Credential {
            id: row.0,
            provider: row.1,
            credential_type: row.2.parse()?,
            label: row.3,
            created_at: DateTime::from_timestamp(row.4, 0)
                .unwrap_or_else(Utc::now),
            updated_at: DateTime::from_timestamp(row.5, 0)
                .unwrap_or_else(Utc::now),
            last_used_at: row.6.and_then(|t| DateTime::from_timestamp(t, 0)),
            expires_at: row.7.and_then(|t| DateTime::from_timestamp(t, 0)),
            health_status: row
                .8
                .map(|s| parse_health_status(&s))
                .unwrap_or_default(),
            last_health_check: row.9.and_then(|t| DateTime::from_timestamp(t, 0)),
            metadata: row.10.and_then(|s| serde_json::from_str(&s).ok()),
        })
    }

    /// List all credentials (without values)
    pub fn list_credentials(&self) -> Result<Vec<Credential>> {
        let conn = self.conn()?;

        let mut stmt = conn.prepare(
            r#"
            SELECT id, provider, credential_type, label,
                   created_at, updated_at, last_used_at, expires_at,
                   health_status, last_health_check, metadata
            FROM credentials ORDER BY provider
            "#,
        )?;

        let creds = stmt
            .query_map([], |row| {
                Ok((
                    row.get::<_, String>(0)?,
                    row.get::<_, String>(1)?,
                    row.get::<_, String>(2)?,
                    row.get::<_, Option<String>>(3)?,
                    row.get::<_, i64>(4)?,
                    row.get::<_, i64>(5)?,
                    row.get::<_, Option<i64>>(6)?,
                    row.get::<_, Option<i64>>(7)?,
                    row.get::<_, Option<String>>(8)?,
                    row.get::<_, Option<i64>>(9)?,
                    row.get::<_, Option<String>>(10)?,
                ))
            })?
            .filter_map(|r| r.ok())
            .map(|row| Credential {
                id: row.0,
                provider: row.1,
                credential_type: row.2.parse().unwrap_or(CredentialType::ApiKey),
                label: row.3,
                created_at: DateTime::from_timestamp(row.4, 0)
                    .unwrap_or_else(Utc::now),
                updated_at: DateTime::from_timestamp(row.5, 0)
                    .unwrap_or_else(Utc::now),
                last_used_at: row.6.and_then(|t| DateTime::from_timestamp(t, 0)),
                expires_at: row.7.and_then(|t| DateTime::from_timestamp(t, 0)),
                health_status: row
                    .8
                    .map(|s| parse_health_status(&s))
                    .unwrap_or_default(),
                last_health_check: row.9.and_then(|t| DateTime::from_timestamp(t, 0)),
                metadata: row.10.and_then(|s| serde_json::from_str(&s).ok()),
            })
            .collect();

        Ok(creds)
    }

    /// Delete a credential
    pub fn delete_credential(&self, provider: &str) -> Result<()> {
        let conn = self.conn()?;
        conn.execute("DELETE FROM credentials WHERE provider = ?1", [provider])?;
        Ok(())
    }

    /// Update last_used_at timestamp
    pub fn update_last_used(&self, id: &str) -> Result<()> {
        let conn = self.conn()?;
        conn.execute(
            "UPDATE credentials SET last_used_at = ?1 WHERE id = ?2",
            params![Utc::now().timestamp(), id],
        )?;
        Ok(())
    }

    /// Update health status
    pub fn update_health(&self, provider: &str, status: HealthStatus) -> Result<()> {
        let conn = self.conn()?;

        let (status_str, error_str) = match &status {
            HealthStatus::Error(e) => ("error".to_string(), Some(e.clone())),
            s => (s.to_string(), None),
        };

        conn.execute(
            r#"
            UPDATE credentials SET
                health_status = ?1,
                health_error = ?2,
                last_health_check = ?3
            WHERE provider = ?4
            "#,
            params![status_str, error_str, Utc::now().timestamp(), provider],
        )?;

        // Record in history
        let cred = self.get_credential_metadata(provider)?;
        conn.execute(
            r#"
            INSERT INTO health_history (credential_id, timestamp, status, error)
            VALUES (?1, ?2, ?3, ?4)
            "#,
            params![cred.id, Utc::now().timestamp(), status_str, error_str],
        )?;

        Ok(())
    }

    /// Get health statistics
    pub fn get_health_stats(&self) -> Result<HealthStats> {
        let conn = self.conn()?;

        let mut stats = HealthStats::default();

        let mut stmt = conn.prepare("SELECT health_status FROM credentials")?;
        let statuses: Vec<String> = stmt
            .query_map([], |row| row.get(0))?
            .filter_map(|r| r.ok())
            .collect();

        stats.total = statuses.len();

        for status in statuses {
            match status.as_str() {
                "healthy" => stats.healthy += 1,
                "expiring" => stats.expiring += 1,
                "expired" => stats.expired += 1,
                "error" => stats.error += 1,
                _ => stats.unknown += 1,
            }
        }

        Ok(stats)
    }

    /// Get credentials expiring within the given number of days
    pub fn get_expiring_credentials(&self, days: i64) -> Result<Vec<Credential>> {
        let conn = self.conn()?;
        let threshold = (Utc::now() + chrono::Duration::days(days)).timestamp();

        let mut stmt = conn.prepare(
            r#"
            SELECT id, provider, credential_type, label,
                   created_at, updated_at, last_used_at, expires_at,
                   health_status, last_health_check, metadata
            FROM credentials
            WHERE expires_at IS NOT NULL AND expires_at <= ?1
            ORDER BY expires_at
            "#,
        )?;

        let creds = stmt
            .query_map([threshold], |row| {
                Ok((
                    row.get::<_, String>(0)?,
                    row.get::<_, String>(1)?,
                    row.get::<_, String>(2)?,
                    row.get::<_, Option<String>>(3)?,
                    row.get::<_, i64>(4)?,
                    row.get::<_, i64>(5)?,
                    row.get::<_, Option<i64>>(6)?,
                    row.get::<_, Option<i64>>(7)?,
                    row.get::<_, Option<String>>(8)?,
                    row.get::<_, Option<i64>>(9)?,
                    row.get::<_, Option<String>>(10)?,
                ))
            })?
            .filter_map(|r| r.ok())
            .map(|row| Credential {
                id: row.0,
                provider: row.1,
                credential_type: row.2.parse().unwrap_or(CredentialType::ApiKey),
                label: row.3,
                created_at: DateTime::from_timestamp(row.4, 0)
                    .unwrap_or_else(Utc::now),
                updated_at: DateTime::from_timestamp(row.5, 0)
                    .unwrap_or_else(Utc::now),
                last_used_at: row.6.and_then(|t| DateTime::from_timestamp(t, 0)),
                expires_at: row.7.and_then(|t| DateTime::from_timestamp(t, 0)),
                health_status: row
                    .8
                    .map(|s| parse_health_status(&s))
                    .unwrap_or_default(),
                last_health_check: row.9.and_then(|t| DateTime::from_timestamp(t, 0)),
                metadata: row.10.and_then(|s| serde_json::from_str(&s).ok()),
            })
            .collect();

        Ok(creds)
    }

    fn conn(&self) -> Result<&Connection> {
        self.conn
            .as_ref()
            .ok_or_else(|| anyhow::anyhow!("Database not initialized"))
    }
}

fn parse_health_status(s: &str) -> HealthStatus {
    match s {
        "healthy" => HealthStatus::Healthy,
        "expiring" => HealthStatus::Expiring,
        "expired" => HealthStatus::Expired,
        "revoked" => HealthStatus::Revoked,
        "unknown" => HealthStatus::Unknown,
        s if s.starts_with("error") => HealthStatus::Error(s.to_string()),
        _ => HealthStatus::Unknown,
    }
}
