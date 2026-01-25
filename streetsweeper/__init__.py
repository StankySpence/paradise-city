"""
Street Sweeper - Health Monitoring for Paradise City.

The Street Sweeper performs proactive health checks across the city:
- Building health (all buildings importable and functional)
- State file integrity (JSON valid, no corruption)
- Budget monitoring (Governor alerts)
- Orphan detection (stale work items)

Sweep Levels:
- quick: Fast checks only (buildings, state)
- standard: Quick + budget + orphans (default)
- deep: Standard + detailed analysis (requires POWERFUL tier - future)
- forensic: Full audit with Opus analysis (future)

Usage:
    from streetsweeper import Sweeper, SweepLevel

    sweeper = Sweeper()
    report = sweeper.sweep("quick")
    print(f"Health: {report.overall_health}")
"""

from .sweeper import (
    Sweeper,
    SweepLevel,
    SweepReport,
    CheckResult,
    CheckStatus,
)

__all__ = [
    "Sweeper",
    "SweepLevel",
    "SweepReport",
    "CheckResult",
    "CheckStatus",
]

__version__ = "1.0.0"
