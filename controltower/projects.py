#!/usr/bin/env python3
"""
Paradise City Project Registry v2

Manages all projects that Paradise City orchestrates work for.
Stores data in JSON format and provides building-to-project mappings.

USAGE:
    python projects.py list                    # List all projects
    python projects.py status <project>        # Get project status
    python projects.py add <name> <repo>       # Register a new project
    python projects.py scan                    # Auto-discover projects in ~/DEV
    python projects.py work                    # Show what needs work across all
    python projects.py buildings <project>     # Show buildings working on project
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional


# ─────────────────────────────────────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────────────────────────────────────

DEFAULT_DATA_DIR = Path.home() / ".autonomous" / "paradise-city" / "controltower"
PROJECTS_JSON_PATH = DEFAULT_DATA_DIR / "projects.json"

# Buildings in Paradise City that can work on projects
BUILDINGS = {
    "controltower": "Command and coordination center",
    "factory": "Task execution and code generation",
    "testtrack": "Validation and testing",
    "repairshop": "Debugging and fixes",
    "academy": "Agent training and modes",
    "rnd": "Research and development",
    "immigration": "Agent spawning and staffing",
    "locksmith": "Secrets and credentials",
    "memory": "Cross-session knowledge",
    "museum": "Documentation",
    "postal": "Human-facing output",
    "customs": "Integration and validation",
    "embassy": "External integrations",
    "infrastructure": "Dispatch and coordination",
    "jail": "Container isolation",
    "library": "Research storage",
    "observability": "Monitoring and metrics",
    "port": "External connections",
    "qa": "Quality assurance",
    "streetsweeper": "Cleanup and maintenance",
}

# The 7 primary external projects Paradise City manages
KNOWN_PROJECTS = {
    "straincellar": {
        "repo": "local",
        "description": "Strain management system",
        "primary_buildings": ["factory", "testtrack"],
    },
    "abledumb": {
        "repo": "local", 
        "description": "Accessibility tools",
        "primary_buildings": ["factory", "rnd"],
    },
    "vitruvian": {
        "repo": "local",
        "description": "Vitruvian engine sandbox",
        "primary_buildings": ["factory", "testtrack", "rnd"],
    },
    "borussia": {
        "repo": "local", 
        "description": "Borussia minerals project",
        "primary_buildings": ["factory", "academy"],
    },
    "gus-runner": {
        "repo": "local",
        "description": "Task runner system",
        "primary_buildings": ["factory", "infrastructure"],
    },
    "math-research": {
        "repo": "local",
        "description": "Mathematical research tools",
        "primary_buildings": ["rnd", "library"],
    },
    "paradise-city": {
        "repo": "local",
        "description": "Paradise City itself",
        "primary_buildings": ["controltower", "factory", "testtrack", "repairshop"],
    },
}


# ─────────────────────────────────────────────────────────────────────────────
# ENUMS
# ─────────────────────────────────────────────────────────────────────────────

class ProjectStatus(Enum):
    """Status of a project."""
    ACTIVE = "active"  # Being actively worked on
    PAUSED = "paused"  # On hold
    PLANNING = "planning"  # In planning phase
    MAINTENANCE = "maintenance"  # Feature complete, just fixes
    ARCHIVED = "archived"  # No longer active


class ProjectType(Enum):
    """Type of project."""
    APP = "app"  # User-facing application
    PACKAGE = "package"  # Shared library/package
    TOOL = "tool"  # Developer tool
    PROTOCOL = "protocol"  # Protocol/spec definition
    INFRA = "infra"  # Infrastructure


# ─────────────────────────────────────────────────────────────────────────────
# DATA CLASSES
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Project:
    """A project in the Paradise City registry."""
    name: str  # Unique identifier (slug)
    display_name: str  # Human-readable name
    repo: str  # Repository URL or "local"
    local_path: Optional[str]  # Local filesystem path
    project_type: ProjectType
    status: ProjectStatus
    description: str
    tech_stack: list[str]
    primary_buildings: list[str]  # Buildings primarily responsible
    active_buildings: list[str]  # Currently working buildings
    tickets: list[str]  # Associated ticket IDs
    registered_at: str
    last_activity: Optional[str] = None
    priority: str = "P2"  # P0-P3
    notes: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "display_name": self.display_name,
            "repo": self.repo,
            "local_path": self.local_path,
            "project_type": self.project_type.value,
            "status": self.status.value,
            "description": self.description,
            "tech_stack": self.tech_stack,
            "primary_buildings": self.primary_buildings,
            "active_buildings": self.active_buildings,
            "tickets": self.tickets,
            "registered_at": self.registered_at,
            "last_activity": self.last_activity,
            "priority": self.priority,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Project":
        return cls(
            name=data["name"],
            display_name=data.get("display_name", data["name"]),
            repo=data.get("repo", "local"),
            local_path=data.get("local_path"),
            project_type=ProjectType(data.get("project_type", "app")),
            status=ProjectStatus(data.get("status", "active")),
            description=data.get("description", ""),
            tech_stack=data.get("tech_stack", []),
            primary_buildings=data.get("primary_buildings", []),
            active_buildings=data.get("active_buildings", []),
            tickets=data.get("tickets", []),
            registered_at=data.get("registered_at", datetime.now(timezone.utc).isoformat()),
            last_activity=data.get("last_activity"),
            priority=data.get("priority", "P2"),
            notes=data.get("notes"),
        )


# ─────────────────────────────────────────────────────────────────────────────
# PROJECT REGISTRY
# ─────────────────────────────────────────────────────────────────────────────

class ProjectRegistry:
    """
    Registry of all projects Paradise City manages.
    
    Data Structure (projects.json):
    {
        "version": "2.0",
        "last_updated": "2026-02-16T20:59:00Z",
        "projects": {
            "straincellar": { ... },
            "abledumb": { ... }
        },
        "building_assignments": {
            "factory": ["straincellar", "abledumb"],
            "testtrack": ["straincellar", "vitruvian"]
        }
    }
    """

    def __init__(self, json_path: Optional[Path] = None):
        self.json_path = Path(json_path) if json_path else PROJECTS_JSON_PATH
        self.json_path.parent.mkdir(parents=True, exist_ok=True)
        self._data = self._load_data()

    def _load_data(self) -> dict:
        """Load data from JSON file or create default structure."""
        if self.json_path.exists():
            with open(self.json_path, 'r') as f:
                return json.load(f)
        
        return {
            "version": "2.0",
            "last_updated": datetime.now(timezone.utc).isoformat(),
            "projects": {},
            "building_assignments": {building: [] for building in BUILDINGS.keys()},
        }

    def _save_data(self) -> None:
        """Save data to JSON file."""
        self._data["last_updated"] = datetime.now(timezone.utc).isoformat()
        with open(self.json_path, 'w') as f:
            json.dump(self._data, f, indent=2)

    def _update_building_assignments(self) -> None:
        """Rebuild building assignments from project data."""
        self._data["building_assignments"] = {building: [] for building in BUILDINGS.keys()}
        
        for project_name, project_data in self._data["projects"].items():
            for building in project_data.get("active_buildings", []):
                if building in self._data["building_assignments"]:
                    if project_name not in self._data["building_assignments"][building]:
                        self._data["building_assignments"][building].append(project_name)

    # ─────────────────────────────────────────────────────────────────────────
    # Core Registry Methods
    # ─────────────────────────────────────────────────────────────────────────

    def register_project(
        self,
        name: str,
        repo: str,
        local_path: Optional[str] = None,
        display_name: Optional[str] = None,
        description: Optional[str] = None,
        project_type: ProjectType = ProjectType.APP,
        status: ProjectStatus = ProjectStatus.ACTIVE,
        priority: str = "P2",
        primary_buildings: Optional[list[str]] = None,
    ) -> Project:
        """
        Register a new project in the registry.

        Args:
            name: Unique project identifier (slug)
            repo: Repository URL or "local"
            local_path: Local filesystem path
            display_name: Human-readable name
            description: Project description
            project_type: Type of project
            status: Initial status
            priority: Priority level P0-P3
            primary_buildings: Buildings primarily responsible for this project

        Returns:
            The registered Project
        """
        now = datetime.now(timezone.utc).isoformat()
        
        # Use known project data if available
        known = KNOWN_PROJECTS.get(name.lower(), {})
        
        project = Project(
            name=name.lower().replace(" ", "-").replace("_", "-"),
            display_name=display_name or name,
            repo=repo,
            local_path=local_path,
            project_type=project_type,
            status=status,
            description=description or known.get("description", f"{name} project"),
            tech_stack=[],
            primary_buildings=primary_buildings or known.get("primary_buildings", ["factory"]),
            active_buildings=[],
            tickets=[],
            registered_at=now,
            priority=priority,
        )

        self._data["projects"][project.name] = project.to_dict()
        self._update_building_assignments()
        self._save_data()
        
        return project

    def get_project(self, name: str) -> Optional[Project]:
        """Get a project by name."""
        name = name.lower().replace(" ", "-").replace("_", "-")
        if name in self._data["projects"]:
            return Project.from_dict(self._data["projects"][name])
        return None

    def list_active_projects(self) -> list[Project]:
        """List all active projects."""
        active = []
        for project_data in self._data["projects"].values():
            if project_data.get("status") == ProjectStatus.ACTIVE.value:
                active.append(Project.from_dict(project_data))
        return sorted(active, key=lambda p: (p.priority != "P0", p.priority != "P1", p.priority != "P2", p.name))

    def list_all_projects(self) -> list[Project]:
        """List all projects regardless of status."""
        projects = [Project.from_dict(data) for data in self._data["projects"].values()]
        return sorted(projects, key=lambda p: (p.status.value != "active", p.priority, p.name))

    def update_project_status(self, name: str, status: ProjectStatus) -> bool:
        """Update project status."""
        name = name.lower().replace(" ", "-").replace("_", "-")
        if name not in self._data["projects"]:
            return False
        
        self._data["projects"][name]["status"] = status.value
        self._data["projects"][name]["last_activity"] = datetime.now(timezone.utc).isoformat()
        self._save_data()
        return True

    def update_project_buildings(self, name: str, buildings: list[str]) -> bool:
        """Update which buildings are actively working on a project."""
        name = name.lower().replace(" ", "-").replace("_", "-")
        if name not in self._data["projects"]:
            return False
        
        # Validate building names
        valid_buildings = [b for b in buildings if b in BUILDINGS]
        
        self._data["projects"][name]["active_buildings"] = valid_buildings
        self._data["projects"][name]["last_activity"] = datetime.now(timezone.utc).isoformat()
        self._update_building_assignments()
        self._save_data()
        return True

    def get_project_buildings(self, name: str) -> dict:
        """
        Get information about which buildings are working on a project.
        
        Returns:
            Dict with:
                - primary: List of primary responsible buildings
                - active: List of currently active buildings
                - available: List of buildings that could work on it
        """
        name = name.lower().replace(" ", "-").replace("_", "-")
        if name not in self._data["projects"]:
            return {"primary": [], "active": [], "available": []}
        
        project_data = self._data["projects"][name]
        primary = project_data.get("primary_buildings", [])
        active = project_data.get("active_buildings", [])
        
        # Available = all buildings not currently active on this project
        available = [b for b in BUILDINGS.keys() if b not in active]
        
        return {
            "primary": primary,
            "active": active,
            "available": available,
        }

    def add_ticket_to_project(self, project_name: str, ticket_id: str) -> bool:
        """Associate a Factory ticket with a project."""
        name = project_name.lower().replace(" ", "-").replace("_", "-")
        if name not in self._data["projects"]:
            return False
        
        tickets = self._data["projects"][name].get("tickets", [])
        if ticket_id not in tickets:
            tickets.append(ticket_id)
            self._data["projects"][name]["tickets"] = tickets
            self._data["projects"][name]["last_activity"] = datetime.now(timezone.utc).isoformat()
            self._save_data()
        return True

    def get_project_tickets(self, name: str) -> list[str]:
        """Get all ticket IDs associated with a project."""
        name = name.lower().replace(" ", "-").replace("_", "-")
        if name not in self._data["projects"]:
            return []
        return self._data["projects"][name].get("tickets", [])

    def get_building_projects(self, building: str) -> list[Project]:
        """Get all projects assigned to a specific building."""
        if building not in BUILDINGS:
            return []
        
        project_names = self._data["building_assignments"].get(building, [])
        projects = []
        for name in project_names:
            if name in self._data["projects"]:
                projects.append(Project.from_dict(self._data["projects"][name]))
        return projects

    # ─────────────────────────────────────────────────────────────────────────
    # Factory Integration
    # ─────────────────────────────────────────────────────────────────────────

    def sync_with_factory_tickets(self) -> dict:
        """
        Sync project tickets with Factory ticket database.
        
        Returns:
            Summary of sync operation
        """
        factory_db = Path.home() / ".autonomous" / "factory" / "orchestrator.db"
        if not factory_db.exists():
            return {"error": "Factory database not found"}
        
        synced = 0
        errors = []
        
        try:
            with sqlite3.connect(factory_db) as conn:
                conn.row_factory = sqlite3.Row
                # Get all tickets with project metadata
                rows = conn.execute(
                    "SELECT id, metadata FROM tickets WHERE metadata LIKE '%project%'"
                ).fetchall()
                
                for row in rows:
                    try:
                        metadata = json.loads(row["metadata"] or "{}")
                        project_name = metadata.get("project")
                        if project_name:
                            if self.add_ticket_to_project(project_name, row["id"]):
                                synced += 1
                    except Exception as e:
                        errors.append(f"{row['id']}: {e}")
        except Exception as e:
            return {"error": str(e)}
        
        return {"synced": synced, "errors": errors}

    # ─────────────────────────────────────────────────────────────────────────
    # Initialization
    # ─────────────────────────────────────────────────────────────────────────

    def initialize_known_projects(self) -> list[Project]:
        """Register all known projects if not already present."""
        registered = []
        
        for name, info in KNOWN_PROJECTS.items():
            if name not in self._data["projects"]:
                local_path = str(Path.home() / "DEV" / name)
                if not Path(local_path).exists():
                    local_path = None
                
                project = self.register_project(
                    name=name,
                    repo=info.get("repo", "local"),
                    local_path=local_path,
                    display_name=name.replace("-", " ").title(),
                    description=info.get("description"),
                    primary_buildings=info.get("primary_buildings", ["factory"]),
                )
                registered.append(project)
        
        return registered


# ─────────────────────────────────────────────────────────────────────────────
# CLI OUTPUT HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def print_projects(projects: list[Project], verbose: bool = False):
    """Print project list."""
    if not projects:
        print("No projects found.")
        return

    print(f"\n{'=' * 70}")
    print(f" PARADISE CITY PROJECT REGISTRY ({len(projects)} projects)")
    print(f"{'=' * 70}\n")

    for p in projects:
        status_icon = {
            ProjectStatus.ACTIVE: "🟢",
            ProjectStatus.PAUSED: "🟡",
            ProjectStatus.PLANNING: "📋",
            ProjectStatus.MAINTENANCE: "🔧",
            ProjectStatus.ARCHIVED: "📦",
        }.get(p.status, "⚪")

        print(f"  {status_icon} [{p.priority}] {p.display_name}")
        print(f"     ID: {p.name}")
        print(f"     Status: {p.status.value}")
        print(f"     Primary Buildings: {', '.join(p.primary_buildings)}")
        
        if p.active_buildings:
            print(f"     Active Buildings: {', '.join(p.active_buildings)}")
        
        if p.tech_stack:
            print(f"     Tech: {', '.join(p.tech_stack)}")
        
        if p.tickets:
            print(f"     Tickets: {len(p.tickets)}")

        if verbose:
            print(f"     Repo: {p.repo}")
            print(f"     Path: {p.local_path or 'N/A'}")
            print(f"     Description: {p.description}")
            if p.notes:
                print(f"     Notes: {p.notes}")

        print()


def print_building_info(registry: ProjectRegistry, project_name: str):
    """Print building information for a project."""
    buildings = registry.get_project_buildings(project_name)
    project = registry.get_project(project_name)
    
    if not project:
        print(f"Project not found: {project_name}")
        return

    print(f"\n{'=' * 70}")
    print(f" BUILDINGS FOR: {project.display_name}")
    print(f"{'=' * 70}\n")

    print("  🏢 PRIMARY BUILDINGS (Responsible)")
    print("  " + "-" * 50)
    for building in buildings["primary"]:
        desc = BUILDINGS.get(building, "Unknown")
        print(f"    • {building:<20} - {desc}")
    
    print(f"\n  🔨 ACTIVE BUILDINGS (Currently Working)")
    print("  " + "-" * 50)
    if buildings["active"]:
        for building in buildings["active"]:
            desc = BUILDINGS.get(building, "Unknown")
            print(f"    • {building:<20} - {desc}")
    else:
        print("    (No buildings currently active)")
    
    print(f"\n  📋 AVAILABLE BUILDINGS (Can Be Assigned)")
    print("  " + "-" * 50)
    for building in buildings["available"][:10]:  # Limit to first 10
        desc = BUILDINGS.get(building, "Unknown")
        print(f"    • {building:<20} - {desc}")
    
    if len(buildings["available"]) > 10:
        print(f"    ... and {len(buildings['available']) - 10} more")

    print()


# ─────────────────────────────────────────────────────────────────────────────
# MAIN CLI
# ─────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Paradise City Project Registry v2")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # list command
    list_parser = subparsers.add_parser("list", help="List all projects")
    list_parser.add_argument("--status", "-s", help="Filter by status")
    list_parser.add_argument("--verbose", "-v", action="store_true")
    list_parser.add_argument("--json", "-j", action="store_true")

    # status command
    status_parser = subparsers.add_parser("status", help="Get project status")
    status_parser.add_argument("project", help="Project name/ID")
    status_parser.add_argument("--json", "-j", action="store_true")

    # add command
    add_parser = subparsers.add_parser("add", help="Add a project")
    add_parser.add_argument("name", help="Project name")
    add_parser.add_argument("repo", help="Repository URL or 'local'")
    add_parser.add_argument("--path", "-p", help="Local path")
    add_parser.add_argument("--description", "-d", help="Description")
    add_parser.add_argument("--priority", default="P2", help="Priority P0-P3")
    add_parser.add_argument("--buildings", "-b", help="Comma-separated building list")

    # init command - register known projects
    subparsers.add_parser("init", help="Initialize with known projects")

    # buildings command
    buildings_parser = subparsers.add_parser("buildings", help="Show buildings for a project")
    buildings_parser.add_argument("project", help="Project name/ID")

    # sync command
    subparsers.add_parser("sync", help="Sync with Factory tickets")

    # tickets command
    tickets_parser = subparsers.add_parser("tickets", help="Show tickets for a project")
    tickets_parser.add_argument("project", help="Project name/ID")

    args = parser.parse_args()
    registry = ProjectRegistry()

    if args.command == "list":
        if args.status:
            status = ProjectStatus(args.status)
            projects = [p for p in registry.list_all_projects() if p.status == status]
        else:
            projects = registry.list_all_projects()

        if args.json:
            print(json.dumps([p.to_dict() for p in projects], indent=2))
        else:
            print_projects(projects, verbose=args.verbose)

    elif args.command == "status":
        project = registry.get_project(args.project)
        if project:
            if args.json:
                print(json.dumps(project.to_dict(), indent=2))
            else:
                print(f"\n{'=' * 70}")
                print(f" PROJECT STATUS: {project.display_name}")
                print(f"{'=' * 70}\n")
                print(f"  ID:          {project.name}")
                print(f"  Status:      {project.status.value}")
                print(f"  Priority:    {project.priority}")
                print(f"  Type:        {project.project_type.value}")
                print(f"  Repository:  {project.repo}")
                print(f"  Local Path:  {project.local_path or 'N/A'}")
                print(f"  Description: {project.description}")
                print(f"  Tech Stack:  {', '.join(project.tech_stack) or 'Unknown'}")
                print(f"  Buildings:   {', '.join(project.primary_buildings)}")
                print(f"  Tickets:     {len(project.tickets)}")
                print(f"  Registered:  {project.registered_at}")
                if project.last_activity:
                    print(f"  Last Active: {project.last_activity}")
                print()
        else:
            print(f"Project not found: {args.project}")
            return 1

    elif args.command == "add":
        buildings = args.buildings.split(",") if args.buildings else None
        project = registry.register_project(
            name=args.name,
            repo=args.repo,
            local_path=args.path,
            description=args.description,
            priority=args.priority,
            primary_buildings=buildings,
        )
        print(f"✓ Added project: {project.display_name}")
        print(f"  ID: {project.name}")
        print(f"  Primary Buildings: {', '.join(project.primary_buildings)}")

    elif args.command == "init":
        print("Initializing known projects...")
        registered = registry.initialize_known_projects()
        if registered:
            print(f"✓ Registered {len(registered)} projects:")
            for p in registered:
                print(f"  - {p.display_name}")
        else:
            print("No new projects to register (all already exist)")

    elif args.command == "buildings":
        print_building_info(registry, args.project)

    elif args.command == "sync":
        print("Syncing with Factory tickets...")
        result = registry.sync_with_factory_tickets()
        if "error" in result:
            print(f"✗ Error: {result['error']}")
            return 1
        print(f"✓ Synced {result['synced']} tickets")
        if result['errors']:
            print(f"  ({len(result['errors'])} errors)")

    elif args.command == "tickets":
        project = registry.get_project(args.project)
        if not project:
            print(f"Project not found: {args.project}")
            return 1
        
        tickets = registry.get_project_tickets(args.project)
        print(f"\n  Tickets for {project.display_name}:")
        if tickets:
            for ticket_id in tickets:
                print(f"    • {ticket_id}")
        else:
            print("    (No tickets)")
        print()

    return 0


if __name__ == "__main__":
    exit(main())
