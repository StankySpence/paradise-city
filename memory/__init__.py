"""
Memory Building - Paradise City

Cognee-powered knowledge management for cross-session memory,
pattern learning, and semantic search.

Replaces Tesseract with a working, local-first solution.

Usage:
    from memory import CogneeMemory, ResilientMemory

    # For production use with fallback, timeout, and write confirmation
    memory = ResilientMemory()
    memory.add("learned that X works better than Y", {"source": "factory"})
    results = memory.search("optimization patterns", timeout_seconds=5)

    # Or use CogneeMemory directly for simple cases
    memory = CogneeMemory()
    memory.add("content")
    results = memory.search("query")
"""

from memory.memory import CogneeMemory
from memory.config import get_config, check_ollama
from memory.resilience import ResilientMemory, MemoryStatus, WriteStatus

__all__ = [
    "CogneeMemory",
    "ResilientMemory",
    "MemoryStatus",
    "WriteStatus",
    "get_config",
    "check_ollama",
]
__version__ = "0.2.0"
