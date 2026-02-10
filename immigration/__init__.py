"""
Immigration - Agent Assembly, Skills & Swarm Management

The Immigration building handles agent lifecycle management, from assembly
to skill assignment to swarm coordination.

Responsibilities:
- Agent assembly and configuration
- Skill tree management and capability matching
- Swarm engine coordination for parallel execution
- Agent registration and identity management
- Capability discovery and assignment
- Staffing management for building positions

Immigration ensures the right agents with the right skills are available
for incoming work.

This module was consolidated from Academy's agent-related functionality.
Academy now focuses solely on model routing (Customs building).

Usage:
    from immigration import AgentBuilder, SkillTree, SwarmEngine

    # Build an agent
    builder = AgentBuilder()
    config = builder.build(agent_type="researcher", building="rnd")

    # Work with skill tree
    tree = SkillTree()
    mode = tree.get_mode(41)

    # Run a swarm
    engine = SwarmEngine()
    result = engine.run_swarm("audit", {"task": "Review auth"})
"""

# Skill Tree (Reasoning Modes)
# Agent Assembly
from .assembly import (
    MODE_CLUSTERS,
    SWARM_PROFILES,
    AgentBuilder,
    AgentConfig,
    assemble_agent,
)
from .assembly import (
    ReasoningMode as AssemblyReasoningMode,  # Internal version
)
from .assembly import (
    SkillTree as AssemblySkillTree,  # Internal version
)
from .skill_tree import (
    ModeCatalog,  # Backwards compat alias
    ModeTier,
    ReasoningMode,
    SkillTree,
)

# Staffing Management
from .staffing import (
    BuildingStaff,
    Position,
    StaffingManager,
    StaffingRoster,
    get_staffing_manager,
    get_staffing_status,
    provision_building,
)

# Swarm Display
from .swarm_display import (
    SwarmProgressTracker,
    get_provider_icon,
    get_status_icon,
    render_compact,
    render_progress,
    render_progress_bar,
    render_result,
)

# Swarm Engine
from .swarm_engine import (
    AgentStatus,
    PartialCompletionState,
    SwarmAgent,
    SwarmCompletionPolicy,
    SwarmEngine,
    SwarmResult,
    run_swarm,
    run_swarm_async,
    run_swarm_with_lifecycle,
    run_swarm_with_lifecycle_async,
    spawn_agents,
)

# Synthesis (consensus detection)
from .synthesis import (
    Claim,
    ConsensusItem,
    SynthesisResult,
    Synthesizer,
    find_consensus,
    synthesize_results,
)

# Watchdog
from .watchdog import (
    AgentState,
    AgentWatchdog,
    TrackedAgent,
)

__version__ = "0.1.0"

__all__ = [
    # Skill Tree
    "SkillTree",
    "ModeCatalog",
    "ReasoningMode",
    "ModeTier",
    # Agent Assembly
    "AgentBuilder",
    "AgentConfig",
    "SWARM_PROFILES",
    "MODE_CLUSTERS",
    "assemble_agent",
    # Swarm Engine
    "SwarmEngine",
    "SwarmAgent",
    "SwarmResult",
    "AgentStatus",
    "SwarmCompletionPolicy",
    "PartialCompletionState",
    "spawn_agents",
    "run_swarm",
    "run_swarm_async",
    "run_swarm_with_lifecycle",
    "run_swarm_with_lifecycle_async",
    # Staffing
    "StaffingManager",
    "StaffingRoster",
    "Position",
    "BuildingStaff",
    "get_staffing_manager",
    "provision_building",
    "get_staffing_status",
    # Synthesis
    "Synthesizer",
    "SynthesisResult",
    "ConsensusItem",
    "Claim",
    "find_consensus",
    "synthesize_results",
    # Display
    "SwarmProgressTracker",
    "render_progress",
    "render_result",
    "render_compact",
    "render_progress_bar",
    "get_provider_icon",
    "get_status_icon",
    # Watchdog
    "AgentWatchdog",
    "TrackedAgent",
    "AgentState",
]
