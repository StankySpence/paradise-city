#!/usr/bin/env python3
"""Station Worker Base - Abstract base for all station workers."""

import json
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

FACTORY_ROOT = Path.home() / ".autonomous" / "factory"
HEALTH_DIR = FACTORY_ROOT / "health"
TICKETS_DIR = FACTORY_ROOT / "tickets"


@dataclass
class WorkResult:
    """Result of station work."""

    success: bool
    output: str
    artifacts: list[str]
    error: Optional[str] = None
    duration_seconds: float = 0.0
    cost_dollars: float = 0.0


class StationWorker(ABC):
    """
    Base class for station workers.

    Station workers process tickets assigned to their station type.
    Each worker runs a claim-process-release cycle.
    """

    def __init__(self, station_name: str, worker_id: str):
        """
        Initialize a station worker.

        Args:
            station_name: Name of the station (builder, verifier, etc.)
            worker_id: Unique identifier for this worker instance
        """
        self.station_name = station_name
        self.worker_id = worker_id
        self.heartbeat_interval = 30
        self._last_heartbeat = 0

    def heartbeat(self) -> None:
        """Send heartbeat to indicate worker is alive."""
        now = time.time()
        if now - self._last_heartbeat < self.heartbeat_interval:
            return

        HEALTH_DIR.mkdir(parents=True, exist_ok=True)
        hb_file = HEALTH_DIR / f"{self.worker_id}.json"
        hb_file.write_text(
            json.dumps(
                {
                    "worker_id": self.worker_id,
                    "station": self.station_name,
                    "last_beat": datetime.now().isoformat(),
                    "status": "active",
                },
                indent=2,
            )
        )
        self._last_heartbeat = now

    def claim_ticket(self, ticket_id: str) -> Optional[dict]:
        """
        Claim a ticket for processing.

        Args:
            ticket_id: ID of ticket to claim

        Returns:
            Ticket data if claimed, None if already claimed or wrong station
        """
        active_path = TICKETS_DIR / "active" / f"{ticket_id}.json"
        if not active_path.exists():
            return None

        ticket_data = json.loads(active_path.read_text())

        # Check if already claimed by another worker
        if ticket_data.get("claimed_by") and ticket_data.get("claimed_by") != self.worker_id:
            return None

        # Check if this ticket is for our station
        if ticket_data.get("station") != self.station_name:
            return None

        # Claim the ticket
        ticket_data["claimed_by"] = self.worker_id
        ticket_data["claimed_at"] = datetime.now().isoformat()
        ticket_data["status"] = "active"
        active_path.write_text(json.dumps(ticket_data, indent=2))
        return ticket_data

    def release_ticket(self, ticket_id: str, result: WorkResult) -> None:
        """
        Release a ticket after processing.

        Args:
            ticket_id: ID of ticket to release
            result: Result of processing
        """
        active_path = TICKETS_DIR / "active" / f"{ticket_id}.json"
        if not active_path.exists():
            return

        ticket_data = json.loads(active_path.read_text())
        ticket_data["completed_at"] = datetime.now().isoformat()
        ticket_data["work_result"] = {
            "success": result.success,
            "output": result.output,
            "artifacts": result.artifacts,
            "error": result.error,
            "duration_seconds": result.duration_seconds,
            "cost_dollars": result.cost_dollars,
        }

        # Move to success or failed plates
        if result.success:
            dest_dir = FACTORY_ROOT / "plates" / "success"
            ticket_data["status"] = "complete"
        else:
            dest_dir = FACTORY_ROOT / "plates" / "failed"
            ticket_data["status"] = "failed"

        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_path = dest_dir / f"{ticket_id}.json"
        dest_path.write_text(json.dumps(ticket_data, indent=2))
        active_path.unlink()

    @abstractmethod
    def process(self, ticket_data: dict) -> WorkResult:
        """
        Process a ticket.

        Subclasses must implement this method to handle
        the actual work for their station type.

        Args:
            ticket_data: The ticket data to process

        Returns:
            WorkResult with success/failure and output
        """
        pass

    def run_once(self) -> bool:
        """
        Check for and process one ticket.

        Returns:
            True if work was done, False otherwise
        """
        self.heartbeat()

        active_dir = TICKETS_DIR / "active"
        if not active_dir.exists():
            return False

        # Look for tickets assigned to our station
        for ticket_file in active_dir.glob("*.json"):
            ticket_data = json.loads(ticket_file.read_text())

            # Skip if not our station
            if ticket_data.get("station") != self.station_name:
                continue

            # Skip if claimed by another worker
            claimed_by = ticket_data.get("claimed_by")
            if claimed_by and claimed_by != self.worker_id:
                continue

            ticket_id = ticket_data["id"]

            # Try to claim
            claimed = self.claim_ticket(ticket_id)
            if not claimed:
                continue

            # Process the ticket
            start_time = time.time()
            try:
                result = self.process(claimed)
                result.duration_seconds = time.time() - start_time
            except Exception as e:
                result = WorkResult(
                    success=False,
                    output="",
                    artifacts=[],
                    error=str(e),
                    duration_seconds=time.time() - start_time,
                )

            # Release the ticket
            self.release_ticket(ticket_id, result)
            return True

        return False

    def run(self, interval: int = 5, max_iterations: Optional[int] = None) -> None:
        """
        Run the worker continuously.

        Args:
            interval: Seconds between checks when idle
            max_iterations: Max iterations before stopping (None = forever)
        """
        print(f"{self.station_name} worker {self.worker_id} starting...")
        iterations = 0

        while True:
            did_work = self.run_once()

            iterations += 1
            if max_iterations and iterations >= max_iterations:
                print(f"Reached max iterations ({max_iterations})")
                break

            if not did_work:
                time.sleep(interval)
