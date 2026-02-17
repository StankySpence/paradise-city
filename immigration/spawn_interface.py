#!/usr/bin/env python3
"""
Immigration Spawn Interface

Clean interface for Factory (and other buildings) to request agent spawns.
Immigration owns the agent lifecycle - this is the single entry point for spawning.

The Factory daemon routes tickets to stations, then calls this interface to
actually spawn an agent to execute the work.

Usage:
    from immigration.spawn_interface import request_spawn, SpawnRequest, SpawnResult

    request = SpawnRequest(
        ticket_id="TKT-123",
        description="Implement feature X",
        building="factory",
        priority="P1",
    )
    result = await request_spawn(request)
    if result.success:
        print(f"Spawned worker {result.worker_id}")
"""

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

# Import the existing spawner - we delegate to it, not replace it
from factory.spawner import SpawnedWorker, Spawner

# Import charter loading
from immigration.charter import load_charter

# Import Grid for event publishing
try:
    from controltower.grid import GridEvent, get_grid

    GRID_AVAILABLE = True
except ImportError:
    GRID_AVAILABLE = False
    get_grid = None

# Import Governor for token budget checks
try:
    from controltower.governor.governor import Governor

    _governor: Optional["Governor"] = None

    def _get_governor() -> "Governor":
        global _governor
        if _governor is None:
            _governor = Governor()
        return _governor

    GOVERNOR_AVAILABLE = True
except ImportError:
    GOVERNOR_AVAILABLE = False
    _get_governor = None

logger = logging.getLogger(__name__)

# Paths for spawn tracking
SPAWN_STATE_DIR = Path.home() / ".autonomous" / "paradise-city" / "immigration" / "spawns"


@dataclass
class SpawnRequest:
    """Request to spawn an agent for ticket execution."""

    ticket_id: str
    description: str
    building: str
    priority: str = "P2"
    model: str = "sonnet"  # haiku, sonnet, opus
    timeout_minutes: int = 30
    context: dict = field(default_factory=dict)
    requestor: str = "factory"  # Which building requested the spawn
    token_budget: Optional[int] = None  # Max tokens for this spawn (None = unlimited)
    workflow_phase: Optional[str] = None  # planning, execution, validation


# Workflow phase detection keywords
_PLANNING_KEYWORDS = [
    "plan",
    "architect",
    "design",
    "decide",
    "synthesize",
    "research",
    "strategy",
    "analyze requirements",
    "define",
    "scope",
]
_VALIDATION_KEYWORDS = ["validate", "verify", "lint", "format", "check", "test", "review"]
_EXECUTION_KEYWORDS = ["implement", "execute", "code", "refactor", "fix", "build", "create"]


def _detect_workflow_phase(description: str) -> str:
    """
    Detect workflow phase from task description keywords.

    Args:
        description: Task description to analyze

    Returns:
        Detected phase: 'planning', 'execution', or 'validation'
    """
    desc_lower = description.lower()

    # Check planning keywords first (highest tier)
    for keyword in _PLANNING_KEYWORDS:
        if keyword in desc_lower:
            return "planning"

    # Check validation keywords (lowest tier)
    for keyword in _VALIDATION_KEYWORDS:
        if keyword in desc_lower:
            return "validation"

    # Check execution keywords
    for keyword in _EXECUTION_KEYWORDS:
        if keyword in desc_lower:
            return "execution"

    # Default to execution (balanced tier)
    return "execution"


@dataclass
class SpawnResult:
    """Result of a spawn request."""

    success: bool
    worker_id: Optional[str] = None
    process_id: Optional[int] = None
    error: Optional[str] = None
    started_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "worker_id": self.worker_id,
            "process_id": self.process_id,
            "error": self.error,
            "started_at": self.started_at.isoformat() if self.started_at else None,
        }


class SpawnManager:
    """
    Manages agent spawning for Paradise City.

    This is Immigration's primary interface for launching agents.
    Factory and other buildings request spawns through this manager.
    """

    def __init__(self):
        # Pass _internal_call=True to suppress deprecation warning
        # since we are the authorized wrapper for Spawner
        self._spawner = Spawner(_internal_call=True)
        SPAWN_STATE_DIR.mkdir(parents=True, exist_ok=True)
        self._spawn_count = 0

    async def spawn(self, request: SpawnRequest) -> SpawnResult:
        """
        Spawn an agent to execute a ticket.

        Args:
            request: SpawnRequest with ticket details

        Returns:
            SpawnResult indicating success/failure
        """
        logger.info(f"Spawn request: ticket={request.ticket_id} building={request.building}")

        # Auto-detect workflow phase if not provided
        workflow_phase = request.workflow_phase
        if not workflow_phase:
            workflow_phase = _detect_workflow_phase(request.description)
            logger.debug(f"Auto-detected workflow phase: {workflow_phase}")

        # Check token budget if specified
        if GOVERNOR_AVAILABLE and request.token_budget is not None:
            governor = _get_governor()
            result = governor.check_token_budget(
                ticket_id=request.ticket_id,
                token_budget=request.token_budget,
            )
            # Handle both old (3-tuple) and new (4-tuple) return values
            if len(result) == 4:
                allowed, message, tokens_used, remaining = result
            else:
                allowed, message, tokens_used = result
                remaining = 0
            if not allowed:
                logger.warning(f"Token budget check failed: {message}")
                return SpawnResult(success=False, error=message)
            logger.debug(f"Token budget check passed: {message}")

        # Verify building charter exists
        try:
            charter = load_charter(request.building)
            if not charter:
                logger.warning(f"No charter found for building {request.building}, using defaults")
        except Exception as e:
            logger.warning(f"Failed to load charter: {e}")

        # Build ticket data for spawner
        ticket_data = {
            "id": request.ticket_id,
            "description": request.description,
            "priority": request.priority,
            "building": request.building,
            "context": request.context,
        }

        # Delegate to the Spawner
        try:
            worker = await self._spawner.spawn_worker(
                ticket_data=ticket_data,
                building=request.building,
                model=request.model,
                timeout_minutes=request.timeout_minutes,
            )

            if worker:
                self._spawn_count += 1
                result = SpawnResult(
                    success=True,
                    worker_id=worker.worker_id,
                    process_id=worker.process_id,
                    started_at=worker.started_at,
                )

                # Publish spawn event to Grid
                await self._publish_spawn_event(request, worker)

                # Track spawn
                self._record_spawn(request, result)

                logger.info(f"Successfully spawned worker {worker.worker_id}")
                return result
            else:
                error = "Spawner returned None - check spawner logs"
                logger.error(error)
                return SpawnResult(success=False, error=error)

        except Exception as e:
            error = f"Spawn failed: {e}"
            logger.error(error)
            return SpawnResult(success=False, error=error)

    async def _publish_spawn_event(self, request: SpawnRequest, worker: SpawnedWorker):
        """Publish spawn event to Grid for observability."""
        if not GRID_AVAILABLE:
            return

        try:
            grid = get_grid()
            if grid:
                event_data = {
                    "worker_id": worker.worker_id,
                    "ticket_id": request.ticket_id,
                    "building": request.building,
                    "model": request.model,
                    "process_id": worker.process_id,
                    "requestor": request.requestor,
                }
                await grid.publish(
                    topic="immigration.agent.spawned",
                    data=event_data,
                    source="immigration",
                )
                logger.debug(f"Published spawn event for {worker.worker_id}")
        except Exception as e:
            logger.warning(f"Failed to publish spawn event: {e}")

    def _record_spawn(self, request: SpawnRequest, result: SpawnResult):
        """Record spawn for tracking and metrics."""
        record = {
            "ticket_id": request.ticket_id,
            "building": request.building,
            "model": request.model,
            "priority": request.priority,
            "requestor": request.requestor,
            "worker_id": result.worker_id,
            "process_id": result.process_id,
            "success": result.success,
            "timestamp": datetime.now().isoformat(),
        }

        # Append to daily spawn log
        log_file = SPAWN_STATE_DIR / f"spawns-{datetime.now().strftime('%Y-%m-%d')}.jsonl"
        with open(log_file, "a") as f:
            f.write(json.dumps(record) + "\n")

    def check_worker(self, worker_id: str) -> Optional[str]:
        """Check status of a spawned worker."""
        return self._spawner.check_worker(worker_id)

    def terminate_worker(self, worker_id: str) -> bool:
        """Terminate a running worker."""
        return self._spawner.terminate_worker(worker_id)

    def get_active_workers(self) -> list[dict]:
        """Get list of active workers."""
        return [w.to_dict() for w in self._spawner.active_workers.values()]


# Module-level singleton for easy access
_spawn_manager: Optional[SpawnManager] = None


def get_spawn_manager() -> SpawnManager:
    """Get or create the spawn manager singleton."""
    global _spawn_manager
    if _spawn_manager is None:
        _spawn_manager = SpawnManager()
    return _spawn_manager


async def request_spawn(request: SpawnRequest) -> SpawnResult:
    """
    Request an agent spawn.

    This is the main entry point for other buildings to spawn agents.

    Example:
        from immigration.spawn_interface import request_spawn, SpawnRequest

        request = SpawnRequest(
            ticket_id="TKT-123",
            description="Fix the bug",
            building="repairshop",
        )
        result = await request_spawn(request)
    """
    manager = get_spawn_manager()
    return await manager.spawn(request)


def get_spawn_status() -> dict:
    """Get spawn system status for health checks."""
    try:
        spawner = Spawner()
        status = spawner.status()
        return {
            "available": status.get("claude_available", False),
            "active_workers": status.get("active_workers", 0),
            "governor": GOVERNOR_AVAILABLE,
            "grid": GRID_AVAILABLE,
        }
    except Exception as e:
        return {
            "available": False,
            "active_workers": 0,
            "error": str(e),
        }


# Synchronous wrapper for non-async contexts
def request_spawn_sync(request: SpawnRequest) -> SpawnResult:
    """Synchronous wrapper for request_spawn."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # We're in an async context, create a new task
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, request_spawn(request))
                return future.result()
        else:
            return loop.run_until_complete(request_spawn(request))
    except RuntimeError:
        # No event loop, create one
        return asyncio.run(request_spawn(request))


# CLI for testing
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Immigration Spawn Interface")
    subparsers = parser.add_subparsers(dest="command")

    # spawn command
    spawn_parser = subparsers.add_parser("spawn", help="Spawn a test agent")
    spawn_parser.add_argument("--ticket", required=True, help="Ticket ID")
    spawn_parser.add_argument("--description", default="Test task", help="Task description")
    spawn_parser.add_argument("--building", default="factory", help="Target building")
    spawn_parser.add_argument("--model", default="haiku", help="Model to use")

    # status command
    status_parser = subparsers.add_parser("status", help="Show active workers")

    args = parser.parse_args()

    if args.command == "spawn":
        request = SpawnRequest(
            ticket_id=args.ticket,
            description=args.description,
            building=args.building,
            model=args.model,
        )
        result = request_spawn_sync(request)
        if result.success:
            print(f"Spawned worker: {result.worker_id} (PID: {result.process_id})")
        else:
            print(f"Spawn failed: {result.error}")

    elif args.command == "status":
        manager = get_spawn_manager()
        workers = manager.get_active_workers()
        if workers:
            print(f"Active workers: {len(workers)}")
            for w in workers:
                print(f"  - {w['worker_id']} ({w['status']})")
        else:
            print("No active workers")

    else:
        parser.print_help()
