#!/usr/bin/env python3
"""
City Hall Decision Engine - Strategic Decision Recording for Paradise City

Records strategic decisions from swarm outputs and manages decision lifecycle.
Decisions can be auto-approved (low risk) or require human review.

USAGE:
    # As library
    from decisions import DecisionEngine, Decision, DecisionStatus

    engine = DecisionEngine()
    decision_id = engine.create("Auth approach", {"project": "api"}, [
        {"label": "OAuth", "description": "OAuth2 flow", "pros": ["Secure"], "cons": ["Complex"]},
        {"label": "JWT", "description": "JWT tokens", "pros": ["Simple"], "cons": ["Stateless"]}
    ])
    engine.approve(decision_id, "OAuth", "Better security for our use case")

    # CLI
    python decisions.py create --title "Auth approach" --options '[{"label": "OAuth"}, {"label": "JWT"}]'
    python decisions.py from-swarm --swarm SWARM-001
    python decisions.py approve --decision DEC-001 --choice "OAuth" --reason "Better security"
    python decisions.py reject --decision DEC-001 --reason "Need more research"
    python decisions.py pending
    python decisions.py history
    python decisions.py get --decision DEC-001
"""

import argparse
import json
import secrets
import sqlite3
import sys
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional


class DecisionStatus(Enum):
    """Status of a decision."""

    PENDING = "pending"  # Awaiting human review
    APPROVED = "approved"  # Human approved
    REJECTED = "rejected"  # Human rejected
    AUTO_APPROVED = "auto"  # Auto-approved (low risk)


@dataclass
class Decision:
    """A strategic decision recorded by City Hall."""

    decision_id: str
    title: str
    context: dict
    options: list[dict]  # [{label, description, pros, cons}]
    chosen_option: Optional[str]
    reasoning: str
    swarm_id: Optional[str]  # If from swarm
    status: DecisionStatus
    created_at: datetime
    decided_at: Optional[datetime] = None
    decided_by: Optional[str] = None  # "human" or "auto"

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "decision_id": self.decision_id,
            "title": self.title,
            "context": self.context,
            "options": self.options,
            "chosen_option": self.chosen_option,
            "reasoning": self.reasoning,
            "swarm_id": self.swarm_id,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "decided_at": self.decided_at.isoformat() if self.decided_at else None,
            "decided_by": self.decided_by,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Decision":
        """Create from dictionary."""
        return cls(
            decision_id=data["decision_id"],
            title=data["title"],
            context=data.get("context", {}),
            options=data.get("options", []),
            chosen_option=data.get("chosen_option"),
            reasoning=data.get("reasoning", ""),
            swarm_id=data.get("swarm_id"),
            status=DecisionStatus(data["status"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            decided_at=(
                datetime.fromisoformat(data["decided_at"])
                if data.get("decided_at")
                else None
            ),
            decided_by=data.get("decided_by"),
        )

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Decision":
        """Create from SQLite row."""
        return cls(
            decision_id=row["decision_id"],
            title=row["title"],
            context=json.loads(row["context"]) if row["context"] else {},
            options=json.loads(row["options"]) if row["options"] else [],
            chosen_option=row["chosen_option"],
            reasoning=row["reasoning"] or "",
            swarm_id=row["swarm_id"],
            status=DecisionStatus(row["status"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            decided_at=(
                datetime.fromisoformat(row["decided_at"]) if row["decided_at"] else None
            ),
            decided_by=row["decided_by"],
        )


# Keywords that indicate high-risk decisions requiring human review
HIGH_RISK_KEYWORDS = {
    "security",
    "auth",
    "delete",
    "production",
    "deploy",
    "database",
    "migration",
    "payment",
    "billing",
    "credentials",
    "secret",
    "api key",
    "password",
    "encryption",
    "compliance",
    "gdpr",
    "pii",
    "hipaa",
}


class DecisionEngine:
    """
    Strategic decision recording engine for City Hall.

    Records decisions from swarm outputs, manages approval workflows,
    and maintains decision history for organizational learning.
    """

    DEFAULT_DB_PATH = (
        Path.home() / ".autonomous" / "paradise-city" / "controltower" / "decisions.db"
    )
    DEFAULT_DECISIONS_DIR = (
        Path.home() / ".autonomous" / "paradise-city" / "controltower" / "decisions"
    )

    def __init__(
        self,
        db_path: Optional[Path] = None,
        decisions_dir: Optional[Path] = None,
    ):
        """
        Initialize the decision engine.

        Args:
            db_path: Path to SQLite database. Defaults to
                    ~/.autonomous/paradise-city/controltower/decisions.db
            decisions_dir: Path to markdown decision files. Defaults to
                          ~/.autonomous/paradise-city/controltower/decisions/
        """
        self.db_path = Path(db_path) if db_path else self.DEFAULT_DB_PATH
        self.decisions_dir = (
            Path(decisions_dir) if decisions_dir else self.DEFAULT_DECISIONS_DIR
        )
        self._ensure_directories()
        self._init_db()

    def _ensure_directories(self) -> None:
        """Create required directories."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.decisions_dir.mkdir(parents=True, exist_ok=True)

    def _init_db(self) -> None:
        """Initialize the SQLite database."""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    decision_id TEXT UNIQUE NOT NULL,
                    title TEXT NOT NULL,
                    context TEXT,
                    options TEXT,
                    chosen_option TEXT,
                    reasoning TEXT,
                    swarm_id TEXT,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT NOT NULL,
                    decided_at TEXT,
                    decided_by TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_decisions_status
                    ON decisions(status);
                CREATE INDEX IF NOT EXISTS idx_decisions_swarm_id
                    ON decisions(swarm_id);
                CREATE INDEX IF NOT EXISTS idx_decisions_created_at
                    ON decisions(created_at);
            """)

    def _generate_decision_id(self) -> str:
        """Generate a unique decision ID."""
        now = datetime.now()
        suffix = secrets.token_hex(4)
        return f"DEC-{now.strftime('%Y%m%d')}-{suffix}"

    def create(
        self,
        title: str,
        context: dict,
        options: list[dict],
        swarm_id: Optional[str] = None,
    ) -> str:
        """
        Create a new decision from swarm output or manual request.

        Args:
            title: Brief title of the decision
            context: Context dictionary with relevant information
            options: List of options, each with:
                    - label: Short identifier
                    - description: Full description
                    - pros: List of advantages (optional)
                    - cons: List of disadvantages (optional)
            swarm_id: ID of the swarm that generated this decision (optional)

        Returns:
            decision_id: Unique ID for the decision
        """
        decision_id = self._generate_decision_id()
        now = datetime.now()

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO decisions (
                    decision_id, title, context, options, swarm_id,
                    status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    decision_id,
                    title,
                    json.dumps(context),
                    json.dumps(options),
                    swarm_id,
                    DecisionStatus.PENDING.value,
                    now.isoformat(),
                ),
            )

        # Write pending file for human review
        self._write_pending_file(decision_id, title, context, options, swarm_id, now)

        return decision_id

    def _write_pending_file(
        self,
        decision_id: str,
        title: str,
        context: dict,
        options: list[dict],
        swarm_id: Optional[str],
        created_at: datetime,
    ) -> None:
        """Write a pending decision file for human review."""
        pending_dir = self.decisions_dir / "pending"
        pending_dir.mkdir(parents=True, exist_ok=True)

        path = pending_dir / f"{decision_id}.md"

        content = f"""# Decision Required: {title}

**Decision ID:** {decision_id}
**Created:** {created_at.isoformat()}
"""
        if swarm_id:
            content += f"**From Swarm:** {swarm_id}\n"

        if context:
            content += f"""
## Context
```json
{json.dumps(context, indent=2)}
```
"""

        content += "\n## Options\n\n"
        for i, opt in enumerate(options, 1):
            label = opt.get("label", f"Option {i}")
            desc = opt.get("description", "No description")
            content += f"### {label}\n{desc}\n\n"

            pros = opt.get("pros", [])
            if pros:
                content += "**Pros:**\n"
                for pro in pros:
                    content += f"- {pro}\n"
                content += "\n"

            cons = opt.get("cons", [])
            if cons:
                content += "**Cons:**\n"
                for con in cons:
                    content += f"- {con}\n"
                content += "\n"

        content += """---

## Your Decision

To approve:
```bash
python decisions.py approve --decision {0} --choice "<label>" --reason "Your reasoning"
```

To reject:
```bash
python decisions.py reject --decision {0} --reason "Your reasoning"
```
""".format(decision_id)

        path.write_text(content)

    def record_from_swarm(self, swarm_id: str) -> str:
        """
        Create a decision from a completed swarm synthesis.

        Args:
            swarm_id: ID of the completed swarm

        Returns:
            decision_id: Unique ID for the decision

        Note:
            This reads from the swarm's synthesis output in
            ~/.autonomous/paradise-city/controltower/swarms/sessions/{swarm_id}/
        """
        swarms_dir = (
            Path.home()
            / ".autonomous"
            / "paradise-city"
            / "controltower"
            / "swarms"
            / "sessions"
            / swarm_id
        )
        synthesis_path = swarms_dir / "synthesis.json"

        if not synthesis_path.exists():
            raise FileNotFoundError(f"Swarm synthesis not found: {synthesis_path}")

        synthesis = json.loads(synthesis_path.read_text())

        # Extract decision components from synthesis
        title = synthesis.get("question", f"Decision from {swarm_id}")
        context = {
            "swarm_profile": synthesis.get("profile"),
            "agents": synthesis.get("agents", []),
            "timestamp": synthesis.get("completed_at"),
        }

        # Convert synthesis recommendations to options
        options = []
        recommendations = synthesis.get("recommendations", [])
        for i, rec in enumerate(recommendations):
            if isinstance(rec, dict):
                options.append(rec)
            else:
                options.append({"label": f"Option {i + 1}", "description": str(rec)})

        # If no structured recommendations, use the synthesis text
        if not options and synthesis.get("synthesis"):
            options.append(
                {
                    "label": "Swarm Recommendation",
                    "description": synthesis["synthesis"],
                }
            )

        return self.create(title, context, options, swarm_id)

    def approve(
        self,
        decision_id: str,
        chosen_option: str,
        reasoning: str,
        by: str = "human",
    ) -> Decision:
        """
        Approve a decision with a chosen option.

        Args:
            decision_id: ID of the decision to approve
            chosen_option: Label of the chosen option
            reasoning: Explanation for the choice
            by: Who approved ("human" or "auto")

        Returns:
            Updated Decision object

        Raises:
            ValueError: If decision not found or already decided
        """
        decision = self.get(decision_id)
        if not decision:
            raise ValueError(f"Decision not found: {decision_id}")

        if decision.status not in (DecisionStatus.PENDING,):
            raise ValueError(
                f"Decision {decision_id} already decided (status: {decision.status.value})"
            )

        now = datetime.now()
        status = (
            DecisionStatus.AUTO_APPROVED if by == "auto" else DecisionStatus.APPROVED
        )

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                UPDATE decisions SET
                    chosen_option = ?,
                    reasoning = ?,
                    status = ?,
                    decided_at = ?,
                    decided_by = ?
                WHERE decision_id = ?
            """,
                (
                    chosen_option,
                    reasoning,
                    status.value,
                    now.isoformat(),
                    by,
                    decision_id,
                ),
            )

        # Update decision object
        decision.chosen_option = chosen_option
        decision.reasoning = reasoning
        decision.status = status
        decision.decided_at = now
        decision.decided_by = by

        # Write decision record file
        self._write_decision_file(decision)

        # Remove pending file
        pending_path = self.decisions_dir / "pending" / f"{decision_id}.md"
        if pending_path.exists():
            pending_path.unlink()

        return decision

    def reject(self, decision_id: str, reasoning: str) -> Decision:
        """
        Reject a decision.

        Args:
            decision_id: ID of the decision to reject
            reasoning: Explanation for the rejection

        Returns:
            Updated Decision object

        Raises:
            ValueError: If decision not found or already decided
        """
        decision = self.get(decision_id)
        if not decision:
            raise ValueError(f"Decision not found: {decision_id}")

        if decision.status not in (DecisionStatus.PENDING,):
            raise ValueError(
                f"Decision {decision_id} already decided (status: {decision.status.value})"
            )

        now = datetime.now()

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                UPDATE decisions SET
                    reasoning = ?,
                    status = ?,
                    decided_at = ?,
                    decided_by = ?
                WHERE decision_id = ?
            """,
                (
                    reasoning,
                    DecisionStatus.REJECTED.value,
                    now.isoformat(),
                    "human",
                    decision_id,
                ),
            )

        # Update decision object
        decision.reasoning = reasoning
        decision.status = DecisionStatus.REJECTED
        decision.decided_at = now
        decision.decided_by = "human"

        # Write decision record file
        self._write_decision_file(decision)

        # Remove pending file
        pending_path = self.decisions_dir / "pending" / f"{decision_id}.md"
        if pending_path.exists():
            pending_path.unlink()

        return decision

    def _write_decision_file(self, decision: Decision) -> None:
        """Write a completed decision to the archive."""
        archive_dir = self.decisions_dir / "archive"
        archive_dir.mkdir(parents=True, exist_ok=True)

        # Organize by year-month
        if decision.decided_at:
            subdir = decision.decided_at.strftime("%Y-%m")
        else:
            subdir = decision.created_at.strftime("%Y-%m")

        (archive_dir / subdir).mkdir(parents=True, exist_ok=True)
        path = archive_dir / subdir / f"{decision.decision_id}.md"

        status_emoji = {
            DecisionStatus.APPROVED: "APPROVED",
            DecisionStatus.REJECTED: "REJECTED",
            DecisionStatus.AUTO_APPROVED: "AUTO-APPROVED",
        }

        content = f"""# {decision.title}

**Decision ID:** {decision.decision_id}
**Status:** {status_emoji.get(decision.status, decision.status.value)}
**Created:** {decision.created_at.isoformat()}
**Decided:** {decision.decided_at.isoformat() if decision.decided_at else "N/A"}
**Decided By:** {decision.decided_by or "N/A"}
"""
        if decision.swarm_id:
            content += f"**From Swarm:** {decision.swarm_id}\n"

        if decision.context:
            content += f"""
## Context
```json
{json.dumps(decision.context, indent=2)}
```
"""

        content += "\n## Options Considered\n\n"
        for opt in decision.options:
            label = opt.get("label", "?")
            is_chosen = label == decision.chosen_option
            marker = " [CHOSEN]" if is_chosen else ""
            content += f"### {label}{marker}\n"
            content += f"{opt.get('description', 'No description')}\n\n"

        if (
            decision.status == DecisionStatus.APPROVED
            or decision.status == DecisionStatus.AUTO_APPROVED
        ):
            content += f"""
## Decision
**Chosen Option:** {decision.chosen_option}

## Reasoning
{decision.reasoning}
"""
        elif decision.status == DecisionStatus.REJECTED:
            content += f"""
## Rejection Reasoning
{decision.reasoning}
"""

        path.write_text(content)

    def auto_approve(self, decision_id: str) -> bool:
        """
        Check if a decision can be auto-approved and approve if so.

        Auto-approval is granted when:
        - Only one option is presented
        - No high-risk keywords in title or context
        - No sensitive topics detected

        Args:
            decision_id: ID of the decision to check

        Returns:
            True if auto-approved, False if requires human review
        """
        decision = self.get(decision_id)
        if not decision:
            return False

        if decision.status != DecisionStatus.PENDING:
            return False

        # Check for high-risk keywords
        searchable = f"{decision.title} {json.dumps(decision.context)}".lower()
        for keyword in HIGH_RISK_KEYWORDS:
            if keyword in searchable:
                return False

        # Only auto-approve if single clear option
        if len(decision.options) != 1:
            return False

        # Auto-approve with the single option
        chosen = decision.options[0].get("label", "Option 1")
        self.approve(
            decision_id,
            chosen,
            "Auto-approved: single clear option with no risk indicators",
            by="auto",
        )
        return True

    def pending(self) -> list[Decision]:
        """
        List all pending decisions.

        Returns:
            List of Decision objects with status PENDING
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT * FROM decisions
                WHERE status = ?
                ORDER BY created_at DESC
            """,
                (DecisionStatus.PENDING.value,),
            )

            return [Decision.from_row(row) for row in cursor.fetchall()]

    def history(self, limit: int = 20) -> list[Decision]:
        """
        Get decision history.

        Args:
            limit: Maximum number of decisions to return

        Returns:
            List of Decision objects, most recent first
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT * FROM decisions
                ORDER BY created_at DESC
                LIMIT ?
            """,
                (limit,),
            )

            return [Decision.from_row(row) for row in cursor.fetchall()]

    def get(self, decision_id: str) -> Optional[Decision]:
        """
        Get a specific decision by ID.

        Args:
            decision_id: ID of the decision

        Returns:
            Decision object or None if not found
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT * FROM decisions WHERE decision_id = ?
            """,
                (decision_id,),
            )
            row = cursor.fetchone()
            if row:
                return Decision.from_row(row)
            return None

    def stats(self) -> dict:
        """Get decision statistics."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            stats = {}

            # Total by status
            cursor.execute(
                """
                SELECT status, COUNT(*) FROM decisions
                GROUP BY status
            """
            )
            stats["by_status"] = dict(cursor.fetchall())

            # Total decisions
            cursor.execute("SELECT COUNT(*) FROM decisions")
            stats["total"] = cursor.fetchone()[0]

            # From swarms
            cursor.execute("SELECT COUNT(*) FROM decisions WHERE swarm_id IS NOT NULL")
            stats["from_swarms"] = cursor.fetchone()[0]

            # Recent (last 7 days)
            cursor.execute(
                """
                SELECT COUNT(*) FROM decisions
                WHERE created_at > datetime('now', '-7 days')
            """
            )
            stats["last_7_days"] = cursor.fetchone()[0]

            return stats


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="City Hall Decision Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s create --title "Auth approach" --options '[{"label": "OAuth"}, {"label": "JWT"}]'
  %(prog)s from-swarm --swarm SWARM-001
  %(prog)s approve --decision DEC-001 --choice "OAuth" --reason "Better security"
  %(prog)s reject --decision DEC-001 --reason "Need more research"
  %(prog)s pending
  %(prog)s history
  %(prog)s get --decision DEC-001
  %(prog)s stats
        """,
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # create command
    create_parser = subparsers.add_parser("create", help="Create a new decision")
    create_parser.add_argument("--title", "-t", required=True, help="Decision title")
    create_parser.add_argument(
        "--options",
        "-o",
        required=True,
        help='JSON array of options: [{"label": "A", "description": "..."}]',
    )
    create_parser.add_argument(
        "--context", "-c", default="{}", help="JSON context object"
    )
    create_parser.add_argument("--swarm", help="Swarm ID if from swarm")

    # from-swarm command
    swarm_parser = subparsers.add_parser(
        "from-swarm", help="Create decision from swarm synthesis"
    )
    swarm_parser.add_argument("--swarm", "-s", required=True, help="Swarm ID")

    # approve command
    approve_parser = subparsers.add_parser("approve", help="Approve a decision")
    approve_parser.add_argument("--decision", "-d", required=True, help="Decision ID")
    approve_parser.add_argument(
        "--choice", "-c", required=True, help="Chosen option label"
    )
    approve_parser.add_argument(
        "--reason", "-r", required=True, help="Reasoning for choice"
    )

    # reject command
    reject_parser = subparsers.add_parser("reject", help="Reject a decision")
    reject_parser.add_argument("--decision", "-d", required=True, help="Decision ID")
    reject_parser.add_argument(
        "--reason", "-r", required=True, help="Reason for rejection"
    )

    # pending command
    subparsers.add_parser("pending", help="List pending decisions")

    # history command
    history_parser = subparsers.add_parser("history", help="Show decision history")
    history_parser.add_argument(
        "--limit", "-n", type=int, default=20, help="Number of decisions to show"
    )

    # get command
    get_parser = subparsers.add_parser("get", help="Get a specific decision")
    get_parser.add_argument("--decision", "-d", required=True, help="Decision ID")

    # stats command
    subparsers.add_parser("stats", help="Show decision statistics")

    args = parser.parse_args()
    engine = DecisionEngine()

    if args.command == "create":
        try:
            options = json.loads(args.options)
            context = json.loads(args.context)
            decision_id = engine.create(
                title=args.title,
                context=context,
                options=options,
                swarm_id=args.swarm,
            )
            print(f"Decision created: {decision_id}")
            print(
                f"Pending file: ~/.autonomous/paradise-city/controltower/decisions/pending/{decision_id}.md"
            )
        except json.JSONDecodeError as e:
            print(f"Error: Invalid JSON - {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "from-swarm":
        try:
            decision_id = engine.record_from_swarm(args.swarm)
            print(f"Decision created from swarm: {decision_id}")
        except FileNotFoundError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "approve":
        try:
            decision = engine.approve(args.decision, args.choice, args.reason)
            print(f"Decision approved: {decision.decision_id}")
            print(f"  Choice: {decision.chosen_option}")
            print(f"  Status: {decision.status.value}")
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "reject":
        try:
            decision = engine.reject(args.decision, args.reason)
            print(f"Decision rejected: {decision.decision_id}")
            print(f"  Reason: {args.reason}")
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "pending":
        decisions = engine.pending()
        if decisions:
            print(f"Pending decisions ({len(decisions)}):\n")
            for d in decisions:
                swarm_marker = f" [Swarm: {d.swarm_id}]" if d.swarm_id else ""
                print(f"  {d.decision_id}: {d.title}{swarm_marker}")
                print(
                    f"    Options: {', '.join(o.get('label', '?') for o in d.options)}"
                )
                print(f"    Created: {d.created_at.strftime('%Y-%m-%d %H:%M')}")
                print()
        else:
            print("No pending decisions")

    elif args.command == "history":
        decisions = engine.history(args.limit)
        if decisions:
            print(f"Decision history (last {len(decisions)}):\n")
            for d in decisions:
                status_marker = {
                    DecisionStatus.PENDING: "[PENDING]",
                    DecisionStatus.APPROVED: "[APPROVED]",
                    DecisionStatus.REJECTED: "[REJECTED]",
                    DecisionStatus.AUTO_APPROVED: "[AUTO]",
                }.get(d.status, d.status.value)
                print(f"  {d.decision_id}: {d.title}")
                print(f"    Status: {status_marker}")
                if d.chosen_option:
                    print(f"    Choice: {d.chosen_option}")
                print(f"    Created: {d.created_at.strftime('%Y-%m-%d %H:%M')}")
                print()
        else:
            print("No decisions found")

    elif args.command == "get":
        decision = engine.get(args.decision)
        if decision:
            print(json.dumps(decision.to_dict(), indent=2))
        else:
            print(f"Decision not found: {args.decision}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "stats":
        stats = engine.stats()
        print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
