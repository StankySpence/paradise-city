"""
Customs - Request Policy, Routing & Validation

The Customs building handles all incoming requests before they reach other
buildings. It enforces policy, validates inputs, and routes requests to
the appropriate processing tier.

Responsibilities:
- Request validation and sanitization
- Policy enforcement (rate limits, permissions, content filtering)
- Tier routing decisions (fast/balanced/powerful)
- Model resolution (tier -> provider/model)
- Cost estimation and budget checks
- Request classification and tagging
- Quality checking and escalation
- Human-facing output review

Customs is the first checkpoint for all external requests entering
Paradise City.

Usage:
    from customs import TierRouter, route_task, get_routing_result, RoutingResult
    from customs import get_model, ModelSpec, ModelResolver, CommunicationStyle
    from customs import is_model_available, check_availability
    from customs import ModeSelector, store_routing_outcome, query_routing_history
    from customs import route_with_style
"""

# Tier Routing
# Availability Checking
from .availability import (
    AvailabilityChecker,
    AvailabilityResult,
    check_availability,
    get_checker,
    is_model_available,
    reset_checker,
)

# Human-Facing Review
from .human_review import (
    HumanReviewer,
    ReviewResult,
    get_reviewer,
    is_human_facing,
    reset_reviewer,
    review_for_human,
)

# Integration with Memory/Academy
from .integration import (
    ComplexityLevel,
    ModeSelection,
    ModeSelector,
    RoutingOutcome,
    SensitivityLevel,
    get_routing_stats,
    query_routing_history,
    select_for_port,  # Backwards compat alias
    select_for_routing,
    store_routing_outcome,
)

# Model Resolution
from .models import (
    CommunicationStyle,
    ModelResolver,
    ModelSpec,
    get_model,
    get_resolver,
    list_tiers,
    reset_resolver,
)

# Quality Checking
from .quality import (
    QualityChecker,
    QualityDimension,
    QualityResult,
    check_quality,
    should_escalate,
)
from .routing import (
    RoutingResult,
    TierRouter,
    get_router,
    get_routing_result,
    reset_router,
    route_task,
    route_to_tier,
    route_with_style,
)

# Tier Escalation
from .tier_escalation import (
    EscalationResult,
    Escalator,
    get_escalator,
    reset_escalator,
)

__version__ = "0.1.0"

__all__ = [
    # Routing
    "TierRouter",
    "RoutingResult",
    "route_task",
    "get_routing_result",
    "get_router",
    "reset_router",
    "route_to_tier",
    "route_with_style",
    # Models
    "CommunicationStyle",
    "ModelSpec",
    "ModelResolver",
    "get_model",
    "get_resolver",
    "reset_resolver",
    "list_tiers",
    # Availability
    "AvailabilityResult",
    "AvailabilityChecker",
    "is_model_available",
    "check_availability",
    "get_checker",
    "reset_checker",
    # Escalation
    "EscalationResult",
    "Escalator",
    "get_escalator",
    "reset_escalator",
    # Quality
    "QualityResult",
    "QualityChecker",
    "QualityDimension",
    "check_quality",
    "should_escalate",
    # Human Review
    "ReviewResult",
    "HumanReviewer",
    "review_for_human",
    "is_human_facing",
    "get_reviewer",
    "reset_reviewer",
    # Integration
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
