#!/usr/bin/env python3
"""
Factory Pass System

Manages inter-station coordination via file-based pass system.
When one station needs something from another, they create a "need" pass.
When another station fulfills it, they create a "have" response.

Usage:
    python passes.py need builder api-docs --context '{"ticket": "TKT-001"}'
    python passes.py have P-2026-001 researcher --payload '{"docs": "..."}'
    python passes.py status
    python passes.py status --pending
    python passes.py watch
    python passes.py cleanup
"""

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Callable, Optional

# Configuration
FACTORY_ROOT = Path.home() / ".autonomous" / "factory"
PASSES_DIR = FACTORY_ROOT / "passes"
DEFAULT_TIMEOUT_MINUTES = 5


class PassStatus(Enum):
    PENDING = "pending"
    FULFILLED = "fulfilled"
    EXPIRED = "expired"


class PassType(Enum):
    NEED = "need"
    HAVE = "have"


@dataclass
class Pass:
    """A pass representing a need or have between stations."""

    pass_id: str
    pass_type: PassType
    requesting_station: str
    what: str
    context: dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    timeout_at: Optional[datetime] = None
    status: PassStatus = PassStatus.PENDING
    providing_station: Optional[str] = None
    payload: Optional[dict] = None

    def to_dict(self) -> dict:
        return {
            "pass_id": self.pass_id,
            "type": self.pass_type.value,
            "requesting_station": self.requesting_station,
            "what": self.what,
            "context": self.context,
            "created_at": self.created_at.isoformat(),
            "timeout_at": self.timeout_at.isoformat() if self.timeout_at else None,
            "status": self.status.value,
            "providing_station": self.providing_station,
            "payload": self.payload,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Pass":
        return cls(
            pass_id=data["pass_id"],
            pass_type=PassType(data["type"]),
            requesting_station=data["requesting_station"],
            what=data["what"],
            context=data.get("context", {}),
            created_at=datetime.fromisoformat(data["created_at"])
            if data.get("created_at")
            else datetime.now(),
            timeout_at=datetime.fromisoformat(data["timeout_at"])
            if data.get("timeout_at")
            else None,
            status=PassStatus(data.get("status", "pending")),
            providing_station=data.get("providing_station"),
            payload=data.get("payload"),
        )


class PassManager:
    """Manages inter-station pass coordination."""

    def __init__(self, passes_dir: Path = PASSES_DIR):
        self.passes_dir = passes_dir
        self._ensure_dirs()

    def _ensure_dirs(self):
        """Create directory structure."""
        for subdir in ["pending", "fulfilled", "expired"]:
            (self.passes_dir / subdir).mkdir(parents=True, exist_ok=True)

    def _generate_pass_id(self) -> str:
        """Generate a unique pass ID: P-YYYY-NNN."""
        year = datetime.now().year

        # Count existing passes this year for sequence
        existing = list(self.passes_dir.glob(f"**/P-{year}-*.json"))
        seq = len(existing) + 1

        return f"P-{year}-{seq:03d}"

    def _get_pass_path(self, pass_id: str) -> Optional[Path]:
        """Find a pass file by ID across all subdirectories."""
        for subdir in ["pending", "fulfilled", "expired"]:
            path = self.passes_dir / subdir / f"{pass_id}.json"
            if path.exists():
                return path
        return None

    def _load_pass(self, pass_id: str) -> Optional[Pass]:
        """Load a pass by ID."""
        path = self._get_pass_path(pass_id)
        if path:
            try:
                data = json.loads(path.read_text())
                return Pass.from_dict(data)
            except (json.JSONDecodeError, KeyError):
                return None
        return None

    def _save_pass(self, pass_obj: Pass) -> Path:
        """Save a pass to the appropriate directory."""
        # Determine directory based on status
        if pass_obj.status == PassStatus.PENDING:
            dir_path = self.passes_dir / "pending"
        elif pass_obj.status == PassStatus.FULFILLED:
            dir_path = self.passes_dir / "fulfilled"
        else:
            dir_path = self.passes_dir / "expired"

        dir_path.mkdir(parents=True, exist_ok=True)
        path = dir_path / f"{pass_obj.pass_id}.json"
        path.write_text(json.dumps(pass_obj.to_dict(), indent=2))
        return path

    def _move_pass(self, pass_obj: Pass, old_status: PassStatus) -> None:
        """Move pass file when status changes."""
        # Remove from old location
        if old_status == PassStatus.PENDING:
            old_dir = self.passes_dir / "pending"
        elif old_status == PassStatus.FULFILLED:
            old_dir = self.passes_dir / "fulfilled"
        else:
            old_dir = self.passes_dir / "expired"

        old_path = old_dir / f"{pass_obj.pass_id}.json"
        if old_path.exists():
            old_path.unlink()

        # Save to new location
        self._save_pass(pass_obj)

    def need(
        self,
        requesting_station: str,
        what: str,
        context: Optional[dict] = None,
        timeout_minutes: int = DEFAULT_TIMEOUT_MINUTES,
    ) -> str:
        """
        Create a need pass - station requesting something from another.

        Args:
            requesting_station: Station making the request (e.g., "builder")
            what: What is being requested (e.g., "api-docs")
            context: Optional context dict (e.g., {"ticket_id": "TKT-001"})
            timeout_minutes: Minutes until pass expires (default 5)

        Returns:
            pass_id: The created pass ID
        """
        pass_id = self._generate_pass_id()
        now = datetime.now()

        pass_obj = Pass(
            pass_id=pass_id,
            pass_type=PassType.NEED,
            requesting_station=requesting_station,
            what=what,
            context=context or {},
            created_at=now,
            timeout_at=now + timedelta(minutes=timeout_minutes),
            status=PassStatus.PENDING,
        )

        self._save_pass(pass_obj)
        return pass_id

    def have(self, pass_id: str, providing_station: str, payload: dict) -> bool:
        """
        Fulfill a need with a have response.

        Args:
            pass_id: The pass ID to fulfill
            providing_station: Station providing the response (e.g., "researcher")
            payload: The payload being provided

        Returns:
            True if fulfilled, False if pass not found or already fulfilled
        """
        pass_obj = self._load_pass(pass_id)
        if not pass_obj:
            return False

        if pass_obj.status != PassStatus.PENDING:
            return False

        old_status = pass_obj.status
        pass_obj.status = PassStatus.FULFILLED
        pass_obj.providing_station = providing_station
        pass_obj.payload = payload

        self._move_pass(pass_obj, old_status)
        return True

    def check(self, pass_id: str) -> Optional[dict]:
        """
        Check if a need has been fulfilled.

        Args:
            pass_id: The pass ID to check

        Returns:
            Payload dict if fulfilled, None if pending/not found
        """
        pass_obj = self._load_pass(pass_id)
        if not pass_obj:
            return None

        if pass_obj.status == PassStatus.FULFILLED:
            return pass_obj.payload
        return None

    def pending(self, station: Optional[str] = None) -> list[dict]:
        """
        List pending needs, optionally filtered by station.

        Args:
            station: Optional station name to filter by (requesting or can fulfill)

        Returns:
            List of pending pass dicts
        """
        pending_passes = []
        pending_dir = self.passes_dir / "pending"

        for path in pending_dir.glob("*.json"):
            try:
                data = json.loads(path.read_text())
                pass_obj = Pass.from_dict(data)

                # Filter by station if specified
                if station:
                    if pass_obj.requesting_station != station:
                        continue

                pending_passes.append(pass_obj.to_dict())
            except (json.JSONDecodeError, KeyError):
                continue

        return pending_passes

    def all_passes(self, status_filter: Optional[PassStatus] = None) -> list[dict]:
        """
        List all passes, optionally filtered by status.

        Args:
            status_filter: Optional status to filter by

        Returns:
            List of pass dicts
        """
        passes = []
        subdirs = ["pending", "fulfilled", "expired"]

        if status_filter:
            subdirs = [status_filter.value]

        for subdir in subdirs:
            dir_path = self.passes_dir / subdir
            if not dir_path.exists():
                continue
            for path in dir_path.glob("*.json"):
                try:
                    data = json.loads(path.read_text())
                    passes.append(data)
                except (json.JSONDecodeError, KeyError):
                    continue

        return passes

    def cleanup(self, max_age_hours: int = 24) -> int:
        """
        Remove old fulfilled and expired passes.

        Args:
            max_age_hours: Remove passes older than this (default 24h)

        Returns:
            Count of passes removed
        """
        removed = 0
        cutoff = datetime.now() - timedelta(hours=max_age_hours)

        for subdir in ["fulfilled", "expired"]:
            dir_path = self.passes_dir / subdir
            if not dir_path.exists():
                continue
            for path in dir_path.glob("*.json"):
                try:
                    data = json.loads(path.read_text())
                    created = datetime.fromisoformat(data["created_at"])
                    if created < cutoff:
                        path.unlink()
                        removed += 1
                except (json.JSONDecodeError, KeyError, OSError):
                    continue

        return removed

    def check_timeouts(self) -> list[str]:
        """
        Check for timed-out passes and mark them expired.

        Returns:
            List of pass_ids that were expired
        """
        expired_ids = []
        now = datetime.now()
        pending_dir = self.passes_dir / "pending"

        for path in pending_dir.glob("*.json"):
            try:
                data = json.loads(path.read_text())
                pass_obj = Pass.from_dict(data)

                if pass_obj.timeout_at and now > pass_obj.timeout_at:
                    old_status = pass_obj.status
                    pass_obj.status = PassStatus.EXPIRED
                    self._move_pass(pass_obj, old_status)
                    expired_ids.append(pass_obj.pass_id)
            except (json.JSONDecodeError, KeyError):
                continue

        return expired_ids

    def escalate_to_dispatcher(self, pass_id: str, reason: str = "timeout") -> bool:
        """
        Escalate a pass to the dispatcher station.

        Creates a new P0 need for dispatcher attention.

        Args:
            pass_id: Original pass that needs escalation
            reason: Reason for escalation

        Returns:
            True if escalation created
        """
        original = self._load_pass(pass_id)
        if not original:
            return False

        # Create escalation pass
        self.need(
            requesting_station="dispatcher",
            what=f"escalation-{original.what}",
            context={
                "original_pass_id": pass_id,
                "original_station": original.requesting_station,
                "original_what": original.what,
                "reason": reason,
                "original_context": original.context,
            },
            timeout_minutes=30,  # Dispatcher gets more time
        )

        return True

    # Backwards compatibility alias
    escalate_to_expeditor = escalate_to_dispatcher

    def watch(
        self,
        poll_interval: float = 2.0,
        on_new_need: Optional[Callable[[Pass], None]] = None,
        on_fulfilled: Optional[Callable[[Pass], None]] = None,
        on_expired: Optional[Callable[[Pass], None]] = None,
    ) -> None:
        """
        Watch for pass changes using polling.

        Args:
            poll_interval: Seconds between checks
            on_new_need: Callback for new need passes
            on_fulfilled: Callback when a pass is fulfilled
            on_expired: Callback when a pass expires
        """
        known_passes: dict[str, PassStatus] = {}

        # Initialize with current state
        for pass_dict in self.all_passes():
            known_passes[pass_dict["pass_id"]] = PassStatus(pass_dict["status"])

        print(f"Watching passes (poll every {poll_interval}s)... Ctrl+C to stop")

        try:
            while True:
                # Check for timeouts first
                expired = self.check_timeouts()
                for pass_id in expired:
                    if on_expired:
                        pass_obj = self._load_pass(pass_id)
                        if pass_obj:
                            on_expired(pass_obj)
                    else:
                        print(f"EXPIRED: {pass_id}")

                    # Escalate to dispatcher
                    self.escalate_to_dispatcher(pass_id, "timeout")
                    print(f"ESCALATED: {pass_id} -> dispatcher")

                # Check current state
                current_passes = self.all_passes()
                current_ids = {p["pass_id"]: PassStatus(p["status"]) for p in current_passes}

                # Find new passes
                for pass_id, status in current_ids.items():
                    if pass_id not in known_passes:
                        if status == PassStatus.PENDING:
                            if on_new_need:
                                pass_obj = self._load_pass(pass_id)
                                if pass_obj:
                                    on_new_need(pass_obj)
                            else:
                                print(f"NEW NEED: {pass_id}")
                    elif (
                        known_passes[pass_id] == PassStatus.PENDING
                        and status == PassStatus.FULFILLED
                    ):
                        if on_fulfilled:
                            pass_obj = self._load_pass(pass_id)
                            if pass_obj:
                                on_fulfilled(pass_obj)
                        else:
                            print(f"FULFILLED: {pass_id}")

                known_passes = current_ids
                time.sleep(poll_interval)

        except KeyboardInterrupt:
            print("\nWatch stopped")


# CLI
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Factory Pass System")
    subparsers = parser.add_subparsers(dest="command")

    # need command
    need_parser = subparsers.add_parser("need", help="Create a need pass")
    need_parser.add_argument("station", help="Requesting station")
    need_parser.add_argument("what", help="What is needed")
    need_parser.add_argument("--context", "-c", help="JSON context")
    need_parser.add_argument("--timeout", "-t", type=int, default=5, help="Timeout in minutes")

    # have command
    have_parser = subparsers.add_parser("have", help="Fulfill a need")
    have_parser.add_argument("pass_id", help="Pass ID to fulfill")
    have_parser.add_argument("station", help="Providing station")
    have_parser.add_argument("--payload", "-p", help="JSON payload")

    # check command
    check_parser = subparsers.add_parser("check", help="Check if pass is fulfilled")
    check_parser.add_argument("pass_id", help="Pass ID to check")

    # status command
    status_parser = subparsers.add_parser("status", help="Show pass status")
    status_parser.add_argument("--pending", action="store_true", help="Show only pending")
    status_parser.add_argument("--station", "-s", help="Filter by station")

    # watch command
    watch_parser = subparsers.add_parser("watch", help="Watch for pass changes")
    watch_parser.add_argument("--interval", "-i", type=float, default=2.0, help="Poll interval")

    # cleanup command
    cleanup_parser = subparsers.add_parser("cleanup", help="Remove old passes")
    cleanup_parser.add_argument("--max-age", type=int, default=24, help="Max age in hours")

    # test command
    test_parser = subparsers.add_parser("test", help="Run test scenario")
    test_parser.add_argument("--create", help="Create test pass (e.g., need-builder-api-docs)")
    test_parser.add_argument("--fulfill", help="Fulfill test pass (e.g., have-api-docs)")

    args = parser.parse_args()
    pm = PassManager()

    if args.command == "need":
        context = json.loads(args.context) if args.context else None
        pass_id = pm.need(args.station, args.what, context, args.timeout)
        print(f"Pass {pass_id} created")

    elif args.command == "have":
        payload = json.loads(args.payload) if args.payload else {}
        if pm.have(args.pass_id, args.station, payload):
            print(f"Pass {args.pass_id} fulfilled")
        else:
            print(f"Failed to fulfill {args.pass_id} (not found or already fulfilled)")

    elif args.command == "check":
        result = pm.check(args.pass_id)
        if result is not None:
            print("Fulfilled with payload:")
            print(json.dumps(result, indent=2))
        else:
            pass_obj = pm._load_pass(args.pass_id)
            if pass_obj:
                print(f"Status: {pass_obj.status.value}")
            else:
                print(f"Pass {args.pass_id} not found")

    elif args.command == "status":
        if args.pending:
            passes = pm.pending(args.station)
        else:
            passes = pm.all_passes()
            if args.station:
                passes = [p for p in passes if p.get("requesting_station") == args.station]

        if not passes:
            print("No passes found")
        else:
            print(f"Found {len(passes)} pass(es):")
            for p in passes:
                timeout_str = ""
                if p.get("timeout_at"):
                    timeout = datetime.fromisoformat(p["timeout_at"])
                    remaining = (timeout - datetime.now()).total_seconds()
                    if remaining > 0:
                        timeout_str = f" (expires in {remaining / 60:.1f}min)"
                    else:
                        timeout_str = " (EXPIRED)"

                print(
                    f"  {p['pass_id']}: [{p['status']}] {p['requesting_station']} needs {p['what']}{timeout_str}"
                )
                if p.get("providing_station"):
                    print(f"    Fulfilled by: {p['providing_station']}")

    elif args.command == "watch":
        pm.watch(poll_interval=args.interval)

    elif args.command == "cleanup":
        removed = pm.cleanup(args.max_age)
        print(f"Removed {removed} old passes")

    elif args.command == "test":
        if args.create:
            # Parse test create: need-station-what
            parts = args.create.split("-", 2)
            if len(parts) >= 3 and parts[0] == "need":
                station, what = parts[1], parts[2]
                pass_id = pm.need(station, what, {"test": True})
                print(f"Test pass created: {pass_id}")
            else:
                print("Format: need-<station>-<what>")

        if args.fulfill:
            # Parse test fulfill: have-what or just pass_id
            if args.fulfill.startswith("have-"):
                # Find a pending pass with matching what
                what = args.fulfill[5:]  # Remove "have-"
                for p in pm.pending():
                    if p["what"] == what:
                        if pm.have(p["pass_id"], "test-station", {"test_response": True}):
                            print(f"Test fulfilled: {p['pass_id']}")
                        break
                else:
                    print(f"No pending pass found for: {what}")
            else:
                # Assume it's a pass_id
                if pm.have(args.fulfill, "test-station", {"test_response": True}):
                    print(f"Test fulfilled: {args.fulfill}")
                else:
                    print(f"Could not fulfill: {args.fulfill}")

    else:
        parser.print_help()
