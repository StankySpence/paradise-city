"""Cartographer for the Control Tower building."""

from pathlib import Path

from museum.cartographer_base import BuildingStructure, CartographerBase, simple_box, simple_tree

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class ControlTowerCartographer(CartographerBase):
    """Generates maps for the Control Tower (command center) building."""

    def __init__(self):
        super().__init__("controltower", _REPO_ROOT / "controltower")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()

        # Control Tower core components
        workflows = ["directives", "planner", "router", "feedback", "trust"]
        if (self.building_path / "governor").exists():
            workflows.append("governor")
        if (self.building_path / "grid.py").exists():
            workflows.append("grid")

        # Scan connections
        connections = {}
        for f in files:
            fp = self.building_path / f
            if fp.exists():
                imps = self.find_imports(fp)
                local = [i for i in imps if any(i in x for x in files)]
                if local:
                    connections[Path(f).stem] = local

        return BuildingStructure(
            name="ControlTower",
            modules=modules,
            files=files,
            workflows=workflows,
            connections=connections,
            metadata={
                "building": "controltower",
                "components": [
                    "directives",
                    "planner",
                    "router",
                    "feedback",
                    "trust",
                    "governor",
                    "grid",
                ],
            },
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box(
            "Control Tower",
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
        """Generate Control Tower specific diagrams."""
        if diagram_type == "command_hierarchy":
            children = {
                "Directives": ["create", "route", "complete"],
                "Planner": ["analyze", "plan", "execute"],
                "Router": ["classify", "assign", "escalate"],
                "Governor": ["budget", "limits", "pause"],
            }
            return "\n".join(simple_tree("Control Tower", children))
        return super().diagram(diagram_type)
