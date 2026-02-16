"""Cartographer for the Lab building."""

from pathlib import Path

from museum.cartographer_base import (
    CartographerBase,
    BuildingStructure,
    simple_box,
    simple_subway_map,
    subway_connection_map,
)

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class LabCartographer(CartographerBase):
    """Generates maps for the Lab (discovery and experimentation) building."""

    def __init__(self):
        super().__init__("lab", _REPO_ROOT / "lab")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()
        
        # Lab-specific workflows
        workflows = ["discover", "scan", "experiment", "analyze"]
        
        # Check for specific components
        if (self.building_path / "experiments").exists():
            workflows.append("experiment_management")
        if (self.building_path / "discovery").exists():
            workflows.append("discovery_engine")
        if (self.building_path / "prototypes").exists():
            workflows.append("prototyping")
        if (self.building_path / "analysis").exists():
            workflows.append("data_analysis")
        if (self.building_path / "notebooks").exists():
            workflows.append("notebook_integration")
        
        # Scan connections between modules
        connections = {}
        for f in files:
            fp = self.building_path / f
            if fp.exists():
                imps = self.find_imports(fp)
                local = [i for i in imps if any(i in x for x in files)]
                if local:
                    connections[Path(f).stem] = local
        
        # Collect metadata
        metadata = {
            "building": "lab",
            "has_experiments": (self.building_path / "experiments").exists(),
            "has_prototypes": (self.building_path / "prototypes").exists(),
            "has_notebooks": (self.building_path / "notebooks").exists(),
        }

        return BuildingStructure(
            name="Lab",
            modules=modules,
            files=files,
            workflows=workflows,
            connections=connections,
            metadata=metadata,
        )

    def map(self) -> str:
        s = self.structure
        
        # Build map content
        content_lines = [
            f"files: {len(s.files)} total",
        ]
        
        if s.files:
            content_lines.append("  " + ", ".join(s.files[:6]))
            if len(s.files) > 6:
                content_lines.append(f"  ...and {len(s.files) - 6} more")
        
        content_lines.append("")
        content_lines.append(f"workflows: {', '.join(s.workflows[:5])}")
        if len(s.workflows) > 5:
            content_lines.append(f"  ...and {len(s.workflows) - 5} more")
        
        lines = simple_box("Lab", content_lines, 55)
        return "\n".join(lines)

    def diagram(self, diagram_type: str) -> str:
        """Generate Lab-specific subway-style diagrams."""
        if diagram_type == "transit_map":
            # Experimentation routes
            lines = [
                ("●", "Discovery Line", ["Lab", "Factory", "ControlTower"]),
                ("▲", "Prototype Express", ["Lab", "Port", "Customs"]),
                ("■", "Analysis Loop", ["Lab", "Library", "Museum"]),
                ("◆", "Innovation Shuttle", ["Academy", "Lab", "RnD"]),
            ]
            return "\n".join(simple_subway_map(lines, 65))
        elif diagram_type == "hub_connections":
            # Show Lab as hub for experimentation
            routes = {
                "Discovery": ["Factory", "ControlTower"],
                "Prototyping": ["Port", "Customs"],
                "Analysis": ["Library", "Museum"],
                "Research": ["Academy", "RnD"],
            }
            return "\n".join(subway_connection_map("Lab", routes, 65))
        return super().diagram(diagram_type)
