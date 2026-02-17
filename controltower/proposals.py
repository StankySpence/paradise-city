#!/usr/bin/env python3
"""
Proposals - Agent-Initiated Improvement Proposals

Bottom-up work initiation: agents propose improvements upward to
Control Tower for trust-gated review and approval.

Usage:
    python -m controltower.proposals list
    python -m controltower.proposals review <id>
    python -m controltower.proposals approve <id>
    python -m controltower.proposals reject <id> --reason "..."
    python -m controltower.proposals stats
"""

import argparse
import json
import secrets
import sqlite3
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class ProposalType(Enum):
    IMPROVEMENT = "improvement"
    FIX = "fix"
    RESEARCH = "research"
    OPTIMIZATION = "optimization"
    ARCHITECTURE = "architecture"


class ProposalStatus(Enum):
    SUBMITTED = "submitted"
    REVIEWING = "reviewing"
    APPROVED = "approved"
    REJECTED = "rejected"
    IMPLEMENTING = "implementing"
    COMPLETED = "completed"


# ---------------------------------------------------------------------------
# Dataclass
# ---------------------------------------------------------------------------


@dataclass
class Proposal:
    proposal_id: str
    agent_id: str
    source_building: str
    type: str
    title: str
    description: str
    implementation_plan: Optional[str] = None
    priority: str = "P2"
    status: str = "submitted"
    trust_level_at_submission: Optional[int] = None
    review_notes: Optional[str] = None
    reviewed_by: Optional[str] = None
    directive_id: Optional[str] = None
    submitted_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    reviewed_at: Optional[str] = None
    completed_at: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "agent_id": self.agent_id,
            "source_building": self.source_building,
            "type": self.type,
            "title": self.title,
            "description": self.description,
            "implementation_plan": self.implementation_plan,
            "priority": self.priority,
            "status": self.status,
            "trust_level_at_submission": self.trust_level_at_submission,
            "review_notes": self.review_notes,
            "reviewed_by": self.reviewed_by,
            "directive_id": self.directive_id,
            "submitted_at": self.submitted_at,
            "reviewed_at": self.reviewed_at,
            "completed_at": self.completed_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Proposal":
        return cls(
            proposal_id=data["proposal_id"],
            agent_id=data["agent_id"],
            source_building=data["source_building"],
            type=data["type"],
            title=data["title"],
            description=data["description"],
            implementation_plan=data.get("implementation_plan"),
            priority=data.get("priority", "P2"),
            status=data.get("status", "submitted"),
            trust_level_at_submission=data.get("trust_level_at_submission"),
            review_notes=data.get("review_notes"),
            reviewed_by=data.get("reviewed_by"),
            directive_id=data.get("directive_id"),
            submitted_at=data.get("submitted_at", datetime.now(timezone.utc).isoformat()),
            reviewed_at=data.get("reviewed_at"),
            completed_at=data.get("completed_at"),
        )

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Proposal":
        return cls(
            proposal_id=row["proposal_id"],
            agent_id=row["agent_id"],
            source_building=row["source_building"],
            type=row["type"],
            title=row["title"],
            description=row["description"],
            implementation_plan=row["implementation_plan"],
            priority=row["priority"],
            status=row["status"],
            trust_level_at_submission=row["trust_level_at_submission"],
            review_notes=row["review_notes"],
            reviewed_by=row["reviewed_by"],
            directive_id=row["directive_id"],
            submitted_at=row["submitted_at"],
            reviewed_at=row["reviewed_at"],
            completed_at=row["completed_at"],
        )


# ---------------------------------------------------------------------------
# ProposalManager
# ---------------------------------------------------------------------------

DEFAULT_DB_PATH = Path.home() / ".autonomous" / "paradise-city" / "controltower" / "proposals.db"

POLICY_PATH = Path(__file__).parent / "config" / "policy.json"


class ProposalManager:
    """Manages agent proposals: submit, review, approve, reject, query."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: Optional[sqlite3.Connection] = None
        self._policy: Optional[dict] = None
        self._init_db()

    # -- DB Setup -----------------------------------------------------------

    def _init_db(self) -> None:
        conn = self._get_conn()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS proposals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                proposal_id TEXT UNIQUE NOT NULL,
                agent_id TEXT NOT NULL,
                source_building TEXT NOT NULL,
                type TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                implementation_plan TEXT,
                priority TEXT DEFAULT 'P2',
                status TEXT NOT NULL DEFAULT 'submitted',
                trust_level_at_submission INTEGER,
                review_notes TEXT,
                reviewed_by TEXT,
                directive_id TEXT,
                submitted_at TEXT NOT NULL,
                reviewed_at TEXT,
                completed_at TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_proposals_proposal_id
                ON proposals(proposal_id);
            CREATE INDEX IF NOT EXISTS idx_proposals_status
                ON proposals(status);
            CREATE INDEX IF NOT EXISTS idx_proposals_priority
                ON proposals(priority);
            CREATE INDEX IF NOT EXISTS idx_proposals_source_building
                ON proposals(source_building);
            CREATE INDEX IF NOT EXISTS idx_proposals_agent_id
                ON proposals(agent_id);
            CREATE INDEX IF NOT EXISTS idx_proposals_status_priority
                ON proposals(status, priority);
        """)

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(str(self.db_path))
            self._conn.row_factory = sqlite3.Row
        return self._conn

    # -- Policy -------------------------------------------------------------

    def _load_policy(self) -> dict:
        if self._policy is None:
            if POLICY_PATH.exists():
                self._policy = json.loads(POLICY_PATH.read_text())
            else:
                self._policy = {
                    "proposals": {
                        "auto_approve_rules": {
                            "L3": ["P2", "P3"],
                            "L2": ["P3"],
                            "L1": [],
                            "L0": [],
                        },
                        "always_human_review": ["P0", "P1"],
                        "max_pending_per_agent": 5,
                        "review_timeout_hours": 24,
                        "auto_reject_on_timeout": False,
                    }
                }
        return self._policy

    # -- ID Generation ------------------------------------------------------

    @staticmethod
    def _generate_proposal_id() -> str:
        now = datetime.now(timezone.utc)
        return f"PROP-{now.strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"

    # -- Submit -------------------------------------------------------------

    def submit(
        self,
        agent_id: str,
        source_building: str,
        type: str,
        title: str,
        description: str,
        plan: Optional[dict] = None,
        priority: str = "P2",
        trust_level: Optional[int] = None,
    ) -> str:
        """Submit a new proposal. Returns proposal_id."""
        policy = self._load_policy()
        proposals_policy = policy.get("proposals", {})

        # Check max pending per agent
        max_pending = proposals_policy.get("max_pending_per_agent", 5)
        pending_count = self._count_pending_by_agent(agent_id)
        if pending_count >= max_pending:
            raise ValueError(
                f"Agent {agent_id} already has {pending_count} pending proposals "
                f"(max {max_pending})"
            )

        # Validate type
        try:
            ProposalType(type)
        except ValueError:
            valid = [t.value for t in ProposalType]
            raise ValueError(f"Invalid type '{type}'. Must be one of: {valid}")

        proposal_id = self._generate_proposal_id()
        now = datetime.now(timezone.utc).isoformat()

        conn = self._get_conn()
        conn.execute(
            """INSERT INTO proposals
               (proposal_id, agent_id, source_building, type, title,
                description, implementation_plan, priority, status,
                trust_level_at_submission, submitted_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                proposal_id,
                agent_id,
                source_building,
                type,
                title,
                description,
                json.dumps(plan) if plan else None,
                priority,
                ProposalStatus.SUBMITTED.value,
                trust_level,
                now,
            ),
        )
        conn.commit()
        return proposal_id

    # -- Review / Approve / Reject ------------------------------------------

    def review(
        self,
        proposal_id: str,
        decision: str,
        notes: Optional[str] = None,
        reviewer: str = "human",
    ) -> bool:
        """Review a proposal: approve or reject."""
        if decision == "approve":
            return self.approve(proposal_id, notes=notes, reviewer=reviewer)
        elif decision == "reject":
            return self.reject(proposal_id, reason=notes or "No reason given", reviewer=reviewer)
        else:
            raise ValueError(f"Invalid decision '{decision}'. Must be 'approve' or 'reject'.")

    def approve(
        self,
        proposal_id: str,
        notes: Optional[str] = None,
        reviewer: str = "human",
        directive_id: Optional[str] = None,
    ) -> bool:
        """Approve a proposal. Optionally link to a created directive."""
        now = datetime.now(timezone.utc).isoformat()
        conn = self._get_conn()

        # Build review_notes as JSON array
        review_notes = self._append_review_note(proposal_id, notes, reviewer) if notes else None

        updates = {
            "status": ProposalStatus.APPROVED.value,
            "reviewed_by": reviewer,
            "reviewed_at": now,
        }
        if review_notes is not None:
            updates["review_notes"] = review_notes
        if directive_id:
            updates["directive_id"] = directive_id

        return self._update_proposal(proposal_id, updates)

    def reject(
        self,
        proposal_id: str,
        reason: str,
        reviewer: str = "human",
    ) -> bool:
        """Reject a proposal with a reason."""
        now = datetime.now(timezone.utc).isoformat()
        review_notes = self._append_review_note(proposal_id, reason, reviewer)

        return self._update_proposal(
            proposal_id,
            {
                "status": ProposalStatus.REJECTED.value,
                "reviewed_by": reviewer,
                "reviewed_at": now,
                "review_notes": review_notes,
            },
        )

    def mark_implementing(self, proposal_id: str) -> bool:
        """Mark a proposal as being implemented."""
        return self._update_proposal(
            proposal_id,
            {
                "status": ProposalStatus.IMPLEMENTING.value,
            },
        )

    def mark_completed(self, proposal_id: str) -> bool:
        """Mark a proposal as completed."""
        now = datetime.now(timezone.utc).isoformat()
        return self._update_proposal(
            proposal_id,
            {
                "status": ProposalStatus.COMPLETED.value,
                "completed_at": now,
            },
        )

    # -- Auto-Approve Logic -------------------------------------------------

    def can_auto_approve(self, trust_level: int, priority: str) -> bool:
        """Check if a proposal can be auto-approved per policy."""
        policy = self._load_policy()
        proposals_policy = policy.get("proposals", {})

        # P0/P1 always require human review
        always_human = proposals_policy.get("always_human_review", ["P0", "P1"])
        if priority in always_human:
            return False

        # Check trust level against auto-approve rules
        auto_rules = proposals_policy.get("auto_approve_rules", {})
        trust_key = f"L{trust_level}"
        allowed_priorities = auto_rules.get(trust_key, [])
        return priority in allowed_priorities

    # -- Queries ------------------------------------------------------------

    def get(self, proposal_id: str) -> Optional[Proposal]:
        """Get a single proposal by ID."""
        conn = self._get_conn()
        row = conn.execute(
            "SELECT * FROM proposals WHERE proposal_id = ?",
            (proposal_id,),
        ).fetchone()
        return Proposal.from_row(row) if row else None

    def pending(self) -> list[Proposal]:
        """All submitted proposals awaiting review, ordered by priority."""
        conn = self._get_conn()
        rows = conn.execute(
            """SELECT * FROM proposals
               WHERE status = ?
               ORDER BY
                   CASE priority
                       WHEN 'P0' THEN 0
                       WHEN 'P1' THEN 1
                       WHEN 'P2' THEN 2
                       WHEN 'P3' THEN 3
                       ELSE 4
                   END,
                   submitted_at ASC""",
            (ProposalStatus.SUBMITTED.value,),
        ).fetchall()
        return [Proposal.from_row(r) for r in rows]

    def by_agent(self, agent_id: str) -> list[Proposal]:
        """All proposals from a specific agent."""
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM proposals WHERE agent_id = ? ORDER BY submitted_at DESC",
            (agent_id,),
        ).fetchall()
        return [Proposal.from_row(r) for r in rows]

    def by_status(self, status: str) -> list[Proposal]:
        """All proposals with a given status."""
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM proposals WHERE status = ? ORDER BY submitted_at DESC",
            (status,),
        ).fetchall()
        return [Proposal.from_row(r) for r in rows]

    def history(self, limit: int = 20) -> list[Proposal]:
        """Recent proposals regardless of status."""
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM proposals ORDER BY submitted_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [Proposal.from_row(r) for r in rows]

    def stats(self) -> dict[str, Any]:
        """Aggregate proposal statistics."""
        conn = self._get_conn()
        row = conn.execute("""
            SELECT
                COUNT(*) as total,
                SUM(CASE WHEN status = 'submitted' THEN 1 ELSE 0 END) as pending,
                SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) as approved,
                SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) as rejected,
                SUM(CASE WHEN status = 'implementing' THEN 1 ELSE 0 END) as implementing,
                SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as completed
            FROM proposals
        """).fetchone()

        total = row["total"] or 0
        approved = row["approved"] or 0
        rejected = row["rejected"] or 0
        decided = approved + rejected

        # Per-agent breakdown
        agent_rows = conn.execute("""
            SELECT agent_id,
                   COUNT(*) as total,
                   SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) as approved,
                   SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) as rejected
            FROM proposals
            GROUP BY agent_id
            ORDER BY total DESC
        """).fetchall()

        # Per-type breakdown
        type_rows = conn.execute("""
            SELECT type, COUNT(*) as count
            FROM proposals
            GROUP BY type
            ORDER BY count DESC
        """).fetchall()

        return {
            "total": total,
            "pending": row["pending"] or 0,
            "approved": approved,
            "rejected": rejected,
            "implementing": row["implementing"] or 0,
            "completed": row["completed"] or 0,
            "approval_rate": round(approved / decided * 100, 1) if decided > 0 else 0.0,
            "by_agent": [
                {
                    "agent_id": r["agent_id"],
                    "total": r["total"],
                    "approved": r["approved"],
                    "rejected": r["rejected"],
                }
                for r in agent_rows
            ],
            "by_type": [{"type": r["type"], "count": r["count"]} for r in type_rows],
        }

    # -- Internal Helpers ---------------------------------------------------

    def _update_proposal(self, proposal_id: str, updates: dict[str, Any]) -> bool:
        """Update proposal fields dynamically."""
        if not updates:
            return False

        set_parts = []
        values = []
        for key, val in updates.items():
            set_parts.append(f"{key} = ?")
            values.append(val)

        values.append(proposal_id)
        sql = f"UPDATE proposals SET {', '.join(set_parts)} WHERE proposal_id = ?"

        conn = self._get_conn()
        cursor = conn.execute(sql, values)
        conn.commit()
        return cursor.rowcount > 0

    def _count_pending_by_agent(self, agent_id: str) -> int:
        """Count pending proposals for an agent."""
        conn = self._get_conn()
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM proposals WHERE agent_id = ? AND status = ?",
            (agent_id, ProposalStatus.SUBMITTED.value),
        ).fetchone()
        return row["cnt"] if row else 0

    def _append_review_note(self, proposal_id: str, note: str, reviewer: str) -> str:
        """Append a review note to the JSON array. Returns updated JSON string."""
        conn = self._get_conn()
        row = conn.execute(
            "SELECT review_notes FROM proposals WHERE proposal_id = ?",
            (proposal_id,),
        ).fetchone()

        existing: list = []
        if row and row["review_notes"]:
            try:
                existing = json.loads(row["review_notes"])
            except json.JSONDecodeError:
                existing = []

        existing.append(
            {
                "reviewer": reviewer,
                "note": note,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        return json.dumps(existing)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

STATUS_MARKERS = {
    "submitted": "📋",
    "reviewing": "🔍",
    "approved": "✅",
    "rejected": "❌",
    "implementing": "🔨",
    "completed": "🏁",
}


def main():
    parser = argparse.ArgumentParser(
        description="Proposal Management",
        prog="python -m controltower.proposals",
    )
    sub = parser.add_subparsers(dest="command")

    # list
    list_p = sub.add_parser("list", help="Show pending proposals")
    list_p.add_argument("--all", action="store_true", help="Show all, not just pending")
    list_p.add_argument("--status", help="Filter by status")

    # review
    review_p = sub.add_parser("review", help="Review a proposal")
    review_p.add_argument("proposal_id", help="Proposal ID")

    # approve
    approve_p = sub.add_parser("approve", help="Approve a proposal")
    approve_p.add_argument("proposal_id", help="Proposal ID")
    approve_p.add_argument("--notes", help="Approval notes")

    # reject
    reject_p = sub.add_parser("reject", help="Reject a proposal")
    reject_p.add_argument("proposal_id", help="Proposal ID")
    reject_p.add_argument("--reason", required=True, help="Rejection reason")

    # stats
    sub.add_parser("stats", help="Proposal statistics")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    mgr = ProposalManager()

    if args.command == "list":
        if args.status:
            proposals = mgr.by_status(args.status)
        elif args.all:
            proposals = mgr.history(limit=50)
        else:
            proposals = mgr.pending()

        if not proposals:
            print("No proposals found.")
            return

        for p in proposals:
            marker = STATUS_MARKERS.get(p.status, "?")
            title = p.title[:60] + "..." if len(p.title) > 60 else p.title
            print(f"  {marker} [{p.proposal_id}] {p.priority} {title}")
            print(f"     from: {p.agent_id} ({p.source_building})  type: {p.type}")
            if p.reviewed_by:
                print(f"     reviewed by: {p.reviewed_by} at {p.reviewed_at}")
            print()

    elif args.command == "review":
        proposal = mgr.get(args.proposal_id)
        if not proposal:
            print(f"Proposal {args.proposal_id} not found.")
            sys.exit(1)

        marker = STATUS_MARKERS.get(proposal.status, "?")
        print(f"\n{marker} Proposal: {proposal.proposal_id}")
        print(f"  Title:    {proposal.title}")
        print(f"  Type:     {proposal.type}")
        print(f"  Priority: {proposal.priority}")
        print(f"  Status:   {proposal.status}")
        print(f"  Agent:    {proposal.agent_id}")
        print(f"  Building: {proposal.source_building}")
        print(f"  Trust:    L{proposal.trust_level_at_submission}")
        print(f"  Submitted: {proposal.submitted_at}")
        print(f"\n  Description:\n    {proposal.description}")
        if proposal.implementation_plan:
            print(f"\n  Plan: {proposal.implementation_plan}")
        if proposal.review_notes:
            print(f"\n  Review Notes: {proposal.review_notes}")
        if proposal.directive_id:
            print(f"\n  Directive: {proposal.directive_id}")
        print()

    elif args.command == "approve":
        ok = mgr.approve(args.proposal_id, notes=args.notes, reviewer="human")
        if ok:
            print(f"Approved: {args.proposal_id}")
        else:
            print(f"Failed to approve {args.proposal_id} (not found or already reviewed)")
            sys.exit(1)

    elif args.command == "reject":
        ok = mgr.reject(args.proposal_id, reason=args.reason, reviewer="human")
        if ok:
            print(f"Rejected: {args.proposal_id}")
        else:
            print(f"Failed to reject {args.proposal_id} (not found or already reviewed)")
            sys.exit(1)

    elif args.command == "stats":
        s = mgr.stats()
        print("\nProposal Statistics:")
        print(f"  Total:        {s['total']}")
        print(f"  Pending:      {s['pending']}")
        print(f"  Approved:     {s['approved']}")
        print(f"  Rejected:     {s['rejected']}")
        print(f"  Implementing: {s['implementing']}")
        print(f"  Completed:    {s['completed']}")
        print(f"  Approval Rate: {s['approval_rate']}%")

        if s["by_agent"]:
            print("\n  By Agent:")
            for a in s["by_agent"]:
                print(
                    f"    {a['agent_id']}: {a['total']} total, {a['approved']} approved, {a['rejected']} rejected"
                )

        if s["by_type"]:
            print("\n  By Type:")
            for t in s["by_type"]:
                print(f"    {t['type']}: {t['count']}")
        print()


if __name__ == "__main__":
    main()
