"""
Paradise Academy - Reasoning Modes, Agent Assembly & Model Routing.

The Academy manages the full agent lifecycle:
- 80 reasoning modes for different thinking patterns
- Agent assembly (mode + model + context)
- Model routing (Ollama, Gemini, Claude, Antigrav, Kiro)
- Sensitivity-based provider selection

The Port building has been absorbed into Academy.

Usage:
    from academy import AcademyRouter, AgentBuilder

    router = AcademyRouter()
    result = router.route(task="debug auth", sensitivity="internal")

    builder = AgentBuilder()
    config = builder.build(type="researcher", building="repairshop")
"""

from .catalog import SkillTree, SkillTree as ModeCatalog, ReasoningMode
from .assembly import AgentBuilder, AgentConfig, SWARM_PROFILES
from .router import AcademyRouter, ModelRouter, ModelProvider, RoutingResult

__version__ = "0.2.0"
__all__ = [
    # Mode catalog
    "SkillTree",
    "ModeCatalog",
    "ReasoningMode",
    # Agent assembly
    "AgentBuilder",
    "AgentConfig",
    "SWARM_PROFILES",
    # Routing (absorbed from Port)
    "AcademyRouter",
    "ModelRouter",  # Backwards compatibility alias
    "ModelProvider",
    "RoutingResult",
]
