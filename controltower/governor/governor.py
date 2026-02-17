"""
Governor - Dam Model Resource Allocation.

Implements intelligent resource throttling:
- Budget pool management
- Per-building quotas
- Pressure-based gate control
- Pre-phase feasibility checks
- Human-in-loop options at budget boundaries
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional

# Auto-reset configuration (hours since last reset before auto-reset triggers)
# Only triggers if budget is >90% spent
AUTO_RESET_HOURS = float(os.environ.get("GOVERNOR_AUTO_RESET_HOURS", "24"))

# Slack integration (lazy load, optional)
_alerter = None


def _get_alerter():
    """Lazily load SlackAlerter (graceful if unavailable)."""
    global _alerter
    if _alerter is None:
        try:
            from controltower.slack_alerter import SlackAlerter

            _alerter = SlackAlerter()
        except ImportError:
            _alerter = False  # Mark as unavailable
    return _alerter if _alerter else None


def _notify_slack(severity: str, title: str, message: str, context: dict = None):
    """Send Slack notification (fire-and-forget)."""
    alerter = _get_alerter()
    if alerter and alerter.enabled:
        try:
            from postal.slack_channel import AlertSeverity

            # Map severity string to AlertSeverity enum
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
                source="Governor",
                context=context or {},
            )
        except Exception:
            pass  # Graceful degradation


class PressureLevel(Enum):
    """Budget pressure levels."""

    LOW = "low"  # >50% remaining - all gates open
    MEDIUM = "medium"  # 25-50% - throttle non-essential
    HIGH = "high"  # 10-25% - factory only
    CRITICAL = "critical"  # <10% - checkpoint + human-in-loop


class GateState(Enum):
    """Resource gate states."""

    OPEN = "open"  # Normal flow
    THROTTLE = "throttle"  # Reduced flow
    CLOSED = "closed"  # No flow


@dataclass
class ResourceGate:
    """A resource gate for a building."""

    building: str
    quota_percent: float  # Percentage of total budget
    state: GateState = GateState.OPEN
    spent: float = 0.0
    agents_active: int = 0
    agents_queued: int = 0

    @property
    def quota_dollars(self) -> float:
        """Calculate quota in dollars (set by Governor)."""
        return 0.0  # Set by Governor based on total budget

    def can_spawn(self, estimated_cost: float, total_budget: float) -> bool:
        """Check if an agent can be spawned."""
        if self.state == GateState.CLOSED:
            return False
        quota = total_budget * (self.quota_percent / 100)
        return (self.spent + estimated_cost) <= quota


@dataclass
class BudgetState:
    """Current budget state."""

    total_budget: float
    spent: float = 0.0
    checkpoints: list = field(default_factory=list)

    @property
    def remaining(self) -> float:
        """Remaining budget."""
        return max(0, self.total_budget - self.spent)

    @property
    def remaining_percent(self) -> float:
        """Remaining budget as percentage."""
        if self.total_budget == 0:
            return 0.0
        return (self.remaining / self.total_budget) * 100

    @property
    def pressure(self) -> PressureLevel:
        """Current pressure level."""
        pct = self.remaining_percent
        if pct > 50:
            return PressureLevel.LOW
        elif pct > 25:
            return PressureLevel.MEDIUM
        elif pct > 10:
            return PressureLevel.HIGH
        else:
            return PressureLevel.CRITICAL


@dataclass
class FeasibilityResult:
    """Result of a phase feasibility check."""

    can_complete: bool
    estimated_cost: float
    remaining_budget: float
    message: str
    options: list = field(default_factory=list)


class Governor:
    """
    Dam Model Resource Allocation.

    The Governor manages budget like a dam manages water:
    - Total pool with allocation quotas
    - Gates that open/close based on pressure
    - Never lets the system run dry mid-operation
    """

    # Default building quotas (percentage of total budget)
    # v3 Annexes architecture
    DEFAULT_QUOTAS = {
        # Factory Annex (primary work)
        "factory": 35.0,
        "rnd": 15.0,  # R&D (unified library + lab)
        # QA Annex
        "repairshop": 10.0,
        "testtrack": 5.0,
        # Command Annex (mostly internal, low cost)
        "controltower": 5.0,
        # Port Annex (formerly academy)
        "customs": 10.0,
        "immigration": 10.0,
        "embassy": 10.0,
        # Commons Annex
        "memory": 10.0,
        "infrastructure": 5.0,
        "other": 5.0,
    }

    def __init__(
        self,
        total_budget: float = 25.0,
        data_dir: Optional[Path] = None,
    ):
        """
        Initialize Governor.

        Args:
            total_budget: Total budget in dollars
            data_dir: Data directory for state persistence
        """
        self.budget = BudgetState(total_budget=total_budget)
        self.data_dir = data_dir or Path.home() / ".autonomous/paradise-city/governor"
        self.data_dir.mkdir(parents=True, exist_ok=True)

        # Initialize gates
        self.gates: dict[str, ResourceGate] = {}
        for building, quota in self.DEFAULT_QUOTAS.items():
            self.gates[building] = ResourceGate(
                building=building,
                quota_percent=quota,
            )

        # Tracking structures for enhancements
        self._spawn_log: list[dict] = []
        self._ticket_tokens: dict[str, int] = {}
        self._building_tokens: dict[str, int] = {}

        # Load persisted state
        self._load_state()

    def _load_state(self) -> None:
        """Load persisted state, with auto-reset if stale and exhausted."""
        state_file = self.data_dir / "state.json"
        if state_file.exists():
            try:
                data = json.loads(state_file.read_text())

                # Check for auto-reset condition
                if self._should_auto_reset(data):
                    self._perform_auto_reset()
                    return

                self.budget.spent = data.get("spent", 0.0)
                self.budget.checkpoints = data.get("checkpoints", [])
                for building, gate_data in data.get("gates", {}).items():
                    if building in self.gates:
                        self.gates[building].spent = gate_data.get("spent", 0.0)
            except (json.JSONDecodeError, KeyError):
                pass

    def _should_auto_reset(self, data: dict) -> bool:
        """Check if auto-reset should trigger."""
        if AUTO_RESET_HOURS <= 0:
            return False  # Disabled

        spent = data.get("spent", 0.0)
        total = data.get("total_budget", self.budget.total_budget)

        # Only reset if >90% spent
        if total > 0 and (spent / total) < 0.9:
            return False

        # Check time since last update
        updated_at = data.get("updated_at")
        if not updated_at:
            return False

        try:
            last_update = datetime.fromisoformat(updated_at)
            age_hours = (datetime.now() - last_update).total_seconds() / 3600
            return age_hours >= AUTO_RESET_HOURS
        except (ValueError, TypeError):
            return False

    def _perform_auto_reset(self) -> None:
        """Perform automatic reset and log it."""
        self.budget.spent = 0.0
        self.budget.checkpoints = []
        for gate in self.gates.values():
            gate.spent = 0.0
            gate.agents_active = 0
            gate.agents_queued = 0
            gate.state = GateState.OPEN
        self._save_state()

        _notify_slack(
            severity="info",
            title="Budget Auto-Reset",
            message=f"Budget automatically reset after {AUTO_RESET_HOURS}h of exhaustion",
            context={"New Budget": f"${self.budget.total_budget:.2f}"},
        )

    def _save_state(self) -> None:
        """Save state to disk."""
        state_file = self.data_dir / "state.json"
        data = {
            "total_budget": self.budget.total_budget,
            "spent": self.budget.spent,
            "checkpoints": self.budget.checkpoints,
            "gates": {building: {"spent": gate.spent} for building, gate in self.gates.items()},
            "updated_at": datetime.now().isoformat(),
        }
        state_file.write_text(json.dumps(data, indent=2))

    def check_feasibility(
        self,
        phase_name: str,
        estimated_cost: float,
        building: str = "factory",
    ) -> FeasibilityResult:
        """
        Check if a phase can be completed with current budget.

        This is the critical "is it possible?" check before starting work.

        Args:
            phase_name: Name of the phase
            estimated_cost: Estimated cost in dollars
            building: Building that will execute

        Returns:
            FeasibilityResult with options if budget insufficient
        """
        remaining = self.budget.remaining
        gate = self.gates.get(building, self.gates["other"])

        # Check building quota
        quota = self.budget.total_budget * (gate.quota_percent / 100)
        building_remaining = quota - gate.spent

        if estimated_cost <= remaining and estimated_cost <= building_remaining:
            return FeasibilityResult(
                can_complete=True,
                estimated_cost=estimated_cost,
                remaining_budget=remaining,
                message=f"Phase '{phase_name}' can proceed. Est: ${estimated_cost:.2f}",
            )

        # Cannot complete - provide options
        options = []

        # Option A: Ship as-is
        options.append(
            {
                "id": "ship",
                "label": "Ship current state as-is",
                "description": "Stop here, deploy what's complete",
                "cost": 0.0,
            }
        )

        # Option B: Use Ollama (free but slower)
        options.append(
            {
                "id": "ollama",
                "label": "Switch to Ollama (FREE)",
                "description": "Use local models - slower but no cost",
                "cost": 0.0,
            }
        )

        # Option C: Add budget
        needed = estimated_cost - remaining
        options.append(
            {
                "id": "add_budget",
                "label": f"Add ${needed:.2f} more budget",
                "description": "Increase budget to complete this phase",
                "cost": needed,
            }
        )

        # Option D: Abort
        options.append(
            {
                "id": "abort",
                "label": "Abort with rollback",
                "description": "Revert to last checkpoint",
                "cost": 0.0,
            }
        )

        return FeasibilityResult(
            can_complete=False,
            estimated_cost=estimated_cost,
            remaining_budget=remaining,
            message=(
                f"Phase '{phase_name}' needs ${estimated_cost:.2f} but only "
                f"${remaining:.2f} remaining. Choose an option:"
            ),
            options=options,
        )

    def request_spawn(
        self,
        building: str,
        estimated_cost: float,
        agent_type: str,
    ) -> tuple[bool, str]:
        """
        Request to spawn an agent.

        Args:
            building: Building requesting spawn
            estimated_cost: Estimated cost for this agent
            agent_type: Type of agent to spawn

        Returns:
            (approved, message) tuple
        """
        gate = self.gates.get(building, self.gates["other"])
        pressure = self.budget.pressure

        # Check pressure-based restrictions
        if pressure == PressureLevel.CRITICAL:
            reason = "CRITICAL pressure - checkpoint required before proceeding"
            self._log_spawn_request(building, agent_type, False, reason)
            self._publish_spawn_denied(building, agent_type, reason)
            return False, reason

        if pressure == PressureLevel.HIGH and building not in ["factory", "factory", "repairshop"]:
            reason = "HIGH pressure - only essential buildings can spawn"
            self._log_spawn_request(building, agent_type, False, reason)
            self._publish_spawn_denied(building, agent_type, reason)
            return False, reason

        if pressure == PressureLevel.MEDIUM and building in ["rnd"]:
            gate.agents_queued += 1
            reason = f"MEDIUM pressure - {building} agents queued"
            self._log_spawn_request(building, agent_type, False, reason)
            self._publish_spawn_denied(building, agent_type, reason)
            return False, reason

        # Check gate state
        if gate.state == GateState.CLOSED:
            reason = f"Gate closed for {building}"
            self._log_spawn_request(building, agent_type, False, reason)
            self._publish_spawn_denied(building, agent_type, reason)
            return False, reason

        # Check quota
        if not gate.can_spawn(estimated_cost, self.budget.total_budget):
            reason = f"Quota exceeded for {building}"
            self._log_spawn_request(building, agent_type, False, reason)
            self._publish_spawn_denied(building, agent_type, reason)
            return False, reason

        # Check overall budget
        if estimated_cost > self.budget.remaining:
            reason = f"Insufficient budget: need ${estimated_cost:.2f}, have ${self.budget.remaining:.2f}"
            self._log_spawn_request(building, agent_type, False, reason)
            self._publish_spawn_denied(building, agent_type, reason)
            return (False, reason)

        # Approved
        gate.agents_active += 1
        message = f"Approved: {agent_type} for {building}"
        self._log_spawn_request(building, agent_type, True, message)
        self._publish_spawn_approved(building, agent_type, estimated_cost)
        return True, message

    def record_spend(
        self,
        building: str,
        amount: float,
        description: str = "",
    ) -> None:
        """
        Record spending.

        Args:
            building: Building that spent
            amount: Amount spent in dollars
            description: Optional description
        """
        # Track previous pressure for notification
        previous_pressure = self.budget.pressure

        self.budget.spent += amount

        gate = self.gates.get(building, self.gates["other"])
        gate.spent += amount

        self._save_state()

        # Update pressure and gates (with pressure transition notification)
        self._adjust_gates(previous_pressure=previous_pressure)

    def _adjust_gates(self, previous_pressure: Optional[PressureLevel] = None) -> None:
        """Adjust gates based on current pressure."""
        pressure = self.budget.pressure

        # Notify on pressure transitions
        if previous_pressure is not None and pressure != previous_pressure:
            self._notify_pressure_change(previous_pressure, pressure)

        for building, gate in self.gates.items():
            if pressure == PressureLevel.CRITICAL:
                gate.state = GateState.CLOSED
            elif pressure == PressureLevel.HIGH:
                if building in ["factory", "factory", "repairshop"]:
                    gate.state = GateState.THROTTLE
                else:
                    gate.state = GateState.CLOSED
            elif pressure == PressureLevel.MEDIUM:
                if building in ["rnd"]:
                    gate.state = GateState.THROTTLE
                else:
                    gate.state = GateState.OPEN
            else:
                gate.state = GateState.OPEN

    def _notify_pressure_change(
        self,
        old_pressure: PressureLevel,
        new_pressure: PressureLevel,
    ) -> None:
        """Send Slack notification when pressure changes."""
        # Only notify when pressure increases (gets worse)
        pressure_order = {
            PressureLevel.LOW: 0,
            PressureLevel.MEDIUM: 1,
            PressureLevel.HIGH: 2,
            PressureLevel.CRITICAL: 3,
        }

        if pressure_order[new_pressure] <= pressure_order[old_pressure]:
            return  # Don't notify on pressure decrease

        # Map pressure to severity
        severity_map = {
            PressureLevel.MEDIUM: "warning",
            PressureLevel.HIGH: "error",
            PressureLevel.CRITICAL: "critical",
        }
        severity = severity_map.get(new_pressure, "info")

        context = {
            "Previous": old_pressure.value,
            "Current": new_pressure.value,
            "Remaining": f"${self.budget.remaining:.2f}",
            "Spent": f"${self.budget.spent:.2f}",
            "Total": f"${self.budget.total_budget:.2f}",
        }

        _notify_slack(
            severity=severity,
            title=f"Budget Pressure: {new_pressure.value.upper()}",
            message=f"Budget pressure increased from {old_pressure.value} to {new_pressure.value}",
            context=context,
        )

    def add_checkpoint(
        self,
        phase_name: str,
        description: str = "",
    ) -> str:
        """
        Record a checkpoint (stable state).

        Args:
            phase_name: Name of completed phase
            description: Optional description

        Returns:
            Checkpoint ID
        """
        checkpoint = {
            "id": f"CP-{len(self.budget.checkpoints) + 1:03d}",
            "phase": phase_name,
            "description": description,
            "spent_at_checkpoint": self.budget.spent,
            "remaining_at_checkpoint": self.budget.remaining,
            "created_at": datetime.now().isoformat(),
        }
        self.budget.checkpoints.append(checkpoint)
        self._save_state()
        return checkpoint["id"]

    def add_budget(self, amount: float) -> None:
        """
        Add more budget.

        Args:
            amount: Amount to add in dollars
        """
        previous_pressure = self.budget.pressure
        self.budget.total_budget += amount
        self._save_state()
        self._adjust_gates(previous_pressure=previous_pressure)

        # Notify about budget addition
        _notify_slack(
            severity="info",
            title="Budget Added",
            message=f"${amount:.2f} added to budget",
            context={
                "Added": f"${amount:.2f}",
                "New Total": f"${self.budget.total_budget:.2f}",
                "Remaining": f"${self.budget.remaining:.2f}",
                "Pressure": self.budget.pressure.value,
            },
        )

    def status(self) -> dict:
        """Get current status."""
        return {
            "total_budget": self.budget.total_budget,
            "spent": self.budget.spent,
            "remaining": self.budget.remaining,
            "remaining_percent": round(self.budget.remaining_percent, 1),
            "pressure": self.budget.pressure.value,
            "checkpoints": len(self.budget.checkpoints),
            "gates": {
                building: {
                    "state": gate.state.value,
                    "quota_percent": gate.quota_percent,
                    "spent": gate.spent,
                    "agents_active": gate.agents_active,
                    "agents_queued": gate.agents_queued,
                }
                for building, gate in self.gates.items()
            },
        }

    def reset(self, new_budget: Optional[float] = None) -> None:
        """
        Reset Governor state.

        Args:
            new_budget: Optional new total budget
        """
        if new_budget is not None:
            self.budget.total_budget = new_budget
        self.budget.spent = 0.0
        self.budget.checkpoints = []

        for gate in self.gates.values():
            gate.spent = 0.0
            gate.agents_active = 0
            gate.agents_queued = 0
            gate.state = GateState.OPEN

        self._save_state()

    def check_token_budget(
        self,
        ticket_id: str,
        token_budget: Optional[int] = None,
    ) -> tuple[bool, str, int, int]:
        """
        Check if token budget allows spawn.

        Args:
            ticket_id: Ticket requesting tokens
            token_budget: Max tokens allowed (None = unlimited)

        Returns:
            (allowed, message, tokens_used, remaining_tokens) tuple
        """
        if token_budget is None:
            return True, "No token budget limit", 0, 0

        # Query token usage from database
        tokens_used = self._get_tokens_used(ticket_id)

        # Track per-ticket usage
        self._ticket_tokens[ticket_id] = tokens_used

        if tokens_used >= token_budget:
            return (
                False,
                f"Token budget exhausted: {tokens_used}/{token_budget} tokens used",
                tokens_used,
                0,
            )

        remaining = token_budget - tokens_used
        return (
            True,
            f"Token budget OK: {tokens_used}/{token_budget} used, {remaining} remaining",
            tokens_used,
            remaining,
        )

    def record_token_usage(
        self,
        ticket_id: str,
        tokens_in: int,
        tokens_out: int,
        model: str,
        building: Optional[str] = None,
    ) -> None:
        """
        Record token usage after completion.

        Args:
            ticket_id: Ticket that used tokens
            tokens_in: Input tokens consumed
            tokens_out: Output tokens generated
            model: Model that was used
            building: Building that consumed tokens (optional)
        """
        import sqlite3

        db_path = self.data_dir / "governor.db"
        conn = sqlite3.connect(db_path)
        try:
            cursor = conn.cursor()
            # Ensure table exists
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS token_usage (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id TEXT NOT NULL,
                    tokens_in INTEGER NOT NULL,
                    tokens_out INTEGER NOT NULL,
                    model TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                )
            """)
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_token_usage_ticket ON token_usage(ticket_id)"
            )
            # Insert record
            cursor.execute(
                """
                INSERT INTO token_usage (ticket_id, tokens_in, tokens_out, model, timestamp)
                VALUES (?, ?, ?, ?, ?)
                """,
                (ticket_id, tokens_in, tokens_out, model, datetime.now().isoformat()),
            )
            conn.commit()

            # Track cumulative per-building token usage
            total_tokens = tokens_in + tokens_out
            if building:
                current_building_tokens = self._building_tokens.get(building, 0)
                self._building_tokens[building] = current_building_tokens + total_tokens

                # Check if building exceeds 50% of total budget (estimated at 1000 tokens per dollar)
                estimated_total_tokens = int(self.budget.total_budget * 1000)
                building_percent = (self._building_tokens[building] / estimated_total_tokens) * 100
                if building_percent > 50:
                    self._publish_budget_warning(
                        building, self._building_tokens[building], building_percent
                    )
        finally:
            conn.close()

    def _get_tokens_used(self, ticket_id: str) -> int:
        """Get total tokens used for a ticket."""
        import sqlite3

        db_path = self.data_dir / "governor.db"
        if not db_path.exists():
            return 0

        conn = sqlite3.connect(db_path)
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT COALESCE(SUM(tokens_in + tokens_out), 0)
                FROM token_usage
                WHERE ticket_id = ?
                """,
                (ticket_id,),
            )
            result = cursor.fetchone()
            return result[0] if result else 0
        except sqlite3.OperationalError:
            return 0  # Table doesn't exist yet
        finally:
            conn.close()

    def _log_spawn_request(
        self,
        building: str,
        agent_type: str,
        approved: bool,
        reason: str,
    ) -> None:
        """Log a spawn request to internal spawn log."""
        self._spawn_log.append(
            {
                "timestamp": datetime.now().isoformat(),
                "building": building,
                "agent_type": agent_type,
                "approved": approved,
                "reason": reason,
            }
        )

    def _publish_spawn_approved(
        self,
        building: str,
        agent_type: str,
        estimated_cost: float,
    ) -> None:
        """Publish Grid event for approved spawn (lazy import)."""
        try:
            from controltower.grid import get_grid

            get_grid().publish_sync(
                "governor.spawn.approved",
                {
                    "building": building,
                    "agent_type": agent_type,
                    "estimated_cost": estimated_cost,
                    "pressure": self.budget.pressure.value,
                    "remaining_budget": self.budget.remaining,
                },
            )
        except (ImportError, Exception):
            pass  # Grid not available

    def _publish_spawn_denied(
        self,
        building: str,
        agent_type: str,
        reason: str,
    ) -> None:
        """Publish Grid event for denied spawn (lazy import)."""
        try:
            from controltower.grid import get_grid

            get_grid().publish_sync(
                "governor.spawn.denied",
                {
                    "building": building,
                    "agent_type": agent_type,
                    "reason": reason,
                    "pressure": self.budget.pressure.value,
                    "remaining_budget": self.budget.remaining,
                },
            )
        except (ImportError, Exception):
            pass  # Grid not available

    def _publish_budget_warning(
        self,
        building: str,
        tokens_used: int,
        percent_of_total: float,
    ) -> None:
        """Publish Grid event when building exceeds 50% of budget (lazy import)."""
        try:
            from controltower.grid import get_grid

            get_grid().publish_sync(
                "governor.budget.warning",
                {
                    "building": building,
                    "tokens_used": tokens_used,
                    "percent_of_total_budget": round(percent_of_total, 2),
                    "message": f"{building} has exceeded 50% of total token budget",
                },
            )
        except (ImportError, Exception):
            pass  # Grid not available

    def get_spawn_history(
        self,
        building: Optional[str] = None,
        limit: int = 50,
    ) -> list[dict]:
        """
        Get recent spawn request history.

        Args:
            building: Optional building filter
            limit: Max number of records to return (default 50)

        Returns:
            List of spawn request records
        """
        history = self._spawn_log

        # Filter by building if specified
        if building:
            history = [r for r in history if r["building"] == building]

        # Return most recent records up to limit
        return history[-limit:]

    def get_budget_breakdown(self) -> dict:
        """
        Get detailed budget breakdown per building.

        Returns:
            Dict with per-building spend and token usage
        """
        breakdown = {
            "total_budget": self.budget.total_budget,
            "total_spent": self.budget.spent,
            "total_remaining": self.budget.remaining,
            "pressure": self.budget.pressure.value,
            "buildings": {},
        }

        for building, gate in self.gates.items():
            breakdown["buildings"][building] = {
                "quota_percent": gate.quota_percent,
                "quota_dollars": self.budget.total_budget * (gate.quota_percent / 100),
                "spent": gate.spent,
                "remaining": (self.budget.total_budget * (gate.quota_percent / 100)) - gate.spent,
                "tokens_used": self._building_tokens.get(building, 0),
                "agents_active": gate.agents_active,
                "agents_queued": gate.agents_queued,
                "gate_state": gate.state.value,
            }

        return breakdown
