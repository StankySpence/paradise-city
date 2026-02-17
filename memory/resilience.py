#!/usr/bin/env python3
"""
DEPRECATED: Memory v2 has built-in resilience via SQLite + FTS5.

Use memory.v2.Memory instead, which provides:
- SQLite durability (no write-ahead log needed)
- FTS5 fallback (keyword search when Ollama unavailable)
- Graceful degradation automatically

Migration: python -m memory.cli migrate

---

Memory Resilience Layer (Gaps 2.1, 2.2, 2.3) - LEGACY v1

Gap 2.1: Memory Fails to Retrieve (Cognee down/returns garbage)
Gap 2.2: Memory Retrieval Too Slow (blocking agents)
Gap 2.3: Memory Writes Lost (writes don't persist)

This module provides:
1. MemoryFallback: Graceful degradation when Cognee fails
2. AsyncMemoryWithTimeout: Non-blocking retrieval with configurable timeout
3. WriteConfirmation: Retry logic with write-ahead log for durability

USAGE (DEPRECATED):
    from memory.resilience import ResilientMemory

    # Use instead of CogneeMemory for production
    memory = ResilientMemory()

    # Search with timeout and fallback
    results = memory.search("query", timeout_seconds=5)

    # Add with write confirmation
    memory_id = memory.add("content", confirm_write=True)

    # Check health
    health = memory.health_check()

USAGE (RECOMMENDED - v2):
    from memory import Memory

    m = Memory()
    m.add("content", metadata={"source": "factory"})
    results = m.search("query")  # Hybrid search with automatic fallback
    health = m.health()
"""

import warnings

warnings.warn(
    "ResilientMemory is deprecated. Memory v2 has built-in resilience. "
    "Use memory.v2.Memory instead. Run 'python -m memory.cli migrate' to migrate.",
    DeprecationWarning,
    stacklevel=2,
)

import json
import logging
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

# Configuration
DEFAULT_TIMEOUT_SECONDS = 5.0
MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 0.5
WAL_DIR = Path.home() / ".autonomous" / "paradise-city" / "memory" / "wal"
FALLBACK_CACHE_FILE = (
    Path.home() / ".autonomous" / "paradise-city" / "memory" / "fallback_cache.json"
)


class MemoryStatus(Enum):
    """Status of memory system."""

    HEALTHY = "healthy"  # Cognee working normally
    DEGRADED = "degraded"  # Using fallback cache
    SLOW = "slow"  # Cognee responding but slow
    UNAVAILABLE = "unavailable"  # Complete failure


class WriteStatus(Enum):
    """Status of a write operation."""

    CONFIRMED = "confirmed"  # Write persisted successfully
    PENDING = "pending"  # In WAL, not yet confirmed
    FAILED = "failed"  # Write failed, in retry queue


@dataclass
class WriteAheadLogEntry:
    """Entry in the write-ahead log."""

    id: str
    content: str
    metadata: dict
    timestamp: str
    status: WriteStatus = WriteStatus.PENDING
    retries: int = 0

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "content": self.content,
            "metadata": self.metadata,
            "timestamp": self.timestamp,
            "status": self.status.value,
            "retries": self.retries,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "WriteAheadLogEntry":
        return cls(
            id=data["id"],
            content=data["content"],
            metadata=data["metadata"],
            timestamp=data["timestamp"],
            status=WriteStatus(data["status"]),
            retries=data.get("retries", 0),
        )


@dataclass
class MemoryHealthReport:
    """Health status of memory system."""

    status: MemoryStatus
    cognee_available: bool
    cache_size: int
    pending_writes: int
    avg_response_time_ms: float
    last_check: str
    details: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "status": self.status.value,
            "cognee_available": self.cognee_available,
            "cache_size": self.cache_size,
            "pending_writes": self.pending_writes,
            "avg_response_time_ms": self.avg_response_time_ms,
            "last_check": self.last_check,
            "details": self.details,
        }


class FallbackCache:
    """
    Local fallback cache for Gap 2.1.

    When Cognee fails, we fall back to simple keyword search
    over locally cached entries. Better than nothing.
    """

    def __init__(self, cache_file: Path = FALLBACK_CACHE_FILE):
        self.cache_file = cache_file
        self._entries: list[dict] = []
        self._lock = threading.Lock()
        self._load()

    def _load(self) -> None:
        """Load cache from disk."""
        self.cache_file.parent.mkdir(parents=True, exist_ok=True)
        if self.cache_file.exists():
            try:
                self._entries = json.loads(self.cache_file.read_text())
            except (json.JSONDecodeError, OSError):
                self._entries = []

    def _save(self) -> None:
        """Save cache to disk atomically."""
        tmp_path = self.cache_file.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(self._entries, indent=2))
        tmp_path.rename(self.cache_file)

    def add(self, entry: dict) -> None:
        """Add entry to cache."""
        with self._lock:
            # Prevent duplicates by ID
            self._entries = [e for e in self._entries if e.get("id") != entry.get("id")]
            self._entries.insert(0, entry)
            # Keep cache bounded
            if len(self._entries) > 1000:
                self._entries = self._entries[:1000]
            self._save()

    def search(self, query: str, limit: int = 5) -> list[dict]:
        """Simple keyword search over cache."""
        query_lower = query.lower()
        query_words = set(query_lower.split())
        results = []

        with self._lock:
            for entry in self._entries:
                content = entry.get("content", "").lower()
                content_words = set(content.split())
                overlap = len(query_words & content_words)

                if overlap > 0 or query_lower in content:
                    results.append(
                        {
                            **entry,
                            "score": overlap + (0.5 if query_lower in content else 0),
                            "source": "fallback_cache",
                        }
                    )

        results.sort(key=lambda x: -x.get("score", 0))
        return results[:limit]

    def size(self) -> int:
        """Get cache size."""
        with self._lock:
            return len(self._entries)


class WriteAheadLog:
    """
    Write-ahead log for Gap 2.3.

    Writes go to WAL first, then to memory system.
    On failure, WAL entries can be replayed.
    """

    def __init__(self, wal_dir: Path = WAL_DIR):
        self.wal_dir = wal_dir
        self.wal_dir.mkdir(parents=True, exist_ok=True)
        self._entries: dict[str, WriteAheadLogEntry] = {}
        self._lock = threading.Lock()
        self._load()

    def _load(self) -> None:
        """Load pending entries from WAL."""
        for wal_file in self.wal_dir.glob("*.wal"):
            try:
                data = json.loads(wal_file.read_text())
                entry = WriteAheadLogEntry.from_dict(data)
                if entry.status == WriteStatus.PENDING:
                    self._entries[entry.id] = entry
            except (json.JSONDecodeError, OSError):
                pass

    def append(self, content: str, metadata: dict) -> WriteAheadLogEntry:
        """Append write to WAL."""
        entry = WriteAheadLogEntry(
            id=str(uuid.uuid4())[:12],
            content=content,
            metadata=metadata,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

        with self._lock:
            # Write to disk first (durability)
            wal_file = self.wal_dir / f"{entry.id}.wal"
            tmp_path = wal_file.with_suffix(".tmp")
            tmp_path.write_text(json.dumps(entry.to_dict(), indent=2))
            tmp_path.rename(wal_file)

            self._entries[entry.id] = entry

        return entry

    def confirm(self, entry_id: str) -> None:
        """Mark entry as confirmed and remove from WAL."""
        with self._lock:
            if entry_id in self._entries:
                del self._entries[entry_id]

            wal_file = self.wal_dir / f"{entry_id}.wal"
            if wal_file.exists():
                wal_file.unlink()

    def mark_failed(self, entry_id: str) -> None:
        """Mark entry as failed (for retry)."""
        with self._lock:
            if entry_id in self._entries:
                entry = self._entries[entry_id]
                entry.retries += 1
                if entry.retries >= MAX_RETRIES:
                    entry.status = WriteStatus.FAILED
                # Update on disk
                wal_file = self.wal_dir / f"{entry_id}.wal"
                wal_file.write_text(json.dumps(entry.to_dict(), indent=2))

    def get_pending(self) -> list[WriteAheadLogEntry]:
        """Get all pending writes for retry."""
        with self._lock:
            return [
                e
                for e in self._entries.values()
                if e.status == WriteStatus.PENDING and e.retries < MAX_RETRIES
            ]

    def pending_count(self) -> int:
        """Get count of pending writes."""
        with self._lock:
            return len([e for e in self._entries.values() if e.status == WriteStatus.PENDING])


class ResilientMemory:
    """
    Resilient memory system with fallback, timeout, and write confirmation.

    Wraps CogneeMemory with:
    - Gap 2.1: Fallback cache when Cognee fails
    - Gap 2.2: Timeout handling for slow retrievals
    - Gap 2.3: Write-ahead log for durability
    """

    def __init__(
        self,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        logger: Optional[logging.Logger] = None,
    ):
        self.timeout_seconds = timeout_seconds
        self.logger = logger or logging.getLogger("paradise.memory.resilience")

        # Components
        self.fallback_cache = FallbackCache()
        self.wal = WriteAheadLog()
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="memory_")

        # Health tracking
        self._response_times: list[float] = []
        self._cognee_available = True
        self._last_check: Optional[str] = None

        # Lazy load CogneeMemory
        self._cognee_memory = None

    def _get_cognee_memory(self):
        """Lazy load Memory v2."""
        if self._cognee_memory is None:
            try:
                from memory.v2 import Memory

                self._cognee_memory = Memory()
            except Exception as e:
                self.logger.warning(f"Failed to initialize Memory v2: {e}")
                self._cognee_available = False
        return self._cognee_memory

    def add(
        self,
        content: str,
        metadata: Optional[dict] = None,
        confirm_write: bool = True,
    ) -> str:
        """
        Add memory with optional write confirmation.

        Args:
            content: Content to store
            metadata: Optional metadata
            confirm_write: If True, use WAL for durability

        Returns:
            Memory ID
        """
        metadata = metadata or {}

        if confirm_write:
            # Write to WAL first (Gap 2.3)
            wal_entry = self.wal.append(content, metadata)
            memory_id = wal_entry.id

            try:
                # Attempt write to Cognee
                cognee = self._get_cognee_memory()
                if cognee:
                    cognee.add(content, metadata)

                # Also add to fallback cache
                self.fallback_cache.add(
                    {
                        "id": memory_id,
                        "content": content,
                        "metadata": metadata,
                        "created_at": wal_entry.timestamp,
                    }
                )

                # Confirm write
                self.wal.confirm(memory_id)
                self.logger.debug(f"Write confirmed: {memory_id}")

            except Exception as e:
                self.logger.warning(f"Cognee write failed, in WAL: {e}")
                self.wal.mark_failed(memory_id)
                self._cognee_available = False

                # Still add to fallback cache for immediate access
                self.fallback_cache.add(
                    {
                        "id": memory_id,
                        "content": content,
                        "metadata": metadata,
                        "created_at": wal_entry.timestamp,
                    }
                )

        else:
            # Simple write without WAL
            memory_id = str(uuid.uuid4())[:12]
            try:
                cognee = self._get_cognee_memory()
                if cognee:
                    cognee.add(content, metadata)
            except Exception as e:
                self.logger.warning(f"Cognee write failed: {e}")
                self._cognee_available = False

            self.fallback_cache.add(
                {
                    "id": memory_id,
                    "content": content,
                    "metadata": metadata,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }
            )

        return memory_id

    def search(
        self,
        query: str,
        limit: int = 5,
        timeout_seconds: Optional[float] = None,
    ) -> list[dict]:
        """
        Search with timeout and fallback.

        Args:
            query: Search query
            limit: Max results
            timeout_seconds: Override default timeout

        Returns:
            List of matching memories
        """
        timeout = timeout_seconds or self.timeout_seconds
        start_time = time.time()

        try:
            # Attempt Cognee search with timeout (Gap 2.2)
            future = self._executor.submit(self._search_cognee, query, limit)
            results = future.result(timeout=timeout)

            # Track response time
            elapsed = (time.time() - start_time) * 1000
            self._track_response(elapsed)
            self._cognee_available = True

            return results

        except FuturesTimeoutError:
            # Timeout - fall back to cache (Gap 2.2)
            self.logger.warning(f"Memory search timeout ({timeout}s), using fallback")
            self._track_response(timeout * 1000)
            return self._search_with_fallback(query, limit)

        except Exception as e:
            # Cognee failure - fall back to cache (Gap 2.1)
            self.logger.warning(f"Memory search failed: {e}, using fallback")
            self._cognee_available = False
            return self._search_with_fallback(query, limit)

    def _search_cognee(self, query: str, limit: int) -> list[dict]:
        """Search using CogneeMemory."""
        cognee = self._get_cognee_memory()
        if cognee:
            return cognee.search(query, limit)
        return []

    def _search_with_fallback(self, query: str, limit: int) -> list[dict]:
        """Search using fallback cache."""
        results = self.fallback_cache.search(query, limit)
        for r in results:
            r["source"] = "fallback"
        return results

    def _track_response(self, elapsed_ms: float) -> None:
        """Track response time for health monitoring."""
        self._response_times.append(elapsed_ms)
        if len(self._response_times) > 100:
            self._response_times = self._response_times[-100:]

    def retry_pending_writes(self) -> dict:
        """
        Retry pending writes from WAL.

        Returns:
            Dict with success/failure counts
        """
        pending = self.wal.get_pending()
        result = {"total": len(pending), "success": 0, "failed": 0}

        cognee = self._get_cognee_memory()
        if not cognee:
            self.logger.warning("Cognee unavailable, cannot retry writes")
            return result

        for entry in pending:
            try:
                cognee.add(entry.content, entry.metadata)
                self.wal.confirm(entry.id)
                result["success"] += 1
            except Exception as e:
                self.logger.warning(f"Retry failed for {entry.id}: {e}")
                self.wal.mark_failed(entry.id)
                result["failed"] += 1

        return result

    def health_check(self) -> MemoryHealthReport:
        """
        Check memory system health.

        Returns:
            MemoryHealthReport with status and metrics
        """
        self._last_check = datetime.now(timezone.utc).isoformat()

        # Calculate average response time
        avg_response = 0.0
        if self._response_times:
            avg_response = sum(self._response_times) / len(self._response_times)

        # Determine status
        if not self._cognee_available:
            status = MemoryStatus.DEGRADED
        elif avg_response > 3000:  # > 3 seconds average
            status = MemoryStatus.SLOW
        else:
            status = MemoryStatus.HEALTHY

        pending_writes = self.wal.pending_count()
        if pending_writes > 10:
            status = MemoryStatus.DEGRADED

        return MemoryHealthReport(
            status=status,
            cognee_available=self._cognee_available,
            cache_size=self.fallback_cache.size(),
            pending_writes=pending_writes,
            avg_response_time_ms=round(avg_response, 2),
            last_check=self._last_check,
            details={
                "response_samples": len(self._response_times),
                "timeout_seconds": self.timeout_seconds,
            },
        )

    def recent(self, limit: int = 3) -> list[dict]:
        """Get recent memories."""
        try:
            cognee = self._get_cognee_memory()
            if cognee and self._cognee_available:
                return cognee.recent(limit)
        except Exception:
            pass

        # Fallback to cache
        return self.fallback_cache._entries[:limit]

    def stats(self) -> dict:
        """Get memory statistics."""
        health = self.health_check()
        return {
            "status": health.status.value,
            "cognee_available": health.cognee_available,
            "cache_size": health.cache_size,
            "pending_writes": health.pending_writes,
            "avg_response_ms": health.avg_response_time_ms,
        }


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Memory Resilience Layer")
    parser.add_argument("command", choices=["health", "retry", "stats"], help="Command to run")
    args = parser.parse_args()

    memory = ResilientMemory()

    if args.command == "health":
        health = memory.health_check()
        print(json.dumps(health.to_dict(), indent=2))

    elif args.command == "retry":
        result = memory.retry_pending_writes()
        print(f"Retry results: {result}")

    elif args.command == "stats":
        stats = memory.stats()
        print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
