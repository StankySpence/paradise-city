#!/usr/bin/env python3
"""
Paradise City Notion Sync

Syncs Paradise City state to Notion for visibility and tracking.

Syncs:
- Projects from Project Registry → Notion Projects database
- Directives from directives.db → Notion Directives database
- Directive status changes from Notion → local directives.db
- Dispatch Board status → Daily Briefing page

USAGE:
    python notion_sync.py sync-projects       # Sync project registry to Notion
    python notion_sync.py sync-directives     # Sync directives to Notion
    python notion_sync.py sync-from-notion    # Poll Notion for directive updates
    python notion_sync.py sync-dispatch       # Push dispatch board to Notion
    python notion_sync.py sync-all            # Full sync (projects + directives + dispatch)
    python notion_sync.py status              # Show sync status
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# Notion database IDs (from search results)
NOTION_PROJECTS_DB = "7397e1fc-9006-4b08-b5f3-4a6512f833e3"
NOTION_DIRECTIVES_DB = "YOUR_DIRECTIVES_DB_ID_HERE"  # TODO: Set this

# Sync state file
SYNC_STATE_FILE = (
    Path.home() / ".autonomous" / "paradise-city" / "controltower" / "notion_sync_state.json"
)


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
        self._directive_issuer = None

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

    @property
    def directive_issuer(self):
        """Lazy load directive issuer."""
        if self._directive_issuer is None:
            try:
                try:
                    from controltower.directives import DirectiveIssuer
                except ImportError:
                    from directives import DirectiveIssuer
                self._directive_issuer = DirectiveIssuer()
            except ImportError:
                pass
        return self._directive_issuer

    def _call_notion_api(self, method: str, endpoint: str, body: Optional[dict] = None) -> dict:
        """
        Call Notion API directly via HTTP.

        Uses NOTION_API_KEY env var for authentication.
        Falls back to dry-run output if no key is set.

        Args:
            method: HTTP method (GET, POST, PATCH)
            endpoint: API endpoint path (e.g., /v1/pages)
            body: Optional JSON body

        Returns:
            API response dict, or {"status": "no_api_key"} if unconfigured
        """
        import urllib.error
        import urllib.request

        api_key = os.environ.get("NOTION_API_KEY", "")
        if not api_key:
            print(f"[Notion] No NOTION_API_KEY set. Would call {method} {endpoint}")
            if body:
                print(f"[Notion] Body: {json.dumps(body, indent=2)[:300]}...")
            return {"status": "no_api_key"}

        url = f"https://api.notion.com{endpoint}"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Notion-Version": "2022-06-28",
            "Content-Type": "application/json",
        }

        data = json.dumps(body).encode() if body else None
        req = urllib.request.Request(url, data=data, headers=headers, method=method)

        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            error_body = e.read().decode() if e.fp else ""
            print(f"[Notion] API error {e.code}: {error_body[:200]}")
            return {"error": e.code, "message": error_body[:200]}
        except urllib.error.URLError as e:
            print(f"[Notion] Connection error: {e}")
            return {"error": "connection", "message": str(e)}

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
                results["to_update"].append(
                    {
                        "id": proj.id,
                        "name": proj.name,
                        "notion_page": self.state.synced_projects[proj.id],
                        "status": proj.status.value,
                        "health": proj.health_score,
                    }
                )
            else:
                # Would create new
                results["to_create"].append(
                    {
                        "id": proj.id,
                        "name": proj.name,
                        "path": proj.path,
                        "status": proj.status.value,
                        "health": proj.health_score,
                        "tech_stack": proj.tech_stack,
                    }
                )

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
                page_body = {
                    "parent": {"database_id": NOTION_PROJECTS_DB},
                    "properties": {
                        "Name": {"title": [{"text": {"content": proj["name"]}}]},
                        "Status": {"select": {"name": self._map_status(proj["status"])}},
                        "Project Type": {"select": {"name": "Infrastructure"}},
                        "Notes": {
                            "rich_text": [
                                {
                                    "text": {
                                        "content": f"Path: {proj['path']}\nHealth: {proj['health']}%\nTech: {', '.join(proj.get('tech_stack', []))}"
                                    }
                                }
                            ]
                        },
                    },
                }
                resp = self._call_notion_api("POST", "/v1/pages", page_body)
                if resp.get("id"):
                    self.state.synced_projects[proj["id"]] = resp["id"]
                    print(f"    Created: {resp['id'][:8]}...")
                else:
                    print(f"    Skipped: {resp.get('status', resp.get('error', 'unknown'))}")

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

    def _map_directive_status(self, status: str) -> str:
        """Map internal DirectiveStatus enum to Notion-friendly strings."""
        mapping = {
            "issued": "Issued",
            "accepted": "Accepted",
            "in_progress": "In Progress",
            "testing": "Testing",
            "fixing": "Fixing",
            "complete": "Complete",
            "failed": "Failed",
        }
        return mapping.get(status.lower(), "Issued")

    def _map_directive_to_notion_props(self, directive) -> dict:
        """
        Convert a directive object to Notion page properties format.

        Args:
            directive: Directive object from DirectiveIssuer

        Returns:
            Dict of Notion-formatted properties
        """
        # Use description as title, or fall back to ID
        title = directive.description[:100] if directive.description else directive.id

        return {
            "Name": {"title": [{"text": {"content": title}}]},
            "Status": {"select": {"name": self._map_directive_status(directive.status.value)}},
            "Building": {"select": {"name": directive.target_building.title()}},
            "Priority": {"select": {"name": directive.priority}},
            "Issued": {"date": {"start": directive.issued_at.isoformat()}},
        }

    def sync_directives_to_notion(self, dry_run: bool = False) -> dict:
        """
        Sync directives from directives.db to Notion.

        For each active directive not yet in synced_directives:
        - Create a Notion page with properties
        - Track the mapping in state.synced_directives

        For already-synced directives, update their status in Notion.

        Args:
            dry_run: If True, show what would be synced without doing it.

        Returns:
            Sync results summary: {"created": int, "updated": int, "errors": int}
        """
        if not self.directive_issuer:
            return {
                "error": "Directive issuer not available",
                "created": 0,
                "updated": 0,
                "errors": 0,
            }

        # Get active directives from the database
        try:
            directives = self.directive_issuer.active()
        except Exception as e:
            print(f"[Directives] Error reading directives.db: {e}")
            return {"error": str(e), "created": 0, "updated": 0, "errors": 0}

        results = {
            "created": 0,
            "updated": 0,
            "errors": 0,
            "to_create": [],
            "to_update": [],
        }

        for directive in directives:
            if directive.id in self.state.synced_directives:
                # Already synced - will update
                results["to_update"].append(
                    {
                        "id": directive.id,
                        "description": directive.description[:100],
                        "status": directive.status.value,
                        "notion_page": self.state.synced_directives[directive.id],
                    }
                )
            else:
                # New - will create
                results["to_create"].append(
                    {
                        "id": directive.id,
                        "description": directive.description[:100],
                        "target": directive.target_building,
                        "priority": directive.priority,
                        "status": directive.status.value,
                    }
                )

        if dry_run:
            return results

        # Create new directive pages in Notion
        print("\n" + "=" * 60)
        print(" NOTION SYNC - Directives")
        print("=" * 60)

        if results["to_create"]:
            print(f"\nCreating {len(results['to_create'])} new directives:")
            for item in results["to_create"]:
                print(f"  - {item['id']}: {item['description']} ({item['status']})")

                # Get full directive object to build properties
                try:
                    directive = self.directive_issuer.status(item["id"])
                    if not directive:
                        print("    Skipped: directive not found")
                        results["errors"] += 1
                        continue

                    page_body = {
                        "parent": {"database_id": NOTION_DIRECTIVES_DB},
                        "properties": self._map_directive_to_notion_props(directive),
                    }

                    resp = self._call_notion_api("POST", "/v1/pages", page_body)

                    if resp.get("id"):
                        self.state.synced_directives[item["id"]] = resp["id"]
                        results["created"] += 1
                        print(f"    Created: {resp['id'][:8]}...")
                    else:
                        results["errors"] += 1
                        print(f"    Skipped: {resp.get('status', resp.get('error', 'unknown'))}")

                except Exception as e:
                    results["errors"] += 1
                    print(f"    Error: {e}")

        if results["to_update"]:
            print(f"\nUpdating {len(results['to_update'])} existing directives:")
            for item in results["to_update"]:
                print(
                    f"  - {item['id']}: {item['description']} (page: {item['notion_page'][:8]}...)"
                )

                try:
                    directive = self.directive_issuer.status(item["id"])
                    if not directive:
                        print("    Skipped: directive not found")
                        results["errors"] += 1
                        continue

                    # Update only the status property
                    update_body = {
                        "properties": {
                            "Status": {
                                "select": {
                                    "name": self._map_directive_status(directive.status.value)
                                }
                            }
                        }
                    }

                    resp = self._call_notion_api(
                        "PATCH", f"/v1/pages/{item['notion_page']}", update_body
                    )

                    if resp.get("id"):
                        results["updated"] += 1
                        print(f"    Updated: {resp['id'][:8]}...")
                    else:
                        results["errors"] += 1
                        print(f"    Failed: {resp.get('status', resp.get('error', 'unknown'))}")

                except Exception as e:
                    results["errors"] += 1
                    print(f"    Error: {e}")

        # Update sync state
        self.state.last_sync = datetime.now(timezone.utc)
        self.state.save()

        return {
            "created": results["created"],
            "updated": results["updated"],
            "errors": results["errors"],
        }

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

    def sync_from_notion(self) -> dict:
        """
        Poll Notion for directive status changes and update local directives.

        For each synced directive, query its Notion page and check if the
        status changed. If it did, update the local directive accordingly.

        Returns:
            {"checked": int, "updated": int}
        """
        if not self.directive_issuer:
            return {"error": "Directive issuer not available", "checked": 0, "updated": 0}

        results = {
            "checked": 0,
            "updated": 0,
            "errors": 0,
        }

        print("\n" + "=" * 60)
        print(" NOTION SYNC - Poll for Updates")
        print("=" * 60)

        # Reverse mapping: notion_page_id -> directive_id
        notion_to_directive = {
            page_id: dir_id for dir_id, page_id in self.state.synced_directives.items()
        }

        if not notion_to_directive:
            print("No synced directives to check")
            return results

        print(f"\nChecking {len(notion_to_directive)} synced directives:")

        for notion_page_id, directive_id in notion_to_directive.items():
            results["checked"] += 1

            try:
                # Get current local directive
                local_directive = self.directive_issuer.status(directive_id)
                if not local_directive:
                    print(f"  - {directive_id}: not found locally (skipped)")
                    continue

                # Query Notion for the page
                resp = self._call_notion_api("GET", f"/v1/pages/{notion_page_id}")

                if resp.get("error"):
                    print(f"  - {directive_id}: Notion API error (skipped)")
                    results["errors"] += 1
                    continue

                # Extract status from Notion properties
                notion_status = None
                if resp.get("properties", {}).get("Status"):
                    status_prop = resp["properties"]["Status"]
                    if status_prop.get("select"):
                        notion_status = status_prop["select"].get("name", "").lower()

                if not notion_status:
                    print(f"  - {directive_id}: no status in Notion (skipped)")
                    continue

                # Reverse map Notion status to DirectiveStatus
                status_reverse_map = {
                    "issued": "issued",
                    "accepted": "accepted",
                    "in progress": "in_progress",
                    "testing": "testing",
                    "fixing": "fixing",
                    "complete": "complete",
                    "failed": "failed",
                    "approved": "accepted",  # User approval maps to accepted
                    "rejected": "failed",  # User rejection maps to failed
                }

                mapped_status = status_reverse_map.get(notion_status)
                if not mapped_status:
                    print(f"  - {directive_id}: unknown Notion status '{notion_status}' (skipped)")
                    continue

                # Check if status changed
                current_status = local_directive.status.value
                if mapped_status != current_status:
                    print(f"  - {directive_id}: status changed {current_status} -> {mapped_status}")

                    # Import DirectiveStatus enum
                    try:
                        from controltower.directives import DirectiveStatus
                    except ImportError:
                        from directives import DirectiveStatus

                    # Update local directive
                    try:
                        new_status = DirectiveStatus(mapped_status)
                        self.directive_issuer._update_directive(directive_id, status=new_status)
                        results["updated"] += 1
                        print("    Updated local directive")
                    except Exception as e:
                        print(f"    Error updating: {e}")
                        results["errors"] += 1
                else:
                    print(f"  - {directive_id}: no change ({current_status})")

            except Exception as e:
                print(f"  - {directive_id}: Error: {e}")
                results["errors"] += 1

        return {
            "checked": results["checked"],
            "updated": results["updated"],
            "errors": results["errors"],
        }

    def sync_all(self, dry_run: bool = False) -> dict:
        """Run all syncs."""
        return {
            "projects": self.sync_projects(dry_run),
            "directives": self.sync_directives_to_notion(dry_run),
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
    proj_parser.add_argument(
        "--dry-run", "-n", action="store_true", help="Show what would be synced"
    )

    # sync-directives command
    dir_parser = subparsers.add_parser("sync-directives", help="Sync directives to Notion")
    dir_parser.add_argument(
        "--dry-run", "-n", action="store_true", help="Show what would be synced"
    )

    # sync-from-notion command
    subparsers.add_parser("sync-from-notion", help="Poll Notion for directive status updates")

    # sync-dispatch command
    dispatch_parser = subparsers.add_parser("sync-dispatch", help="Sync dispatch board to Notion")
    dispatch_parser.add_argument(
        "--dry-run", "-n", action="store_true", help="Show what would be synced"
    )

    # sync-all command
    all_parser = subparsers.add_parser("sync-all", help="Sync everything to Notion")
    all_parser.add_argument(
        "--dry-run", "-n", action="store_true", help="Show what would be synced"
    )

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

    elif args.command == "sync-directives":
        results = sync.sync_directives_to_notion(dry_run=args.dry_run)
        if args.dry_run:
            print("\n[DRY RUN] Would sync:")
            print(f"  Create: {len(results.get('to_create', []))} directives")
            print(f"  Update: {len(results.get('to_update', []))} directives")
        else:
            print("\nSync results:")
            print(f"  Created: {results.get('created', 0)}")
            print(f"  Updated: {results.get('updated', 0)}")
            print(f"  Errors: {results.get('errors', 0)}")

    elif args.command == "sync-from-notion":
        results = sync.sync_from_notion()
        print("\nPoll results:")
        print(f"  Checked: {results.get('checked', 0)}")
        print(f"  Updated: {results.get('updated', 0)}")
        print(f"  Errors: {results.get('errors', 0)}")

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
