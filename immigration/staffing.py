#!/usr/bin/env python3
"""
Immigration Staffing - Provision agents for buildings based on staffing requirements.

Reads staffing.yaml to understand what positions each building needs,
then uses AgentBuilder to create properly configured agents.

Moved from Academy to Immigration as part of the building reorganization.

Usage:
    python -m immigration.staffing status                    # Show staffing status
    python -m immigration.staffing provision factory         # Staff the factory
    python -m immigration.staffing provision --all           # Staff all buildings
    python -m immigration.staffing requirements factory      # Show factory requirements
    python -m immigration.staffing gaps                      # Show staffing gaps
"""

import argparse
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

import yaml

from .assembly import AgentBuilder, AgentConfig

# Paths
CONFIG_DIR = Path(__file__).parent / "config"
STAFFING_CONFIG = CONFIG_DIR / "staffing.yaml"
ROSTER_DIR = Path.home() / ".autonomous" / "paradise-city" / "immigration" / "roster"


@dataclass
class Position:
    """A staffing position within a building."""

    name: str
    description: str
    base_tier: str
    reasoning_cluster: str
    default_modes: list[int]


@dataclass
class BuildingStaff:
    """Staffing requirements for a building."""

    building: str
    description: str
    positions: dict[str, dict]  # position_name -> config
    integration: dict


@dataclass
class StaffingRoster:
    """Current staffing roster for a building."""

    building: str
    agents: list[AgentConfig] = field(default_factory=list)
    last_updated: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        return {
            "building": self.building,
            "agents": [a.to_dict() for a in self.agents],
            "last_updated": self.last_updated.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "StaffingRoster":
        # Reconstruct agents from saved data
        agents = []
        for agent_data in data.get("agents", []):
            # Create a minimal AgentConfig from saved data
            agents.append(
                AgentConfig(
                    agent_id=agent_data.get("agent_id", "unknown"),
                    agent_type=agent_data.get("agent_type", "researcher"),
                    building=agent_data.get("building", data["building"]),
                    mode_id=agent_data.get("mode_id", 41),
                    mode_preamble=agent_data.get("mode_preamble", ""),
                    model=agent_data.get("model", "sonnet"),
                    context=agent_data.get("context", {}),
                    briefing=agent_data.get("briefing", ""),
                    building_charter=agent_data.get("building_charter", ""),
                )
            )
        return cls(
            building=data["building"],
            agents=agents,
            last_updated=datetime.fromisoformat(
                data.get("last_updated", datetime.now().isoformat())
            ),
        )


class StaffingManager:
    """
    Manages agent staffing for Paradise City buildings.

    Reads staffing.yaml configuration and provisions agents
    with appropriate modes, tiers, and building assignments.
    """

    def __init__(self, config_path: Optional[Path] = None):
        self.config_path = config_path or STAFFING_CONFIG
        self._config = None
        self._builder = None
        ROSTER_DIR.mkdir(parents=True, exist_ok=True)

    @property
    def config(self) -> dict:
        """Lazy load staffing config."""
        if self._config is None:
            self._config = yaml.safe_load(self.config_path.read_text())
        return self._config

    @property
    def builder(self) -> AgentBuilder:
        """Lazy load agent builder."""
        if self._builder is None:
            self._builder = AgentBuilder()
        return self._builder

    def get_positions(self) -> dict[str, Position]:
        """Get all defined position templates."""
        positions = {}
        for name, data in self.config.get("positions", {}).items():
            positions[name] = Position(
                name=name,
                description=data.get("description", ""),
                base_tier=data.get("base_tier", "balanced"),
                reasoning_cluster=data.get("reasoning_cluster", "META"),
                default_modes=data.get("default_modes", [41]),
            )
        return positions

    def get_building_requirements(self, building: str) -> Optional[BuildingStaff]:
        """Get staffing requirements for a specific building."""
        buildings = self.config.get("buildings", {})
        if building not in buildings:
            return None

        data = buildings[building]
        return BuildingStaff(
            building=building,
            description=data.get("description", ""),
            positions=data.get("positions", {}),
            integration=data.get("integration", {}),
        )

    def get_all_buildings(self) -> list[str]:
        """Get list of all buildings with staffing requirements."""
        return list(self.config.get("buildings", {}).keys())

    def get_trust_requirement(self, position: str) -> str:
        """Get minimum trust level for a position."""
        requirements = self.config.get("trust_requirements", {})
        return requirements.get(position, "L0")

    def provision_building(self, building: str) -> StaffingRoster:
        """
        Provision all required agents for a building.

        Args:
            building: Building name to staff

        Returns:
            StaffingRoster with provisioned agents
        """
        requirements = self.get_building_requirements(building)
        if requirements is None:
            raise ValueError(f"Unknown building: {building}")

        positions = self.get_positions()
        roster = StaffingRoster(building=building)

        for position_name, position_config in requirements.positions.items():
            # Get base position template
            position_template = positions.get(position_name)
            if position_template is None:
                continue

            # Determine count (how many agents for this position)
            count = position_config.get("count", 1)

            # Get modes (use position-specific or fall back to template)
            modes = position_config.get("modes", position_template.default_modes)

            # Get tier override if specified
            tier = position_config.get("tier_override", position_template.base_tier)

            # Map tier to model
            tier_to_model = {
                "fast": "haiku",
                "balanced": "sonnet",
                "powerful": "opus",
                "embedding": "haiku",
            }
            model = tier_to_model.get(tier, "sonnet")

            # Build agents for this position
            for i in range(count):
                # Use first mode as primary, others as context
                primary_mode = modes[0] if modes else 41

                agent = self.builder.build(
                    agent_type=self._position_to_agent_type(position_name),
                    building=building,
                    task_context={
                        "position": position_name,
                        "position_index": i,
                        "available_modes": modes,
                        "trust_level": self.get_trust_requirement(position_name),
                    },
                    mode_id=primary_mode,
                    model=model,
                )
                roster.agents.append(agent)

        # Save roster
        self._save_roster(roster)

        return roster

    def provision_all(self) -> dict[str, StaffingRoster]:
        """Provision all buildings."""
        rosters = {}
        for building in self.get_all_buildings():
            try:
                rosters[building] = self.provision_building(building)
            except Exception as e:
                print(f"Failed to provision {building}: {e}")
        return rosters

    def get_roster(self, building: str) -> Optional[StaffingRoster]:
        """Get current roster for a building."""
        roster_file = ROSTER_DIR / f"{building}_roster.json"
        if roster_file.exists():
            try:
                data = json.loads(roster_file.read_text())
                return StaffingRoster.from_dict(data)
            except (json.JSONDecodeError, KeyError):
                pass
        return None

    def _save_roster(self, roster: StaffingRoster):
        """Save roster to disk."""
        roster_file = ROSTER_DIR / f"{roster.building}_roster.json"
        roster_file.write_text(json.dumps(roster.to_dict(), indent=2))

    def _position_to_agent_type(self, position: str) -> str:
        """Map position name to agent type."""
        mapping = {
            "worker": "implementer",
            "supervisor": "reviewer",
            "researcher": "researcher",
            "implementer": "implementer",
            "reviewer": "reviewer",
            "debugger": "debugger",
            "curator": "researcher",
            "courier": "implementer",
            "monitor": "researcher",
        }
        return mapping.get(position, "researcher")

    def get_staffing_gaps(self) -> dict[str, list[str]]:
        """
        Identify buildings with staffing gaps.

        A gap exists when a building has requirements but no roster.
        """
        gaps = {}
        for building in self.get_all_buildings():
            roster = self.get_roster(building)
            requirements = self.get_building_requirements(building)

            if requirements is None:
                continue

            # Count required vs actual
            required = sum(
                pos_config.get("count", 1) for pos_config in requirements.positions.values()
            )

            actual = len(roster.agents) if roster else 0

            if actual < required:
                gaps[building] = [
                    f"Required: {required} agents",
                    f"Actual: {actual} agents",
                    f"Gap: {required - actual} unfilled positions",
                ]

        return gaps

    def status(self) -> dict:
        """Get overall staffing status."""
        buildings = self.get_all_buildings()
        status = {
            "total_buildings": len(buildings),
            "staffed": 0,
            "unstaffed": 0,
            "total_agents": 0,
            "by_building": {},
        }

        for building in buildings:
            roster = self.get_roster(building)
            requirements = self.get_building_requirements(building)

            required = (
                sum(pos_config.get("count", 1) for pos_config in requirements.positions.values())
                if requirements
                else 0
            )

            actual = len(roster.agents) if roster else 0

            status["by_building"][building] = {
                "required": required,
                "actual": actual,
                "staffed": actual >= required,
            }

            if actual >= required and required > 0:
                status["staffed"] += 1
            elif required > 0:
                status["unstaffed"] += 1

            status["total_agents"] += actual

        return status


# Singleton
_manager: Optional[StaffingManager] = None


def get_staffing_manager() -> StaffingManager:
    """Get or create singleton StaffingManager."""
    global _manager
    if _manager is None:
        _manager = StaffingManager()
    return _manager


def provision_building(building: str) -> StaffingRoster:
    """Provision agents for a building."""
    return get_staffing_manager().provision_building(building)


def get_staffing_status() -> dict:
    """Get overall staffing status."""
    return get_staffing_manager().status()


def main():
    parser = argparse.ArgumentParser(
        description="Immigration Staffing Manager",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python -m immigration.staffing status                    # Show staffing status
    python -m immigration.staffing provision factory         # Staff the factory
    python -m immigration.staffing provision --all           # Staff all buildings
    python -m immigration.staffing requirements factory      # Show factory requirements
    python -m immigration.staffing gaps                      # Show staffing gaps
        """,
    )
    subparsers = parser.add_subparsers(dest="command")

    # status command
    subparsers.add_parser("status", help="Show staffing status")

    # provision command
    provision_parser = subparsers.add_parser("provision", help="Provision agents")
    provision_parser.add_argument("building", nargs="?", help="Building to provision")
    provision_parser.add_argument("--all", action="store_true", help="Provision all buildings")

    # requirements command
    req_parser = subparsers.add_parser("requirements", help="Show requirements")
    req_parser.add_argument("building", help="Building to show requirements for")

    # gaps command
    subparsers.add_parser("gaps", help="Show staffing gaps")

    # positions command
    subparsers.add_parser("positions", help="Show available positions")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    manager = StaffingManager()

    if args.command == "status":
        status = manager.status()
        print("Staffing Status")
        print("===============")
        print(f"Total Buildings: {status['total_buildings']}")
        print(f"Staffed: {status['staffed']}")
        print(f"Unstaffed: {status['unstaffed']}")
        print(f"Total Agents: {status['total_agents']}")
        print()
        print("By Building:")
        for building, info in status["by_building"].items():
            indicator = "+" if info["staffed"] else "-"
            print(f"  {indicator} {building}: {info['actual']}/{info['required']} agents")

    elif args.command == "provision":
        if args.all:
            print("Provisioning all buildings...")
            rosters = manager.provision_all()
            for building, roster in rosters.items():
                print(f"  {building}: {len(roster.agents)} agents")
            print(f"\nTotal: {sum(len(r.agents) for r in rosters.values())} agents provisioned")
        elif args.building:
            print(f"Provisioning {args.building}...")
            roster = manager.provision_building(args.building)
            print(f"  Agents: {len(roster.agents)}")
            for agent in roster.agents:
                print(f"    - {agent.agent_id} ({agent.agent_type}, mode #{agent.mode_id})")
        else:
            print("Specify a building or use --all")

    elif args.command == "requirements":
        requirements = manager.get_building_requirements(args.building)
        if requirements is None:
            print(f"Unknown building: {args.building}")
            return

        print(f"Requirements for {args.building}")
        print(f"Description: {requirements.description}")
        print()
        print("Positions:")
        for pos_name, pos_config in requirements.positions.items():
            count = pos_config.get("count", 1)
            modes = pos_config.get("modes", [])
            tier = pos_config.get("tier_override", "-")
            print(f"  {pos_name}:")
            print(f"    Count: {count}")
            print(f"    Modes: {modes}")
            print(f"    Tier: {tier}")
        print()
        print("Integration:")
        print(f"  Requires: {requirements.integration.get('requires', [])}")
        print(f"  Publishes: {requirements.integration.get('publishes', [])}")

    elif args.command == "gaps":
        gaps = manager.get_staffing_gaps()
        if not gaps:
            print("No staffing gaps detected!")
        else:
            print("Staffing Gaps:")
            for building, issues in gaps.items():
                print(f"\n  {building}:")
                for issue in issues:
                    print(f"    - {issue}")

    elif args.command == "positions":
        positions = manager.get_positions()
        print("Available Positions:")
        for name, pos in positions.items():
            print(f"\n  {name}:")
            print(f"    {pos.description}")
            print(f"    Tier: {pos.base_tier}")
            print(f"    Cluster: {pos.reasoning_cluster}")
            print(f"    Modes: {pos.default_modes}")


if __name__ == "__main__":
    main()
