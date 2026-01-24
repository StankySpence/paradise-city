#!/usr/bin/env python3
"""
Memory Building Configuration

Configures Cognee for local Ollama usage.

Usage:
    python memory/config.py --check
    python memory/config.py --show
"""

import argparse
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class CogneeConfig:
    """Configuration for Cognee with Ollama."""

    # LLM settings
    llm_provider: str = "ollama"
    llm_model: str = "llama3.2:3b"  # Available locally, upgrade to 8b+ for quality
    llm_endpoint: str = "http://localhost:11434/v1"
    llm_api_key: str = "ollama"

    # Embedding settings
    embedding_provider: str = "ollama"
    embedding_model: str = "nomic-embed-text"
    embedding_dimensions: int = 768
    huggingface_tokenizer: str = "nomic-ai/nomic-embed-text-v1"  # Required by Cognee

    # Storage paths
    data_dir: Path = Path.home() / ".autonomous" / "paradise-city" / "memory"

    # Performance
    chunk_size: int = 4096
    max_concurrent: int = 4

    def to_env(self) -> dict[str, str]:
        """Convert to environment variables for Cognee."""
        return {
            "LLM_PROVIDER": self.llm_provider,
            "LLM_MODEL": self.llm_model,
            "LLM_ENDPOINT": self.llm_endpoint,
            "LLM_API_KEY": self.llm_api_key,
            "EMBEDDING_PROVIDER": self.embedding_provider,
            "EMBEDDING_MODEL": self.embedding_model,
            "EMBEDDING_DIMENSIONS": str(self.embedding_dimensions),
            "HUGGINGFACE_TOKENIZER": self.huggingface_tokenizer,
        }

    def apply(self) -> None:
        """Apply configuration to environment."""
        for key, value in self.to_env().items():
            os.environ[key] = value


def get_config() -> CogneeConfig:
    """Get configuration, checking for overrides in environment."""
    config = CogneeConfig()

    # Allow environment overrides
    if os.getenv("LLM_MODEL"):
        config.llm_model = os.getenv("LLM_MODEL")
    if os.getenv("LLM_ENDPOINT"):
        config.llm_endpoint = os.getenv("LLM_ENDPOINT")
    if os.getenv("EMBEDDING_MODEL"):
        config.embedding_model = os.getenv("EMBEDDING_MODEL")

    return config


def check_ollama() -> tuple[bool, str]:
    """
    Check if Ollama is running and has required models.

    Returns:
        (success, message)
    """
    config = get_config()

    # Check Ollama is running
    try:
        result = subprocess.run(
            ["ollama", "list"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode != 0:
            return False, "Ollama not running. Start with: ollama serve"
    except FileNotFoundError:
        return False, "Ollama not installed. Install from: https://ollama.ai"
    except subprocess.TimeoutExpired:
        return False, "Ollama not responding"

    models_output = result.stdout

    # Check for required models
    missing = []
    required_models = [config.llm_model, config.embedding_model]

    for model in required_models:
        # Handle model:tag format
        model_base = model.split(":")[0]
        if model_base not in models_output and model not in models_output:
            missing.append(model)

    if missing:
        pull_cmds = " && ".join([f"ollama pull {m}" for m in missing])
        return False, f"Missing models. Run: {pull_cmds}"

    return True, f"Ollama ready with {config.llm_model} and {config.embedding_model}"


def ensure_data_dir() -> Path:
    """Ensure data directory exists."""
    config = get_config()
    config.data_dir.mkdir(parents=True, exist_ok=True)
    return config.data_dir


def main():
    parser = argparse.ArgumentParser(description="Memory Building Configuration")
    parser.add_argument("--check", action="store_true", help="Check Ollama status")
    parser.add_argument("--show", action="store_true", help="Show configuration")
    args = parser.parse_args()

    config = get_config()

    if args.show:
        print("Memory Building Configuration")
        print("=" * 40)
        for key, value in config.to_env().items():
            print(f"  {key}={value}")
        print(f"  DATA_DIR={config.data_dir}")
        return

    if args.check:
        success, message = check_ollama()
        if success:
            print(f"✓ {message}")
            sys.exit(0)
        else:
            print(f"✗ {message}")
            sys.exit(1)

    # Default: show help
    parser.print_help()


if __name__ == "__main__":
    main()
