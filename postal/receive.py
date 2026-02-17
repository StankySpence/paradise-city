#!/usr/bin/env python3
"""
Postal Receive - CLI endpoint for external handoffs.

USAGE:
    echo '{"source":"test","payload":{"msg":"hello"}}' | python -m postal.receive
    python -m postal.receive --file handoff.json
    python -m postal.receive --validate-only < handoff.json

Accepts handoffs from external systems (Moltbot, scripts, etc.)
and routes them into Paradise City's Postal inbox.
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

# Security imports
try:
    from core.security import validate_json
except ImportError:

    def validate_json(raw: str, max_size: int = 1048576) -> dict:
        """Fallback JSON validation."""
        if len(raw) > max_size:
            raise ValueError(f"Payload too large: {len(raw)} > {max_size}")
        return json.loads(raw)


INBOX_PATH = Path.home() / ".autonomous" / "paradise-city" / "postal" / "inbox"
TRACKING_PATH = Path.home() / ".autonomous" / "paradise-city" / "postal" / "tracking"


def generate_handoff_id() -> str:
    """Generate unique handoff ID."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")[:20]
    return f"H-{ts}"


def validate_handoff(data: dict) -> dict:
    """
    Validate handoff payload structure.

    Required fields:
        - source: Origin system (e.g., "moltbot", "cli")
        - payload: The actual content/message

    Optional fields:
        - destination: Target building (default: "controltower")
        - priority: normal/high/urgent (default: "normal")
        - handoff_id: Custom ID (auto-generated if not provided)
        - metadata: Additional context
    """
    required = ["source", "payload"]
    for field in required:
        if field not in data:
            raise ValueError(f"Missing required field: {field}")

    # Validate source is a string
    if not isinstance(data["source"], str):
        raise ValueError("source must be a string")

    # Validate payload exists (can be dict, list, or string)
    if data["payload"] is None:
        raise ValueError("payload cannot be null")

    # Set defaults
    data.setdefault("destination", "controltower")
    data.setdefault("priority", "normal")
    data.setdefault("metadata", {})

    # Validate priority
    valid_priorities = ["normal", "high", "urgent"]
    if data["priority"] not in valid_priorities:
        raise ValueError(f"priority must be one of: {valid_priorities}")

    return data


def receive_handoff(data: dict) -> dict:
    """
    Process and store an incoming handoff.

    Args:
        data: Validated handoff data

    Returns:
        Result dict with handoff_id and status
    """
    validated = validate_handoff(data)

    # Generate or use provided ID
    handoff_id = validated.get("handoff_id") or generate_handoff_id()
    validated["handoff_id"] = handoff_id
    validated["received_at"] = datetime.now(timezone.utc).isoformat()
    validated["status"] = "received"

    # Ensure directories exist
    INBOX_PATH.mkdir(parents=True, exist_ok=True)
    TRACKING_PATH.mkdir(parents=True, exist_ok=True)

    # Write to inbox
    inbox_file = INBOX_PATH / f"{handoff_id}.json"
    inbox_file.write_text(json.dumps(validated, indent=2))

    # Write tracking record
    tracking = {
        "handoff_id": handoff_id,
        "source": validated.get("source", "unknown"),
        "destination": validated.get("destination"),
        "priority": validated.get("priority"),
        "status": "received",
        "received_at": validated["received_at"],
    }
    tracking_file = TRACKING_PATH / f"{handoff_id}.json"
    tracking_file.write_text(json.dumps(tracking, indent=2))

    return {"success": True, "handoff_id": handoff_id, "status": "received"}


def list_pending() -> list[dict]:
    """List pending handoffs in inbox."""
    if not INBOX_PATH.exists():
        return []

    pending = []
    for f in INBOX_PATH.glob("H-*.json"):
        try:
            data = json.loads(f.read_text())
            if data.get("status") == "received":
                pending.append(
                    {
                        "handoff_id": data.get("handoff_id"),
                        "source": data.get("source"),
                        "destination": data.get("destination"),
                        "priority": data.get("priority"),
                        "received_at": data.get("received_at"),
                    }
                )
        except (json.JSONDecodeError, OSError):
            continue

    return sorted(pending, key=lambda x: x.get("received_at", ""), reverse=True)


def main():
    parser = argparse.ArgumentParser(
        description="Postal Receive Endpoint",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Receive from stdin
    echo '{"source":"moltbot","payload":{"message":"hello"}}' | python -m postal.receive

    # Receive from file
    python -m postal.receive --file handoff.json

    # Validate only (no write)
    python -m postal.receive --validate-only < handoff.json

    # List pending handoffs
    python -m postal.receive --list
        """,
    )
    parser.add_argument("--file", "-f", help="Read from file instead of stdin")
    parser.add_argument("--validate-only", action="store_true", help="Validate without storing")
    parser.add_argument("--list", "-l", action="store_true", help="List pending handoffs")
    args = parser.parse_args()

    # List mode
    if args.list:
        pending = list_pending()
        if pending:
            print(json.dumps(pending, indent=2))
        else:
            print("[]")
        return

    # Read input
    try:
        if args.file:
            raw = Path(args.file).read_text()
        else:
            raw = sys.stdin.read()
    except Exception as e:
        print(json.dumps({"success": False, "error": f"Failed to read input: {e}"}))
        sys.exit(1)

    if not raw.strip():
        print(json.dumps({"success": False, "error": "Empty input"}))
        sys.exit(1)

    # Parse and validate
    try:
        data = validate_json(raw)
    except (ValueError, json.JSONDecodeError) as e:
        print(json.dumps({"success": False, "error": f"Invalid JSON: {e}"}))
        sys.exit(1)

    # Validate-only mode
    if args.validate_only:
        try:
            validate_handoff(data)
            print(json.dumps({"success": True, "valid": True}))
        except ValueError as e:
            print(json.dumps({"success": False, "error": str(e)}))
            sys.exit(1)
        return

    # Process handoff
    try:
        result = receive_handoff(data)
        print(json.dumps(result))
    except ValueError as e:
        print(json.dumps({"success": False, "error": str(e)}))
        sys.exit(1)
    except OSError as e:
        print(json.dumps({"success": False, "error": f"Failed to write: {e}"}))
        sys.exit(1)


if __name__ == "__main__":
    main()
