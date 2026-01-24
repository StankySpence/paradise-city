#!/usr/bin/env python3
"""
Shared retry logic for Paradise City buildings.

USAGE:
    from core.retry import RetryConfig, RetryStrategy, should_retry, get_delay

    config = RetryConfig(max_attempts=3, strategy=RetryStrategy.EXPONENTIAL)

    for attempt in range(config.max_attempts):
        if should_retry(attempt, config):
            delay = get_delay(attempt, config)
            time.sleep(delay)
            # retry the operation
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class RetryStrategy(Enum):
    """Retry delay calculation strategies."""
    EXPONENTIAL = "exponential"  # 1s, 2s, 4s, 8s... (2^n)
    LINEAR = "linear"            # 1s, 2s, 3s, 4s... (n+1)
    FIXED = "fixed"              # 3s, 3s, 3s... (constant)


@dataclass
class RetryConfig:
    """
    Configuration for retry behavior.

    Attributes:
        max_attempts: Maximum number of retry attempts (default: 3)
        strategy: Delay calculation strategy (default: EXPONENTIAL)
        base_delay_seconds: Initial delay in seconds (default: 1.0)
        max_delay_seconds: Maximum delay cap (default: 60.0)
        jitter: Add randomness to delay (0.0-1.0, default: 0.0)
    """
    max_attempts: int = 3
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL
    base_delay_seconds: float = 1.0
    max_delay_seconds: float = 60.0
    jitter: float = 0.0

    # Track state for stateful retry sequences
    _current_attempt: int = field(default=0, repr=False)

    def reset(self):
        """Reset attempt counter for reuse."""
        self._current_attempt = 0

    def next_attempt(self) -> bool:
        """
        Check if another attempt is allowed and increment counter.

        Returns:
            True if another attempt is allowed, False if exhausted
        """
        if self._current_attempt >= self.max_attempts:
            return False
        self._current_attempt += 1
        return True

    @property
    def attempts_remaining(self) -> int:
        """Number of attempts remaining."""
        return max(0, self.max_attempts - self._current_attempt)

    @property
    def current_attempt(self) -> int:
        """Current attempt number (1-indexed)."""
        return self._current_attempt


def get_delay(attempt: int, config: RetryConfig) -> float:
    """
    Calculate delay for a given attempt number.

    Args:
        attempt: Zero-indexed attempt number
        config: Retry configuration

    Returns:
        Delay in seconds (capped at max_delay_seconds)
    """
    if config.strategy == RetryStrategy.EXPONENTIAL:
        delay = config.base_delay_seconds * (2 ** attempt)
    elif config.strategy == RetryStrategy.LINEAR:
        delay = config.base_delay_seconds * (attempt + 1)
    else:  # FIXED
        delay = config.base_delay_seconds

    # Apply cap
    delay = min(delay, config.max_delay_seconds)

    # Apply jitter if configured
    if config.jitter > 0:
        import random
        jitter_range = delay * config.jitter
        delay += random.uniform(-jitter_range, jitter_range)
        delay = max(0, delay)  # Ensure non-negative

    return delay


def should_retry(attempt: int, config: RetryConfig) -> bool:
    """
    Check if another retry attempt should be made.

    Args:
        attempt: Zero-indexed attempt number
        config: Retry configuration

    Returns:
        True if attempt < max_attempts
    """
    return attempt < config.max_attempts


# Preset configurations for common use cases
RETRY_QUICK = RetryConfig(
    max_attempts=2,
    strategy=RetryStrategy.FIXED,
    base_delay_seconds=0.5,
)

RETRY_STANDARD = RetryConfig(
    max_attempts=3,
    strategy=RetryStrategy.EXPONENTIAL,
    base_delay_seconds=1.0,
    max_delay_seconds=30.0,
)

RETRY_PERSISTENT = RetryConfig(
    max_attempts=5,
    strategy=RetryStrategy.EXPONENTIAL,
    base_delay_seconds=2.0,
    max_delay_seconds=60.0,
    jitter=0.1,
)
