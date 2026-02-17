#!/usr/bin/env python3
"""
Cross-Station Pattern Sharing

Enables stations to learn from each other's successes and failures.
Patterns are extracted from completed plates and stored in a shared
knowledge base that all stations can query.

Usage:
    python patterns.py extract           # Extract patterns from recent plates
    python patterns.py query "test fail" # Find relevant patterns
    python patterns.py stats             # Show pattern statistics
"""

import json
import re
import sqlite3
from pathlib import Path
from typing import Optional

FACTORY_ROOT = Path.home() / ".autonomous" / "factory"
PLATES_DIR = FACTORY_ROOT / "plates"
PATTERNS_DB = FACTORY_ROOT / "patterns.db"


class PatternStore:
    """SQLite-backed pattern store with similarity search."""

    def __init__(self, db_path: Path = PATTERNS_DB):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS patterns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pattern_type TEXT NOT NULL,  -- 'success', 'failure', 'optimization'
                    station TEXT,
                    keywords TEXT NOT NULL,      -- JSON array
                    description TEXT NOT NULL,
                    solution TEXT,               -- What worked (or didn't)
                    context TEXT,                -- Additional context JSON
                    source_ticket TEXT,
                    occurrences INTEGER DEFAULT 1,
                    last_seen TEXT,
                    created_at TEXT DEFAULT (datetime('now'))
                );

                CREATE TABLE IF NOT EXISTS pattern_applications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pattern_id INTEGER NOT NULL,
                    ticket_id TEXT NOT NULL,
                    applied_at TEXT DEFAULT (datetime('now')),
                    helpful BOOLEAN,
                    feedback TEXT,
                    FOREIGN KEY (pattern_id) REFERENCES patterns(id)
                );

                CREATE INDEX IF NOT EXISTS idx_patterns_station ON patterns(station);
                CREATE INDEX IF NOT EXISTS idx_patterns_type ON patterns(pattern_type);
                CREATE INDEX IF NOT EXISTS idx_patterns_keywords ON patterns(keywords);
            """)

    def extract_keywords(self, text: str) -> list[str]:
        """Extract meaningful keywords from text."""
        # Common programming/task terms to keep
        keep_patterns = [
            r"\b(test|build|deploy|api|auth|database|cache|queue|error|bug|fix|feature)\b",
            r"\b(async|sync|timeout|retry|fail|success|optimize|refactor)\b",
            r"\b(import|export|config|setup|init|create|delete|update)\b",
        ]

        text_lower = text.lower()
        keywords = set()

        for pattern in keep_patterns:
            keywords.update(re.findall(pattern, text_lower))

        # Also extract any PascalCase or snake_case identifiers
        keywords.update(re.findall(r"\b[a-z]+_[a-z]+\b", text_lower))

        return list(keywords)[:10]  # Limit to 10 keywords

    def store_pattern(
        self,
        pattern_type: str,
        description: str,
        solution: Optional[str] = None,
        station: Optional[str] = None,
        source_ticket: Optional[str] = None,
        context: Optional[dict] = None,
    ) -> int:
        """Store a new pattern or update existing."""
        keywords = self.extract_keywords(description + " " + (solution or ""))

        with sqlite3.connect(self.db_path) as conn:
            # Check for similar existing pattern
            cursor = conn.execute(
                """
                SELECT id, keywords FROM patterns
                WHERE pattern_type = ? AND station = ?
            """,
                (pattern_type, station),
            )

            for row in cursor.fetchall():
                existing_keywords = set(json.loads(row[1]))
                overlap = len(set(keywords) & existing_keywords)
                if overlap >= 3:  # At least 3 keyword overlap = similar pattern
                    conn.execute(
                        """
                        UPDATE patterns
                        SET occurrences = occurrences + 1,
                            last_seen = datetime('now')
                        WHERE id = ?
                    """,
                        (row[0],),
                    )
                    return row[0]

            # New pattern
            cursor = conn.execute(
                """
                INSERT INTO patterns (
                    pattern_type, station, keywords, description,
                    solution, context, source_ticket, last_seen
                ) VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
            """,
                (
                    pattern_type,
                    station,
                    json.dumps(keywords),
                    description,
                    solution,
                    json.dumps(context) if context else None,
                    source_ticket,
                ),
            )
            return cursor.lastrowid

    def query_patterns(
        self,
        query: str,
        pattern_type: Optional[str] = None,
        station: Optional[str] = None,
        limit: int = 5,
    ) -> list[dict]:
        """Find relevant patterns for a query."""
        keywords = self.extract_keywords(query)
        if not keywords:
            return []

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row

            # Build query with optional filters
            sql = """
                SELECT id, pattern_type, station, keywords, description,
                       solution, occurrences, last_seen
                FROM patterns
                WHERE 1=1
            """
            params = []

            if pattern_type:
                sql += " AND pattern_type = ?"
                params.append(pattern_type)

            if station:
                sql += " AND (station = ? OR station IS NULL)"
                params.append(station)

            sql += " ORDER BY occurrences DESC, last_seen DESC LIMIT ?"
            params.append(limit * 3)  # Get more to filter

            cursor = conn.execute(sql, params)
            results = []

            for row in cursor.fetchall():
                row_keywords = set(json.loads(row["keywords"]))
                # Score based on keyword overlap
                score = len(set(keywords) & row_keywords)
                if score > 0:
                    results.append(
                        {
                            "id": row["id"],
                            "type": row["pattern_type"],
                            "station": row["station"],
                            "description": row["description"],
                            "solution": row["solution"],
                            "occurrences": row["occurrences"],
                            "score": score,
                        }
                    )

            # Sort by score and return top results
            results.sort(key=lambda x: (-x["score"], -x["occurrences"]))
            return results[:limit]

    def record_application(
        self,
        pattern_id: int,
        ticket_id: str,
        helpful: Optional[bool] = None,
        feedback: Optional[str] = None,
    ):
        """Record when a pattern was applied to a ticket."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO pattern_applications (pattern_id, ticket_id, helpful, feedback)
                VALUES (?, ?, ?, ?)
            """,
                (pattern_id, ticket_id, helpful, feedback),
            )

    def get_stats(self) -> dict:
        """Get pattern statistics."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            stats = {}

            # Total patterns
            cursor.execute("SELECT COUNT(*) FROM patterns")
            stats["total_patterns"] = cursor.fetchone()[0]

            # By type
            cursor.execute("""
                SELECT pattern_type, COUNT(*) FROM patterns GROUP BY pattern_type
            """)
            stats["by_type"] = dict(cursor.fetchall())

            # By station
            cursor.execute("""
                SELECT station, COUNT(*) FROM patterns
                WHERE station IS NOT NULL
                GROUP BY station
            """)
            stats["by_station"] = dict(cursor.fetchall())

            # Most recurring
            cursor.execute("""
                SELECT description, occurrences FROM patterns
                ORDER BY occurrences DESC LIMIT 5
            """)
            stats["most_recurring"] = [
                {"description": row[0][:50], "occurrences": row[1]} for row in cursor.fetchall()
            ]

            # Application stats
            cursor.execute("SELECT COUNT(*) FROM pattern_applications")
            stats["total_applications"] = cursor.fetchone()[0]

            cursor.execute("""
                SELECT COUNT(*) FROM pattern_applications WHERE helpful = 1
            """)
            stats["helpful_applications"] = cursor.fetchone()[0]

            return stats


def extract_patterns_from_plates():
    """Extract patterns from completed plates."""
    store = PatternStore()
    extracted = {"success": 0, "failure": 0}

    for outcome in ["success", "failed"]:
        dir_path = PLATES_DIR / outcome
        if not dir_path.exists():
            continue

        pattern_type = "success" if outcome == "success" else "failure"

        for f in dir_path.glob("*.json"):
            try:
                data = json.loads(f.read_text())

                description = data.get("description", "")
                station = data.get("station")
                ticket_id = data.get("id")

                if outcome == "failed":
                    solution = data.get("abort_reason") or data.get("error", "Unknown failure")
                else:
                    solution = f"Completed in {data.get('turns', '?')} turns"

                context = {
                    "priority": data.get("priority"),
                    "turns": data.get("turns"),
                    "cost": data.get("cost"),
                }

                store.store_pattern(
                    pattern_type=pattern_type,
                    description=description,
                    solution=solution,
                    station=station,
                    source_ticket=ticket_id,
                    context=context,
                )
                extracted[pattern_type] += 1

            except Exception as e:
                print(f"Error extracting from {f}: {e}")

    return extracted


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Pattern Store")
    subparsers = parser.add_subparsers(dest="command")

    # Extract command
    subparsers.add_parser("extract", help="Extract patterns from plates")

    # Query command
    query_parser = subparsers.add_parser("query", help="Query patterns")
    query_parser.add_argument("query", help="Search query")
    query_parser.add_argument("--type", choices=["success", "failure", "optimization"])
    query_parser.add_argument("--station")

    # Stats command
    subparsers.add_parser("stats", help="Show pattern statistics")

    # Add command
    add_parser = subparsers.add_parser("add", help="Manually add a pattern")
    add_parser.add_argument("--type", required=True, choices=["success", "failure", "optimization"])
    add_parser.add_argument("--description", required=True)
    add_parser.add_argument("--solution")
    add_parser.add_argument("--station")

    args = parser.parse_args()
    store = PatternStore()

    if args.command == "extract":
        result = extract_patterns_from_plates()
        print(f"Extracted: {result['success']} success, {result['failure']} failure patterns")

    elif args.command == "query":
        results = store.query_patterns(args.query, pattern_type=args.type, station=args.station)
        if results:
            for r in results:
                emoji = "✅" if r["type"] == "success" else "❌"
                print(
                    f"\n{emoji} [{r['station'] or 'any'}] (score: {r['score']}, seen: {r['occurrences']}x)"
                )
                print(f"   {r['description'][:60]}")
                if r["solution"]:
                    print(f"   → {r['solution'][:60]}")
        else:
            print("No matching patterns found")

    elif args.command == "stats":
        stats = store.get_stats()
        print(json.dumps(stats, indent=2))

    elif args.command == "add":
        pattern_id = store.store_pattern(
            pattern_type=args.type,
            description=args.description,
            solution=args.solution,
            station=args.station,
        )
        print(f"Added pattern #{pattern_id}")

    else:
        parser.print_help()
