#!/usr/bin/env python3
"""
DEPRECATED: Use memory.v2.Memory instead.

This module is kept for backward compatibility only.
Migration: python -m memory.cli migrate

Cognee Memory Wrapper for Paradise City (v1 - LEGACY)

Provides a simple interface for knowledge management:
- add(): Store new learnings
- search(): Find relevant memories
- feedback(): Improve retrieval quality
- recent(): Get latest memories
- stats(): Memory statistics

Usage (DEPRECATED):
    from memory import CogneeMemory

    memory = CogneeMemory()
    memory.add("learned that X works better than Y", {"source": "factory"})
    results = memory.search("optimization patterns")

Usage (RECOMMENDED - v2):
    from memory import Memory

    m = Memory()
    m.add("learned that X", metadata={"source": "factory"})
    results = m.search("optimization patterns")
"""

import warnings
import asyncio
import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional
import uuid

from memory.config import get_config, ensure_data_dir

# Lazy Governor integration for cost tracking
_governor = None
_work_registry = None


def get_governor():
    """Get Governor instance (lazy load)."""
    global _governor
    if _governor is None:
        try:
            from controltower.governor import get_governor as _get_gov
            _governor = _get_gov()
        except ImportError:
            _governor = None
    return _governor


def get_work_registry():
    """Get work registry instance (lazy load)."""
    global _work_registry
    if _work_registry is None:
        try:
            from controltower.registry import get_registry
            _work_registry = get_registry()
        except ImportError:
            _work_registry = None
    return _work_registry


@dataclass
class MemoryEntry:
    """A single memory entry."""

    id: str
    content: str
    metadata: dict = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    quality_score: float = 1.0  # Feedback score (0-1)


class CogneeMemory:
    """
    Cognee-powered memory system for Paradise City.

    Wraps Cognee's graph+vector hybrid architecture for:
    - Semantic search across learnings
    - Relationship discovery between concepts
    - Feedback loops to improve retrieval
    """

    def __init__(self, data_dir: Optional[Path] = None):
        """Initialize memory system."""
        warnings.warn(
            "CogneeMemory is deprecated. Use memory.v2.Memory instead. "
            "Run 'python -m memory.cli migrate' to migrate your data.",
            DeprecationWarning,
            stacklevel=2
        )
        self.config = get_config()
        self.data_dir = data_dir or ensure_data_dir()
        self._cognee_initialized = False

        # Local cache for recent entries (fast access)
        self._recent_cache: list[MemoryEntry] = []
        self._cache_file = self.data_dir / "recent_cache.json"
        self._load_cache()

    def _load_cache(self) -> None:
        """Load recent cache from disk."""
        if self._cache_file.exists():
            try:
                data = json.loads(self._cache_file.read_text())
                self._recent_cache = [
                    MemoryEntry(**entry) for entry in data
                ]
            except (json.JSONDecodeError, TypeError):
                self._recent_cache = []

    def _save_cache(self) -> None:
        """Save recent cache to disk."""
        # Ensure directory exists
        self._cache_file.parent.mkdir(parents=True, exist_ok=True)

        data = [
            {
                "id": e.id,
                "content": e.content,
                "metadata": e.metadata,
                "created_at": e.created_at,
                "quality_score": e.quality_score,
            }
            for e in self._recent_cache
        ]
        self._cache_file.write_text(json.dumps(data, indent=2))

    async def _ensure_cognee(self) -> None:
        """Initialize Cognee if not already done."""
        if self._cognee_initialized:
            return

        # Apply config to environment
        self.config.apply()

        try:
            import cognee

            # Set data directory
            cognee.config.data_root_directory(str(self.data_dir))

            self._cognee_initialized = True
        except ImportError as e:
            raise RuntimeError(
                "Cognee not installed. Run: pip install 'cognee[ollama]'"
            ) from e

    def add(self, content: str, metadata: Optional[dict] = None) -> str:
        """
        Add a new memory.

        Args:
            content: The learning/knowledge to store
            metadata: Optional metadata (source, building, ticket_id, etc.)

        Returns:
            Memory ID
        """
        # Request resource allocation from Governor (cheap local op)
        gov = get_governor()
        if gov:
            gov.request_spawn("memory", 0.01, "memory_add")

        entry = MemoryEntry(
            id=str(uuid.uuid4())[:8],
            content=content,
            metadata=metadata or {},
        )

        # Add to local cache
        self._recent_cache.insert(0, entry)
        if len(self._recent_cache) > 100:  # Keep last 100
            self._recent_cache = self._recent_cache[:100]
        self._save_cache()

        # Note: Cognee indexing is deferred for performance
        # The cache provides instant access; Cognee enhances search quality
        # To index accumulated memories, run: python memory/cli.py sync

        # Record spend with Governor
        if gov:
            source = (metadata or {}).get("source", "unknown")
            gov.record_spend("memory", 0.01, f"add memory from {source}")

        return entry.id

    async def _index_in_cognee(self, entry: MemoryEntry) -> None:
        """Index entry in Cognee (background task)."""
        try:
            await self._ensure_cognee()
            import cognee

            # Format content with metadata for richer context
            full_text = entry.content
            if entry.metadata:
                meta_str = ", ".join(f"{k}={v}" for k, v in entry.metadata.items())
                full_text = f"{entry.content} [{meta_str}]"

            await cognee.add(full_text)
            await cognee.cognify()

        except Exception as e:
            # Log but don't fail - cache still works
            print(f"Warning: Cognee indexing failed: {e}")

    def search(self, query: str, limit: int = 5) -> list[dict]:
        """
        Search for relevant memories.

        Args:
            query: Search query
            limit: Maximum results

        Returns:
            List of matching memories with scores
        """
        # Request resource allocation from Governor
        gov = get_governor()
        if gov:
            gov.request_spawn("memory", 0.01, "memory_search")

        results = asyncio.run(self._search_async(query, limit))

        # Record spend with Governor
        if gov:
            gov.record_spend("memory", 0.01, f"search: {query[:50]}")

        return results

    async def _search_async(self, query: str, limit: int) -> list[dict]:
        """Async search implementation."""
        results = []

        # Cache search (always fast)
        query_lower = query.lower()
        query_words = set(query_lower.split())

        for entry in self._recent_cache:
            # Search in content
            content_lower = entry.content.lower()
            content_words = set(content_lower.split())
            overlap = len(query_words & content_words)

            # Also search in metadata values
            meta_text = " ".join(str(v) for v in entry.metadata.values()).lower()
            meta_words = set(meta_text.split())
            meta_overlap = len(query_words & meta_words)

            total_overlap = overlap + meta_overlap

            if total_overlap > 0 or query_lower in content_lower or query_lower in meta_text:
                results.append({
                    "id": entry.id,
                    "content": entry.content,
                    "metadata": entry.metadata,
                    "source": "cache",
                    "score": entry.quality_score * (1 + total_overlap * 0.1),
                })

        # Sort by score and return top
        results.sort(key=lambda x: -x["score"])
        return results[:limit]

    def feedback(self, memory_id: str, quality: float) -> bool:
        """
        Provide feedback on a memory's relevance.

        Args:
            memory_id: ID of the memory
            quality: Quality score 0-1 (1 = perfect, 0 = irrelevant)

        Returns:
            True if feedback was recorded
        """
        # Request resource allocation from Governor (minimal cost)
        gov = get_governor()
        if gov:
            gov.request_spawn("memory", 0.005, "memory_feedback")

        for entry in self._recent_cache:
            if entry.id == memory_id:
                # Weighted average with existing score
                entry.quality_score = (entry.quality_score + quality) / 2
                self._save_cache()

                # Record spend with Governor
                if gov:
                    gov.record_spend("memory", 0.005, f"feedback on {memory_id}")

                return True
        return False

    def recent(self, limit: int = 3) -> list[dict]:
        """
        Get most recent memories.

        Args:
            limit: Number of entries to return

        Returns:
            List of recent memories
        """
        return [
            {
                "id": e.id,
                "content": e.content,
                "metadata": e.metadata,
                "created_at": e.created_at,
            }
            for e in self._recent_cache[:limit]
        ]

    def stats(self) -> dict:
        """
        Get memory statistics.

        Returns:
            Dict with total_memories, avg_quality, sources breakdown
        """
        if not self._recent_cache:
            return {
                "total_memories": 0,
                "avg_quality": 0.0,
                "sources": {},
            }

        sources: dict[str, int] = {}
        total_quality = 0.0

        for entry in self._recent_cache:
            source = entry.metadata.get("source", "unknown")
            sources[source] = sources.get(source, 0) + 1
            total_quality += entry.quality_score

        return {
            "total_memories": len(self._recent_cache),
            "avg_quality": round(total_quality / len(self._recent_cache), 2),
            "sources": sources,
        }

    def clear(self) -> None:
        """Clear all memories (use with caution)."""
        self._recent_cache = []
        self._save_cache()

        # Reset Cognee
        asyncio.run(self._reset_cognee())

    async def _reset_cognee(self) -> None:
        """Reset Cognee state."""
        try:
            await self._ensure_cognee()
            import cognee
            await cognee.prune.prune_data()
            await cognee.prune.prune_system(metadata=True)
        except Exception:
            pass  # Best effort

    def sync_to_cognee(self, batch_size: int = 10) -> dict:
        """
        Sync cached memories to Cognee for enhanced search.

        This is a batch operation that should be run periodically
        (e.g., via cron or manually) to index accumulated memories.

        Args:
            batch_size: Number of entries to index per batch

        Returns:
            Dict with indexed count and any errors
        """
        # Request resource allocation from Governor (heavier op with Cognee)
        gov = get_governor()
        entries_count = len(self._recent_cache)
        estimated_cost = 0.05 + (entries_count * 0.01)  # Base + per-entry

        if gov:
            gov.request_spawn("memory", estimated_cost, "memory_sync_cognee")

        result = asyncio.run(self._sync_to_cognee_async(batch_size))

        # Record actual spend based on indexed count
        if gov:
            actual_cost = 0.05 + (result["indexed"] * 0.01)
            gov.record_spend("memory", actual_cost, f"sync {result['indexed']} entries to Cognee")

        return result

    async def _sync_to_cognee_async(self, batch_size: int) -> dict:
        """Async implementation of Cognee sync."""
        result = {"indexed": 0, "errors": []}

        try:
            await self._ensure_cognee()
            import cognee

            # Index in batches
            for i in range(0, len(self._recent_cache), batch_size):
                batch = self._recent_cache[i:i + batch_size]
                texts = []

                for entry in batch:
                    full_text = entry.content
                    if entry.metadata:
                        meta_str = ", ".join(
                            f"{k}={v}" for k, v in entry.metadata.items()
                        )
                        full_text = f"{entry.content} [{meta_str}]"
                    texts.append(full_text)

                try:
                    await cognee.add("\n\n".join(texts))
                    result["indexed"] += len(batch)
                except Exception as e:
                    result["errors"].append(str(e))

            # Run cognify to build graph
            if result["indexed"] > 0:
                await cognee.cognify()

        except Exception as e:
            result["errors"].append(f"Cognee init failed: {e}")

        return result
