"""
Paradise Postal - Cross-Building Message Routing

The Postal service handles handoffs and messages between buildings.
Can be used standalone or as part of Paradise City.

Usage:
    from postal import PostalService, Handoff, EscalationManager

    postal = PostalService()
    handoff = postal.send("factory", "testtrack", item_id="TKT-001")
    postal.track(handoff.id)

    # Human escalation (Gaps 8.1, 8.2)
    escalation = EscalationManager()
    escalation.escalate("Need approval for budget increase", urgency="high")
"""

from .postal import PostalService, Handoff, HandoffStatus
from .routes import VALID_ROUTES
from .handoff_protocol import HandoffProtocol, HandoffPhase, ReceiverAvailability
from .escalation import (
    EscalationManager,
    EscalationRequest,
    EscalationChannel,
    EscalationUrgency,
    EscalationStatus,
    AutoDelegationPolicy,
)

__version__ = "0.2.0"
__all__ = [
    "PostalService",
    "Handoff",
    "HandoffStatus",
    "VALID_ROUTES",
    "HandoffProtocol",
    "HandoffPhase",
    "ReceiverAvailability",
    "EscalationManager",
    "EscalationRequest",
    "EscalationChannel",
    "EscalationUrgency",
    "EscalationStatus",
    "AutoDelegationPolicy",
]
