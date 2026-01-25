#!/usr/bin/env python3
"""
Approval Workflow - Human Decision Timeout Handling (Gap 10.1)

Gap 10.1: Human Goes Dark Mid-Decision
- Agent requests approval, human never responds
- Need graceful degradation policies
- Track approval debt for later reconciliation

This module provides:
1. ApprovalRequest: Structured approval request
2. ApprovalWorkflow: Manages approval lifecycle
3. AutoApprovalPolicy: Rules for when to auto-approve
4. ApprovalDebt: Track auto-approved items for later review

USAGE:
    from controltower.approval_workflow import (
        ApprovalWorkflow, ApprovalRequest, AutoApprovalPolicy
    )

    workflow = ApprovalWorkflow()

    # Request approval
    request = workflow.request_approval(
        action="deploy_to_production",
        context={"version": "1.2.3", "risk": "low"},
        agent_id="factory-agent-1",
        auto_policy=AutoApprovalPolicy.APPROVE_LOW_RISK,
    )

    # Check status
    result = workflow.check_approval(request.request_id)

    # If timed out with auto-policy
    if result.auto_approved:
        # Track for later human review
        workflow.add_to_debt_ledger(request)
"""

import json
import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Optional


# Configuration
APPROVAL_DIR = Path.home() / ".autonomous" / "paradise-city" / "controltower" / "approvals"
DEBT_LEDGER_FILE = APPROVAL_DIR / "debt_ledger.json"
DEFAULT_APPROVAL_TIMEOUT_SECONDS = 600  # 10 minutes
URGENT_APPROVAL_TIMEOUT_SECONDS = 120   # 2 minutes


class ApprovalStatus(Enum):
    """Status of an approval request."""
    PENDING = "pending"           # Waiting for human response
    APPROVED = "approved"         # Human approved
    DENIED = "denied"             # Human denied
    AUTO_APPROVED = "auto_approved"  # Auto-approved due to timeout
    AUTO_DENIED = "auto_denied"   # Auto-denied due to timeout
    EXPIRED = "expired"           # Timed out, no auto-policy
    CANCELLED = "cancelled"       # Request cancelled by agent


class RiskLevel(Enum):
    """Risk level of an action requiring approval."""
    TRIVIAL = "trivial"     # No real risk (informational only)
    LOW = "low"             # Recoverable if wrong
    MEDIUM = "medium"       # Some impact, needs review
    HIGH = "high"           # Significant impact
    CRITICAL = "critical"   # Cannot be undone, must be human-approved


class AutoApprovalPolicy(Enum):
    """Policy for auto-approval on timeout."""
    NEVER = "never"                       # Always wait for human
    APPROVE_TRIVIAL = "approve_trivial"   # Auto-approve trivial risk only
    APPROVE_LOW_RISK = "approve_low_risk" # Auto-approve low risk and below
    APPROVE_MEDIUM = "approve_medium"     # Auto-approve medium risk and below
    DENY_ON_TIMEOUT = "deny_on_timeout"   # Auto-deny if human doesn't respond
    DELEGATE_TO_TRUSTED = "delegate"      # Let trusted agent decide


@dataclass
class ApprovalRequest:
    """A request for human approval."""
    request_id: str
    action: str                    # What action needs approval
    description: str               # Human-readable description
    context: dict                  # Relevant context for decision
    risk_level: RiskLevel
    agent_id: str                  # Who is requesting
    building: str                  # Which building

    # Timing
    created_at: datetime
    timeout_at: datetime
    timeout_seconds: int

    # Policy
    auto_policy: AutoApprovalPolicy

    # Status
    status: ApprovalStatus = ApprovalStatus.PENDING

    # Response
    responded_at: Optional[datetime] = None
    responder: Optional[str] = None
    response_notes: Optional[str] = None

    # Escalation tracking
    escalation_id: Optional[str] = None
    reminder_count: int = 0
    last_reminder_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        return {
            "request_id": self.request_id,
            "action": self.action,
            "description": self.description,
            "context": self.context,
            "risk_level": self.risk_level.value,
            "agent_id": self.agent_id,
            "building": self.building,
            "created_at": self.created_at.isoformat(),
            "timeout_at": self.timeout_at.isoformat(),
            "timeout_seconds": self.timeout_seconds,
            "auto_policy": self.auto_policy.value,
            "status": self.status.value,
            "responded_at": self.responded_at.isoformat() if self.responded_at else None,
            "responder": self.responder,
            "response_notes": self.response_notes,
            "escalation_id": self.escalation_id,
            "reminder_count": self.reminder_count,
            "last_reminder_at": self.last_reminder_at.isoformat() if self.last_reminder_at else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ApprovalRequest":
        return cls(
            request_id=data["request_id"],
            action=data["action"],
            description=data.get("description", ""),
            context=data.get("context", {}),
            risk_level=RiskLevel(data.get("risk_level", "medium")),
            agent_id=data["agent_id"],
            building=data.get("building", "unknown"),
            created_at=datetime.fromisoformat(data["created_at"]),
            timeout_at=datetime.fromisoformat(data["timeout_at"]),
            timeout_seconds=data.get("timeout_seconds", DEFAULT_APPROVAL_TIMEOUT_SECONDS),
            auto_policy=AutoApprovalPolicy(data.get("auto_policy", "never")),
            status=ApprovalStatus(data.get("status", "pending")),
            responded_at=datetime.fromisoformat(data["responded_at"]) if data.get("responded_at") else None,
            responder=data.get("responder"),
            response_notes=data.get("response_notes"),
            escalation_id=data.get("escalation_id"),
            reminder_count=data.get("reminder_count", 0),
            last_reminder_at=datetime.fromisoformat(data["last_reminder_at"]) if data.get("last_reminder_at") else None,
        )


@dataclass
class ApprovalDebtEntry:
    """An auto-approved item that needs later human review."""
    request_id: str
    action: str
    context: dict
    auto_approved_at: datetime
    original_risk_level: RiskLevel
    agent_id: str

    # Review tracking
    reviewed: bool = False
    reviewed_at: Optional[datetime] = None
    reviewer: Optional[str] = None
    review_outcome: Optional[str] = None  # "correct", "incorrect", "needs_change"

    def to_dict(self) -> dict:
        return {
            "request_id": self.request_id,
            "action": self.action,
            "context": self.context,
            "auto_approved_at": self.auto_approved_at.isoformat(),
            "original_risk_level": self.original_risk_level.value,
            "agent_id": self.agent_id,
            "reviewed": self.reviewed,
            "reviewed_at": self.reviewed_at.isoformat() if self.reviewed_at else None,
            "reviewer": self.reviewer,
            "review_outcome": self.review_outcome,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ApprovalDebtEntry":
        return cls(
            request_id=data["request_id"],
            action=data["action"],
            context=data.get("context", {}),
            auto_approved_at=datetime.fromisoformat(data["auto_approved_at"]),
            original_risk_level=RiskLevel(data.get("original_risk_level", "medium")),
            agent_id=data["agent_id"],
            reviewed=data.get("reviewed", False),
            reviewed_at=datetime.fromisoformat(data["reviewed_at"]) if data.get("reviewed_at") else None,
            reviewer=data.get("reviewer"),
            review_outcome=data.get("review_outcome"),
        )


class ApprovalWorkflow:
    """
    Manages approval requests with timeout handling.

    Key features:
    - Structured approval requests
    - Timeout with auto-approval policies
    - Debt ledger for later human review
    - Integration with escalation system
    """

    def __init__(
        self,
        approval_dir: Optional[Path] = None,
        logger: Optional[logging.Logger] = None,
    ):
        self.approval_dir = approval_dir or APPROVAL_DIR
        self.approval_dir.mkdir(parents=True, exist_ok=True)

        self.logger = logger or logging.getLogger("paradise.approval_workflow")
        self._lock = threading.Lock()

        # Debt ledger
        self._debt_ledger: list[ApprovalDebtEntry] = []
        self._load_debt_ledger()

        # Trusted agent delegation callback
        self._trusted_agent_delegate: Optional[Callable[[ApprovalRequest], bool]] = None

    def _load_debt_ledger(self) -> None:
        """Load debt ledger from disk."""
        if DEBT_LEDGER_FILE.exists():
            try:
                data = json.loads(DEBT_LEDGER_FILE.read_text())
                self._debt_ledger = [
                    ApprovalDebtEntry.from_dict(entry)
                    for entry in data.get("entries", [])
                ]
            except Exception as e:
                self.logger.warning(f"Failed to load debt ledger: {e}")

    def _save_debt_ledger(self) -> None:
        """Save debt ledger to disk."""
        data = {
            "version": "1.0",
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "entries": [e.to_dict() for e in self._debt_ledger],
        }
        tmp_path = DEBT_LEDGER_FILE.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(data, indent=2))
        tmp_path.rename(DEBT_LEDGER_FILE)

    def _generate_id(self) -> str:
        """Generate unique approval request ID."""
        import secrets
        now = datetime.now(timezone.utc)
        return f"APR-{now.strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(4)}"

    def _get_request_path(self, request_id: str) -> Path:
        """Get file path for request."""
        return self.approval_dir / f"{request_id}.json"

    def _save_request(self, request: ApprovalRequest) -> None:
        """Save request to disk."""
        path = self._get_request_path(request.request_id)
        tmp_path = path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(request.to_dict(), indent=2))
        tmp_path.rename(path)

    def _load_request(self, request_id: str) -> Optional[ApprovalRequest]:
        """Load request from disk."""
        path = self._get_request_path(request_id)
        if not path.exists():
            return None
        try:
            return ApprovalRequest.from_dict(json.loads(path.read_text()))
        except Exception:
            return None

    def _get_timeout(self, risk_level: RiskLevel) -> int:
        """Get timeout based on risk level."""
        timeouts = {
            RiskLevel.TRIVIAL: 60,    # 1 minute
            RiskLevel.LOW: 300,       # 5 minutes
            RiskLevel.MEDIUM: 600,    # 10 minutes
            RiskLevel.HIGH: 1800,     # 30 minutes
            RiskLevel.CRITICAL: 3600, # 1 hour (must wait)
        }
        return timeouts.get(risk_level, DEFAULT_APPROVAL_TIMEOUT_SECONDS)

    def set_trusted_agent_delegate(
        self,
        delegate: Callable[[ApprovalRequest], bool],
    ) -> None:
        """
        Set callback for trusted agent delegation.

        The delegate function receives an ApprovalRequest and returns
        True for approve, False for deny.
        """
        self._trusted_agent_delegate = delegate

    def request_approval(
        self,
        action: str,
        description: str,
        context: dict,
        agent_id: str,
        building: str = "unknown",
        risk_level: str = "medium",
        auto_policy: str = "never",
        timeout_override: Optional[int] = None,
    ) -> ApprovalRequest:
        """
        Request human approval for an action.

        Args:
            action: Action identifier (e.g., "deploy", "delete_file")
            description: Human-readable description
            context: Context for decision making
            agent_id: ID of requesting agent
            building: Which building is requesting
            risk_level: "trivial", "low", "medium", "high", "critical"
            auto_policy: What to do on timeout
            timeout_override: Custom timeout in seconds

        Returns:
            ApprovalRequest for tracking
        """
        risk = RiskLevel(risk_level)
        policy = AutoApprovalPolicy(auto_policy)
        timeout = timeout_override or self._get_timeout(risk)
        now = datetime.now(timezone.utc)

        request = ApprovalRequest(
            request_id=self._generate_id(),
            action=action,
            description=description,
            context=context,
            risk_level=risk,
            agent_id=agent_id,
            building=building,
            created_at=now,
            timeout_at=now + timedelta(seconds=timeout),
            timeout_seconds=timeout,
            auto_policy=policy,
        )

        self._save_request(request)
        self.logger.info(f"Approval requested: {request.request_id} ({action}, {risk_level})")

        # Trigger escalation if available
        self._trigger_escalation(request)

        return request

    def _trigger_escalation(self, request: ApprovalRequest) -> None:
        """Trigger escalation for approval request."""
        try:
            from postal.escalation import EscalationManager

            urgency_map = {
                RiskLevel.TRIVIAL: "low",
                RiskLevel.LOW: "low",
                RiskLevel.MEDIUM: "normal",
                RiskLevel.HIGH: "high",
                RiskLevel.CRITICAL: "critical",
            }

            manager = EscalationManager()
            esc_request = manager.escalate(
                reason=f"Approval needed: {request.description}",
                urgency=urgency_map.get(request.risk_level, "normal"),
                context={
                    "approval_id": request.request_id,
                    "action": request.action,
                    "risk_level": request.risk_level.value,
                    **request.context,
                },
                source_building=request.building,
                source_agent_id=request.agent_id,
            )
            request.escalation_id = esc_request.escalation_id
            self._save_request(request)

        except Exception as e:
            self.logger.warning(f"Failed to trigger escalation: {e}")

    def approve(
        self,
        request_id: str,
        responder: str = "human",
        notes: Optional[str] = None,
    ) -> bool:
        """
        Approve a pending request.

        Returns:
            True if approval was recorded
        """
        request = self._load_request(request_id)
        if request is None:
            return False

        if request.status != ApprovalStatus.PENDING:
            self.logger.warning(f"Cannot approve {request_id}: status is {request.status}")
            return False

        request.status = ApprovalStatus.APPROVED
        request.responded_at = datetime.now(timezone.utc)
        request.responder = responder
        request.response_notes = notes

        self._save_request(request)
        self.logger.info(f"Approved: {request_id}")

        return True

    def deny(
        self,
        request_id: str,
        responder: str = "human",
        notes: Optional[str] = None,
    ) -> bool:
        """
        Deny a pending request.

        Returns:
            True if denial was recorded
        """
        request = self._load_request(request_id)
        if request is None:
            return False

        if request.status != ApprovalStatus.PENDING:
            return False

        request.status = ApprovalStatus.DENIED
        request.responded_at = datetime.now(timezone.utc)
        request.responder = responder
        request.response_notes = notes

        self._save_request(request)
        self.logger.info(f"Denied: {request_id}")

        return True

    def check_approval(self, request_id: str) -> Optional[ApprovalRequest]:
        """
        Check the status of an approval request.

        Also handles timeout processing if needed.

        Returns:
            Updated ApprovalRequest or None if not found
        """
        request = self._load_request(request_id)
        if request is None:
            return None

        # If still pending, check for timeout
        if request.status == ApprovalStatus.PENDING:
            if datetime.now(timezone.utc) > request.timeout_at:
                self._handle_timeout(request)
                request = self._load_request(request_id)

        return request

    def _handle_timeout(self, request: ApprovalRequest) -> None:
        """Handle timeout based on auto-approval policy."""
        policy = request.auto_policy
        risk = request.risk_level

        self.logger.warning(f"Approval timeout: {request.request_id} (policy: {policy.value})")

        if policy == AutoApprovalPolicy.NEVER:
            request.status = ApprovalStatus.EXPIRED
            self._save_request(request)

        elif policy == AutoApprovalPolicy.APPROVE_TRIVIAL:
            if risk == RiskLevel.TRIVIAL:
                self._auto_approve(request)
            else:
                request.status = ApprovalStatus.EXPIRED
                self._save_request(request)

        elif policy == AutoApprovalPolicy.APPROVE_LOW_RISK:
            if risk in (RiskLevel.TRIVIAL, RiskLevel.LOW):
                self._auto_approve(request)
            else:
                request.status = ApprovalStatus.EXPIRED
                self._save_request(request)

        elif policy == AutoApprovalPolicy.APPROVE_MEDIUM:
            if risk in (RiskLevel.TRIVIAL, RiskLevel.LOW, RiskLevel.MEDIUM):
                self._auto_approve(request)
            else:
                request.status = ApprovalStatus.EXPIRED
                self._save_request(request)

        elif policy == AutoApprovalPolicy.DENY_ON_TIMEOUT:
            request.status = ApprovalStatus.AUTO_DENIED
            request.responded_at = datetime.now(timezone.utc)
            request.responder = "auto_policy"
            self._save_request(request)

        elif policy == AutoApprovalPolicy.DELEGATE_TO_TRUSTED:
            self._delegate_to_trusted(request)

    def _auto_approve(self, request: ApprovalRequest) -> None:
        """Auto-approve a request and add to debt ledger."""
        request.status = ApprovalStatus.AUTO_APPROVED
        request.responded_at = datetime.now(timezone.utc)
        request.responder = "auto_policy"
        self._save_request(request)

        # Add to debt ledger for later review
        self.add_to_debt_ledger(request)

        self.logger.warning(f"Auto-approved: {request.request_id} (added to debt ledger)")

    def _delegate_to_trusted(self, request: ApprovalRequest) -> None:
        """Delegate decision to a trusted agent."""
        if self._trusted_agent_delegate:
            try:
                decision = self._trusted_agent_delegate(request)
                if decision:
                    request.status = ApprovalStatus.AUTO_APPROVED
                    request.responder = "trusted_agent"
                else:
                    request.status = ApprovalStatus.AUTO_DENIED
                    request.responder = "trusted_agent"

                request.responded_at = datetime.now(timezone.utc)
                self._save_request(request)

                if decision:
                    self.add_to_debt_ledger(request)

                self.logger.info(f"Delegated to trusted agent: {request.request_id} -> {'approved' if decision else 'denied'}")
                return

            except Exception as e:
                self.logger.warning(f"Trusted agent delegation failed: {e}")

        # No delegate or failed, expire
        request.status = ApprovalStatus.EXPIRED
        self._save_request(request)

    def add_to_debt_ledger(self, request: ApprovalRequest) -> None:
        """Add an auto-approved request to the debt ledger."""
        entry = ApprovalDebtEntry(
            request_id=request.request_id,
            action=request.action,
            context=request.context,
            auto_approved_at=request.responded_at or datetime.now(timezone.utc),
            original_risk_level=request.risk_level,
            agent_id=request.agent_id,
        )

        with self._lock:
            self._debt_ledger.append(entry)
            self._save_debt_ledger()

    def review_debt(
        self,
        request_id: str,
        reviewer: str,
        outcome: str,
    ) -> bool:
        """
        Review an auto-approved item from debt ledger.

        Args:
            request_id: Original approval request ID
            reviewer: Who is reviewing
            outcome: "correct", "incorrect", "needs_change"

        Returns:
            True if review was recorded
        """
        with self._lock:
            for entry in self._debt_ledger:
                if entry.request_id == request_id:
                    entry.reviewed = True
                    entry.reviewed_at = datetime.now(timezone.utc)
                    entry.reviewer = reviewer
                    entry.review_outcome = outcome
                    self._save_debt_ledger()

                    self.logger.info(f"Debt reviewed: {request_id} -> {outcome}")
                    return True

        return False

    def get_pending_debt(self) -> list[ApprovalDebtEntry]:
        """Get all unreviewed items from debt ledger."""
        with self._lock:
            return [e for e in self._debt_ledger if not e.reviewed]

    def get_pending_approvals(self) -> list[ApprovalRequest]:
        """Get all pending approval requests."""
        pending = []

        for f in self.approval_dir.glob("APR-*.json"):
            try:
                request = ApprovalRequest.from_dict(json.loads(f.read_text()))
                if request.status == ApprovalStatus.PENDING:
                    pending.append(request)
            except Exception:
                continue

        # Sort by risk level (critical first) then created time
        risk_order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "trivial": 4}
        pending.sort(key=lambda r: (risk_order.get(r.risk_level.value, 2), r.created_at))

        return pending

    def process_all_timeouts(self) -> list[ApprovalRequest]:
        """
        Process all timed-out approval requests.

        Returns:
            List of requests that were auto-handled
        """
        processed = []
        now = datetime.now(timezone.utc)

        for f in self.approval_dir.glob("APR-*.json"):
            try:
                request = ApprovalRequest.from_dict(json.loads(f.read_text()))

                if request.status == ApprovalStatus.PENDING and now > request.timeout_at:
                    self._handle_timeout(request)
                    processed.append(self._load_request(request.request_id))

            except Exception as e:
                self.logger.warning(f"Error processing {f}: {e}")

        return processed

    def get_stats(self) -> dict:
        """Get approval workflow statistics."""
        stats = {
            "pending": 0,
            "approved": 0,
            "denied": 0,
            "auto_approved": 0,
            "auto_denied": 0,
            "expired": 0,
            "pending_debt": len(self.get_pending_debt()),
            "reviewed_debt": len([e for e in self._debt_ledger if e.reviewed]),
        }

        for f in self.approval_dir.glob("APR-*.json"):
            try:
                data = json.loads(f.read_text())
                status = data.get("status", "pending")
                if status in stats:
                    stats[status] += 1
            except Exception:
                continue

        return stats


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Approval Workflow Manager")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # request command
    req_parser = subparsers.add_parser("request", help="Create approval request")
    req_parser.add_argument("action", help="Action needing approval")
    req_parser.add_argument("--description", "-d", default="", help="Description")
    req_parser.add_argument("--risk", "-r", default="medium",
                           choices=["trivial", "low", "medium", "high", "critical"])
    req_parser.add_argument("--policy", "-p", default="never",
                           choices=["never", "approve_trivial", "approve_low_risk",
                                   "approve_medium", "deny_on_timeout", "delegate"])
    req_parser.add_argument("--agent", "-a", default="cli", help="Agent ID")

    # approve command
    app_parser = subparsers.add_parser("approve", help="Approve request")
    app_parser.add_argument("request_id", help="Request ID")
    app_parser.add_argument("--notes", "-n", default="", help="Notes")

    # deny command
    deny_parser = subparsers.add_parser("deny", help="Deny request")
    deny_parser.add_argument("request_id", help="Request ID")
    deny_parser.add_argument("--notes", "-n", default="", help="Notes")

    # check command
    chk_parser = subparsers.add_parser("check", help="Check request status")
    chk_parser.add_argument("request_id", help="Request ID")

    # pending command
    subparsers.add_parser("pending", help="List pending approvals")

    # debt command
    subparsers.add_parser("debt", help="Show approval debt")

    # stats command
    subparsers.add_parser("stats", help="Show statistics")

    # process-timeouts command
    subparsers.add_parser("process-timeouts", help="Process timed-out requests")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    workflow = ApprovalWorkflow()

    if args.command == "request":
        request = workflow.request_approval(
            action=args.action,
            description=args.description,
            context={},
            agent_id=args.agent,
            risk_level=args.risk,
            auto_policy=args.policy,
        )
        print(f"Approval requested: {request.request_id}")
        print(f"  Action: {request.action}")
        print(f"  Risk: {request.risk_level.value}")
        print(f"  Timeout: {request.timeout_at.isoformat()}")
        print(f"  Policy: {request.auto_policy.value}")

    elif args.command == "approve":
        if workflow.approve(args.request_id, notes=args.notes):
            print(f"Approved: {args.request_id}")
        else:
            print(f"Failed to approve: {args.request_id}")

    elif args.command == "deny":
        if workflow.deny(args.request_id, notes=args.notes):
            print(f"Denied: {args.request_id}")
        else:
            print(f"Failed to deny: {args.request_id}")

    elif args.command == "check":
        request = workflow.check_approval(args.request_id)
        if request:
            print(json.dumps(request.to_dict(), indent=2))
        else:
            print(f"Request not found: {args.request_id}")

    elif args.command == "pending":
        pending = workflow.get_pending_approvals()
        if pending:
            for req in pending:
                print(f"[{req.risk_level.value.upper()}] {req.request_id}")
                print(f"  Action: {req.action}")
                print(f"  Timeout: {req.timeout_at.isoformat()}")
                print(f"  Policy: {req.auto_policy.value}")
                print()
        else:
            print("No pending approvals")

    elif args.command == "debt":
        debt = workflow.get_pending_debt()
        if debt:
            print(f"Approval debt ({len(debt)} items):")
            for entry in debt:
                print(f"  [{entry.original_risk_level.value}] {entry.request_id}")
                print(f"    Action: {entry.action}")
                print(f"    Auto-approved: {entry.auto_approved_at.isoformat()}")
                print()
        else:
            print("No pending debt (all reviewed)")

    elif args.command == "stats":
        stats = workflow.get_stats()
        print(json.dumps(stats, indent=2))

    elif args.command == "process-timeouts":
        processed = workflow.process_all_timeouts()
        if processed:
            print(f"Processed {len(processed)} timed-out requests:")
            for req in processed:
                print(f"  {req.request_id}: {req.status.value}")
        else:
            print("No timeouts to process")


if __name__ == "__main__":
    main()
