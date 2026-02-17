#!/usr/bin/env python3
"""
Control Tower Escalation Engine - WORK/TICKET ESCALATION

This module handles WORK ITEM and TICKET escalation when thresholds are breached.
It is responsible for detecting when tickets need intervention and deciding what
action to take (spawn helper, reassign, abort, etc.).

NOT FOR HUMAN NOTIFICATION:
    Human notification (Slack alerts, approval requests, etc.) is handled by
    postal/escalation.py. This module focuses on work routing decisions.
    When this module triggers ESCALATE_HUMAN, it creates a request file that
    Postal picks up for delivery.

WHEN TICKETS GET ESCALATED:
    - Time exceeded: Ticket running longer than threshold (default 10 min)
    - Cost exceeded: Ticket cost exceeds budget (default $0.50)
    - Turns exceeded: Too many LLM turns (default 20)
    - Retries exceeded: Too many failed attempts (default 3)
    - Blocked too long: Ticket stuck in blocked state
    - Deadlock: Circular dependency detected
    - Stale worker: Worker heartbeat missing
    - Pass timeout: Inter-building pass request timed out

KEY CLASSES:
    - EscalationEngine: Main class that checks tickets and executes actions
    - EscalationType: Enum of violation types (TIME_EXCEEDED, COST_EXCEEDED, etc.)
    - EscalationAction: Enum of responses (NOTIFY, SPAWN_HELPER, REASSIGN,
                        ESCALATE_HUMAN, ABORT, RETRY)
    - EscalationRule: Defines trigger -> action mappings with thresholds
    - Escalation: A triggered escalation event record

DATA FLOW:
    Factory/Radar detects issue -> check_ticket() or check_factory_tickets()
    -> Matches against EscalationRules -> Creates Escalation event
    -> execute_action() writes request files -> Orchestrator/Postal picks up

Usage:
    python escalation.py check --ticket-id abc123
    python escalation.py rules                    # Show escalation rules
    python escalation.py history                  # Show recent escalations
    python escalation.py simulate --ticket-id abc123 --violation TIME_EXCEEDED
"""

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Optional

# Configuration
FACTORY_ROOT = Path.home() / ".autonomous" / "factory"  # Keep for monitoring Factory tickets
CONTROLTOWER_ROOT = Path.home() / ".autonomous" / "paradise-city" / "controltower"
CONFIG_DIR = Path(__file__).parent / "config"
ESCALATION_LOG = CONTROLTOWER_ROOT / "escalation.jsonl"


class EscalationType(Enum):
    TIME_EXCEEDED = "time_exceeded"
    COST_EXCEEDED = "cost_exceeded"
    TURNS_EXCEEDED = "turns_exceeded"
    BLOCKED_TOO_LONG = "blocked_too_long"
    RETRIES_EXCEEDED = "retries_exceeded"
    DEADLOCK = "deadlock"
    STALE_WORKER = "stale_worker"
    PASS_TIMEOUT = "pass_timeout"
    PRIORITY_ESCALATION = "priority_escalation"


class EscalationAction(Enum):
    NOTIFY = "notify"  # Log + alert
    SPAWN_HELPER = "spawn_helper"  # Add another worker
    REASSIGN = "reassign"  # Move to different station
    ESCALATE_HUMAN = "escalate_human"  # Require human review
    ABORT = "abort"  # Kill the ticket
    # Legacy aliases for backward compatibility
    ALERT = "alert"  # Alias for NOTIFY
    EXPEDITE = "expedite"  # Alias for REASSIGN
    HUMAN = "human"  # Alias for ESCALATE_HUMAN
    RETRY = "retry"  # Attempt retry with different approach


@dataclass
class EscalationRule:
    """A rule defining when and how to escalate."""

    trigger: str  # Trigger name (e.g., "time_exceeded")
    threshold: float  # When to trigger
    action: EscalationAction
    params: dict = field(default_factory=dict)  # Action-specific params
    priority_bump: int = 0  # How much to bump priority (0 = no change)
    notify_stations: list[str] = field(default_factory=list)
    cooldown_minutes: int = 5  # Don't re-escalate within this window

    # Backward compat property
    @property
    def escalation_type(self) -> EscalationType:
        """Map trigger name to EscalationType for backward compatibility."""
        mapping = {
            "time_exceeded": EscalationType.TIME_EXCEEDED,
            "time_warning": EscalationType.TIME_EXCEEDED,
            "cost_exceeded": EscalationType.COST_EXCEEDED,
            "cost_warning": EscalationType.COST_EXCEEDED,
            "turns_exceeded": EscalationType.TURNS_EXCEEDED,
            "turns_warning": EscalationType.TURNS_EXCEEDED,
            "retries_exceeded": EscalationType.RETRIES_EXCEEDED,
            "blocked_too_long": EscalationType.BLOCKED_TOO_LONG,
        }
        return mapping.get(self.trigger, EscalationType.TIME_EXCEEDED)

    @property
    def condition(self) -> str:
        """Generate human-readable condition."""
        return f"{self.trigger} >= {self.threshold}"


@dataclass
class Escalation:
    """A triggered escalation event."""

    escalation_id: str
    escalation_type: EscalationType
    action: EscalationAction
    ticket_id: str
    station: Optional[str]
    violation_details: str
    created_at: datetime = field(default_factory=datetime.now)
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "escalation_id": self.escalation_id,
            "type": self.escalation_type.value,
            "action": self.action.value,
            "ticket_id": self.ticket_id,
            "station": self.station,
            "violation_details": self.violation_details,
            "created_at": self.created_at.isoformat(),
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "resolved_by": self.resolved_by,
        }


ESCALATIONS_DIR = CONTROLTOWER_ROOT / "escalations"


class EscalationEngine:
    """Evaluates tickets against escalation rules and triggers appropriate actions."""

    def __init__(self):
        self.rules = self._load_rules()
        self.config = self._load_config()
        self.recent_escalations: dict[str, datetime] = {}  # ticket_id -> last escalation time
        self._ensure_dirs()

    def _ensure_dirs(self):
        """Ensure required directories exist."""
        ESCALATION_LOG.parent.mkdir(parents=True, exist_ok=True)
        ESCALATIONS_DIR.mkdir(parents=True, exist_ok=True)
        (ESCALATIONS_DIR / "human_review").mkdir(exist_ok=True)
        (ESCALATIONS_DIR / "helper_requests").mkdir(exist_ok=True)
        (ESCALATIONS_DIR / "reassign_requests").mkdir(exist_ok=True)
        (ESCALATIONS_DIR / "abort_requests").mkdir(exist_ok=True)

    def _load_config(self) -> dict:
        """Load escalation configuration."""
        path = CONFIG_DIR / "escalation.json"
        if path.exists():
            data = json.loads(path.read_text())
            return {
                "defaults": data.get("defaults", {}),
                "action_configs": data.get("action_configs", {}),
            }
        return {"defaults": {}, "action_configs": {}}

    def _load_rules(self) -> list[EscalationRule]:
        """Load escalation rules from config/escalation.json."""
        rules = []

        # Try new escalation.json format first
        escalation_path = CONFIG_DIR / "escalation.json"
        if escalation_path.exists():
            data = json.loads(escalation_path.read_text())
            for rule_data in data.get("rules", []):
                try:
                    action = EscalationAction(rule_data["action"])
                except ValueError:
                    # Try uppercase for legacy format
                    action = EscalationAction[rule_data["action"].upper()]
                rules.append(
                    EscalationRule(
                        trigger=rule_data["trigger"],
                        threshold=rule_data["threshold"],
                        action=action,
                        params=rule_data.get("params", {}),
                        notify_stations=["dispatcher"],
                    )
                )

        # Fall back to thresholds.json if no escalation.json
        if not rules:
            thresholds_path = CONFIG_DIR / "thresholds.json"
            if thresholds_path.exists():
                config = json.loads(thresholds_path.read_text())
                escalation_config = config.get("escalation", {})

                rules = [
                    EscalationRule(
                        trigger="time_warning",
                        threshold=config.get("time", {}).get("ticket_alert_minutes", 5),
                        action=EscalationAction.NOTIFY,
                        params={"level": "warn"},
                    ),
                    EscalationRule(
                        trigger="time_exceeded",
                        threshold=config.get("time", {}).get("ticket_max_minutes", 10),
                        action=EscalationAction.SPAWN_HELPER,
                        params={"helper_type": "worker"},
                    ),
                    EscalationRule(
                        trigger="cost_warning",
                        threshold=config.get("cost", {}).get("ticket_alert_dollars", 0.25),
                        action=EscalationAction.NOTIFY,
                        params={"level": "warn"},
                    ),
                    EscalationRule(
                        trigger="cost_exceeded",
                        threshold=config.get("cost", {}).get("ticket_max_dollars", 0.50),
                        action=EscalationAction.ESCALATE_HUMAN,
                        params={"reason": "cost_overrun"},
                    ),
                    EscalationRule(
                        trigger="turns_warning",
                        threshold=config.get("turns", {}).get("worker_alert", 15),
                        action=EscalationAction.NOTIFY,
                        params={"level": "warn"},
                    ),
                    EscalationRule(
                        trigger="turns_exceeded",
                        threshold=config.get("turns", {}).get("worker_max", 20),
                        action=EscalationAction.REASSIGN,
                        params={"prefer_station": "dispatcher"},
                    ),
                    EscalationRule(
                        trigger="retries_exceeded",
                        threshold=config.get("retries", {}).get("worker_max", 3),
                        action=EscalationAction.ABORT,
                        params={"notify_human": True},
                    ),
                    EscalationRule(
                        trigger="blocked_too_long",
                        threshold=escalation_config.get("blocked_to_dispatcher_minutes", 5),
                        action=EscalationAction.ESCALATE_HUMAN,
                        params={"reason": "stalled"},
                    ),
                ]

        # Default rules if no config at all
        if not rules:
            rules = [
                EscalationRule(trigger="time_warning", threshold=5, action=EscalationAction.NOTIFY),
                EscalationRule(
                    trigger="time_exceeded", threshold=10, action=EscalationAction.SPAWN_HELPER
                ),
                EscalationRule(
                    trigger="cost_warning", threshold=0.25, action=EscalationAction.NOTIFY
                ),
                EscalationRule(
                    trigger="cost_exceeded", threshold=0.50, action=EscalationAction.ESCALATE_HUMAN
                ),
                EscalationRule(
                    trigger="turns_warning", threshold=15, action=EscalationAction.NOTIFY
                ),
                EscalationRule(
                    trigger="turns_exceeded", threshold=20, action=EscalationAction.REASSIGN
                ),
                EscalationRule(
                    trigger="retries_exceeded", threshold=3, action=EscalationAction.ABORT
                ),
                EscalationRule(
                    trigger="blocked_too_long", threshold=5, action=EscalationAction.ESCALATE_HUMAN
                ),
            ]

        return rules

    def _get_rule(self, escalation_type: EscalationType) -> Optional[EscalationRule]:
        """Get the rule for a specific escalation type."""
        for rule in self.rules:
            if rule.escalation_type == escalation_type:
                return rule
        return None

    def _get_rule_by_trigger(self, trigger: str) -> Optional[EscalationRule]:
        """Get the rule for a specific trigger name."""
        for rule in self.rules:
            if rule.trigger == trigger:
                return rule
        return None

    def _get_exceeded_threshold(self, metric_type: str) -> float:
        """Get the 'exceeded' threshold for a metric to differentiate from warning."""
        for rule in self.rules:
            if rule.trigger == f"{metric_type}_exceeded":
                return rule.threshold
        return {"time": 10, "cost": 0.50, "turns": 20}.get(metric_type, float("inf"))

    def _should_escalate(self, ticket_id: str, rule: EscalationRule) -> bool:
        """Check if we're within cooldown period for this ticket."""
        key = f"{ticket_id}:{rule.escalation_type.value}"
        last_escalation = self.recent_escalations.get(key)

        if last_escalation:
            cooldown = timedelta(minutes=rule.cooldown_minutes)
            if datetime.now() - last_escalation < cooldown:
                return False

        return True

    def _record_escalation(self, escalation: Escalation) -> None:
        """Record an escalation to the log."""
        key = f"{escalation.ticket_id}:{escalation.escalation_type.value}"
        self.recent_escalations[key] = datetime.now()

        with open(ESCALATION_LOG, "a") as f:
            f.write(json.dumps(escalation.to_dict()) + "\n")

    def execute_action(self, ticket: dict, action: EscalationAction, params: dict) -> Escalation:
        """Execute an escalation action and record the event."""
        import hashlib

        ticket_id = ticket.get("id", "unknown")
        event_id = hashlib.sha256(
            f"{ticket_id}{action.value}{datetime.now().isoformat()}".encode()
        ).hexdigest()[:12]

        escalation = Escalation(
            escalation_id=f"ESC-{event_id}",
            escalation_type=EscalationType.TIME_EXCEEDED,  # Will be overridden by trigger
            action=action,
            ticket_id=ticket_id,
            station=ticket.get("station"),
            violation_details=params.get("message", f"Manual {action.value}"),
        )

        try:
            if action in (EscalationAction.NOTIFY, EscalationAction.ALERT):
                self._execute_notify(ticket, params, escalation)
            elif action == EscalationAction.SPAWN_HELPER:
                self._execute_spawn_helper(ticket, params, escalation)
            elif action in (EscalationAction.REASSIGN, EscalationAction.EXPEDITE):
                self._execute_reassign(ticket, params, escalation)
            elif action in (EscalationAction.ESCALATE_HUMAN, EscalationAction.HUMAN):
                self._execute_escalate_human(ticket, params, escalation)
            elif action == EscalationAction.ABORT:
                self._execute_abort(ticket, params, escalation)
        except Exception as e:
            escalation.violation_details = f"Action failed: {e}"

        self._record_escalation(escalation)
        return escalation

    def _execute_notify(self, ticket: dict, params: dict, escalation: Escalation) -> None:
        """Log a notification about the threshold violation."""
        level = params.get("level", "warn")
        channel = params.get("channel", "orchestrator")
        message = params.get("message", f"Threshold violation for ticket {ticket.get('id')}")

        log_path = ESCALATIONS_DIR / "notifications.log"
        with open(log_path, "a") as f:
            f.write(f"[{datetime.now().isoformat()}] [{level.upper()}] [{channel}] {message}\n")

        escalation.violation_details = f"Notified: {message}"

    def _execute_spawn_helper(self, ticket: dict, params: dict, escalation: Escalation) -> None:
        """Create a helper request file for the orchestrator to pick up."""
        action_config = self.config.get("action_configs", {}).get("spawn_helper", {})
        max_helpers = action_config.get("max_helpers_per_ticket", 2)

        helper_count = self._count_helpers(ticket.get("id", ""))
        if helper_count >= max_helpers:
            escalation.violation_details = f"Max helpers ({max_helpers}) already spawned"
            return

        helper_request = {
            "ticket_id": ticket.get("id"),
            "helper_type": params.get("helper_type", "worker"),
            "inherit_context": params.get("inherit_context", True),
            "requested_at": datetime.now().isoformat(),
            "timeout_minutes": action_config.get("helper_timeout_minutes", 5),
            "escalation_id": escalation.escalation_id,
        }

        request_path = ESCALATIONS_DIR / "helper_requests" / f"{escalation.escalation_id}.json"
        request_path.write_text(json.dumps(helper_request, indent=2))
        escalation.violation_details = f"Helper request created: {request_path.name}"

    def _execute_reassign(self, ticket: dict, params: dict, escalation: Escalation) -> None:
        """Create a reassignment request for the orchestrator."""
        action_config = self.config.get("action_configs", {}).get("reassign", {})

        reassign_request = {
            "ticket_id": ticket.get("id"),
            "current_station": ticket.get("station"),
            "target_station": params.get(
                "prefer_station", action_config.get("fallback_station", "dispatcher")
            ),
            "reason": params.get("reason", "threshold_violation"),
            "preserve_progress": action_config.get("preserve_progress", True),
            "requested_at": datetime.now().isoformat(),
            "escalation_id": escalation.escalation_id,
        }

        request_path = ESCALATIONS_DIR / "reassign_requests" / f"{escalation.escalation_id}.json"
        request_path.write_text(json.dumps(reassign_request, indent=2))
        escalation.violation_details = f"Reassign: {reassign_request['current_station']} -> {reassign_request['target_station']}"

    def _execute_escalate_human(self, ticket: dict, params: dict, escalation: Escalation) -> None:
        """Create a human review request and notify via Slack."""
        action_config = self.config.get("action_configs", {}).get("escalate_human", {})

        review_request = {
            "ticket_id": ticket.get("id"),
            "ticket_description": ticket.get("description", ""),
            "reason": params.get("reason", "threshold_violation"),
            "severity": params.get("severity", "medium"),
            "station": ticket.get("station"),
            "metrics": {
                "turns": ticket.get("turns", 0),
                "cost": ticket.get("cost", 0.0),
                "retries": ticket.get("retries", 0),
            },
            "auto_pause_ticket": action_config.get("auto_pause_ticket", True),
            "requested_at": datetime.now().isoformat(),
            "escalation_id": escalation.escalation_id,
        }

        request_path = ESCALATIONS_DIR / "human_review" / f"{escalation.escalation_id}.json"
        request_path.write_text(json.dumps(review_request, indent=2))

        # Send Slack approval request and track for response
        slack_ts = self._send_slack_approval(review_request, escalation)
        if slack_ts:
            review_request["slack_ts"] = slack_ts
            request_path.write_text(json.dumps(review_request, indent=2))

        escalation.violation_details = (
            f"Human review requested (severity: {review_request['severity']})"
        )

    def _send_slack_approval(self, review_request: dict, escalation: Escalation) -> Optional[str]:
        """Send approval request to Slack and track for response."""
        try:
            from postal.slack_channel import SlackChannel

            from postal.approval_watcher import get_watcher

            slack = SlackChannel()
            if not slack.enabled:
                return None

            # Map severity to urgency
            urgency_map = {"low": "low", "medium": "normal", "high": "high", "critical": "urgent"}
            urgency = urgency_map.get(review_request.get("severity", "medium"), "normal")

            # Build description
            reason = review_request.get("reason", "threshold_violation")
            ticket_id = review_request.get("ticket_id", "unknown")
            description = review_request.get("ticket_description", "No description")

            metrics = review_request.get("metrics", {})
            context = {
                "Ticket": ticket_id,
                "Station": review_request.get("station", "unknown"),
                "Turns": metrics.get("turns", 0),
                "Cost": f"${metrics.get('cost', 0):.2f}",
                "Retries": metrics.get("retries", 0),
            }

            # Send approval request
            ts = slack.send_approval_request(
                channel="#paradise-city",
                title=f"Human Review: {reason}",
                description=f"*{ticket_id}*: {description[:200]}",
                escalation_id=escalation.escalation_id,
                urgency=urgency,
                context=context,
                timeout_at=datetime.now() + timedelta(hours=1),
            )

            if ts:
                # Track for reaction-based response
                watcher = get_watcher()
                watcher.track_approval(
                    message_ts=ts,
                    channel="#paradise-city",
                    escalation_id=escalation.escalation_id,
                    timeout_minutes=60,
                    context=review_request,
                )

            return ts

        except Exception as e:
            # Don't fail escalation if Slack fails
            import logging

            logging.getLogger("controltower.escalation").warning(f"Slack notification failed: {e}")
            return None

    def _execute_abort(self, ticket: dict, params: dict, escalation: Escalation) -> None:
        """Create an abort request for the orchestrator."""
        action_config = self.config.get("action_configs", {}).get("abort", {})

        abort_request = {
            "ticket_id": ticket.get("id"),
            "reason": params.get("reason", "threshold_violation"),
            "preserve_artifacts": params.get(
                "preserve_artifacts", action_config.get("archive_artifacts", True)
            ),
            "notify_human": params.get("notify_human", True),
            "create_postmortem": action_config.get("create_postmortem", True),
            "requested_at": datetime.now().isoformat(),
            "escalation_id": escalation.escalation_id,
        }

        request_path = ESCALATIONS_DIR / "abort_requests" / f"{escalation.escalation_id}.json"
        request_path.write_text(json.dumps(abort_request, indent=2))
        escalation.violation_details = f"Abort requested for ticket {ticket.get('id')}"

    def _count_helpers(self, ticket_id: str) -> int:
        """Count how many helpers have been spawned for a ticket."""
        helper_dir = ESCALATIONS_DIR / "helper_requests"
        if not helper_dir.exists():
            return 0
        count = 0
        for path in helper_dir.glob("*.json"):
            try:
                data = json.loads(path.read_text())
                if data.get("ticket_id") == ticket_id:
                    count += 1
            except (json.JSONDecodeError, KeyError):
                continue
        return count

    def history(self, limit: int = 20) -> list[dict]:
        """Return recent escalation events."""
        if not ESCALATION_LOG.exists():
            return []

        events = []
        for line in ESCALATION_LOG.read_text().strip().split("\n"):
            if line:
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

        return events[-limit:]

    def check_approvals(self) -> list[dict]:
        """
        Check for human approval responses via Slack reactions.

        Returns:
            List of resolved approvals with decision and escalation_id
        """
        try:
            from postal.approval_watcher import get_watcher

            watcher = get_watcher()
            responses = watcher.check_pending()

            results = []
            for resp in responses:
                # Load the original review request
                request_path = ESCALATIONS_DIR / "human_review" / f"{resp.escalation_id}.json"

                result = {
                    "escalation_id": resp.escalation_id,
                    "decision": resp.decision.value,
                    "responder": resp.responder,
                    "comment": resp.comment,
                    "resolved_at": resp.resolved_at.isoformat(),
                }

                if request_path.exists():
                    review_request = json.loads(request_path.read_text())
                    result["ticket_id"] = review_request.get("ticket_id")

                    # Update the request with the decision
                    review_request["decision"] = resp.decision.value
                    review_request["decided_by"] = resp.responder
                    review_request["decided_at"] = resp.resolved_at.isoformat()
                    if resp.comment:
                        review_request["comment"] = resp.comment

                    # Move to resolved directory
                    resolved_dir = ESCALATIONS_DIR / "human_review" / "resolved"
                    resolved_dir.mkdir(exist_ok=True)
                    resolved_path = resolved_dir / f"{resp.escalation_id}.json"
                    resolved_path.write_text(json.dumps(review_request, indent=2))
                    request_path.unlink()

                results.append(result)

            return results

        except Exception as e:
            import logging

            logging.getLogger("controltower.escalation").error(f"Failed to check approvals: {e}")
            return []

    def check_ticket(self, ticket_data: dict) -> list[Escalation]:
        """
        Check a ticket for escalation conditions.

        Args:
            ticket_data: Dict with ticket info (id, status, started_at, blocked_at,
                        turns, cost, retries, station)

        Returns:
            List of triggered escalations
        """
        escalations = []
        ticket_id = ticket_data.get("id", "unknown")
        station = ticket_data.get("station")
        now = datetime.now()

        # Time check
        if ticket_data.get("started_at"):
            started = datetime.fromisoformat(ticket_data["started_at"])
            elapsed_min = (now - started).total_seconds() / 60

            thresholds_path = CONFIG_DIR / "thresholds.json"
            time_max = 10
            if thresholds_path.exists():
                config = json.loads(thresholds_path.read_text())
                time_max = config.get("time", {}).get("ticket_max_minutes", 10)

            if elapsed_min > time_max:
                rule = self._get_rule(EscalationType.TIME_EXCEEDED)
                if rule and self._should_escalate(ticket_id, rule):
                    esc = Escalation(
                        escalation_id=f"ESC-{datetime.now().strftime('%Y%m%d%H%M%S')}-{ticket_id[:8]}",
                        escalation_type=EscalationType.TIME_EXCEEDED,
                        action=rule.action,
                        ticket_id=ticket_id,
                        station=station,
                        violation_details=f"Elapsed {elapsed_min:.1f} min > {time_max} min limit",
                    )
                    escalations.append(esc)
                    self._record_escalation(esc)

        # Blocked check
        if ticket_data.get("blocked_at"):
            blocked = datetime.fromisoformat(ticket_data["blocked_at"])
            blocked_min = (now - blocked).total_seconds() / 60

            thresholds_path = CONFIG_DIR / "thresholds.json"
            blocked_max = 3
            if thresholds_path.exists():
                config = json.loads(thresholds_path.read_text())
                blocked_max = config.get("escalation", {}).get("blocked_to_dispatcher_minutes", 3)

            if blocked_min > blocked_max:
                rule = self._get_rule(EscalationType.BLOCKED_TOO_LONG)
                if rule and self._should_escalate(ticket_id, rule):
                    esc = Escalation(
                        escalation_id=f"ESC-{datetime.now().strftime('%Y%m%d%H%M%S')}-{ticket_id[:8]}",
                        escalation_type=EscalationType.BLOCKED_TOO_LONG,
                        action=rule.action,
                        ticket_id=ticket_id,
                        station=station,
                        violation_details=f"Blocked {blocked_min:.1f} min > {blocked_max} min limit",
                    )
                    escalations.append(esc)
                    self._record_escalation(esc)

        # Cost check
        cost = ticket_data.get("cost", 0)
        thresholds_path = CONFIG_DIR / "thresholds.json"
        cost_max = 0.50
        if thresholds_path.exists():
            config = json.loads(thresholds_path.read_text())
            cost_max = config.get("cost", {}).get("ticket_max_dollars", 0.50)

        if cost > cost_max:
            rule = self._get_rule(EscalationType.COST_EXCEEDED)
            if rule and self._should_escalate(ticket_id, rule):
                esc = Escalation(
                    escalation_id=f"ESC-{datetime.now().strftime('%Y%m%d%H%M%S')}-{ticket_id[:8]}",
                    escalation_type=EscalationType.COST_EXCEEDED,
                    action=rule.action,
                    ticket_id=ticket_id,
                    station=station,
                    violation_details=f"Cost ${cost:.2f} > ${cost_max:.2f} limit",
                )
                escalations.append(esc)
                self._record_escalation(esc)

        # Turns check
        turns = ticket_data.get("turns", 0)
        thresholds_path = CONFIG_DIR / "thresholds.json"
        turns_max = 20
        if thresholds_path.exists():
            config = json.loads(thresholds_path.read_text())
            turns_max = config.get("turns", {}).get("worker_max", 20)

        if turns > turns_max:
            rule = self._get_rule(EscalationType.TURNS_EXCEEDED)
            if rule and self._should_escalate(ticket_id, rule):
                esc = Escalation(
                    escalation_id=f"ESC-{datetime.now().strftime('%Y%m%d%H%M%S')}-{ticket_id[:8]}",
                    escalation_type=EscalationType.TURNS_EXCEEDED,
                    action=rule.action,
                    ticket_id=ticket_id,
                    station=station,
                    violation_details=f"Turns {turns} > {turns_max} limit",
                )
                escalations.append(esc)
                self._record_escalation(esc)

        # Retries check
        retries = ticket_data.get("retries", 0)
        thresholds_path = CONFIG_DIR / "thresholds.json"
        retries_max = 3
        if thresholds_path.exists():
            config = json.loads(thresholds_path.read_text())
            retries_max = config.get("retries", {}).get("worker_max", 3)

        if retries > retries_max:
            rule = self._get_rule(EscalationType.RETRIES_EXCEEDED)
            if rule and self._should_escalate(ticket_id, rule):
                esc = Escalation(
                    escalation_id=f"ESC-{datetime.now().strftime('%Y%m%d%H%M%S')}-{ticket_id[:8]}",
                    escalation_type=EscalationType.RETRIES_EXCEEDED,
                    action=rule.action,
                    ticket_id=ticket_id,
                    station=station,
                    violation_details=f"Retries {retries} > {retries_max} limit",
                )
                escalations.append(esc)
                self._record_escalation(esc)

        return escalations

    def check_deadlock(self, cycle: tuple[str, str]) -> Escalation:
        """Create an escalation for a detected deadlock."""
        rule = self._get_rule(EscalationType.DEADLOCK)
        ticket_id = cycle[0]

        esc = Escalation(
            escalation_id=f"ESC-{datetime.now().strftime('%Y%m%d%H%M%S')}-deadlock",
            escalation_type=EscalationType.DEADLOCK,
            action=rule.action if rule else EscalationAction.HUMAN,
            ticket_id=ticket_id,
            station=None,
            violation_details=f"Circular dependency: {cycle[0]} <-> {cycle[1]}",
        )
        self._record_escalation(esc)
        return esc

    def check_stale_worker(
        self, worker_id: str, ticket_id: Optional[str], stale_seconds: float
    ) -> Escalation:
        """Create an escalation for a stale worker."""
        rule = self._get_rule(EscalationType.STALE_WORKER)

        esc = Escalation(
            escalation_id=f"ESC-{datetime.now().strftime('%Y%m%d%H%M%S')}-{worker_id[:8]}",
            escalation_type=EscalationType.STALE_WORKER,
            action=rule.action if rule else EscalationAction.ABORT,
            ticket_id=ticket_id or "unknown",
            station=None,
            violation_details=f"Worker {worker_id} stale for {stale_seconds:.0f}s",
        )
        self._record_escalation(esc)
        return esc

    def check_pass_timeout(self, pass_id: str, requesting_station: str, what: str) -> Escalation:
        """Create an escalation for a timed-out pass."""
        rule = self._get_rule(EscalationType.PASS_TIMEOUT)

        esc = Escalation(
            escalation_id=f"ESC-{datetime.now().strftime('%Y%m%d%H%M%S')}-{pass_id}",
            escalation_type=EscalationType.PASS_TIMEOUT,
            action=rule.action if rule else EscalationAction.EXPEDITE,
            ticket_id=pass_id,
            station=requesting_station,
            violation_details=f"Pass {pass_id} for '{what}' from {requesting_station} timed out",
        )
        self._record_escalation(esc)
        return esc

    def get_recent_escalations(self, hours: int = 24) -> list[dict]:
        """Get recent escalations from the log."""
        escalations = []
        cutoff = datetime.now() - timedelta(hours=hours)

        if ESCALATION_LOG.exists():
            for line in ESCALATION_LOG.read_text().strip().split("\n"):
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    created = datetime.fromisoformat(data["created_at"])
                    if created > cutoff:
                        escalations.append(data)
                except (json.JSONDecodeError, KeyError):
                    continue

        return escalations

    def escalate_to_system(self, issue: dict) -> Escalation:
        """
        Escalate an issue to the system level (Control Tower operator).

        This is used when Factory or other buildings need to escalate
        issues that require system-level intervention.

        Args:
            issue: Dict with issue details:
                - ticket_id: The ticket ID (if applicable)
                - source: Source building (e.g., "factory", "testtrack")
                - issue_type: Type of issue (e.g., "threshold_violation", "deadlock")
                - severity: "low", "medium", "high", "critical"
                - description: Human-readable description
                - context: Additional context dict

        Returns:
            Escalation object representing the system escalation
        """
        ticket_id = issue.get("ticket_id", "system")
        source = issue.get("source", "unknown")
        issue_type = issue.get("issue_type", "unknown")
        severity = issue.get("severity", "medium")
        description = issue.get("description", "System escalation required")

        # Map issue type to escalation type
        type_mapping = {
            "threshold_violation": EscalationType.TIME_EXCEEDED,
            "deadlock": EscalationType.DEADLOCK,
            "stale_worker": EscalationType.STALE_WORKER,
            "blocked": EscalationType.BLOCKED_TOO_LONG,
            "cost_overrun": EscalationType.COST_EXCEEDED,
        }
        escalation_type = type_mapping.get(issue_type, EscalationType.PRIORITY_ESCALATION)

        # Create escalation
        esc = Escalation(
            escalation_id=f"ESC-{datetime.now().strftime('%Y%m%d%H%M%S')}-{source}",
            escalation_type=escalation_type,
            action=EscalationAction.ESCALATE_HUMAN,
            ticket_id=ticket_id,
            station=source,
            violation_details=f"[{severity.upper()}] {description}",
        )

        # Create system escalation file
        system_escalation = {
            "escalation_id": esc.escalation_id,
            "ticket_id": ticket_id,
            "source": source,
            "issue_type": issue_type,
            "severity": severity,
            "description": description,
            "context": issue.get("context", {}),
            "escalated_at": datetime.now().isoformat(),
            "status": "pending",
        }

        system_dir = ESCALATIONS_DIR / "system"
        system_dir.mkdir(parents=True, exist_ok=True)
        system_path = system_dir / f"{esc.escalation_id}.json"
        system_path.write_text(json.dumps(system_escalation, indent=2))

        # Record escalation
        self._record_escalation(esc)

        return esc

    def handle_factory_escalation(self, ticket_data: dict, violation_type: str) -> Escalation:
        """
        Handle an escalation request from Factory.

        This method is called when Factory detects a threshold violation
        and needs Control Tower to make a decision.

        Args:
            ticket_data: Ticket information from Factory
            violation_type: Type of violation (e.g., "time_exceeded", "cost_exceeded")

        Returns:
            Escalation with recommended action
        """
        # Check the ticket against our rules
        escalations = self.check_ticket(ticket_data)

        # If we found matching escalations, return the first one
        if escalations:
            return escalations[0]

        # Otherwise, create a generic escalation
        return self.escalate_to_system(
            {
                "ticket_id": ticket_data.get("id", "unknown"),
                "source": "factory",
                "issue_type": violation_type,
                "severity": "medium",
                "description": f"Factory reported {violation_type}",
                "context": ticket_data,
            }
        )

    def check_factory_tickets(self) -> list[Escalation]:
        """
        Check all active Factory tickets for escalation conditions.

        This allows Control Tower to proactively monitor Factory
        and detect issues before Factory reports them.

        Returns:
            List of escalations found across all Factory tickets
        """

        escalations = []
        tickets_dir = FACTORY_ROOT / "tickets"

        if not tickets_dir.exists():
            return escalations

        # Check tickets in active and blocked states
        for subdir in ["active", "blocked"]:
            ticket_subdir = tickets_dir / subdir
            if not ticket_subdir.exists():
                continue

            for ticket_path in ticket_subdir.glob("*.json"):
                try:
                    ticket_data = json.loads(ticket_path.read_text())
                    ticket_escalations = self.check_ticket(ticket_data)
                    escalations.extend(ticket_escalations)
                except (json.JSONDecodeError, KeyError) as e:
                    # Log error but continue checking other tickets
                    print(f"Warning: Could not check ticket {ticket_path.name}: {e}")
                    continue

        return escalations

    def get_rules_summary(self) -> list[dict]:
        """Get a summary of all escalation rules."""
        return [
            {
                "trigger": rule.trigger,
                "threshold": rule.threshold,
                "type": rule.escalation_type.value,
                "condition": rule.condition,
                "action": rule.action.value,
                "params": rule.params,
                "priority_bump": rule.priority_bump,
                "notify": rule.notify_stations,
                "cooldown_minutes": rule.cooldown_minutes,
            }
            for rule in self.rules
        ]


# CLI
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Factory Escalation Engine")
    subparsers = parser.add_subparsers(dest="command")

    # check command
    check_parser = subparsers.add_parser("check", help="Check a ticket for escalations")
    check_parser.add_argument("--ticket", "-t", required=True, help="Ticket ID")
    check_parser.add_argument(
        "--execute", "-x", action="store_true", help="Execute escalation actions"
    )

    # rules command
    subparsers.add_parser("rules", help="Show escalation rules")

    # history command
    history_parser = subparsers.add_parser("history", help="Show escalation history")
    history_parser.add_argument(
        "--limit", "-l", type=int, default=20, help="Number of events to show"
    )
    history_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # test command
    test_parser = subparsers.add_parser("test", help="Test an escalation trigger")
    test_parser.add_argument("--trigger", "-g", required=True, help="Trigger type to test")
    test_parser.add_argument("--ticket-id", "-t", default="TEST-001", help="Fake ticket ID")

    # simulate command (legacy, alias for test)
    sim_parser = subparsers.add_parser("simulate", help="Simulate an escalation (legacy)")
    sim_parser.add_argument("--ticket-id", "-t", required=True, help="Ticket ID")
    sim_parser.add_argument(
        "--violation",
        "-v",
        required=True,
        choices=[e.value for e in EscalationType],
        help="Violation type",
    )

    args = parser.parse_args()
    engine = EscalationEngine()

    if args.command == "check":
        # Load ticket from file
        try:
            from factory.orchestrator import TICKETS_DIR
        except ImportError:
            from orchestrator import TICKETS_DIR

        ticket_path = None
        for subdir in ["pending", "active", "blocked"]:
            path = TICKETS_DIR / subdir / f"{args.ticket}.json"
            if path.exists():
                ticket_path = path
                break

        if ticket_path:
            ticket_data = json.loads(ticket_path.read_text())
            escalations = engine.check_ticket(ticket_data)

            if escalations:
                print(f"Found {len(escalations)} escalation(s) for ticket {args.ticket}:")
                for esc in escalations:
                    print(f"  - {esc.violation_details}")
                    print(f"    Action: {esc.action.value}")

                if args.execute:
                    print("\nExecuting escalation actions...")
                    for esc in escalations:
                        rule = engine._get_rule(esc.escalation_type)
                        if rule:
                            result = engine.execute_action(ticket_data, rule.action, rule.params)
                            print(f"  [{result.action.value}] {result.violation_details}")
            else:
                print(f"No escalation triggers for ticket {args.ticket}")
        else:
            print(f"Ticket {args.ticket} not found")

    elif args.command == "rules":
        rules = engine.get_rules_summary()
        print(f"Escalation Rules ({len(rules)}):")
        print("-" * 60)
        for rule in rules:
            trigger = rule.get("trigger", rule.get("type", "?"))
            threshold = rule.get("threshold", "?")
            action = rule["action"]
            print(f"  {trigger} >= {threshold} -> {action}")

    elif args.command == "history":
        events = engine.history(args.limit)
        if not events:
            print("No escalation history found")
        elif args.json:
            print(json.dumps(events, indent=2))
        else:
            print(f"Recent escalation events (last {len(events)}):")
            for event in events:
                ts = event.get("created_at", "?")[:19]
                action = event.get("action", "?")
                ticket = event.get("ticket_id", "?")[:12]
                details = event.get("violation_details", "")[:50]
                print(f"  [{ts}] {ticket}: {action} - {details}")

    elif args.command == "test":
        # Create a fake ticket that triggers the specified condition
        test_ticket = {
            "id": args.ticket_id,
            "description": "Test ticket",
            "station": "builder",
            "turns": 0,
            "cost": 0.0,
            "retries": 0,
        }

        trigger = args.trigger
        if trigger == "time_warning":
            test_ticket["started_at"] = (datetime.now() - timedelta(minutes=6)).isoformat()
        elif trigger == "time_exceeded":
            test_ticket["started_at"] = (datetime.now() - timedelta(minutes=15)).isoformat()
        elif trigger == "cost_warning":
            test_ticket["cost"] = 0.30
        elif trigger == "cost_exceeded":
            test_ticket["cost"] = 0.75
        elif trigger == "turns_warning":
            test_ticket["turns"] = 16
        elif trigger == "turns_exceeded":
            test_ticket["turns"] = 25
        elif trigger == "retries_exceeded":
            test_ticket["retries"] = 5
        elif trigger == "blocked_too_long":
            test_ticket["blocked_at"] = (datetime.now() - timedelta(minutes=10)).isoformat()
        else:
            print(f"Unknown trigger: {trigger}")
            print("Valid triggers: time_warning, time_exceeded, cost_warning, cost_exceeded,")
            print(
                "                turns_warning, turns_exceeded, retries_exceeded, blocked_too_long"
            )
            exit(1)

        print(f"Testing trigger '{trigger}' with ticket:")
        print(json.dumps(test_ticket, indent=2))
        print()

        escalations = engine.check_ticket(test_ticket)
        if escalations:
            print("Triggered escalations:")
            for esc in escalations:
                print(f"  - {esc.violation_details}")
                print(f"    Action: {esc.action.value}")

            print("\nExecuting test escalation...")
            for esc in escalations:
                rule = engine._get_rule(esc.escalation_type)
                if rule:
                    result = engine.execute_action(test_ticket, rule.action, rule.params)
                    print(f"  [{result.action.value}] {result.violation_details}")
        else:
            print("No escalations triggered (check threshold values)")

    elif args.command == "simulate":
        # Legacy simulate command
        mock_ticket = {
            "id": args.ticket_id,
            "status": "active",
            "station": "builder",
        }

        if args.violation == "time_exceeded":
            mock_ticket["started_at"] = (datetime.now() - timedelta(minutes=15)).isoformat()
        elif args.violation == "blocked_too_long":
            mock_ticket["blocked_at"] = (datetime.now() - timedelta(minutes=10)).isoformat()
        elif args.violation == "cost_exceeded":
            mock_ticket["cost"] = 1.00
        elif args.violation == "turns_exceeded":
            mock_ticket["turns"] = 30
        elif args.violation == "retries_exceeded":
            mock_ticket["retries"] = 5

        escalations = engine.check_ticket(mock_ticket)
        if escalations:
            print("Simulated escalation:")
            for esc in escalations:
                print(f"  Type:    {esc.escalation_type.value}")
                print(f"  Action:  {esc.action.value}")
                print(f"  Details: {esc.violation_details}")
        else:
            print("No escalation triggered (might be in cooldown)")

    else:
        parser.print_help()
