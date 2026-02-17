"""
Paradise City Control Tower - Strategic Decisions, Swarm Coordination & Resource Allocation

Control Tower manages:
- Directives and strategic decisions
- Project registry
- Swarm execution
- Resource allocation (Governor)
- Work registry and conflict detection

Usage:
    from controltower import DirectiveIssuer, ProjectRegistry, SwarmLauncher
    from controltower import Governor, get_governor, WorkRegistry, get_registry

    # Directives
    directives = DirectiveIssuer()
    directive_id = directives.issue("add logging to postal")

    # Projects
    registry = ProjectRegistry()
    projects = registry.list()

    # Swarms
    swarms = SwarmLauncher()
    swarm_id = swarms.launch("AUDIT", input="review code quality")

    # Governor (budget management)
    gov = get_governor()
    approved, msg = gov.request_spawn("factory", 0.10, "worker")
    gov.record_spend("factory", 0.08, "task completed")

    # Work Registry (conflict detection)
    work_registry = get_registry()
    conflicts = work_registry.check_conflicts(["auth", "security"])
"""

from .approval_workflow import (
    ApprovalRequest,
    ApprovalStatus,
    ApprovalWorkflow,
    AutoApprovalPolicy,
    RiskLevel,
)
from .decisions import DecisionEngine
from .directives import Directive, DirectiveIssuer, DirectiveStatus
from .feedback import Feedback, get_feedback
from .governor import (
    BudgetState,
    Checkpoint,
    CheckpointManager,
    FeasibilityResult,
    GateState,
    Governor,
    PressureLevel,
    ResourceGate,
    get_governor,
    reset_governor,
)
from .planner import ExecutionPlan
from .projects import Project, ProjectRegistry, ProjectStatus
from .radar import Radar, get_radar
from .registry import ActiveWork, WorkRegistry, get_registry
from .swarms import SwarmLauncher, SwarmProfile
from .timekeeper import TimeKeeper, get_timekeeper
from .trust import AgentLifespan, TrustLevel, TrustManager

__version__ = "0.3.0"
__all__ = [
    # Directives
    "DirectiveIssuer",
    "Directive",
    "DirectiveStatus",
    # Projects
    "ProjectRegistry",
    "Project",
    "ProjectStatus",
    # Swarms
    "SwarmLauncher",
    "SwarmProfile",
    # Decisions
    "DecisionEngine",
    # Registry
    "WorkRegistry",
    "get_registry",
    "ActiveWork",
    # Governor
    "Governor",
    "get_governor",
    "reset_governor",
    "BudgetState",
    "ResourceGate",
    "GateState",
    "PressureLevel",
    "FeasibilityResult",
    "Checkpoint",
    "CheckpointManager",
    # Feedback
    "Feedback",
    "get_feedback",
    # Planner
    "ExecutionPlan",
    # Radar
    "Radar",
    "get_radar",
    # TimeKeeper
    "TimeKeeper",
    "get_timekeeper",
    # Approval
    "ApprovalWorkflow",
    "ApprovalRequest",
    "ApprovalStatus",
    "RiskLevel",
    "AutoApprovalPolicy",
    # Trust (Gap 9.2)
    "TrustManager",
    "TrustLevel",
    "AgentLifespan",
]
