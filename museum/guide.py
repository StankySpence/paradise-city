"""
Museum Guide

Generates city-wide maps and navigation aids.
"""

from pathlib import Path
from dataclasses import dataclass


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
CITY_LAYOUT = {
    "cityhall": Building("City Hall", "CITY", 30, 0, status="planned"),
    "kitchen": Building("Kitchen", "KTCH", 10, 8, status="partial"),
    "postal": Building("Postal", "POST", 30, 8, status="planned"),
    "academy": Building("Academy", "ACAD", 50, 8, status="planned"),
    "testtrack": Building("Test Track", "TEST", 10, 16, status="planned"),
    "repairshop": Building("Repair Shop", "REPR", 30, 16, status="planned"),
    "port": Building("Port", "PORT", 50, 16, status="planned"),
    "library": Building("Library", "LIBR", 10, 24, status="planned"),
    "lab": Building("Lab", "LAB", 30, 24, status="planned"),
    "museum": Building("Museum", "MUSM", 50, 24, status="partial"),
    "infrastructure": Building("Infrastructure", "INFR", 30, 32, status="planned"),
}

# Connections between buildings
CONNECTIONS = [
    ("cityhall", "kitchen"),
    ("cityhall", "postal"),
    ("cityhall", "academy"),
    ("kitchen", "postal"),
    ("kitchen", "testtrack"),
    ("postal", "academy"),
    ("postal", "repairshop"),
    ("testtrack", "repairshop"),
    ("academy", "port"),
    ("port", "library"),
    ("library", "lab"),
    ("lab", "museum"),
    ("museum", "infrastructure"),
    ("infrastructure", "postal"),
]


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
        f"┌──────────┐",
        f"│ {short:^8} │{ind}",
        f"└──────────┘",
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
    lines.append("║" + " " * 30 + "│ CITY HALL│○" + " " * 29 + "║")
    lines.append("║" + " " * 30 + "└─────┬────┘" + " " * 30 + "║")
    lines.append("║" + " " * 36 + "│" + " " * 35 + "║")
    lines.append("║" + " " * 15 + "┌──────────┼──────────┐" + " " * 24 + "║")
    lines.append("║" + " " * 15 + "│          │          │" + " " * 24 + "║")

    # Second row: Kitchen, Postal, Academy
    lines.append("║" + " " * 15 + "▼          ▼          ▼" + " " * 24 + "║")
    lines.append("║   ┌──────────┐   ┌──────────┐   ┌──────────┐" + " " * 26 + "║")
    lines.append("║   │ KITCHEN  │◐──│  POSTAL  │○──│ ACADEMY  │○" + " " * 25 + "║")
    lines.append("║   └────┬─────┘   └────┬─────┘   └────┬─────┘" + " " * 26 + "║")
    lines.append("║        │              │              │" + " " * 30 + "║")

    # Third row: Test Track, Repair Shop, Port
    lines.append("║        ▼              ▼              ▼" + " " * 30 + "║")
    lines.append("║   ┌──────────┐   ┌──────────┐   ┌──────────┐" + " " * 26 + "║")
    lines.append("║   │TESTTRACK │○──│REPAIRSHOP│○──│   PORT   │○" + " " * 25 + "║")
    lines.append("║   └──────────┘   └────┬─────┘   └────┬─────┘" + " " * 26 + "║")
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
    lines.append("║" + " " * 31 + "│INFRASTRUCTURE│○" + " " * 24 + "║")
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


def locate(query: str) -> str:
    """Find where something is in the city"""
    query_lower = query.lower()

    # Check buildings
    for key, bld in CITY_LAYOUT.items():
        if query_lower in key or query_lower in bld.name.lower():
            return f"Found: {bld.name} (building)\nStatus: {bld.status}"

    # Check for known files/concepts
    file_locations = {
        "orchestrator": "Kitchen",
        "passes": "Kitchen",
        "daemon": "Kitchen",
        "postal": "Postal",
        "briefing": "Infrastructure",
        "dispatch": "Infrastructure",
        "testtrack": "Test Track",
        "repairshop": "Repair Shop",
        "catalog": "Academy",
        "swarms": "City Hall",
        "decisions": "City Hall",
        "router": "Port",
        "library": "Library",
        "lab": "Lab",
        "curator": "Museum",
        "cartographer": "Museum (base) / Each building",
    }

    for file_key, location in file_locations.items():
        if query_lower in file_key:
            return f"Found: {file_key}.py\nLocation: {location}"

    return f"Not found: {query}\nTry: building names or file names"


def path(from_bld: str, to_bld: str) -> str:
    """Find path between buildings"""
    # Simple BFS for path finding
    from collections import deque

    # Build adjacency list
    adj = {}
    for a, b in CONNECTIONS:
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)

    # BFS
    from_key = from_bld.lower().replace(" ", "")
    to_key = to_bld.lower().replace(" ", "")

    if from_key not in adj:
        return f"Unknown building: {from_bld}"
    if to_key not in adj:
        return f"Unknown building: {to_bld}"

    queue = deque([(from_key, [from_key])])
    visited = {from_key}

    while queue:
        current, current_path = queue.popleft()

        if current == to_key:
            # Format path
            names = [CITY_LAYOUT[k].name for k in current_path]
            arrows = " → ".join(names)
            return f"Path: {arrows}\nHops: {len(current_path) - 1}"

        for neighbor in adj.get(current, []):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, current_path + [neighbor]))

    return f"No path found from {from_bld} to {to_bld}"


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Museum Guide - City Navigation")
    parser.add_argument("command", choices=["city-map", "status", "locate", "path"])
    parser.add_argument("--query", "-q", help="Search query for locate")
    parser.add_argument("--from", dest="from_bld", help="Starting building for path")
    parser.add_argument("--to", help="Destination building for path")

    args = parser.parse_args()

    if args.command == "city-map":
        print(city_map())
    elif args.command == "status":
        print(building_status())
    elif args.command == "locate":
        if not args.query:
            print("Usage: guide.py locate --query <search>")
            return
        print(locate(args.query))
    elif args.command == "path":
        if not args.from_bld or not args.to:
            print("Usage: guide.py path --from <building> --to <building>")
            return
        print(path(args.from_bld, args.to))


if __name__ == "__main__":
    main()
