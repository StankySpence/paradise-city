#!/usr/bin/env python3
"""
Agent Validation Checks (Gaps 3.2, 3.3)

Gap 3.2: Agent Reports Wrong Building
- Validate agents are actually working on their assigned building
- Cross-reference agent outputs with expected building

Gap 3.3: Agent Infinite Loop Detection
- Detect agents doing the same operation repeatedly
- Catch agents that aren't making progress

USAGE:
    from streetsweeper.checks.agent_validation import (
        check_agent_building_assignment,
        check_agent_loops,
    )

    result1 = check_agent_building_assignment()
    result2 = check_agent_loops()
"""

import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
import json

# Import from parent for types
try:
    from ..sweeper import CheckResult, CheckStatus
except ImportError:
    from streetsweeper.sweeper import CheckResult, CheckStatus


# Configuration
PARADISE_DIR = Path.home() / ".autonomous" / "paradise-city"
FACTORY_DIR = Path.home() / ".autonomous" / "factory"
WATCHDOG_DIR = PARADISE_DIR / "immigration" / "watchdog"

# Loop detection thresholds
MAX_REPEATED_OPERATIONS = 5  # Same operation 5+ times = likely loop
LOOP_WINDOW_SECONDS = 300  # Look at last 5 minutes of activity
MIN_PROGRESS_THRESHOLD = 0.1  # Must make 10% progress per check

# Valid buildings (v3 Annexes architecture)
# NOTE: academy/library/lab deprecated - use port/customs/immigration/embassy/rnd
VALID_BUILDINGS = {
    "controltower", "factory", "testtrack", "repairshop",
    "rnd", "museum", "locksmith", "postal",
    "infrastructure", "streetsweeper", "memory",
    "port", "customs", "immigration", "embassy",
}


def check_agent_building_assignment() -> CheckResult:
    """
    Check that agents are working on their assigned buildings (Gap 3.2).

    Validates:
    1. Active agents have valid building assignments
    2. Agent outputs match their assigned building
    3. No agents claiming work from wrong building

    Returns:
        CheckResult with validation status
    """
    start_time = time.time()
    issues = []
    details = {"agents_checked": 0, "mismatches": []}

    # Check active agents in watchdog
    active_dir = WATCHDOG_DIR / "active"
    if active_dir.exists():
        for agent_file in active_dir.glob("*.json"):
            try:
                agent_data = json.loads(agent_file.read_text())
                agent_id = agent_data.get("agent_id", agent_file.stem)
                building = agent_data.get("building", "unknown")
                ticket_id = agent_data.get("ticket_id")

                details["agents_checked"] += 1

                # Check 1: Valid building
                if building.lower() not in VALID_BUILDINGS:
                    issues.append(f"Agent {agent_id} assigned to invalid building: {building}")
                    details["mismatches"].append({
                        "agent_id": agent_id,
                        "issue": "invalid_building",
                        "building": building,
                    })
                    continue

                # Check 2: If agent has a ticket, verify ticket matches building
                if ticket_id:
                    ticket_building = _get_ticket_building(ticket_id)
                    if ticket_building and ticket_building.lower() != building.lower():
                        issues.append(
                            f"Agent {agent_id} assigned to {building} but working on "
                            f"ticket from {ticket_building}"
                        )
                        details["mismatches"].append({
                            "agent_id": agent_id,
                            "issue": "building_mismatch",
                            "assigned_building": building,
                            "ticket_building": ticket_building,
                            "ticket_id": ticket_id,
                        })

            except Exception as e:
                issues.append(f"Error checking agent {agent_file.name}: {e}")

    duration_ms = (time.time() - start_time) * 1000

    if not issues:
        return CheckResult(
            name="agent_building_assignment",
            status=CheckStatus.PASSED,
            message=f"All {details['agents_checked']} agents correctly assigned",
            details=details,
            duration_ms=duration_ms,
        )
    else:
        return CheckResult(
            name="agent_building_assignment",
            status=CheckStatus.WARNING if len(issues) < 3 else CheckStatus.FAILED,
            message=f"Found {len(issues)} building assignment issues",
            details=details,
            duration_ms=duration_ms,
        )


def check_agent_loops() -> CheckResult:
    """
    Detect agents in infinite loops (Gap 3.3).

    Checks:
    1. Repeated identical operations
    2. Lack of progress over time
    3. Suspicious patterns (same file edited repeatedly, etc.)

    Returns:
        CheckResult with loop detection status
    """
    start_time = time.time()
    issues = []
    details = {
        "agents_checked": 0,
        "loops_detected": [],
        "no_progress": [],
    }

    # Check active agents
    active_dir = WATCHDOG_DIR / "active"
    if not active_dir.exists():
        return CheckResult(
            name="agent_loops",
            status=CheckStatus.PASSED,
            message="No active agents to check",
            details=details,
            duration_ms=(time.time() - start_time) * 1000,
        )

    for agent_file in active_dir.glob("*.json"):
        try:
            agent_data = json.loads(agent_file.read_text())
            agent_id = agent_data.get("agent_id", agent_file.stem)
            details["agents_checked"] += 1

            # Check for repeated operations in metadata
            metadata = agent_data.get("metadata", {})
            operations = metadata.get("operations", [])

            if operations:
                loop_info = _detect_operation_loop(operations)
                if loop_info:
                    issues.append(f"Agent {agent_id} in potential loop: {loop_info['pattern']}")
                    details["loops_detected"].append({
                        "agent_id": agent_id,
                        **loop_info,
                    })

            # Check for lack of progress
            spawned_at = agent_data.get("spawned_at")
            last_heartbeat = agent_data.get("last_heartbeat_at")
            progress = metadata.get("progress", 0)

            if spawned_at and last_heartbeat:
                no_progress = _check_progress_stall(
                    spawned_at, last_heartbeat, progress
                )
                if no_progress:
                    issues.append(f"Agent {agent_id} not making progress")
                    details["no_progress"].append({
                        "agent_id": agent_id,
                        "spawned_at": spawned_at,
                        "progress": progress,
                    })

        except Exception as e:
            issues.append(f"Error checking agent {agent_file.name}: {e}")

    # Also check for suspicious patterns in recent tickets
    ticket_loops = _check_ticket_churn()
    if ticket_loops:
        issues.extend(ticket_loops)
        details["ticket_churn"] = ticket_loops

    duration_ms = (time.time() - start_time) * 1000

    if not issues:
        return CheckResult(
            name="agent_loops",
            status=CheckStatus.PASSED,
            message=f"No loops detected in {details['agents_checked']} agents",
            details=details,
            duration_ms=duration_ms,
        )
    else:
        # Loops are serious - treat as failure
        return CheckResult(
            name="agent_loops",
            status=CheckStatus.FAILED if details["loops_detected"] else CheckStatus.WARNING,
            message=f"Detected {len(issues)} potential loop/stall issues",
            details=details,
            duration_ms=duration_ms,
        )


def _get_ticket_building(ticket_id: str) -> Optional[str]:
    """Get the building associated with a ticket."""
    # Check both factory locations
    for base_dir in [FACTORY_DIR, PARADISE_DIR / "factory"]:
        for status_dir in ["active", "pending", "blocked"]:
            ticket_path = base_dir / "tickets" / status_dir / f"{ticket_id}.json"
            if ticket_path.exists():
                try:
                    data = json.loads(ticket_path.read_text())
                    return data.get("building") or data.get("station")
                except Exception:
                    continue
    return None


def _detect_operation_loop(operations: list) -> Optional[dict]:
    """
    Detect if operations list shows a loop pattern.

    Looks for:
    1. Same operation repeated multiple times
    2. A short sequence of operations repeating
    """
    if len(operations) < MAX_REPEATED_OPERATIONS:
        return None

    # Count operation frequencies
    if isinstance(operations[0], dict):
        op_keys = [op.get("type", str(op)) for op in operations[-20:]]  # Last 20
    else:
        op_keys = [str(op) for op in operations[-20:]]

    counts = Counter(op_keys)
    most_common = counts.most_common(1)

    if most_common and most_common[0][1] >= MAX_REPEATED_OPERATIONS:
        return {
            "pattern": most_common[0][0],
            "count": most_common[0][1],
            "type": "repeated_operation",
        }

    # Check for repeating sequence (e.g., A-B-C-A-B-C)
    for seq_len in range(2, min(6, len(op_keys) // 2)):
        seq = tuple(op_keys[:seq_len])
        repeats = 0
        for i in range(0, len(op_keys) - seq_len + 1, seq_len):
            if tuple(op_keys[i:i + seq_len]) == seq:
                repeats += 1
        if repeats >= 3:
            return {
                "pattern": " -> ".join(seq),
                "count": repeats,
                "type": "repeating_sequence",
            }

    return None


def _check_progress_stall(
    spawned_at: str,
    last_heartbeat: str,
    progress: float,
) -> bool:
    """Check if an agent has stalled (not making progress)."""
    try:
        spawn_time = datetime.fromisoformat(spawned_at.replace("Z", "+00:00"))
        heartbeat_time = datetime.fromisoformat(last_heartbeat.replace("Z", "+00:00"))

        # How long has it been running?
        running_seconds = (heartbeat_time - spawn_time).total_seconds()

        # If running for more than 5 minutes with less than 10% progress, likely stalled
        if running_seconds > 300 and progress < MIN_PROGRESS_THRESHOLD:
            return True

        # If running for more than 10 minutes with less than 25% progress
        if running_seconds > 600 and progress < 0.25:
            return True

    except Exception:
        pass

    return False


def _check_ticket_churn() -> list[str]:
    """
    Check for ticket churn (same ticket being reopened repeatedly).

    This can indicate an agent loop where work keeps failing and retrying.
    """
    issues = []
    now = datetime.now(timezone.utc)
    window = timedelta(minutes=30)

    # Track ticket state changes
    ticket_changes: dict[str, list[str]] = {}

    for base_dir in [FACTORY_DIR, PARADISE_DIR / "factory"]:
        for status in ["active", "pending", "blocked", "completed"]:
            status_dir = base_dir / "tickets" / status
            if not status_dir.exists():
                continue

            for ticket_file in status_dir.glob("*.json"):
                try:
                    data = json.loads(ticket_file.read_text())
                    ticket_id = data.get("id", ticket_file.stem)

                    # Check if updated recently
                    updated_at = data.get("updated_at")
                    if updated_at:
                        update_time = datetime.fromisoformat(
                            updated_at.replace("Z", "+00:00")
                        )
                        if now - update_time < window:
                            if ticket_id not in ticket_changes:
                                ticket_changes[ticket_id] = []
                            ticket_changes[ticket_id].append(status)

                except Exception:
                    continue

    # Check for suspicious churn
    for ticket_id, states in ticket_changes.items():
        if len(states) >= 3:
            issues.append(
                f"Ticket {ticket_id} changed state {len(states)} times in 30 min: "
                f"{' -> '.join(states)}"
            )

    return issues


# Convenience function for both checks
def check_agent_validation() -> list[CheckResult]:
    """Run all agent validation checks."""
    return [
        check_agent_building_assignment(),
        check_agent_loops(),
    ]
