#!/usr/bin/env python3
"""
Factory Trust - Thin wrapper around Control Tower trust management.

CONSOLIDATED: This module re-exports from controltower.trust.
The Control Tower owns trust management for all entities (agents, buildings, stations).
Factory uses these exports for backward compatibility.

Trust Levels:
- L0 (Probation): Everything reviewed - new or >5% failure rate
- L1 (Trusted): P1+ reviewed - <5% failure rate
- L2 (Senior): P0 only reviewed - <2% failure rate
- L3 (Expert): Exceptions only - <1% failure rate

Usage:
    from factory.trust import TrustManager, TrustLevel

    manager = TrustManager()
    level = manager.get_level("builder")  # Returns TrustLevel
    manager.record_outcome("builder", "success")
"""

# Re-export everything from Control Tower's canonical implementation
from controltower.trust import (
    # Enums
    TrustLevel,
    AgentLifespan,
    # Dataclasses
    TrustRecord,
    ReviewRequirement,
    # Constants
    TEMP_AGENT_RULES,
    REVIEW_REQUIREMENTS,
    # Main class
    TrustManager,
    # Singleton access
    get_trust_manager,
    reset_trust_manager,
    subscribe_to_grid,
)

from pathlib import Path

# Factory-specific paths (for any code that still references these)
FACTORY_ROOT = Path.home() / ".autonomous" / "factory"
TRUST_DB = FACTORY_ROOT / "trust.db"


class FactoryTrustManager(TrustManager):
    """
    Factory-specific trust manager.

    Inherits all behavior from Control Tower's TrustManager.
    Stations are tracked as entities with entity_type="station".
    """

    def get_station_level(self, station: str) -> TrustLevel:
        """Get trust level for a station (alias for get_level with station type)."""
        return self.get_level(station, entity_type="station")

    def record_station_outcome(self, station: str, outcome: str) -> TrustLevel:
        """Record outcome for a station (alias for record_outcome with station type)."""
        return self.record_outcome(station, outcome, entity_type="station")


# CLI compatibility
if __name__ == "__main__":
    import sys
    from controltower import trust as ct_trust

    if hasattr(ct_trust, 'main'):
        ct_trust.main()
    else:
        # Run the CLI from controltower.trust
        import argparse

        parser = argparse.ArgumentParser(description="Factory Trust Management")
        parser.add_argument("command", choices=["status", "get", "record"])
        parser.add_argument("--station", help="Station name")
        parser.add_argument("--success", action="store_true")
        parser.add_argument("--failure", action="store_true")

        args = parser.parse_args()
        manager = get_trust_manager()

        if args.command == "status":
            stats = manager.get_stats()
            print(f"Trust Status: {stats}")
        elif args.command == "get" and args.station:
            level = manager.get_level(args.station)
            print(f"{args.station}: {level}")
        elif args.command == "record" and args.station:
            outcome = "success" if args.success else "failure"
            new_level = manager.record_outcome(args.station, outcome)
            print(f"Recorded {outcome} for {args.station}, new level: {new_level}")
