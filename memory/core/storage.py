"""
Memory Storage - Paradise City Memory v2

SQLite storage with FTS5 full-text search and vector embeddings.

Features:
    - SQLite database at ~/.autonomous/paradise-city/memory/memory.db
    - FTS5 virtual table for BM25 full-text search
    - Separate embeddings table for vector storage
    - ACID transactions with WAL mode for concurrent access

Usage:
    from memory.core.storage import Storage

    storage = Storage()
    entry = MemoryEntry(content="test")
    storage.add(entry)
    results = storage.search_fts("test")
    print(storage.health())
"""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from memory.core.entry import MemoryEntry, MemoryState
from memory.core.config import get_config


class Storage:
    """
    SQLite storage backend for Memory v2.

    Uses FTS5 for full-text search and a separate table for vector embeddings.
    """

    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize storage.

        Args:
            db_path: Optional custom database path. Defaults to config.data_dir/memory.db
        """
        if db_path is None:
            config = get_config()
            db_path = config.data_dir / "memory.db"

        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema."""
        with self._connection() as conn:
            # Enable WAL mode for better concurrent access
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")

            # Main memories table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    metadata TEXT DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    stability REAL DEFAULT 1.0,
                    difficulty REAL DEFAULT 0.3,
                    retrievability REAL DEFAULT 1.0,
                    due_date TEXT,
                    state TEXT DEFAULT 'active',
                    last_reviewed TEXT,
                    review_count INTEGER DEFAULT 0
                )
            """)

            # FTS5 virtual table for full-text search
            # Uses content sync to mirror the memories table
            conn.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
                    content,
                    metadata,
                    content=memories,
                    content_rowid=rowid
                )
            """)

            # Triggers to keep FTS in sync with memories table
            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS memories_ai AFTER INSERT ON memories BEGIN
                    INSERT INTO memories_fts(rowid, content, metadata)
                    VALUES (new.rowid, new.content, new.metadata);
                END
            """)

            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS memories_ad AFTER DELETE ON memories BEGIN
                    INSERT INTO memories_fts(memories_fts, rowid, content, metadata)
                    VALUES ('delete', old.rowid, old.content, old.metadata);
                END
            """)

            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS memories_au AFTER UPDATE ON memories BEGIN
                    INSERT INTO memories_fts(memories_fts, rowid, content, metadata)
                    VALUES ('delete', old.rowid, old.content, old.metadata);
                    INSERT INTO memories_fts(rowid, content, metadata)
                    VALUES (new.rowid, new.content, new.metadata);
                END
            """)

            # Embeddings table for vector storage
            # Stored separately for efficiency (embeddings can be large)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS embeddings (
                    memory_id TEXT PRIMARY KEY,
                    embedding BLOB NOT NULL,
                    model TEXT NOT NULL,
                    dimensions INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (memory_id) REFERENCES memories(id) ON DELETE CASCADE
                )
            """)

            # Indexes for common queries
            conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_state ON memories(state)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_due_date ON memories(due_date)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_retrievability ON memories(retrievability)")

            conn.commit()

    @contextmanager
    def _connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def add(self, entry: MemoryEntry) -> str:
        """
        Add a memory entry to storage.

        Args:
            entry: MemoryEntry to add

        Returns:
            ID of the added entry
        """
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO memories (
                    id, content, metadata, created_at, updated_at,
                    stability, difficulty, retrievability, due_date,
                    state, last_reviewed, review_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.id,
                    entry.content,
                    json.dumps(entry.metadata),
                    entry.created_at.isoformat(),
                    entry.updated_at.isoformat(),
                    entry.stability,
                    entry.difficulty,
                    entry.retrievability,
                    entry.due_date.isoformat() if entry.due_date else None,
                    entry.state.value,
                    entry.last_reviewed.isoformat() if entry.last_reviewed else None,
                    entry.review_count,
                ),
            )

            # Store embedding if present
            if entry.embedding:
                self._store_embedding(conn, entry.id, entry.embedding)

            conn.commit()

        return entry.id

    def get(self, memory_id: str) -> Optional[MemoryEntry]:
        """
        Get a memory entry by ID.

        Args:
            memory_id: ID of the memory to retrieve

        Returns:
            MemoryEntry or None if not found
        """
        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()

            if row is None:
                return None

            return self._row_to_entry(row, conn)

    def update(self, entry: MemoryEntry) -> bool:
        """
        Update a memory entry.

        Args:
            entry: MemoryEntry with updated fields

        Returns:
            True if updated, False if not found
        """
        entry.updated_at = datetime.now()

        with self._connection() as conn:
            cursor = conn.execute(
                """
                UPDATE memories SET
                    content = ?,
                    metadata = ?,
                    updated_at = ?,
                    stability = ?,
                    difficulty = ?,
                    retrievability = ?,
                    due_date = ?,
                    state = ?,
                    last_reviewed = ?,
                    review_count = ?
                WHERE id = ?
                """,
                (
                    entry.content,
                    json.dumps(entry.metadata),
                    entry.updated_at.isoformat(),
                    entry.stability,
                    entry.difficulty,
                    entry.retrievability,
                    entry.due_date.isoformat() if entry.due_date else None,
                    entry.state.value,
                    entry.last_reviewed.isoformat() if entry.last_reviewed else None,
                    entry.review_count,
                    entry.id,
                ),
            )

            # Update embedding if present
            if entry.embedding:
                self._store_embedding(conn, entry.id, entry.embedding)

            conn.commit()

        return cursor.rowcount > 0

    def delete(self, memory_id: str) -> bool:
        """
        Delete a memory entry.

        Args:
            memory_id: ID of the memory to delete

        Returns:
            True if deleted, False if not found
        """
        with self._connection() as conn:
            # Delete embedding first (foreign key)
            conn.execute("DELETE FROM embeddings WHERE memory_id = ?", (memory_id,))

            cursor = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            conn.commit()

        return cursor.rowcount > 0

    def search_fts(
        self,
        query: str,
        limit: int = 10,
        state_filter: Optional[list[MemoryState]] = None,
    ) -> list[MemoryEntry]:
        """
        Full-text search using FTS5 with BM25 ranking.

        Args:
            query: Search query (supports FTS5 syntax)
            limit: Maximum results to return
            state_filter: Optional list of states to filter by

        Returns:
            List of matching MemoryEntry objects, ranked by relevance
        """
        with self._connection() as conn:
            # Build query with optional state filter
            sql = """
                SELECT m.*, bm25(memories_fts) AS rank
                FROM memories m
                JOIN memories_fts ON m.rowid = memories_fts.rowid
                WHERE memories_fts MATCH ?
            """
            params: list[Any] = [query]

            if state_filter:
                placeholders = ",".join("?" * len(state_filter))
                sql += f" AND m.state IN ({placeholders})"
                params.extend([s.value for s in state_filter])

            sql += " ORDER BY rank LIMIT ?"
            params.append(limit)

            rows = conn.execute(sql, params).fetchall()

            return [self._row_to_entry(row, conn) for row in rows]

    def list_all(
        self,
        limit: int = 100,
        offset: int = 0,
        state_filter: Optional[list[MemoryState]] = None,
    ) -> list[MemoryEntry]:
        """
        List all memories with optional filtering.

        Args:
            limit: Maximum results to return
            offset: Number of results to skip
            state_filter: Optional list of states to filter by

        Returns:
            List of MemoryEntry objects
        """
        with self._connection() as conn:
            sql = "SELECT * FROM memories"
            params: list[Any] = []

            if state_filter:
                placeholders = ",".join("?" * len(state_filter))
                sql += f" WHERE state IN ({placeholders})"
                params.extend([s.value for s in state_filter])

            sql += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
            params.extend([limit, offset])

            rows = conn.execute(sql, params).fetchall()

            return [self._row_to_entry(row, conn) for row in rows]

    def get_due(self, before: Optional[datetime] = None) -> list[MemoryEntry]:
        """
        Get memories due for review.

        Args:
            before: Get memories due before this time (default: now)

        Returns:
            List of memories due for review
        """
        if before is None:
            before = datetime.now()

        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM memories
                WHERE due_date <= ? AND state != ?
                ORDER BY due_date ASC
                """,
                (before.isoformat(), MemoryState.UNAVAILABLE.value),
            ).fetchall()

            return [self._row_to_entry(row, conn) for row in rows]

    def count(self, state_filter: Optional[list[MemoryState]] = None) -> int:
        """
        Count memories.

        Args:
            state_filter: Optional list of states to filter by

        Returns:
            Number of memories
        """
        with self._connection() as conn:
            if state_filter:
                placeholders = ",".join("?" * len(state_filter))
                result = conn.execute(
                    f"SELECT COUNT(*) FROM memories WHERE state IN ({placeholders})",
                    [s.value for s in state_filter],
                ).fetchone()
            else:
                result = conn.execute("SELECT COUNT(*) FROM memories").fetchone()

            return result[0] if result else 0

    def health(self) -> dict[str, Any]:
        """
        Get storage health information.

        Returns:
            Dictionary with health metrics
        """
        with self._connection() as conn:
            total = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]

            state_counts = {}
            for state in MemoryState:
                count = conn.execute(
                    "SELECT COUNT(*) FROM memories WHERE state = ?", (state.value,)
                ).fetchone()[0]
                state_counts[state.value] = count

            embedding_count = conn.execute(
                "SELECT COUNT(*) FROM embeddings"
            ).fetchone()[0]

            # Database file size
            db_size = self.db_path.stat().st_size if self.db_path.exists() else 0

            # FTS index health
            fts_ok = True
            try:
                conn.execute("SELECT * FROM memories_fts LIMIT 1")
            except sqlite3.OperationalError:
                fts_ok = False

        return {
            "status": "healthy" if fts_ok else "degraded",
            "db_path": str(self.db_path),
            "db_size_bytes": db_size,
            "db_size_mb": round(db_size / 1024 / 1024, 2),
            "total_memories": total,
            "state_counts": state_counts,
            "embeddings_count": embedding_count,
            "fts_index_ok": fts_ok,
        }

    def _row_to_entry(self, row: sqlite3.Row, conn: sqlite3.Connection) -> MemoryEntry:
        """Convert a database row to MemoryEntry."""
        # Get embedding if exists
        embedding = None
        emb_row = conn.execute(
            "SELECT embedding FROM embeddings WHERE memory_id = ?", (row["id"],)
        ).fetchone()
        if emb_row:
            embedding = json.loads(emb_row["embedding"])

        return MemoryEntry.from_dict(
            {
                "id": row["id"],
                "content": row["content"],
                "metadata": json.loads(row["metadata"]) if row["metadata"] else {},
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "stability": row["stability"],
                "difficulty": row["difficulty"],
                "retrievability": row["retrievability"],
                "due_date": row["due_date"],
                "state": row["state"],
                "last_reviewed": row["last_reviewed"],
                "review_count": row["review_count"],
                "embedding": embedding,
            }
        )

    def _store_embedding(
        self, conn: sqlite3.Connection, memory_id: str, embedding: list[float]
    ) -> None:
        """Store or update an embedding."""
        config = get_config()
        conn.execute(
            """
            INSERT OR REPLACE INTO embeddings (memory_id, embedding, model, dimensions, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                memory_id,
                json.dumps(embedding),
                config.embedding_model,
                len(embedding),
                datetime.now().isoformat(),
            ),
        )

    def get_embedding(self, memory_id: str) -> Optional[list[float]]:
        """
        Get embedding for a memory.

        Args:
            memory_id: ID of the memory

        Returns:
            Embedding vector or None
        """
        with self._connection() as conn:
            row = conn.execute(
                "SELECT embedding FROM embeddings WHERE memory_id = ?", (memory_id,)
            ).fetchone()

            if row:
                return json.loads(row["embedding"])

            return None

    def get_all_embeddings(self) -> list[tuple[str, list[float]]]:
        """
        Get all embeddings for vector search.

        Returns:
            List of (memory_id, embedding) tuples
        """
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT memory_id, embedding FROM embeddings"
            ).fetchall()

            return [(row["memory_id"], json.loads(row["embedding"])) for row in rows]

    def vacuum(self) -> None:
        """Compact the database."""
        with self._connection() as conn:
            conn.execute("VACUUM")

    def rebuild_fts(self) -> None:
        """Rebuild FTS index."""
        with self._connection() as conn:
            conn.execute("INSERT INTO memories_fts(memories_fts) VALUES('rebuild')")
            conn.commit()
