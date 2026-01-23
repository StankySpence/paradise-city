//! Audit logging module
//!
//! Records all credential access and operations for security auditing.

use chrono::Utc;
use serde::{Deserialize, Serialize};
use std::fs::{File, OpenOptions};
use std::io::{BufRead, BufReader, Write};
use std::path::PathBuf;

use crate::Result;

/// A single audit log entry
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AuditEntry {
    pub timestamp: String,
    pub action: String,
    pub credential_id: Option<String>,
    pub provider: Option<String>,
    pub result: String,
    pub context: Option<String>,
    pub agent: Option<String>,
}

/// Audit log manager
pub struct AuditLog {
    path: PathBuf,
}

impl AuditLog {
    pub fn new(path: PathBuf) -> Self {
        Self { path }
    }

    /// Log an action
    pub fn log(
        &self,
        action: &str,
        credential_id: Option<&str>,
        provider: Option<&str>,
        result: &str,
        context: Option<&str>,
    ) -> Result<()> {
        let entry = AuditEntry {
            timestamp: Utc::now().to_rfc3339(),
            action: action.to_string(),
            credential_id: credential_id.map(String::from),
            provider: provider.map(String::from),
            result: result.to_string(),
            context: context.map(String::from),
            agent: std::env::var("KEYSMITH_AGENT").ok(),
        };

        let mut file = OpenOptions::new()
            .create(true)
            .append(true)
            .open(&self.path)?;

        writeln!(file, "{}", serde_json::to_string(&entry)?)?;

        Ok(())
    }

    /// Read recent log entries
    pub fn read_recent(&self, count: usize) -> Result<Vec<AuditEntry>> {
        if !self.path.exists() {
            return Ok(vec![]);
        }

        let file = File::open(&self.path)?;
        let reader = BufReader::new(file);

        let entries: Vec<AuditEntry> = reader
            .lines()
            .filter_map(|line| line.ok())
            .filter_map(|line| serde_json::from_str(&line).ok())
            .collect();

        // Return last N entries
        let start = entries.len().saturating_sub(count);
        Ok(entries[start..].to_vec())
    }

    /// Get entries for a specific credential
    pub fn get_credential_history(&self, credential_id: &str) -> Result<Vec<AuditEntry>> {
        if !self.path.exists() {
            return Ok(vec![]);
        }

        let file = File::open(&self.path)?;
        let reader = BufReader::new(file);

        let entries: Vec<AuditEntry> = reader
            .lines()
            .filter_map(|line| line.ok())
            .filter_map(|line| serde_json::from_str(&line).ok())
            .filter(|entry: &AuditEntry| {
                entry.credential_id.as_deref() == Some(credential_id)
            })
            .collect();

        Ok(entries)
    }

    /// Clear old entries (keep last N)
    pub fn rotate(&self, keep: usize) -> Result<()> {
        if !self.path.exists() {
            return Ok(());
        }

        let file = File::open(&self.path)?;
        let reader = BufReader::new(file);

        let entries: Vec<String> = reader.lines().filter_map(|l| l.ok()).collect();

        if entries.len() <= keep {
            return Ok(());
        }

        let start = entries.len() - keep;
        let mut file = File::create(&self.path)?;

        for entry in &entries[start..] {
            writeln!(file, "{}", entry)?;
        }

        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[test]
    fn test_log_and_read() {
        let dir = tempdir().unwrap();
        let path = dir.path().join("audit.log");
        let audit = AuditLog::new(path);

        audit
            .log("get", Some("cred-1"), Some("github"), "success", None)
            .unwrap();
        audit
            .log("set", Some("cred-2"), Some("openai"), "success", Some("new key"))
            .unwrap();

        let entries = audit.read_recent(10).unwrap();
        assert_eq!(entries.len(), 2);
        assert_eq!(entries[0].action, "get");
        assert_eq!(entries[1].action, "set");
    }

    #[test]
    fn test_rotate() {
        let dir = tempdir().unwrap();
        let path = dir.path().join("audit.log");
        let audit = AuditLog::new(path);

        for i in 0..10 {
            audit
                .log("get", Some(&format!("cred-{}", i)), None, "success", None)
                .unwrap();
        }

        audit.rotate(5).unwrap();

        let entries = audit.read_recent(100).unwrap();
        assert_eq!(entries.len(), 5);
    }
}
