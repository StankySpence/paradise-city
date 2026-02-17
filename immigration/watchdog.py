#!/usr/bin/env python3
"""
Agent Watchdog

Gap 3.1: Agents can fail silently - spawn succeeds but agent never returns.

This watchdog:
1. Tracks all spawned agents with expected TTL
2. Requires initial heartbeat within 30s of spawn
3. Escalates orphans to Street Sweeper
4. Re-spawns with fresh context or aborts

Moved from Academy to Immigration as part of the building reorganization.

USAGE:
    from immigration.watchdog import AgentWatchdog

    watchdog = AgentWatchdog()

    # Register an agent spawn
    watchdog.register_spawn(agent_id, building, ticket_id, expected_ttl_seconds=300)

    # Agent sends initial heartbeat (must happen within initial_heartbeat_seconds)
    watchdog.record_initial_heartbeat(agent_id)

    # Check for orphaned agents
    orphans = watchdog.check_orphans()

    # CLI
    python -m immigration.watchdog check
    python -m immigration.watchdog stats
    python -m immigration.watchdog cleanup
"""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

# Configuration
WATCHDOG_DIR = Path.home() / ".autonomous" / "paradise-city" / "immigration" / "watchdog"
INITIAL_HEARTBEAT_SECONDS = 30  # Agent must heartbeat within this time
DEFAULT_TTL_SECONDS = 300  # Default expected agent lifetime


class AgentState(Enum):
    """Agent lifecycle states for watchdog."""

    SPAWNED = "spawned"  # Just spawned, awaiting initial heartbeat
    ACTIVE = "active"  # Initial heartbeat received, working
    COMPLETED = "completed"  # Agent completed successfully
    FAILED = "failed"  # Agent reported failure
    ORPHANED = "orphaned"  # Never received initial heartbeat
    TIMEOUT = "timeout"  # Exceeded expected TTL
    TERMINATED = "terminated"  # Forcefully terminated


@dataclass
class TrackedAgent:
    """An agent being tracked by the watchdog."""

    agent_id: str
    building: str
    ticket_id: Optional[str]
    state: AgentState
    spawned_at: datetime
    expected_ttl_seconds: int
    initial_heartbeat_at: Optional[datetime] = None
    last_heartbeat_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    respawn_count: int = 0
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "building": self.building,
            "ticket_id": self.ticket_id,
            "state": self.state.value,
            "spawned_at": self.spawned_at.isoformat(),
            "expected_ttl_seconds": self.expected_ttl_seconds,
            "initial_heartbeat_at": self.initial_heartbeat_at.isoformat()
            if self.initial_heartbeat_at
            else None,
            "last_heartbeat_at": self.last_heartbeat_at.isoformat()
            if self.last_heartbeat_at
            else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "error_message": self.error_message,
            "respawn_count": self.respawn_count,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TrackedAgent":
        return cls(
            agent_id=data["agent_id"],
            building=data["building"],
            ticket_id=data.get("ticket_id"),
            state=AgentState(data["state"]),
            spawned_at=datetime.fromisoformat(data["spawned_at"]),
            expected_ttl_seconds=data.get("expected_ttl_seconds", DEFAULT_TTL_SECONDS),
            initial_heartbeat_at=datetime.fromisoformat(data["initial_heartbeat_at"])
            if data.get("initial_heartbeat_at")
            else None,
            last_heartbeat_at=datetime.fromisoformat(data["last_heartbeat_at"])
            if data.get("last_heartbeat_at")
            else None,
            completed_at=datetime.fromisoformat(data["completed_at"])
            if data.get("completed_at")
            else None,
            error_message=data.get("error_message"),
            respawn_count=data.get("respawn_count", 0),
            metadata=data.get("metadata", {}),
        )


class AgentWatchdog:
    """
    Monitors spawned agents for silent failures.

    The watchdog tracks:
    1. All spawned agents and their expected TTL
    2. Initial heartbeat requirement
    3. Orphan detection and escalation
    """

    def __init__(
        self,
        watchdog_dir: Optional[Path] = None,
        initial_heartbeat_seconds: int = INITIAL_HEARTBEAT_SECONDS,
        logger: Optional[logging.Logger] = None,
    ):
        self.watchdog_dir = watchdog_dir or WATCHDOG_DIR
        self.initial_heartbeat_seconds = initial_heartbeat_seconds
        self.logger = logger or logging.getLogger("paradise.watchdog")

        self.watchdog_dir.mkdir(parents=True, exist_ok=True)
        (self.watchdog_dir / "active").mkdir(exist_ok=True)
        (self.watchdog_dir / "completed").mkdir(exist_ok=True)
        (self.watchdog_dir / "orphaned").mkdir(exist_ok=True)

    def register_spawn(
        self,
        agent_id: str,
        building: str,
        ticket_id: Optional[str] = None,
        expected_ttl_seconds: int = DEFAULT_TTL_SECONDS,
        metadata: Optional[dict] = None,
    ) -> TrackedAgent:
        """
        Register a newly spawned agent.

        Must be called immediately after spawn to start tracking.
        """
        agent = TrackedAgent(
            agent_id=agent_id,
            building=building,
            ticket_id=ticket_id,
            state=AgentState.SPAWNED,
            spawned_at=datetime.now(timezone.utc),
            expected_ttl_seconds=expected_ttl_seconds,
            metadata=metadata or {},
        )

        self._save_agent(agent, "active")
        self.logger.info(
            f"Registered spawn: {agent_id} for {building} (TTL: {expected_ttl_seconds}s)"
        )
        return agent

    def record_initial_heartbeat(self, agent_id: str) -> bool:
        """
        Record that an agent sent its initial heartbeat.

        Must be called within initial_heartbeat_seconds of spawn.
        """
        agent = self._load_agent(agent_id)
        if agent is None:
            self.logger.warning(f"Unknown agent heartbeat: {agent_id}")
            return False

        if agent.state != AgentState.SPAWNED:
            # Already received initial heartbeat or in terminal state
            if agent.state == AgentState.ACTIVE:
                # Update last heartbeat time
                agent.last_heartbeat_at = datetime.now(timezone.utc)
                self._save_agent(agent, "active")
            return True

        now = datetime.now(timezone.utc)
        agent.initial_heartbeat_at = now
        agent.last_heartbeat_at = now
        agent.state = AgentState.ACTIVE
        self._save_agent(agent, "active")

        self.logger.info(f"Initial heartbeat received: {agent_id}")
        return True

    def record_heartbeat(self, agent_id: str) -> bool:
        """Record a heartbeat from an active agent."""
        agent = self._load_agent(agent_id)
        if agent is None:
            return False

        if agent.state == AgentState.SPAWNED:
            # This is the initial heartbeat
            return self.record_initial_heartbeat(agent_id)

        if agent.state != AgentState.ACTIVE:
            return False

        agent.last_heartbeat_at = datetime.now(timezone.utc)
        self._save_agent(agent, "active")
        return True

    def record_completion(
        self,
        agent_id: str,
        success: bool = True,
        error_message: Optional[str] = None,
    ) -> bool:
        """Record that an agent completed its work."""
        agent = self._load_agent(agent_id)
        if agent is None:
            return False

        now = datetime.now(timezone.utc)
        agent.completed_at = now
        agent.state = AgentState.COMPLETED if success else AgentState.FAILED
        agent.error_message = error_message

        # Move to completed directory
        self._remove_agent(agent_id, "active")
        self._save_agent(agent, "completed")

        self.logger.info(f"Agent completed: {agent_id} (success={success})")
        return True

    def check_orphans(self) -> list[TrackedAgent]:
        """
        Check for orphaned agents (never received initial heartbeat).

        Returns list of orphaned agents that need attention.
        """
        orphans = []
        now = datetime.now(timezone.utc)
        cutoff = timedelta(seconds=self.initial_heartbeat_seconds)

        active_dir = self.watchdog_dir / "active"
        for agent_file in active_dir.glob("*.json"):
            try:
                agent = TrackedAgent.from_dict(json.loads(agent_file.read_text()))

                # Check for agents still in SPAWNED state past initial heartbeat deadline
                if agent.state == AgentState.SPAWNED:
                    if now - agent.spawned_at > cutoff:
                        agent.state = AgentState.ORPHANED
                        orphans.append(agent)

                        # Move to orphaned directory
                        self._remove_agent(agent.agent_id, "active")
                        self._save_agent(agent, "orphaned")

                        self.logger.warning(f"Orphaned agent detected: {agent.agent_id}")

            except Exception as e:
                self.logger.warning(f"Error checking agent {agent_file}: {e}")

        return orphans

    def check_timeouts(self) -> list[TrackedAgent]:
        """
        Check for agents that exceeded their expected TTL.

        Returns list of timed-out agents.
        """
        timeouts = []
        now = datetime.now(timezone.utc)

        active_dir = self.watchdog_dir / "active"
        for agent_file in active_dir.glob("*.json"):
            try:
                agent = TrackedAgent.from_dict(json.loads(agent_file.read_text()))

                if agent.state == AgentState.ACTIVE:
                    ttl = timedelta(seconds=agent.expected_ttl_seconds)
                    if now - agent.spawned_at > ttl:
                        agent.state = AgentState.TIMEOUT
                        timeouts.append(agent)

                        # Move to orphaned directory
                        self._remove_agent(agent.agent_id, "active")
                        self._save_agent(agent, "orphaned")

                        self.logger.warning(f"Agent timeout: {agent.agent_id}")

            except Exception as e:
                self.logger.warning(f"Error checking agent {agent_file}: {e}")

        return timeouts

    def escalate_to_sweeper(self, agents: list[TrackedAgent]):
        """
        Escalate orphaned/timed-out agents to Street Sweeper.

        Creates health alerts for investigation.
        """
        sweeper_dir = Path.home() / ".autonomous" / "paradise-city" / "streetsweeper" / "alerts"
        sweeper_dir.mkdir(parents=True, exist_ok=True)

        for agent in agents:
            alert = {
                "type": "orphaned_agent" if agent.state == AgentState.ORPHANED else "agent_timeout",
                "severity": "high",
                "agent_id": agent.agent_id,
                "building": agent.building,
                "ticket_id": agent.ticket_id,
                "spawned_at": agent.spawned_at.isoformat(),
                "state": agent.state.value,
                "detected_at": datetime.now(timezone.utc).isoformat(),
            }

            alert_file = sweeper_dir / f"{agent.agent_id}.json"
            alert_file.write_text(json.dumps(alert, indent=2))
            self.logger.info(f"Escalated to Street Sweeper: {agent.agent_id}")

    def get_stats(self) -> dict:
        """Get watchdog statistics."""
        stats = {
            "active": {"spawned": 0, "active": 0, "total": 0},
            "completed": {"completed": 0, "failed": 0, "total": 0},
            "orphaned": {"orphaned": 0, "timeout": 0, "total": 0},
            "by_building": {},
        }

        for subdir in ["active", "completed", "orphaned"]:
            dir_path = self.watchdog_dir / subdir
            for agent_file in dir_path.glob("*.json"):
                try:
                    agent = TrackedAgent.from_dict(json.loads(agent_file.read_text()))
                    state_key = agent.state.value
                    if state_key in stats[subdir]:
                        stats[subdir][state_key] += 1
                    stats[subdir]["total"] += 1

                    # Count by building
                    if agent.building not in stats["by_building"]:
                        stats["by_building"][agent.building] = {
                            "active": 0,
                            "completed": 0,
                            "failed": 0,
                        }
                    if agent.state == AgentState.ACTIVE or agent.state == AgentState.SPAWNED:
                        stats["by_building"][agent.building]["active"] += 1
                    elif agent.state == AgentState.COMPLETED:
                        stats["by_building"][agent.building]["completed"] += 1
                    else:
                        stats["by_building"][agent.building]["failed"] += 1

                except Exception:
                    continue

        return stats

    def _save_agent(self, agent: TrackedAgent, subdir: str):
        """Save agent to a subdirectory."""
        dir_path = self.watchdog_dir / subdir
        dir_path.mkdir(exist_ok=True)
        file_path = dir_path / f"{agent.agent_id}.json"
        file_path.write_text(json.dumps(agent.to_dict(), indent=2))

    def _load_agent(self, agent_id: str) -> Optional[TrackedAgent]:
        """Load an agent from any subdirectory."""
        for subdir in ["active", "completed", "orphaned"]:
            file_path = self.watchdog_dir / subdir / f"{agent_id}.json"
            if file_path.exists():
                try:
                    return TrackedAgent.from_dict(json.loads(file_path.read_text()))
                except Exception:
                    continue
        return None

    def _remove_agent(self, agent_id: str, subdir: str):
        """Remove agent file from a subdirectory."""
        file_path = self.watchdog_dir / subdir / f"{agent_id}.json"
        if file_path.exists():
            file_path.unlink()


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Immigration Agent Watchdog")
    parser.add_argument("command", choices=["check", "stats", "cleanup"], help="Watchdog command")
    parser.add_argument("--escalate", action="store_true", help="Escalate issues to Street Sweeper")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    watchdog = AgentWatchdog()

    if args.command == "check":
        orphans = watchdog.check_orphans()
        timeouts = watchdog.check_timeouts()

        print(f"Orphaned agents: {len(orphans)}")
        for agent in orphans:
            print(f"  - {agent.agent_id} ({agent.building})")

        print(f"Timed-out agents: {len(timeouts)}")
        for agent in timeouts:
            print(f"  - {agent.agent_id} ({agent.building})")

        if args.escalate and (orphans or timeouts):
            watchdog.escalate_to_sweeper(orphans + timeouts)
            print("Escalated to Street Sweeper")

    elif args.command == "stats":
        stats = watchdog.get_stats()
        print(json.dumps(stats, indent=2))

    elif args.command == "cleanup":
        # Clean up old completed/orphaned agents
        for subdir in ["completed", "orphaned"]:
            dir_path = watchdog.watchdog_dir / subdir
            count = 0
            for agent_file in dir_path.glob("*.json"):
                # Keep files less than 24 hours old
                if (
                    datetime.now(timezone.utc)
                    - datetime.fromtimestamp(agent_file.stat().st_mtime, tz=timezone.utc)
                ) > timedelta(hours=24):
                    agent_file.unlink()
                    count += 1
            print(f"Cleaned up {count} old files from {subdir}/")


if __name__ == "__main__":
    main()
