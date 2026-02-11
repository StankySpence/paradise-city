"""Retry policies and circuit breaker for resilient API calls.

Provides:
- RetryPolicy: Configurable retry behavior with exponential backoff
- retry_with_backoff: Decorator/wrapper for automatic retries
- CircuitBreaker: Prevent cascading failures with circuit breaker pattern
"""
from __future__ import annotations

import asyncio
import functools
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, TypeVar, cast

T = TypeVar("T")


@dataclass
class RetryPolicy:
    """Configuration for retry behavior with exponential backoff.

    Attributes:
        max_retries: Maximum number of retry attempts
        backoff_factor: Multiplier for exponential backoff (delay = backoff_factor * 2^attempt)
        retry_on_status: HTTP status codes that should trigger retries
        max_delay: Maximum delay between retries in seconds
    """
    max_retries: int = 3
    backoff_factor: float = 0.5
    retry_on_status: list[int] = field(default_factory=lambda: [429, 500, 502, 503])
    max_delay: float = 30.0

    def calculate_delay(self, attempt: int) -> float:
        """Calculate backoff delay for given attempt number.

        Args:
            attempt: Current attempt number (0-indexed)

        Returns:
            Delay in seconds, capped at max_delay
        """
        delay = self.backoff_factor * (2 ** attempt)
        return min(delay, self.max_delay)


def retry_with_backoff(
    fn: Callable[..., T] | None = None,
    policy: RetryPolicy | None = None
) -> Callable[..., T]:
    """Decorator/wrapper that retries a function with exponential backoff.

    Can be used as a decorator or called directly:
        @retry_with_backoff
        def my_func(): ...

        @retry_with_backoff(policy=RetryPolicy(max_retries=5))
        def my_func(): ...

        result = retry_with_backoff(my_func, policy)()

    Works with both sync and async functions.

    Args:
        fn: Function to wrap (None when used as decorator factory)
        policy: RetryPolicy configuration (uses default if None)

    Returns:
        Wrapped function with retry logic
    """
    if policy is None:
        policy = RetryPolicy()

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        if asyncio.iscoroutinefunction(func):
            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> T:
                last_exception = None

                for attempt in range(policy.max_retries + 1):
                    try:
                        return await func(*args, **kwargs)
                    except Exception as e:
                        last_exception = e

                        # Check if we should retry
                        if attempt >= policy.max_retries:
                            break

                        # Check if error is retryable
                        if hasattr(e, "status_code"):
                            if e.status_code not in policy.retry_on_status:
                                raise

                        # Wait before retry
                        delay = policy.calculate_delay(attempt)
                        await asyncio.sleep(delay)

                # All retries exhausted
                raise last_exception  # type: ignore

            return cast(Callable[..., T], async_wrapper)
        else:
            @functools.wraps(func)
            def sync_wrapper(*args: Any, **kwargs: Any) -> T:
                last_exception = None

                for attempt in range(policy.max_retries + 1):
                    try:
                        return func(*args, **kwargs)
                    except Exception as e:
                        last_exception = e

                        # Check if we should retry
                        if attempt >= policy.max_retries:
                            break

                        # Check if error is retryable
                        if hasattr(e, "status_code"):
                            if e.status_code not in policy.retry_on_status:
                                raise

                        # Wait before retry
                        delay = policy.calculate_delay(attempt)
                        time.sleep(delay)

                # All retries exhausted
                raise last_exception  # type: ignore

            return cast(Callable[..., T], sync_wrapper)

    # Handle both decorator forms
    if fn is None:
        # Called with arguments: @retry_with_backoff(policy=...)
        return decorator
    else:
        # Called without arguments: @retry_with_backoff
        return decorator(fn)


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Failing, reject calls
    HALF_OPEN = "half_open"  # Testing if service recovered


class CircuitBreaker:
    """Circuit breaker to prevent cascading failures.

    States:
        CLOSED: Normal operation, calls pass through
        OPEN: Too many failures, reject all calls immediately
        HALF_OPEN: Testing recovery, allow limited calls

    Attributes:
        failure_threshold: Number of consecutive failures before opening circuit
        recovery_timeout: Seconds to wait before transitioning from OPEN to HALF_OPEN
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0
    ):
        """Initialize circuit breaker.

        Args:
            failure_threshold: Consecutive failures before opening circuit
            recovery_timeout: Seconds before attempting recovery
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time: float | None = None

    @property
    def state(self) -> CircuitState:
        """Current circuit state, auto-transitioning from OPEN to HALF_OPEN if timeout elapsed."""
        if self._state == CircuitState.OPEN and self._last_failure_time:
            elapsed = time.time() - self._last_failure_time
            if elapsed >= self.recovery_timeout:
                self._state = CircuitState.HALF_OPEN
                self._failure_count = 0

        return self._state

    def call(self, fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        """Execute function through circuit breaker.

        Args:
            fn: Function to call
            *args: Positional arguments for fn
            **kwargs: Keyword arguments for fn

        Returns:
            Result of fn(*args, **kwargs)

        Raises:
            RuntimeError: If circuit is OPEN
            Exception: Whatever fn raises
        """
        current_state = self.state

        if current_state == CircuitState.OPEN:
            raise RuntimeError("Circuit breaker is OPEN - service unavailable")

        try:
            result = fn(*args, **kwargs)
            self.record_success()
            return result
        except Exception as e:
            self.record_failure()
            raise e

    def record_success(self) -> None:
        """Record successful call, potentially closing circuit."""
        self._failure_count = 0
        if self._state == CircuitState.HALF_OPEN:
            self._state = CircuitState.CLOSED

    def record_failure(self) -> None:
        """Record failed call, potentially opening circuit."""
        self._failure_count += 1
        self._last_failure_time = time.time()

        if self._failure_count >= self.failure_threshold:
            self._state = CircuitState.OPEN
