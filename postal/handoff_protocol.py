#!/usr/bin/env python3
"""
Handoff Protocol - Building-to-Building Communication Mechanics

Gap 8.3: Define handoff mechanics
- Who initiates? (Sender initiates, dispatcher routes)
- How is context transferred? (Context bundled with handoff)
- What happens if receiver is busy? (Queue with backpressure)

This module defines the HandoffProtocol that governs all building-to-building
communication within Paradise City.

USAGE:
    from postal.handoff_protocol import HandoffProtocol, HandoffRequest, ReceiverStatus

    protocol = HandoffProtocol()

    # Check receiver availability before sending
    status = protocol.check_receiver("repairshop")
    if status.can_accept:
        handoff_id = protocol.initiate_handoff(request)
    else:
        # Handle busy receiver
        protocol.queue_for_retry(request, status.estimated_available_at)

    # Receiver acknowledges
    protocol.acknowledge_handoff(handoff_id)

    # Complete handoff
    protocol.complete_handoff(handoff_id, result)
"""

import json
import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Callable, Optional

# Configuration
HANDOFF_DIR = Path.home() / ".autonomous" / "paradise-city" / "postal" / "handoffs"
MAX_QUEUE_SIZE = 100  # Maximum pending handoffs per building
HANDOFF_TIMEOUT_SECONDS = 300  # 5 minutes to acknowledge
RETRY_DELAY_SECONDS = 30  # Wait before retrying busy receiver


class HandoffPhase(Enum):
    """Phases of a handoff lifecycle."""

    INITIATED = "initiated"  # Sender has started handoff
    ROUTED = "routed"  # Dispatcher has accepted and routed
    QUEUED = "queued"  # Waiting for receiver (receiver busy)
    ACKNOWLEDGED = "acknowledged"  # Receiver has acknowledged receipt
    PROCESSING = "processing"  # Receiver is working on it
    COMPLETED = "completed"  # Handoff completed successfully
    FAILED = "failed"  # Handoff failed
    TIMEOUT = "timeout"  # No acknowledgment within timeout
    REJECTED = "rejected"  # Receiver explicitly rejected


class ReceiverAvailability(Enum):
    """Receiver building availability status."""

    AVAILABLE = "available"  # Can accept immediately
    BUSY = "busy"  # Working, will accept when done
    OVERLOADED = "overloaded"  # Queue full, cannot accept
    UNAVAILABLE = "unavailable"  # Building is down/offline


@dataclass
class ReceiverStatus:
    """Status of a receiver building."""

    building: str
    availability: ReceiverAvailability
    queue_depth: int
    max_queue: int
    estimated_available_at: Optional[datetime] = None
    current_work: Optional[str] = None

    @property
    def can_accept(self) -> bool:
        """Whether the receiver can accept new handoffs."""
        return self.availability in (ReceiverAvailability.AVAILABLE, ReceiverAvailability.BUSY)

    def to_dict(self) -> dict:
        return {
            "building": self.building,
            "availability": self.availability.value,
            "queue_depth": self.queue_depth,
            "max_queue": self.max_queue,
            "can_accept": self.can_accept,
            "estimated_available_at": self.estimated_available_at.isoformat()
            if self.estimated_available_at
            else None,
            "current_work": self.current_work,
        }


@dataclass
class HandoffContext:
    """Context transferred with a handoff."""

    # Work context
    work_item_id: str
    work_type: str  # ticket, experiment, test, research, etc.
    priority: str  # P0, P1, P2, P3

    # Sender context
    source_building: str
    source_agent_id: Optional[str] = None
    sender_notes: Optional[str] = None

    # Historical context
    previous_handoffs: list[str] = field(default_factory=list)
    accumulated_context: dict = field(default_factory=dict)

    # Expectations
    expected_outcome: Optional[str] = None
    deadline: Optional[datetime] = None

    def to_dict(self) -> dict:
        return {
            "work_item_id": self.work_item_id,
            "work_type": self.work_type,
            "priority": self.priority,
            "source_building": self.source_building,
            "source_agent_id": self.source_agent_id,
            "sender_notes": self.sender_notes,
            "previous_handoffs": self.previous_handoffs,
            "accumulated_context": self.accumulated_context,
            "expected_outcome": self.expected_outcome,
            "deadline": self.deadline.isoformat() if self.deadline else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "HandoffContext":
        return cls(
            work_item_id=data["work_item_id"],
            work_type=data.get("work_type", "unknown"),
            priority=data.get("priority", "P2"),
            source_building=data["source_building"],
            source_agent_id=data.get("source_agent_id"),
            sender_notes=data.get("sender_notes"),
            previous_handoffs=data.get("previous_handoffs", []),
            accumulated_context=data.get("accumulated_context", {}),
            expected_outcome=data.get("expected_outcome"),
            deadline=datetime.fromisoformat(data["deadline"]) if data.get("deadline") else None,
        )


@dataclass
class HandoffRequest:
    """Request to initiate a handoff."""

    destination_building: str
    context: HandoffContext
    payload: dict
    callback_url: Optional[str] = None  # Where to send completion notification


@dataclass
class HandoffRecord:
    """Complete record of a handoff."""

    handoff_id: str
    phase: HandoffPhase
    source_building: str
    destination_building: str
    context: HandoffContext
    payload: dict

    # Timestamps
    initiated_at: datetime
    routed_at: Optional[datetime] = None
    acknowledged_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    # Result
    result: Optional[dict] = None
    error: Optional[str] = None

    # Retry tracking
    retry_count: int = 0
    last_retry_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        return {
            "handoff_id": self.handoff_id,
            "phase": self.phase.value,
            "source_building": self.source_building,
            "destination_building": self.destination_building,
            "context": self.context.to_dict(),
            "payload": self.payload,
            "initiated_at": self.initiated_at.isoformat(),
            "routed_at": self.routed_at.isoformat() if self.routed_at else None,
            "acknowledged_at": self.acknowledged_at.isoformat() if self.acknowledged_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "result": self.result,
            "error": self.error,
            "retry_count": self.retry_count,
            "last_retry_at": self.last_retry_at.isoformat() if self.last_retry_at else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "HandoffRecord":
        return cls(
            handoff_id=data["handoff_id"],
            phase=HandoffPhase(data["phase"]),
            source_building=data["source_building"],
            destination_building=data["destination_building"],
            context=HandoffContext.from_dict(data["context"]),
            payload=data.get("payload", {}),
            initiated_at=datetime.fromisoformat(data["initiated_at"]),
            routed_at=datetime.fromisoformat(data["routed_at"]) if data.get("routed_at") else None,
            acknowledged_at=datetime.fromisoformat(data["acknowledged_at"])
            if data.get("acknowledged_at")
            else None,
            completed_at=datetime.fromisoformat(data["completed_at"])
            if data.get("completed_at")
            else None,
            result=data.get("result"),
            error=data.get("error"),
            retry_count=data.get("retry_count", 0),
            last_retry_at=datetime.fromisoformat(data["last_retry_at"])
            if data.get("last_retry_at")
            else None,
        )


class HandoffProtocol:
    """
    Governs building-to-building handoff mechanics.

    Key decisions:
    1. SENDER INITIATES: The sending building creates the handoff request
    2. DISPATCHER ROUTES: Postal service validates route and queues delivery
    3. RECEIVER ACKNOWLEDGES: Receiving building must acknowledge within timeout
    4. BACKPRESSURE: Busy receivers queue handoffs; overloaded receivers reject

    The protocol ensures:
    - No lost handoffs (persistent state)
    - Context is preserved across handoff chains
    - Receivers can manage their load
    - Senders know handoff status
    """

    def __init__(
        self,
        handoff_dir: Optional[Path] = None,
        max_queue_size: int = MAX_QUEUE_SIZE,
        handoff_timeout: int = HANDOFF_TIMEOUT_SECONDS,
        logger: Optional[logging.Logger] = None,
    ):
        self.handoff_dir = handoff_dir or HANDOFF_DIR
        self.max_queue_size = max_queue_size
        self.handoff_timeout = handoff_timeout
        self.logger = logger or logging.getLogger("paradise.handoff_protocol")

        self._ensure_directories()
        self._lock = threading.Lock()

        # Building status cache
        self._receiver_status: dict[str, ReceiverStatus] = {}

        # Callbacks for handoff events
        self._on_handoff_received: dict[str, Callable] = {}

    def _ensure_directories(self):
        """Create required directories."""
        for subdir in ["initiated", "routed", "queued", "completed", "failed"]:
            (self.handoff_dir / subdir).mkdir(parents=True, exist_ok=True)

    def _generate_handoff_id(self) -> str:
        """Generate unique handoff ID."""
        import secrets

        now = datetime.now(timezone.utc)
        return f"HO-{now.strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(4)}"

    def _save_handoff(self, record: HandoffRecord):
        """Persist handoff record to appropriate directory."""
        phase_dir = {
            HandoffPhase.INITIATED: "initiated",
            HandoffPhase.ROUTED: "routed",
            HandoffPhase.QUEUED: "queued",
            HandoffPhase.ACKNOWLEDGED: "routed",  # Keep in routed until complete
            HandoffPhase.PROCESSING: "routed",
            HandoffPhase.COMPLETED: "completed",
            HandoffPhase.FAILED: "failed",
            HandoffPhase.TIMEOUT: "failed",
            HandoffPhase.REJECTED: "failed",
        }.get(record.phase, "initiated")

        file_path = self.handoff_dir / phase_dir / f"{record.handoff_id}.json"

        # Atomic write
        tmp_path = file_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(record.to_dict(), indent=2))
        tmp_path.rename(file_path)

        # Clean up from other directories
        for subdir in ["initiated", "routed", "queued", "completed", "failed"]:
            if subdir != phase_dir:
                old_path = self.handoff_dir / subdir / f"{record.handoff_id}.json"
                if old_path.exists():
                    old_path.unlink()

    def _load_handoff(self, handoff_id: str) -> Optional[HandoffRecord]:
        """Load handoff record from any directory."""
        for subdir in ["initiated", "routed", "queued", "completed", "failed"]:
            file_path = self.handoff_dir / subdir / f"{handoff_id}.json"
            if file_path.exists():
                try:
                    data = json.loads(file_path.read_text())
                    return HandoffRecord.from_dict(data)
                except Exception:
                    continue
        return None

    def check_receiver(self, building: str) -> ReceiverStatus:
        """
        Check if a receiver building can accept handoffs.

        Checks:
        1. Is the building registered?
        2. Is it currently overloaded?
        3. What's the queue depth?
        """
        with self._lock:
            # Check cached status
            if building in self._receiver_status:
                cached = self._receiver_status[building]
                # Cache valid for 10 seconds
                # For now, return cached if available
                return cached

            # Calculate queue depth
            queue_depth = 0
            for subdir in ["routed", "queued"]:
                dir_path = self.handoff_dir / subdir
                if dir_path.exists():
                    for f in dir_path.glob("*.json"):
                        try:
                            data = json.loads(f.read_text())
                            if data.get("destination_building") == building:
                                queue_depth += 1
                        except Exception:
                            continue

            # Determine availability
            if queue_depth >= self.max_queue_size:
                availability = ReceiverAvailability.OVERLOADED
            elif queue_depth > self.max_queue_size * 0.8:
                availability = ReceiverAvailability.BUSY
            else:
                availability = ReceiverAvailability.AVAILABLE

            status = ReceiverStatus(
                building=building,
                availability=availability,
                queue_depth=queue_depth,
                max_queue=self.max_queue_size,
                estimated_available_at=datetime.now(timezone.utc)
                + timedelta(seconds=queue_depth * 30)
                if queue_depth > 0
                else None,
            )

            self._receiver_status[building] = status
            return status

    def initiate_handoff(self, request: HandoffRequest) -> str:
        """
        Sender initiates a handoff.

        This is Phase 1: INITIATED
        The sender creates a handoff request, which is persisted immediately.

        Returns:
            handoff_id for tracking

        Raises:
            ValueError: If destination building doesn't exist or queue is full
        """
        # Check receiver status
        receiver_status = self.check_receiver(request.destination_building)

        if not receiver_status.can_accept:
            raise ValueError(
                f"Receiver {request.destination_building} cannot accept handoffs: "
                f"{receiver_status.availability.value} (queue: {receiver_status.queue_depth}/{receiver_status.max_queue})"
            )

        handoff_id = self._generate_handoff_id()

        record = HandoffRecord(
            handoff_id=handoff_id,
            phase=HandoffPhase.INITIATED,
            source_building=request.context.source_building,
            destination_building=request.destination_building,
            context=request.context,
            payload=request.payload,
            initiated_at=datetime.now(timezone.utc),
        )

        self._save_handoff(record)
        self.logger.info(
            f"Handoff initiated: {handoff_id} ({record.source_building} -> {record.destination_building})"
        )

        return handoff_id

    def route_handoff(self, handoff_id: str) -> bool:
        """
        Dispatcher routes the handoff to destination.

        This is Phase 2: ROUTED
        The postal service validates and routes the handoff.

        Returns:
            True if successfully routed
        """
        record = self._load_handoff(handoff_id)
        if record is None:
            self.logger.warning(f"Handoff not found: {handoff_id}")
            return False

        if record.phase != HandoffPhase.INITIATED:
            self.logger.warning(f"Handoff {handoff_id} not in INITIATED phase: {record.phase}")
            return False

        # Check if receiver can still accept
        receiver_status = self.check_receiver(record.destination_building)

        if receiver_status.availability == ReceiverAvailability.OVERLOADED:
            # Queue for later retry
            record.phase = HandoffPhase.QUEUED
            self._save_handoff(record)
            self.logger.info(f"Handoff queued (receiver overloaded): {handoff_id}")
            return True  # Successfully queued, will retry

        record.phase = HandoffPhase.ROUTED
        record.routed_at = datetime.now(timezone.utc)
        self._save_handoff(record)

        # Notify receiver if callback registered
        if record.destination_building in self._on_handoff_received:
            try:
                self._on_handoff_received[record.destination_building](record)
            except Exception as e:
                self.logger.warning(f"Callback failed for {handoff_id}: {e}")

        self.logger.info(f"Handoff routed: {handoff_id}")
        return True

    def acknowledge_handoff(self, handoff_id: str, agent_id: Optional[str] = None) -> bool:
        """
        Receiver acknowledges receipt of handoff.

        This is Phase 3: ACKNOWLEDGED
        The receiving building confirms it received the handoff.

        Args:
            handoff_id: The handoff to acknowledge
            agent_id: Optional ID of the agent handling this handoff

        Returns:
            True if successfully acknowledged
        """
        record = self._load_handoff(handoff_id)
        if record is None:
            return False

        if record.phase not in (HandoffPhase.ROUTED, HandoffPhase.QUEUED):
            self.logger.warning(
                f"Handoff {handoff_id} cannot be acknowledged in phase: {record.phase}"
            )
            return False

        record.phase = HandoffPhase.ACKNOWLEDGED
        record.acknowledged_at = datetime.now(timezone.utc)
        if agent_id:
            record.context.accumulated_context["handling_agent"] = agent_id
        self._save_handoff(record)

        self.logger.info(f"Handoff acknowledged: {handoff_id}")
        return True

    def start_processing(self, handoff_id: str) -> bool:
        """
        Receiver starts processing the handoff.

        This is Phase 4: PROCESSING
        """
        record = self._load_handoff(handoff_id)
        if record is None:
            return False

        if record.phase != HandoffPhase.ACKNOWLEDGED:
            return False

        record.phase = HandoffPhase.PROCESSING
        self._save_handoff(record)

        self.logger.info(f"Handoff processing: {handoff_id}")
        return True

    def complete_handoff(
        self,
        handoff_id: str,
        result: Optional[dict] = None,
        success: bool = True,
        error: Optional[str] = None,
    ) -> bool:
        """
        Complete a handoff.

        This is Phase 5: COMPLETED or FAILED
        The receiving building reports the outcome.

        Args:
            handoff_id: The handoff to complete
            result: Result data to return to sender
            success: Whether the handoff succeeded
            error: Error message if failed

        Returns:
            True if successfully completed
        """
        record = self._load_handoff(handoff_id)
        if record is None:
            return False

        if record.phase not in (
            HandoffPhase.ACKNOWLEDGED,
            HandoffPhase.PROCESSING,
            HandoffPhase.ROUTED,
        ):
            self.logger.warning(
                f"Handoff {handoff_id} cannot be completed in phase: {record.phase}"
            )
            return False

        record.phase = HandoffPhase.COMPLETED if success else HandoffPhase.FAILED
        record.completed_at = datetime.now(timezone.utc)
        record.result = result
        record.error = error

        self._save_handoff(record)

        self.logger.info(f"Handoff {'completed' if success else 'failed'}: {handoff_id}")
        return True

    def reject_handoff(self, handoff_id: str, reason: str) -> bool:
        """
        Receiver explicitly rejects a handoff.

        Args:
            handoff_id: The handoff to reject
            reason: Why the handoff was rejected

        Returns:
            True if successfully rejected
        """
        record = self._load_handoff(handoff_id)
        if record is None:
            return False

        record.phase = HandoffPhase.REJECTED
        record.completed_at = datetime.now(timezone.utc)
        record.error = f"Rejected: {reason}"
        self._save_handoff(record)

        self.logger.warning(f"Handoff rejected: {handoff_id} - {reason}")
        return True

    def check_timeouts(self) -> list[HandoffRecord]:
        """
        Check for handoffs that haven't been acknowledged in time.

        Returns:
            List of timed-out handoffs
        """
        timeouts = []
        now = datetime.now(timezone.utc)
        timeout_threshold = timedelta(seconds=self.handoff_timeout)

        routed_dir = self.handoff_dir / "routed"
        if routed_dir.exists():
            for f in routed_dir.glob("*.json"):
                try:
                    record = HandoffRecord.from_dict(json.loads(f.read_text()))

                    if record.phase == HandoffPhase.ROUTED and record.routed_at:
                        if now - record.routed_at > timeout_threshold:
                            record.phase = HandoffPhase.TIMEOUT
                            record.error = f"No acknowledgment within {self.handoff_timeout}s"
                            self._save_handoff(record)
                            timeouts.append(record)
                            self.logger.warning(f"Handoff timeout: {record.handoff_id}")

                except Exception as e:
                    self.logger.warning(f"Error checking timeout for {f}: {e}")

        return timeouts

    def retry_queued(self) -> list[str]:
        """
        Retry handoffs that were queued due to busy receivers.

        Returns:
            List of handoff IDs that were successfully re-routed
        """
        retried = []
        now = datetime.now(timezone.utc)

        queued_dir = self.handoff_dir / "queued"
        if queued_dir.exists():
            for f in queued_dir.glob("*.json"):
                try:
                    record = HandoffRecord.from_dict(json.loads(f.read_text()))

                    # Check if enough time has passed
                    if record.last_retry_at:
                        if now - record.last_retry_at < timedelta(seconds=RETRY_DELAY_SECONDS):
                            continue

                    # Check if receiver can accept now
                    status = self.check_receiver(record.destination_building)
                    if status.can_accept:
                        record.phase = HandoffPhase.INITIATED
                        record.retry_count += 1
                        record.last_retry_at = now
                        self._save_handoff(record)

                        if self.route_handoff(record.handoff_id):
                            retried.append(record.handoff_id)

                except Exception as e:
                    self.logger.warning(f"Error retrying {f}: {e}")

        return retried

    def register_receiver_callback(self, building: str, callback: Callable[[HandoffRecord], None]):
        """
        Register a callback to be notified when a handoff arrives for a building.

        Args:
            building: Building name
            callback: Function to call with HandoffRecord when handoff arrives
        """
        self._on_handoff_received[building] = callback

    def get_pending_for_building(self, building: str) -> list[HandoffRecord]:
        """Get all pending handoffs for a building."""
        pending = []

        for subdir in ["routed", "queued"]:
            dir_path = self.handoff_dir / subdir
            if dir_path.exists():
                for f in dir_path.glob("*.json"):
                    try:
                        record = HandoffRecord.from_dict(json.loads(f.read_text()))
                        if record.destination_building == building:
                            pending.append(record)
                    except Exception:
                        continue

        # Sort by priority then initiated time
        priority_order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
        pending.sort(key=lambda r: (priority_order.get(r.context.priority, 2), r.initiated_at))

        return pending

    def get_stats(self) -> dict:
        """Get handoff protocol statistics."""
        stats = {
            "initiated": 0,
            "routed": 0,
            "queued": 0,
            "completed": 0,
            "failed": 0,
            "by_destination": {},
        }

        for subdir in ["initiated", "routed", "queued", "completed", "failed"]:
            dir_path = self.handoff_dir / subdir
            if dir_path.exists():
                for f in dir_path.glob("*.json"):
                    stats[subdir] += 1
                    try:
                        data = json.loads(f.read_text())
                        dest = data.get("destination_building", "unknown")
                        if dest not in stats["by_destination"]:
                            stats["by_destination"][dest] = {
                                "pending": 0,
                                "completed": 0,
                                "failed": 0,
                            }
                        if subdir in ("initiated", "routed", "queued"):
                            stats["by_destination"][dest]["pending"] += 1
                        elif subdir == "completed":
                            stats["by_destination"][dest]["completed"] += 1
                        else:
                            stats["by_destination"][dest]["failed"] += 1
                    except Exception:
                        continue

        return stats


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Handoff Protocol Manager")
    parser.add_argument(
        "command", choices=["stats", "pending", "timeouts", "retry"], help="Command to run"
    )
    parser.add_argument("--building", "-b", help="Filter by building")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    protocol = HandoffProtocol()

    if args.command == "stats":
        stats = protocol.get_stats()
        print(json.dumps(stats, indent=2))

    elif args.command == "pending":
        if args.building:
            pending = protocol.get_pending_for_building(args.building)
        else:
            pending = []
            for subdir in ["routed", "queued"]:
                dir_path = protocol.handoff_dir / subdir
                if dir_path.exists():
                    for f in dir_path.glob("*.json"):
                        try:
                            pending.append(HandoffRecord.from_dict(json.loads(f.read_text())))
                        except Exception:
                            continue

        if pending:
            for record in pending:
                print(
                    f"[{record.context.priority}] {record.handoff_id}: "
                    f"{record.source_building} -> {record.destination_building} "
                    f"({record.phase.value})"
                )
        else:
            print("No pending handoffs")

    elif args.command == "timeouts":
        timeouts = protocol.check_timeouts()
        if timeouts:
            print(f"Found {len(timeouts)} timed-out handoffs:")
            for record in timeouts:
                print(
                    f"  - {record.handoff_id}: {record.source_building} -> {record.destination_building}"
                )
        else:
            print("No timed-out handoffs")

    elif args.command == "retry":
        retried = protocol.retry_queued()
        if retried:
            print(f"Retried {len(retried)} handoffs:")
            for hid in retried:
                print(f"  - {hid}")
        else:
            print("No handoffs to retry")


if __name__ == "__main__":
    main()
