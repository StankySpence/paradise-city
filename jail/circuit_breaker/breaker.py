"""
Circuit Breaker Implementation.

Provides failure isolation by tracking errors and tripping open when
a threshold is exceeded. Prevents cascading failures by failing fast
when the circuit is open.

USAGE:
    from jail.circuit_breaker.breaker import CircuitBreaker, CircuitBreakerOpen

    breaker = CircuitBreaker(
        name="api-calls",
        failure_threshold=3,
        success_threshold=2,
        timeout_seconds=60,
    )

    # Use as context manager
    try:
        with breaker:
            result = risky_operation()
    except CircuitBreakerOpen:
        # Circuit is open, fail fast
        handle_degraded_mode()

    # Or use explicitly
    if breaker.is_closed():
        try:
            result = risky_operation()
            breaker.record_success()
        except Exception as e:
            breaker.record_failure()
            raise
    else:
        raise CircuitBreakerOpen(breaker.name)

    # Check state
    state = breaker.state()
    print(f"Circuit {breaker.name}: {state.value}")
"""

import json
import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

from core.security import validate_identifier

BREAKER_STATE_DIR = Path.home() / ".autonomous" / "paradise-city" / "jail" / "breakers"


class CircuitState(Enum):
    """Circuit breaker states."""

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreakerOpen(Exception):
    """Raised when circuit breaker is open and request cannot proceed."""

    def __init__(self, name: str, message: Optional[str] = None):
        self.name = name
        self.message = message or f"Circuit breaker '{name}' is open"
        super().__init__(self.message)


@dataclass
class CircuitStats:
    """Statistics for a circuit breaker."""

    name: str
    state: CircuitState
    failure_count: int
    success_count: int
    last_failure_time: Optional[datetime]
    last_success_time: Optional[datetime]
    state_changed_at: datetime
    total_failures: int
    total_successes: int
    total_rejected: int

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "last_failure_time": self.last_failure_time.isoformat()
            if self.last_failure_time
            else None,
            "last_success_time": self.last_success_time.isoformat()
            if self.last_success_time
            else None,
            "state_changed_at": self.state_changed_at.isoformat(),
            "total_failures": self.total_failures,
            "total_successes": self.total_successes,
            "total_rejected": self.total_rejected,
        }


@dataclass
class BreakerState:
    """Persistent state for a circuit breaker."""

    name: str
    state: CircuitState = CircuitState.CLOSED
    failure_count: int = 0
    success_count: int = 0
    last_failure_time: Optional[datetime] = None
    last_success_time: Optional[datetime] = None
    state_changed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    total_failures: int = 0
    total_successes: int = 0
    total_rejected: int = 0

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "last_failure_time": self.last_failure_time.isoformat()
            if self.last_failure_time
            else None,
            "last_success_time": self.last_success_time.isoformat()
            if self.last_success_time
            else None,
            "state_changed_at": self.state_changed_at.isoformat(),
            "total_failures": self.total_failures,
            "total_successes": self.total_successes,
            "total_rejected": self.total_rejected,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "BreakerState":
        return cls(
            name=data["name"],
            state=CircuitState(data.get("state", "closed")),
            failure_count=data.get("failure_count", 0),
            success_count=data.get("success_count", 0),
            last_failure_time=datetime.fromisoformat(data["last_failure_time"])
            if data.get("last_failure_time")
            else None,
            last_success_time=datetime.fromisoformat(data["last_success_time"])
            if data.get("last_success_time")
            else None,
            state_changed_at=datetime.fromisoformat(data["state_changed_at"])
            if data.get("state_changed_at")
            else datetime.now(timezone.utc),
            total_failures=data.get("total_failures", 0),
            total_successes=data.get("total_successes", 0),
            total_rejected=data.get("total_rejected", 0),
        )


class CircuitBreaker:
    """
    Circuit breaker for failure isolation.

    Tracks failures and opens the circuit when threshold is exceeded.
    After a timeout, allows limited requests through in half-open state.
    If those succeed, closes the circuit. If they fail, reopens.

    Thread-safe implementation with persistent state.
    """

    def __init__(
        self,
        name: str,
        failure_threshold: int = 3,
        success_threshold: int = 2,
        timeout_seconds: int = 60,
        state_dir: Optional[Path] = None,
        logger: Optional[logging.Logger] = None,
    ):
        """
        Initialize circuit breaker.

        Args:
            name: Unique identifier for this breaker
            failure_threshold: Failures before opening circuit
            success_threshold: Successes in half-open to close circuit
            timeout_seconds: Time in open state before trying half-open
            state_dir: Directory for persistent state
            logger: Logger instance
        """
        self.name = validate_identifier(name)
        self.failure_threshold = failure_threshold
        self.success_threshold = success_threshold
        self.timeout_seconds = timeout_seconds
        self.state_dir = state_dir or BREAKER_STATE_DIR
        self.logger = logger or logging.getLogger(f"jail.breaker.{name}")

        self._lock = threading.Lock()
        self._state = self._load_state()

    def _state_file(self) -> Path:
        """Get path to state file."""
        self.state_dir.mkdir(parents=True, exist_ok=True)
        return self.state_dir / f"{self.name}.json"

    def _load_state(self) -> BreakerState:
        """Load state from disk or create new."""
        state_file = self._state_file()
        if state_file.exists():
            try:
                data = json.loads(state_file.read_text())
                return BreakerState.from_dict(data)
            except (json.JSONDecodeError, KeyError) as e:
                self.logger.warning(f"Failed to load state, creating new: {e}")

        return BreakerState(name=self.name)

    def _save_state(self) -> None:
        """Save state to disk atomically."""
        state_file = self._state_file()
        tmp_file = state_file.with_suffix(".tmp")
        tmp_file.write_text(json.dumps(self._state.to_dict(), indent=2))
        tmp_file.rename(state_file)

    def _transition(self, new_state: CircuitState) -> None:
        """Transition to new state."""
        old_state = self._state.state
        self._state.state = new_state
        self._state.state_changed_at = datetime.now(timezone.utc)
        self._save_state()
        self.logger.info(
            f"Circuit {self.name} transitioned: {old_state.value} -> {new_state.value}"
        )

    def state(self) -> CircuitState:
        """Get current circuit state, checking for timeout."""
        with self._lock:
            if self._state.state == CircuitState.OPEN:
                elapsed = (
                    datetime.now(timezone.utc) - self._state.state_changed_at
                ).total_seconds()
                if elapsed >= self.timeout_seconds:
                    self._transition(CircuitState.HALF_OPEN)
                    self._state.failure_count = 0
                    self._state.success_count = 0
                    self._save_state()

            return self._state.state

    def is_closed(self) -> bool:
        """Check if circuit is closed (normal operation)."""
        return self.state() == CircuitState.CLOSED

    def is_open(self) -> bool:
        """Check if circuit is open (failing fast)."""
        return self.state() == CircuitState.OPEN

    def is_half_open(self) -> bool:
        """Check if circuit is half-open (testing recovery)."""
        return self.state() == CircuitState.HALF_OPEN

    def allow_request(self) -> bool:
        """Check if request should be allowed through."""
        current = self.state()
        if current == CircuitState.CLOSED:
            return True
        if current == CircuitState.HALF_OPEN:
            return True
        return False

    def record_success(self) -> None:
        """Record a successful operation."""
        with self._lock:
            self._state.success_count += 1
            self._state.total_successes += 1
            self._state.last_success_time = datetime.now(timezone.utc)

            if self._state.state == CircuitState.HALF_OPEN:
                if self._state.success_count >= self.success_threshold:
                    self._transition(CircuitState.CLOSED)
                    self._state.failure_count = 0
                    self._state.success_count = 0

            self._save_state()

    def record_failure(self) -> None:
        """Record a failed operation."""
        with self._lock:
            self._state.failure_count += 1
            self._state.total_failures += 1
            self._state.last_failure_time = datetime.now(timezone.utc)

            if self._state.state == CircuitState.CLOSED:
                if self._state.failure_count >= self.failure_threshold:
                    self._transition(CircuitState.OPEN)
                    self.logger.warning(
                        f"Circuit {self.name} opened after {self._state.failure_count} failures"
                    )

            elif self._state.state == CircuitState.HALF_OPEN:
                self._transition(CircuitState.OPEN)
                self.logger.warning(f"Circuit {self.name} reopened after half-open failure")

            self._save_state()

    def trip(self, reason: str) -> None:
        """Manually trip the circuit open."""
        with self._lock:
            self.logger.warning(f"Circuit {self.name} manually tripped: {reason}")
            self._transition(CircuitState.OPEN)
            self._save_state()

    def reset(self) -> None:
        """Manually reset the circuit to closed."""
        with self._lock:
            self.logger.info(f"Circuit {self.name} manually reset to closed")
            self._transition(CircuitState.CLOSED)
            self._state.failure_count = 0
            self._state.success_count = 0
            self._save_state()

    def stats(self) -> CircuitStats:
        """Get circuit breaker statistics."""
        with self._lock:
            return CircuitStats(
                name=self._state.name,
                state=self._state.state,
                failure_count=self._state.failure_count,
                success_count=self._state.success_count,
                last_failure_time=self._state.last_failure_time,
                last_success_time=self._state.last_success_time,
                state_changed_at=self._state.state_changed_at,
                total_failures=self._state.total_failures,
                total_successes=self._state.total_successes,
                total_rejected=self._state.total_rejected,
            )

    def __enter__(self) -> "CircuitBreaker":
        """Context manager entry - check if request allowed."""
        if not self.allow_request():
            with self._lock:
                self._state.total_rejected += 1
                self._save_state()
            raise CircuitBreakerOpen(self.name)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        """Context manager exit - record success or failure."""
        if exc_type is None:
            self.record_success()
        else:
            self.record_failure()
        return False


def list_breakers(state_dir: Optional[Path] = None) -> list[CircuitStats]:
    """List all circuit breakers and their states."""
    state_dir = state_dir or BREAKER_STATE_DIR
    if not state_dir.exists():
        return []

    breakers = []
    for state_file in state_dir.glob("*.json"):
        try:
            data = json.loads(state_file.read_text())
            state = BreakerState.from_dict(data)
            breakers.append(
                CircuitStats(
                    name=state.name,
                    state=state.state,
                    failure_count=state.failure_count,
                    success_count=state.success_count,
                    last_failure_time=state.last_failure_time,
                    last_success_time=state.last_success_time,
                    state_changed_at=state.state_changed_at,
                    total_failures=state.total_failures,
                    total_successes=state.total_successes,
                    total_rejected=state.total_rejected,
                )
            )
        except (json.JSONDecodeError, KeyError):
            continue

    return breakers


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Circuit Breaker Manager")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # status command
    status_parser = subparsers.add_parser("status", help="Show breaker status")
    status_parser.add_argument("name", nargs="?", help="Breaker name (all if omitted)")

    # reset command
    reset_parser = subparsers.add_parser("reset", help="Reset breaker to closed")
    reset_parser.add_argument("name", help="Breaker name")

    # trip command
    trip_parser = subparsers.add_parser("trip", help="Manually trip breaker open")
    trip_parser.add_argument("name", help="Breaker name")
    trip_parser.add_argument("--reason", "-r", default="manual trip", help="Trip reason")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    if args.command == "status":
        if args.name:
            breaker = CircuitBreaker(args.name)
            stats = breaker.stats()
            print(json.dumps(stats.to_dict(), indent=2))
        else:
            breakers = list_breakers()
            if breakers:
                for b in breakers:
                    state_indicator = {
                        CircuitState.CLOSED: "[CLOSED]",
                        CircuitState.OPEN: "[OPEN]  ",
                        CircuitState.HALF_OPEN: "[HALF]  ",
                    }
                    print(
                        f"{state_indicator[b.state]} {b.name} - "
                        f"failures: {b.failure_count}/{b.total_failures}, "
                        f"successes: {b.success_count}/{b.total_successes}"
                    )
            else:
                print("No circuit breakers found")

    elif args.command == "reset":
        breaker = CircuitBreaker(args.name)
        breaker.reset()
        print(f"Circuit {args.name} reset to closed")

    elif args.command == "trip":
        breaker = CircuitBreaker(args.name)
        breaker.trip(args.reason)
        print(f"Circuit {args.name} tripped open: {args.reason}")


if __name__ == "__main__":
    main()
