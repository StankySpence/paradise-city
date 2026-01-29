"""
Academy - DEPRECATED

This module has been split into three new buildings:

- customs/     - Policy, routing, validation, tier management
- immigration/ - Agent assembly, skill tree, swarm engine
- embassy/     - Provider adapters (Ollama, Claude, Gemini, etc.)

Imports here are for backwards compatibility only. Please update to new paths.

OLD (deprecated):
    from academy import AgentBuilder, SkillTree, TierRouter
    from academy.embassies import OllamaAdapter
    from academy.tier_routing import route_task

NEW (preferred):
    from immigration import AgentBuilder, SkillTree
    from customs import TierRouter, route_task
    from embassy import OllamaAdapter

The AcademyRouter is still available from academy.router for unified routing,
but consider using customs/embassy directly for more granular control.
"""

__version__ = "0.4.0"  # Bumped for Academy split

# =============================================================================
# Re-exports from Immigration (Agent Assembly, Skills, Swarm)
# =============================================================================
from immigration import (
    # Skill Tree
    SkillTree,
    ModeCatalog,
    ReasoningMode,
    ModeTier,
    # Agent Assembly
    AgentBuilder,
    AgentConfig,
    SWARM_PROFILES,
    MODE_CLUSTERS,
    assemble_agent,
    # Swarm Engine
    SwarmEngine,
    SwarmAgent,
    SwarmResult,
    AgentStatus,
    SwarmCompletionPolicy,
    PartialCompletionState,
    spawn_agents,
    run_swarm,
    run_swarm_async,
    # Staffing
    StaffingManager,
    StaffingRoster,
    get_staffing_manager,
    provision_building,
    get_staffing_status,
    # Synthesis
    Synthesizer,
    SynthesisResult,
    ConsensusItem,
    find_consensus,
    synthesize_results,
    # Watchdog
    AgentWatchdog,
    TrackedAgent,
    AgentState,
)

# =============================================================================
# Re-exports from Customs (Tier Routing, Models, Policy)
# =============================================================================
from customs import (
    # Tier Routing
    TierRouter,
    RoutingResult as CustomsRoutingResult,
    route_task,
    get_routing_result,
    route_to_tier,
    # Model Resolution
    ModelSpec,
    get_model,
    # Availability
    is_model_available,
    check_availability,
    # Escalation
    Escalator,
    get_escalator,
    # Quality
    check_quality,
    should_escalate,
    # Human Review
    review_for_human,
    is_human_facing,
    get_reviewer,
    # Integration
    ModeSelector,
    store_routing_outcome,
    query_routing_history,
    get_routing_stats,
)

# =============================================================================
# Re-exports from Embassy (Provider Adapters)
# =============================================================================
from embassy import (
    EmbassyAdapter,
    OllamaAdapter,
    ClaudeAdapter,
    GeminiAdapter,
    KiroAdapter,
    AntigravAdapter,
    get_ollama_adapter,
    get_claude_adapter,
    get_gemini_adapter,
)

# =============================================================================
# Native Academy - Router (facade over customs + embassy)
# =============================================================================
from .router import (
    AcademyRouter,
    ModelRouter,  # Alias for AcademyRouter
    ModelProvider,
    RoutingResult,
)

__all__ = [
    # ===== Immigration Re-exports =====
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
    # Staffing
    "StaffingManager",
    "StaffingRoster",
    "get_staffing_manager",
    "provision_building",
    "get_staffing_status",
    # Synthesis
    "Synthesizer",
    "SynthesisResult",
    "ConsensusItem",
    "find_consensus",
    "synthesize_results",
    # Watchdog
    "AgentWatchdog",
    "TrackedAgent",
    "AgentState",
    # ===== Customs Re-exports =====
    # Tier Routing
    "TierRouter",
    "route_task",
    "get_routing_result",
    "route_to_tier",
    # Models
    "ModelSpec",
    "get_model",
    # Availability
    "is_model_available",
    "check_availability",
    # Escalation
    "Escalator",
    "get_escalator",
    # Quality
    "check_quality",
    "should_escalate",
    # Human Review
    "review_for_human",
    "is_human_facing",
    "get_reviewer",
    # Integration
    "ModeSelector",
    "store_routing_outcome",
    "query_routing_history",
    "get_routing_stats",
    # ===== Embassy Re-exports =====
    "EmbassyAdapter",
    "OllamaAdapter",
    "ClaudeAdapter",
    "GeminiAdapter",
    "KiroAdapter",
    "AntigravAdapter",
    "get_ollama_adapter",
    "get_claude_adapter",
    "get_gemini_adapter",
    # ===== Native Academy =====
    "AcademyRouter",
    "ModelRouter",
    "ModelProvider",
    "RoutingResult",
]
