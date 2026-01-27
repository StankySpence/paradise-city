"""Cartographer for the Immigration building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box, simple_flow

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class ImmigrationCartographer(CartographerBase):
    """Generates maps for the Immigration (agent assembly) building."""

    def __init__(self):
        super().__init__("immigration", _REPO_ROOT / "immigration")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()

        # Immigration-specific workflows
        workflows = ["assembly", "skill_tree", "swarm", "staffing"]

        # Core modules in Immigration
        core_modules = [
            "assembly",       # Agent assembly
            "skill_tree",     # Skill management
            "swarm_engine",   # Swarm coordination
            "swarm_display",  # Swarm visualization
            "staffing",       # Agent staffing
            "watchdog",       # Agent monitoring
            "synthesis",      # Agent synthesis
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
            name="Immigration",
            modules=modules,
            files=files,
            workflows=workflows,
            connections=connections,
            metadata={
                "building": "immigration",
                "core_modules": core_modules,
                "purpose": "Agent assembly and swarm management",
            },
        )

    def map(self) -> str:
        s = self.structure
        lines = simple_box(
            "Immigration",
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
        """Generate Immigration-specific diagrams."""
        if diagram_type == "assembly_flow":
            steps = [
                ("Agent Request", "input"),
                ("Check Skill Tree", "skill_tree"),
                ("Staffing Policy", "staffing"),
                ("Assemble Agent", "assembly"),
                ("Watchdog Register", "watchdog"),
                ("Agent Ready", "output"),
            ]
            return "\n".join(simple_flow(steps))
        elif diagram_type == "swarm_flow":
            steps = [
                ("Swarm Request", "input"),
                ("Load Profile", "profile"),
                ("Spawn Agents", "swarm_engine"),
                ("Coordinate Work", "synthesis"),
                ("Display Status", "swarm_display"),
                ("Results", "output"),
            ]
            return "\n".join(simple_flow(steps))
        return super().diagram(diagram_type)
