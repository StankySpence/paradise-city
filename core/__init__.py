"""Core shared infrastructure for Paradise City."""

from .bootstrap import Bootstrap, BootstrapPhase, BootstrapState
from .rate_limiter import (
    RateLimitConfig,
    RateLimiter,
    check_rate_limit,
    get_limiter,
    get_rate_limit_status,
    reset_rate_limit,
)
from .rejection_handler import (
    GovernorRejectionHandler,
    RejectionResolution,
    ResolutionType,
)
from .retry import RetryConfig, RetryStrategy, get_delay, should_retry
from .schemas import DirectivePayload, TicketPayload
from .security import (
    ALLOWED_BASES,
    PathValidationError,
    sanitize_input,
    secure_db_permissions,
    validate_identifier,
    validate_path,
)
from .terminology import (
    ALLOWED_CONTEXTS,
    BUILDING_DESCRIPTIONS,
    BUILDINGS,
    DEPRECATED,
    PRIORITIES,
    STATION_ALIASES,
    STATIONS,
    TRUST_LEVELS,
    get_replacement,
    is_deprecated,
    is_valid_building,
    is_valid_station,
    normalize_station,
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
