//! CLI command definitions and implementations

use clap::{Parser, Subcommand};
use dialoguer::Password;
use std::io::{self, BufRead, IsTerminal};
use std::path::PathBuf;

use super::output::{self, OutputFormat};
use crate::health::HealthChecker;
use crate::vault::{CredentialType, Vault};
use crate::Result;

/// Keysmith - Secure credential identity layer for the agentic future
#[derive(Parser)]
#[command(name = "ks")]
#[command(author, version, about, long_about = None)]
pub struct Cli {
    /// Vault directory path
    #[arg(long, env = "KEYSMITH_PATH")]
    pub path: Option<PathBuf>,

    /// Output format: human, json, or raw
    #[arg(short, long, default_value = "human")]
    pub format: String,

    #[command(subcommand)]
    pub command: Commands,
}

#[derive(Subcommand)]
pub enum Commands {
    /// Initialize a new vault
    Init,

    /// Show vault status
    Status,

    /// Unlock the vault
    Unlock,

    /// Lock the vault
    Lock,

    /// Get a credential value
    Get {
        /// Provider name (e.g., anthropic, github)
        provider: String,
    },

    /// Set a credential value
    Set {
        /// Provider name (e.g., anthropic, github)
        provider: String,

        /// Credential type (api_key, oauth_token, password)
        #[arg(short = 't', long, default_value = "api_key")]
        credential_type: String,

        /// Optional label for the credential
        #[arg(short, long)]
        label: Option<String>,

        /// Read value from argument instead of stdin/prompt
        #[arg(short, long)]
        value: Option<String>,
    },

    /// List all credentials
    List,

    /// Delete a credential
    Delete {
        /// Provider name to delete
        provider: String,

        /// Skip confirmation prompt
        #[arg(short, long)]
        force: bool,
    },

    /// Show credential details
    Show {
        /// Provider name
        provider: String,
    },

    /// Check health of credentials
    Health {
        /// Specific provider to check (optional)
        provider: Option<String>,
    },

    /// Show credentials expiring soon
    Expiring {
        /// Number of days to look ahead
        #[arg(short, long, default_value = "30")]
        days: i64,
    },

    /// Import credentials from file
    Import {
        /// Path to import file (JSON format)
        file: PathBuf,
    },

    /// Export credentials to file
    Export {
        /// Path to export file
        #[arg(short, long)]
        output: Option<PathBuf>,
    },

    /// Manage provider specifications
    Providers {
        #[command(subcommand)]
        command: ProvidersCommands,
    },
}

#[derive(Subcommand)]
pub enum ProvidersCommands {
    /// List known providers
    List,

    /// Show provider specification
    Show {
        /// Provider ID
        id: String,
    },

    /// Add a custom provider specification
    Add {
        /// Path to provider spec file (TOML)
        file: PathBuf,
    },
}

impl Cli {
    /// Execute the CLI command
    pub async fn run(self) -> Result<()> {
        let vault_path = self.path.unwrap_or_else(crate::default_vault_path);
        let format: OutputFormat = self.format.parse()?;

        match self.command {
            Commands::Init => cmd_init(vault_path).await,
            Commands::Status => cmd_status(vault_path, format).await,
            Commands::Unlock => cmd_unlock(vault_path).await,
            Commands::Lock => cmd_lock(vault_path).await,
            Commands::Get { provider } => cmd_get(vault_path, &provider).await,
            Commands::Set {
                provider,
                credential_type,
                label,
                value,
            } => cmd_set(vault_path, &provider, &credential_type, label, value).await,
            Commands::List => cmd_list(vault_path, format).await,
            Commands::Delete { provider, force } => cmd_delete(vault_path, &provider, force).await,
            Commands::Show { provider } => cmd_show(vault_path, &provider, format).await,
            Commands::Health { provider } => cmd_health(vault_path, provider, format).await,
            Commands::Expiring { days } => cmd_expiring(vault_path, days, format).await,
            Commands::Import { file } => cmd_import(vault_path, file).await,
            Commands::Export { output } => cmd_export(vault_path, output).await,
            Commands::Providers { command } => cmd_providers(vault_path, command, format).await,
        }
    }
}

async fn cmd_init(path: PathBuf) -> Result<()> {
    let mut vault = Vault::open(path)?;

    if vault.is_initialized() {
        output::warn("Vault already initialized");
        return Ok(());
    }

    vault.init()?;
    output::success("Vault initialized. Master key stored in Keychain.");
    output::info("Use 'ks set <provider>' to add credentials.");

    Ok(())
}

async fn cmd_status(path: PathBuf, format: OutputFormat) -> Result<()> {
    let vault = Vault::open(path)?;
    let status = vault.status()?;
    println!("{}", output::format_status(&status, format));
    Ok(())
}

async fn cmd_unlock(path: PathBuf) -> Result<()> {
    let mut vault = Vault::open(path)?;

    if !vault.is_initialized() {
        output::error("Vault not initialized. Run 'ks init' first.");
        return Ok(());
    }

    vault.unlock()?;
    output::success("Vault unlocked");
    Ok(())
}

async fn cmd_lock(path: PathBuf) -> Result<()> {
    let mut vault = Vault::open(path)?;
    vault.lock()?;
    output::success("Vault locked");
    Ok(())
}

async fn cmd_get(path: PathBuf, provider: &str) -> Result<()> {
    let mut vault = Vault::open(path)?;

    if !vault.is_initialized() {
        anyhow::bail!("Vault not initialized. Run 'ks init' first.");
    }

    let value = vault.get(provider)?;
    // Output raw value only (for use in scripts/apiKeyHelper)
    print!("{}", value);

    Ok(())
}

async fn cmd_set(
    path: PathBuf,
    provider: &str,
    credential_type: &str,
    label: Option<String>,
    value: Option<String>,
) -> Result<()> {
    let mut vault = Vault::open(path)?;

    if !vault.is_initialized() {
        anyhow::bail!("Vault not initialized. Run 'ks init' first.");
    }

    let cred_type: CredentialType = credential_type.parse()?;

    // Get value from: argument, stdin (if piped), or prompt
    let secret = if let Some(v) = value {
        v
    } else if !io::stdin().is_terminal() {
        // Read from piped stdin
        let stdin = io::stdin();
        let mut line = String::new();
        stdin.lock().read_line(&mut line)?;
        line.trim().to_string()
    } else {
        // Interactive prompt
        Password::new()
            .with_prompt(format!("Enter {} for {}", credential_type, provider))
            .interact()?
    };

    if secret.is_empty() {
        anyhow::bail!("Credential value cannot be empty");
    }

    vault.set(provider, &secret, cred_type, label.as_deref())?;
    output::success(&format!("Credential stored for {}", provider));

    Ok(())
}

async fn cmd_list(path: PathBuf, format: OutputFormat) -> Result<()> {
    let vault = Vault::open(path)?;

    if !vault.is_initialized() {
        output::warn("Vault not initialized. Run 'ks init' first.");
        return Ok(());
    }

    let creds = vault.list()?;
    println!("{}", output::format_credentials(&creds, format));
    Ok(())
}

async fn cmd_delete(path: PathBuf, provider: &str, force: bool) -> Result<()> {
    let mut vault = Vault::open(path)?;

    if !vault.is_initialized() {
        anyhow::bail!("Vault not initialized");
    }

    if !force {
        let confirm: bool = dialoguer::Confirm::new()
            .with_prompt(format!("Delete credential for {}?", provider))
            .default(false)
            .interact()?;

        if !confirm {
            output::info("Cancelled");
            return Ok(());
        }
    }

    vault.delete(provider)?;
    output::success(&format!("Deleted credential for {}", provider));
    Ok(())
}

async fn cmd_show(path: PathBuf, provider: &str, format: OutputFormat) -> Result<()> {
    let vault = Vault::open(path)?;

    if !vault.is_initialized() {
        anyhow::bail!("Vault not initialized");
    }

    // Get metadata only (not the actual secret)
    let creds = vault.list()?;
    let cred = creds
        .iter()
        .find(|c| c.provider == provider)
        .ok_or_else(|| anyhow::anyhow!("No credential found for {}", provider))?;

    println!("{}", output::format_credential(cred, format));
    Ok(())
}

async fn cmd_health(path: PathBuf, provider: Option<String>, format: OutputFormat) -> Result<()> {
    let mut vault = Vault::open(path)?;

    if !vault.is_initialized() {
        anyhow::bail!("Vault not initialized");
    }

    let checker = HealthChecker::new();

    if let Some(provider) = provider {
        // Check single provider
        output::info(&format!("Checking {}...", provider));
        let value = vault.get(&provider)?;
        let status = checker.check(&provider, &value).await?;
        vault.update_health(&provider, status.clone())?;

        match &status {
            crate::vault::HealthStatus::Healthy => {
                output::success(&format!("{} is healthy", provider))
            }
            crate::vault::HealthStatus::Error(e) => {
                output::error(&format!("{} has error: {}", provider, e))
            }
            _ => output::warn(&format!("{} status: {}", provider, status)),
        }
    } else {
        // Check all providers
        let creds = vault.list()?;
        output::info(&format!("Checking {} credentials...", creds.len()));

        for cred in &creds {
            let value = vault.get(&cred.provider)?;
            let status = checker.check(&cred.provider, &value).await?;
            vault.update_health(&cred.provider, status)?;
        }

        // Show updated list
        let updated_creds = vault.list()?;
        println!("{}", output::format_credentials(&updated_creds, format));
    }

    Ok(())
}

async fn cmd_expiring(path: PathBuf, days: i64, format: OutputFormat) -> Result<()> {
    let vault = Vault::open(path)?;

    if !vault.is_initialized() {
        anyhow::bail!("Vault not initialized");
    }

    let creds = vault.get_expiring(days)?;
    println!("{}", output::format_expiring(&creds, days, format));
    Ok(())
}

async fn cmd_import(path: PathBuf, file: PathBuf) -> Result<()> {
    let mut vault = Vault::open(path)?;

    if !vault.is_initialized() {
        anyhow::bail!("Vault not initialized. Run 'ks init' first.");
    }

    let content = std::fs::read_to_string(&file)?;

    // Support simple JSON format: {"provider": "value", ...}
    let data: serde_json::Value = serde_json::from_str(&content)?;

    let obj = data
        .as_object()
        .ok_or_else(|| anyhow::anyhow!("Import file must be a JSON object"))?;

    let mut count = 0;
    for (provider, value) in obj {
        let secret = value
            .as_str()
            .ok_or_else(|| anyhow::anyhow!("Value for {} must be a string", provider))?;

        vault.set(provider, secret, CredentialType::ApiKey, None)?;
        count += 1;
    }

    output::success(&format!("Imported {} credentials", count));
    Ok(())
}

async fn cmd_export(path: PathBuf, output_path: Option<PathBuf>) -> Result<()> {
    let mut vault = Vault::open(path)?;

    if !vault.is_initialized() {
        anyhow::bail!("Vault not initialized");
    }

    let creds = vault.list()?;
    let mut export_data = serde_json::Map::new();

    for cred in creds {
        let value = vault.get(&cred.provider)?;
        export_data.insert(cred.provider, serde_json::Value::String(value));
    }

    let json = serde_json::to_string_pretty(&serde_json::Value::Object(export_data))?;

    if let Some(path) = output_path {
        std::fs::write(&path, &json)?;
        output::success(&format!("Exported to {}", path.display()));
    } else {
        println!("{}", json);
    }

    Ok(())
}

async fn cmd_providers(path: PathBuf, command: ProvidersCommands, format: OutputFormat) -> Result<()> {
    let providers_dir = path.join("providers");

    match command {
        ProvidersCommands::List => {
            let builtin = crate::providers::list_builtin();
            let custom = crate::providers::list_custom(&providers_dir)?;

            match format {
                OutputFormat::Json => {
                    let all: Vec<_> = builtin.iter().chain(custom.iter()).collect();
                    println!("{}", serde_json::to_string_pretty(&all)?);
                }
                OutputFormat::Raw => {
                    for p in builtin.iter().chain(custom.iter()) {
                        println!("{}", p.id);
                    }
                }
                OutputFormat::Human => {
                    println!("{}", "Built-in Providers:".bold());
                    for p in &builtin {
                        println!("  {} - {}", p.id.cyan(), p.name);
                    }
                    if !custom.is_empty() {
                        println!("\n{}", "Custom Providers:".bold());
                        for p in &custom {
                            println!("  {} - {}", p.id.cyan(), p.name);
                        }
                    }
                }
            }
        }
        ProvidersCommands::Show { id } => {
            let spec = crate::providers::get_spec(&id, &providers_dir)?;
            println!("{}", toml::to_string_pretty(&spec)?);
        }
        ProvidersCommands::Add { file } => {
            std::fs::create_dir_all(&providers_dir)?;
            let content = std::fs::read_to_string(&file)?;
            let spec: crate::providers::ProviderSpec = toml::from_str(&content)?;
            let dest = providers_dir.join(format!("{}.toml", spec.provider.id));
            std::fs::copy(&file, &dest)?;
            output::success(&format!("Added provider spec for {}", spec.provider.name));
        }
    }

    Ok(())
}

use colored::Colorize;
