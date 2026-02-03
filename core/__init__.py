"""Core shared infrastructure for Paradise City."""

from .retry import RetryConfig, RetryStrategy, should_retry, get_delay
from .bootstrap import Bootstrap, BootstrapPhase, BootstrapState
from .rejection_handler import (
    GovernorRejectionHandler,
    RejectionResolution,
    ResolutionType,
)
from .schemas import TicketPayload, DirectivePayload
from .security import (
    PathValidationError,
    validate_path,
    validate_identifier,
    secure_db_permissions,
    sanitize_input,
    ALLOWED_BASES,
)
from .rate_limiter import (
    RateLimiter,
    RateLimitConfig,
    check_rate_limit,
    get_limiter,
    get_rate_limit_status,
    reset_rate_limit,
)
from .terminology import (
    STATIONS,
    STATION_ALIASES,
    BUILDINGS,
    BUILDING_DESCRIPTIONS,
    DEPRECATED,
    ALLOWED_CONTEXTS,
    TRUST_LEVELS,
    PRIORITIES,
    is_deprecated,
    get_replacement,
    is_valid_station,
    normalize_station,
    is_valid_building,
)

__all__ = [
    # Retry
    "RetryConfig",
    "RetryStrategy",
    "should_retry",
    "get_delay",
    # Bootstrap
    "Bootstrap",
    "BootstrapPhase",
    "BootstrapState",
    # Rejection Handler
    "GovernorRejectionHandler",
    "RejectionResolution",
    "ResolutionType",
    # Schemas
    "TicketPayload",
    "DirectivePayload",
    # Security
    "PathValidationError",
    "validate_path",
    "validate_identifier",
    "secure_db_permissions",
    "sanitize_input",
    "ALLOWED_BASES",
    # Rate Limiting
    "RateLimiter",
    "RateLimitConfig",
    "check_rate_limit",
    "get_limiter",
    "get_rate_limit_status",
    "reset_rate_limit",
    # Terminology (single source of truth)
    "STATIONS",
    "STATION_ALIASES",
    "BUILDINGS",
    "BUILDING_DESCRIPTIONS",
    "DEPRECATED",
    "ALLOWED_CONTEXTS",
    "TRUST_LEVELS",
    "PRIORITIES",
    "is_deprecated",
    "get_replacement",
    "is_valid_station",
    "normalize_station",
    "is_valid_building",
]
