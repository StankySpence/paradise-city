#!/usr/bin/env python3
"""
Paradise City Project Registry

Manages all projects that Paradise City orchestrates work for.
Each project gets tracked, can receive directives, and has its
work items flow through Kitchen, Test Track, Repair Shop, etc.

USAGE:
    python projects.py list                    # List all projects
    python projects.py status <project>        # Get project status
    python projects.py add <path>              # Register a new project
    python projects.py scan                    # Auto-discover projects in ~/DEV
    python projects.py work                    # Show what needs work across all
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional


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


@dataclass
class Project:
    """A project in the Paradise City registry."""

    id: str  # Unique identifier (slug)
    name: str  # Display name
    path: str  # Absolute path
    project_type: ProjectType
    status: ProjectStatus
    description: str
    tech_stack: list[str]
    has_beads: bool  # Has .beads issue tracking
    has_claude_md: bool  # Has CLAUDE.md
    ts_files: int  # TypeScript file count
    py_files: int  # Python file count
    rs_files: int  # Rust file count
    registered_at: datetime
    last_activity: Optional[datetime] = None
    priority: str = "P2"  # P0-P3
    notes: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "path": self.path,
            "project_type": self.project_type.value,
            "status": self.status.value,
            "description": self.description,
            "tech_stack": self.tech_stack,
            "has_beads": self.has_beads,
            "has_claude_md": self.has_claude_md,
            "ts_files": self.ts_files,
            "py_files": self.py_files,
            "rs_files": self.rs_files,
            "registered_at": self.registered_at.isoformat(),
            "last_activity": self.last_activity.isoformat() if self.last_activity else None,
            "priority": self.priority,
            "notes": self.notes,
        }

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Project":
        return cls(
            id=row["project_id"],
            name=row["name"],
            path=row["path"],
            project_type=ProjectType(row["project_type"]),
            status=ProjectStatus(row["status"]),
            description=row["description"] or "",
            tech_stack=json.loads(row["tech_stack"]) if row["tech_stack"] else [],
            has_beads=bool(row["has_beads"]),
            has_claude_md=bool(row["has_claude_md"]),
            ts_files=row["ts_files"] or 0,
            py_files=row["py_files"] or 0,
            rs_files=row["rs_files"] or 0,
            registered_at=datetime.fromisoformat(row["registered_at"]),
            last_activity=datetime.fromisoformat(row["last_activity"]) if row["last_activity"] else None,
            priority=row["priority"] or "P2",
            notes=row["notes"],
        )

    def code_volume(self) -> int:
        """Total source files."""
        return self.ts_files + self.py_files + self.rs_files

    def health_score(self) -> int:
        """0-100 health score based on various factors."""
        score = 50  # Base

        # Has documentation
        if self.has_claude_md:
            score += 15

        # Has issue tracking
        if self.has_beads:
            score += 15

        # Has code
        if self.code_volume() > 0:
            score += 10
        if self.code_volume() > 50:
            score += 10

        return min(score, 100)


class ProjectRegistry:
    """
    Registry of all projects Paradise City manages.
    """

    DEFAULT_DB_PATH = (
        Path.home() / ".autonomous" / "paradise-city" / "controltower" / "projects.db"
    )

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path) if db_path else self.DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        """Initialize the SQLite database."""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS projects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    path TEXT UNIQUE NOT NULL,
                    project_type TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    description TEXT,
                    tech_stack TEXT,
                    has_beads INTEGER DEFAULT 0,
                    has_claude_md INTEGER DEFAULT 0,
                    ts_files INTEGER DEFAULT 0,
                    py_files INTEGER DEFAULT 0,
                    rs_files INTEGER DEFAULT 0,
                    registered_at TEXT NOT NULL,
                    last_activity TEXT,
                    priority TEXT DEFAULT 'P2',
                    notes TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_projects_status ON projects(status);
                CREATE INDEX IF NOT EXISTS idx_projects_type ON projects(project_type);
            """)

    def _count_files(self, path: Path, extension: str) -> int:
        """Count files with given extension in path."""
        try:
            import subprocess
            result = subprocess.run(
                f"command ls -R '{path}' 2>/dev/null | command grep -c '\\.{extension}' || echo 0",
                shell=True,
                capture_output=True,
                text=True
            )
            return int(result.stdout.strip().split('\n')[0])
        except (ValueError, IndexError):
            return 0

    def _detect_tech_stack(self, path: Path) -> list[str]:
        """Detect tech stack from project files."""
        stack = []

        if (path / "package.json").exists():
            try:
                pkg = json.loads((path / "package.json").read_text())
                deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}

                if "next" in deps:
                    stack.append("Next.js")
                elif "react" in deps:
                    stack.append("React")
                if "vite" in deps:
                    stack.append("Vite")
                if "typescript" in deps:
                    stack.append("TypeScript")
                if "tailwindcss" in deps:
                    stack.append("Tailwind")
                if "drizzle-orm" in deps:
                    stack.append("Drizzle")
                if "prisma" in deps:
                    stack.append("Prisma")
            except (json.JSONDecodeError, OSError):
                stack.append("Node.js")

        if (path / "pyproject.toml").exists():
            stack.append("Python")
            try:
                content = (path / "pyproject.toml").read_text()
                if "fastapi" in content.lower():
                    stack.append("FastAPI")
                if "flask" in content.lower():
                    stack.append("Flask")
                if "sqlalchemy" in content.lower():
                    stack.append("SQLAlchemy")
            except OSError:
                pass

        if (path / "Cargo.toml").exists():
            stack.append("Rust")

        if (path / "docker-compose.yml").exists() or (path / "docker-compose.yaml").exists():
            stack.append("Docker")

        return stack or ["Unknown"]

    def _detect_type(self, path: Path, name: str) -> ProjectType:
        """Detect project type."""
        path_str = str(path).lower()

        if "/apps/" in path_str:
            return ProjectType.APP
        if "/packages/" in path_str:
            return ProjectType.PACKAGE
        if "/tools/" in path_str:
            return ProjectType.TOOL
        if "protocol" in name.lower():
            return ProjectType.PROTOCOL
        if name in ("paradise-city", "kitchen-protocol", "dbnt"):
            return ProjectType.INFRA

        return ProjectType.APP

    def add(
        self,
        path: str | Path,
        name: Optional[str] = None,
        description: Optional[str] = None,
        project_type: Optional[ProjectType] = None,
        status: ProjectStatus = ProjectStatus.ACTIVE,
        priority: str = "P2",
    ) -> Project:
        """
        Add a project to the registry.

        Args:
            path: Path to project root
            name: Display name (defaults to directory name)
            description: Project description
            project_type: Type of project (auto-detected if not specified)
            status: Initial status
            priority: Priority level P0-P3

        Returns:
            The registered Project
        """
        path = Path(path).expanduser().resolve()

        if not path.exists():
            raise ValueError(f"Path does not exist: {path}")

        name = name or path.name
        project_id = name.lower().replace(" ", "-").replace("_", "-")

        # Detect properties
        tech_stack = self._detect_tech_stack(path)
        detected_type = project_type or self._detect_type(path, name)
        has_beads = (path / ".beads").exists()
        has_claude_md = (path / "CLAUDE.md").exists()

        # Count files
        ts_files = self._count_files(path, "ts") + self._count_files(path, "tsx")
        py_files = self._count_files(path, "py")
        rs_files = self._count_files(path, "rs")

        # Get description from CLAUDE.md if not provided
        if not description and has_claude_md:
            try:
                content = (path / "CLAUDE.md").read_text()
                # First non-header, non-empty line
                for line in content.split("\n"):
                    line = line.strip()
                    if line and not line.startswith("#") and not line.startswith("|"):
                        description = line[:200]
                        break
            except OSError:
                pass

        description = description or f"{name} project"
        now = datetime.now(timezone.utc)

        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO projects (
                    project_id, name, path, project_type, status,
                    description, tech_stack, has_beads, has_claude_md,
                    ts_files, py_files, rs_files, registered_at, priority
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                project_id, name, str(path), detected_type.value, status.value,
                description, json.dumps(tech_stack), has_beads, has_claude_md,
                ts_files, py_files, rs_files, now.isoformat(), priority,
            ))

        return Project(
            id=project_id,
            name=name,
            path=str(path),
            project_type=detected_type,
            status=status,
            description=description,
            tech_stack=tech_stack,
            has_beads=has_beads,
            has_claude_md=has_claude_md,
            ts_files=ts_files,
            py_files=py_files,
            rs_files=rs_files,
            registered_at=now,
            priority=priority,
        )

    def scan(self, base_path: str | Path = "~/DEV") -> list[Project]:
        """
        Auto-discover and register projects.

        Args:
            base_path: Base directory to scan

        Returns:
            List of discovered/registered projects
        """
        base = Path(base_path).expanduser().resolve()
        projects = []

        # Scan apps/
        apps_dir = base / "apps"
        if apps_dir.exists():
            for app_dir in apps_dir.iterdir():
                if app_dir.is_dir() and not app_dir.name.startswith("."):
                    try:
                        proj = self.add(app_dir)
                        projects.append(proj)
                    except Exception as e:
                        print(f"Skipping {app_dir}: {e}")

        # Scan packages/
        pkg_dir = base / "packages"
        if pkg_dir.exists():
            for pkg in pkg_dir.iterdir():
                if pkg.is_dir() and not pkg.name.startswith("."):
                    try:
                        proj = self.add(pkg)
                        projects.append(proj)
                    except Exception as e:
                        print(f"Skipping {pkg}: {e}")

        # Scan specific known projects at root level
        for name in ["paradise-city", "kitchen-protocol", "dbnt", "art-museum"]:
            proj_dir = base / name
            if proj_dir.exists():
                try:
                    proj = self.add(proj_dir)
                    projects.append(proj)
                except Exception as e:
                    print(f"Skipping {proj_dir}: {e}")

        return projects

    def get(self, project_id: str) -> Optional[Project]:
        """Get a project by ID."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM projects WHERE project_id = ?",
                (project_id,)
            ).fetchone()
            return Project.from_row(row) if row else None

    def list(
        self,
        status: Optional[ProjectStatus] = None,
        project_type: Optional[ProjectType] = None,
    ) -> list[Project]:
        """List all registered projects."""
        query = "SELECT * FROM projects WHERE 1=1"
        params = []

        if status:
            query += " AND status = ?"
            params.append(status.value)

        if project_type:
            query += " AND project_type = ?"
            params.append(project_type.value)

        query += " ORDER BY priority, name"

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(query, params).fetchall()
            return [Project.from_row(row) for row in rows]

    def update_status(self, project_id: str, status: ProjectStatus) -> None:
        """Update project status."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE projects SET status = ? WHERE project_id = ?",
                (status.value, project_id)
            )

    def update_priority(self, project_id: str, priority: str) -> None:
        """Update project priority."""
        if priority not in ("P0", "P1", "P2", "P3"):
            raise ValueError(f"Invalid priority: {priority}")
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE projects SET priority = ? WHERE project_id = ?",
                (priority, project_id)
            )

    def needs_work(self) -> list[Project]:
        """Get projects that need work (no CLAUDE.md, no beads, low code volume)."""
        projects = self.list(status=ProjectStatus.ACTIVE)

        needs_attention = []
        for p in projects:
            reasons = []
            if not p.has_claude_md:
                reasons.append("needs CLAUDE.md")
            if not p.has_beads:
                reasons.append("needs beads tracking")
            if p.code_volume() < 10:
                reasons.append("needs implementation")

            if reasons:
                p.notes = ", ".join(reasons)
                needs_attention.append(p)

        return sorted(needs_attention, key=lambda p: (p.priority, -len(p.notes or "")))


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

        health = p.health_score()
        health_bar = "█" * (health // 10) + "░" * (10 - health // 10)

        print(f"  {status_icon} [{p.priority}] {p.name}")
        print(f"     Type: {p.project_type.value} | Health: {health_bar} {health}%")
        print(f"     Tech: {', '.join(p.tech_stack[:4])}")
        print(f"     Code: {p.ts_files} TS, {p.py_files} PY, {p.rs_files} RS")

        if verbose:
            print(f"     Path: {p.path}")
            print(f"     Beads: {'✓' if p.has_beads else '✗'} | CLAUDE.md: {'✓' if p.has_claude_md else '✗'}")
            if p.notes:
                print(f"     Notes: {p.notes}")

        print()


def main():
    parser = argparse.ArgumentParser(description="Paradise City Project Registry")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # list command
    list_parser = subparsers.add_parser("list", help="List all projects")
    list_parser.add_argument("--status", "-s", help="Filter by status")
    list_parser.add_argument("--type", "-t", help="Filter by type")
    list_parser.add_argument("--verbose", "-v", action="store_true")
    list_parser.add_argument("--json", "-j", action="store_true")

    # status command
    status_parser = subparsers.add_parser("status", help="Get project status")
    status_parser.add_argument("project", help="Project ID")

    # add command
    add_parser = subparsers.add_parser("add", help="Add a project")
    add_parser.add_argument("path", help="Path to project")
    add_parser.add_argument("--name", "-n", help="Display name")
    add_parser.add_argument("--priority", "-p", default="P2", help="Priority P0-P3")

    # scan command
    scan_parser = subparsers.add_parser("scan", help="Auto-discover projects")
    scan_parser.add_argument("--path", default="~/DEV", help="Base path to scan")

    # work command
    subparsers.add_parser("work", help="Show projects needing work")

    args = parser.parse_args()
    registry = ProjectRegistry()

    if args.command == "list":
        status = ProjectStatus(args.status) if args.status else None
        ptype = ProjectType(args.type) if args.type else None
        projects = registry.list(status=status, project_type=ptype)

        if args.json:
            print(json.dumps([p.to_dict() for p in projects], indent=2))
        else:
            print_projects(projects, verbose=args.verbose)

    elif args.command == "status":
        project = registry.get(args.project)
        if project:
            print(json.dumps(project.to_dict(), indent=2))
        else:
            print(f"Project not found: {args.project}")

    elif args.command == "add":
        project = registry.add(args.path, name=args.name, priority=args.priority)
        print(f"Added project: {project.name}")
        print(f"  ID: {project.id}")
        print(f"  Tech: {', '.join(project.tech_stack)}")
        print(f"  Health: {project.health_score()}%")

    elif args.command == "scan":
        print(f"Scanning {args.path}...")
        projects = registry.scan(args.path)
        print(f"Discovered {len(projects)} projects")
        print_projects(projects)

    elif args.command == "work":
        projects = registry.needs_work()
        if projects:
            print("\n PROJECTS NEEDING WORK")
            print("=" * 50)
            for p in projects:
                print(f"  [{p.priority}] {p.name}: {p.notes}")
        else:
            print("All projects are healthy!")


if __name__ == "__main__":
    main()
