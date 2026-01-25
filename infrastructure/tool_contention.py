#!/usr/bin/env python3
"""
Tool Contention Handler (Gaps 4.1, 4.2)

Gap 4.1: Multiple Agents Need Same Tool
- Multiple agents trying to use Claude Task tool simultaneously
- Shared files being edited by multiple agents
- Limited concurrent API connections

Gap 4.2: Tool Gets Rate Limited Mid-Use
- Tool is available but starts returning errors
- Need to pause, wait, retry without losing state

This module provides:
1. ToolLock: Distributed locking for exclusive tool access
2. ToolQueue: Queued access for high-contention resources
3. ContentionMonitor: Detect and prevent contention scenarios

USAGE:
    from infrastructure.tool_contention import (
        ToolLock, ToolQueue, ContentionMonitor, ContentionPolicy
    )

    # Exclusive lock for file editing
    with ToolLock("edit", resource="/path/to/file") as lock:
        # Only one agent can edit this file at a time
        edit_file(path)

    # Queued access for API tools
    queue = ToolQueue("claude_api", max_concurrent=3)
    async with queue.acquire() as slot:
        await call_claude_api()

    # Monitor for contention issues
    monitor = ContentionMonitor()
    monitor.record_attempt("tool_name", agent_id)
    if monitor.is_contended("tool_name"):
        # Too many agents fighting for this tool
        handle_contention()
"""

import fcntl
import time
from contextlib import contextmanager, asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional
import asyncio
import hashlib
import json
import logging
import os
import threading


# Configuration
LOCKS_DIR = Path.home() / ".autonomous" / "paradise-city" / "infrastructure" / "locks"
CONTENTION_WINDOW_SECONDS = 60  # Look at last 60 seconds
CONTENTION_THRESHOLD = 3  # 3+ agents trying same tool = contention


class ContentionPolicy(Enum):
    """How to handle tool contention."""
    WAIT = "wait"          # Wait for lock
    FAIL_FAST = "fail_fast"  # Fail immediately if contended
    QUEUE = "queue"        # Add to queue
    FALLBACK = "fallback"  # Use alternative tool/resource


class LockStatus(Enum):
    """Status of a lock attempt."""
    ACQUIRED = "acquired"
    WAITING = "waiting"
    FAILED = "failed"
    TIMEOUT = "timeout"


@dataclass
class LockHolder:
    """Information about who holds a lock."""
    agent_id: str
    acquired_at: datetime
    resource: str
    timeout_at: Optional[datetime] = None
    pid: int = field(default_factory=os.getpid)

    def to_dict(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "acquired_at": self.acquired_at.isoformat(),
            "resource": self.resource,
            "timeout_at": self.timeout_at.isoformat() if self.timeout_at else None,
            "pid": self.pid,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "LockHolder":
        return cls(
            agent_id=data["agent_id"],
            acquired_at=datetime.fromisoformat(data["acquired_at"]),
            resource=data["resource"],
            timeout_at=datetime.fromisoformat(data["timeout_at"]) if data.get("timeout_at") else None,
            pid=data.get("pid", 0),
        )


class ToolLock:
    """
    Distributed lock for exclusive tool access.

    Uses file-based locking with fcntl for cross-process safety.
    """

    def __init__(
        self,
        tool_name: str,
        resource: Optional[str] = None,
        agent_id: Optional[str] = None,
        timeout_seconds: int = 60,
        locks_dir: Optional[Path] = None,
        logger: Optional[logging.Logger] = None,
    ):
        self.tool_name = tool_name
        self.resource = resource or "default"
        self.agent_id = agent_id or f"agent-{os.getpid()}"
        self.timeout_seconds = timeout_seconds
        self.locks_dir = locks_dir or LOCKS_DIR
        self.logger = logger or logging.getLogger("paradise.tool_lock")

        self.locks_dir.mkdir(parents=True, exist_ok=True)

        # Create unique lock file name
        resource_hash = hashlib.sha256(self.resource.encode()).hexdigest()[:12]
        self._lock_file = self.locks_dir / f"{tool_name}_{resource_hash}.lock"
        self._lock_fd = None
        self._lock_held = False

    def acquire(self, blocking: bool = True, timeout: Optional[int] = None) -> LockStatus:
        """
        Acquire the lock.

        Args:
            blocking: If True, wait for lock. If False, fail immediately.
            timeout: Override default timeout

        Returns:
            LockStatus indicating result
        """
        timeout = timeout or self.timeout_seconds
        start_time = time.time()

        while True:
            try:
                # Open lock file
                self._lock_fd = open(self._lock_file, "w")

                # Try to acquire exclusive lock
                flags = fcntl.LOCK_EX
                if not blocking:
                    flags |= fcntl.LOCK_NB

                fcntl.flock(self._lock_fd.fileno(), flags)

                # Write lock holder info
                holder = LockHolder(
                    agent_id=self.agent_id,
                    acquired_at=datetime.now(timezone.utc),
                    resource=self.resource,
                    timeout_at=datetime.now(timezone.utc) + timedelta(seconds=timeout),
                )
                self._lock_fd.write(json.dumps(holder.to_dict(), indent=2))
                self._lock_fd.flush()
                self._lock_held = True

                self.logger.debug(f"Acquired lock: {self.tool_name} ({self.resource})")
                return LockStatus.ACQUIRED

            except BlockingIOError:
                if not blocking:
                    return LockStatus.FAILED

                # Check timeout
                if time.time() - start_time > timeout:
                    return LockStatus.TIMEOUT

                # Wait and retry
                time.sleep(0.1)

            except Exception as e:
                self.logger.warning(f"Lock error: {e}")
                return LockStatus.FAILED

    def release(self):
        """Release the lock."""
        if self._lock_fd and self._lock_held:
            try:
                fcntl.flock(self._lock_fd.fileno(), fcntl.LOCK_UN)
                self._lock_fd.close()
                self._lock_held = False

                # Clean up lock file
                if self._lock_file.exists():
                    self._lock_file.unlink()

                self.logger.debug(f"Released lock: {self.tool_name} ({self.resource})")
            except Exception as e:
                self.logger.warning(f"Release error: {e}")

    def get_holder(self) -> Optional[LockHolder]:
        """Get info about current lock holder (if any)."""
        if not self._lock_file.exists():
            return None

        try:
            data = json.loads(self._lock_file.read_text())
            return LockHolder.from_dict(data)
        except Exception:
            return None

    def __enter__(self) -> "ToolLock":
        status = self.acquire()
        if status != LockStatus.ACQUIRED:
            raise RuntimeError(f"Failed to acquire lock: {status.value}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()


class ToolQueue:
    """
    Queued access for high-contention tools.

    Allows N concurrent users with overflow going into a queue.
    """

    def __init__(
        self,
        tool_name: str,
        max_concurrent: int = 3,
        max_queue_size: int = 100,
        queue_timeout_seconds: int = 300,
        logger: Optional[logging.Logger] = None,
    ):
        self.tool_name = tool_name
        self.max_concurrent = max_concurrent
        self.max_queue_size = max_queue_size
        self.queue_timeout_seconds = queue_timeout_seconds
        self.logger = logger or logging.getLogger("paradise.tool_queue")

        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._queue: asyncio.Queue = asyncio.Queue(maxsize=max_queue_size)
        self._active_count = 0
        self._lock = asyncio.Lock()

    @asynccontextmanager
    async def acquire(self, agent_id: Optional[str] = None):
        """
        Acquire a slot in the tool queue.

        Usage:
            async with queue.acquire() as slot:
                await use_tool()
        """
        agent_id = agent_id or f"agent-{os.getpid()}"

        try:
            # Wait for semaphore with timeout
            acquired = await asyncio.wait_for(
                self._semaphore.acquire(),
                timeout=self.queue_timeout_seconds,
            )

            if acquired:
                async with self._lock:
                    self._active_count += 1

                self.logger.debug(f"Queue slot acquired: {self.tool_name} ({agent_id})")

                try:
                    yield self
                finally:
                    self._semaphore.release()
                    async with self._lock:
                        self._active_count -= 1
                    self.logger.debug(f"Queue slot released: {self.tool_name} ({agent_id})")

        except asyncio.TimeoutError:
            self.logger.warning(f"Queue timeout: {self.tool_name} ({agent_id})")
            raise

    async def get_status(self) -> dict:
        """Get current queue status."""
        async with self._lock:
            return {
                "tool_name": self.tool_name,
                "max_concurrent": self.max_concurrent,
                "active": self._active_count,
                "available": self.max_concurrent - self._active_count,
                "queue_size": self._queue.qsize(),
            }


@dataclass
class ContentionEvent:
    """Record of a contention event."""
    tool_name: str
    agent_id: str
    timestamp: datetime
    success: bool
    wait_time_ms: float = 0


class ContentionMonitor:
    """
    Monitor and detect tool contention.

    Tracks access patterns to detect when multiple agents
    are fighting for the same resource.
    """

    def __init__(
        self,
        window_seconds: int = CONTENTION_WINDOW_SECONDS,
        threshold: int = CONTENTION_THRESHOLD,
        logger: Optional[logging.Logger] = None,
    ):
        self.window_seconds = window_seconds
        self.threshold = threshold
        self.logger = logger or logging.getLogger("paradise.contention_monitor")

        self._events: list[ContentionEvent] = []
        self._lock = threading.Lock()

    def record_attempt(
        self,
        tool_name: str,
        agent_id: str,
        success: bool = True,
        wait_time_ms: float = 0,
    ):
        """Record a tool access attempt."""
        event = ContentionEvent(
            tool_name=tool_name,
            agent_id=agent_id,
            timestamp=datetime.now(timezone.utc),
            success=success,
            wait_time_ms=wait_time_ms,
        )

        with self._lock:
            self._events.append(event)
            # Prune old events
            cutoff = datetime.now(timezone.utc) - timedelta(seconds=self.window_seconds * 2)
            self._events = [e for e in self._events if e.timestamp > cutoff]

    def is_contended(self, tool_name: str) -> bool:
        """Check if a tool is currently contended."""
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=self.window_seconds)

        with self._lock:
            recent = [e for e in self._events if e.tool_name == tool_name and e.timestamp > cutoff]
            unique_agents = len(set(e.agent_id for e in recent))
            return unique_agents >= self.threshold

    def get_contention_level(self, tool_name: str) -> dict:
        """Get detailed contention info for a tool."""
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=self.window_seconds)

        with self._lock:
            recent = [e for e in self._events if e.tool_name == tool_name and e.timestamp > cutoff]

            if not recent:
                return {
                    "tool_name": tool_name,
                    "contended": False,
                    "unique_agents": 0,
                    "total_attempts": 0,
                    "avg_wait_ms": 0,
                }

            unique_agents = len(set(e.agent_id for e in recent))
            avg_wait = sum(e.wait_time_ms for e in recent) / len(recent)
            failures = sum(1 for e in recent if not e.success)

            return {
                "tool_name": tool_name,
                "contended": unique_agents >= self.threshold,
                "unique_agents": unique_agents,
                "total_attempts": len(recent),
                "failures": failures,
                "success_rate": (len(recent) - failures) / len(recent) if recent else 1.0,
                "avg_wait_ms": avg_wait,
            }

    def get_all_contended(self) -> list[str]:
        """Get list of all currently contended tools."""
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=self.window_seconds)

        with self._lock:
            recent = [e for e in self._events if e.timestamp > cutoff]
            tools = set(e.tool_name for e in recent)

            contended = []
            for tool in tools:
                tool_events = [e for e in recent if e.tool_name == tool]
                unique_agents = len(set(e.agent_id for e in tool_events))
                if unique_agents >= self.threshold:
                    contended.append(tool)

            return contended

    def suggest_policy(self, tool_name: str) -> ContentionPolicy:
        """Suggest a contention policy based on current state."""
        level = self.get_contention_level(tool_name)

        if not level["contended"]:
            return ContentionPolicy.WAIT  # No contention, just wait for lock

        if level["success_rate"] < 0.5:
            return ContentionPolicy.FALLBACK  # High failure rate, use fallback

        if level["avg_wait_ms"] > 5000:
            return ContentionPolicy.QUEUE  # Long waits, use queue

        return ContentionPolicy.WAIT


# Global monitor instance
_global_monitor: Optional[ContentionMonitor] = None


def get_contention_monitor() -> ContentionMonitor:
    """Get or create global contention monitor."""
    global _global_monitor
    if _global_monitor is None:
        _global_monitor = ContentionMonitor()
    return _global_monitor


@contextmanager
def tool_access(
    tool_name: str,
    resource: Optional[str] = None,
    agent_id: Optional[str] = None,
    policy: Optional[ContentionPolicy] = None,
    timeout: int = 60,
):
    """
    Context manager for safe tool access with contention handling.

    Usage:
        with tool_access("edit", resource="/path/to/file") as access:
            edit_file(path)
    """
    monitor = get_contention_monitor()

    # Check contention and determine policy
    if policy is None:
        policy = monitor.suggest_policy(tool_name)

    start_time = time.time()
    success = False

    try:
        if policy == ContentionPolicy.FAIL_FAST:
            lock = ToolLock(tool_name, resource, agent_id, timeout)
            status = lock.acquire(blocking=False)
            if status != LockStatus.ACQUIRED:
                raise RuntimeError(f"Tool {tool_name} is busy (fail-fast policy)")
            try:
                success = True
                yield lock
            finally:
                lock.release()

        elif policy in (ContentionPolicy.WAIT, ContentionPolicy.QUEUE):
            lock = ToolLock(tool_name, resource, agent_id, timeout)
            status = lock.acquire(blocking=True, timeout=timeout)
            if status != LockStatus.ACQUIRED:
                raise RuntimeError(f"Failed to acquire tool {tool_name}: {status.value}")
            try:
                success = True
                yield lock
            finally:
                lock.release()

        else:  # FALLBACK
            # Caller should handle fallback themselves
            raise RuntimeError(f"Tool {tool_name} requires fallback (contention too high)")

    finally:
        wait_time = (time.time() - start_time) * 1000
        monitor.record_attempt(tool_name, agent_id or "unknown", success, wait_time)


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Tool Contention Manager")
    parser.add_argument("command", choices=["status", "locks", "test"],
                        help="Command to run")
    parser.add_argument("--tool", "-t", help="Tool name")

    args = parser.parse_args()

    if args.command == "status":
        monitor = get_contention_monitor()
        contended = monitor.get_all_contended()
        print(f"Contended tools: {contended or 'None'}")

        if args.tool:
            level = monitor.get_contention_level(args.tool)
            print(json.dumps(level, indent=2))

    elif args.command == "locks":
        LOCKS_DIR.mkdir(parents=True, exist_ok=True)
        locks = list(LOCKS_DIR.glob("*.lock"))
        print(f"Active locks: {len(locks)}")
        for lock_file in locks:
            try:
                data = json.loads(lock_file.read_text())
                print(f"  - {lock_file.stem}: {data.get('agent_id')} ({data.get('resource')})")
            except Exception:
                print(f"  - {lock_file.stem}: (invalid)")

    elif args.command == "test":
        # Test lock acquisition
        print("Testing tool lock...")
        with ToolLock("test_tool", "test_resource", "test_agent") as lock:
            print(f"Lock acquired: {lock._lock_file}")
            time.sleep(1)
        print("Lock released")
        print("Test passed!")


if __name__ == "__main__":
    main()
