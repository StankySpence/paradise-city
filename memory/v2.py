"""
Memory v2 - Unified Memory Class for Paradise City

Integrates all v2 modules:
- Core storage (SQLite + FTS5)
- FSRS-6 decay (spaced repetition)
- Smart ingestion (deduplication)
- Hybrid retrieval (BM25 + semantic + RRF)
- Prospective memory (intentions with triggers)
- Context matching (encoding specificity)
- Trajectory ingestion (task execution learnings)

Usage:
    from memory.v2 import Memory

    m = Memory()

    # Basic operations
    m.add("FastAPI routes need static before dynamic", metadata={"source": "session"})
    results = m.search("route ordering", limit=5)

    # Smart ingestion handles deduplication automatically
    m.add("In FastAPI, static routes must come before dynamic")  # Merged, not duplicated

    # Spaced repetition
    m.review(memory_id, rating=3)  # 1=Again, 2=Hard, 3=Good, 4=Easy
    due = m.get_due()  # Get memories needing review

    # Prospective memory (intentions)
    m.intend("Refactor auth module", due="tomorrow")
    m.intend("Update tests", context={"project": "weed-app"})
    due_intentions = m.check_intentions(context={"project": "weed-app"})

    # Trajectory ingestion
    m.ingest_from_trajectory("/path/to/trajectory.json")
    learnings = m.get_trajectory_learnings(building="factory")
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Optional, Union
import json

from memory.core.storage import Storage
from memory.core.entry import MemoryEntry, MemoryState
from memory.core.config import get_config
from memory.decay.fsrs import FSRS
from memory.decay.scheduler import Scheduler
from memory.ingestion.smart_ingest import SmartIngester, IngestAction
from memory.ingestion.embeddings import embed
from memory.retrieval.hybrid import HybridSearch
from memory.retrieval.context import ContextMatcher
from memory.prospective.intentions import Intentions, IntentionStatus, Intention
from memory.prospective.triggers import check_all as check_triggers


SearchMode = Literal["keyword", "semantic", "hybrid"]


@dataclass
class SearchResult:
    """A search result with all metadata."""

    id: str
    content: str
    score: float
    metadata: dict[str, Any]
    source: str
    retrievability: float = 1.0
    state: str = "active"
    context_boost: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "content": self.content,
            "score": self.score,
            "metadata": self.metadata,
            "source": self.source,
            "retrievability": self.retrievability,
            "state": self.state,
            "context_boost": self.context_boost,
        }


class Memory:
    """
    Unified Memory v2 class.

    Provides a simple interface to all memory subsystems:
    - add(): Smart ingestion with deduplication
    - search(): Hybrid retrieval with context matching
    - review(): FSRS-6 spaced repetition
    - intend(): Prospective memory with triggers
    """

    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize Memory v2.

        Args:
            db_path: Optional custom database path. Defaults to config.
        """
        config = get_config()
        self.db_path = db_path or config.data_dir / "memory.db"

        # Initialize subsystems
        self._storage = Storage(self.db_path)
        self._fsrs = FSRS()
        self._scheduler = Scheduler(storage=self._storage, fsrs=self._fsrs)
        self._hybrid_search = HybridSearch(self.db_path)
        self._context_matcher = ContextMatcher()
        self._intentions = Intentions(self.db_path)

        # Smart ingester with storage integration
        self._ingester = SmartIngester()

    # =========================================================================
    # Core Operations
    # =========================================================================

    def add(
        self,
        content: str,
        metadata: Optional[dict] = None,
        context: Optional[dict] = None,
    ) -> str:
        """
        Add a memory with smart ingestion (deduplication).

        If similar content exists:
        - >0.92 similarity: Reinforce existing memory (boost FSRS)
        - 0.75-0.92 similarity: Update existing memory (merge content)
        - <0.75 similarity: Create new memory

        Args:
            content: The content to remember
            metadata: Optional key-value metadata
            context: Optional context for retrieval matching

        Returns:
            Memory ID (existing if merged, new if created)
        """
        metadata = metadata or {}
        if context:
            metadata["_context"] = context

        # Generate embedding
        embedding = embed(content)

        # Find similar memories in storage
        existing = self._storage.list_all(
            limit=100,
            state_filter=[MemoryState.ACTIVE, MemoryState.DORMANT],
        )

        best_match = None
        best_similarity = 0.0

        for memory in existing:
            if memory.embedding:
                from memory.ingestion.embeddings import cosine_similarity

                similarity = cosine_similarity(embedding, memory.embedding)
                if similarity > best_similarity:
                    best_similarity = similarity
                    best_match = memory

        # Determine action based on similarity
        if best_match and best_similarity >= 0.92:
            # REINFORCE: Boost existing memory via review
            self._scheduler.schedule_review(best_match.id, rating=3)  # Good
            return best_match.id

        elif best_match and best_similarity >= 0.75:
            # UPDATE: Merge content
            if content not in best_match.content:
                best_match.content = f"{best_match.content}\n\nRelated: {content}"
            best_match.metadata.update(metadata)
            best_match.embedding = embed(best_match.content)
            self._storage.update(best_match)
            return best_match.id

        else:
            # CREATE: New memory
            entry = MemoryEntry(
                content=content,
                metadata=metadata,
                embedding=embedding,
            )
            return self._storage.add(entry)

    def get(self, memory_id: str) -> Optional[dict]:
        """
        Get a memory by ID.

        Args:
            memory_id: The memory ID

        Returns:
            Memory dict or None if not found
        """
        entry = self._storage.get(memory_id)
        if entry:
            return {
                "id": entry.id,
                "content": entry.content,
                "metadata": entry.metadata,
                "created_at": entry.created_at.isoformat(),
                "state": entry.state.value,
                "retrievability": entry.retrievability,
                "stability": entry.stability,
                "difficulty": entry.difficulty,
                "review_count": entry.review_count,
            }
        return None

    def delete(self, memory_id: str) -> bool:
        """
        Delete a memory.

        Args:
            memory_id: The memory ID

        Returns:
            True if deleted, False if not found
        """
        return self._storage.delete(memory_id)

    # =========================================================================
    # Search Operations
    # =========================================================================

    def search(
        self,
        query: str,
        limit: int = 10,
        mode: SearchMode = "hybrid",
        context: Optional[dict] = None,
        include_dormant: bool = False,
    ) -> list[dict]:
        """
        Search memories with hybrid retrieval and context matching.

        Args:
            query: Search query
            limit: Maximum results
            mode: 'keyword', 'semantic', or 'hybrid'
            context: Optional context for encoding specificity matching
            include_dormant: Include dormant memories (default: False)

        Returns:
            List of matching memories with scores
        """
        # Set up state filter
        state_filter = [MemoryState.ACTIVE]
        if include_dormant:
            state_filter.append(MemoryState.DORMANT)

        # Get hybrid search results
        raw_results = self._hybrid_search.search(
            query,
            limit=limit * 2,  # Get extra for context filtering
            mode=mode,
            state_filter=state_filter,
        )

        # Apply context matching if provided
        results = []
        for r in raw_results:
            result = SearchResult(
                id=r["id"],
                content=r["content"],
                score=r["score"],
                metadata=r["metadata"],
                source=r["source"],
            )

            # Get full entry for additional fields
            entry = self._storage.get(r["id"])
            if entry:
                result.retrievability = entry.retrievability
                result.state = entry.state.value

                # Apply context boost
                if context and entry.metadata.get("_context"):
                    boost = self._context_matcher.match_context(
                        entry.metadata["_context"], context
                    )
                    result.context_boost = boost
                    result.score *= (1 + boost * 0.5)

            results.append(result)

        # Re-sort by boosted score and limit
        results.sort(key=lambda x: -x.score)
        return [r.to_dict() for r in results[:limit]]

    def recent(self, limit: int = 10) -> list[dict]:
        """
        Get most recent memories.

        Args:
            limit: Maximum results

        Returns:
            List of recent memories
        """
        entries = self._storage.list_all(limit=limit)
        return [
            {
                "id": e.id,
                "content": e.content,
                "metadata": e.metadata,
                "created_at": e.created_at.isoformat(),
                "state": e.state.value,
            }
            for e in entries
        ]

    # =========================================================================
    # Spaced Repetition (FSRS-6)
    # =========================================================================

    def review(self, memory_id: str, rating: int) -> dict:
        """
        Review a memory (spaced repetition).

        Args:
            memory_id: The memory ID
            rating: 1=Again, 2=Hard, 3=Good, 4=Easy

        Returns:
            Review result with new scheduling info
        """
        result = self._scheduler.schedule_review(memory_id, rating)
        return {
            "memory_id": result.memory_id,
            "old_stability": result.old_stability,
            "new_stability": result.new_stability,
            "next_review": result.next_review.isoformat(),
            "interval_days": round(result.interval_days, 1),
            "success": result.success,
        }

    def get_due(self, limit: int = 10) -> list[dict]:
        """
        Get memories due for review.

        Args:
            limit: Maximum results

        Returns:
            List of memories needing review
        """
        entries = self._scheduler.get_due(limit=limit)
        return [
            {
                "id": e.id,
                "content": e.content,
                "metadata": e.metadata,
                "due_date": e.due_date.isoformat() if e.due_date else None,
                "retrievability": round(e.retrievability, 3),
                "review_count": e.review_count,
            }
            for e in entries
        ]

    def update_decay(self) -> int:
        """
        Update retrievability for all memories based on elapsed time.

        Returns:
            Number of memories updated
        """
        return self._scheduler.batch_update_retrievability()

    def review_forecast(self, days: int = 7) -> dict[str, int]:
        """
        Forecast reviews needed in upcoming days.

        Args:
            days: Number of days to forecast

        Returns:
            Dict mapping date strings to review counts
        """
        return self._scheduler.forecast(days)

    # =========================================================================
    # Prospective Memory (Intentions)
    # =========================================================================

    def intend(
        self,
        content: str,
        due: Optional[Union[str, datetime]] = None,
        context: Optional[dict] = None,
        event: Optional[str] = None,
    ) -> str:
        """
        Set an intention (prospective memory).

        Args:
            content: What to remember to do
            due: When to trigger (e.g., "tomorrow", "2026-01-30")
            context: Context trigger (e.g., {"project": "weed-app"})
            event: Event trigger (e.g., "build_success")

        Returns:
            Intention ID
        """
        return self._intentions.set(
            content=content,
            due=due,
            context=context,
            event=event,
        )

    def check_intentions(
        self,
        context: Optional[dict] = None,
        event: Optional[str] = None,
    ) -> list[dict]:
        """
        Check for triggered intentions.

        Args:
            context: Current context to match against
            event: Event that just occurred

        Returns:
            List of triggered intentions
        """
        triggered = check_triggers(context=context, event=event)
        return [
            {
                "id": i.id,
                "content": i.content,
                "created_at": i.created_at.isoformat(),
                "due_date": i.due_date.isoformat() if i.due_date else None,
                "due_context": i.due_context,
                "due_event": i.due_event,
            }
            for i in triggered
        ]

    def complete_intention(self, intention_id: str) -> bool:
        """
        Mark an intention as completed.

        Args:
            intention_id: The intention ID

        Returns:
            True if completed, False if not found
        """
        return self._intentions.complete(intention_id)

    def snooze_intention(
        self, intention_id: str, until: Union[str, datetime]
    ) -> bool:
        """
        Snooze an intention.

        Args:
            intention_id: The intention ID
            until: When to resurface

        Returns:
            True if snoozed, False if not found
        """
        return self._intentions.snooze(intention_id, until)

    def list_intentions(self, status: str = "pending") -> list[dict]:
        """
        List intentions by status.

        Args:
            status: "pending", "completed", "snoozed", or "cancelled"

        Returns:
            List of intentions
        """
        intentions = self._intentions.list(status)
        return [
            {
                "id": i.id,
                "content": i.content,
                "created_at": i.created_at.isoformat(),
                "due_date": i.due_date.isoformat() if i.due_date else None,
                "due_context": i.due_context,
                "due_event": i.due_event,
                "status": i.status.value,
            }
            for i in intentions
        ]

    # =========================================================================
    # Statistics and Health
    # =========================================================================

    def stats(self) -> dict:
        """
        Get memory statistics.

        Returns:
            Dict with counts, averages, and health info
        """
        storage_health = self._storage.health()
        scheduler_stats = self._scheduler.get_stats()
        search_health = self._hybrid_search.health()

        # Count intentions
        pending_intentions = len(self._intentions.list("pending"))

        return {
            "total_memories": storage_health["total_memories"],
            "state_counts": storage_health["state_counts"],
            "embeddings_count": storage_health["embeddings_count"],
            "db_size_mb": storage_health["db_size_mb"],
            "due_for_review": scheduler_stats["due_count"],
            "overdue": scheduler_stats["overdue_count"],
            "avg_retrievability": scheduler_stats["avg_retrievability"],
            "total_reviews": scheduler_stats["total_reviews"],
            "pending_intentions": pending_intentions,
            "fts_available": search_health["fts_available"],
            "ollama_available": search_health["ollama_available"],
        }

    def health(self) -> dict:
        """
        Get system health status.

        Returns:
            Dict with health indicators
        """
        storage_health = self._storage.health()
        search_health = self._hybrid_search.health()

        status = "healthy"
        issues = []

        if not storage_health["fts_index_ok"]:
            status = "degraded"
            issues.append("FTS index corrupted")

        if not search_health["ollama_available"]:
            status = "degraded"
            issues.append("Ollama unavailable for embeddings")

        return {
            "status": status,
            "issues": issues,
            "storage": storage_health,
            "search": search_health,
        }

    def rebuild_fts(self) -> None:
        """Rebuild the FTS5 index."""
        self._storage.rebuild_fts()

    def vacuum(self) -> None:
        """Compact the database."""
        self._storage.vacuum()

    def clear(self) -> None:
        """Clear all memories (use with caution)."""
        # Get all memory IDs and delete them
        entries = self._storage.list_all(limit=100000)
        for entry in entries:
            self._storage.delete(entry.id)

    # =========================================================================
    # Trajectory Integration
    # =========================================================================

    def ingest_from_trajectory(self, trajectory_file: str) -> dict[str, Any]:
        """
        Ingest learnings from a trajectory JSON file into memory.

        Reads trajectory file, extracts key learnings from events and retrospective,
        and stores them as memory entries with source="trajectory".

        Args:
            trajectory_file: Path to trajectory JSON file

        Returns:
            Dict with ingestion stats: {
                "trajectory_id": str,
                "ticket_id": str,
                "learnings_added": int,
                "event_learnings": int,
                "key_learnings": int,
                "memory_ids": list[str]
            }
        """
        try:
            with open(trajectory_file, "r") as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            raise ValueError(f"Failed to load trajectory file: {e}")

        trajectory_id = data.get("trajectory_id", "unknown")
        ticket_id = data.get("ticket_id", "unknown")
        chapters = data.get("chapters", [])
        retrospective = data.get("retrospective")
        key_learnings = data.get("key_learnings", [])

        memory_ids = []
        event_count = 0

        # Extract learnings from chapters and events
        for chapter in chapters:
            chapter_title = chapter.get("title", "Execution")

            # Process chapter summary if present
            if chapter.get("summary"):
                memory_id = self.add(
                    content=f"[{chapter_title}] {chapter['summary']}",
                    metadata={
                        "source": "trajectory",
                        "trajectory_id": trajectory_id,
                        "ticket_id": ticket_id,
                        "chapter": chapter_title,
                        "type": "chapter_summary",
                    },
                )
                memory_ids.append(memory_id)
                event_count += 1

            # Process events with outcomes
            for event in chapter.get("events", []):
                if event.get("outcome"):
                    # Only store events with meaningful outcomes
                    action = event.get("action", "action")
                    description = event.get("description", "")
                    outcome = event.get("outcome", "")

                    content = f"[{action}] {description} -> {outcome}"

                    memory_id = self.add(
                        content=content,
                        metadata={
                            "source": "trajectory",
                            "trajectory_id": trajectory_id,
                            "ticket_id": ticket_id,
                            "chapter": chapter_title,
                            "action": action,
                            "type": "event_outcome",
                            "confidence": event.get("confidence", 1.0),
                        },
                    )
                    memory_ids.append(memory_id)
                    event_count += 1

        # Add retrospective if present
        if retrospective:
            memory_id = self.add(
                content=f"[Retrospective] {retrospective}",
                metadata={
                    "source": "trajectory",
                    "trajectory_id": trajectory_id,
                    "ticket_id": ticket_id,
                    "type": "retrospective",
                },
            )
            memory_ids.append(memory_id)

        # Add key learnings
        key_learning_count = 0
        for learning in key_learnings:
            memory_id = self.add(
                content=learning,
                metadata={
                    "source": "trajectory",
                    "trajectory_id": trajectory_id,
                    "ticket_id": ticket_id,
                    "type": "key_learning",
                },
            )
            memory_ids.append(memory_id)
            key_learning_count += 1

        return {
            "trajectory_id": trajectory_id,
            "ticket_id": ticket_id,
            "learnings_added": len(memory_ids),
            "event_learnings": event_count,
            "key_learnings": key_learning_count,
            "memory_ids": memory_ids,
        }

    def get_trajectory_learnings(self, building: Optional[str] = None) -> list[dict]:
        """
        Get all learnings sourced from trajectories.

        Args:
            building: Optional filter by building name (from ticket_id)

        Returns:
            List of trajectory-sourced memories with metadata
        """
        # Search for trajectory-sourced memories
        all_entries = self._storage.list_all(
            limit=10000,
            state_filter=[MemoryState.ACTIVE, MemoryState.DORMANT],
        )

        results = []
        for entry in all_entries:
            if entry.metadata.get("source") == "trajectory":
                # Filter by building if specified
                if building:
                    ticket_id = entry.metadata.get("ticket_id", "")
                    # Ticket IDs are like "TKT-factory-123"
                    if building not in ticket_id.lower():
                        continue

                results.append({
                    "id": entry.id,
                    "content": entry.content,
                    "trajectory_id": entry.metadata.get("trajectory_id"),
                    "ticket_id": entry.metadata.get("ticket_id"),
                    "chapter": entry.metadata.get("chapter"),
                    "type": entry.metadata.get("type"),
                    "confidence": entry.metadata.get("confidence", 1.0),
                    "created_at": entry.created_at.isoformat(),
                    "retrievability": entry.retrievability,
                    "state": entry.state.value,
                })

        # Sort by creation date (newest first)
        results.sort(key=lambda x: x["created_at"], reverse=True)
        return results

    def __repr__(self) -> str:
        stats = self.stats()
        return (
            f"Memory(total={stats['total_memories']}, "
            f"due={stats['due_for_review']}, "
            f"avg_r={stats['avg_retrievability']})"
        )
