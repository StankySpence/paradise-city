#!/usr/bin/env python3
"""
Auto Cartography - Automated diagram generation for Paradise City.

Generates and updates building diagrams automatically:
- On-demand generation via CLI
- Integration with StreetSweeper for health check diagrams
- Periodic updates when buildings change

Usage:
    python -m museum.auto_cartography generate factory
    python -m museum.auto_cartography generate --all
    python -m museum.auto_cartography status
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from museum.cartographers import get_cartographer, list_cartographers
from museum.curator import Curator

# Storage for generated diagrams
DIAGRAMS_DIR = Path.home() / ".autonomous" / "paradise-city" / "museum" / "diagrams"


class AutoCartography:
    """
    Automated cartography service for Paradise City.

    Generates and manages building diagrams, integrating with:
    - Museum Curator for artifact storage
    - StreetSweeper for health check context
    - Factory for workflow visualization
    """

    def __init__(self, diagrams_dir: Optional[Path] = None):
        self.diagrams_dir = Path(diagrams_dir) if diagrams_dir else DIAGRAMS_DIR
        self.diagrams_dir.mkdir(parents=True, exist_ok=True)
        self._curator: Optional[Curator] = None

    @property
    def curator(self) -> Curator:
        """Lazy-load the curator."""
        if self._curator is None:
            self._curator = Curator()
        return self._curator

    def generate(self, building: str) -> dict:
        """
        Generate diagram for a single building.

        Args:
            building: Building name (e.g., 'factory', 'controltower')

        Returns:
            Dict with generation result including:
            - success: bool
            - building: str
            - diagram_path: Optional[str]
            - artifact_id: Optional[str]
            - error: Optional[str]
        """
        cartographer = get_cartographer(building)
        if cartographer is None:
            return {
                "success": False,
                "building": building,
                "diagram_path": None,
                "artifact_id": None,
                "error": f"No cartographer found for building: {building}",
            }

        try:
            # Generate the map
            diagram_content = cartographer.map()
            timestamp = datetime.now()

            # Save to diagrams directory
            diagram_path = self.diagrams_dir / f"{building}-map.txt"
            diagram_path.write_text(diagram_content)

            # Also save timestamped version for history
            history_dir = self.diagrams_dir / "history"
            history_dir.mkdir(exist_ok=True)
            history_path = history_dir / f"{building}-map-{timestamp.strftime('%Y%m%d-%H%M%S')}.txt"
            history_path.write_text(diagram_content)

            # Send to Museum Curator for cataloging
            artifact_id = self.curator.receive(
                from_building=building,
                artifact_type="map",
                content=diagram_content,
                name=f"{building}-map",
                generated_at=timestamp.isoformat(),
                generator="auto_cartography",
            )

            return {
                "success": True,
                "building": building,
                "diagram_path": str(diagram_path),
                "artifact_id": artifact_id,
                "error": None,
            }

        except Exception as e:
            return {
                "success": False,
                "building": building,
                "diagram_path": None,
                "artifact_id": None,
                "error": f"{type(e).__name__}: {str(e)}",
            }

    def generate_all(self) -> list[dict]:
        """
        Generate diagrams for all buildings with cartographers.

        Returns:
            List of generation results.
        """
        results = []
        for building in list_cartographers():
            # Skip deprecated buildings
            if building in ("library", "lab"):
                continue
            result = self.generate(building)
            results.append(result)
        return results

    def generate_diagram(self, building: str, diagram_type: str) -> dict:
        """
        Generate a specific diagram type for a building.

        Args:
            building: Building name
            diagram_type: Type of diagram (e.g., 'ticket_flow', 'dependency')

        Returns:
            Dict with generation result.
        """
        cartographer = get_cartographer(building)
        if cartographer is None:
            return {
                "success": False,
                "building": building,
                "diagram_type": diagram_type,
                "diagram_path": None,
                "artifact_id": None,
                "error": f"No cartographer found for building: {building}",
            }

        try:
            # Generate the specific diagram
            diagram_content = cartographer.diagram(diagram_type)
            timestamp = datetime.now()

            # Save to diagrams directory
            diagram_path = self.diagrams_dir / f"{building}-{diagram_type}.txt"
            diagram_path.write_text(diagram_content)

            # Send to Museum Curator
            artifact_id = self.curator.receive(
                from_building=building,
                artifact_type="diagram",
                content=diagram_content,
                name=f"{building}-{diagram_type}",
                diagram_type=diagram_type,
                generated_at=timestamp.isoformat(),
                generator="auto_cartography",
            )

            return {
                "success": True,
                "building": building,
                "diagram_type": diagram_type,
                "diagram_path": str(diagram_path),
                "artifact_id": artifact_id,
                "error": None,
            }

        except NotImplementedError:
            return {
                "success": False,
                "building": building,
                "diagram_type": diagram_type,
                "diagram_path": None,
                "artifact_id": None,
                "error": f"Diagram type '{diagram_type}' not supported by {building}",
            }
        except Exception as e:
            return {
                "success": False,
                "building": building,
                "diagram_type": diagram_type,
                "diagram_path": None,
                "artifact_id": None,
                "error": f"{type(e).__name__}: {str(e)}",
            }

    def get_diagram(self, building: str) -> Optional[str]:
        """
        Get the latest diagram for a building.

        Args:
            building: Building name

        Returns:
            Diagram content or None if not found.
        """
        diagram_path = self.diagrams_dir / f"{building}-map.txt"
        if diagram_path.exists():
            return diagram_path.read_text()
        return None

    def status(self) -> dict:
        """
        Get status of auto-cartography system.

        Returns:
            Dict with status information.
        """
        diagram_files = list(self.diagrams_dir.glob("*-map.txt"))
        history_count = (
            len(list((self.diagrams_dir / "history").glob("*.txt")))
            if (self.diagrams_dir / "history").exists()
            else 0
        )

        diagrams_info = {}
        for f in diagram_files:
            building = f.stem.replace("-map", "")
            stat = f.stat()
            diagrams_info[building] = {
                "path": str(f),
                "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "size_bytes": stat.st_size,
            }

        return {
            "diagrams_dir": str(self.diagrams_dir),
            "total_diagrams": len(diagram_files),
            "history_count": history_count,
            "available_cartographers": len(list_cartographers()),
            "diagrams": diagrams_info,
        }


# ─────────────────────────────────────────────────────────────────────────────
# StreetSweeper Integration
# ─────────────────────────────────────────────────────────────────────────────


def generate_sweep_diagrams() -> list[dict]:
    """
    Generate diagrams for key buildings during a sweep.

    Called by StreetSweeper to generate visual health context.

    Returns:
        List of generation results.
    """
    auto = AutoCartography()
    # Generate diagrams for critical buildings
    critical_buildings = ["controltower", "factory", "memory", "port"]
    results = []
    for building in critical_buildings:
        result = auto.generate(building)
        results.append(result)
    return results


def get_building_diagram(building: str) -> Optional[str]:
    """
    Get diagram for a building (for use in sweep reports).

    Args:
        building: Building name

    Returns:
        Diagram content or None.
    """
    auto = AutoCartography()
    return auto.get_diagram(building)


# ─────────────────────────────────────────────────────────────────────────────
# Factory Integration
# ─────────────────────────────────────────────────────────────────────────────


def generate_workflow_diagram(ticket_id: str, ticket_data: dict) -> Optional[str]:
    """
    Generate a workflow diagram for a completed ticket.

    Args:
        ticket_id: The ticket ID
        ticket_data: Ticket data dict

    Returns:
        Diagram content or None if generation failed.
    """
    auto = AutoCartography()
    result = auto.generate_diagram("factory", "ticket_flow")
    if result["success"]:
        return auto.get_diagram("factory")
    return None


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Auto Cartography - Automated diagram generation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s generate factory           # Generate factory map
  %(prog)s generate --all             # Generate all building maps
  %(prog)s diagram factory ticket_flow # Generate specific diagram type
  %(prog)s status                     # Show status
  %(prog)s list                       # List available cartographers
        """,
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # generate command
    gen_parser = subparsers.add_parser("generate", help="Generate building diagrams")
    gen_parser.add_argument(
        "building",
        nargs="?",
        help="Building name to generate (or use --all)",
    )
    gen_parser.add_argument(
        "--all", action="store_true", help="Generate diagrams for all buildings"
    )
    gen_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # diagram command (specific diagram type)
    diag_parser = subparsers.add_parser("diagram", help="Generate specific diagram type")
    diag_parser.add_argument("building", help="Building name")
    diag_parser.add_argument("diagram_type", help="Diagram type (e.g., ticket_flow)")
    diag_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # status command
    status_parser = subparsers.add_parser("status", help="Show cartography status")
    status_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # list command
    list_parser = subparsers.add_parser("list", help="List available cartographers")
    list_parser.add_argument("--json", action="store_true", help="Output as JSON")

    args = parser.parse_args()
    auto = AutoCartography()

    if args.command == "generate":
        if args.all:
            results = auto.generate_all()
            if args.json:
                print(json.dumps(results, indent=2))
            else:
                success_count = sum(1 for r in results if r["success"])
                print(f"Generated {success_count}/{len(results)} diagrams")
                for r in results:
                    status = "[OK]" if r["success"] else "[FAIL]"
                    print(f"  {status} {r['building']}")
                    if r["error"]:
                        print(f"        Error: {r['error']}")
        elif args.building:
            result = auto.generate(args.building)
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                if result["success"]:
                    print(f"Generated diagram for {result['building']}")
                    print(f"  Path: {result['diagram_path']}")
                    print(f"  Artifact ID: {result['artifact_id']}")
                else:
                    print(f"Failed to generate diagram: {result['error']}")
        else:
            print("Error: Specify a building name or use --all")
            parser.print_help()

    elif args.command == "diagram":
        result = auto.generate_diagram(args.building, args.diagram_type)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            if result["success"]:
                print(f"Generated {args.diagram_type} diagram for {args.building}")
                print(f"  Path: {result['diagram_path']}")
            else:
                print(f"Failed: {result['error']}")

    elif args.command == "status":
        status = auto.status()
        if args.json:
            print(json.dumps(status, indent=2))
        else:
            print(f"Diagrams Directory: {status['diagrams_dir']}")
            print(f"Total Diagrams: {status['total_diagrams']}")
            print(f"History Files: {status['history_count']}")
            print(f"Available Cartographers: {status['available_cartographers']}")
            if status["diagrams"]:
                print("\nGenerated Diagrams:")
                for building, info in status["diagrams"].items():
                    print(f"  {building}: {info['modified_at'][:19]}")

    elif args.command == "list":
        buildings = list_cartographers()
        if args.json:
            print(json.dumps(buildings, indent=2))
        else:
            print("Available Cartographers:")
            for b in sorted(buildings):
                print(f"  - {b}")


if __name__ == "__main__":
    main()
