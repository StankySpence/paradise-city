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

from .escalation import (
    AutoDelegationPolicy,
    EscalationChannel,
    EscalationManager,
    EscalationRequest,
    EscalationStatus,
    EscalationUrgency,
)
from .handoff_protocol import HandoffPhase, HandoffProtocol, ReceiverAvailability
from .postal import Handoff, HandoffStatus, PostalService
from .routes import VALID_ROUTES

# Optional Slack integration (requires slack_sdk)
try:
    from .slack_bots import (
        ANNEX_CHANNELS,
        BUILDING_CONFIGS,
        CONTROL_CHANNEL,
        SYSTEM_CHANNEL,
        BotRegistry,
        BuildingBot,
        get_building_bot,
        get_registry,
    )
    from .slack_channel import AlertSeverity, SlackChannel, get_slack_channel

    _SLACK_AVAILABLE = True
except ImportError:
    # Slack SDK not installed - provide None placeholders
    SlackChannel = None
    AlertSeverity = None
    get_slack_channel = None
    BotRegistry = None
    BuildingBot = None
    get_building_bot = None
    get_registry = None
    ANNEX_CHANNELS = None
    SYSTEM_CHANNEL = None
    CONTROL_CHANNEL = None
    BUILDING_CONFIGS = None
    _SLACK_AVAILABLE = False

__version__ = "0.3.0"

# Core exports (always available)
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

# Optional Slack exports (when slack_sdk is installed)
if _SLACK_AVAILABLE:
    __all__.extend(
        [
            "SlackChannel",
            "AlertSeverity",
            "get_slack_channel",
            "BotRegistry",
            "BuildingBot",
            "get_building_bot",
            "get_registry",
            "ANNEX_CHANNELS",
            "SYSTEM_CHANNEL",
            "CONTROL_CHANNEL",
            "BUILDING_CONFIGS",
        ]
    )
