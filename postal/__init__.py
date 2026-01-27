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
from .slack_channel import SlackChannel, AlertSeverity, get_slack_channel
from .slack_bots import (
    BotRegistry,
    BuildingBot,
    get_building_bot,
    get_registry,
    ANNEX_CHANNELS,
    SYSTEM_CHANNEL,
    CONTROL_CHANNEL,
    BUILDING_CONFIGS,
)

__version__ = "0.3.0"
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
    "SlackChannel",
    "AlertSeverity",
    "get_slack_channel",
    "BotRegistry",
    "BuildingBot",
    "get_building_bot",
    "get_registry",
    # Channel configuration
    "ANNEX_CHANNELS",
    "SYSTEM_CHANNEL",
    "CONTROL_CHANNEL",
    "BUILDING_CONFIGS",
]
