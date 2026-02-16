"""Cartographer for the Repair Shop building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box, subway_connection_map

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class RepairShopCartographer(CartographerBase):
    """Generates maps for the Repair Shop building."""

    def __init__(self):
        super().__init__("repairshop", _REPO_ROOT / "repairshop")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()
        
        # RepairShop-specific workflows
        workflows = ["diagnose", "fix", "repair", "restore"]
        
        # Check for specific components
        if (self.building_path / "diagnostic_modes.json").exists():
            workflows.append("diagnostic_modes")
        if (self.building_path / "diagnostics").exists():
            workflows.append("diagnostic_tools")
        if (self.building_path / "repairs").exists():
            workflows.append("repair_strategies")
        if (self.building_path / "backups").exists():
            workflows.append("backup_management")
        if (self.building_path / "recovery").exists():
            workflows.append("recovery_procedures")
        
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
            "building": "repairshop",
            "has_diagnostics": (self.building_path / "diagnostic_modes.json").exists() or (self.building_path / "diagnostics").exists(),
            "has_backups": (self.building_path / "backups").exists(),
            "has_recovery": (self.building_path / "recovery").exists(),
        }

        return BuildingStructure(
            name="RepairShop",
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
        
        lines = simple_box("Repair Shop", content_lines, 55)
        return "\n".join(lines)

    def diagram(self, diagram_type: str) -> str:
        """Generate RepairShop-specific subway-style diagrams."""
        if diagram_type == "transit_map":
            # Repair routes - emergency services
            lines = [
                ("●", "Emergency Line", ["ControlTower", "RepairShop", "Factory"]),
                ("▲", "Diagnostic Route", ["TestTrack", "RepairShop", "Lab"]),
                ("■", "Recovery Shuttle", ["Memory", "RepairShop", "Infrastructure"]),
                ("◆", "Restoration Loop", ["RepairShop", "Port", "Postal", "Museum"]),
            ]
            from museum.cartographer_base import simple_subway_map
            return "\n".join(simple_subway_map(lines, 65))
        elif diagram_type == "hub_connections":
            # Show RepairShop as hub for fixes and recovery
            routes = {
                "Diagnostics": ["TestTrack", "Lab"],
                "Repairs": ["Factory", "ControlTower"],
                "Recovery": ["Memory", "Infrastructure"],
                "Escalation": ["Port", "Postal"],
            }
            return "\n".join(subway_connection_map("RepairShop", routes, 65))
        return super().diagram(diagram_type)
