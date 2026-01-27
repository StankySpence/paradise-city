"""Backwards-compat shim - redirects to customs.integration

This module exists for backwards compatibility only.
All integration code has been moved to the customs/ building.

Please update your imports:
    OLD: from academy.integration import store_routing_outcome
    NEW: from customs.integration import store_routing_outcome
"""

# Re-export everything from customs.integration for backwards compatibility
from customs.integration import *  # noqa: F401, F403
from customs.integration import (
    ModeSelector,
    ModeSelection,
    ComplexityLevel,
    SensitivityLevel,
    RoutingOutcome,
    store_routing_outcome,
    query_routing_history,
    get_routing_stats,
    select_for_routing,
    select_for_port,
)

__all__ = [
    "ModeSelector",
    "ModeSelection",
    "ComplexityLevel",
    "SensitivityLevel",
    "RoutingOutcome",
    "store_routing_outcome",
    "query_routing_history",
    "get_routing_stats",
    "select_for_routing",
    "select_for_port",
]
