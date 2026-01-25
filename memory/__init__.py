"""
Memory Building - Paradise City

Cognee-powered knowledge management for cross-session memory,
pattern learning, and semantic search.

Replaces Tesseract with a working, local-first solution.

Usage:
    from memory import CogneeMemory

    memory = CogneeMemory()
    memory.add("learned that X works better than Y", {"source": "factory"})
    results = memory.search("optimization patterns")
    recent = memory.recent(limit=3)
    stats = memory.stats()
"""

from memory.memory import CogneeMemory
from memory.config import get_config, check_ollama

__all__ = ["CogneeMemory", "get_config", "check_ollama"]
__version__ = "0.1.0"
