"""Cartographer for the Memory building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class MemoryCartographer(CartographerBase):
    """Generates maps for the Memory (Cognee knowledge management) building."""

    def __init__(self):
        super().__init__("memory", _REPO_ROOT / "memory")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()

        # Memory workflows
        workflows = ["search", "add", "cognify"]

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
            name="Memory",
            modules=modules,
            files=files,
            workflows=workflows,
            connections=connections,
            metadata={
                "building": "memory",
                "backend": "cognee",
                "stores": ["vector", "graph"],
            },
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box(
            "Memory",
            [
                "files: " + ", ".join(s.files[:6]),
                *([f"...and {len(s.files) - 6} more"] if len(s.files) > 6 else []),
                "",
                "backend: Cognee (vector + graph)",
            ],
            50,
        )
        return "\n".join(lines)
