"""
Rate Limiter for Paradise City.

Token bucket implementation for controlling request rates.
Used by Suggestions API and other rate-sensitive endpoints.
"""

import json
import logging
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

RATE_LIMIT_DIR = Path.home() / ".autonomous" / "paradise-city" / "rate-limits"


@dataclass
class RateLimitConfig:
    """Configuration for a rate limiter."""

    name: str
    window_seconds: int = 60
    max_requests: int = 10
    burst_allowance: int = 0  # Extra requests allowed in burst


@dataclass
class RateLimitState:
    """State tracking for rate limiting."""

    timestamps: list[float] = field(default_factory=list)
    last_cleanup: float = field(default_factory=time.time)


class RateLimiter:
    """
    Thread-safe rate limiter using sliding window.

    Usage:
        limiter = RateLimiter(RateLimitConfig("api_endpoint", window_seconds=60, max_requests=10))
        if limiter.allow():
            # Process request
        else:
            # Rate limited
    """

    def __init__(self, config: RateLimitConfig, persist: bool = True):
        self.config = config
        self.persist = persist
        self._lock = threading.Lock()
        self._state = RateLimitState()

        if persist:
            self._load_state()

    def _state_file(self) -> Path:
        """Get path to state file."""
        RATE_LIMIT_DIR.mkdir(parents=True, exist_ok=True)
        return RATE_LIMIT_DIR / f"{self.config.name}.json"

    def _load_state(self) -> None:
        """Load persisted state from disk."""
        try:
            state_file = self._state_file()
            if state_file.exists():
                data = json.loads(state_file.read_text())
                self._state.timestamps = data.get("timestamps", [])
                self._state.last_cleanup = data.get("last_cleanup", time.time())
        except Exception as e:
            logger.warning(f"Failed to load rate limit state for {self.config.name}: {e}")
            self._state = RateLimitState()

    def _save_state(self) -> None:
        """Persist state to disk."""
        if not self.persist:
            return
        try:
            state_file = self._state_file()
            state_file.write_text(
                json.dumps(
                    {"timestamps": self._state.timestamps, "last_cleanup": self._state.last_cleanup}
                )
            )
        except Exception as e:
            logger.warning(f"Failed to save rate limit state for {self.config.name}: {e}")

    def _cleanup_old_timestamps(self, now: float) -> None:
        """Remove timestamps outside the window."""
        cutoff = now - self.config.window_seconds
        self._state.timestamps = [ts for ts in self._state.timestamps if ts > cutoff]
        self._state.last_cleanup = now

    def allow(self) -> bool:
        """
        Check if a request should be allowed.

        Returns True if under rate limit, False if rate limited.
        Records the timestamp if allowed.
        """
        with self._lock:
            now = time.time()
            self._cleanup_old_timestamps(now)

            effective_limit = self.config.max_requests + self.config.burst_allowance

            if len(self._state.timestamps) >= effective_limit:
                logger.info(
                    f"Rate limit exceeded for {self.config.name}: "
                    f"{len(self._state.timestamps)}/{self.config.max_requests} "
                    f"in {self.config.window_seconds}s"
                )
                return False

            self._state.timestamps.append(now)
            self._save_state()
            return True

    def get_status(self) -> dict:
        """Get current rate limit status."""
        with self._lock:
            now = time.time()
            self._cleanup_old_timestamps(now)

            return {
                "name": self.config.name,
                "current_count": len(self._state.timestamps),
                "max_requests": self.config.max_requests,
                "window_seconds": self.config.window_seconds,
                "remaining": max(0, self.config.max_requests - len(self._state.timestamps)),
                "reset_at": min(self._state.timestamps) + self.config.window_seconds
                if self._state.timestamps
                else None,
            }

    def reset(self) -> None:
        """Reset rate limit state."""
        with self._lock:
            self._state = RateLimitState()
            self._save_state()


# Pre-configured rate limiters for common use cases
_limiters: dict[str, RateLimiter] = {}


def get_limiter(name: str, window_seconds: int = 60, max_requests: int = 10) -> RateLimiter:
    """
    Get or create a rate limiter by name.

    Args:
        name: Unique identifier for the rate limiter
        window_seconds: Time window for rate limiting
        max_requests: Maximum requests allowed in window

    Returns:
        RateLimiter instance
    """
    if name not in _limiters:
        config = RateLimitConfig(name, window_seconds, max_requests)
        _limiters[name] = RateLimiter(config)
    return _limiters[name]


def check_rate_limit(name: str, window_seconds: int = 60, max_requests: int = 10) -> bool:
    """
    Check if a request should be allowed under rate limiting.

    This is the simple interface matching the shell version in ~/.claude/lib/security.sh.

    Args:
        name: Unique identifier for the rate limiter
        window_seconds: Time window for rate limiting
        max_requests: Maximum requests allowed in window

    Returns:
        True if request is allowed, False if rate limited
    """
    limiter = get_limiter(name, window_seconds, max_requests)
    return limiter.allow()


def get_rate_limit_status(name: str) -> Optional[dict]:
    """Get status of a rate limiter by name."""
    if name in _limiters:
        return _limiters[name].get_status()
    return None


def reset_rate_limit(name: str) -> None:
    """Reset a rate limiter by name."""
    if name in _limiters:
        _limiters[name].reset()


def get_all_limiters_status() -> dict[str, dict]:
    """
    Get status of all active rate limiters.

    Returns:
        Dictionary mapping limiter names to their status dicts.
        Useful for debugging rate limit issues and monitoring.

    Example:
        >>> status = get_all_limiters_status()
        >>> for name, info in status.items():
        ...     print(f"{name}: {info['current_count']}/{info['max_requests']}")
    """
    return {name: limiter.get_status() for name, limiter in _limiters.items()}


def list_active_limiters() -> list[str]:
    """Get names of all active rate limiters."""
    return list(_limiters.keys())
