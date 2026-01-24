"""
Paradise Kitchen - Task Orchestration Building

The Kitchen handles ticket lifecycle, station routing, and task execution.
Can be used standalone or as part of Paradise City.

Usage:
    from paradise_kitchen import Kitchen, Ticket, Station

    kitchen = Kitchen()
    ticket = kitchen.create_ticket("implement feature X")
    kitchen.route(ticket)
"""

from .orchestrator import (
    Ticket,
    TicketStatus,
    Orchestrator,
)
from .daemon import KitchenDaemon
from .passes import PassManager
from .heat import HeatManager
from .trust import TrustManager

__version__ = "0.1.0"
__all__ = [
    "Ticket",
    "TicketStatus",
    "Orchestrator",
    "KitchenDaemon",
    "PassManager",
    "HeatManager",
    "TrustManager",
]
