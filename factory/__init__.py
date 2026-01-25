"""
Factory Building - Task Execution Infrastructure.

The Factory (formerly Kitchen) manages the execution of work:
- Ticket lifecycle and orchestration
- Worker station coordination
- Threshold monitoring and escalation
- Cost tracking via Governor

This is an alias for Kitchen during the v3 transition.
Eventually, Kitchen will be deprecated.

Usage:
    from factory import Orchestrator
    from factory.orchestrator import Ticket, Priority, TicketStatus
"""

import warnings

# Re-export everything from kitchen
from kitchen.orchestrator import (
    Orchestrator,
    Ticket,
    Priority,
    TicketStatus,
    Thresholds,
    FileLock,
    KITCHEN_ROOT as FACTORY_ROOT,
    TICKETS_DIR,
    PASSES_DIR,
    PLATES_DIR,
    HEALTH_DIR,
)

try:
    from kitchen.daemon import KitchenDaemon as FactoryDaemon
except ImportError:
    FactoryDaemon = None

try:
    from kitchen.escalation import EscalationEngine, EscalationType, EscalationAction
except ImportError:
    EscalationEngine = None
    EscalationType = None
    EscalationAction = None

try:
    from kitchen.heat import HeatMonitor
except ImportError:
    HeatMonitor = None

try:
    from kitchen.passes import PassManager, WorkerPass
except ImportError:
    PassManager = None
    WorkerPass = None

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
]

__version__ = "2.0.0"


def _show_deprecation_notice():
    """Show that this is a transitional alias."""
    # Only show in verbose mode
    import os
    if os.environ.get("FACTORY_VERBOSE"):
        print("[Factory] Using factory module (alias for kitchen)")
