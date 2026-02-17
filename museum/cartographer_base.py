"""
Cartographer Base Class

Every building extends this to generate its own maps.
Uses art-museum library for rendering.
"""

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class BuildingStructure:
    """Scanned structure of a building"""

    name: str
    modules: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    workflows: list[str] = field(default_factory=list)
    connections: dict[str, list[str]] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class MapArtifact:
    """A generated map or diagram"""

    building: str
    type: str  # 'map', 'diagram', 'flow'
    name: str
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "building": self.building,
            "type": self.type,
            "name": self.name,
            "content": self.content,
            "metadata": self.metadata,
        }


class CartographerBase(ABC):
    """
    Base class for building cartographers.

    Each building implements:
    - scan(): Analyze its own structure
    - map(): Generate ASCII map
    - diagram(): Generate specific diagram types
    """

    def __init__(self, building_name: str, building_path: Path):
        self.building_name = building_name
        self.building_path = building_path
        self._structure: BuildingStructure | None = None

    @property
    def structure(self) -> BuildingStructure:
        if self._structure is None:
            self._structure = self.scan()
        return self._structure

    @abstractmethod
    def scan(self) -> BuildingStructure:
        """Analyze building's current state"""
        pass

    @abstractmethod
    def map(self) -> str:
        """Generate ASCII map of building"""
        pass

    def diagram(self, diagram_type: str) -> str:
        """Generate specific diagram type. Override for custom diagrams."""
        raise NotImplementedError(f"Diagram type '{diagram_type}' not supported")

    def create_artifact(self, type: str, name: str, content: str, **metadata) -> MapArtifact:
        """Create a map artifact for sending to Museum"""
        return MapArtifact(
            building=self.building_name,
            type=type,
            name=name,
            content=content,
            metadata=metadata,
        )

    def send_to_museum(self, artifact: MapArtifact) -> bool:
        """
        Send artifact to Museum via Postal.

        Writes to local file (primary) and publishes Grid event (best-effort).
        """
        # Primary: Write to local file
        museum_inbox = Path.home() / ".autonomous" / "paradise-city" / "museum" / "inbox"
        museum_inbox.mkdir(parents=True, exist_ok=True)

        filename = f"{artifact.building}-{artifact.type}-{artifact.name}.json"
        filepath = museum_inbox / filename

        filepath.write_text(json.dumps(artifact.to_dict(), indent=2))

        # Best-effort: Publish Grid notification
        try:
            from controltower.grid import Grid

            grid = Grid()
            grid.publish_sync(
                "museum.artifact.created",
                {
                    "building": artifact.building,
                    "type": artifact.type,
                    "name": artifact.name,
                    "path": str(filepath),
                },
                source="museum",
            )
        except Exception:
            # Grid notification is best-effort, don't fail on error
            pass

        return True

    # ─────────────────────────────────────────────────────────────────────────
    # Utility methods for building maps
    # ─────────────────────────────────────────────────────────────────────────

    def scan_python_files(self) -> list[str]:
        """Find all Python files in building"""
        return [
            str(f.relative_to(self.building_path))
            for f in self.building_path.rglob("*.py")
            if not f.name.startswith("__")
        ]

    def scan_modules(self) -> list[str]:
        """Find all modules (directories with __init__.py)"""
        modules = []
        for d in self.building_path.rglob("__init__.py"):
            module_path = d.parent.relative_to(self.building_path)
            if str(module_path) != ".":
                modules.append(str(module_path))
        return modules

    def find_imports(self, file_path: Path) -> list[str]:
        """Extract imports from a Python file"""
        imports = []
        try:
            content = file_path.read_text()
            for line in content.split("\n"):
                line = line.strip()
                if line.startswith("import ") or line.startswith("from "):
                    # Extract module name
                    if line.startswith("from "):
                        parts = line.split()
                        if len(parts) >= 2:
                            imports.append(parts[1].split(".")[0])
                    else:
                        parts = line.split()
                        if len(parts) >= 2:
                            imports.append(parts[1].split(".")[0])
        except Exception:
            pass
        return imports


# ─────────────────────────────────────────────────────────────────────────────
# Simple map builders (uses art-museum when available)
# ─────────────────────────────────────────────────────────────────────────────


def simple_box(title: str, items: list[str], width: int = 40) -> list[str]:
    """
    Draw a simple box with items.
    Fallback when art-museum not available.
    """
    inner_width = width - 4
    lines = []

    # Top border with title
    title_space = inner_width - len(title) - 2
    left_pad = title_space // 2
    right_pad = title_space - left_pad
    lines.append(f"┌{'─' * left_pad} {title} {'─' * right_pad}┐")

    # Empty line
    lines.append(f"│{' ' * inner_width}  │")

    # Items
    for item in items:
        padded = item[:inner_width].ljust(inner_width)
        lines.append(f"│  {padded}│")

    # Empty line
    lines.append(f"│{' ' * inner_width}  │")

    # Bottom border
    lines.append(f"└{'─' * (width - 2)}┘")

    return lines


def simple_tree(root: str, children: dict[str, list[str]]) -> list[str]:
    """
    Draw a simple dependency tree.
    """
    lines = [root]
    items = list(children.items())

    for i, (child, grandchildren) in enumerate(items):
        is_last = i == len(items) - 1
        prefix = "└── " if is_last else "├── "
        lines.append(f"{prefix}{child}")

        for j, grandchild in enumerate(grandchildren):
            is_last_gc = j == len(grandchildren) - 1
            indent = "    " if is_last else "│   "
            gc_prefix = "└── " if is_last_gc else "├── "
            lines.append(f"{indent}{gc_prefix}{grandchild}")

    return lines


def simple_flow(steps: list[tuple[str, str]]) -> list[str]:
    """
    Draw a simple flow diagram.
    steps: list of (label, status) tuples
    """
    lines = []
    box_width = max(len(s[0]) for s in steps) + 4

    for i, (label, status) in enumerate(steps):
        # Box
        padded = label.center(box_width - 2)
        lines.append(f"┌{'─' * (box_width - 2)}┐")
        lines.append(f"│{padded}│ {status}")
        lines.append(f"└{'─' * (box_width - 2)}┘")

        # Arrow (except for last)
        if i < len(steps) - 1:
            lines.append(f"{'  ' * (box_width // 4)}│")
            lines.append(f"{'  ' * (box_width // 4)}▼")

    return lines


def simple_subway_map(
    lines: list[tuple[str, str, list[str]]],
    width: int = 60,
) -> list[str]:
    """
    Draw a subway-style transit map showing building connections.

    Args:
        lines: List of (line_symbol, line_name, stations) tuples.
               line_symbol: Single character representing the line (e.g., "●", "▲", "■")
               line_name: Name of the line/route
               stations: List of station names in order
        width: Map width in characters

    Returns:
        List of strings forming the subway map

    Example:
        >>> simple_subway_map([
        ...     ("●", "Blue Line", ["Port", "Postal", "Factory"]),
        ...     ("▲", "Red Line", ["ControlTower", "Postal", "RepairShop"]),
        ... ])
    """
    result = []

    # Header
    result.append("╔" + "═" * (width - 2) + "╗")
    result.append("║" + "PARADISE CITY TRANSIT".center(width - 2) + "║")
    result.append("╠" + "═" * (width - 2) + "╣")

    # Line legend
    for symbol, name, _ in lines:
        legend = f" {symbol} {name}"
        result.append("║" + legend.ljust(width - 2) + "║")

    result.append("╠" + "═" * (width - 2) + "╣")

    # Collect all unique stations and their positions
    all_stations = []
    for _, _, stations in lines:
        for station in stations:
            if station not in all_stations:
                all_stations.append(station)

    # Draw each line
    for line_idx, (symbol, line_name, stations) in enumerate(lines):
        result.append("║" + " " * (width - 2) + "║")

        # Line header
        line_header = f" {symbol} {line_name}:"
        result.append("║" + line_header.ljust(width - 2) + "║")
        result.append("║" + " " * (width - 2) + "║")

        # Calculate station spacing
        if len(stations) <= 1:
            station_spacing = 10
        else:
            station_spacing = min(12, (width - 10) // max(1, len(stations) - 1))

        # Draw the route line
        route_line = "║    "
        for i, station in enumerate(stations):
            if i > 0:
                route_line += "═" * station_spacing
            route_line += symbol
            if len(route_line) > width - 3:
                break
        route_line = route_line[: width - 2].ljust(width - 2)
        result.append(route_line + "║")

        # Draw station labels (rotated to save space)
        label_line = "║    "
        for i, station in enumerate(stations):
            if i > 0:
                label_line += " " * station_spacing
            # Abbreviate long station names
            display_name = station[:8] if len(station) <= 8 else station[:6] + ".."
            label_line += display_name
            if len(label_line) > width - 3:
                break
        label_line = label_line[: width - 2].ljust(width - 2)
        result.append(label_line + "║")

        # Add spacing between lines
        if line_idx < len(lines) - 1:
            result.append("║" + " " * (width - 2) + "║")

    # Transfer stations note
    if len(lines) > 1:
        result.append("║" + " " * (width - 2) + "║")
        result.append("║  [○] Transfer Station (connects multiple lines)".ljust(width - 2) + "║")

    # Footer
    result.append("╚" + "═" * (width - 2) + "╝")

    return result


def subway_connection_map(
    central_station: str,
    routes: dict[str, list[str]],
    width: int = 60,
) -> list[str]:
    """
    Draw a hub-and-spoke subway map with a central station.

    Args:
        central_station: The main hub building name
        routes: Dict of line_name -> list of connected stations (including central)
        width: Map width

    Returns:
        List of strings forming the map

    Example:
        >>> subway_connection_map("Postal", {
        ...     "North Route": ["Factory", "Postal", "ControlTower"],
        ...     "East Route": ["Port", "Postal", "Museum"],
        ... })
    """
    result = []
    line_symbols = ["●", "▲", "■", "◆", "★", "◉"]

    # Header
    result.append("╔" + "═" * (width - 2) + "╗")
    header = f" {central_station.upper()} HUB "
    padding = (width - 2 - len(header)) // 2
    result.append("║" + " " * padding + header + " " * (width - 2 - padding - len(header)) + "║")
    result.append("╠" + "═" * (width - 2) + "╣")

    # Central station box
    box_width = min(len(central_station) + 6, width - 10)
    center_padding = (width - 2 - box_width) // 2

    result.append("║" + " " * (width - 2) + "║")
    result.append(
        "║"
        + " " * center_padding
        + "┌"
        + "─" * (box_width - 2)
        + "┐"
        + " " * (width - 2 - center_padding - box_width)
        + "║"
    )
    result.append(
        "║"
        + " " * center_padding
        + "│"
        + f" ◎ {central_station} ".center(box_width - 2)
        + "│"
        + " " * (width - 2 - center_padding - box_width)
        + "║"
    )
    result.append(
        "║"
        + " " * center_padding
        + "└"
        + "─" * (box_width - 2)
        + "┘"
        + " " * (width - 2 - center_padding - box_width)
        + "║"
    )
    result.append("║" + " " * (width - 2) + "║")

    # Draw routes radiating from center
    result.append("╠" + "═" * (width - 2) + "╣")
    result.append("║  CONNECTED ROUTES:".ljust(width - 2) + "║")
    result.append("║" + " " * (width - 2) + "║")

    for idx, (route_name, stations) in enumerate(routes.items()):
        symbol = line_symbols[idx % len(line_symbols)]

        # Route header
        result.append(f"║  {symbol} {route_name}".ljust(width - 2) + "║")

        # Draw stations on this route
        station_str = "     →  ".join([s for s in stations if s != central_station])
        result.append(f"║      {station_str}"[: width - 2].ljust(width - 2) + "║")
        result.append("║" + " " * (width - 2) + "║")

    # Footer
    result.append("╚" + "═" * (width - 2) + "╝")

    return result
