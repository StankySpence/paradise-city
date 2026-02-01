"""Cartographer for the Test Track building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class ValidationTrackCartographer(CartographerBase):
    """Generates maps for the Test Track building."""

    def __init__(self):
        super().__init__("testtrack", _REPO_ROOT / "testtrack")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()
        return BuildingStructure(
            name="TestTrack",
            modules=modules,
            files=files,
            workflows=["run_tests", "validate"],
            connections={},
            metadata={"building": "testtrack"},
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box("Test Track", ["files: " + ", ".join(s.files)], 50)
        return "\n".join(lines)


# Backwards compatibility aliases
TestTrackCartographer = ValidationTrackCartographer
TesttrackCartographer = ValidationTrackCartographer
