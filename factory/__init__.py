"""
Factory Building - Task Execution Infrastructure.

The Factory manages the execution of work:
- Ticket lifecycle and orchestration
- Worker station coordination
- Threshold monitoring and escalation
- Cost tracking via Governor

Usage:
    from factory import Orchestrator
    from factory.orchestrator import Ticket, Priority, TicketStatus
"""

# Re-export everything from factory modules (standalone, no factory dependency)
from factory.orchestrator import (
    FACTORY_ROOT as FACTORY_ROOT,
)
from factory.orchestrator import (
    HEALTH_DIR,
    PASSES_DIR,
    PLATES_DIR,
    TICKETS_DIR,
    FileLock,
    Orchestrator,
    Priority,
    Thresholds,
    Ticket,
    TicketStatus,
)

# Catch TypeError alongside ImportError — Python 3.9 can't evaluate
# the 3.10+ union syntax (Type | None) used in some downstream modules.
try:
    from factory.daemon import FactoryDaemon as FactoryDaemon
except (ImportError, TypeError):
    FactoryDaemon = None

try:
    from controltower.escalation import EscalationAction, EscalationEngine, EscalationType
except (ImportError, TypeError):
    EscalationEngine = None
    EscalationType = None
    EscalationAction = None

try:
    from factory.heat import HeatMonitor
except (ImportError, TypeError):
    HeatMonitor = None

try:
    from factory.passes import PassManager, WorkerPass
except (ImportError, TypeError):
    PassManager = None
    WorkerPass = None

try:
    from factory.supervisor import (
        FactorySupervisor,
        ReviewDecision,
        SupervisorReview,
        get_supervisor,
    )
except (ImportError, TypeError):
    FactorySupervisor = None
    SupervisorReview = None
    ReviewDecision = None
    get_supervisor = None

try:
    from factory.protocol import HEAT_LEVEL_MAP, STATION_MAP
except (ImportError, TypeError):
    STATION_MAP = None
    HEAT_LEVEL_MAP = None

try:
    from factory.project_integration import (
        ProjectTicket,
        ProjectTicketIntegration,
    )
except (ImportError, TypeError):
    ProjectTicketIntegration = None
    ProjectTicket = None

__all__ = [
    # Core
    "Orchestrator",
    "Ticket",
    "Priority",
    "TicketStatus",
    "Thresholds",
    "FileLock",
    "FACTORY_ROOT",
    "TICKETS_DIR",
    "PASSES_DIR",
    "PLATES_DIR",
    "HEALTH_DIR",
    # Daemon
    "FactoryDaemon",
    # Escalation
    "EscalationEngine",
    "EscalationType",
    "EscalationAction",
    # Monitoring
    "HeatMonitor",
    # Passes
    "PassManager",
    "WorkerPass",
    # Supervisor
    "FactorySupervisor",
    "SupervisorReview",
    "ReviewDecision",
    "get_supervisor",
    # Protocol
    "STATION_MAP",
    "HEAT_LEVEL_MAP",
    # Project Integration
    "ProjectTicketIntegration",
    "ProjectTicket",
]

__version__ = "3.0.0"
