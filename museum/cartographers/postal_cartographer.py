"""Cartographer for the Postal building."""

from pathlib import Path

from museum.cartographer_base import CartographerBase, BuildingStructure, simple_box, simple_flow

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class PostalCartographer(CartographerBase):
    """Generates maps for the Postal (message routing) building."""

    def __init__(self):
        super().__init__("postal", _REPO_ROOT / "postal")

    def scan(self) -> BuildingStructure:
        files = self.scan_python_files()
        modules = self.scan_modules()
        
        # Postal-specific workflows
        workflows = ["route", "deliver", "send", "receive"]
        
        # Check for specific components
        if (self.building_path / "routes.py").exists():
            workflows.append("routing_table")
        if (self.building_path / "grid_bridge.py").exists():
            workflows.append("grid_integration")
        if (self.building_path / "slack_bots.py").exists():
            workflows.append("slack_delivery")
        if (self.building_path / "inbox_daemon.py").exists():
            workflows.append("inbox_management")
        if (self.building_path / "escalation.py").exists():
            workflows.append("escalation")
        if (self.building_path / "approval_watcher.py").exists():
            workflows.append("approval_watcher")
        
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
            "building": "postal",
            "has_routes": (self.building_path / "routes.py").exists(),
            "has_grid_bridge": (self.building_path / "grid_bridge.py").exists(),
            "has_slack": (self.building_path / "slack_bots.py").exists(),
        }

        return BuildingStructure(
            name="Postal",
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
        
        lines = simple_box("Postal", content_lines, 55)
        return "\n".join(lines)

    def diagram(self, diagram_type: str) -> str:
        """Generate Postal-specific diagrams."""
        if diagram_type == "message_flow":
            steps = [
                ("Message Received", "incoming"),
                ("Route Lookup", "routing"),
                ("Delivery Attempt", "sending"),
                ("Confirmation", "ack"),
            ]
            return "\n".join(simple_flow(steps))
        elif diagram_type == "escalation_flow":
            steps = [
                ("Standard Delivery", "attempt"),
                ("Failure Detected", "error"),
                ("Escalation Triggered", "escalate"),
                ("Fallback Delivery", "retry"),
            ]
            return "\n".join(simple_flow(steps))
        return super().diagram(diagram_type)
