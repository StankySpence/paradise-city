"""Cartographer for the R&D building."""

from pathlib import Path

from museum.cartographer_base import BuildingStructure, CartographerBase, simple_box

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class RnDCartographer(CartographerBase):
    """Generates maps for the R&D (research + discovery) building."""

    def __init__(self):
        super().__init__("rnd", _REPO_ROOT / "rnd")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()

        # R&D workflows (unified from Library + Lab)
        workflows = ["research", "discovery", "experiments"]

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
            name="R&D",
            modules=modules,
            files=files,
            workflows=workflows,
            connections=connections,
            metadata={
                "building": "rnd",
                "merged_from": ["library", "lab"],
            },
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box(
            "R&D",
            [
                "files: " + ", ".join(s.files[:6]),
                *([f"...and {len(s.files) - 6} more"] if len(s.files) > 6 else []),
                "",
                "workflows: " + ", ".join(s.workflows),
            ],
            50,
        )
        return "\n".join(lines)
