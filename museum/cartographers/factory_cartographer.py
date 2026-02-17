"""Cartographer for the Factory building."""

from pathlib import Path

from museum.cartographer_base import BuildingStructure, CartographerBase, simple_box, simple_flow

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class FactoryCartographer(CartographerBase):
    """Generates maps for the Factory (task orchestration) building."""

    def __init__(self):
        super().__init__("factory", _REPO_ROOT / "factory")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()

        # Factory-specific workflows
        workflows = ["orchestrate", "daemon", "passes"]
        if (self.building_path / "stations").exists():
            workflows.append("stations")

        # Scan connections between modules
        connections = {}
        for f in files:
            fp = self.building_path / f
            if fp.exists():
                imps = self.find_imports(fp)
                local = [i for i in imps if any(i in x for x in files)]
                if local:
                    connections[Path(f).stem] = local

        return BuildingStructure(
            name="Factory",
            modules=modules,
            files=files,
            workflows=workflows,
            connections=connections,
            metadata={
                "building": "factory",
                "stations": ["builder", "researcher", "verifier", "integrator"],
            },
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box(
            "Factory",
            [
                "files: " + ", ".join(s.files[:8]),
                *([f"...and {len(s.files) - 8} more"] if len(s.files) > 8 else []),
                "",
                "workflows: " + ", ".join(s.workflows),
            ],
            55,
        )
        return "\n".join(lines)

    def diagram(self, diagram_type: str) -> str:
        """Generate Factory-specific diagrams."""
        if diagram_type == "ticket_flow":
            steps = [
                ("Ticket Created", "pending"),
                ("Station Assignment", "routing"),
                ("Worker Processing", "active"),
                ("Review Gate", "validation"),
                ("Complete", "done"),
            ]
            return "\n".join(simple_flow(steps))
        return super().diagram(diagram_type)
