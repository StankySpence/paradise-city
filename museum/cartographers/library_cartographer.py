"""Cartographer for the Library building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class LibraryCartographer(CartographerBase):
    """Generates maps for the Library building."""

    def __init__(self):
        super().__init__("library", _REPO_ROOT / "library")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()
        return BuildingStructure(
            name="Library",
            modules=modules,
            files=files,
            workflows=["research", "synthesize", "question"],
            connections={},
            metadata={"building": "library"},
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box("Library", ["files: " + ", ".join(s.files)], 50)
        return "\n".join(lines)
