"""Cartographer for the Repair Shop building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class RepairShopCartographer(CartographerBase):
    """Generates maps for the Repair Shop building."""

    def __init__(self):
        super().__init__("repairshop", _REPO_ROOT / "repairshop")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()
        workflows = ["diagnose", "fix"]
        if (self.building_path / "diagnostic_modes.json").exists():
            workflows.append("diagnostic_modes")
        return BuildingStructure(
            name="RepairShop",
            modules=modules,
            files=files,
            workflows=workflows,
            connections={},
            metadata={"building": "repairshop"},
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box("Repair Shop", ["files: " + ", ".join(s.files[:8])] + (["..."] if len(s.files) > 8 else []), 50)
        return "\n".join(lines)
