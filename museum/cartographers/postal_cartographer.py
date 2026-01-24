"""Cartographer for the Postal building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class PostalCartographer(CartographerBase):
    """Generates maps for the Postal (message routing) building."""

    def __init__(self):
        super().__init__("postal", _REPO_ROOT / "postal")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()
        connections = {}
        for f in files:
            fp = self.building_path / f
            if fp.exists():
                imps = self.find_imports(fp)
                local = [i for i in imps if any(i in x for x in files)]
                if local:
                    connections[Path(f).stem] = local
        return BuildingStructure(
            name="Postal",
            modules=modules,
            files=files,
            workflows=["route", "deliver"] if "routes" in str(files) else [],
            connections=connections,
            metadata={"building": "postal"},
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box("Postal", ["files: " + ", ".join(s.files[:6])] + (["..."] if len(s.files) > 6 else []), 50)
        return "\n".join(lines)
