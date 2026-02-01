"""Cartographer for the Street Sweeper building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class StreetSweeperCartographer(CartographerBase):
    """Generates maps for the Street Sweeper (health monitoring) building."""

    def __init__(self):
        super().__init__("streetsweeper", _REPO_ROOT / "streetsweeper")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()

        # Street Sweeper workflows
        workflows = ["sweep", "checks"]
        if (self.building_path / "checks").exists():
            # Count check modules
            checks_path = self.building_path / "checks"
            check_files = list(checks_path.glob("*.py"))
            check_count = len([f for f in check_files if not f.name.startswith("__")])
            workflows.append(f"{check_count}_checks")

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
            name="StreetSweeper",
            modules=modules,
            files=files,
            workflows=workflows,
            connections=connections,
            metadata={
                "building": "streetsweeper",
                "check_types": ["buildings", "imports", "terminology", "self_health"],
            },
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box(
            "Street Sweeper",
            [
                "files: " + ", ".join(s.files[:6]),
                *([f"...and {len(s.files) - 6} more"] if len(s.files) > 6 else []),
                "",
                "workflows: " + ", ".join(s.workflows),
            ],
            50,
        )
        return "\n".join(lines)
