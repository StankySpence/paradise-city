"""
Paradise Kitchen - Task Orchestration Building

DEPRECATION NOTICE: The Kitchen is being renamed to Factory in v3.
Please use `from factory import ...` for new code.

The Kitchen handles ticket lifecycle, station routing, and task execution.
Can be used standalone or as part of Paradise City.

Usage:
    # New way (preferred):
    from factory import Orchestrator, Ticket

    # Old way (deprecated but still works):
    from kitchen import Orchestrator, Ticket
"""

import warnings
import os

# Show deprecation warning (can be suppressed with env var)
if not os.environ.get("KITCHEN_NO_DEPRECATION_WARN"):
    warnings.warn(
        "The 'kitchen' module is deprecated. Use 'factory' instead.",
        DeprecationWarning,
        stacklevel=2
    )

from .orchestrator import (
    Ticket,
    TicketStatus,
    Orchestrator,
)
from .daemon import KitchenDaemon
from .passes import PassManager
from .heat import HeatManager
from .trust import TrustManager

__version__ = "1.0.0-deprecated"
__all__ = [
    "Ticket",
    "TicketStatus",
    "Orchestrator",
    "KitchenDaemon",
    "PassManager",
    "HeatManager",
    "TrustManager",
]
