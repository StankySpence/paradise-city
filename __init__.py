"""
Paradise City - Multi-Agent Collaborative Infrastructure

A modular framework for building self-improving AI agent systems.
Each building can be used independently or as part of the full city.

4 Annexes containing buildings:

Command Annex (Thinking):
- Control Tower: Decisions, directives, planner, feedback, trust, Governor, Grid
- Academy: Reasoning modes, agent assembly, tier routing, swarm engine

Factory Annex (Building):
- Factory: Task orchestration, ticket lifecycle
- R&D: Research + experiments (unified Library + Lab)

QA Annex (Testing):
- Test Track: Automated test execution
- Repair Shop: Debugging workflows

Commons Annex (Shared Services):
- Memory: Cognee-powered knowledge management
- Museum: Documentation, maps, artifacts
- Locksmith: Credential vault (Rust)
- Postal: Human-in-the-loop output
- Infrastructure: Agent briefings, dispatch board
- Street Sweeper: Health monitoring, system checks

Usage:
    # Use individual buildings
    from paradise_city.factory import Orchestrator, Ticket
    from paradise_city.postal import PostalService
    from paradise_city.controltower import DirectiveIssuer
    from paradise_city.rnd import RnD, Library, Lab

    # Or import the full city
    from paradise_city import ParadiseCity

    city = ParadiseCity()
    city.dispatch.status()
"""

__version__ = "0.3.0"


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
