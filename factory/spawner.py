#!/usr/bin/env python3
"""
Factory Worker Spawner - Spawn Claude Code agents for ticket execution.

This module provides the capability to actually spawn Claude Code processes
to execute work items, rather than just creating handoff documents.

Architecture:
    Factory Daemon
        ↓
    Spawner.spawn_worker()
        ↓
    Claude Code subprocess with:
        - Handoff document as context
        - Building charter as system prompt
        - TimeKeeper tracking
        - Heartbeat monitoring

Usage:
    from factory.spawner import Spawner, spawn_for_ticket

    spawner = Spawner()
    process_id = await spawner.spawn_worker(ticket_data, building="factory")
"""

import asyncio
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

# Paths
FACTORY_ROOT = Path.home() / ".autonomous" / "factory"
SPAWNER_LOG = FACTORY_ROOT / "spawner.log"
ACTIVE_WORKERS = FACTORY_ROOT / "workers"
HEALTH_DIR = FACTORY_ROOT / "health"


@dataclass
class SpawnedWorker:
    """Information about a spawned worker."""
    worker_id: str
    ticket_id: str
    building: str
    process_id: int
    started_at: datetime
    handoff_path: Path
    status: str = "running"

    def to_dict(self) -> dict:
        return {
            "worker_id": self.worker_id,
            "ticket_id": self.ticket_id,
            "building": self.building,
            "process_id": self.process_id,
            "started_at": self.started_at.isoformat(),
            "handoff_path": str(self.handoff_path),
            "status": self.status,
        }


class Spawner:
    """
    Spawns Claude Code agents as subprocesses to execute tickets.

    Integrates with:
    - Academy staffing for agent configuration
    - Building charters for context
    - TimeKeeper for duration tracking
    - Heartbeat monitoring for health
    """

    def __init__(self):
        self.active_workers: dict[str, SpawnedWorker] = {}
        ACTIVE_WORKERS.mkdir(parents=True, exist_ok=True)
        self._load_active_workers()

    def _load_active_workers(self):
        """Load active workers from disk."""
        for worker_file in ACTIVE_WORKERS.glob("*.json"):
            try:
                data = json.loads(worker_file.read_text())
                worker = SpawnedWorker(
                    worker_id=data["worker_id"],
                    ticket_id=data["ticket_id"],
                    building=data["building"],
                    process_id=data["process_id"],
                    started_at=datetime.fromisoformat(data["started_at"]),
                    handoff_path=Path(data["handoff_path"]),
                    status=data.get("status", "unknown"),
                )
                # Check if process is still running
                if self._is_process_alive(worker.process_id):
                    self.active_workers[worker.worker_id] = worker
                else:
                    worker.status = "terminated"
                    worker_file.unlink()
            except (json.JSONDecodeError, KeyError):
                pass

    def _is_process_alive(self, pid: int) -> bool:
        """Check if a process is still running."""
        try:
            os.kill(pid, 0)
            return True
        except (ProcessLookupError, PermissionError):
            return False

    def _get_claude_code_path(self) -> Optional[str]:
        """Find the Claude Code CLI binary."""
        # Check common locations
        paths = [
            shutil.which("claude"),
            Path.home() / ".claude" / "bin" / "claude",
            "/usr/local/bin/claude",
        ]
        for path in paths:
            if path and Path(path).exists():
                return str(path)
        return None

    def _get_building_charter(self, building: str) -> Optional[str]:
        """Load building charter for context."""
        charter_paths = [
            Path(__file__).parent.parent / building / "PROTOCOL.md",
            Path(__file__).parent.parent / building / "CHARTER.md",
            Path.home() / ".autonomous" / "paradise-city" / building / "charter.md",
        ]
        for path in charter_paths:
            if path.exists():
                return path.read_text()
        return None

    def _create_worker_prompt(self, ticket_data: dict, handoff_path: Path,
                               building: str) -> str:
        """Create the prompt for the Claude Code worker."""
        ticket_id = ticket_data.get("id", "unknown")
        description = ticket_data.get("description", "")
        priority = ticket_data.get("priority", "P2")

        prompt = f"""You are a Paradise City worker executing ticket {ticket_id}.

## Task
{description}

## Priority
{priority}

## Instructions
1. Read the handoff document at: {handoff_path}
2. Execute the implementation described
3. Follow the building's protocol and success criteria
4. Report completion when done

## Handoff Document
{handoff_path.read_text() if handoff_path.exists() else "No handoff document found"}

Begin implementation now.
"""
        return prompt

    async def spawn_worker(
        self,
        ticket_data: dict,
        building: str = "factory",
        model: str = "sonnet",
        timeout_minutes: int = 30,
    ) -> Optional[SpawnedWorker]:
        """
        Spawn a Claude Code agent to work on a ticket.

        Args:
            ticket_data: The ticket to process
            building: Building the worker is assigned to
            model: Claude model to use (haiku, sonnet, opus)
            timeout_minutes: Maximum execution time

        Returns:
            SpawnedWorker if successful, None otherwise
        """
        claude_path = self._get_claude_code_path()
        if not claude_path:
            print("ERROR: Claude Code CLI not found")
            return None

        ticket_id = ticket_data.get("id", "unknown")
        worker_id = f"{building}-{ticket_id}-{datetime.now().strftime('%H%M%S')}"

        # Create handoff document
        handoff_dir = Path.home() / ".autonomous" / "thoughts" / "handoffs"
        handoff_dir.mkdir(parents=True, exist_ok=True)
        handoff_path = handoff_dir / f"HANDOFF-{ticket_id}.md"

        # If handoff doesn't exist, create a basic one
        if not handoff_path.exists():
            handoff_content = f"""# Handoff: {ticket_id}

## Goal
{ticket_data.get('description', 'No description')}

## Priority
{ticket_data.get('priority', 'P2')}

## Instructions
Execute the task described above.
Report completion when done.
"""
            handoff_path.write_text(handoff_content)

        # Create worker prompt
        prompt = self._create_worker_prompt(ticket_data, handoff_path, building)

        # Spawn Claude Code process
        try:
            # Use subprocess.Popen for non-blocking execution
            # Claude Code will run in its own process
            env = os.environ.copy()
            env["CLAUDE_TICKET_ID"] = ticket_id
            env["CLAUDE_BUILDING"] = building
            env["CLAUDE_WORKER_ID"] = worker_id

            # Build the command
            cmd = [
                claude_path,
                "--print",  # Non-interactive mode
                "--model", model,
                prompt,
            ]

            # Start the process
            process = subprocess.Popen(
                cmd,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=str(Path.home() / "DEV" / "paradise-city"),
            )

            worker = SpawnedWorker(
                worker_id=worker_id,
                ticket_id=ticket_id,
                building=building,
                process_id=process.pid,
                started_at=datetime.now(),
                handoff_path=handoff_path,
                status="running",
            )

            # Save worker state
            worker_file = ACTIVE_WORKERS / f"{worker_id}.json"
            worker_file.write_text(json.dumps(worker.to_dict(), indent=2))

            # Track in memory
            self.active_workers[worker_id] = worker

            # Create heartbeat
            self._update_heartbeat(worker)

            print(f"Spawned worker {worker_id} (PID: {process.pid})")
            return worker

        except Exception as e:
            print(f"ERROR spawning worker: {e}")
            return None

    def _update_heartbeat(self, worker: SpawnedWorker):
        """Update heartbeat for a worker."""
        HEALTH_DIR.mkdir(parents=True, exist_ok=True)
        hb_file = HEALTH_DIR / f"{worker.worker_id}.json"
        hb_file.write_text(json.dumps({
            "worker_id": worker.worker_id,
            "station": worker.building,
            "last_beat": datetime.now().isoformat(),
            "status": worker.status,
            "ticket_id": worker.ticket_id,
        }, indent=2))

    def check_worker(self, worker_id: str) -> Optional[str]:
        """
        Check the status of a worker.

        Returns:
            "running", "completed", "failed", or None if not found
        """
        if worker_id not in self.active_workers:
            return None

        worker = self.active_workers[worker_id]

        if self._is_process_alive(worker.process_id):
            return "running"
        else:
            # Process finished - check exit code
            worker.status = "completed"
            self._cleanup_worker(worker_id)
            return "completed"

    def terminate_worker(self, worker_id: str) -> bool:
        """Terminate a running worker."""
        if worker_id not in self.active_workers:
            return False

        worker = self.active_workers[worker_id]

        try:
            os.kill(worker.process_id, 15)  # SIGTERM
            worker.status = "terminated"
            self._cleanup_worker(worker_id)
            return True
        except ProcessLookupError:
            self._cleanup_worker(worker_id)
            return True
        except Exception:
            return False

    def _cleanup_worker(self, worker_id: str):
        """Clean up worker state."""
        if worker_id in self.active_workers:
            worker = self.active_workers[worker_id]

            # Update heartbeat to terminated
            HEALTH_DIR.mkdir(parents=True, exist_ok=True)
            hb_file = HEALTH_DIR / f"{worker.worker_id}.json"
            hb_file.write_text(json.dumps({
                "worker_id": worker.worker_id,
                "station": worker.building,
                "last_beat": datetime.now().isoformat(),
                "status": "terminated",
                "terminated_at": datetime.now().isoformat(),
                "termination_reason": "completed" if worker.status == "completed" else "manual",
            }, indent=2))

            # Remove from active
            worker_file = ACTIVE_WORKERS / f"{worker_id}.json"
            if worker_file.exists():
                worker_file.unlink()

            del self.active_workers[worker_id]

    def list_workers(self) -> list[SpawnedWorker]:
        """List all active workers."""
        # Refresh status
        for worker_id in list(self.active_workers.keys()):
            self.check_worker(worker_id)
        return list(self.active_workers.values())

    def status(self) -> dict:
        """Get spawner status."""
        workers = self.list_workers()
        return {
            "active_workers": len(workers),
            "workers": [w.to_dict() for w in workers],
            "claude_available": self._get_claude_code_path() is not None,
        }


# Convenience functions
_spawner: Optional[Spawner] = None


def get_spawner() -> Spawner:
    """Get the global spawner instance."""
    global _spawner
    if _spawner is None:
        _spawner = Spawner()
    return _spawner


async def spawn_for_ticket(ticket_data: dict, building: str = "factory") -> Optional[SpawnedWorker]:
    """Spawn a worker for a ticket."""
    return await get_spawner().spawn_worker(ticket_data, building)


def main():
    """CLI for spawner."""
    import argparse

    parser = argparse.ArgumentParser(description="Factory Worker Spawner")
    parser.add_argument("command", choices=["status", "list", "spawn", "terminate"])
    parser.add_argument("--ticket-id", help="Ticket ID for spawn command")
    parser.add_argument("--worker-id", help="Worker ID for terminate command")
    parser.add_argument("--building", default="factory", help="Building for spawn")

    args = parser.parse_args()

    spawner = Spawner()

    if args.command == "status":
        status = spawner.status()
        print(f"Claude available: {status['claude_available']}")
        print(f"Active workers: {status['active_workers']}")

    elif args.command == "list":
        workers = spawner.list_workers()
        if not workers:
            print("No active workers")
        else:
            for w in workers:
                print(f"  {w.worker_id}: {w.status} (PID {w.process_id})")

    elif args.command == "spawn":
        if not args.ticket_id:
            print("ERROR: --ticket-id required")
            sys.exit(1)

        # Create minimal ticket data
        ticket_data = {"id": args.ticket_id, "description": "Manual spawn test"}
        worker = asyncio.run(spawner.spawn_worker(ticket_data, args.building))
        if worker:
            print(f"Spawned: {worker.worker_id}")
        else:
            print("Failed to spawn worker")

    elif args.command == "terminate":
        if not args.worker_id:
            print("ERROR: --worker-id required")
            sys.exit(1)

        if spawner.terminate_worker(args.worker_id):
            print(f"Terminated: {args.worker_id}")
        else:
            print(f"Failed to terminate: {args.worker_id}")


if __name__ == "__main__":
    main()
