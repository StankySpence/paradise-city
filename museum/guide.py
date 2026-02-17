"""
Museum Guide

Generates city-wide maps and navigation aids.
Provides the Guide class for city navigation and building status.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Optional


@dataclass
class Building:
    name: str
    short: str
    x: int
    y: int
    width: int = 12
    height: int = 3
    status: str = "planned"  # planned, partial, complete


# City layout - positions for ASCII rendering
# Status reflects actual implementation as of 2026-01
CITY_LAYOUT = {
    "controltower": Building("City Hall", "CITY", 30, 0, status="complete"),
    "factory": Building("Factory", "KTCH", 10, 8, status="complete"),
    "postal": Building("Postal", "POST", 30, 8, status="complete"),
    "customs": Building("Customs", "CUST", 50, 8, status="complete"),
    "testtrack": Building("Test Track", "TEST", 10, 16, status="complete"),
    "repairshop": Building("Repair Shop", "REPR", 30, 16, status="complete"),
    "port": Building("Port", "PORT", 50, 16, status="complete"),
    "immigration": Building("Immigration", "IMMG", 10, 24, status="complete"),
    "embassy": Building("Embassy", "EMBS", 30, 24, status="complete"),
    "museum": Building("Museum", "MUSM", 50, 24, status="complete"),
    "infrastructure": Building("Infrastructure", "INFR", 30, 32, status="complete"),
    "locksmith": Building("Locksmith", "LOCK", 70, 16, status="complete"),
    "memory": Building("Memory", "MEM", 70, 24, status="complete"),
    "rnd": Building("R&D", "RND", 10, 32, status="complete"),
    "streetsweeper": Building("Street Sweeper", "SWPR", 50, 32, status="complete"),
}

# Connections between buildings (V3 Architecture)
CONNECTIONS = [
    # Command Annex
    ("controltower", "factory"),
    ("controltower", "postal"),
    ("controltower", "infrastructure"),
    # Factory Annex
    ("factory", "postal"),
    ("factory", "testtrack"),
    ("testtrack", "repairshop"),
    # Port Annex
    ("port", "customs"),
    ("customs", "immigration"),
    ("immigration", "embassy"),
    # Commons Annex
    ("postal", "memory"),
    ("memory", "museum"),
    ("museum", "infrastructure"),
    ("infrastructure", "rnd"),
    ("rnd", "streetsweeper"),
    ("postal", "repairshop"),
]


# File locations for search
FILE_LOCATIONS = {
    "orchestrator": ("factory", "orchestrator.py"),
    "passes": ("factory", "passes.py"),
    "daemon": ("factory", "daemon.py"),
    "supervisor": ("factory", "supervisor.py"),
    "heat": ("factory", "heat.py"),
    "trust": ("factory", "trust.py"),
    "escalation": ("factory", "escalation.py"),
    "decisions": ("factory", "decisions.py"),
    "patterns": ("factory", "patterns.py"),
    "planning_loop": ("factory", "planning_loop.py"),
    "heartbeat": ("factory", "heartbeat.py"),
    "dashboard": ("factory", "dashboard.py"),
    "postal": ("postal", "postal.py"),
    "routes": ("postal", "routes.py"),
    "briefing": ("infrastructure", "briefing.py"),
    "dispatch": ("infrastructure", "dispatch.py"),
    "testtrack": ("testtrack", "testtrack.py"),
    "repairshop": ("repairshop", "repairshop.py"),
    "guide": ("museum", "guide.py"),
    "curator": ("museum", "curator.py"),
    "archivist": ("museum", "archivist.py"),
    "cartographer_base": ("museum", "cartographer_base.py"),
    "cartographer": ("factory", "cartographer.py"),
    "notion_sync": ("museum", "notion_sync.py"),
}


class Guide:
    """
    City navigation and mapping service.

    Provides city-wide maps, building locations, and path finding.
    """

    def __init__(self):
        self.layout = CITY_LAYOUT
        self.connections = CONNECTIONS
        self._adjacency: Optional[dict[str, list[str]]] = None

    @property
    def adjacency(self) -> dict[str, list[str]]:
        """Build adjacency list from connections."""
        if self._adjacency is None:
            self._adjacency = {}
            for a, b in self.connections:
                self._adjacency.setdefault(a, []).append(b)
                self._adjacency.setdefault(b, []).append(a)
        return self._adjacency

    def city_map(self) -> str:
        """Generate ASCII city map showing all buildings and connections."""
        return city_map()

    def locate(self, query: str) -> list[dict]:
        """
        Find where something is (file, module, building).

        Returns list of matches with building, file, and type info.
        """
        query_lower = query.lower()
        results = []

        # Check buildings
        for key, bld in self.layout.items():
            if query_lower in key or query_lower in bld.name.lower():
                results.append(
                    {
                        "type": "building",
                        "name": bld.name,
                        "key": key,
                        "status": bld.status,
                        "location": f"paradise-city/{key}/",
                    }
                )

        # Check files
        for file_key, (building, filename) in FILE_LOCATIONS.items():
            if query_lower in file_key or query_lower in filename.lower():
                results.append(
                    {
                        "type": "file",
                        "name": filename,
                        "building": building,
                        "location": f"paradise-city/{building}/{filename}",
                    }
                )

        return results

    def path(self, from_building: str, to_building: str) -> list[str]:
        """
        Find path between buildings using BFS.

        Returns list of building keys in order, or empty list if no path.
        """
        from_key = from_building.lower().replace(" ", "").replace("-", "")
        to_key = to_building.lower().replace(" ", "").replace("-", "")

        if from_key not in self.adjacency:
            return []
        if to_key not in self.adjacency:
            return []

        queue = deque([(from_key, [from_key])])
        visited = {from_key}

        while queue:
            current, current_path = queue.popleft()

            if current == to_key:
                return current_path

            for neighbor in self.adjacency.get(current, []):
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, current_path + [neighbor]))

        return []

    def building_status(self) -> dict:
        """
        Get implementation status of all buildings.

        Returns dict with summary stats and per-building status.
        """
        stats = {"complete": 0, "partial": 0, "planned": 0}
        buildings = {}

        for key, bld in self.layout.items():
            stats[bld.status] = stats.get(bld.status, 0) + 1
            buildings[key] = {
                "name": bld.name,
                "status": bld.status,
                "short": bld.short,
            }

        return {
            "summary": stats,
            "total": len(self.layout),
            "buildings": buildings,
        }


def draw_building(name: str, short: str, status: str) -> list[str]:
    """Draw a single building box"""
    # Status indicators
    indicators = {
        "planned": "○",
        "partial": "◐",
        "complete": "●",
    }
    ind = indicators.get(status, "?")

    return [
        "┌──────────┐",
        f"│ {short:^8} │{ind}",
        "└──────────┘",
    ]


def city_map(show_status: bool = True) -> str:
    """Generate the full Paradise City map"""

    lines = []
    lines.append("╔" + "═" * 72 + "╗")
    lines.append("║" + " " * 25 + "P A R A D I S E   C I T Y" + " " * 21 + "║")
    lines.append("╠" + "═" * 72 + "╣")
    lines.append("║" + " " * 72 + "║")

    # City Hall (top center)
    lines.append("║" + " " * 30 + "┌──────────┐" + " " * 30 + "║")
    lines.append("║" + " " * 30 + "│ CITY HALL│◐" + " " * 29 + "║")
    lines.append("║" + " " * 30 + "└─────┬────┘" + " " * 30 + "║")
    lines.append("║" + " " * 36 + "│" + " " * 35 + "║")
    lines.append("║" + " " * 15 + "┌──────────┼──────────┐" + " " * 24 + "║")
    lines.append("║" + " " * 15 + "│          │          │" + " " * 24 + "║")

    # Second row: Factory, Postal, Academy
    lines.append("║" + " " * 15 + "▼          ▼          ▼" + " " * 24 + "║")
    lines.append("║   ┌──────────┐   ┌──────────┐   ┌──────────┐" + " " * 26 + "║")
    lines.append("║   │ FACTORY  │●──│  POSTAL  │●──│ ACADEMY  │◐" + " " * 25 + "║")
    lines.append("║   └────┬─────┘   └────┬─────┘   └────┬─────┘" + " " * 26 + "║")
    lines.append("║        │              │              │" + " " * 30 + "║")

    # Third row: Test Track, Repair Shop, Port, Locksmith
    lines.append("║        ▼              ▼              ▼" + " " * 30 + "║")
    lines.append("║   ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐║")
    lines.append("║   │TESTTRACK │●──│REPAIRSHOP│●──│   PORT   │○──│LOCKSMITH │●║")
    lines.append("║   └──────────┘   └────┬─────┘   └────┬─────┘   └──────────┘║")
    lines.append("║                       │              │" + " " * 30 + "║")

    # Fourth row: Library, Lab, Museum
    lines.append("║                       ▼              ▼" + " " * 30 + "║")
    lines.append("║   ┌──────────┐   ┌──────────┐   ┌──────────┐" + " " * 26 + "║")
    lines.append("║   │ LIBRARY  │○──│   LAB    │○──│  MUSEUM  │◐" + " " * 25 + "║")
    lines.append("║   └──────────┘   └──────────┘   └────┬─────┘" + " " * 26 + "║")
    lines.append("║" + " " * 43 + "│" + " " * 28 + "║")

    # Bottom: Infrastructure
    lines.append("║" + " " * 43 + "▼" + " " * 28 + "║")
    lines.append("║" + " " * 31 + "┌──────────────┐" + " " * 25 + "║")
    lines.append("║" + " " * 31 + "│INFRASTRUCTURE│●" + " " * 24 + "║")
    lines.append("║" + " " * 31 + "└──────────────┘" + " " * 25 + "║")

    lines.append("║" + " " * 72 + "║")

    # Legend
    lines.append("╠" + "═" * 72 + "╣")
    lines.append("║  Legend: ○ Planned  ◐ Partial  ● Complete" + " " * 28 + "║")
    lines.append("╚" + "═" * 72 + "╝")

    return "\n".join(lines)


def building_status() -> str:
    """Show status of all buildings"""
    lines = []
    lines.append("┌────────────────┬──────────┬─────────────────────────────┐")
    lines.append("│ Building       │ Status   │ Progress                    │")
    lines.append("├────────────────┼──────────┼─────────────────────────────┤")

    status_map = {
        "planned": ("○ Planned", "░░░░░░░░░░"),
        "partial": ("◐ Partial", "▓▓▓▓░░░░░░"),
        "complete": ("● Complete", "██████████"),
    }

    for key, bld in sorted(CITY_LAYOUT.items()):
        status_str, progress = status_map.get(bld.status, ("?", "??????????"))
        lines.append(f"│ {bld.name:<14} │ {status_str:<8} │ {progress:<27} │")

    lines.append("└────────────────┴──────────┴─────────────────────────────┘")
    return "\n".join(lines)


def locate_text(query: str) -> str:
    """Find where something is in the city (text output)."""
    guide = Guide()
    results = guide.locate(query)

    if not results:
        return f"Not found: {query}\nTry: building names or file names"

    lines = []
    for r in results:
        if r["type"] == "building":
            lines.append(f"Found: {r['name']} (building)")
            lines.append(f"Status: {r['status']}")
            lines.append(f"Location: {r['location']}")
        else:
            lines.append(f"Found: {r['name']} (file)")
            lines.append(f"Building: {r['building']}")
            lines.append(f"Location: {r['location']}")
        lines.append("")

    return "\n".join(lines).strip()


def path_text(from_bld: str, to_bld: str) -> str:
    """Find path between buildings (text output)."""
    guide = Guide()
    path_result = guide.path(from_bld, to_bld)

    if not path_result:
        return f"No path found from {from_bld} to {to_bld}"

    names = [CITY_LAYOUT[k].name for k in path_result]
    arrows = " -> ".join(names)
    return f"Path: {arrows}\nHops: {len(path_result) - 1}"


def main():
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Museum Guide - City Navigation")
    parser.add_argument(
        "command",
        choices=["city-map", "status", "locate", "path", "building-status"],
    )
    parser.add_argument("query", nargs="?", help="Search query for locate")
    parser.add_argument("--from", dest="from_bld", help="Starting building for path")
    parser.add_argument("--to", help="Destination building for path")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    parser.add_argument(
        "--format",
        "-f",
        choices=["ascii", "mermaid"],
        default="ascii",
        help="For city-map: ascii (default) or mermaid (Art Studio)",
    )

    args = parser.parse_args()
    guide = Guide()

    if args.command == "city-map":
        if args.format == "mermaid":
            try:
                import sys
                from pathlib import Path

                # Ensure project root is on path (like conftest.py)
                project_root = Path(__file__).resolve().parent.parent
                if str(project_root) not in sys.path:
                    sys.path.insert(0, str(project_root))
                from artstudio import city_map_mermaid

                out = city_map_mermaid()
                print("```mermaid")
                print(out)
                print("```")
            except Exception:
                # Fallback to ASCII if Art Studio unavailable
                print(city_map())
        else:
            print(city_map())

    elif args.command in ("status", "building-status"):
        if args.json:
            print(json.dumps(guide.building_status(), indent=2))
        else:
            print(building_status())

    elif args.command == "locate":
        query = args.query
        if not query:
            print("Usage: guide.py locate <search>")
            print("       guide.py locate 'orchestrator.py'")
            return
        if args.json:
            print(json.dumps(guide.locate(query), indent=2))
        else:
            print(locate_text(query))

    elif args.command == "path":
        if not args.from_bld or not args.to:
            print("Usage: guide.py path --from <building> --to <building>")
            return
        if args.json:
            print(json.dumps(guide.path(args.from_bld, args.to)))
        else:
            print(path_text(args.from_bld, args.to))


class MuseumGuide:
    """
    Unified guide for generating building maps across Paradise City.

    Provides methods to map each building using individual cartographers
    and can generate a complete city map.
    """

    def __init__(self):
        # Lazy import to avoid circular dependencies
        from museum.cartographers import get_cartographer

        self._get_cartographer = get_cartographer

    def _map_factory(self) -> dict:
        """Map the Factory building."""
        cartographer = self._get_cartographer("factory")
        if not cartographer:
            return {}
        structure = cartographer.structure
        return {
            "files": structure.files,
            "entry_points": ["orchestrator.py", "daemon.py"],
            "dependencies": list(structure.connections.keys()),
            "protocols": structure.workflows,
        }

    def _map_controltower(self) -> dict:
        """Map the Control Tower building."""
        cartographer = self._get_cartographer("controltower")
        if not cartographer:
            return {}
        structure = cartographer.structure
        return {
            "files": structure.files,
            "entry_points": ["directives.py", "planner.py", "radar.py"],
            "dependencies": list(structure.connections.keys()),
            "protocols": structure.workflows,
        }

    def _map_port(self) -> dict:
        """Map the Port building."""
        cartographer = self._get_cartographer("port")
        if not cartographer:
            return {}
        structure = cartographer.structure
        return {
            "files": structure.files,
            "entry_points": ["client.py"],
            "dependencies": list(structure.connections.keys()),
            "protocols": structure.workflows,
        }

    def _map_customs(self) -> dict:
        """Map the Customs building."""
        cartographer = self._get_cartographer("customs")
        if not cartographer:
            return {}
        structure = cartographer.structure
        return {
            "files": structure.files,
            "entry_points": ["routing.py", "models.py"],
            "dependencies": list(structure.connections.keys()),
            "protocols": structure.workflows,
        }

    def _map_immigration(self) -> dict:
        """Map the Immigration building."""
        cartographer = self._get_cartographer("immigration")
        if not cartographer:
            return {}
        structure = cartographer.structure
        return {
            "files": structure.files,
            "entry_points": ["spawn_interface.py", "assembly.py", "swarm_engine.py"],
            "dependencies": list(structure.connections.keys()),
            "protocols": structure.workflows,
        }

    def _map_embassy(self) -> dict:
        """Map the Embassy building."""
        cartographer = self._get_cartographer("embassy")
        if not cartographer:
            return {}
        structure = cartographer.structure
        return {
            "files": structure.files,
            "entry_points": ["base.py"],
            "dependencies": list(structure.connections.keys()),
            "protocols": structure.workflows,
        }

    def _map_repairshop(self) -> dict:
        """Map the Repair Shop building."""
        cartographer = self._get_cartographer("repairshop")
        if not cartographer:
            return {}
        structure = cartographer.structure
        return {
            "files": structure.files,
            "entry_points": ["core.py"],
            "dependencies": list(structure.connections.keys()),
            "protocols": structure.workflows,
        }

    def _map_infrastructure(self) -> dict:
        """Map the Infrastructure building."""
        cartographer = self._get_cartographer("infrastructure")
        if not cartographer:
            return {}
        structure = cartographer.structure
        return {
            "files": structure.files,
            "entry_points": ["dispatch.py", "briefing.py", "shift_change.py"],
            "dependencies": list(structure.connections.keys()),
            "protocols": structure.workflows,
        }

    def generate_city_map(self) -> dict:
        """
        Generate a complete map of Paradise City.

        Returns:
            Dict with 'buildings' key containing map of building_name -> building_info.
        """
        buildings = {}

        # Map all buildings
        for building_name, mapper in [
            ("factory", self._map_factory),
            ("controltower", self._map_controltower),
            ("port", self._map_port),
            ("customs", self._map_customs),
            ("immigration", self._map_immigration),
            ("embassy", self._map_embassy),
            ("repairshop", self._map_repairshop),
            ("infrastructure", self._map_infrastructure),
        ]:
            buildings[building_name] = mapper()

        return {"buildings": buildings}


if __name__ == "__main__":
    main()
