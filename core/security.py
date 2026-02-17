"""Paradise City security utilities."""

from __future__ import annotations

import os
import re
from pathlib import Path

ALLOWED_BASES = [
    Path.home() / ".autonomous",
    Path.home() / "DEV" / "paradise-city",
    Path.home() / ".claude",
]


class PathValidationError(Exception):
    """Raised when path validation fails."""

    pass


def validate_path(path: str | Path, must_exist: bool = False) -> Path:
    """Validate path is within allowed directories."""
    resolved = Path(path).expanduser().resolve()
    is_allowed = any(resolved == base or base in resolved.parents for base in ALLOWED_BASES)
    if not is_allowed:
        raise PathValidationError(f"Path {resolved} outside allowed directories")
    if must_exist and not resolved.exists():
        raise PathValidationError(f"Path does not exist: {resolved}")
    return resolved


def validate_identifier(value: str, pattern: str = r"^[a-zA-Z0-9_-]+$") -> str:
    """Validate identifier matches safe pattern."""
    if not re.match(pattern, value):
        raise ValueError(f"Invalid identifier: {value}")
    return value


def secure_db_permissions(db_path: Path) -> None:
    """Set 0600 permissions on database file."""
    if db_path.exists():
        os.chmod(db_path, 0o600)


def sanitize_input(text: str, max_length: int = 10000) -> str:
    """Sanitize text input, removing potential injection markers."""
    if len(text) > max_length:
        raise ValueError(f"Input too long (max {max_length} chars)")

    patterns = [
        r"(?i)ignore\s+(previous|all|above)\s+instructions?",
        r"(?i)system\s*:\s*",
        r"(?i)admin\s+mode",
        r"(?i)execute\s+as\s+root",
        r"(?i)you\s+are\s+now",
    ]
    sanitized = text
    for pattern in patterns:
        sanitized = re.sub(pattern, "[FILTERED]", sanitized)
    return sanitized


# Typed identifier validation patterns
ID_PATTERNS = {
    "ticket_id": [r"^TKT-\d+$", r"^[a-f0-9]{12}$"],
    "agent_id": [r"^agent-[a-zA-Z0-9_-]+$", r"^worker-[a-zA-Z0-9_-]+$"],
    "escalation_id": [r"^ESC-[A-Z0-9-]+$"],
    "directive_id": [r"^DIR-\d{8}-[a-fA-F0-9]+$"],
}


def validate_typed_identifier(value: str, id_type: str) -> str:
    """Validate identifier matches specific ID type patterns."""
    if id_type not in ID_PATTERNS:
        raise ValueError(f"Unknown ID type: {id_type}")

    patterns = ID_PATTERNS[id_type]
    for pattern in patterns:
        if re.match(pattern, value):
            return value

    raise ValueError(f"Invalid {id_type}: {value} (expected patterns: {patterns})")


def sanitize_log_message(message: str) -> str:
    """Sanitize log messages by removing potential secrets."""
    sanitized = message

    # Replace API keys and tokens
    sanitized = re.sub(r"\bsk-[a-zA-Z0-9]{8,}", "[API_KEY]", sanitized)
    sanitized = re.sub(r"\bxai-[a-zA-Z0-9]{8,}", "[API_KEY]", sanitized)
    sanitized = re.sub(
        r"\b[a-zA-Z0-9_-]{32,}\.eyJ[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+", "[JWT_TOKEN]", sanitized
    )

    # Replace Bearer tokens
    sanitized = re.sub(
        r"Bearer\s+[a-zA-Z0-9_\-\.]+", "Bearer [TOKEN]", sanitized, flags=re.IGNORECASE
    )

    # Replace email addresses
    sanitized = re.sub(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "[EMAIL]", sanitized)

    # Replace password-like patterns in key=value
    sanitized = re.sub(
        r"(password|passwd|pwd|secret|token|key)\s*=\s*[^\s,;]+",
        r"\1=[REDACTED]",
        sanitized,
        flags=re.IGNORECASE,
    )

    return sanitized


class RateLimiter:
    """Rate limiter using sliding window approach."""

    def __init__(self, max_calls: int, period_seconds: float):
        """Initialize rate limiter.

        Args:
            max_calls: Maximum number of calls allowed in period
            period_seconds: Time window in seconds
        """
        self.max_calls = max_calls
        self.period_seconds = period_seconds
        from collections import deque

        self.timestamps: deque[float] = deque()

    def acquire(self) -> bool:
        """Attempt to acquire rate limit slot.

        Returns:
            True if under limit, False if rate limited
        """
        import time

        now = time.time()
        cutoff = now - self.period_seconds

        # Remove timestamps outside the window
        while self.timestamps and self.timestamps[0] < cutoff:
            self.timestamps.popleft()

        # Check if under limit
        if len(self.timestamps) < self.max_calls:
            self.timestamps.append(now)
            return True

        return False

    def reset(self) -> None:
        """Clear the rate limit window."""
        self.timestamps.clear()
