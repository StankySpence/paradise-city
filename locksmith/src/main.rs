//! Keysmith CLI - Secure credential identity layer
//!
//! Usage:
//!   ks init           Initialize a new vault
//!   ks get <provider> Get a credential value
//!   ks set <provider> Set a credential value
//!   ks list           List all credentials
//!   ks status         Show vault status
//!   ks health         Check credential health

use clap::Parser;
use keysmith::cli::Cli;
use tracing_subscriber::EnvFilter;

#[tokio::main]
async fn main() {
    // Initialize logging
    tracing_subscriber::fmt()
        .with_env_filter(
            EnvFilter::from_default_env()
                .add_directive("keysmith=info".parse().unwrap())
        )
        .with_target(false)
        .without_time()
        .init();

    // Parse CLI and run
    let cli = Cli::parse();

    if let Err(e) = cli.run().await {
        eprintln!("Error: {}", e);
        std::process::exit(1);
    }
}
