#!/usr/bin/env python3
"""
Cost Tracker - Track AI model usage and calculate savings.

USAGE:
    python cost_tracker.py report [--days DAYS]
    python cost_tracker.py by-provider
    python cost_tracker.py savings

Tracks:
    - Actual costs (what you spent)
    - Hypothetical cloud costs (what you would have spent)
    - Savings percentage from local-first routing
"""

import argparse
import json
import sqlite3
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

# Default database location
DEFAULT_DB_PATH = Path.home() / ".autonomous" / "paradise-city" / "port" / "cost_tracker.db"

# Cloud cost reference for savings calculation
# If local was used, what would it have cost on cloud?
CLOUD_EQUIVALENT_COST = {
    "nemotron-3-nano": 0.003,      # Equivalent to claude-sonnet for reasoning
    "llama3.2:3b": 0.00025,        # Equivalent to claude-haiku
    "codellama:7b": 0.003,         # Equivalent to claude-sonnet for code
    "deepseek-r1:1.5b": 0.0001,    # Equivalent to gemini-flash
}

# Actual model costs per 1K tokens
MODEL_COSTS = {
    # Ollama (free)
    "nemotron-3-nano": 0.0,
    "llama3.2:3b": 0.0,
    "codellama:7b": 0.0,
    "deepseek-r1:1.5b": 0.0,
    # Gemini
    "gemini-flash": 0.0001,
    "gemini-pro": 0.0005,
    # Claude
    "claude-haiku": 0.00025,
    "claude-sonnet": 0.003,
    "claude-opus": 0.015,
}


@dataclass
class UsageRecord:
    """A single usage record."""
    id: int
    timestamp: str
    provider: str
    model: str
    tokens: int
    cost: float
    hypothetical_cost: float


class CostTracker:
    """
    Tracks AI model usage and calculates cost savings.

    Maintains SQLite database of:
    - Usage records (provider, model, tokens, cost)
    - Hypothetical costs (what cloud would have cost)
    - Aggregates for reporting
    """

    def __init__(self, db_path: Path = None):
        """
        Initialize the cost tracker.

        Args:
            db_path: Path to SQLite database (uses default if None)
        """
        self.db_path = db_path or DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        """Initialize the database schema."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS usage (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    tokens INTEGER NOT NULL,
                    cost REAL NOT NULL,
                    hypothetical_cost REAL NOT NULL
                )
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_usage_timestamp
                ON usage(timestamp)
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_usage_provider
                ON usage(provider)
            """)

            conn.commit()

    def record(
        self,
        provider: str,
        model: str,
        tokens: int,
        cost: float = None,
    ):
        """
        Record a model usage.

        Args:
            provider: Provider name (ollama, gemini, claude)
            model: Model name
            tokens: Number of tokens used
            cost: Actual cost (calculated if None)
        """
        # Calculate cost if not provided
        if cost is None:
            cost_per_1k = MODEL_COSTS.get(model, 0.0)
            cost = (tokens / 1000) * cost_per_1k

        # Calculate hypothetical cloud cost
        if provider == "ollama":
            cloud_cost_per_1k = CLOUD_EQUIVALENT_COST.get(model, 0.003)
            hypothetical = (tokens / 1000) * cloud_cost_per_1k
        else:
            hypothetical = cost  # Already cloud

        timestamp = datetime.now().isoformat()

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO usage (timestamp, provider, model, tokens, cost, hypothetical_cost)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (timestamp, provider, model, tokens, cost, hypothetical),
            )
            conn.commit()

    def report(self, days: int = 7) -> dict:
        """
        Generate cost report for specified period.

        Args:
            days: Number of days to include

        Returns:
            Report dict with costs and savings
        """
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row

            # Aggregate stats
            cursor = conn.execute(
                """
                SELECT
                    COUNT(*) as total_queries,
                    SUM(tokens) as total_tokens,
                    SUM(cost) as actual_cost,
                    SUM(hypothetical_cost) as hypothetical_cost
                FROM usage
                WHERE timestamp > ?
                """,
                (cutoff,),
            )
            row = cursor.fetchone()

            if not row or row["total_queries"] == 0:
                return {
                    "period_days": days,
                    "total_queries": 0,
                    "total_tokens": 0,
                    "actual_cost": 0.0,
                    "hypothetical_cost": 0.0,
                    "savings": 0.0,
                    "savings_percent": 0.0,
                }

            actual = row["actual_cost"] or 0.0
            hypothetical = row["hypothetical_cost"] or 0.0
            savings = hypothetical - actual

            return {
                "period_days": days,
                "total_queries": row["total_queries"],
                "total_tokens": row["total_tokens"],
                "actual_cost": round(actual, 4),
                "hypothetical_cost": round(hypothetical, 4),
                "savings": round(savings, 4),
                "savings_percent": round((savings / hypothetical * 100) if hypothetical > 0 else 0, 1),
            }

    def by_provider(self, days: int = 30) -> dict:
        """
        Usage breakdown by provider.

        Args:
            days: Number of days to include

        Returns:
            Dict with per-provider stats
        """
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row

            cursor = conn.execute(
                """
                SELECT
                    provider,
                    COUNT(*) as queries,
                    SUM(tokens) as tokens,
                    SUM(cost) as cost,
                    SUM(hypothetical_cost) as hypothetical_cost
                FROM usage
                WHERE timestamp > ?
                GROUP BY provider
                ORDER BY queries DESC
                """,
                (cutoff,),
            )

            result = {"period_days": days, "providers": {}}

            for row in cursor:
                result["providers"][row["provider"]] = {
                    "queries": row["queries"],
                    "tokens": row["tokens"],
                    "cost": round(row["cost"] or 0.0, 4),
                    "hypothetical_cost": round(row["hypothetical_cost"] or 0.0, 4),
                }

            return result

    def by_model(self, days: int = 30) -> dict:
        """
        Usage breakdown by model.

        Args:
            days: Number of days to include

        Returns:
            Dict with per-model stats
        """
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row

            cursor = conn.execute(
                """
                SELECT
                    model,
                    provider,
                    COUNT(*) as queries,
                    SUM(tokens) as tokens,
                    SUM(cost) as cost
                FROM usage
                WHERE timestamp > ?
                GROUP BY model
                ORDER BY queries DESC
                """,
                (cutoff,),
            )

            result = {"period_days": days, "models": {}}

            for row in cursor:
                result["models"][row["model"]] = {
                    "provider": row["provider"],
                    "queries": row["queries"],
                    "tokens": row["tokens"],
                    "cost": round(row["cost"] or 0.0, 4),
                }

            return result

    def savings(self) -> float:
        """
        Calculate total savings from local routing.

        Returns:
            Total savings in dollars
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                SELECT
                    SUM(hypothetical_cost - cost) as savings
                FROM usage
                """
            )
            row = cursor.fetchone()
            return round(row[0] or 0.0, 4)

    def recent(self, limit: int = 10) -> list[UsageRecord]:
        """
        Get recent usage records.

        Args:
            limit: Maximum records to return

        Returns:
            List of UsageRecord objects
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row

            cursor = conn.execute(
                """
                SELECT *
                FROM usage
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (limit,),
            )

            return [
                UsageRecord(
                    id=row["id"],
                    timestamp=row["timestamp"],
                    provider=row["provider"],
                    model=row["model"],
                    tokens=row["tokens"],
                    cost=row["cost"],
                    hypothetical_cost=row["hypothetical_cost"],
                )
                for row in cursor
            ]

    def daily_trend(self, days: int = 14) -> list[dict]:
        """
        Get daily usage trend.

        Args:
            days: Number of days to include

        Returns:
            List of daily stats
        """
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row

            cursor = conn.execute(
                """
                SELECT
                    DATE(timestamp) as date,
                    COUNT(*) as queries,
                    SUM(tokens) as tokens,
                    SUM(cost) as cost,
                    SUM(hypothetical_cost) as hypothetical_cost
                FROM usage
                WHERE timestamp > ?
                GROUP BY DATE(timestamp)
                ORDER BY date DESC
                """,
                (cutoff,),
            )

            return [
                {
                    "date": row["date"],
                    "queries": row["queries"],
                    "tokens": row["tokens"],
                    "cost": round(row["cost"] or 0.0, 4),
                    "savings": round((row["hypothetical_cost"] or 0) - (row["cost"] or 0), 4),
                }
                for row in cursor
            ]

    def reset(self, confirm: bool = False):
        """
        Reset all usage data.

        Args:
            confirm: Must be True to actually reset
        """
        if not confirm:
            raise ValueError("Must pass confirm=True to reset")

        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM usage")
            conn.commit()


def format_currency(amount: float) -> str:
    """Format amount as currency."""
    if amount == 0:
        return "$0.00"
    elif amount < 0.01:
        return f"${amount:.4f}"
    else:
        return f"${amount:.2f}"


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Cost Tracker - Track AI model usage and savings",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python cost_tracker.py report
    python cost_tracker.py report --days 30
    python cost_tracker.py by-provider
    python cost_tracker.py by-model
    python cost_tracker.py savings
    python cost_tracker.py trend
    python cost_tracker.py recent
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Report command
    report_parser = subparsers.add_parser("report", help="Generate cost report")
    report_parser.add_argument("--days", "-d", type=int, default=7, help="Days to include")
    report_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # By-provider command
    provider_parser = subparsers.add_parser("by-provider", help="Usage by provider")
    provider_parser.add_argument("--days", "-d", type=int, default=30, help="Days to include")

    # By-model command
    model_parser = subparsers.add_parser("by-model", help="Usage by model")
    model_parser.add_argument("--days", "-d", type=int, default=30, help="Days to include")

    # Savings command
    subparsers.add_parser("savings", help="Show total savings")

    # Trend command
    trend_parser = subparsers.add_parser("trend", help="Show daily trend")
    trend_parser.add_argument("--days", "-d", type=int, default=14, help="Days to include")

    # Recent command
    recent_parser = subparsers.add_parser("recent", help="Show recent usage")
    recent_parser.add_argument("--limit", "-n", type=int, default=10, help="Number of records")

    # Record command (for manual entry)
    record_parser = subparsers.add_parser("record", help="Record usage manually")
    record_parser.add_argument("--provider", "-p", required=True, help="Provider name")
    record_parser.add_argument("--model", "-m", required=True, help="Model name")
    record_parser.add_argument("--tokens", "-t", type=int, required=True, help="Token count")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    tracker = CostTracker()

    if args.command == "report":
        report = tracker.report(days=args.days)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"=== Cost Report ({args.days} days) ===")
            print(f"Total queries: {report['total_queries']:,}")
            print(f"Total tokens: {report['total_tokens']:,}")
            print(f"Actual cost: {format_currency(report['actual_cost'])}")
            print(f"Would-have-been: {format_currency(report['hypothetical_cost'])}")
            print(f"Savings: {format_currency(report['savings'])} ({report['savings_percent']}%)")

    elif args.command == "by-provider":
        result = tracker.by_provider(days=args.days)
        print(json.dumps(result, indent=2))

    elif args.command == "by-model":
        result = tracker.by_model(days=args.days)
        print(json.dumps(result, indent=2))

    elif args.command == "savings":
        savings = tracker.savings()
        print(f"Total savings: {format_currency(savings)}")

    elif args.command == "trend":
        trend = tracker.daily_trend(days=args.days)
        print(json.dumps(trend, indent=2))

    elif args.command == "recent":
        records = tracker.recent(limit=args.limit)
        for r in records:
            print(f"{r.timestamp[:16]} | {r.provider:8} | {r.model:20} | {r.tokens:6} tokens | {format_currency(r.cost)}")

    elif args.command == "record":
        tracker.record(
            provider=args.provider,
            model=args.model,
            tokens=args.tokens,
        )
        print(f"Recorded: {args.provider}/{args.model} - {args.tokens} tokens")


if __name__ == "__main__":
    main()
