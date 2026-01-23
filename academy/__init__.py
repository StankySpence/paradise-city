"""
Paradise Academy - Reasoning Modes & Agent Assembly

The Academy manages the reasoning mode catalog and builds ready-to-spawn agents.
Can be used standalone or as part of Paradise City.

Usage:
    from paradise_academy import ModeCatalog, AgentBuilder

    catalog = ModeCatalog()
    mode = catalog.suggest(task="debug auth failure", level="intermediate")

    builder = AgentBuilder()
    agent_config = builder.build(type="researcher", mode=41, building="repairshop")
"""

from .catalog import ModeCatalog, ReasoningMode
from .assembly import AgentBuilder, AgentConfig

__version__ = "0.1.0"
__all__ = [
    "ModeCatalog",
    "ReasoningMode",
    "AgentBuilder",
    "AgentConfig",
]
