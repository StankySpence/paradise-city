"""
Factory Cartographer

Generates maps and diagrams for the Factory building.
"""

import sys
from pathlib import Path

# Add museum to path for base class
sys.path.insert(0, str(Path(__file__).parent.parent / "museum"))

try:
    from cartographer_base import (
        BuildingStructure,
        CartographerBase,
        simple_box,
        simple_flow,
        simple_tree,
    )
except ImportError:
    from museum.cartographer_base import (
        BuildingStructure,
        CartographerBase,
        simple_flow,
        simple_tree,
    )


class FactoryCartographer(CartographerBase):
    """
    Cartographer for the Factory building.

    Generates:
    - Station map (showing all factory stations)
    - Ticket flow diagrams
    - Dependency tree
    """

    # Factory stations
    STATIONS = [
        "builder",  # Heavy computation
        "researcher",  # API/integration work
        "integrator",  # Frontend/polish
        "verifier",  # Testing/verification
        "dispatcher",  # Coordination
    ]

    def scan(self) -> BuildingStructure:
        """Scan Factory structure"""
        files = self.scan_python_files()
        modules = self.scan_modules()

        # Find workflows by looking for specific patterns
        workflows = []
        for f in files:
            if "orchestrator" in f:
                workflows.append("ticket_lifecycle")
            if "planning" in f:
                workflows.append("planning_loop")
            if "passes" in f:
                workflows.append("pass_handoff")

        # Map connections between modules
        connections = {}
        for f in files:
            file_path = self.building_path / f
            if file_path.exists():
                imports = self.find_imports(file_path)
                # Filter to local imports
                local_imports = [i for i in imports if i in [Path(x).stem for x in files]]
                if local_imports:
                    connections[Path(f).stem] = local_imports

        return BuildingStructure(
            name="Factory",
            modules=modules,
            files=files,
            workflows=workflows,
            connections=connections,
            metadata={
                "stations": self.STATIONS,
                "has_daemon": "daemon.py" in files,
                "has_dashboard": "dashboard.py" in files,
            },
        )

    def map(self) -> str:
        """Generate Factory station map"""
        struct = self.structure

        # Build station boxes
        lines = []
        lines.append("┌" + "─" * 58 + " Factory " + "─" * 10 + "┐")
        lines.append("│" + " " * 77 + "│")

        # Station row
        station_line = "│  "
        for station in self.STATIONS[:3]:
            station_line += "┌─────────┐  "
        station_line = station_line.ljust(77) + "│"
        lines.append(station_line)

        name_line = "│  "
        for station in self.STATIONS[:3]:
            name_line += f"│ {station:^7} │  "
        name_line = name_line.ljust(77) + "│"
        lines.append(name_line)

        station_line = "│  "
        for station in self.STATIONS[:3]:
            station_line += "│ Station │  "
        station_line = station_line.ljust(77) + "│"
        lines.append(station_line)

        close_line = "│  "
        for station in self.STATIONS[:3]:
            close_line += "└────┬────┘  "
        close_line = close_line.ljust(77) + "│"
        lines.append(close_line)

        # Connection lines
        lines.append("│       │            │            │" + " " * 42 + "│")
        lines.append("│       └────────────┼────────────┘" + " " * 42 + "│")
        lines.append("│                    ▼" + " " * 55 + "│")

        # The Pass
        lines.append("│              ┌──────────┐" + " " * 49 + "│")
        lines.append("│              │ The Pass │" + " " * 49 + "│")
        lines.append("│              └──────────┘" + " " * 49 + "│")

        lines.append("│" + " " * 77 + "│")
        lines.append("└" + "─" * 77 + "┘")

        return "\n".join(lines)

    def diagram(self, diagram_type: str) -> str:
        """Generate specific diagrams"""
        if diagram_type == "dependencies":
            return self._dependency_diagram()
        elif diagram_type == "ticket_flow":
            return self._ticket_flow_diagram()
        elif diagram_type == "files":
            return self._file_tree()
        else:
            raise NotImplementedError(f"Unknown diagram type: {diagram_type}")

    def _dependency_diagram(self) -> str:
        """Show module dependencies"""
        struct = self.structure

        if not struct.connections:
            return "No dependencies found"

        lines = simple_tree("factory/", struct.connections)
        return "\n".join(lines)

    def _ticket_flow_diagram(self) -> str:
        """Show ticket lifecycle flow"""
        steps = [
            ("INTAKE", "→ assess priority"),
            ("ROUTE", "→ assign station"),
            ("EXECUTE", "→ cook works"),
            ("THE PASS", "→ QA check"),
            ("COMPLETE", "✓ done"),
        ]
        lines = simple_flow(steps)
        return "\n".join(lines)

    def _file_tree(self) -> str:
        """Show file structure"""
        struct = self.structure
        lines = ["factory/"]

        for i, f in enumerate(sorted(struct.files)):
            is_last = i == len(struct.files) - 1
            prefix = "└── " if is_last else "├── "
            lines.append(f"{prefix}{f}")

        return "\n".join(lines)


def main():
    """CLI for Factory Cartographer"""
    import argparse

    parser = argparse.ArgumentParser(description="Factory Cartographer")
    parser.add_argument("command", choices=["map", "diagram", "scan", "send"])
    parser.add_argument("--type", help="Diagram type (for diagram command)")
    parser.add_argument("--json", action="store_true", help="Output as JSON")

    args = parser.parse_args()

    factory_path = Path(__file__).parent
    cart = FactoryCartographer("factory", factory_path)

    if args.command == "scan":
        struct = cart.scan()
        if args.json:
            import json

            print(
                json.dumps(
                    {
                        "name": struct.name,
                        "files": struct.files,
                        "modules": struct.modules,
                        "workflows": struct.workflows,
                        "metadata": struct.metadata,
                    },
                    indent=2,
                )
            )
        else:
            print(f"Building: {struct.name}")
            print(f"Files: {len(struct.files)}")
            print(f"Modules: {struct.modules}")
            print(f"Workflows: {struct.workflows}")
            print(f"Metadata: {struct.metadata}")

    elif args.command == "map":
        print(cart.map())

    elif args.command == "diagram":
        if not args.type:
            print("Available diagrams: dependencies, ticket_flow, files")
            return
        print(cart.diagram(args.type))

    elif args.command == "send":
        # Generate and send all artifacts to Museum
        map_artifact = cart.create_artifact("map", "station-map", cart.map())
        cart.send_to_museum(map_artifact)
        print(f"Sent: {map_artifact.name}")

        for dtype in ["dependencies", "ticket_flow", "files"]:
            try:
                content = cart.diagram(dtype)
                artifact = cart.create_artifact("diagram", dtype, content)
                cart.send_to_museum(artifact)
                print(f"Sent: {artifact.name}")
            except Exception as e:
                print(f"Skipped {dtype}: {e}")


if __name__ == "__main__":
    main()
