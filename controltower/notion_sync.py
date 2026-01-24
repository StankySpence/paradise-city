#!/usr/bin/env python3
"""
Paradise City Notion Sync

Syncs Paradise City state to Notion for visibility and tracking.

Syncs:
- Projects from Project Registry → Notion Projects database
- Directives → Notion Tasks (or dedicated database)
- Dispatch Board status → Daily Briefing page

USAGE:
    python notion_sync.py sync-projects       # Sync project registry to Notion
    python notion_sync.py sync-dispatch       # Push dispatch board to Notion
    python notion_sync.py sync-all            # Full sync
    python notion_sync.py status              # Show sync status
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


# Notion database IDs (from search results)
NOTION_PROJECTS_DB = "7397e1fc-9006-4b08-b5f3-4a6512f833e3"

# Sync state file
SYNC_STATE_FILE = Path.home() / ".autonomous" / "paradise-city" / "controltower" / "notion_sync_state.json"


@dataclass
class SyncState:
    """Track what's been synced to Notion."""
    last_sync: Optional[datetime] = None
    synced_projects: dict[str, str] = None  # project_id -> notion_page_id
    synced_directives: dict[str, str] = None

    def __post_init__(self):
        if self.synced_projects is None:
            self.synced_projects = {}
        if self.synced_directives is None:
            self.synced_directives = {}

    def to_dict(self) -> dict:
        return {
            "last_sync": self.last_sync.isoformat() if self.last_sync else None,
            "synced_projects": self.synced_projects,
            "synced_directives": self.synced_directives,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SyncState":
        return cls(
            last_sync=datetime.fromisoformat(data["last_sync"]) if data.get("last_sync") else None,
            synced_projects=data.get("synced_projects", {}),
            synced_directives=data.get("synced_directives", {}),
        )

    @classmethod
    def load(cls) -> "SyncState":
        if SYNC_STATE_FILE.exists():
            try:
                data = json.loads(SYNC_STATE_FILE.read_text())
                return cls.from_dict(data)
            except (json.JSONDecodeError, KeyError):
                pass
        return cls()

    def save(self):
        SYNC_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        SYNC_STATE_FILE.write_text(json.dumps(self.to_dict(), indent=2))


class NotionSync:
    """Sync Paradise City data to Notion via MCP tools."""

    def __init__(self):
        self.state = SyncState.load()
        self._registry = None
        self._dispatch = None

    @property
    def registry(self):
        """Lazy load project registry."""
        if self._registry is None:
            try:
                sys.path.insert(0, str(Path(__file__).parent))
                from projects import ProjectRegistry
                self._registry = ProjectRegistry()
            except ImportError:
                pass
        return self._registry

    @property
    def dispatch(self):
        """Lazy load dispatch board."""
        if self._dispatch is None:
            try:
                try:
                    from infrastructure.dispatch import DispatchBoard
                except ImportError:
                    infra_path = Path(__file__).parent.parent / "infrastructure"
                    sys.path.insert(0, str(infra_path))
                    from dispatch import DispatchBoard
                self._dispatch = DispatchBoard()
            except ImportError:
                pass
        return self._dispatch

    def _call_notion_mcp(self, tool: str, params: dict) -> dict:
        """
        Call Notion MCP tool via Claude Code.

        In production, this would use the MCP client directly.
        For now, we output instructions for Claude to execute.
        """
        # This is a placeholder - actual MCP calls happen through Claude
        print(f"[MCP] Would call: mcp__notion__{tool}")
        print(f"[MCP] Params: {json.dumps(params, indent=2)}")
        return {"status": "pending_mcp_execution"}

    def sync_projects(self, dry_run: bool = False) -> dict:
        """
        Sync project registry to Notion Projects database.

        Args:
            dry_run: If True, show what would be synced without doing it.

        Returns:
            Sync results summary.
        """
        if not self.registry:
            return {"error": "Project registry not available"}

        projects = self.registry.list()
        results = {
            "total": len(projects),
            "to_create": [],
            "to_update": [],
            "skipped": [],
        }

        for proj in projects:
            # Check if already synced
            if proj.id in self.state.synced_projects:
                # Would update existing
                results["to_update"].append({
                    "id": proj.id,
                    "name": proj.name,
                    "notion_page": self.state.synced_projects[proj.id],
                    "status": proj.status.value,
                    "health": proj.health_score,
                })
            else:
                # Would create new
                results["to_create"].append({
                    "id": proj.id,
                    "name": proj.name,
                    "path": proj.path,
                    "status": proj.status.value,
                    "health": proj.health_score,
                    "tech_stack": proj.tech_stack,
                })

        if dry_run:
            return results

        # Generate MCP call instructions
        print("\n" + "=" * 60)
        print(" NOTION SYNC - Projects")
        print("=" * 60)

        if results["to_create"]:
            print(f"\nTo CREATE ({len(results['to_create'])} projects):")
            for proj in results["to_create"]:
                print(f"  - {proj['name']} ({proj['status']}, health: {proj['health']})")
                # Generate page creation params
                page_params = {
                    "parent": {"database_id": NOTION_PROJECTS_DB},
                    "properties": {
                        "Name": {"title": [{"text": {"content": proj["name"]}}]},
                        "Status": {"select": {"name": self._map_status(proj["status"])}},
                        "Project Type": {"select": {"name": "Infrastructure"}},
                        "Notes": {"rich_text": [{"text": {"content": f"Path: {proj['path']}\nHealth: {proj['health']}%\nTech: {', '.join(proj.get('tech_stack', []))}"}}]},
                    }
                }
                print(f"    MCP: mcp__notion__API-post-page with params:")
                print(f"    {json.dumps(page_params, indent=6)[:200]}...")

        if results["to_update"]:
            print(f"\nTo UPDATE ({len(results['to_update'])} projects):")
            for proj in results["to_update"]:
                print(f"  - {proj['name']} (page: {proj['notion_page'][:8]}...)")

        # Update sync state
        self.state.last_sync = datetime.now(timezone.utc)
        self.state.save()

        return results

    def _map_status(self, status: str) -> str:
        """Map Paradise City status to Notion status options."""
        mapping = {
            "active": "Active Development",
            "planning": "Planning",
            "paused": "On Hold",
            "complete": "Complete",
            "archived": "Archived",
        }
        return mapping.get(status, "Planning")

    def sync_dispatch(self, dry_run: bool = False) -> dict:
        """
        Sync dispatch board status to Notion.

        This creates/updates a "Paradise City Status" page with current state.
        """
        if not self.dispatch:
            return {"error": "Dispatch board not available"}

        status = self.dispatch.status()

        results = {
            "timestamp": status["timestamp"],
            "total_active": len(status.get("active_items", [])),
            "total_blocked": len(status.get("blocked_items", [])),
            "buildings": status.get("summary", {}),
        }

        if dry_run:
            return results

        print("\n" + "=" * 60)
        print(" NOTION SYNC - Dispatch Status")
        print("=" * 60)
        print(f"\nTimestamp: {results['timestamp']}")
        print(f"Active items: {results['total_active']}")
        print(f"Blocked items: {results['total_blocked']}")
        print("\nBuilding summary:")
        for bldg, counts in results["buildings"].items():
            if any(v > 0 for v in counts.values()):
                print(f"  {bldg}: {counts}")

        # This would create/update a Notion page with the status
        # For now, just return the summary

        return results

    def sync_all(self, dry_run: bool = False) -> dict:
        """Run all syncs."""
        return {
            "projects": self.sync_projects(dry_run),
            "dispatch": self.sync_dispatch(dry_run),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def status(self) -> dict:
        """Get sync status."""
        return {
            "last_sync": self.state.last_sync.isoformat() if self.state.last_sync else "Never",
            "synced_projects": len(self.state.synced_projects),
            "synced_directives": len(self.state.synced_directives),
            "notion_projects_db": NOTION_PROJECTS_DB,
        }


def main():
    parser = argparse.ArgumentParser(
        description="Paradise City Notion Sync",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # sync-projects command
    proj_parser = subparsers.add_parser("sync-projects", help="Sync projects to Notion")
    proj_parser.add_argument("--dry-run", "-n", action="store_true", help="Show what would be synced")

    # sync-dispatch command
    dispatch_parser = subparsers.add_parser("sync-dispatch", help="Sync dispatch board to Notion")
    dispatch_parser.add_argument("--dry-run", "-n", action="store_true", help="Show what would be synced")

    # sync-all command
    all_parser = subparsers.add_parser("sync-all", help="Sync everything to Notion")
    all_parser.add_argument("--dry-run", "-n", action="store_true", help="Show what would be synced")

    # status command
    subparsers.add_parser("status", help="Show sync status")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    sync = NotionSync()

    if args.command == "sync-projects":
        results = sync.sync_projects(dry_run=args.dry_run)
        if args.dry_run:
            print("\n[DRY RUN] Would sync:")
            print(f"  Create: {len(results.get('to_create', []))} projects")
            print(f"  Update: {len(results.get('to_update', []))} projects")

    elif args.command == "sync-dispatch":
        results = sync.sync_dispatch(dry_run=args.dry_run)

    elif args.command == "sync-all":
        results = sync.sync_all(dry_run=args.dry_run)
        print(f"\nSync complete: {json.dumps(results, indent=2, default=str)[:500]}...")

    elif args.command == "status":
        status = sync.status()
        print("\n" + "=" * 40)
        print(" NOTION SYNC STATUS")
        print("=" * 40)
        print(f"  Last sync: {status['last_sync']}")
        print(f"  Synced projects: {status['synced_projects']}")
        print(f"  Synced directives: {status['synced_directives']}")
        print(f"  Notion DB: {status['notion_projects_db'][:8]}...")
        print("=" * 40)


if __name__ == "__main__":
    main()
