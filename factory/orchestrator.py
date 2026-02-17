#!/usr/bin/env python3
"""
Factory Orchestrator v2

Manages ticket lifecycle with:
- Threshold enforcement (time, cost, turns)
- Priority handling
- Cross-station coordination
- Heartbeat monitoring
- Deadlock detection

Usage:
    python orchestrator.py route "implement auth endpoint"
    python orchestrator.py status
    python orchestrator.py watchdog  # Run as daemon
"""

from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Optional

# Lazy imports
_escalation_engine = None
_governor = None
_work_registry = None
_feedback = None
_memory_integration = None
_slack_alerter = None
_memory_v2 = None


def _get_slack_alerter():
    """Lazily load SlackAlerter (graceful if unavailable)."""
    global _slack_alerter
    if _slack_alerter is None:
        try:
            from controltower.slack_alerter import SlackAlerter

            _slack_alerter = SlackAlerter()
        except ImportError:
            _slack_alerter = False  # Mark as unavailable
    return _slack_alerter if _slack_alerter else None


def _notify_slack(severity: str, title: str, message: str, context: dict = None):
    """Send Slack notification (fire-and-forget)."""
    alerter = _get_slack_alerter()
    if alerter and alerter.enabled:
        try:
            from postal.slack_channel import AlertSeverity

            severity_map = {
                "info": AlertSeverity.INFO,
                "warning": AlertSeverity.WARNING,
                "error": AlertSeverity.ERROR,
                "critical": AlertSeverity.CRITICAL,
            }
            slack_severity = severity_map.get(severity.lower(), AlertSeverity.INFO)
            alerter.slack.send_alert(
                channel=alerter.channel,
                message=f"*{title}*\n{message}",
                severity=slack_severity,
                source="Factory",
                context=context or {},
            )
        except Exception:
            pass  # Graceful degradation


def get_governor():
    """Lazily load the Governor."""
    global _governor
    if _governor is None:
        try:
            from controltower.governor import get_governor as _get_gov

            _governor = _get_gov()
        except ImportError:
            _governor = None
    return _governor


def get_work_registry():
    """Lazily load the WorkRegistry."""
    global _work_registry
    if _work_registry is None:
        try:
            from controltower.registry import get_registry

            _work_registry = get_registry()
        except ImportError:
            _work_registry = None
    return _work_registry


def get_feedback():
    """Lazily load the Feedback tracker."""
    global _feedback
    if _feedback is None:
        try:
            from controltower.feedback import Feedback

            _feedback = Feedback()
        except ImportError:
            _feedback = None
    return _feedback


def get_memory_integration():
    """Lazily load the Memory integration module."""
    global _memory_integration
    if _memory_integration is None:
        try:
            from factory import memory_integration

            _memory_integration = memory_integration
        except ImportError:
            _memory_integration = None
    return _memory_integration


def get_memory_v2():
    """Lazily load the MemoryV2 for direct memory recording."""
    global _memory_v2
    if _memory_v2 is None:
        try:
            from memory.v2 import MemoryV2

            _memory_v2 = MemoryV2()
        except ImportError:
            _memory_v2 = None
    return _memory_v2


def get_escalation_engine():
    """Lazily load the escalation engine."""
    global _escalation_engine
    if _escalation_engine is None:
        from escalation import EscalationEngine

        _escalation_engine = EscalationEngine()
    return _escalation_engine


# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

FACTORY_ROOT = Path.home() / ".autonomous" / "factory"
CONFIG_DIR = FACTORY_ROOT / "config"
TICKETS_DIR = FACTORY_ROOT / "tickets"
PASSES_DIR = FACTORY_ROOT / "passes"
PLATES_DIR = FACTORY_ROOT / "plates"
HEALTH_DIR = FACTORY_ROOT / "health"
LOCKS_DB = FACTORY_ROOT / "locks.db"


class Priority(Enum):
    P0 = 0  # FIRE
    P1 = 1  # Urgent
    P2 = 2  # Normal
    P3 = 3  # Background


class TicketStatus(Enum):
    PENDING = "pending"
    ROUTED = "routed"
    ACTIVE = "active"
    BLOCKED = "blocked"
    SUSPENDED = "suspended"  # Graceful shutdown - will resume on restart
    COMPLETE = "complete"
    FAILED = "failed"
    ABORTED = "aborted"


@dataclass
class Thresholds:
    """Loaded from config/thresholds.json"""

    ticket_max_minutes: int = 10
    ticket_alert_minutes: int = 5
    blocked_max_minutes: int = 5
    heartbeat_stale_seconds: int = 120
    worker_max_turns: int = 20
    thinker_max_turns: int = 50
    ticket_max_dollars: float = 0.50
    worker_max_retries: int = 3

    @classmethod
    def load(cls) -> "Thresholds":
        path = CONFIG_DIR / "thresholds.json"
        if path.exists():
            data = json.loads(path.read_text())
            return cls(
                ticket_max_minutes=data.get("time", {}).get("ticket_max_minutes", 10),
                ticket_alert_minutes=data.get("time", {}).get("ticket_alert_minutes", 5),
                blocked_max_minutes=data.get("time", {}).get("blocked_max_minutes", 5),
                heartbeat_stale_seconds=data.get("time", {}).get("heartbeat_stale_seconds", 120),
                worker_max_turns=data.get("turns", {}).get("worker_max", 20),
                thinker_max_turns=data.get("turns", {}).get("thinker_max", 50),
                ticket_max_dollars=data.get("cost", {}).get("ticket_max_dollars", 0.50),
                worker_max_retries=data.get("retries", {}).get("worker_max", 3),
            )
        return cls()


@dataclass
class Ticket:
    id: str
    description: str
    priority: Priority = Priority.P2
    status: TicketStatus = TicketStatus.PENDING
    station: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    blocked_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    turns: int = 0
    cost: float = 0.0
    retries: int = 0
    dependencies: list[str] = field(default_factory=list)
    parent_ticket: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        result = {
            "id": self.id,
            "description": self.description,
            "priority": self.priority.name,
            "status": self.status.value,
            "station": self.station,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "blocked_at": self.blocked_at.isoformat() if self.blocked_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "turns": self.turns,
            "cost": self.cost,
            "retries": self.retries,
            "dependencies": self.dependencies,
            "parent_ticket": self.parent_ticket,
        }
        if self.metadata:
            result["metadata"] = self.metadata
        return result

    @classmethod
    def from_dict(cls, data: dict) -> "Ticket":
        ticket = cls(
            id=data["id"],
            description=data["description"],
            priority=Priority[data.get("priority", "P2")],
            status=TicketStatus(data.get("status", "pending")),
            station=data.get("station"),
            created_at=datetime.fromisoformat(data["created_at"])
            if data.get("created_at")
            else datetime.now(),
            started_at=datetime.fromisoformat(data["started_at"])
            if data.get("started_at")
            else None,
            blocked_at=datetime.fromisoformat(data["blocked_at"])
            if data.get("blocked_at")
            else None,
            completed_at=datetime.fromisoformat(data["completed_at"])
            if data.get("completed_at")
            else None,
            turns=data.get("turns", 0),
            cost=data.get("cost", 0.0),
            retries=data.get("retries", 0),
            dependencies=data.get("dependencies", []),
            parent_ticket=data.get("parent_ticket"),
        )
        # Preserve metadata if present
        if "metadata" in data:
            ticket.metadata = data["metadata"]
        return ticket

    @classmethod
    def from_file(cls, path: Path) -> "Ticket":
        """Load a ticket from a JSON file."""
        import json

        data = json.loads(path.read_text())
        return cls.from_dict(data)

    def save(self) -> Path:
        """Save ticket to appropriate directory based on status."""
        if self.status == TicketStatus.PENDING:
            dir_path = TICKETS_DIR / "pending"
        elif self.status == TicketStatus.BLOCKED:
            dir_path = TICKETS_DIR / "blocked"
        elif self.status == TicketStatus.SUSPENDED:
            dir_path = TICKETS_DIR / "suspended"
        elif self.status in (TicketStatus.COMPLETE, TicketStatus.FAILED, TicketStatus.ABORTED):
            subdir = "success" if self.status == TicketStatus.COMPLETE else "failed"
            dir_path = PLATES_DIR / subdir
        else:
            dir_path = TICKETS_DIR / "active"

        dir_path.mkdir(parents=True, exist_ok=True)
        path = dir_path / f"{self.id}.json"
        path.write_text(json.dumps(self.to_dict(), indent=2))
        return path


# ─────────────────────────────────────────────────────────────────────────────
# ORCHESTRATOR
# ─────────────────────────────────────────────────────────────────────────────


class Orchestrator:
    def __init__(self):
        self.thresholds = Thresholds.load()
        self._ensure_dirs()
        self._load_stations()
        self._load_priorities()

    def _ensure_dirs(self):
        """Create directory structure."""
        for d in [
            TICKETS_DIR / "pending",
            TICKETS_DIR / "active",
            TICKETS_DIR / "blocked",
            PASSES_DIR,
            PLATES_DIR / "success",
            PLATES_DIR / "failed",
            HEALTH_DIR,
        ]:
            d.mkdir(parents=True, exist_ok=True)

    def _load_stations(self):
        """Load station configuration (for station capabilities only, not routing)."""
        path = CONFIG_DIR / "stations.json"
        if path.exists():
            self.stations_config = json.loads(path.read_text())
        else:
            self.stations_config = {"stations": {}}

    def _load_priorities(self):
        """Load priority configuration."""
        path = CONFIG_DIR / "priorities.json"
        if path.exists():
            self.priorities_config = json.loads(path.read_text())
        else:
            self.priorities_config = {"levels": {}, "keywords": {}}

    def receive_execution_plan(self, plan_data: dict) -> Ticket:
        """
        Receive an execution plan from Control Tower and create a ticket.

        Args:
            plan_data: Execution plan dictionary from Control Tower

        Returns:
            Created ticket

        The execution plan contains:
        - plan_id: Unique plan identifier
        - directive_id: Associated directive
        - goal: Overall goal description
        - phases: List of work phases
        - station_assignments: Which stations handle which phases
        - thresholds: Time, cost, turns limits
        - escalation_rules: What to do when thresholds exceeded
        - success_criteria: How to know when done
        """
        # Extract key information from plan
        plan_id = plan_data.get("plan_id")
        goal = plan_data.get("goal", "Execute plan")
        phases = plan_data.get("phases", [])
        plan_data.get("thresholds", {})

        # Determine primary station from first phase
        primary_station = "builder"  # Default
        if phases:
            primary_station = phases[0].get("station", "builder")

        # Determine priority from plan metadata or default to P2
        priority = plan_data.get("priority", "P2")

        # Create ticket from execution plan
        ticket = Ticket(
            id=plan_id,  # Use plan_id as ticket_id for traceability
            description=goal,
            priority=Priority[priority],
            status=TicketStatus.ROUTED,
            station=primary_station,
        )

        # Store the full execution plan with the ticket for reference
        ticket_data = ticket.to_dict()
        ticket_data["execution_plan"] = plan_data

        # Save ticket with execution plan
        dir_path = TICKETS_DIR / "active"
        dir_path.mkdir(parents=True, exist_ok=True)
        path = dir_path / f"{ticket.id}.json"
        path.write_text(json.dumps(ticket_data, indent=2))

        # Report acceptance to Control Tower
        self._report_to_tower(
            ticket.id,
            "plan_accepted",
            {"plan_id": plan_id, "ticket_id": ticket.id, "station": primary_station},
        )

        return ticket

    def _report_to_tower(self, ticket_id: str, report_type: str, data: dict) -> None:
        """
        Report status back to Control Tower.

        Args:
            ticket_id: Ticket identifier
            report_type: Type of report (plan_accepted, status_update, escalation, completed, failed)
            data: Report data

        Reports are sent via Postal service to Control Tower.
        """
        try:
            # Try to import postal for sending messages
            # This is a lazy import to avoid circular dependencies
            import sys
            from pathlib import Path

            # Add postal to path if needed
            postal_path = Path.home() / ".autonomous" / "paradise-city" / "postal"
            if postal_path.exists() and str(postal_path.parent) not in sys.path:
                sys.path.insert(0, str(postal_path.parent))

            from postal.postal import PostalService

            postal = PostalService()

            # Prepare message payload
            payload = {
                "type": report_type,
                "ticket_id": ticket_id,
                "timestamp": datetime.now().isoformat(),
                **data,
            }

            # Send to Control Tower
            postal.send(
                source="factory",
                destination="controltower",
                work_item_id=ticket_id,
                payload=payload,
                priority="normal",
            )

        except ImportError:
            # Postal not available, log locally
            report_dir = FACTORY_ROOT / "reports"
            report_dir.mkdir(parents=True, exist_ok=True)

            report_file = (
                report_dir
                / f"{ticket_id}_{report_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            )
            report_file.write_text(
                json.dumps(
                    {
                        "ticket_id": ticket_id,
                        "report_type": report_type,
                        "timestamp": datetime.now().isoformat(),
                        "data": data,
                    },
                    indent=2,
                )
            )

        except Exception as e:
            # Log error but don't fail the operation
            print(f"Warning: Could not report to Control Tower: {e}")

    def _generate_ticket_id(self) -> str:
        """Generate sequential ticket ID in TKT-{number} format."""
        counter_file = FACTORY_ROOT / "ticket_counter.txt"
        counter_file.parent.mkdir(parents=True, exist_ok=True)

        # Atomic counter increment
        try:
            current = int(counter_file.read_text().strip()) if counter_file.exists() else 0
        except (ValueError, FileNotFoundError):
            current = 0

        next_id = current + 1
        counter_file.write_text(str(next_id))

        return f"TKT-{next_id}"

    def create_ticket(self, description: str, priority: Optional[str] = None) -> Ticket:
        """Create a new ticket."""
        ticket_id = self._generate_ticket_id()

        # Priority must be provided (from Control Tower)
        if priority is None:
            priority = "P2"  # Default fallback

        # Check Governor for budget approval
        gov = get_governor()
        if gov:
            estimated_cost = self.thresholds.ticket_max_dollars
            approved, msg = gov.request_spawn("factory", estimated_cost, "ticket")
            if not approved:
                # Log but don't block - allow graceful degradation
                print(f"WARN: Governor declined ticket creation: {msg}")

        # Register with WorkRegistry for conflict detection
        registry = get_work_registry()
        if registry:
            # Extract topics from description for conflict detection
            topics = self._extract_topics(description)
            conflicts = registry.check_conflicts(topics)
            if conflicts:
                print(f"WARN: Potential conflict with {conflicts[0].work_id}")
            registry.register_work(
                "factory", ticket_id, topics, estimated_cost=self.thresholds.ticket_max_dollars
            )

        ticket = Ticket(
            id=ticket_id,
            description=description,
            priority=Priority[priority],
        )
        ticket.save()
        return ticket

    def _extract_topics(self, description: str) -> list[str]:
        """Extract topic tags from description for conflict detection."""
        # Simple keyword extraction
        keywords = [
            "auth",
            "login",
            "api",
            "database",
            "config",
            "test",
            "build",
            "deploy",
            "security",
            "performance",
            "ui",
        ]
        desc_lower = description.lower()
        return [k for k in keywords if k in desc_lower]

    def route_ticket(self, ticket: Ticket) -> str:
        """
        Route a ticket to the appropriate station.

        Args:
            ticket: The ticket to route

        Returns:
            Station name the ticket was routed to
        """
        station = self._determine_station(ticket.description)
        ticket.station = station
        ticket.status = TicketStatus.ROUTED

        # Move from pending to active
        pending_path = TICKETS_DIR / "pending" / f"{ticket.id}.json"
        if pending_path.exists():
            pending_path.unlink()

        active_dir = TICKETS_DIR / "active"
        active_dir.mkdir(parents=True, exist_ok=True)
        active_path = active_dir / f"{ticket.id}.json"
        active_path.write_text(json.dumps(ticket.to_dict(), indent=2))

        self._report_to_tower(
            ticket.id,
            "status_update",
            {
                "status": "routed",
                "station": station,
            },
        )

        return station

    def _determine_station(self, description: str) -> str:
        """Determine which station should handle this work."""
        desc_lower = description.lower()

        # Keyword-based routing (using factory terminology)
        if any(kw in desc_lower for kw in ["test", "verify", "validate", "check", "assert"]):
            return "verifier"
        if any(kw in desc_lower for kw in ["research", "find", "explore", "investigate", "learn"]):
            return "researcher"
        if any(kw in desc_lower for kw in ["plan", "design", "architect", "coordinate"]):
            return "coordinator"
        if any(kw in desc_lower for kw in ["setup", "configure", "install", "prepare"]):
            return "prep_worker"
        if any(kw in desc_lower for kw in ["dispatch", "review", "approve", "release"]):
            return "dispatcher"

        return "builder"  # Default station

    def _report_to_tower(self, ticket_id: str, event_type: str, data: dict) -> None:
        """Report ticket event to Control Tower via Postal."""
        try:
            from postal import PostalService

            postal = PostalService()
            postal.send(
                source="factory",
                destination="controltower",
                work_item_id=ticket_id,
                payload={
                    "type": event_type,
                    "ticket_id": ticket_id,
                    "timestamp": datetime.now().isoformat(),
                    **data,
                },
                priority="normal",
            )
        except Exception as e:
            print(f"Warning: Could not report to tower: {e}")

    def check_thresholds(self, ticket: Ticket) -> list[str]:
        """Check if ticket has exceeded any thresholds."""
        violations = []
        now = datetime.now()

        # Time threshold
        if ticket.started_at:
            elapsed = (now - ticket.started_at).total_seconds() / 60
            if elapsed > self.thresholds.ticket_max_minutes:
                violations.append(
                    f"TIME_EXCEEDED: {elapsed:.1f} min > {self.thresholds.ticket_max_minutes} min"
                )
            elif elapsed > self.thresholds.ticket_alert_minutes:
                violations.append(f"TIME_WARNING: {elapsed:.1f} min approaching limit")

        # Blocked threshold
        if ticket.blocked_at:
            blocked = (now - ticket.blocked_at).total_seconds() / 60
            if blocked > self.thresholds.blocked_max_minutes:
                violations.append(f"BLOCKED_TOO_LONG: {blocked:.1f} min")

        # Turns threshold
        if ticket.turns > self.thresholds.worker_max_turns:
            violations.append(
                f"TURNS_EXCEEDED: {ticket.turns} > {self.thresholds.worker_max_turns}"
            )

        # Cost threshold
        if ticket.cost > self.thresholds.ticket_max_dollars:
            violations.append(
                f"COST_EXCEEDED: ${ticket.cost:.2f} > ${self.thresholds.ticket_max_dollars:.2f}"
            )

        # Retries threshold
        if ticket.retries > self.thresholds.worker_max_retries:
            violations.append(
                f"RETRIES_EXCEEDED: {ticket.retries} > {self.thresholds.worker_max_retries}"
            )

        return violations

    def check_and_escalate(self, ticket: Ticket) -> list:
        """
        Check ticket thresholds and report to Control Tower if violations found.

        Control Tower now handles escalation policy decisions.
        Factory reports violations and waits for Control Tower's decision.
        """
        violations = self.check_thresholds(ticket)
        escalations = []

        if violations:
            # Report violations to Control Tower
            self._report_to_tower(
                ticket.id, "escalation", {"violations": violations, "ticket_data": ticket.to_dict()}
            )

            # Also try local escalation engine for immediate action if available
            try:
                engine = get_escalation_engine()
                ticket_data = ticket.to_dict()
                escalations = engine.check_ticket(ticket_data)

                # Process each escalation
                for esc in escalations:
                    print(
                        f"ESCALATION [{esc.escalation_type.value}] {ticket.id}: {esc.violation_details}"
                    )
                    print(f"  -> Action: {esc.action.value}")

                    # Execute the action through the escalation engine
                    rule = engine._get_rule(esc.escalation_type)
                    if rule:
                        engine.execute_action(ticket_data, rule.action, rule.params)

            except ImportError:
                # Escalation engine not available, log warnings only
                for v in violations:
                    print(f"WARN {ticket.id}: {v}")
            except Exception as e:
                print(f"ERROR in escalation: {e}")
                for v in violations:
                    print(f"WARN {ticket.id}: {v}")

        return escalations

    def abort_ticket(self, ticket: Ticket, reason: str) -> None:
        """Abort a ticket that exceeded thresholds."""
        # Move from current location
        old_path = self._find_ticket_path(ticket.id)
        if old_path and old_path.exists():
            old_path.unlink()

        ticket.status = TicketStatus.ABORTED
        ticket.completed_at = datetime.now()

        # Record final cost with Governor
        gov = get_governor()
        if gov and ticket.cost > 0:
            gov.record_spend("factory", ticket.cost, f"Aborted: {ticket.id}")

        # Complete work registration
        registry = get_work_registry()
        if registry:
            registry.complete_work(ticket.id)

        # Record failure outcome for feedback
        self._record_outcome(ticket, success=False, error=reason)

        # Persist outcome to Memory for future learning
        mem_integration = get_memory_integration()
        if mem_integration:
            mem_integration.persist_outcome(ticket, success=False, error=reason)

        # Add to Memory v2 as pitfall (threshold exceeded is a critical pattern to learn)
        try:
            memory = get_memory_v2()
            if memory:
                learning = self._extract_learning(ticket, success=False, error=reason)
                station = ticket.station or "factory"
                memory.add(
                    content=learning,
                    tags=[station, "abort", "pitfall", "threshold_exceeded"],
                    importance=2.0,  # Highest importance - threshold violations are critical learnings
                )
        except Exception as e:
            # Memory failures should not break ticket completion
            print(f"Warning: Could not record to memory: {e}")

        # Save to failed plates with reason
        ticket_data = ticket.to_dict()
        ticket_data["abort_reason"] = reason

        path = PLATES_DIR / "failed" / f"{ticket.id}.json"
        path.write_text(json.dumps(ticket_data, indent=2))

        # Notify Slack of abort
        duration = 0.0
        if ticket.started_at:
            duration = (ticket.completed_at - ticket.started_at).total_seconds()
        _notify_slack(
            severity="error",
            title="Ticket Aborted",
            message=f"Ticket aborted: {ticket.description[:60]}",
            context={
                "Ticket ID": ticket.id,
                "Reason": reason[:100],
                "Station": ticket.station or "N/A",
                "Duration": f"{duration:.1f}s",
                "Cost": f"${ticket.cost:.2f}",
            },
        )

    def fail_ticket(self, ticket: Ticket, error: str) -> None:
        """Mark a ticket as failed (execution error, not threshold abort)."""
        # Move from current location
        old_path = self._find_ticket_path(ticket.id)
        if old_path and old_path.exists():
            old_path.unlink()

        ticket.status = TicketStatus.FAILED
        ticket.completed_at = datetime.now()

        # Record final cost with Governor
        gov = get_governor()
        if gov and ticket.cost > 0:
            gov.record_spend("factory", ticket.cost, f"Failed: {ticket.id}")

        # Complete work registration
        registry = get_work_registry()
        if registry:
            registry.complete_work(ticket.id)

        # Record failure outcome for feedback
        self._record_outcome(ticket, success=False, error=error)

        # Persist outcome to Memory for future learning
        mem_integration = get_memory_integration()
        if mem_integration:
            mem_integration.persist_outcome(ticket, success=False, error=error)

        # Add to Memory v2 as pitfall for pattern learning
        try:
            memory = get_memory_v2()
            if memory:
                learning = self._extract_learning(ticket, success=False, error=error)
                station = ticket.station or "factory"
                memory.add(
                    content=learning,
                    tags=[station, "failure", "pitfall", "ticket_failure"],
                    importance=1.5,  # Higher importance for failures to learn from
                )
        except Exception as e:
            # Memory failures should not break ticket completion
            print(f"Warning: Could not record to memory: {e}")

        # Save to failed plates with error
        ticket_data = ticket.to_dict()
        ticket_data["error"] = error

        path = PLATES_DIR / "failed" / f"{ticket.id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(ticket_data, indent=2))

        # Notify Slack of failure
        duration = 0.0
        if ticket.started_at:
            duration = (ticket.completed_at - ticket.started_at).total_seconds()
        _notify_slack(
            severity="error",
            title=f"Ticket Failed ({ticket.priority.name})",
            message=f"Execution failed: {ticket.description[:60]}",
            context={
                "Ticket ID": ticket.id,
                "Priority": ticket.priority.name,
                "Error": error[:100],
                "Station": ticket.station or "N/A",
                "Duration": f"{duration:.1f}s",
                "Cost": f"${ticket.cost:.2f}",
            },
        )

    def complete_ticket(self, ticket: Ticket) -> None:
        """Complete a ticket successfully."""
        # Move from current location
        old_path = self._find_ticket_path(ticket.id)
        if old_path and old_path.exists():
            old_path.unlink()

        ticket.status = TicketStatus.COMPLETE
        ticket.completed_at = datetime.now()

        # Record final cost with Governor
        gov = get_governor()
        if gov and ticket.cost > 0:
            gov.record_spend("factory", ticket.cost, f"Completed: {ticket.id}")

        # Complete work registration
        registry = get_work_registry()
        if registry:
            registry.complete_work(ticket.id)

        # Record success outcome for feedback
        self._record_outcome(ticket, success=True)

        # Persist outcome to Memory for future learning
        mem_integration = get_memory_integration()
        if mem_integration:
            mem_integration.persist_outcome(ticket, success=True)

        # Add to Memory v2 for pattern learning
        try:
            memory = get_memory_v2()
            if memory:
                learning = self._extract_learning(ticket, success=True)
                station = ticket.station or "factory"
                memory.add(
                    content=learning,
                    tags=[station, "success", "ticket_completion"],
                    importance=1.0,  # Base importance for successes
                )
        except Exception as e:
            # Memory failures should not break ticket completion
            print(f"Warning: Could not record to memory: {e}")

        # Save to success plates
        path = PLATES_DIR / "success" / f"{ticket.id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(ticket.to_dict(), indent=2))

        # Send to TestTrack for verification
        self._send_to_testtrack(ticket)

        # Notify Slack of completion (warning for P0/P1, info for P2/P3)
        duration = 0.0
        if ticket.started_at:
            duration = (ticket.completed_at - ticket.started_at).total_seconds()
        severity = "warning" if ticket.priority in (Priority.P0, Priority.P1) else "info"
        _notify_slack(
            severity=severity,
            title=f"Ticket Completed ({ticket.priority.name})",
            message=f"Successfully completed: {ticket.description[:80]}",
            context={
                "Ticket ID": ticket.id,
                "Priority": ticket.priority.name,
                "Station": ticket.station or "N/A",
                "Duration": f"{duration:.1f}s",
                "Cost": f"${ticket.cost:.2f}",
            },
        )

    def _send_to_testtrack(self, ticket: Ticket) -> None:
        """Send completed ticket to TestTrack for verification."""
        try:
            from postal import PostalService

            postal = PostalService()
            postal.send(
                source="factory",
                destination="testtrack",
                work_item_id=ticket.id,
                payload={
                    "type": "verification_request",
                    "ticket_id": ticket.id,
                    "description": ticket.description,
                    "station": ticket.station,
                    "completed_at": ticket.completed_at.isoformat()
                    if ticket.completed_at
                    else None,
                },
                priority="normal",
            )
        except Exception as e:
            print(f"Warning: Could not send to TestTrack: {e}")

    def _extract_learning(self, ticket: Ticket, success: bool, error: Optional[str] = None) -> str:
        """
        Extract a concise learning summary from ticket results.

        Args:
            ticket: The completed/failed/aborted ticket
            success: Whether the ticket succeeded
            error: Error message if failed

        Returns:
            Concise learning string summarizing what happened
        """
        # Calculate metrics
        duration = 0.0
        if ticket.started_at and ticket.completed_at:
            duration = (ticket.completed_at - ticket.started_at).total_seconds()

        station = ticket.station or "unknown"
        priority = ticket.priority.name

        # Build learning string
        outcome = "Success" if success else "Failed"
        parts = [
            f"{outcome}: {ticket.description[:80]}",
            f"Station: {station}, Priority: {priority}",
            f"Duration: {duration:.1f}s, Cost: ${ticket.cost:.2f}, Turns: {ticket.turns}",
        ]

        if error:
            parts.append(f"Error: {error[:100]}")

        if ticket.retries > 0:
            parts.append(f"Retries: {ticket.retries}")

        return " | ".join(parts)

    def _record_outcome(self, ticket: Ticket, success: bool, error: Optional[str] = None) -> None:
        """
        Record ticket outcome for feedback learning.

        Args:
            ticket: The completed/failed ticket
            success: Whether the ticket succeeded
            error: Error message if failed
        """
        feedback = get_feedback()
        if feedback is None:
            return

        # Calculate duration
        duration = 0.0
        if ticket.started_at and ticket.completed_at:
            duration = (ticket.completed_at - ticket.started_at).total_seconds()

        # Determine task type from station
        task_type = ticket.station or "builder"

        # Get model info (default to local for now)
        model = getattr(ticket, "model_tier", "balanced")
        provider = getattr(ticket, "provider", "ollama")

        try:
            feedback.record_outcome(
                task_id=ticket.id,
                building="factory",
                task_type=task_type,
                model=model,
                provider=provider,
                tier=model,
                success=success,
                cost=ticket.cost,
                duration_seconds=duration,
                error=error,
            )
        except Exception as e:
            print(f"Warning: Could not record feedback: {e}")

    def _find_ticket_path(self, ticket_id: str) -> Optional[Path]:
        """Find a ticket file by ID."""
        for subdir in ["pending", "active", "blocked"]:
            path = TICKETS_DIR / subdir / f"{ticket_id}.json"
            if path.exists():
                return path
        return None

    def check_heartbeats(self) -> list[str]:
        """Check for stale workers."""
        stale = []
        now = datetime.now()
        cutoff = timedelta(seconds=self.thresholds.heartbeat_stale_seconds)

        for hb_file in HEALTH_DIR.glob("*.json"):
            try:
                data = json.loads(hb_file.read_text())
                last_beat = datetime.fromisoformat(data["last_beat"])
                if now - last_beat > cutoff:
                    stale.append(data.get("worker_id", hb_file.stem))
            except (json.JSONDecodeError, KeyError):
                continue

        return stale

    def get_status(self) -> dict:
        """Get current factory status."""
        status = {
            "tickets": {
                "pending": len(list((TICKETS_DIR / "pending").glob("*.json"))),
                "active": len(list((TICKETS_DIR / "active").glob("*.json"))),
                "blocked": len(list((TICKETS_DIR / "blocked").glob("*.json"))),
            },
            "plates": {
                "success": len(list((PLATES_DIR / "success").glob("*.json"))),
                "failed": len(list((PLATES_DIR / "failed").glob("*.json"))),
            },
            "passes": len(list(PASSES_DIR.glob("**/*.md"))),
            "stale_workers": self.check_heartbeats(),
            "thresholds": {
                "time_max": self.thresholds.ticket_max_minutes,
                "cost_max": self.thresholds.ticket_max_dollars,
                "turns_max": self.thresholds.worker_max_turns,
            },
        }
        return status

    def detect_deadlocks(self) -> list[tuple[str, str]]:
        """Detect circular dependencies between tickets."""
        # Build dependency graph
        graph = {}
        for path in (TICKETS_DIR / "blocked").glob("*.json"):
            try:
                data = json.loads(path.read_text())
                ticket_id = data["id"]
                deps = data.get("dependencies", [])
                graph[ticket_id] = deps
            except (json.JSONDecodeError, KeyError):
                continue

        # Find cycles using DFS
        cycles = []
        visited = set()
        rec_stack = set()

        def dfs(node, path):
            visited.add(node)
            rec_stack.add(node)

            for dep in graph.get(node, []):
                if dep not in visited:
                    result = dfs(dep, path + [node])
                    if result:
                        return result
                elif dep in rec_stack:
                    # Found cycle
                    return (node, dep)

            rec_stack.remove(node)
            return None

        for node in graph:
            if node not in visited:
                cycle = dfs(node, [])
                if cycle:
                    cycles.append(cycle)

        return cycles


# ─────────────────────────────────────────────────────────────────────────────
# FILE LOCKING
# ─────────────────────────────────────────────────────────────────────────────


class FileLock:
    """SQLite-based file locking with TTL."""

    def __init__(self, db_path: Path = LOCKS_DB):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS locks (
                    path TEXT PRIMARY KEY,
                    holder TEXT NOT NULL,
                    acquired_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                )
            """)

    def acquire(self, path: str, holder: str, ttl_seconds: int = 30) -> bool:
        """Try to acquire a lock. Returns True if successful."""
        now = datetime.now()
        expires = now + timedelta(seconds=ttl_seconds)

        with sqlite3.connect(self.db_path) as conn:
            # Clean expired locks
            conn.execute("DELETE FROM locks WHERE expires_at < ?", (now.isoformat(),))

            # Try to insert
            try:
                conn.execute(
                    "INSERT INTO locks (path, holder, acquired_at, expires_at) VALUES (?, ?, ?, ?)",
                    (path, holder, now.isoformat(), expires.isoformat()),
                )
                return True
            except sqlite3.IntegrityError:
                return False

    def release(self, path: str, holder: str) -> bool:
        """Release a lock. Returns True if released."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("DELETE FROM locks WHERE path = ? AND holder = ?", (path, holder))
            return cursor.rowcount > 0

    def is_locked(self, path: str) -> Optional[str]:
        """Check if path is locked. Returns holder or None."""
        now = datetime.now()
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT holder FROM locks WHERE path = ? AND expires_at > ?",
                (path, now.isoformat()),
            )
            row = cursor.fetchone()
            return row[0] if row else None


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Factory Orchestrator")
    subparsers = parser.add_subparsers(dest="command")

    # Status command
    subparsers.add_parser("status", help="Show factory status")

    # Health inspector command
    subparsers.add_parser("health-inspector", help="Run threshold health inspector")
    subparsers.add_parser("watchdog", help="Alias for health-inspector")

    # Check command
    check_parser = subparsers.add_parser("check", help="Check ticket thresholds")
    check_parser.add_argument("ticket_id", help="Ticket ID to check")

    args = parser.parse_args()
    orch = Orchestrator()

    if args.command == "status":
        status = orch.get_status()
        print(json.dumps(status, indent=2))

    elif args.command in ("health-inspector", "watchdog"):
        print("Health Inspector on duty (with escalation engine)...")
        while True:
            # Check all active tickets with escalation engine
            for path in (TICKETS_DIR / "active").glob("*.json"):
                try:
                    data = json.loads(path.read_text())
                    ticket = Ticket.from_dict(data)
                    # Use the new escalation-aware check
                    escalations = orch.check_and_escalate(ticket)
                    # Handle aborts from escalation actions
                    for esc in escalations:
                        if esc.action.value == "abort":
                            orch.abort_ticket(ticket, esc.violation_details)
                            break
                except Exception as e:
                    print(f"Error checking {path}: {e}")

            # Check for deadlocks with escalation
            deadlocks = orch.detect_deadlocks()
            for cycle in deadlocks:
                print(f"DEADLOCK detected: {cycle[0]} <-> {cycle[1]}")
                try:
                    engine = get_escalation_engine()
                    engine.check_deadlock(cycle)
                except Exception as e:
                    print(f"  Escalation error: {e}")

            # Check heartbeats with escalation
            stale = orch.check_heartbeats()
            for worker in stale:
                print(f"STALE worker: {worker}")
                try:
                    engine = get_escalation_engine()
                    engine.check_stale_worker(worker, None, 120)
                except Exception as e:
                    print(f"  Escalation error: {e}")

            time.sleep(30)

    elif args.command == "check":
        path = orch._find_ticket_path(args.ticket_id)
        if path:
            data = json.loads(path.read_text())
            ticket = Ticket.from_dict(data)
            violations = orch.check_thresholds(ticket)
            if violations:
                for v in violations:
                    print(v)
            else:
                print("No threshold violations")
        else:
            print(f"Ticket {args.ticket_id} not found")

    else:
        parser.print_help()
