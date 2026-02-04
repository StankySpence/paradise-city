"""
Tool handlers for Mayor.

These functions execute the actual tool logic when Mayor decides to use a tool.
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)

# Module-level references (set by main.py)
_suggest_directive_fn = None
_get_trust_status_fn = None


def set_suggest_directive_handler(fn):
    """Set the suggest_directive implementation."""
    global _suggest_directive_fn
    _suggest_directive_fn = fn


def set_get_trust_status_handler(fn):
    """Set the get_trust_status implementation."""
    global _get_trust_status_fn
    _get_trust_status_fn = fn


def handle_suggest_directive(
    goal: str,
    target_building: str,
    priority: str = "P2",
    context: str | None = None,
    reasoning: str | None = None,
) -> dict[str, Any]:
    """
    Handle the suggest_directive tool call.

    Sends a suggestion to Control Tower via the Suggestions API.

    Args:
        goal: What should be done
        target_building: Target building
        priority: P0-P3
        context: Additional context
        reasoning: Why this matters

    Returns:
        Result from Suggestions API
    """
    if _suggest_directive_fn is None:
        logger.warning("suggest_directive handler not configured")
        return {"status": "error", "reason": "Handler not configured"}

    logger.info(f"Suggesting directive: {goal} -> {target_building} ({priority})")

    try:
        # The actual function is async, but we need sync for tool handlers
        # main.py should set up the wrapper appropriately
        result = _suggest_directive_fn(
            goal=goal,
            target_building=target_building,
            priority=priority,
            context=context,
            reasoning=reasoning,
        )
        return result
    except Exception as e:
        logger.error(f"suggest_directive failed: {e}")
        return {"status": "error", "reason": str(e)}


def handle_get_trust_status() -> dict[str, Any]:
    """
    Handle the get_trust_status tool call.

    Gets current trust level from Control Tower.

    Returns:
        Trust status dict with level, label, and stats
    """
    if _get_trust_status_fn is None:
        logger.warning("get_trust_status handler not configured")
        return {
            "trust_level": 0,
            "trust_label": "Unknown",
            "suggestions_accepted": 0,
            "suggestions_total": 0,
            "error": "Handler not configured",
        }

    logger.info("Getting trust status")

    try:
        result = _get_trust_status_fn()
        return result
    except Exception as e:
        logger.error(f"get_trust_status failed: {e}")
        return {
            "trust_level": 0,
            "trust_label": "Error",
            "suggestions_accepted": 0,
            "suggestions_total": 0,
            "error": str(e),
        }


# Convenience dict for registering all handlers
TOOL_HANDLERS = {
    "suggest_directive": handle_suggest_directive,
    "get_trust_status": handle_get_trust_status,
}
