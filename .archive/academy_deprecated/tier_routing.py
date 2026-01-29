"""Backwards-compat shim - redirects to customs.routing

This module exists for backwards compatibility only.
All tier routing code has been moved to the customs/ building.

Please update your imports:
    OLD: from academy.tier_routing import route_task
    NEW: from customs.routing import route_task
"""

# Re-export everything from customs.routing for backwards compatibility
from customs.routing import *  # noqa: F401, F403
from customs.routing import (
    TierRouter,
    RoutingResult,
    route_task,
    get_routing_result,
    get_router,
    reset_router,
    route_to_tier,
)

__all__ = [
    "TierRouter",
    "RoutingResult",
    "route_task",
    "get_routing_result",
    "get_router",
    "reset_router",
    "route_to_tier",
]
