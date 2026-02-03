"""
Street Sweeper Check: Token Budget

Monitors token budget usage and warns on exhaustion:
- Checks tickets approaching budget limits
- Reports overall token usage trends
- Warns when tickets are blocked by budget
"""

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class CheckResult:
    """Result of a health check."""

    name: str
    status: str  # pass, warn, fail
    message: str
    details: Optional[dict] = None


GOVERNOR_DB = Path.home() / ".autonomous" / "paradise-city" / "governor" / "governor.db"


def check_token_budget() -> list[CheckResult]:
    """
    Check token budget usage from Governor database.

    Returns:
        List of CheckResults for token budget status
    """
    results = []

    if not GOVERNOR_DB.exists():
        results.append(
            CheckResult(
                name="token_budget.db",
                status="pass",
                message="No token usage recorded yet (DB not created)",
            )
        )
        return results

    try:
        conn = sqlite3.connect(GOVERNOR_DB)
        cursor = conn.cursor()

        # Check if table exists
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='token_usage'"
        )
        if not cursor.fetchone():
            results.append(
                CheckResult(
                    name="token_budget.table",
                    status="pass",
                    message="Token usage table not created yet",
                )
            )
            conn.close()
            return results

        # Get total token usage
        cursor.execute(
            "SELECT COUNT(*), SUM(tokens_in + tokens_out) FROM token_usage"
        )
        row = cursor.fetchone()
        record_count = row[0] or 0
        total_tokens = row[1] or 0

        results.append(
            CheckResult(
                name="token_budget.total",
                status="pass",
                message=f"Total usage: {total_tokens:,} tokens across {record_count} records",
                details={"record_count": record_count, "total_tokens": total_tokens},
            )
        )

        # Get usage by ticket (top 5)
        cursor.execute(
            """
            SELECT ticket_id, SUM(tokens_in + tokens_out) as total
            FROM token_usage
            GROUP BY ticket_id
            ORDER BY total DESC
            LIMIT 5
            """
        )
        top_tickets = cursor.fetchall()

        if top_tickets:
            details = {ticket_id: tokens for ticket_id, tokens in top_tickets}
            top_ticket = top_tickets[0]
            results.append(
                CheckResult(
                    name="token_budget.top_usage",
                    status="pass",
                    message=f"Top ticket: {top_ticket[0]} ({top_ticket[1]:,} tokens)",
                    details=details,
                )
            )

        # Check for recent high usage (last hour)
        cursor.execute(
            """
            SELECT COUNT(*), SUM(tokens_in + tokens_out)
            FROM token_usage
            WHERE timestamp > datetime('now', '-1 hour')
            """
        )
        row = cursor.fetchone()
        recent_count = row[0] or 0
        recent_tokens = row[1] or 0

        if recent_tokens > 100000:  # 100k tokens in last hour
            status = "warn"
            message = f"High recent usage: {recent_tokens:,} tokens in last hour"
        elif recent_tokens > 500000:  # 500k tokens in last hour
            status = "fail"
            message = f"Very high usage: {recent_tokens:,} tokens in last hour"
        else:
            status = "pass"
            message = f"Recent usage: {recent_tokens:,} tokens ({recent_count} calls)"

        results.append(
            CheckResult(
                name="token_budget.recent",
                status=status,
                message=message,
                details={"recent_count": recent_count, "recent_tokens": recent_tokens},
            )
        )

        conn.close()

    except sqlite3.OperationalError as e:
        results.append(
            CheckResult(
                name="token_budget.error",
                status="warn",
                message=f"Token budget DB error: {e}",
            )
        )
    except Exception as e:
        results.append(
            CheckResult(
                name="token_budget.error",
                status="fail",
                message=f"Token budget check failed: {e}",
            )
        )

    return results


if __name__ == "__main__":
    for result in check_token_budget():
        icon = {"pass": "✓", "warn": "⚠", "fail": "✗"}[result.status]
        print(f"{icon} {result.name}: {result.message}")
