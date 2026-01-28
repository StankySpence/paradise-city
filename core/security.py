"""Paradise City security utilities."""
import os
import re
from pathlib import Path
from typing import Optional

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
    is_allowed = any(
        resolved == base or base in resolved.parents
        for base in ALLOWED_BASES
    )
    if not is_allowed:
        raise PathValidationError(f"Path {resolved} outside allowed directories")
    if must_exist and not resolved.exists():
        raise PathValidationError(f"Path does not exist: {resolved}")
    return resolved

def validate_identifier(value: str, pattern: str = r'^[a-zA-Z0-9_-]+$') -> str:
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
        r'(?i)ignore\s+(previous|all|above)\s+instructions?',
        r'(?i)system\s*:\s*',
        r'(?i)admin\s+mode',
        r'(?i)execute\s+as\s+root',
        r'(?i)you\s+are\s+now',
    ]
    sanitized = text
    for pattern in patterns:
        sanitized = re.sub(pattern, '[FILTERED]', sanitized)
    return sanitized
