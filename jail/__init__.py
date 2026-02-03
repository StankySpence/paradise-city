"""
Jail Building - Isolation Services for Untrusted Workloads.

The Jail provides security isolation:
- Container management with security hardening
- Network quarantine via pf firewall
- Circuit breakers for failure isolation
- Resource limiting for workloads

Usage:
    from jail import JailManager, ContainerConfig, ContainerStatus
    from jail.circuit_breaker.breaker import CircuitBreaker

    # Incarcerate a workload
    manager = JailManager()
    config = ContainerConfig(
        name="agent-sandbox",
        image="python:3.11-slim",
        policy="openclaw",
    )
    container_id = manager.incarcerate(config)

    # Check status
    status = manager.status("agent-sandbox")

    # Release when done
    manager.release("agent-sandbox")
"""

from jail.circuit_breaker.breaker import (
    CircuitBreaker,
    CircuitBreakerOpen,
    CircuitState,
)
from jail.containers.manager import (
    JAIL_STATE_DIR,
    ContainerConfig,
    ContainerState,
    ContainerStatus,
    JailManager,
)
from jail.containers.policies import (
    DEFAULT_POLICY,
    ResourceLimits,
    SecurityPolicy,
    get_policy,
)
from jail.network.firewall import (
    FirewallManager,
    apply_policy,
    remove_policy,
)
from jail.network.whitelist import (
    WhitelistEntry,
    is_allowed,
    load_whitelist,
)

__version__ = "1.0.0"
__all__ = [
    # Container management
    "JailManager",
    "ContainerConfig",
    "ContainerStatus",
    "ContainerState",
    "JAIL_STATE_DIR",
    # Security policies
    "SecurityPolicy",
    "ResourceLimits",
    "get_policy",
    "DEFAULT_POLICY",
    # Circuit breaker
    "CircuitBreaker",
    "CircuitState",
    "CircuitBreakerOpen",
    # Network
    "load_whitelist",
    "is_allowed",
    "WhitelistEntry",
    "FirewallManager",
    "apply_policy",
    "remove_policy",
]
