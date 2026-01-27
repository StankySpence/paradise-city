"""
Memory Configuration - Paradise City Memory v2

Configuration for Memory with Ollama integration.
Migrated from memory/config.py with additions for v2.

Usage:
    from memory.core.config import get_config, check_ollama, ensure_data_dir

    config = get_config()
    print(config.data_dir)
    print(config.embedding_model)
"""

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class MemoryConfig:
    """
    Configuration for Memory v2 with Ollama.

    Attributes:
        llm_provider: LLM provider (default: ollama)
        llm_model: LLM model for generation (default: llama3.2:3b)
        llm_endpoint: LLM API endpoint
        llm_api_key: LLM API key (ollama for local)

        embedding_provider: Embedding provider (default: ollama)
        embedding_model: Embedding model (default: nomic-embed-text)
        embedding_dimensions: Embedding vector size (default: 768)

        data_dir: Base directory for memory data
        db_name: SQLite database filename

        chunk_size: Text chunk size for processing
        max_concurrent: Max concurrent operations
        cache_ttl_seconds: Cache time-to-live

        similarity_threshold_reinforce: Threshold for reinforcing existing memory
        similarity_threshold_update: Threshold for updating existing memory
    """

    # LLM settings
    llm_provider: str = "ollama"
    llm_model: str = "llama3.2:3b"
    llm_endpoint: str = "http://localhost:11434/v1"
    llm_api_key: str = "ollama"

    # Embedding settings
    embedding_provider: str = "ollama"
    embedding_model: str = "nomic-embed-text"
    embedding_dimensions: int = 768
    huggingface_tokenizer: str = "nomic-ai/nomic-embed-text-v1"

    # Storage paths
    data_dir: Path = Path.home() / ".autonomous" / "paradise-city" / "memory"
    db_name: str = "memory.db"

    # Performance
    chunk_size: int = 4096
    max_concurrent: int = 4
    cache_ttl_seconds: int = 3600  # 1 hour

    # Smart ingestion thresholds
    similarity_threshold_reinforce: float = 0.92  # >0.92 = reinforce existing
    similarity_threshold_update: float = 0.75  # >0.75 = update existing, else create new

    # FSRS defaults
    default_stability: float = 1.0
    default_difficulty: float = 0.3
    retrievability_decay_rate: float = 0.9  # R = e^(-t/S) where S is stability

    @property
    def db_path(self) -> Path:
        """Full path to database file."""
        return self.data_dir / self.db_name

    def to_env(self) -> dict[str, str]:
        """Convert to environment variables (for Cognee compatibility)."""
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

    def __str__(self) -> str:
        """String representation."""
        return (
            f"MemoryConfig(\n"
            f"  llm_model={self.llm_model},\n"
            f"  embedding_model={self.embedding_model},\n"
            f"  data_dir={self.data_dir},\n"
            f"  db_path={self.db_path}\n"
            f")"
        )


def get_config() -> MemoryConfig:
    """
    Get configuration, checking for overrides in environment.

    Environment variables that can override defaults:
        - LLM_MODEL: LLM model to use
        - LLM_ENDPOINT: LLM API endpoint
        - EMBEDDING_MODEL: Embedding model to use
        - MEMORY_DATA_DIR: Base data directory

    Returns:
        MemoryConfig instance
    """
    config = MemoryConfig()

    # Allow environment overrides
    if os.getenv("LLM_MODEL"):
        config.llm_model = os.getenv("LLM_MODEL", config.llm_model)
    if os.getenv("LLM_ENDPOINT"):
        config.llm_endpoint = os.getenv("LLM_ENDPOINT", config.llm_endpoint)
    if os.getenv("EMBEDDING_MODEL"):
        config.embedding_model = os.getenv("EMBEDDING_MODEL", config.embedding_model)
    if os.getenv("MEMORY_DATA_DIR"):
        config.data_dir = Path(os.getenv("MEMORY_DATA_DIR", str(config.data_dir)))

    return config


def check_ollama() -> tuple[bool, str]:
    """
    Check if Ollama is running and has required models.

    Returns:
        (success, message) tuple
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
    """
    Ensure data directory exists.

    Returns:
        Path to data directory
    """
    config = get_config()
    config.data_dir.mkdir(parents=True, exist_ok=True)
    return config.data_dir


def main():
    """CLI for configuration management."""
    import argparse

    parser = argparse.ArgumentParser(description="Memory v2 Configuration")
    parser.add_argument("--check", action="store_true", help="Check Ollama status")
    parser.add_argument("--show", action="store_true", help="Show configuration")
    args = parser.parse_args()

    config = get_config()

    if args.show:
        print("Memory v2 Configuration")
        print("=" * 40)
        for key, value in config.to_env().items():
            print(f"  {key}={value}")
        print(f"  DATA_DIR={config.data_dir}")
        print(f"  DB_PATH={config.db_path}")
        return

    if args.check:
        success, message = check_ollama()
        if success:
            print(f"OK: {message}")
            sys.exit(0)
        else:
            print(f"ERROR: {message}")
            sys.exit(1)

    # Default: show help
    parser.print_help()


if __name__ == "__main__":
    main()
