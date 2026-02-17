"""Charter version history tracking."""

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class CharterVersion:
    """A charter version entry."""

    building: str
    version: str
    content_hash: str
    created_at: datetime
    changes_summary: str
    author: str = "system"


class CharterHistory:
    """
    Track charter version history with rollback support.
    """

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = (
            db_path
            or Path.home() / ".autonomous" / "paradise-city" / "immigration" / "charter_history.db"
        )
        self.backup_dir = self.db_path.parent / "charter_backups"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database."""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    building TEXT NOT NULL,
                    version TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    changes_summary TEXT,
                    author TEXT DEFAULT 'system'
                );

                CREATE INDEX IF NOT EXISTS idx_versions_building ON versions(building);
            """)

        # Set secure permissions
        try:
            from core.security import secure_db_permissions

            secure_db_permissions(self.db_path)
        except ImportError:
            import os

            os.chmod(self.db_path, 0o600)

    def _compute_hash(self, content: str) -> str:
        """Compute content hash."""
        import hashlib

        return hashlib.sha256(content.encode()).hexdigest()[:16]

    def record_version(
        self,
        building: str,
        version: str,
        content: str,
        changes_summary: str,
        author: str = "system",
    ) -> None:
        """
        Record a new charter version.

        Args:
            building: Building name
            version: Version string (e.g., "1.0.1")
            content: Full charter content
            changes_summary: Description of changes
            author: Who made the change
        """
        now = datetime.now()
        content_hash = self._compute_hash(content)

        # Save backup
        backup_path = self.backup_dir / f"{building}-{version}-{now.strftime('%Y%m%d%H%M%S')}.md"
        backup_path.write_text(content)

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO versions (building, version, content_hash, created_at, changes_summary, author)
                VALUES (?, ?, ?, ?, ?, ?)
            """,
                (building, version, content_hash, now.isoformat(), changes_summary, author),
            )

    def get_history(self, building: str, limit: int = 10) -> list[CharterVersion]:
        """Get version history for a building."""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT building, version, content_hash, created_at, changes_summary, author
                FROM versions
                WHERE building = ?
                ORDER BY created_at DESC
                LIMIT ?
            """,
                (building, limit),
            ).fetchall()

        return [
            CharterVersion(
                building=row[0],
                version=row[1],
                content_hash=row[2],
                created_at=datetime.fromisoformat(row[3]),
                changes_summary=row[4] or "",
                author=row[5] or "system",
            )
            for row in rows
        ]

    def get_backup(self, building: str, version: str) -> Optional[str]:
        """Get backup content for a specific version."""
        # Find matching backup
        for backup in sorted(self.backup_dir.glob(f"{building}-{version}-*.md"), reverse=True):
            return backup.read_text()
        return None

    def rollback(self, building: str, version: str, charter_path: Path) -> bool:
        """
        Rollback charter to a previous version.

        Args:
            building: Building name
            version: Version to rollback to
            charter_path: Path to CHARTER.md file

        Returns:
            True if rollback successful
        """
        content = self.get_backup(building, version)
        if not content:
            return False

        # Backup current before rollback
        if charter_path.exists():
            current = charter_path.read_text()
            self.record_version(
                building=building,
                version="pre-rollback",
                content=current,
                changes_summary=f"Backup before rollback to {version}",
                author="system",
            )

        # Write rollback content
        charter_path.write_text(content)

        # Record rollback
        self.record_version(
            building=building,
            version=version,
            content=content,
            changes_summary=f"Rollback to version {version}",
            author="system",
        )

        return True

    def compare_versions(self, building: str, v1: str, v2: str) -> dict:
        """Compare two charter versions."""
        content1 = self.get_backup(building, v1)
        content2 = self.get_backup(building, v2)

        if not content1 or not content2:
            return {"error": "Version not found"}

        # Simple line-based diff
        lines1 = set(content1.split("\n"))
        lines2 = set(content2.split("\n"))

        return {
            "v1": v1,
            "v2": v2,
            "added": list(lines2 - lines1)[:20],
            "removed": list(lines1 - lines2)[:20],
            "v1_lines": len(content1.split("\n")),
            "v2_lines": len(content2.split("\n")),
        }
