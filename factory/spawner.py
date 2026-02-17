#!/usr/bin/env python3
"""
Factory Worker Spawner - Spawn Claude Code agents for ticket execution.

DEPRECATED: This module is used internally by Immigration's spawn_interface.
External callers should use immigration.spawn_interface instead:

    from immigration.spawn_interface import request_spawn, SpawnRequest

    request = SpawnRequest(
        ticket_id="TKT-123",
        description="Task description",
        building="factory",
    )
    result = await request_spawn(request)

The Immigration spawn interface wraps this module and adds:
- Grid event publishing for observability
- Spawn tracking and metrics
- Unified interface for all buildings

This module provides the low-level capability to spawn Claude Code processes
to execute work items, rather than just creating handoff documents.

Architecture:
    Factory Daemon
        ↓
    immigration.spawn_interface.request_spawn()
        ↓
    factory.spawner.Spawner.spawn_worker()  (internal)
        ↓
    Claude Code subprocess with:
        - Handoff document as context
        - Building charter as system prompt
        - TimeKeeper tracking
        - Heartbeat monitoring

Internal usage only:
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
import warnings
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from core.schemas import TicketPayload
from core.security import PathValidationError, validate_identifier, validate_path
from immigration.charter import BuildingCharter, load_charter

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

    DEPRECATED: External callers should use immigration.spawn_interface instead.
    This class is now internal implementation detail used by Immigration.

    Integrates with:
    - Immigration for agent lifecycle
    - Building charters for context
    - Infrastructure briefing for pre-spawn context
    - TimeKeeper for duration tracking
    - Heartbeat monitoring for health
    """

    def __init__(self, _internal_call: bool = False):
        if not _internal_call:
            warnings.warn(
                "Direct use of factory.spawner.Spawner is deprecated. "
                "Use immigration.spawn_interface.request_spawn() instead.",
                DeprecationWarning,
                stacklevel=2,
            )
        self.active_workers: dict[str, SpawnedWorker] = {}
        self._briefing_assembler = None
        ACTIVE_WORKERS.mkdir(parents=True, exist_ok=True)
        self._load_active_workers()

    @property
    def briefing_assembler(self):
        """Lazy-load BriefingAssembler from infrastructure."""
        if self._briefing_assembler is None:
            try:
                from infrastructure.briefing import BriefingAssembler

                self._briefing_assembler = BriefingAssembler()
            except ImportError:
                pass
        return self._briefing_assembler

    def _assemble_briefing(self, building: str, ticket_data: dict) -> str:
        """Assemble a real briefing from infrastructure, fallback to default."""
        if self.briefing_assembler is None:
            return "Standard briefing"

        try:
            task_context = {
                "ticket_id": ticket_data.get("id", "unknown"),
                "description": ticket_data.get("description", ""),
                "priority": ticket_data.get("priority", "P2"),
            }
            packet = self.briefing_assembler.assemble(
                agent_type="worker",
                building=building,
                task_context=task_context,
                max_tokens=500,
            )
            return self.briefing_assembler.to_prompt(packet)
        except Exception:
            return "Standard briefing"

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

    def _build_system_prompt(
        self,
        charter: BuildingCharter,
        ticket_id: str,
        ticket_description: str,
        priority: str,
        briefing: str,
    ) -> str:
        """Build charter-injected system prompt for agent."""
        responsibilities = (
            "\n".join(f"- {r}" for r in charter.responsibilities) or "- Execute assigned tasks"
        )
        integrations = ", ".join(charter.allowed_integrations) or "None specified"
        tools = "\n".join(f"- {t}" for t in charter.allowed_tools) or "- Standard tools"
        anti_patterns = (
            "\n".join(f"- DO NOT: {p}" for p in charter.anti_patterns) or "- None specified"
        )

        return f"""# {charter.building.upper()} SPECIALIST AGENT

## Your Identity
**Building:** {charter.building}
**Purpose:** {charter.purpose}
**Expertise:** {charter.expertise}
**Charter Version:** {charter.version}

## Your Responsibilities
{responsibilities}

## Allowed Integrations
{integrations}

## Available Tools
{tools}

## FORBIDDEN (Anti-Patterns)
{anti_patterns}

## Pre-Work Briefing
{briefing}

## Current Task
**Ticket:** {ticket_id}
**Priority:** {priority}

### Description
{ticket_description}

Execute as a skilled {charter.building} specialist. Follow your charter strictly.
"""

    def _create_worker_prompt(self, ticket_data: dict, handoff_path: Path, building: str) -> str:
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

        # SECURITY: Validate ticket ID format (TKT-123 or legacy 12-char hex)
        raw_id = ticket_data.get("id", "unknown")
        try:
            ticket_id = validate_identifier(raw_id, pattern=r"^TKT-\d+$")
        except ValueError:
            # Try legacy hex format for backwards compatibility
            try:
                ticket_id = validate_identifier(raw_id, pattern=r"^[a-f0-9]{12}$")
            except ValueError:
                print(f"ERROR: Invalid ticket ID format: {raw_id}")
                return None

        # SECURITY: Validate full ticket
        try:
            validated = TicketPayload(
                id=ticket_id,
                description=ticket_data.get("description", ""),
                priority=ticket_data.get("priority", "P2"),
                building=building,
            )
        except ValueError as e:
            print(f"ERROR: Invalid ticket: {e}")
            return None

        worker_id = f"{building}-{ticket_id}-{datetime.now().strftime('%H%M%S')}"

        # Create handoff document
        handoff_dir = Path.home() / ".autonomous" / "thoughts" / "handoffs"
        handoff_dir.mkdir(parents=True, exist_ok=True)
        handoff_path = handoff_dir / f"HANDOFF-{ticket_id}.md"

        # SECURITY: Validate handoff path is within allowed directories
        try:
            validate_path(handoff_path)
        except PathValidationError as e:
            print(f"ERROR: Invalid handoff path: {e}")
            return None

        # If handoff doesn't exist, create a basic one
        if not handoff_path.exists():
            handoff_content = f"""# Handoff: {ticket_id}

## Goal
{ticket_data.get("description", "No description")}

## Priority
{ticket_data.get("priority", "P2")}

## Instructions
Execute the task described above.
Report completion when done.
"""
            handoff_path.write_text(handoff_content)

        # Load building charter
        charter = load_charter(building)

        # Build system prompt with charter injection
        system_prompt = self._build_system_prompt(
            charter=charter,
            ticket_id=validated.id,
            ticket_description=validated.description,
            priority=validated.priority,
            briefing=self._assemble_briefing(building, ticket_data),
        )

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
                "--model",
                model,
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
        hb_file.write_text(
            json.dumps(
                {
                    "worker_id": worker.worker_id,
                    "station": worker.building,
                    "last_beat": datetime.now().isoformat(),
                    "status": worker.status,
                    "ticket_id": worker.ticket_id,
                },
                indent=2,
            )
        )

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
            # Process finished - record completion and cleanup
            worker.status = "completed"

            # Record completion through lifecycle
            self._record_worker_completion(worker, success=True)

            self._cleanup_worker(worker_id)
            return "completed"

    def _record_worker_completion(
        self,
        worker: SpawnedWorker,
        success: bool,
        error: Optional[str] = None,
    ) -> None:
        """Record worker completion through lifecycle orchestrator."""
        try:
            from factory.lifecycle import LifecycleOrchestrator, SpawnContext

            # Reconstruct SpawnContext from worker info
            # Note: This is minimal context; ideally we'd store full context
            ctx = SpawnContext(
                agent_id=worker.worker_id,
                building=worker.building,
                ticket_id=worker.ticket_id,
                ticket_description="",  # Not stored in worker
                priority="P2",  # Default
                charter_prompt="",
                briefing="",
                memory_context="",
                shift_context="",
            )

            duration = (datetime.now() - worker.started_at).total_seconds()

            lifecycle = LifecycleOrchestrator()
            lifecycle.record_completion(
                ctx=ctx,
                success=success,
                summary="Task completed" if success else "Task failed",
                error=error,
                duration_seconds=duration,
            )
        except Exception as e:
            # Log but don't fail cleanup
            print(f"Warning: Failed to record completion: {e}")

    def terminate_worker(self, worker_id: str, reason: str = "manual") -> bool:
        """Terminate a running worker."""
        if worker_id not in self.active_workers:
            return False

        worker = self.active_workers[worker_id]

        try:
            os.kill(worker.process_id, 15)  # SIGTERM
            worker.status = "terminated"

            # Record as failed completion
            self._record_worker_completion(
                worker,
                success=False,
                error=f"Worker terminated: {reason}",
            )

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
            hb_file.write_text(
                json.dumps(
                    {
                        "worker_id": worker.worker_id,
                        "station": worker.building,
                        "last_beat": datetime.now().isoformat(),
                        "status": "terminated",
                        "terminated_at": datetime.now().isoformat(),
                        "termination_reason": "completed"
                        if worker.status == "completed"
                        else "manual",
                    },
                    indent=2,
                )
            )

            # Remove from active
            worker_file = ACTIVE_WORKERS / f"{worker_id}.json"
            if worker_file.exists():
                worker_file.unlink()

            del self.active_workers[worker_id]

    def _on_task_complete(self, ticket_id: str, result: dict, building: str) -> None:
        """Record learnings from completed task."""
        try:
            from memory.v2 import Memory

            memory = Memory()
        except ImportError:
            return  # Memory not available

        try:
            if result.get("success"):
                memory.add(
                    content=f"Completed {ticket_id}: {result.get('summary', 'No summary')}",
                    metadata={
                        "building": building,
                        "type": "pattern",
                        "status": "success",
                        "source": f"ticket:{ticket_id}",
                    },
                )
            else:
                memory.add(
                    content=f"Failed {ticket_id}: {result.get('error', 'Unknown error')}",
                    metadata={
                        "building": building,
                        "type": "pitfall",
                        "status": "error",
                        "source": f"ticket:{ticket_id}",
                    },
                )
        except Exception:
            pass  # Graceful degradation - don't fail on memory errors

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
