"""
Memory Core Module - Paradise City Memory v2

Core storage, entry types, and configuration for the Memory building.

Usage:
    from memory.core import Storage, MemoryEntry, MemoryState, get_config

Components:
    - MemoryEntry: Dataclass with FSRS fields for spaced repetition
    - MemoryState: Enum for memory lifecycle states
    - Storage: SQLite + FTS5 storage backend
    - get_config: Configuration loader with Ollama settings
"""

from memory.core.config import MemoryConfig, check_ollama, ensure_data_dir, get_config
from memory.core.entry import MemoryEntry, MemoryState
from memory.core.storage import Storage

__all__ = [
    "MemoryEntry",
    "MemoryState",
    "Storage",
    "MemoryConfig",
    "get_config",
    "check_ollama",
    "ensure_data_dir",
]
