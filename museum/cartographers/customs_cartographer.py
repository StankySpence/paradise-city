"""Cartographer for the Customs building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box, simple_flow

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class CustomsCartographer(CartographerBase):
    """Generates maps for the Customs (routing policy) building."""

    def __init__(self):
        super().__init__("customs", _REPO_ROOT / "customs")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()

        # Customs-specific workflows
        workflows = ["routing", "models", "availability", "policy"]

        # Core modules in Customs
        core_modules = [
            "routing",      # Task-to-model routing
            "models",       # Model registry
            "availability", # Model availability checks
            "tier_escalation",  # Tier escalation logic
            "quality",      # Quality gates
            "human_review", # Human-in-the-loop
            "integration",  # Integration with Factory
        ]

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
            name="Customs",
            modules=modules,
            files=files,
            workflows=workflows,
            connections=connections,
            metadata={
                "building": "customs",
                "core_modules": core_modules,
                "purpose": "Routing policy and model selection",
            },
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box(
            "Customs",
            [
                "files: " + ", ".join(s.files[:8]),
                *([f"...and {len(s.files) - 8} more"] if len(s.files) > 8 else []),
                "",
                "workflows: " + ", ".join(s.workflows),
            ],
            55,
        )
        return "\n".join(lines)

    def diagram(self, diagram_type: str) -> str:
        """Generate Customs-specific diagrams."""
        if diagram_type == "routing_flow":
            steps = [
                ("Task Received", "input"),
                ("Check Availability", "availability"),
                ("Apply Policy", "routing"),
                ("Select Model", "models"),
                ("Quality Gate", "quality"),
                ("Route to Embassy", "output"),
            ]
            return "\n".join(simple_flow(steps))
        return super().diagram(diagram_type)
