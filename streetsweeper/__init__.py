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

Remediation:
- sweeper.remediate() - Fix detected issues
- sweeper.fix() - Convenience method with force option
- sweeper.get_remediation_plan() - Preview what would be fixed

Usage:
    from streetsweeper import Sweeper, SweepLevel

    sweeper = Sweeper()
    report = sweeper.sweep("quick")
    print(f"Health: {report.overall_health}")

    # Fix issues
    if report.overall_health != "healthy":
        fix_report = sweeper.fix()
        print(f"Fixed: {fix_report.to_dict()['summary']}")
"""

from .sweeper import (
    Sweeper,
    SweepLevel,
    SweepReport,
    CheckResult,
    CheckStatus,
)

from .remediation import (
    RemediationStatus,
    RemediationAction,
    RemediationPlan,
    RemediationResult,
    RemediationReport,
)

__all__ = [
    # Sweeper
    "Sweeper",
    "SweepLevel",
    "SweepReport",
    "CheckResult",
    "CheckStatus",
    # Remediation
    "RemediationStatus",
    "RemediationAction",
    "RemediationPlan",
    "RemediationResult",
    "RemediationReport",
]

__version__ = "2.0.0"  # Major version bump for remediation feature
