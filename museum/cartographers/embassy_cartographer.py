"""Cartographer for the Embassy building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box, simple_tree

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class EmbassyCartographer(CartographerBase):
    """Generates maps for the Embassy (LLM adapters) building."""

    def __init__(self):
        super().__init__("embassy", _REPO_ROOT / "embassy")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()

        # Embassy-specific workflows
        workflows = ["adapt", "execute", "providers"]

        # Provider directories
        providers = []
        for provider in ["ollama", "claude", "gemini", "kiro", "antigrav"]:
            if (self.building_path / provider).exists():
                providers.append(provider)

        # Scan connections between modules
        connections = {}
        for f in files:
            fp = self.building_path / f
            if fp.exists():
                imps = self.find_imports(fp)
                local = [i for i in imps if any(i in x for x in files)]
                if local:
                    connections[Path(f).stem] = local

        return BuildingStructure(
            name="Embassy",
            modules=modules,
            files=files,
            workflows=workflows,
            connections=connections,
            metadata={
                "building": "embassy",
                "providers": providers,
                "base_adapter": "base.py",
                "purpose": "LLM provider adapters",
            },
        )

    def map(self) -> str:
        s = self.structure
        providers = s.metadata.get("providers", [])

        lines = simple_box(
            "Embassy",
            [
                "base: base.py (LLMAdapter protocol)",
                "",
                "providers: " + ", ".join(providers),
                "",
                "files: " + ", ".join(s.files[:6]),
                *([f"...and {len(s.files) - 6} more"] if len(s.files) > 6 else []),
            ],
            55,
        )
        return "\n".join(lines)

    def diagram(self, diagram_type: str) -> str:
        """Generate Embassy-specific diagrams."""
        if diagram_type == "provider_tree":
            s = self.structure
            providers = s.metadata.get("providers", [])
            # simple_tree expects dict[str, list[str]]
            tree_items = {
                "base.py": ["LLMAdapter protocol"],
            }
            for p in providers:
                tree_items[f"{p}/"] = ["adapter.py"]
            return "\n".join(simple_tree("Embassy", tree_items))
        return super().diagram(diagram_type)
