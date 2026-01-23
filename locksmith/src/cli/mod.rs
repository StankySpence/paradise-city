//! CLI interface module
//!
//! Provides the command-line interface for Keysmith.

mod commands;
mod output;

pub use commands::Cli;
pub use output::OutputFormat;
