"""
Memory Building v2 - Paradise City

Unified memory system with:
- FSRS-6 spaced repetition (memories decay unless reinforced)
- Smart ingestion (similarity-based deduplication)
- Hybrid retrieval (BM25 + semantic + RRF fusion)
- Prospective memory (intentions with time/context/event triggers)
- Context matching (encoding specificity boosting)
- SQLite + FTS5 storage (scales to 1000+ entries)

Usage:
    from memory import Memory

    m = Memory()

    # Add memories (smart deduplication handles duplicates)
    m.add("FastAPI routes need static before dynamic", metadata={"source": "session"})

    # Search (hybrid by default)
    results = m.search("route ordering", limit=5)

    # Spaced repetition
    due = m.get_due()  # Memories needing review
    m.review(memory_id, rating=3)  # 1=Again, 2=Hard, 3=Good, 4=Easy

    # Prospective memory (intentions)
    m.intend("Review auth module", due="tomorrow")
    triggered = m.check_intentions()

Legacy API (v1 compatibility):
    from memory import CogneeMemory, ResilientMemory
"""

# v2 API (recommended)
from memory.v2 import Memory

# v1 API (legacy compatibility) - DEPRECATED
import warnings

def __getattr__(name):
    """Lazy imports with deprecation warnings for v1 API."""
    if name == "CogneeMemory":
        warnings.warn(
            "CogneeMemory is deprecated. Use memory.v2.Memory instead.",
            DeprecationWarning,
            stacklevel=2
        )
        # Import from archive for backward compat
        import sys
        sys.path.insert(0, str(Path(__file__).parent.parent / ".archive" / "memory"))
        from memory import CogneeMemory
        return CogneeMemory
    elif name == "ResilientMemory":
        from memory.resilience import ResilientMemory
        return ResilientMemory
    elif name == "MemoryStatus":
        from memory.resilience import MemoryStatus
        return MemoryStatus
    elif name == "WriteStatus":
        from memory.resilience import WriteStatus
        return WriteStatus
    raise AttributeError(f"module 'memory' has no attribute '{name}'")

from memory.config import get_config, check_ollama

# Core v2 types
from memory.core.entry import MemoryEntry, MemoryState
from memory.prospective.intentions import Intention, IntentionStatus

__all__ = [
    # v2 API (recommended)
    "Memory",
    "MemoryEntry",
    "MemoryState",
    "Intention",
    "IntentionStatus",
    # Utilities
    "get_config",
    "check_ollama",
]
# Note: CogneeMemory and ResilientMemory still importable for backwards
# compatibility but not advertised in __all__. Use Memory (v2) instead.
__version__ = "2.0.0"
