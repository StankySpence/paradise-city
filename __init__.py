"""
Paradise City - Multi-Agent Collaborative Infrastructure

A modular framework for building self-improving AI agent systems.
Each building can be used independently or as part of the full city.

Buildings:
- Kitchen: Task orchestration and ticket lifecycle
- Postal: Cross-building message routing
- Infrastructure: Dispatch boards and agent briefings
- Test Track: Automated test execution
- Repair Shop: Debugging workflows
- Academy: Reasoning modes and agent assembly
- City Hall: Strategic decisions and swarm coordination
- Port: Multi-model routing and cost optimization
- Library: Research workflows
- Lab: Experiments and improvement discovery
- Museum: Documentation and artifact preservation
- Locksmith: Credential vault (Rust)

Usage:
    # Use individual buildings
    from paradise_city.kitchen import Kitchen, Ticket
    from paradise_city.postal import PostalService
    from paradise_city.controltower import DirectiveIssuer

    # Or import the full city
    from paradise_city import ParadiseCity

    city = ParadiseCity()
    city.dispatch.status()
"""

__version__ = "0.1.0"

# Lazy imports to allow individual building usage
def __getattr__(name):
    if name == "ParadiseCity":
        from .core import ParadiseCity
        return ParadiseCity
    raise AttributeError(f"module 'paradise_city' has no attribute '{name}'")

__all__ = [
    "ParadiseCity",
    "__version__",
]
