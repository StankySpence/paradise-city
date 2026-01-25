#!/usr/bin/env python3
"""
Decision Recording System

Records iteration boundary decisions for learning.
NEVER SKIP recording a decision - this is how the system learns.

Usage:
    # Present options and record choice
    python decisions.py present <ticket-id> --options "A: Do X" "B: Do Y" "C: Do Z"
    python decisions.py record <ticket-id> --choice A --reasoning "X is faster"

    # Review past decisions
    python decisions.py history <ticket-id>
    python decisions.py search "auth pattern"
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

KITCHEN_ROOT = Path.home() / ".autonomous" / "kitchen"
DECISIONS_DIR = KITCHEN_ROOT / "decisions"
DECISIONS_DB = KITCHEN_ROOT / "decisions.db"


class DecisionStore:
    """SQLite-backed decision recording with learning extraction."""

    def __init__(self, db_path: Path = DECISIONS_DB):
        self.db_path = db_path
        self.decisions_dir = DECISIONS_DIR
        self.decisions_dir.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id TEXT NOT NULL,
                    phase INTEGER DEFAULT 1,
                    title TEXT,
                    options TEXT NOT NULL,       -- JSON array of options
                    choice TEXT NOT NULL,        -- Which option was chosen
                    reasoning TEXT,              -- Why this choice
                    rejected_reasons TEXT,       -- JSON: {option: reason}
                    context_for_future TEXT,     -- What future sessions should know
                    station TEXT,
                    created_at TEXT DEFAULT (datetime('now'))
                );

                CREATE TABLE IF NOT EXISTS learnings_extracted (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    decision_id INTEGER NOT NULL,
                    learning TEXT NOT NULL,
                    category TEXT,               -- 'pattern', 'anti-pattern', 'preference'
                    confidence REAL DEFAULT 0.5,
                    applied_count INTEGER DEFAULT 0,
                    created_at TEXT DEFAULT (datetime('now')),
                    FOREIGN KEY (decision_id) REFERENCES decisions(id)
                );

                CREATE INDEX IF NOT EXISTS idx_decisions_ticket ON decisions(ticket_id);
                CREATE INDEX IF NOT EXISTS idx_decisions_station ON decisions(station);
                CREATE INDEX IF NOT EXISTS idx_learnings_category ON learnings_extracted(category);
            """)

    def present_options(
        self,
        ticket_id: str,
        options: list[dict],
        title: Optional[str] = None,
        station: Optional[str] = None
    ) -> int:
        """
        Present options for human review.

        Args:
            ticket_id: The ticket being decided on
            options: List of {"label": "A", "description": "Do X"}
            title: Decision title
            station: Which station is presenting

        Returns:
            Decision ID (pending choice)
        """
        # Create pending decision file
        (self.decisions_dir / ticket_id).mkdir(parents=True, exist_ok=True)

        pending_file = self.decisions_dir / ticket_id / "pending.md"

        content = f"""# Decision Required: {title or 'Choose Approach'}

**Ticket:** {ticket_id}
**Station:** {station or 'unknown'}
**Time:** {datetime.now().isoformat()}

## Options

"""
        for opt in options:
            content += f"### Option {opt['label']}\n{opt['description']}\n\n"

        content += """## Your Choice

Please respond with:
- Which option (A, B, C, etc.)
- Your reasoning
- Why you rejected the alternatives

---
*This decision will be recorded for system learning.*
"""

        pending_file.write_text(content)

        # Insert pending record
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                INSERT INTO decisions (ticket_id, title, options, choice, station)
                VALUES (?, ?, ?, 'PENDING', ?)
            """, (ticket_id, title, json.dumps(options), station))
            return cursor.lastrowid

    def record_choice(
        self,
        ticket_id: str,
        choice: str,
        reasoning: str,
        rejected_reasons: Optional[dict] = None,
        context_for_future: Optional[str] = None,
        decision_id: Optional[int] = None
    ) -> int:
        """
        Record the human's choice. NEVER SKIP THIS.

        Args:
            ticket_id: The ticket
            choice: Which option was chosen (A, B, C, or "Modified: ...")
            reasoning: Why this choice was made
            rejected_reasons: {option: reason} for rejected alternatives
            context_for_future: What future sessions should know
            decision_id: If updating existing pending decision

        Returns:
            Decision ID
        """
        timestamp = datetime.now()

        with sqlite3.connect(self.db_path) as conn:
            if decision_id:
                # Update pending decision
                conn.execute("""
                    UPDATE decisions
                    SET choice = ?, reasoning = ?, rejected_reasons = ?,
                        context_for_future = ?, created_at = ?
                    WHERE id = ?
                """, (
                    choice, reasoning,
                    json.dumps(rejected_reasons) if rejected_reasons else None,
                    context_for_future,
                    timestamp.isoformat(),
                    decision_id
                ))
            else:
                # Get latest pending for this ticket
                cursor = conn.execute("""
                    SELECT id, options, title, station FROM decisions
                    WHERE ticket_id = ? AND choice = 'PENDING'
                    ORDER BY id DESC LIMIT 1
                """, (ticket_id,))
                row = cursor.fetchone()

                if row:
                    decision_id = row[0]
                    conn.execute("""
                        UPDATE decisions
                        SET choice = ?, reasoning = ?, rejected_reasons = ?,
                            context_for_future = ?, created_at = ?
                        WHERE id = ?
                    """, (
                        choice, reasoning,
                        json.dumps(rejected_reasons) if rejected_reasons else None,
                        context_for_future,
                        timestamp.isoformat(),
                        decision_id
                    ))
                else:
                    # Create new decision record
                    cursor = conn.execute("""
                        INSERT INTO decisions (
                            ticket_id, choice, reasoning, rejected_reasons,
                            context_for_future, options
                        ) VALUES (?, ?, ?, ?, ?, '[]')
                    """, (
                        ticket_id, choice, reasoning,
                        json.dumps(rejected_reasons) if rejected_reasons else None,
                        context_for_future
                    ))
                    decision_id = cursor.lastrowid

        # Write decision file
        self._write_decision_file(ticket_id, decision_id, timestamp)

        # Remove pending file
        pending = self.decisions_dir / ticket_id / "pending.md"
        if pending.exists():
            pending.unlink()

        return decision_id

    def _write_decision_file(self, ticket_id: str, decision_id: int, timestamp: datetime):
        """Write the decision to a markdown file for human readability."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT * FROM decisions WHERE id = ?
            """, (decision_id,))
            row = cursor.fetchone()
            if not row:
                return

        (self.decisions_dir / ticket_id).mkdir(parents=True, exist_ok=True)

        filename = f"{timestamp.strftime('%Y%m%d_%H%M%S')}-{decision_id}.md"
        path = self.decisions_dir / ticket_id / filename

        options = json.loads(row["options"]) if row["options"] else []
        rejected = json.loads(row["rejected_reasons"]) if row["rejected_reasons"] else {}

        content = f"""# Decision: {row['title'] or 'Approach Selection'}

**Ticket:** {ticket_id}
**Phase:** {row['phase']}
**Station:** {row['station'] or 'N/A'}
**Timestamp:** {row['created_at']}

## Options Presented
"""
        for opt in options:
            content += f"- **{opt.get('label', '?')}:** {opt.get('description', 'N/A')}\n"

        content += f"""
## Choice: {row['choice']}

## Reasoning
{row['reasoning'] or 'Not provided'}

## Rejected Alternatives
"""
        if rejected:
            for opt, reason in rejected.items():
                content += f"- **{opt} rejected because:** {reason}\n"
        else:
            content += "Not specified\n"

        if row['context_for_future']:
            content += f"""
## Context for Future Sessions
{row['context_for_future']}
"""

        path.write_text(content)

    def extract_learning(
        self,
        decision_id: int,
        learning: str,
        category: str = "pattern"
    ) -> int:
        """Extract a learning from a decision for future use."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                INSERT INTO learnings_extracted (decision_id, learning, category)
                VALUES (?, ?, ?)
            """, (decision_id, learning, category))
            return cursor.lastrowid

    def get_relevant_learnings(
        self,
        query: str,
        category: Optional[str] = None,
        limit: int = 5
    ) -> list[dict]:
        """Get learnings relevant to a query."""
        # Simple keyword matching for now
        keywords = query.lower().split()

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row

            sql = "SELECT * FROM learnings_extracted WHERE 1=1"
            params = []

            if category:
                sql += " AND category = ?"
                params.append(category)

            sql += " ORDER BY applied_count DESC, confidence DESC"

            cursor = conn.execute(sql, params)

            results = []
            for row in cursor.fetchall():
                # Score by keyword overlap
                learning_lower = row["learning"].lower()
                score = sum(1 for kw in keywords if kw in learning_lower)
                if score > 0:
                    results.append({
                        "id": row["id"],
                        "learning": row["learning"],
                        "category": row["category"],
                        "confidence": row["confidence"],
                        "score": score
                    })

            results.sort(key=lambda x: -x["score"])
            return results[:limit]

    def get_history(self, ticket_id: str) -> list[dict]:
        """Get decision history for a ticket."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT * FROM decisions
                WHERE ticket_id = ? AND choice != 'PENDING'
                ORDER BY phase, created_at
            """, (ticket_id,))

            return [dict(row) for row in cursor.fetchall()]

    def search_decisions(self, query: str, limit: int = 10) -> list[dict]:
        """Search past decisions."""
        keywords = query.lower().split()

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT * FROM decisions
                WHERE choice != 'PENDING'
                ORDER BY created_at DESC
            """)

            results = []
            for row in cursor.fetchall():
                searchable = f"{row['title'] or ''} {row['reasoning'] or ''} {row['context_for_future'] or ''}".lower()
                score = sum(1 for kw in keywords if kw in searchable)
                if score > 0:
                    results.append({
                        "id": row["id"],
                        "ticket_id": row["ticket_id"],
                        "title": row["title"],
                        "choice": row["choice"],
                        "reasoning": row["reasoning"][:100] if row["reasoning"] else None,
                        "created_at": row["created_at"],
                        "score": score
                    })

            results.sort(key=lambda x: -x["score"])
            return results[:limit]

    def get_stats(self) -> dict:
        """Get decision statistics."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            stats = {}

            # Total decisions
            cursor.execute("SELECT COUNT(*) FROM decisions WHERE choice != 'PENDING'")
            stats["total_decisions"] = cursor.fetchone()[0]

            # Pending decisions
            cursor.execute("SELECT COUNT(*) FROM decisions WHERE choice = 'PENDING'")
            stats["pending_decisions"] = cursor.fetchone()[0]

            # By station
            cursor.execute("""
                SELECT station, COUNT(*) FROM decisions
                WHERE choice != 'PENDING' AND station IS NOT NULL
                GROUP BY station
            """)
            stats["by_station"] = dict(cursor.fetchall())

            # Learnings extracted
            cursor.execute("SELECT COUNT(*) FROM learnings_extracted")
            stats["learnings_extracted"] = cursor.fetchone()[0]

            # By category
            cursor.execute("""
                SELECT category, COUNT(*) FROM learnings_extracted
                GROUP BY category
            """)
            stats["learnings_by_category"] = dict(cursor.fetchall())

            return stats


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Decision Recording System")
    subparsers = parser.add_subparsers(dest="command")

    # Present command
    present_parser = subparsers.add_parser("present", help="Present options")
    present_parser.add_argument("ticket_id")
    present_parser.add_argument("--options", nargs="+", required=True,
                                help="Options in format 'A: description'")
    present_parser.add_argument("--title")
    present_parser.add_argument("--station")

    # Record command
    record_parser = subparsers.add_parser("record", help="Record choice")
    record_parser.add_argument("ticket_id")
    record_parser.add_argument("--choice", required=True)
    record_parser.add_argument("--reasoning", required=True)
    record_parser.add_argument("--rejected", nargs="*",
                               help="Rejected reasons: 'B:reason' 'C:reason'")
    record_parser.add_argument("--context")

    # History command
    history_parser = subparsers.add_parser("history", help="View decision history")
    history_parser.add_argument("ticket_id")

    # Search command
    search_parser = subparsers.add_parser("search", help="Search decisions")
    search_parser.add_argument("query")

    # Stats command
    subparsers.add_parser("stats", help="Show statistics")

    args = parser.parse_args()
    store = DecisionStore()

    if args.command == "present":
        options = []
        for opt in args.options:
            if ":" in opt:
                label, desc = opt.split(":", 1)
                options.append({"label": label.strip(), "description": desc.strip()})
            else:
                options.append({"label": "?", "description": opt})

        decision_id = store.present_options(
            args.ticket_id,
            options,
            title=args.title,
            station=args.station
        )
        print(f"Options presented for {args.ticket_id} (decision #{decision_id})")
        print(f"Pending file: ~/.autonomous/kitchen/decisions/{args.ticket_id}/pending.md")

    elif args.command == "record":
        rejected = {}
        if args.rejected:
            for r in args.rejected:
                if ":" in r:
                    opt, reason = r.split(":", 1)
                    rejected[opt.strip()] = reason.strip()

        decision_id = store.record_choice(
            args.ticket_id,
            args.choice,
            args.reasoning,
            rejected_reasons=rejected if rejected else None,
            context_for_future=args.context
        )
        print(f"Decision recorded: #{decision_id}")
        print(f"Choice: {args.choice}")

    elif args.command == "history":
        history = store.get_history(args.ticket_id)
        if history:
            print(f"Decision history for {args.ticket_id}:")
            for d in history:
                print(f"\n  Phase {d['phase']}: {d['title'] or 'N/A'}")
                print(f"    Choice: {d['choice']}")
                if d['reasoning']:
                    print(f"    Reasoning: {d['reasoning'][:60]}...")
        else:
            print(f"No decisions found for {args.ticket_id}")

    elif args.command == "search":
        results = store.search_decisions(args.query)
        if results:
            print(f"Found {len(results)} decision(s):")
            for r in results:
                print(f"\n  [{r['ticket_id']}] {r['title'] or 'N/A'}")
                print(f"    Choice: {r['choice']}")
                if r['reasoning']:
                    print(f"    Why: {r['reasoning']}")
        else:
            print("No matching decisions found")

    elif args.command == "stats":
        stats = store.get_stats()
        print(json.dumps(stats, indent=2))

    else:
        parser.print_help()
