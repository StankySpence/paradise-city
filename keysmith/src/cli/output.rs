//! Output formatting for CLI

use colored::*;

use crate::vault::{Credential, HealthStatus, VaultStatus};

/// Output format options
#[derive(Debug, Clone, Copy, Default)]
pub enum OutputFormat {
    #[default]
    Human,
    Json,
    Raw,
}

impl std::str::FromStr for OutputFormat {
    type Err = anyhow::Error;

    fn from_str(s: &str) -> Result<Self, Self::Err> {
        match s.to_lowercase().as_str() {
            "human" | "h" => Ok(Self::Human),
            "json" | "j" => Ok(Self::Json),
            "raw" | "r" => Ok(Self::Raw),
            _ => anyhow::bail!("Unknown format: {}. Use: human, json, or raw", s),
        }
    }
}

/// Format vault status for display
pub fn format_status(status: &VaultStatus, format: OutputFormat) -> String {
    match format {
        OutputFormat::Json => serde_json::to_string_pretty(status).unwrap_or_default(),
        OutputFormat::Raw => format!(
            "initialized={} locked={} credentials={}",
            status.initialized, status.locked, status.credential_count
        ),
        OutputFormat::Human => {
            let mut lines = vec![];

            let init_status = if status.initialized {
                "Initialized".green()
            } else {
                "Not initialized".red()
            };

            let lock_status = if status.locked {
                "Locked".yellow()
            } else {
                "Unlocked".green()
            };

            lines.push(format!("Vault: {} | {}", init_status, lock_status));

            if status.initialized {
                lines.push(format!(
                    "Credentials: {} total",
                    status.credential_count.to_string().cyan()
                ));

                if status.credential_count > 0 {
                    let health_line = format!(
                        "  {} healthy | {} warning | {} error",
                        status.healthy_count.to_string().green(),
                        status.warning_count.to_string().yellow(),
                        status.error_count.to_string().red()
                    );
                    lines.push(health_line);
                }
            }

            lines.join("\n")
        }
    }
}

/// Format credential list for display
pub fn format_credentials(creds: &[Credential], format: OutputFormat) -> String {
    match format {
        OutputFormat::Json => serde_json::to_string_pretty(creds).unwrap_or_default(),
        OutputFormat::Raw => creds
            .iter()
            .map(|c| c.provider.clone())
            .collect::<Vec<_>>()
            .join("\n"),
        OutputFormat::Human => {
            if creds.is_empty() {
                return "No credentials stored".yellow().to_string();
            }

            let mut lines = vec![format!(
                "{:<20} {:<12} {:<10} {}",
                "PROVIDER".bold(),
                "TYPE".bold(),
                "HEALTH".bold(),
                "LABEL".bold()
            )];

            for cred in creds {
                let health = format_health(&cred.health_status);
                let label = cred.label.as_deref().unwrap_or("-");
                lines.push(format!(
                    "{:<20} {:<12} {:<10} {}",
                    cred.provider.cyan(),
                    cred.credential_type.to_string(),
                    health,
                    label.dimmed()
                ));
            }

            lines.join("\n")
        }
    }
}

/// Format a single credential for display
pub fn format_credential(cred: &Credential, format: OutputFormat) -> String {
    match format {
        OutputFormat::Json => serde_json::to_string_pretty(cred).unwrap_or_default(),
        OutputFormat::Raw => cred.provider.clone(),
        OutputFormat::Human => {
            let mut lines = vec![];

            lines.push(format!("Provider: {}", cred.provider.cyan()));
            lines.push(format!("Type: {}", cred.credential_type));
            lines.push(format!("Health: {}", format_health(&cred.health_status)));

            if let Some(label) = &cred.label {
                lines.push(format!("Label: {}", label));
            }

            lines.push(format!("Created: {}", cred.created_at.format("%Y-%m-%d %H:%M")));
            lines.push(format!("Updated: {}", cred.updated_at.format("%Y-%m-%d %H:%M")));

            if let Some(last_used) = cred.last_used_at {
                lines.push(format!("Last used: {}", last_used.format("%Y-%m-%d %H:%M")));
            }

            if let Some(expires) = cred.expires_at {
                let expires_str = if expires < chrono::Utc::now() {
                    expires.format("%Y-%m-%d").to_string().red().to_string()
                } else {
                    expires.format("%Y-%m-%d").to_string()
                };
                lines.push(format!("Expires: {}", expires_str));
            }

            lines.join("\n")
        }
    }
}

/// Format health status with color
fn format_health(status: &HealthStatus) -> ColoredString {
    match status {
        HealthStatus::Healthy => "healthy".green(),
        HealthStatus::Expiring => "expiring".yellow(),
        HealthStatus::Expired => "expired".red(),
        HealthStatus::Revoked => "revoked".red(),
        HealthStatus::Unknown => "unknown".dimmed(),
        HealthStatus::Error(_) => "error".red(),
    }
}

/// Format expiring credentials warning
pub fn format_expiring(creds: &[Credential], days: i64, format: OutputFormat) -> String {
    match format {
        OutputFormat::Json => serde_json::to_string_pretty(creds).unwrap_or_default(),
        OutputFormat::Raw => creds
            .iter()
            .map(|c| {
                let expires = c
                    .expires_at
                    .map(|e| e.format("%Y-%m-%d").to_string())
                    .unwrap_or_default();
                format!("{}\t{}", c.provider, expires)
            })
            .collect::<Vec<_>>()
            .join("\n"),
        OutputFormat::Human => {
            if creds.is_empty() {
                return format!("No credentials expiring in the next {} days", days)
                    .green()
                    .to_string();
            }

            let mut lines = vec![format!(
                "{} credential(s) expiring within {} days:",
                creds.len().to_string().yellow(),
                days
            )];

            for cred in creds {
                if let Some(expires) = cred.expires_at {
                    let days_left = (expires - chrono::Utc::now()).num_days();
                    let days_str = if days_left < 0 {
                        "EXPIRED".red().to_string()
                    } else if days_left == 0 {
                        "TODAY".red().to_string()
                    } else if days_left <= 3 {
                        format!("{} days", days_left).red().to_string()
                    } else {
                        format!("{} days", days_left).yellow().to_string()
                    };

                    lines.push(format!("  {} - {}", cred.provider.cyan(), days_str));
                }
            }

            lines.join("\n")
        }
    }
}

/// Print success message
pub fn success(msg: &str) {
    println!("{} {}", "✓".green(), msg);
}

/// Print error message
pub fn error(msg: &str) {
    eprintln!("{} {}", "✗".red(), msg);
}

/// Print warning message
pub fn warn(msg: &str) {
    println!("{} {}", "⚠".yellow(), msg);
}

/// Print info message
pub fn info(msg: &str) {
    println!("{} {}", "ℹ".blue(), msg);
}
