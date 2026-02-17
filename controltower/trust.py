#!/usr/bin/env python3
"""
Trust Management - Tracks and adjusts trust levels for agents and buildings.

Implements the Factory Protocol trust ladder:
- L0: Review everything
- L1: Review P1+ priority
- L2: Review P0 only
- L3: Exceptions only
"""

import logging
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import IntEnum
from pathlib import Path
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from postal.slack_channel import SlackChannel


class TrustLevel(IntEnum):
    """Trust levels from Factory Protocol."""

    L0 = 0  # Review everything
    L1 = 1  # Review P1+
    L2 = 2  # Review P0 only
    L3 = 3  # Exceptions only


class AgentLifespan(IntEnum):
    """Agent lifespan classification (Gap 9.2)."""

    EPHEMERAL = 0  # Single-task, auto-cleanup
    SESSION = 1  # Session-scoped, reusable within session
    PERSISTENT = 2  # Long-lived, maintains history


# Temp agent trust rules (Gap 9.2)
TEMP_AGENT_RULES = {
    # Ephemeral agents inherit trust from spawner but cap at L1
    AgentLifespan.EPHEMERAL: {
        "inherits_trust": True,
        "max_inherited_level": TrustLevel.L1,
        "can_earn_trust": False,  # Too short-lived
        "auto_cleanup": True,
    },
    # Session agents can earn trust within session
    AgentLifespan.SESSION: {
        "inherits_trust": True,
        "max_inherited_level": TrustLevel.L2,
        "can_earn_trust": True,
        "auto_cleanup": True,  # After session ends
    },
    # Persistent agents are fully tracked
    AgentLifespan.PERSISTENT: {
        "inherits_trust": False,  # Starts from L0
        "max_inherited_level": None,
        "can_earn_trust": True,
        "auto_cleanup": False,
    },
}


@dataclass
class TrustRecord:
    """Trust record for an entity."""

    entity_id: str  # Agent or building ID
    entity_type: str  # "agent" or "building"
    level: TrustLevel
    total_tasks: int
    successes: int
    failures: int
    success_rate: float
    last_outcome: Optional[str]  # "success" or "failure"
    last_updated: datetime
    consecutive_failures: int = 0
    # Gap 9.2: Temp agent fields
    lifespan: Optional[AgentLifespan] = None
    parent_id: Optional[str] = None  # Spawner agent ID for inheritance
    session_id: Optional[str] = None  # Session scope for cleanup


@dataclass
class ReviewRequirement:
    """Review requirements for a trust level."""

    level: TrustLevel
    review_all: bool
    min_priority: Optional[int]  # P0=0, P1=1, P2=2
    description: str


# Review requirements by trust level
REVIEW_REQUIREMENTS = {
    TrustLevel.L0: ReviewRequirement(
        level=TrustLevel.L0,
        review_all=True,
        min_priority=None,
        description="Review everything",
    ),
    TrustLevel.L1: ReviewRequirement(
        level=TrustLevel.L1,
        review_all=False,
        min_priority=1,  # P1 and above
        description="Review P1+ priority tasks",
    ),
    TrustLevel.L2: ReviewRequirement(
        level=TrustLevel.L2,
        review_all=False,
        min_priority=0,  # P0 only
        description="Review P0 (critical) tasks only",
    ),
    TrustLevel.L3: ReviewRequirement(
        level=TrustLevel.L3,
        review_all=False,
        min_priority=None,  # No automatic review
        description="Exceptions only - agent is trusted",
    ),
}


class TrustManager:
    """
    Manages trust levels for agents and buildings.

    Trust automatically adjusts based on outcome patterns.
    """

    DB_PATH = Path.home() / ".autonomous" / "paradise-city" / "controltower" / "trust.db"

    # Thresholds for trust level changes
    UPGRADE_THRESHOLD = 0.95  # Success rate to upgrade
    DOWNGRADE_THRESHOLD = 0.80  # Success rate that triggers downgrade
    MIN_TASKS_FOR_UPGRADE = 10  # Minimum tasks before upgrade
    CONSECUTIVE_FAILURES_DOWNGRADE = 3  # Failures in a row to downgrade

    # Default Slack channel for trust notifications
    DEFAULT_SLACK_CHANNEL = "#paradise-alerts"

    def __init__(
        self,
        db_path: Optional[Path] = None,
        slack_channel: Optional[str] = None,
        slack_enabled: bool = True,
    ):
        """
        Initialize trust manager.

        Args:
            db_path: Optional custom database path
            slack_channel: Slack channel for notifications (default: #paradise-alerts)
            slack_enabled: Whether to send Slack notifications (default: True)
        """
        self.db_path = Path(db_path) if db_path else self.DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._slack_instance: Optional["SlackChannel"] = None
        self._slack_channel = slack_channel or self.DEFAULT_SLACK_CHANNEL
        self.slack_enabled = slack_enabled
        self._logger = logging.getLogger("paradise.trust")
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS trust (
                    entity_id TEXT PRIMARY KEY,
                    entity_type TEXT NOT NULL,
                    level INTEGER NOT NULL DEFAULT 0,
                    total_tasks INTEGER NOT NULL DEFAULT 0,
                    successes INTEGER NOT NULL DEFAULT 0,
                    failures INTEGER NOT NULL DEFAULT 0,
                    consecutive_failures INTEGER NOT NULL DEFAULT 0,
                    last_outcome TEXT,
                    last_updated TEXT NOT NULL,
                    lifespan INTEGER,
                    parent_id TEXT,
                    session_id TEXT
                )
            """)
            # Add columns if they don't exist (for migration)
            try:
                conn.execute("ALTER TABLE trust ADD COLUMN lifespan INTEGER")
            except sqlite3.OperationalError:
                pass  # Column already exists
            try:
                conn.execute("ALTER TABLE trust ADD COLUMN parent_id TEXT")
            except sqlite3.OperationalError:
                pass
            try:
                conn.execute("ALTER TABLE trust ADD COLUMN session_id TEXT")
            except sqlite3.OperationalError:
                pass

    def _get_slack(self) -> Optional["SlackChannel"]:
        """Lazy-load Slack channel instance."""
        if not self.slack_enabled:
            return None

        if self._slack_instance is None:
            try:
                from postal.slack_channel import SlackChannel

                self._slack_instance = SlackChannel()
            except Exception as e:
                self._logger.warning(f"Failed to initialize Slack: {e}")
                self._slack_instance = None

        return self._slack_instance

    def _publish_trust_update(
        self,
        entity_id: str,
        entity_type: str,
        old_level: TrustLevel,
        new_level: TrustLevel,
        outcome: str,
        change_reason: str,
    ) -> None:
        """
        Publish trust update event to Grid.

        Args:
            entity_id: Agent or building ID
            entity_type: Type of entity (agent, building)
            old_level: Previous trust level
            new_level: New trust level
            outcome: success or failure
            change_reason: Reason for the change
        """
        try:
            # Lazy import to avoid circular imports
            from controltower.grid import get_grid

            grid = get_grid()
            if grid:
                grid.publish_sync(
                    "controltower.trust.updated",
                    {
                        "agent_id": entity_id,
                        "old_level": old_level.value,
                        "new_level": new_level.value,
                        "reason": change_reason,
                        "outcome": outcome,
                        "entity_type": entity_type,
                    },
                )
                self._logger.debug(
                    f"Published trust update to Grid: {entity_id} L{old_level.value} -> L{new_level.value}"
                )
        except Exception as e:
            # Never break core trust functionality due to Grid issues
            self._logger.warning(f"Failed to publish trust update to Grid: {e}")

    def _notify_trust_change(
        self,
        entity_id: str,
        entity_type: str,
        old_level: TrustLevel,
        new_level: TrustLevel,
        reason: str,
    ) -> None:
        """
        Send Slack notification when trust level changes.

        Args:
            entity_id: Agent or building ID
            entity_type: Type of entity (agent, building)
            old_level: Previous trust level
            new_level: New trust level
            reason: Reason for the change
        """
        slack = self._get_slack()
        if not self.slack_enabled or slack is None:
            return

        if not slack.enabled:
            self._logger.debug("Slack not configured, skipping trust notification")
            return

        is_promotion = new_level > old_level
        is_critical = reason == "consecutive_failures"

        # Determine severity
        if is_critical:
            severity = "critical"
        elif is_promotion:
            severity = "info"
        else:
            severity = "error"

        # Build message
        direction = "promoted" if is_promotion else "demoted"
        message = (
            f"*{entity_type.title()}* `{entity_id}` {direction}: "
            f"L{old_level.value} -> L{new_level.value}\n"
            f"*Reason:* {reason}"
        )

        try:
            slack.send_alert(
                channel=self._slack_channel,
                message=message,
                severity=severity,
                source="Trust Manager",
                context={
                    "entity_id": entity_id,
                    "entity_type": entity_type,
                    "old_level": f"L{old_level.value}",
                    "new_level": f"L{new_level.value}",
                },
            )
            self._logger.info(
                f"Sent trust change notification: {entity_id} L{old_level.value} -> L{new_level.value}"
            )
        except Exception as e:
            self._logger.warning(f"Failed to send trust notification: {e}")

    def get_level(self, entity_id: str) -> TrustLevel:
        """
        Get trust level for an entity.

        Args:
            entity_id: Agent or building ID

        Returns:
            TrustLevel (defaults to L0 if not found)
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT level FROM trust WHERE entity_id = ?", (entity_id,))
            row = cursor.fetchone()
            if row:
                return TrustLevel(row[0])
            return TrustLevel.L0

    def get_record(self, entity_id: str) -> Optional[TrustRecord]:
        """
        Get full trust record for an entity.

        Args:
            entity_id: Agent or building ID

        Returns:
            TrustRecord or None
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("SELECT * FROM trust WHERE entity_id = ?", (entity_id,))
            row = cursor.fetchone()
            if row:
                total = row["total_tasks"]
                return TrustRecord(
                    entity_id=row["entity_id"],
                    entity_type=row["entity_type"],
                    level=TrustLevel(row["level"]),
                    total_tasks=total,
                    successes=row["successes"],
                    failures=row["failures"],
                    success_rate=row["successes"] / total if total > 0 else 0.0,
                    last_outcome=row["last_outcome"],
                    last_updated=datetime.fromisoformat(row["last_updated"]),
                )
            return None

    def record_outcome(
        self,
        entity_id: str,
        outcome: str,  # "success" or "failure"
        entity_type: str = "agent",
    ) -> TrustLevel:
        """
        Record an outcome and update trust.

        Args:
            entity_id: Agent or building ID
            outcome: "success" or "failure"
            entity_type: Type of entity

        Returns:
            New trust level
        """
        is_success = outcome.lower() == "success"
        now = datetime.now(timezone.utc).isoformat()

        with sqlite3.connect(self.db_path) as conn:
            # Get current record
            cursor = conn.execute("SELECT * FROM trust WHERE entity_id = ?", (entity_id,))
            row = cursor.fetchone()

            if row:
                # Update existing
                old_level = TrustLevel(row[2])
                total = row[3] + 1
                successes = row[4] + (1 if is_success else 0)
                failures = row[5] + (0 if is_success else 1)
                consecutive = 0 if is_success else row[6] + 1
                stored_entity_type = row[1]  # Preserve existing entity_type

                # Check for trust adjustment
                new_level, change_reason = self._calculate_new_level(
                    old_level,
                    successes / total if total > 0 else 0.0,
                    total,
                    consecutive,
                )

                conn.execute(
                    """
                    UPDATE trust SET
                        level = ?,
                        total_tasks = ?,
                        successes = ?,
                        failures = ?,
                        consecutive_failures = ?,
                        last_outcome = ?,
                        last_updated = ?
                    WHERE entity_id = ?
                """,
                    (
                        new_level.value,
                        total,
                        successes,
                        failures,
                        consecutive,
                        outcome,
                        now,
                        entity_id,
                    ),
                )

                # Notify on trust level change
                if change_reason is not None and new_level != old_level:
                    self._notify_trust_change(
                        entity_id=entity_id,
                        entity_type=stored_entity_type,
                        old_level=old_level,
                        new_level=new_level,
                        reason=change_reason,
                    )
                    # Publish Grid event for trust level changes
                    self._publish_trust_update(
                        entity_id=entity_id,
                        entity_type=stored_entity_type,
                        old_level=old_level,
                        new_level=new_level,
                        outcome=outcome,
                        change_reason=change_reason,
                    )

                return new_level
            else:
                # Create new record
                conn.execute(
                    """
                    INSERT INTO trust
                    (entity_id, entity_type, level, total_tasks, successes,
                     failures, consecutive_failures, last_outcome, last_updated)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        entity_id,
                        entity_type,
                        TrustLevel.L0.value,
                        1,
                        1 if is_success else 0,
                        0 if is_success else 1,
                        0 if is_success else 1,
                        outcome,
                        now,
                    ),
                )

                return TrustLevel.L0

    def _calculate_new_level(
        self,
        current: TrustLevel,
        success_rate: float,
        total_tasks: int,
        consecutive_failures: int,
    ) -> tuple[TrustLevel, Optional[str]]:
        """
        Calculate new trust level based on metrics.

        Args:
            current: Current level
            success_rate: Success rate (0.0-1.0)
            total_tasks: Total task count
            consecutive_failures: Consecutive failures

        Returns:
            Tuple of (new trust level, reason for change or None if unchanged)
        """
        # Immediate downgrade for consecutive failures
        if consecutive_failures >= self.CONSECUTIVE_FAILURES_DOWNGRADE:
            # Check if already at min level before trying to decrement
            if current == TrustLevel.L0:
                return TrustLevel.L0, None
            return TrustLevel(current.value - 1), "consecutive_failures"

        # Downgrade for low success rate
        if success_rate < self.DOWNGRADE_THRESHOLD and total_tasks >= 5:
            # Check if already at min level before trying to decrement
            if current == TrustLevel.L0:
                return TrustLevel.L0, None
            return TrustLevel(current.value - 1), f"low_success_rate ({success_rate:.0%})"

        # Upgrade for high success rate with enough samples
        if success_rate >= self.UPGRADE_THRESHOLD and total_tasks >= self.MIN_TASKS_FOR_UPGRADE:
            # Check if already at max level before trying to increment
            if current == TrustLevel.L3:
                return TrustLevel.L3, None
            return TrustLevel(current.value + 1), f"high_success_rate ({success_rate:.0%})"

        return current, None

    def register_temp_agent(
        self,
        agent_id: str,
        parent_id: Optional[str] = None,
        lifespan: AgentLifespan = AgentLifespan.EPHEMERAL,
        session_id: Optional[str] = None,
    ) -> TrustLevel:
        """
        Register a temporary agent with inherited trust (Gap 9.2).

        Temp agents inherit trust from their spawner (parent) but are
        capped based on their lifespan classification.

        Args:
            agent_id: New agent ID
            parent_id: Spawning agent ID (for trust inheritance)
            lifespan: Agent lifespan classification
            session_id: Session ID for cleanup

        Returns:
            Initial trust level for the temp agent
        """
        rules = TEMP_AGENT_RULES[lifespan]
        now = datetime.now(timezone.utc).isoformat()

        # Determine initial trust level
        if rules["inherits_trust"] and parent_id:
            parent_level = self.get_level(parent_id)
            max_level = rules["max_inherited_level"]
            if max_level is not None:
                initial_level = min(parent_level, max_level)
            else:
                initial_level = parent_level
        else:
            initial_level = TrustLevel.L0

        # Register the temp agent
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO trust
                (entity_id, entity_type, level, total_tasks, successes,
                 failures, consecutive_failures, last_outcome, last_updated,
                 lifespan, parent_id, session_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    agent_id,
                    "temp_agent",
                    initial_level.value,
                    0,
                    0,
                    0,
                    0,
                    None,
                    now,
                    lifespan.value,
                    parent_id,
                    session_id,
                ),
            )

        return initial_level

    def promote_temp_agent(self, agent_id: str) -> bool:
        """
        Promote a temp agent to persistent status (Gap 9.2).

        An ephemeral or session agent that has proven trustworthy can
        be promoted to persistent status, preserving its trust history.

        Args:
            agent_id: Agent to promote

        Returns:
            True if promoted successfully
        """
        record = self.get_record(agent_id)
        if not record:
            return False

        if record.lifespan == AgentLifespan.PERSISTENT:
            return True  # Already persistent

        # Check if agent has earned promotion
        rules = TEMP_AGENT_RULES.get(record.lifespan)
        if rules and not rules["can_earn_trust"]:
            return False  # Ephemeral agents cannot be promoted

        # Require minimum track record
        if record.total_tasks < self.MIN_TASKS_FOR_UPGRADE:
            return False

        if record.success_rate < self.UPGRADE_THRESHOLD:
            return False

        # Promote to persistent
        now = datetime.now(timezone.utc).isoformat()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                UPDATE trust SET
                    entity_type = 'agent',
                    lifespan = ?,
                    last_updated = ?
                WHERE entity_id = ?
            """,
                (AgentLifespan.PERSISTENT.value, now, agent_id),
            )

        return True

    def cleanup_session_agents(self, session_id: str) -> int:
        """
        Clean up temp agents from a completed session (Gap 9.2).

        Args:
            session_id: Session to clean up

        Returns:
            Number of agents cleaned up
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                DELETE FROM trust
                WHERE session_id = ?
                AND lifespan IN (?, ?)
            """,
                (session_id, AgentLifespan.EPHEMERAL.value, AgentLifespan.SESSION.value),
            )
            return cursor.rowcount

    def get_temp_agent_rules(self, lifespan: AgentLifespan) -> dict:
        """Get trust rules for a given lifespan."""
        return TEMP_AGENT_RULES.get(lifespan, TEMP_AGENT_RULES[AgentLifespan.EPHEMERAL])

    def set_level(self, entity_id: str, level: TrustLevel) -> None:
        """
        Manually set trust level.

        Args:
            entity_id: Entity ID
            level: New trust level
        """
        now = datetime.now(timezone.utc).isoformat()

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT entity_id FROM trust WHERE entity_id = ?", (entity_id,))
            if cursor.fetchone():
                conn.execute(
                    "UPDATE trust SET level = ?, last_updated = ? WHERE entity_id = ?",
                    (level.value, now, entity_id),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO trust
                    (entity_id, entity_type, level, total_tasks, successes,
                     failures, consecutive_failures, last_outcome, last_updated)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                    (entity_id, "unknown", level.value, 0, 0, 0, 0, None, now),
                )

    def get_review_requirements(self, level: TrustLevel) -> ReviewRequirement:
        """
        Get review requirements for a trust level.

        Args:
            level: Trust level

        Returns:
            ReviewRequirement
        """
        return REVIEW_REQUIREMENTS.get(level, REVIEW_REQUIREMENTS[TrustLevel.L0])

    def validate_agent_id(self, agent_id: str) -> tuple[bool, str]:
        """
        Validate an agent ID against registered agents.

        Returns:
            (is_valid, message) tuple
        """
        import re

        # Check format first (e.g., "factory-worker-001234")
        if not re.match(r"^[a-zA-Z]+-[a-zA-Z0-9]+-\d{6}$", agent_id):
            return False, f"Invalid agent ID format: {agent_id}"

        # Check if registered in database
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute("SELECT 1 FROM trust WHERE entity_id = ?", (agent_id,)).fetchone()

        if not row:
            return False, f"Unknown agent: {agent_id}"

        return True, "Valid"

    def requires_review(
        self,
        entity_id: str,
        priority: int = 2,  # Default P2
    ) -> bool:
        """
        Check if task requires review based on entity trust.

        Args:
            entity_id: Entity ID
            priority: Task priority (P0=0, P1=1, P2=2)

        Returns:
            True if review required
        """
        level = self.get_level(entity_id)
        reqs = self.get_review_requirements(level)

        if reqs.review_all:
            return True

        if reqs.min_priority is not None:
            return priority <= reqs.min_priority

        return False

    def get_all_records(self) -> list[TrustRecord]:
        """Get all trust records."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT * FROM trust ORDER BY level DESC, entity_id
            """)

            records = []
            for row in cursor.fetchall():
                total = row["total_tasks"]
                records.append(
                    TrustRecord(
                        entity_id=row["entity_id"],
                        entity_type=row["entity_type"],
                        level=TrustLevel(row["level"]),
                        total_tasks=total,
                        successes=row["successes"],
                        failures=row["failures"],
                        success_rate=row["successes"] / total if total > 0 else 0.0,
                        last_outcome=row["last_outcome"],
                        last_updated=datetime.fromisoformat(row["last_updated"]),
                        consecutive_failures=row["consecutive_failures"],
                    )
                )

            return records

    def get_stats(self) -> dict:
        """Get trust statistics."""
        records = self.get_all_records()

        by_level = {level: 0 for level in TrustLevel}
        for record in records:
            by_level[record.level] += 1

        return {
            "total_entities": len(records),
            "by_level": {f"L{level.value}": count for level, count in by_level.items()},
        }

    def get_trust_summary(self) -> dict:
        """
        Return aggregate trust stats per building.

        Returns:
            Dict mapping building names to stats:
            {
                "factory": {
                    "total_agents": 5,
                    "avg_level": 1.2,
                    "lowest_level": 0,
                    "highest_level": 2,
                },
                ...
            }
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT
                    entity_type,
                    COUNT(*) as total_agents,
                    AVG(level) as avg_level,
                    MIN(level) as lowest_level,
                    MAX(level) as highest_level
                FROM trust
                WHERE entity_type != 'unknown'
                GROUP BY entity_type
            """)

            summary = {}
            for row in cursor.fetchall():
                building = row["entity_type"]
                summary[building] = {
                    "total_agents": row["total_agents"],
                    "avg_level": round(row["avg_level"], 2),
                    "lowest_level": row["lowest_level"],
                    "highest_level": row["highest_level"],
                }

            return summary

    def get_agents_at_level(self, level: int) -> list[str]:
        """
        Return all entity_ids at a given trust level.

        Args:
            level: Trust level (0-3)

        Returns:
            List of entity IDs at that level
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT entity_id FROM trust WHERE level = ? ORDER BY entity_id", (level,)
            )
            return [row[0] for row in cursor.fetchall()]


# Singleton instance
_manager: Optional[TrustManager] = None
_subscribed: bool = False


def get_trust_manager() -> TrustManager:
    """Get or create singleton TrustManager."""
    global _manager
    if _manager is None:
        _manager = TrustManager()
    return _manager


def subscribe_to_grid() -> None:
    """
    Subscribe TrustManager to Grid completion events.

    Call this once during startup to wire Trust into the event system.
    Listens for factory.ticket.completed events and updates trust scores.
    """
    global _subscribed
    if _subscribed:
        return

    try:
        from controltower.grid import get_grid

        grid = get_grid()
        if not grid:
            return

        manager = get_trust_manager()

        async def on_ticket_completed(event):
            """Handle ticket completion events from Factory."""
            data = event.data
            agent_id = data.get("agent_id")
            building = data.get("building")
            success = data.get("success", False)

            if agent_id:
                outcome = "success" if success else "failure"
                manager.record_outcome(agent_id, outcome, entity_type="agent")
                logging.getLogger(__name__).debug(f"Trust updated for {agent_id}: {outcome}")

            # Also track building-level trust
            if building:
                outcome = "success" if success else "failure"
                manager.record_outcome(building, outcome, entity_type="building")

        grid.subscribe("factory.ticket.completed", on_ticket_completed)
        _subscribed = True
        logging.getLogger(__name__).info("Trust subscribed to Grid completion events")

    except ImportError:
        logging.getLogger(__name__).warning("Grid not available for Trust subscription")


def reset_trust_manager() -> None:
    """Reset singleton instance."""
    global _manager
    _manager = None


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Trust Management")
    subparsers = parser.add_subparsers(dest="command")

    # status command
    subparsers.add_parser("status", help="Show trust status for all entities")

    # get command
    get_parser = subparsers.add_parser("get", help="Get trust level for entity")
    get_parser.add_argument("entity_id", help="Entity ID")

    # set command
    set_parser = subparsers.add_parser("set", help="Set trust level")
    set_parser.add_argument("entity_id", help="Entity ID")
    set_parser.add_argument("level", type=int, choices=[0, 1, 2, 3], help="Trust level (0-3)")

    # record command
    record_parser = subparsers.add_parser("record", help="Record an outcome")
    record_parser.add_argument("entity_id", help="Entity ID")
    record_parser.add_argument("outcome", choices=["success", "failure"])

    # requirements command
    req_parser = subparsers.add_parser("requirements", help="Show review requirements")
    req_parser.add_argument("level", type=int, choices=[0, 1, 2, 3], help="Trust level")

    args = parser.parse_args()

    manager = get_trust_manager()

    if args.command == "status":
        stats = manager.get_stats()
        print("Trust Status:")
        print(f"  Total Entities: {stats['total_entities']}")
        print("  By Level:")
        for level, count in stats["by_level"].items():
            print(f"    {level}: {count}")

        records = manager.get_all_records()
        if records:
            print("\nEntities:")
            for record in records:
                level_str = f"L{record.level.value}"
                print(f"  {record.entity_id}: {level_str} ({record.success_rate:.0%} success)")

    elif args.command == "get":
        level = manager.get_level(args.entity_id)
        record = manager.get_record(args.entity_id)

        print(f"Entity: {args.entity_id}")
        print(f"Level: L{level.value}")

        if record:
            print(f"Tasks: {record.total_tasks}")
            print(f"Success Rate: {record.success_rate:.1%}")
            print(f"Last Outcome: {record.last_outcome or 'N/A'}")

        reqs = manager.get_review_requirements(level)
        print(f"Review: {reqs.description}")

    elif args.command == "set":
        level = TrustLevel(args.level)
        manager.set_level(args.entity_id, level)
        print(f"Set {args.entity_id} to L{level.value}")

    elif args.command == "record":
        new_level = manager.record_outcome(args.entity_id, args.outcome)
        print(f"Recorded {args.outcome} for {args.entity_id}")
        print(f"New Level: L{new_level.value}")

    elif args.command == "requirements":
        level = TrustLevel(args.level)
        reqs = manager.get_review_requirements(level)
        print(f"L{level.value} Requirements:")
        print(f"  Review All: {reqs.review_all}")
        print(
            f"  Min Priority: P{reqs.min_priority}"
            if reqs.min_priority is not None
            else "  Min Priority: None"
        )
        print(f"  Description: {reqs.description}")

    else:
        parser.print_help()
