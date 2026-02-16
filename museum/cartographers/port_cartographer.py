"""Cartographer for the Port building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box, simple_flow, simple_tree

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class PortCartographer(CartographerBase):
    """Generates maps for the Port (multi-model routing) building."""

    def __init__(self):
        super().__init__("port", _REPO_ROOT / "port")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()
        
        # Port-specific workflows
        workflows = ["route", "execute", "provider_management"]
        
        # Check for specific components
        if (self.building_path / "embassies").exists():
            workflows.append("embassy_coordination")
        if (self.building_path / "router.py").exists():
            workflows.append("intelligent_routing")
        if (self.building_path / "providers.json").exists():
            workflows.append("provider_config")
        if (self.building_path / "strategies").exists():
            workflows.append("routing_strategies")
        if (self.building_path / "fallback").exists():
            workflows.append("fallback_handling")
        if (self.building_path / "sensitivity").exists():
            workflows.append("sensitivity_rules")
        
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
            "building": "port",
            "has_embassies": (self.building_path / "embassies").exists(),
            "has_router": (self.building_path / "router.py").exists(),
            "has_providers_config": (self.building_path / "providers.json").exists(),
        }
        
        # Count providers if config exists
        providers_file = self.building_path / "providers.json"
        if providers_file.exists():
            try:
                import json
                providers_data = json.loads(providers_file.read_text())
                if isinstance(providers_data, dict) and "providers" in providers_data:
                    metadata["provider_count"] = len(providers_data["providers"])
            except Exception:
                metadata["provider_count"] = 0

        return BuildingStructure(
            name="Port",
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
        
        if s.metadata.get("provider_count") is not None:
            content_lines.append("")
            content_lines.append(f"providers: {s.metadata['provider_count']}")
        
        lines = simple_box("Port", content_lines, 55)
        return "\n".join(lines)

    def diagram(self, diagram_type: str) -> str:
        """Generate Port-specific diagrams."""
        if diagram_type == "routing_flow":
            steps = [
                ("Request Received", "input"),
                ("Strategy Selection", "strategy"),
                ("Provider Choice", "route"),
                ("Execution", "execute"),
                ("Response", "output"),
            ]
            return "\n".join(simple_flow(steps))
        elif diagram_type == "fallback_chain":
            return "\n".join(simple_tree(
                "Port Fallback Chain",
                {
                    "Primary": ["Preferred Provider"],
                    "On Failure": ["Secondary Provider"],
                    "Last Resort": ["Default Provider"],
                }
            ))
        elif diagram_type == "embassy_structure":
            return "\n".join(simple_tree(
                "Port Embassies",
                {
                    "Customs": ["Validation", "Inspection"],
                    "Immigration": ["Identity", "Access Control"],
                    "Embassy": ["Diplomacy", "Protocol"],
                }
            ))
        return super().diagram(diagram_type)
