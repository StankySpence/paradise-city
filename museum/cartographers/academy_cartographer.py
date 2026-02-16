"""Cartographer for the Academy building."""

from pathlib import Path

from museum.cartographer_base import (
    CartographerBase,
    BuildingStructure,
    simple_box,
    simple_subway_map,
    subway_connection_map,
)

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class AcademyCartographer(CartographerBase):
    """Generates maps for the Academy (mode catalog) building."""

    def __init__(self):
        super().__init__("academy", _REPO_ROOT / "academy")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()
        
        # Academy-specific workflows
        workflows = ["catalog", "modes", "preambles"]
        
        # Check for modes.json
        catalog_path = self.building_path / "catalog"
        if catalog_path.exists():
            workflows.append("catalog_management")
            if (catalog_path / "modes.json").exists():
                workflows.append("mode_definitions")
        
        # Check for preambles directory
        if (self.building_path / "preambles").exists():
            workflows.append("preamble_generation")
        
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
            "building": "academy",
            "catalog_path": str(catalog_path) if catalog_path.exists() else None,
        }
        
        # Count modes and preambles if they exist
        if catalog_path.exists():
            modes_file = catalog_path / "modes.json"
            if modes_file.exists():
                try:
                    import json
                    modes_data = json.loads(modes_file.read_text())
                    if isinstance(modes_data, dict) and "modes" in modes_data:
                        metadata["mode_count"] = len(modes_data["modes"])
                    elif isinstance(modes_data, list):
                        metadata["mode_count"] = len(modes_data)
                except Exception:
                    metadata["mode_count"] = 0
        
        preambles_dir = self.building_path / "preambles"
        if preambles_dir.exists():
            preamble_files = list(preambles_dir.glob("*.md"))
            metadata["preamble_count"] = len(preamble_files)

        return BuildingStructure(
            name="Academy",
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
        content_lines.append(f"workflows: {', '.join(s.workflows[:6])}")
        if len(s.workflows) > 6:
            content_lines.append(f"  ...and {len(s.workflows) - 6} more")
        
        # Add metadata info
        if s.metadata.get("mode_count") is not None:
            content_lines.append("")
            content_lines.append(f"modes: {s.metadata['mode_count']}")
        
        if s.metadata.get("preamble_count") is not None:
            content_lines.append(f"preambles: {s.metadata['preamble_count']}")
        
        lines = simple_box("Academy", content_lines, 55)
        return "\n".join(lines)

    def diagram(self, diagram_type: str) -> str:
        """Generate Academy-specific subway-style diagrams."""
        if diagram_type == "transit_map":
            # Mode lines by cluster (like subway lines by color)
            lines = [
                ("●", "Strategic Line (01-10)", ["Academy", "ControlTower", "Factory"]),
                ("▲", "Tactical Line (11-20)", ["Academy", "Postal", "Port"]),
                ("■", "Collaborative Line (21-30)", ["Academy", "Library", "Museum"]),
                ("◆", "Reflective Line (31-40)", ["Academy", "Memory", "TestTrack"]),
                ("★", "Diagnostic Line (41-50)", ["Academy", "Lab", "RepairShop"]),
                ("◉", "Synthesis Line (51-80)", ["Academy", "Infrastructure", "StreetSweeper"]),
            ]
            return "\n".join(simple_subway_map(lines, 65))
        elif diagram_type == "hub_connections":
            # Show Academy as central hub for modes
            routes = {
                "Strategic": ["ControlTower", "Factory"],
                "Tactical": ["Postal", "Port"],
                "Collaborative": ["Library", "Museum"],
                "Reflective": ["Memory", "TestTrack"],
                "Diagnostic": ["Lab", "RepairShop"],
                "Synthesis": ["Infrastructure", "StreetSweeper"],
            }
            return "\n".join(subway_connection_map("Academy", routes, 65))
        return super().diagram(diagram_type)
