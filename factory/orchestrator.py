"""
Factory Orchestrator - Alias for Kitchen Orchestrator.

This module re-exports everything from kitchen.orchestrator for
backwards compatibility during the Kitchen → Factory transition.
"""

from kitchen.orchestrator import *
from kitchen.orchestrator import (
    Orchestrator,
    Ticket,
    Priority,
    TicketStatus,
    Thresholds,
    FileLock,
    get_governor,
    get_work_registry,
    get_escalation_engine,
    KITCHEN_ROOT,
    CONFIG_DIR,
    TICKETS_DIR,
    PASSES_DIR,
    PLATES_DIR,
    HEALTH_DIR,
    LOCKS_DB,
)

# Alias for new naming
FACTORY_ROOT = KITCHEN_ROOT
FactoryOrchestrator = Orchestrator
