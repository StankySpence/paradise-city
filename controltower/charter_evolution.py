"""Charter evolution system for Paradise City."""

import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class CharterChange:
    """Proposed charter change."""

    building: str
    section: str
    change_type: str  # "add", "remove", "modify"
    content: str
    reason: str
    occurrences: int
    created_at: datetime
    approved: Optional[bool] = None
    approved_at: Optional[datetime] = None


class CharterEvolution:
    """
    Analyze feedback patterns and evolve charters.

    When a pattern appears 3+ times in feedback, propose a charter change.
    """

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = (
            db_path
            or Path.home()
            / ".autonomous"
            / "paradise-city"
            / "controltower"
            / "charter_evolution.db"
        )
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database."""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS proposals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    building TEXT NOT NULL,
                    section TEXT NOT NULL,
                    change_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    occurrences INTEGER DEFAULT 1,
                    created_at TEXT NOT NULL,
                    approved INTEGER,
                    approved_at TEXT
                );

                CREATE TABLE IF NOT EXISTS history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    building TEXT NOT NULL,
                    version_from TEXT NOT NULL,
                    version_to TEXT NOT NULL,
                    changes_json TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_proposals_building ON proposals(building);
            """)

        # Set secure permissions
        try:
            from core.security import secure_db_permissions

            secure_db_permissions(self.db_path)
        except ImportError:
            import os

            os.chmod(self.db_path, 0o600)

    def analyze_feedback(self, building: str, feedback_text: str) -> Optional[CharterChange]:
        """
        Analyze feedback and return proposal if pattern threshold reached.

        Args:
            building: Building name
            feedback_text: Feedback content to analyze

        Returns:
            CharterChange if threshold reached, None otherwise
        """
        # Extract potential anti-patterns from negative feedback
        anti_pattern_indicators = [
            (r"should not have|shouldn't have", "anti_patterns", "add"),
            (r"forgot to|failed to", "responsibilities", "add"),
            (r"missing|needs", "allowed_integrations", "add"),
            (r"wasted time on|unnecessary", "anti_patterns", "add"),
        ]

        for pattern, section, change_type in anti_pattern_indicators:
            if re.search(pattern, feedback_text, re.IGNORECASE):
                return self._record_and_check_threshold(
                    building=building,
                    section=section,
                    change_type=change_type,
                    content=feedback_text[:500],
                    reason=f"Pattern detected in feedback: {pattern}",
                )

        return None

    def _record_and_check_threshold(
        self,
        building: str,
        section: str,
        change_type: str,
        content: str,
        reason: str,
        threshold: int = 3,
    ) -> Optional[CharterChange]:
        """Record pattern and check if threshold reached."""
        now = datetime.now().isoformat()

        with sqlite3.connect(self.db_path) as conn:
            # Check for existing similar proposal
            existing = conn.execute(
                """
                SELECT id, occurrences FROM proposals
                WHERE building = ? AND section = ? AND approved IS NULL
                ORDER BY created_at DESC LIMIT 1
            """,
                (building, section),
            ).fetchone()

            if existing:
                new_count = existing[1] + 1
                conn.execute(
                    "UPDATE proposals SET occurrences = ? WHERE id = ?", (new_count, existing[0])
                )

                if new_count >= threshold:
                    row = conn.execute(
                        "SELECT * FROM proposals WHERE id = ?", (existing[0],)
                    ).fetchone()
                    return CharterChange(
                        building=row[1],
                        section=row[2],
                        change_type=row[3],
                        content=row[4],
                        reason=row[5],
                        occurrences=row[6],
                        created_at=datetime.fromisoformat(row[7]),
                    )
            else:
                conn.execute(
                    """
                    INSERT INTO proposals (building, section, change_type, content, reason, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """,
                    (building, section, change_type, content, reason, now),
                )

        return None

    def get_pending_proposals(self, building: Optional[str] = None) -> list[CharterChange]:
        """Get all pending (unapproved) proposals."""
        with sqlite3.connect(self.db_path) as conn:
            if building:
                rows = conn.execute(
                    """
                    SELECT * FROM proposals
                    WHERE building = ? AND approved IS NULL
                    ORDER BY occurrences DESC
                """,
                    (building,),
                ).fetchall()
            else:
                rows = conn.execute("""
                    SELECT * FROM proposals
                    WHERE approved IS NULL
                    ORDER BY occurrences DESC
                """).fetchall()

        return [
            CharterChange(
                building=row[1],
                section=row[2],
                change_type=row[3],
                content=row[4],
                reason=row[5],
                occurrences=row[6],
                created_at=datetime.fromisoformat(row[7]),
            )
            for row in rows
        ]

    def approve_proposal(self, proposal_id: int) -> None:
        """Approve a charter change proposal."""
        now = datetime.now().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE proposals SET approved = 1, approved_at = ? WHERE id = ?",
                (now, proposal_id),
            )

    def reject_proposal(self, proposal_id: int) -> None:
        """Reject a charter change proposal."""
        now = datetime.now().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE proposals SET approved = 0, approved_at = ? WHERE id = ?",
                (now, proposal_id),
            )
