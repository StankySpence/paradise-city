"""Key rotation management for Locksmith.

Provides key rotation capabilities with audit trail:
- Archive old credentials with timestamps
- Track key age and expiration
- Identify keys needing rotation

Usage:
    from locksmith.rotation import rotate_key, check_key_age, get_expiring_keys

    # Rotate a key
    result = rotate_key("github_token", "ghp_new_value_12345")
    # Returns: {"key_name": "github_token", "rotated_at": "...",
    #           "previous_age_days": 45, "archived": True}

    # Check key age
    age = check_key_age("github_token")
    # Returns: 0 (days since rotation), or -1 if never rotated

    # Find expiring keys
    expiring = get_expiring_keys(max_age_days=90)
    # Returns: [{"key_name": "old_key", "age_days": 120, "rotated_at": "..."}]

Storage:
    JSON files stored at: ~/.autonomous/paradise-city/locksmith/rotations/
    Event logs at: ~/.autonomous/paradise-city/locksmith/rotations/events/
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional


class RotationError(Exception):
    """Raised when rotation operations fail."""
    pass


def _get_rotation_dir() -> Path:
    """Get rotation storage directory, creating if needed."""
    rotation_dir = Path.home() / ".autonomous" / "paradise-city" / "locksmith" / "rotations"
    rotation_dir.mkdir(parents=True, exist_ok=True)
    return rotation_dir


def _get_rotation_file(key_name: str) -> Path:
    """Get rotation file path for a key."""
    rotation_dir = _get_rotation_dir()
    safe_name = key_name.replace("/", "_").replace("\\", "_")
    return rotation_dir / f"{safe_name}.json"


def _load_rotation_data(key_name: str) -> dict:
    """Load rotation data for a key."""
    rotation_file = _get_rotation_file(key_name)
    if not rotation_file.exists():
        return {
            "key_name": key_name,
            "current": None,
            "history": [],
        }

    try:
        with open(rotation_file, 'r') as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        raise RotationError(f"Failed to load rotation data for {key_name}: {e}")


def _save_rotation_data(key_name: str, data: dict) -> None:
    """Save rotation data for a key."""
    rotation_file = _get_rotation_file(key_name)
    try:
        with open(rotation_file, 'w') as f:
            json.dump(data, f, indent=2)
        # Set secure permissions (owner read/write only)
        os.chmod(rotation_file, 0o600)
    except IOError as e:
        raise RotationError(f"Failed to save rotation data for {key_name}: {e}")


def rotate_key(key_name: str, new_value: str) -> dict:
    """Rotate a key by archiving old value and storing new one.

    Args:
        key_name: Identifier for the key being rotated
        new_value: New credential value

    Returns:
        dict with rotation details:
            - key_name: Key identifier
            - rotated_at: ISO timestamp
            - previous_age_days: Days since last rotation (or None)
            - archived: Whether old value was archived

    Raises:
        RotationError: If rotation fails
    """
    data = _load_rotation_data(key_name)
    now = datetime.utcnow()
    rotation_timestamp = now.isoformat() + "Z"

    # Calculate previous key age if exists
    previous_age_days: Optional[int] = None
    if data["current"]:
        try:
            last_rotation = datetime.fromisoformat(
                data["current"]["rotated_at"].rstrip("Z")
            )
            previous_age_days = (now - last_rotation).days
        except (KeyError, ValueError):
            pass  # Ignore if timestamp malformed

    # Archive current value if exists
    archived = False
    if data["current"]:
        archived_entry = {
            "value": data["current"]["value"],
            "rotated_at": data["current"]["rotated_at"],
            "archived_at": rotation_timestamp,
        }
        data["history"].append(archived_entry)
        archived = True

    # Store new current value
    data["current"] = {
        "value": new_value,
        "rotated_at": rotation_timestamp,
    }

    # Save updated rotation data
    _save_rotation_data(key_name, data)

    # Log rotation event
    _log_rotation_event(key_name, rotation_timestamp, archived)

    return {
        "key_name": key_name,
        "rotated_at": rotation_timestamp,
        "previous_age_days": previous_age_days,
        "archived": archived,
    }


def check_key_age(key_name: str) -> int:
    """Check how many days since key was last rotated.

    Args:
        key_name: Identifier for the key

    Returns:
        Number of days since last rotation, or -1 if never rotated
    """
    data = _load_rotation_data(key_name)

    if not data["current"]:
        return -1

    try:
        rotated_at = datetime.fromisoformat(
            data["current"]["rotated_at"].rstrip("Z")
        )
        now = datetime.utcnow()
        age_days = (now - rotated_at).days
        return age_days
    except (KeyError, ValueError):
        return -1


def get_expiring_keys(max_age_days: int = 90) -> list:
    """Get list of keys that need rotation.

    Args:
        max_age_days: Maximum age before key needs rotation (default: 90)

    Returns:
        List of dicts with key rotation info:
            - key_name: Key identifier
            - age_days: Days since last rotation
            - rotated_at: Last rotation timestamp
    """
    rotation_dir = _get_rotation_dir()
    expiring_keys = []

    for rotation_file in rotation_dir.glob("*.json"):
        try:
            with open(rotation_file, 'r') as f:
                data = json.load(f)

            if not data.get("current"):
                continue

            key_name = data["key_name"]
            age_days = check_key_age(key_name)

            if age_days >= max_age_days:
                expiring_keys.append({
                    "key_name": key_name,
                    "age_days": age_days,
                    "rotated_at": data["current"]["rotated_at"],
                })
        except (json.JSONDecodeError, IOError, KeyError):
            continue  # Skip malformed files

    # Sort by age (oldest first)
    expiring_keys.sort(key=lambda x: x["age_days"], reverse=True)

    return expiring_keys


def _log_rotation_event(key_name: str, timestamp: str, archived: bool) -> None:
    """Log rotation event to audit trail."""
    log_dir = _get_rotation_dir() / "events"
    log_dir.mkdir(exist_ok=True)

    # Use date-based log files
    date_str = timestamp[:10]  # YYYY-MM-DD
    log_file = log_dir / f"{date_str}.jsonl"

    event = {
        "event": "key_rotated",
        "key_name": key_name,
        "timestamp": timestamp,
        "archived": archived,
    }

    try:
        with open(log_file, 'a') as f:
            f.write(json.dumps(event) + "\n")
        os.chmod(log_file, 0o600)
    except IOError:
        pass  # Don't fail rotation if logging fails
