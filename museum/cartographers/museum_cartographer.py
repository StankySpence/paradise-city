"""Cartographer for the Museum building."""

from pathlib import Path

from museum.cartographer_base import BuildingStructure, CartographerBase, simple_box, simple_tree

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class MuseumCartographer(CartographerBase):
    """Generates maps for the Museum (documentation + maps) building."""

    def __init__(self):
        super().__init__("museum", _REPO_ROOT / "museum")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()

        # Museum workflows
        workflows = ["guide", "curator", "cartographers"]

        # Count cartographers
        cartographers_path = self.building_path / "cartographers"
        if cartographers_path.exists():
            cartographer_files = list(cartographers_path.glob("*_cartographer.py"))
            cartographer_count = len(cartographer_files)
            workflows.append(f"{cartographer_count}_cartographers")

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
            name="Museum",
            modules=modules,
            files=files,
            workflows=workflows,
            connections=connections,
            metadata={
                "building": "museum",
                "artifacts": ["maps", "diagrams", "docs"],
            },
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box(
            "Museum",
            [
                "files: " + ", ".join(s.files[:6]),
                *([f"...and {len(s.files) - 6} more"] if len(s.files) > 6 else []),
                "",
                "workflows: " + ", ".join(s.workflows),
            ],
            50,
        )
        return "\n".join(lines)

    def diagram(self, diagram_type: str) -> str:
        """Generate Museum-specific diagrams."""
        if diagram_type == "cartographer_registry":
            # List all cartographers
            cartographers_path = self.building_path / "cartographers"
            cartographer_files = list(cartographers_path.glob("*_cartographer.py"))
            children = {
                "Building Cartographers": [
                    f.stem.replace("_cartographer", "") for f in cartographer_files
                ],
            }
            return "\n".join(simple_tree("Museum Registry", children))
        return super().diagram(diagram_type)
