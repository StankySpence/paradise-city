"""Cartographer for the Academy building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box, simple_tree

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
        content_lines.append(f"workflows: {', '.join(s.workflows)}")
        
        # Add metadata info
        if s.metadata.get("mode_count") is not None:
            content_lines.append("")
            content_lines.append(f"modes: {s.metadata['mode_count']}")
        
        if s.metadata.get("preamble_count") is not None:
            content_lines.append(f"preambles: {s.metadata['preamble_count']}")
        
        lines = simple_box("Academy", content_lines, 55)
        return "\n".join(lines)

    def diagram(self, diagram_type: str) -> str:
        """Generate Academy-specific diagrams."""
        if diagram_type == "mode_hierarchy":
            # Show mode organization by cluster
            return "\n".join(simple_tree(
                "Academy Modes",
                {
                    "STRATEGIC": ["01-10"],
                    "TACTICAL": ["11-20"],
                    "COLLABORATIVE": ["21-30"],
                    "REFLECTIVE": ["31-40"],
                    "DIAGNOSTIC": ["41-50"],
                    "SYNTHESIS": ["51-80"],
                }
            ))
        elif diagram_type == "catalog_flow":
            from museum.cartographer_base import simple_flow
            steps = [
                ("Mode Definition", "catalog/modes.json"),
                ("Preamble Generation", "preambles/*.md"),
                ("Mode Activation", "runtime"),
                ("Agent Specialization", "execution"),
            ]
            return "\n".join(simple_flow(steps))
        return super().diagram(diagram_type)
