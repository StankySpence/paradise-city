#!/usr/bin/env python3
"""
Factory Project Integration

Integrates the Project Registry with Factory tickets.
Allows tickets to reference projects and tracks which buildings
are working on which projects.

Usage:
    from factory.project_integration import ProjectTicketIntegration
    
    # Create a ticket for a specific project
    integration = ProjectTicketIntegration()
    ticket = integration.create_project_ticket(
        project_name="straincellar",
        description="Implement new strain tracking",
        priority="P1"
    )
    
    # Get all tickets for a project
    tickets = integration.get_project_tickets("straincellar")
    
    # Route work to appropriate building
    integration.route_to_building(ticket.id, "factory")
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# Import ProjectRegistry
try:
    from controltower.projects import ProjectRegistry, Project, BUILDINGS
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from controltower.projects import ProjectRegistry, Project, BUILDINGS


# Factory paths
FACTORY_ROOT = Path.home() / ".autonomous" / "factory"
TICKETS_DIR = FACTORY_ROOT / "tickets"
ORCHESTRATOR_DB = FACTORY_ROOT / "orchestrator.db"


@dataclass
class ProjectTicket:
    """A ticket with project context."""
    id: str
    description: str
    project: str  # Project name
    building: Optional[str]  # Assigned building
    priority: str
    status: str
    created_at: str
    metadata: dict

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "description": self.description,
            "project": self.project,
            "building": self.building,
            "priority": self.priority,
            "status": self.status,
            "created_at": self.created_at,
            "metadata": self.metadata,
        }


class ProjectTicketIntegration:
    """
    Integrates Project Registry with Factory tickets.
    
    Provides:
    - Creating tickets linked to projects
    - Tracking which buildings work on which projects
    - Project-aware ticket routing
    - Cross-project work analysis
    """

    def __init__(self):
        self.project_registry = ProjectRegistry()
        self._ensure_factory_dirs()

    def _ensure_factory_dirs(self) -> None:
        """Ensure Factory directories exist."""
        TICKETS_DIR.mkdir(parents=True, exist_ok=True)
        (TICKETS_DIR / "pending").mkdir(exist_ok=True)
        (TICKETS_DIR / "active").mkdir(exist_ok=True)
        (TICKETS_DIR / "blocked").mkdir(exist_ok=True)

    def _generate_ticket_id(self, project: str) -> str:
        """Generate a ticket ID with project prefix."""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        prefix = project.upper()[:4]
        return f"{prefix}-{timestamp}"

    def create_project_ticket(
        self,
        project_name: str,
        description: str,
        priority: str = "P2",
        building: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> Optional[ProjectTicket]:
        """
        Create a new Factory ticket linked to a project.

        Args:
            project_name: Name of the project
            description: Ticket description
            priority: P0, P1, P2, or P3
            building: Target building (auto-selected if not specified)
            metadata: Additional metadata

        Returns:
            ProjectTicket if created successfully
        """
        # Verify project exists
        project = self.project_registry.get_project(project_name)
        if not project:
            raise ValueError(f"Project not found: {project_name}")

        # Auto-select building if not specified
        if not building:
            building = self._select_building_for_project(project)

        if building not in BUILDINGS:
            raise ValueError(f"Invalid building: {building}")

        # Create ticket
        ticket_id = self._generate_ticket_id(project_name)
        now = datetime.now(timezone.utc).isoformat()

        ticket_meta = metadata or {}
        ticket_meta["project"] = project_name
        ticket_meta["building"] = building

        ticket = ProjectTicket(
            id=ticket_id,
            description=description,
            project=project_name,
            building=building,
            priority=priority,
            status="pending",
            created_at=now,
            metadata=ticket_meta,
        )

        # Save ticket to Factory
        self._save_ticket(ticket)

        # Update project registry
        self.project_registry.add_ticket_to_project(project_name, ticket_id)
        self.project_registry.update_project_buildings(
            project_name, 
            list(set(project.active_buildings + [building]))
        )

        return ticket

    def _select_building_for_project(self, project: Project) -> str:
        """Select the most appropriate building for project work."""
        # Use primary buildings first
        if project.primary_buildings:
            return project.primary_buildings[0]
        return "factory"  # Default

    def _save_ticket(self, ticket: ProjectTicket) -> None:
        """Save ticket to Factory filesystem."""
        pending_dir = TICKETS_DIR / "pending"
        pending_dir.mkdir(parents=True, exist_ok=True)
        
        ticket_path = pending_dir / f"{ticket.id}.json"
        ticket_path.write_text(json.dumps(ticket.to_dict(), indent=2))

    def get_project_tickets(self, project_name: str) -> list[ProjectTicket]:
        """Get all tickets for a project."""
        tickets = []
        
        # Check all ticket directories
        for subdir in ["pending", "active", "blocked", "suspended"]:
            dir_path = TICKETS_DIR / subdir
            if not dir_path.exists():
                continue
            
            for ticket_file in dir_path.glob("*.json"):
                try:
                    data = json.loads(ticket_file.read_text())
                    if data.get("metadata", {}).get("project") == project_name:
                        tickets.append(ProjectTicket(
                            id=data["id"],
                            description=data["description"],
                            project=data["metadata"].get("project", "unknown"),
                            building=data.get("building") or data["metadata"].get("building"),
                            priority=data.get("priority", "P2"),
                            status=data.get("status", "pending"),
                            created_at=data.get("created_at", ""),
                            metadata=data.get("metadata", {}),
                        ))
                except (json.JSONDecodeError, KeyError):
                    continue
        
        return sorted(tickets, key=lambda t: t.created_at, reverse=True)

    def route_to_building(self, ticket_id: str, building: str) -> bool:
        """
        Route a ticket to a specific building.
        
        Args:
            ticket_id: The ticket ID
            building: Target building
            
        Returns:
            True if successful
        """
        if building not in BUILDINGS:
            return False

        # Find ticket
        for subdir in ["pending", "active", "blocked"]:
            ticket_path = TICKETS_DIR / subdir / f"{ticket_id}.json"
            if ticket_path.exists():
                try:
                    data = json.loads(ticket_path.read_text())
                    data["building"] = building
                    data["metadata"] = data.get("metadata", {})
                    data["metadata"]["building"] = building
                    data["metadata"]["routed_at"] = datetime.now(timezone.utc).isoformat()
                    
                    ticket_path.write_text(json.dumps(data, indent=2))
                    
                    # Update project if linked
                    project_name = data.get("metadata", {}).get("project")
                    if project_name:
                        project = self.project_registry.get_project(project_name)
                        if project:
                            self.project_registry.update_project_buildings(
                                project_name,
                                list(set(project.active_buildings + [building]))
                            )
                    
                    return True
                except (json.JSONDecodeError, KeyError):
                    continue
        
        return False

    def get_building_workload(self, building: str) -> dict:
        """
        Get workload information for a building.
        
        Returns:
            Dict with project breakdown and ticket counts
        """
        if building not in BUILDINGS:
            return {"error": f"Invalid building: {building}"}

        project_counts = {}
        total_tickets = 0
        
        for subdir in ["pending", "active", "blocked"]:
            dir_path = TICKETS_DIR / subdir
            if not dir_path.exists():
                continue
            
            for ticket_file in dir_path.glob("*.json"):
                try:
                    data = json.loads(ticket_file.read_text())
                    ticket_building = data.get("building") or data.get("metadata", {}).get("building")
                    
                    if ticket_building == building:
                        project = data.get("metadata", {}).get("project", "unknown")
                        project_counts[project] = project_counts.get(project, 0) + 1
                        total_tickets += 1
                except (json.JSONDecodeError, KeyError):
                    continue
        
        return {
            "building": building,
            "total_tickets": total_tickets,
            "projects": project_counts,
        }

    def get_work_summary(self) -> dict:
        """
        Get summary of all work across all projects and buildings.
        
        Returns:
            Dict with projects, buildings, and ticket statistics
        """
        projects = self.project_registry.list_active_projects()
        
        summary = {
            "total_projects": len(projects),
            "total_tickets": 0,
            "projects": {},
            "buildings": {b: {"tickets": 0, "projects": []} for b in BUILDINGS.keys()},
        }
        
        for project in projects:
            tickets = self.get_project_tickets(project.name)
            summary["total_tickets"] += len(tickets)
            summary["projects"][project.name] = {
                "display_name": project.display_name,
                "ticket_count": len(tickets),
                "buildings": project.active_buildings or project.primary_buildings,
            }
            
            # Update building stats
            for building in (project.active_buildings or project.primary_buildings):
                if building in summary["buildings"]:
                    summary["buildings"][building]["tickets"] += len(tickets)
                    if project.name not in summary["buildings"][building]["projects"]:
                        summary["buildings"][building]["projects"].append(project.name)
        
        return summary


def main():
    """CLI for Project-Factory integration."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Factory Project Integration")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # create command
    create_parser = subparsers.add_parser("create", help="Create a ticket for a project")
    create_parser.add_argument("project", help="Project name")
    create_parser.add_argument("description", help="Ticket description")
    create_parser.add_argument("--priority", "-p", default="P2", help="Priority P0-P3")
    create_parser.add_argument("--building", "-b", help="Target building")

    # list command
    list_parser = subparsers.add_parser("list", help="List tickets for a project")
    list_parser.add_argument("project", help="Project name")

    # workload command
    workload_parser = subparsers.add_parser("workload", help="Show building workload")
    workload_parser.add_argument("building", help="Building name")

    # summary command
    subparsers.add_parser("summary", help="Show work summary")

    args = parser.parse_args()
    integration = ProjectTicketIntegration()

    if args.command == "create":
        try:
            ticket = integration.create_project_ticket(
                project_name=args.project,
                description=args.description,
                priority=args.priority,
                building=args.building,
            )
            print(f"✓ Created ticket: {ticket.id}")
            print(f"  Project: {ticket.project}")
            print(f"  Building: {ticket.building}")
            print(f"  Priority: {ticket.priority}")
        except ValueError as e:
            print(f"✗ Error: {e}")
            return 1

    elif args.command == "list":
        tickets = integration.get_project_tickets(args.project)
        if tickets:
            print(f"\n  Tickets for {args.project}:")
            print(f"  {'-' * 50}")
            for t in tickets:
                status_icon = {"pending": "⏳", "active": "🔨", "blocked": "🚫"}.get(t.status, "❓")
                print(f"  {status_icon} [{t.priority}] {t.id}")
                print(f"     Building: {t.building}")
                print(f"     {t.description[:60]}...")
        else:
            print(f"  No tickets found for {args.project}")
        print()

    elif args.command == "workload":
        workload = integration.get_building_workload(args.building)
        if "error" in workload:
            print(f"✗ {workload['error']}")
            return 1
        
        print(f"\n  Workload for {args.building}:")
        print(f"  {'-' * 50}")
        print(f"  Total tickets: {workload['total_tickets']}")
        if workload["projects"]:
            print("\n  By project:")
            for project, count in sorted(workload["projects"].items(), key=lambda x: -x[1]):
                print(f"    • {project}: {count} tickets")
        print()

    elif args.command == "summary":
        summary = integration.get_work_summary()
        print(f"\n{'=' * 60}")
        print(f" FACTORY WORK SUMMARY")
        print(f"{'=' * 60}")
        print(f"\n  Active Projects: {summary['total_projects']}")
        print(f"  Total Tickets: {summary['total_tickets']}")
        
        print(f"\n  📊 PROJECT BREAKDOWN")
        print(f"  {'-' * 50}")
        for name, info in sorted(summary["projects"].items()):
            print(f"    {name:<20} {info['ticket_count']:>3} tickets  [{', '.join(info['buildings'])}]")
        
        print(f"\n  🏢 BUILDING WORKLOAD")
        print(f"  {'-' * 50}")
        for name, info in sorted(summary["buildings"].items(), key=lambda x: -x[1]["tickets"]):
            if info["tickets"] > 0:
                print(f"    {name:<20} {info['tickets']:>3} tickets")
        print()

    return 0


if __name__ == "__main__":
    exit(main())
