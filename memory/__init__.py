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

# v1 API (legacy compatibility)
from memory.memory import CogneeMemory
from memory.config import get_config, check_ollama
from memory.resilience import ResilientMemory, MemoryStatus, WriteStatus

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
