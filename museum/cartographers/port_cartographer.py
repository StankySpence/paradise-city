"""Cartographer for the Port building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class PortCartographer(CartographerBase):
    """Generates maps for the Port (multi-model routing) building."""

    def __init__(self):
        super().__init__("port", _REPO_ROOT / "port")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()
        workflows = ["route", "execute"]
        if (self.building_path / "embassies").exists():
            workflows.append("embassies")
        return BuildingStructure(
            name="Port",
            modules=modules,
            files=files,
            workflows=workflows,
            connections={},
            metadata={"building": "port"},
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box("Port", ["files: " + ", ".join(s.files[:10])] + (["..."] if len(s.files) > 10 else []), 50)
        return "\n".join(lines)
