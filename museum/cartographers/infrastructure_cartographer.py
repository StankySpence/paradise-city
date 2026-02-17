"""Cartographer for the Infrastructure building."""

from pathlib import Path

from museum.cartographer_base import BuildingStructure, CartographerBase, simple_box

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class InfrastructureCartographer(CartographerBase):
    """Generates maps for the Infrastructure (briefings + dispatch) building."""

    def __init__(self):
        super().__init__("infrastructure", _REPO_ROOT / "infrastructure")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()

        # Infrastructure workflows
        workflows = ["briefing", "dispatch"]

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
            name="Infrastructure",
            modules=modules,
            files=files,
            workflows=workflows,
            connections=connections,
            metadata={
                "building": "infrastructure",
                "services": ["briefing_assembly", "dispatch_board"],
            },
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box(
            "Infrastructure",
            [
                "files: " + ", ".join(s.files[:6]),
                *([f"...and {len(s.files) - 6} more"] if len(s.files) > 6 else []),
                "",
                "services: briefing, dispatch",
            ],
            50,
        )
        return "\n".join(lines)
