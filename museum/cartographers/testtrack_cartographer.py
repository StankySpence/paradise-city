"""Cartographer for the Test Track building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box, subway_connection_map

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class ValidationTrackCartographer(CartographerBase):
    """Generates maps for the Test Track building."""

    def __init__(self):
        super().__init__("testtrack", _REPO_ROOT / "testtrack")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()
        
        # TestTrack-specific workflows
        workflows = ["run_tests", "validate", "test_collection"]
        
        # Check for test organization
        if (self.building_path / "tests").exists():
            workflows.append("test_organization")
        if (self.building_path / "validation").exists():
            workflows.append("validation_rules")
        if (self.building_path / "fixtures").exists():
            workflows.append("fixture_management")
        if (self.building_path / "benchmarks").exists():
            workflows.append("performance_benchmarks")
        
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
        test_files = [f for f in files if f.startswith("test_") or f.endswith("_test.py")]
        metadata = {
            "building": "testtrack",
            "test_count": len(test_files),
            "has_fixtures": (self.building_path / "fixtures").exists(),
            "has_benchmarks": (self.building_path / "benchmarks").exists(),
        }

        return BuildingStructure(
            name="TestTrack",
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
        
        if s.metadata.get("test_count"):
            content_lines.append("")
            content_lines.append(f"tests: {s.metadata['test_count']} files")
        
        lines = simple_box("Test Track", content_lines, 55)
        return "\n".join(lines)

    def diagram(self, diagram_type: str) -> str:
        """Generate TestTrack-specific subway-style diagrams."""
        if diagram_type == "transit_map":
            # Test track routes connecting to all buildings
            lines = [
                ("●", "Unit Test Line", ["TestTrack", "Factory", "ControlTower"]),
                ("▲", "Integration Line", ["TestTrack", "Port", "Postal", "Library"]),
                ("■", "Validation Express", ["TestTrack", "RepairShop", "Lab"]),
                ("◆", "E2E Circle", ["TestTrack", "Museum", "Memory", "Infrastructure"]),
            ]
            from museum.cartographer_base import simple_subway_map
            return "\n".join(simple_subway_map(lines, 65))
        elif diagram_type == "hub_connections":
            # Show TestTrack as hub for quality assurance
            routes = {
                "Pre-commit": ["Factory", "Lab"],
                "CI/CD": ["Port", "ControlTower"],
                "Validation": ["RepairShop", "Library"],
                "Coverage": ["Museum", "Memory"],
            }
            return "\n".join(subway_connection_map("TestTrack", routes, 65))
        return super().diagram(diagram_type)


# Backwards compatibility aliases
TestTrackCartographer = ValidationTrackCartographer
TesttrackCartographer = ValidationTrackCartographer
