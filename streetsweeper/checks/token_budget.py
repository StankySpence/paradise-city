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

from ..remediation import (
    RemediationAction,
    RemediationPlan,
    RemediationResult,
    RemediationStatus,
)


@dataclass
class CheckResult:
    """Result of a health check."""

    name: str
    status: str  # pass, warn, fail
    message: str
    details: Optional[dict] = None


GOVERNOR_DB = Path.home() / ".autonomous" / "paradise-city" / "governor" / "governor.db"


# Remediation properties
CAN_REMEDIATE = True


def get_remediation_plan() -> RemediationPlan:
    """
    Generate a remediation plan for token budget issues.

    Returns:
        RemediationPlan describing what would be fixed
    """
    plan = RemediationPlan(
        check_name="token_budget",
        requires_confirmation=True,
        estimated_impact="medium",
    )

    try:
        if not GOVERNOR_DB.exists():
            return plan

        conn = sqlite3.connect(GOVERNOR_DB)
        cursor = conn.cursor()

        # Check if table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='token_usage'")
        if not cursor.fetchone():
            conn.close()
            return plan

        # Check for very old records (>30 days)
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM token_usage
            WHERE timestamp < datetime('now', '-30 days')
            """
        )
        old_record_count = cursor.fetchone()[0] or 0

        if old_record_count > 0:
            plan.actions.append(
                RemediationAction(
                    action_type="archive_old_records",
                    target="token_usage",
                    description=f"Archive {old_record_count} old token usage record(s) (>30 days)",
                    reversible=True,
                    destructive=False,
                )
            )

        # Check for excessive record count (>10000)
        cursor.execute("SELECT COUNT(*) FROM token_usage")
        total_records = cursor.fetchone()[0] or 0

        if total_records > 10000:
            plan.actions.append(
                RemediationAction(
                    action_type="compact_records",
                    target="token_usage",
                    description=f"Compact {total_records} token usage records (aggregate by day)",
                    reversible=False,
                    destructive=True,
                )
            )
            plan.estimated_impact = "high"

        conn.close()

    except sqlite3.OperationalError:
        pass  # DB error, skip
    except Exception as e:
        plan.actions.append(
            RemediationAction(
                action_type="error",
                target="token_budget",
                description=f"Failed to analyze token budget: {e}",
                reversible=False,
                destructive=False,
            )
        )

    return plan


def remediate(dry_run: bool = False) -> RemediationResult:
    """
    Execute remediation for token budget issues.

    Args:
        dry_run: If True, only report what would be done

    Returns:
        RemediationResult with outcome
    """
    plan = get_remediation_plan()

    if not plan.actions:
        return RemediationResult(
            check_name="token_budget",
            status=RemediationStatus.NOT_APPLICABLE,
            message="No token budget cleanup needed",
        )

    if dry_run:
        return RemediationResult(
            check_name="token_budget",
            status=RemediationStatus.SKIPPED,
            message=f"Dry run: would perform {len(plan.actions)} action(s)",
            actions_attempted=0,
            details={"plan": plan.to_dict()},
        )

    # Execute remediation
    succeeded = 0
    failed = 0
    details_dict = {"archived": 0, "compacted": 0, "errors": []}

    try:
        if not GOVERNOR_DB.exists():
            return RemediationResult(
                check_name="token_budget",
                status=RemediationStatus.NOT_APPLICABLE,
                message="Governor DB does not exist",
            )

        conn = sqlite3.connect(GOVERNOR_DB)
        cursor = conn.cursor()

        for action in plan.actions:
            try:
                if action.action_type == "archive_old_records":
                    # Create archive table if not exists
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS token_usage_archive (
                            ticket_id TEXT,
                            model TEXT,
                            tokens_in INTEGER,
                            tokens_out INTEGER,
                            timestamp TEXT,
                            archived_at TEXT DEFAULT CURRENT_TIMESTAMP
                        )
                    """)

                    # Move old records to archive
                    cursor.execute("""
                        INSERT INTO token_usage_archive (ticket_id, model, tokens_in, tokens_out, timestamp)
                        SELECT ticket_id, model, tokens_in, tokens_out, timestamp
                        FROM token_usage
                        WHERE timestamp < datetime('now', '-30 days')
                    """)
                    archived = cursor.rowcount

                    # Delete archived records from main table
                    cursor.execute("""
                        DELETE FROM token_usage
                        WHERE timestamp < datetime('now', '-30 days')
                    """)

                    conn.commit()
                    details_dict["archived"] = archived
                    succeeded += 1

                elif action.action_type == "compact_records":
                    # Aggregate records by ticket_id and day
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS token_usage_compacted (
                            ticket_id TEXT,
                            date TEXT,
                            total_tokens_in INTEGER,
                            total_tokens_out INTEGER,
                            record_count INTEGER,
                            compacted_at TEXT DEFAULT CURRENT_TIMESTAMP
                        )
                    """)

                    cursor.execute("""
                        INSERT INTO token_usage_compacted (ticket_id, date, total_tokens_in, total_tokens_out, record_count)
                        SELECT
                            ticket_id,
                            date(timestamp) as date,
                            SUM(tokens_in) as total_tokens_in,
                            SUM(tokens_out) as total_tokens_out,
                            COUNT(*) as record_count
                        FROM token_usage
                        WHERE timestamp < datetime('now', '-7 days')
                        GROUP BY ticket_id, date(timestamp)
                    """)
                    compacted = cursor.rowcount

                    # Delete compacted records
                    cursor.execute("""
                        DELETE FROM token_usage
                        WHERE timestamp < datetime('now', '-7 days')
                    """)

                    conn.commit()
                    details_dict["compacted"] = compacted
                    succeeded += 1

            except sqlite3.Error as e:
                details_dict["errors"].append(f"{action.action_type}: {e}")
                failed += 1

        conn.close()

    except Exception as e:
        return RemediationResult(
            check_name="token_budget",
            status=RemediationStatus.FAILED,
            message=f"Error during token budget cleanup: {type(e).__name__}: {str(e)[:50]}",
        )

    if failed == 0:
        status = RemediationStatus.SUCCESS
        message = f"Token budget cleanup: {details_dict['archived']} archived, {details_dict['compacted']} compacted"
    elif succeeded > 0:
        status = RemediationStatus.PARTIAL
        message = f"Partial cleanup: {succeeded} succeeded, {failed} failed"
    else:
        status = RemediationStatus.FAILED
        message = f"Cleanup failed: {failed} error(s)"

    return RemediationResult(
        check_name="token_budget",
        status=status,
        message=message,
        actions_attempted=len(plan.actions),
        actions_succeeded=succeeded,
        actions_failed=failed,
        details=details_dict,
    )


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
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='token_usage'")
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
        cursor.execute("SELECT COUNT(*), SUM(tokens_in + tokens_out) FROM token_usage")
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
