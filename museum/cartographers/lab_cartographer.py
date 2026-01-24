"""Cartographer for the Lab building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class LabCartographer(CartographerBase):
    """Generates maps for the Lab building."""

    def __init__(self):
        super().__init__("lab", _REPO_ROOT / "lab")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()
        return BuildingStructure(
            name="Lab",
            modules=modules,
            files=files,
            workflows=["discover", "scan"],
            connections={},
            metadata={"building": "lab"},
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box("Lab", ["files: " + ", ".join(s.files[:8])] + (["..."] if len(s.files) > 8 else []), 50)
        return "\n".join(lines)
