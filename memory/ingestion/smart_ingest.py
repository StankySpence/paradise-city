"""
Smart Ingestion with Prediction Error Gating - Memory v2

Implements similarity-based deduplication to prevent memory bloat.
Uses embedding similarity thresholds to decide whether to:
- CREATE: New, novel memory (similarity < 0.75)
- UPDATE: Merge into existing memory (0.75 <= similarity < 0.92)
- REINFORCE: Boost existing memory (similarity >= 0.92)

Usage:
    from memory.ingestion.smart_ingest import SmartIngester, IngestAction

    ingester = SmartIngester()

    # Classify new content against existing
    action, similarity = ingester.classify(
        "FastAPI routes need ordering",
        "FastAPI route order matters"
    )
    print(f"{action}: {similarity:.3f}")  # IngestAction.UPDATE: 0.847

    # Find similar memories
    similar = ingester.find_similar("API endpoint design", threshold=0.75)

    # Smart ingest with automatic dedup
    memory_id = ingester.ingest("New learning content", metadata={"source": "test"})
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional
import json
from pathlib import Path

from memory.ingestion.embeddings import embed, cosine_similarity


class IngestAction(Enum):
    """Action to take when ingesting new content."""

    CREATE = "create"  # New memory (similarity < 0.75)
    UPDATE = "update"  # Merge into existing (0.75 <= sim < 0.92)
    REINFORCE = "reinforce"  # Boost existing (sim >= 0.92)


@dataclass
class SimilarMemory:
    """A memory similar to the query content."""

    memory_id: str
    content: str
    similarity: float
    metadata: dict


# Thresholds for Prediction Error Gating
THRESHOLD_REINFORCE = 0.92  # Very similar - just boost existing
THRESHOLD_UPDATE = 0.75  # Similar enough to merge


class SmartIngester:
    """
    Smart memory ingestion with Prediction Error Gating.

    Uses embedding similarity to deduplicate and merge memories,
    preventing bloat while preserving novel information.
    """

    def __init__(
        self,
        storage: Optional[object] = None,
        threshold_reinforce: float = THRESHOLD_REINFORCE,
        threshold_update: float = THRESHOLD_UPDATE,
    ):
        """
        Initialize the SmartIngester.

        Args:
            storage: Storage backend (optional, uses local cache if None)
            threshold_reinforce: Similarity threshold for REINFORCE action
            threshold_update: Similarity threshold for UPDATE action
        """
        self.storage = storage
        self.threshold_reinforce = threshold_reinforce
        self.threshold_update = threshold_update

        # Local memory cache for testing without full storage
        self._local_cache: list[dict] = []
        self._cache_file = (
            Path.home()
            / ".autonomous"
            / "paradise-city"
            / "memory"
            / "ingestion_cache.json"
        )
        self._load_local_cache()

    def _load_local_cache(self) -> None:
        """Load local cache from disk."""
        if self._cache_file.exists():
            try:
                self._local_cache = json.loads(self._cache_file.read_text())
            except json.JSONDecodeError:
                self._local_cache = []

    def _save_local_cache(self) -> None:
        """Save local cache to disk."""
        self._cache_file.parent.mkdir(parents=True, exist_ok=True)
        self._cache_file.write_text(json.dumps(self._local_cache, indent=2))

    def classify(
        self, new_content: str, existing_content: str
    ) -> tuple[IngestAction, float]:
        """
        Classify what action to take based on similarity.

        Args:
            new_content: The new content to ingest
            existing_content: An existing memory's content

        Returns:
            Tuple of (IngestAction, similarity_score)
        """
        # Generate embeddings
        new_embedding = embed(new_content)
        existing_embedding = embed(existing_content)

        # Calculate similarity
        similarity = cosine_similarity(new_embedding, existing_embedding)

        # Determine action based on thresholds
        if similarity >= self.threshold_reinforce:
            return IngestAction.REINFORCE, similarity
        elif similarity >= self.threshold_update:
            return IngestAction.UPDATE, similarity
        else:
            return IngestAction.CREATE, similarity

    def find_similar(
        self,
        content: str,
        threshold: float = THRESHOLD_UPDATE,
        limit: int = 10,
    ) -> list[SimilarMemory]:
        """
        Find memories similar to the given content.

        Args:
            content: Content to find similar memories for
            threshold: Minimum similarity threshold
            limit: Maximum number of results

        Returns:
            List of similar memories sorted by similarity (descending)
        """
        content_embedding = embed(content)
        similar: list[SimilarMemory] = []

        # Get all memories (from storage or local cache)
        memories = self._get_all_memories()

        for memory in memories:
            # Get or compute embedding for existing memory
            if "embedding" in memory:
                memory_embedding = memory["embedding"]
            else:
                memory_embedding = embed(memory["content"])

            similarity = cosine_similarity(content_embedding, memory_embedding)

            if similarity >= threshold:
                similar.append(
                    SimilarMemory(
                        memory_id=memory["id"],
                        content=memory["content"],
                        similarity=similarity,
                        metadata=memory.get("metadata", {}),
                    )
                )

        # Sort by similarity (highest first) and limit
        similar.sort(key=lambda x: x.similarity, reverse=True)
        return similar[:limit]

    def _get_all_memories(self) -> list[dict]:
        """Get all memories from storage or local cache."""
        if self.storage is not None:
            # Use storage backend when available
            try:
                return self.storage.get_all()
            except AttributeError:
                pass
        return self._local_cache

    def ingest(
        self,
        content: str,
        metadata: Optional[dict] = None,
    ) -> str:
        """
        Smart ingest content with automatic deduplication.

        Args:
            content: The content to ingest
            metadata: Optional metadata for the memory

        Returns:
            Memory ID (existing if merged/reinforced, new if created)
        """
        metadata = metadata or {}

        # Find similar memories
        similar = self.find_similar(content, threshold=self.threshold_update)

        if similar:
            best_match = similar[0]
            action, similarity = self.classify(content, best_match.content)

            if action == IngestAction.REINFORCE:
                # Just boost the existing memory
                return self._reinforce(best_match.memory_id)

            elif action == IngestAction.UPDATE:
                # Merge new content into existing
                return self._update(best_match.memory_id, content, metadata)

        # CREATE: No similar memory found, create new
        return self._create(content, metadata)

    def _create(self, content: str, metadata: dict) -> str:
        """Create a new memory."""
        import uuid

        memory_id = str(uuid.uuid4())[:8]
        embedding = embed(content)

        memory = {
            "id": memory_id,
            "content": content,
            "metadata": metadata,
            "embedding": embedding,
            "reinforcement_count": 0,
        }

        if self.storage is not None:
            try:
                self.storage.add(memory)
            except AttributeError:
                self._local_cache.append(memory)
                self._save_local_cache()
        else:
            self._local_cache.append(memory)
            self._save_local_cache()

        return memory_id

    def _update(self, memory_id: str, new_content: str, new_metadata: dict) -> str:
        """Update an existing memory with new content."""
        for memory in self._local_cache:
            if memory["id"] == memory_id:
                # Append new content (or merge intelligently)
                original_content = memory["content"]
                # Simple merge: append if substantially different
                if new_content not in original_content:
                    memory["content"] = f"{original_content}\n\nRelated: {new_content}"
                # Merge metadata
                memory["metadata"].update(new_metadata)
                # Recompute embedding for merged content
                memory["embedding"] = embed(memory["content"])
                self._save_local_cache()
                return memory_id

        # Memory not found in local cache, try storage
        if self.storage is not None:
            try:
                self.storage.update(memory_id, new_content, new_metadata)
                return memory_id
            except AttributeError:
                pass

        # Fallback: create new
        return self._create(new_content, new_metadata)

    def _reinforce(self, memory_id: str) -> str:
        """Reinforce an existing memory (boost its importance)."""
        for memory in self._local_cache:
            if memory["id"] == memory_id:
                memory["reinforcement_count"] = (
                    memory.get("reinforcement_count", 0) + 1
                )
                self._save_local_cache()
                return memory_id

        # Memory not found in local cache, try storage
        if self.storage is not None:
            try:
                self.storage.reinforce(memory_id)
                return memory_id
            except AttributeError:
                pass

        return memory_id

    def stats(self) -> dict:
        """Get ingestion statistics."""
        memories = self._get_all_memories()
        reinforced = sum(1 for m in memories if m.get("reinforcement_count", 0) > 0)
        total_reinforcements = sum(
            m.get("reinforcement_count", 0) for m in memories
        )

        return {
            "total_memories": len(memories),
            "reinforced_memories": reinforced,
            "total_reinforcements": total_reinforcements,
            "threshold_reinforce": self.threshold_reinforce,
            "threshold_update": self.threshold_update,
        }

    def clear_cache(self) -> None:
        """Clear the local cache (for testing)."""
        self._local_cache = []
        if self._cache_file.exists():
            self._cache_file.unlink()
