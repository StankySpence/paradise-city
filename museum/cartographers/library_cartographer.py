"""Cartographer for the Library building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box, simple_flow, simple_tree

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class LibraryCartographer(CartographerBase):
    """Generates maps for the Library (research and synthesis) building."""

    def __init__(self):
        super().__init__("library", _REPO_ROOT / "library")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()
        
        # Library-specific workflows
        workflows = ["research", "synthesize", "question", "knowledge_management"]
        
        # Check for specific components
        if (self.building_path / "notes").exists():
            workflows.append("note_taking")
        if (self.building_path / "projects").exists():
            workflows.append("project_tracking")
        if (self.building_path / "sources").exists():
            workflows.append("source_management")
        if (self.building_path / "synthesis").exists():
            workflows.append("synthesis_engine")
        if (self.building_path / "mcp").exists():
            workflows.append("mcp_integration")
        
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
            "building": "library",
            "has_mcp": (self.building_path / "mcp").exists(),
            "has_notes": (self.building_path / "notes").exists(),
            "has_projects": (self.building_path / "projects").exists(),
        }

        return BuildingStructure(
            name="Library",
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
        
        lines = simple_box("Library", content_lines, 55)
        return "\n".join(lines)

    def diagram(self, diagram_type: str) -> str:
        """Generate Library-specific diagrams."""
        if diagram_type == "research_flow":
            steps = [
                ("Query Received", "input"),
                ("Source Lookup", "search"),
                ("Data Collection", "gather"),
                ("Synthesis", "process"),
                ("Insight Output", "deliver"),
            ]
            return "\n".join(simple_flow(steps))
        elif diagram_type == "knowledge_tree":
            return "\n".join(simple_tree(
                "Library Knowledge",
                {
                    "Projects": ["Active", "Archived"],
                    "Notes": ["Research", "Synthesis"],
                    "Sources": ["Web", "Documents", "MCP"],
                }
            ))
        return super().diagram(diagram_type)
