"""Cartographer for the Academy building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class AcademyCartographer(CartographerBase):
    """Generates maps for the Academy building."""

    def __init__(self):
        super().__init__("academy", _REPO_ROOT / "academy")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()
        workflows = ["modes", "preambles", "assembly"]
        if (self.building_path / "catalog").exists():
            workflows.append("catalog")
        return BuildingStructure(
            name="Academy",
            modules=modules,
            files=files,
            workflows=workflows,
            connections={},
            metadata={"building": "academy"},
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box("Academy", ["files: " + ", ".join(s.files[:10])] + (["..."] if len(s.files) > 10 else []), 50)
        return "\n".join(lines)
