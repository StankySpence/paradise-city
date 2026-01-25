"""
Paradise Postal - Cross-Building Message Routing

The Postal service handles handoffs and messages between buildings.
Can be used standalone or as part of Paradise City.

Usage:
    from paradise_postal import PostalService, Handoff

    postal = PostalService()
    handoff = postal.send("factory", "testtrack", item_id="TKT-001")
    postal.track(handoff.id)
"""

from .postal import PostalService, Handoff, HandoffStatus
from .routes import VALID_ROUTES

__version__ = "0.1.0"
__all__ = [
    "PostalService",
    "Handoff",
    "HandoffStatus",
    "VALID_ROUTES",
]
