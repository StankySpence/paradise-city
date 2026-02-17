"""
Museum Notion Sync

Syncs maps and architecture to Notion for human-friendly viewing.
Uses existing Notion MCP tools.
"""

import json
from datetime import datetime
from pathlib import Path

# ─────────────────────────────────────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────────────────────────────────────

NOTION_PARENT_PAGE_ID = "paradise-city"  # Will need to be set to actual page ID

ARCHIVE_PATH = Path.home() / ".autonomous" / "paradise-city" / "museum" / "archives"

SYNC_MANIFEST_PATH = ARCHIVE_PATH / "sync_manifest.json"


# ─────────────────────────────────────────────────────────────────────────────
# Sync Manifest
# ─────────────────────────────────────────────────────────────────────────────


def load_manifest() -> dict:
    """Load sync manifest tracking what's been synced"""
    if SYNC_MANIFEST_PATH.exists():
        return json.loads(SYNC_MANIFEST_PATH.read_text())
    return {"synced": {}, "last_sync": None}


def save_manifest(manifest: dict):
    """Save sync manifest"""
    SYNC_MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    manifest["last_sync"] = datetime.now().isoformat()
    SYNC_MANIFEST_PATH.write_text(json.dumps(manifest, indent=2))


# ─────────────────────────────────────────────────────────────────────────────
# Notion API Helpers (would use MCP tools in practice)
# ─────────────────────────────────────────────────────────────────────────────


def format_ascii_for_notion(content: str) -> list[dict]:
    """
    Format ASCII art for Notion.
    Wraps in code block to preserve monospace formatting.
    """
    return [
        {
            "object": "block",
            "type": "code",
            "code": {
                "rich_text": [{"type": "text", "text": {"content": content}}],
                "language": "plain text",
            },
        }
    ]


def create_notion_page_payload(title: str, content: str, building: str) -> dict:
    """Create payload for Notion page creation"""
    return {
        "parent": {"page_id": NOTION_PARENT_PAGE_ID},
        "properties": {"title": {"title": [{"text": {"content": title}}]}},
        "children": [
            {
                "object": "block",
                "type": "heading_2",
                "heading_2": {"rich_text": [{"text": {"content": f"{building} Map"}}]},
            },
            {
                "object": "block",
                "type": "paragraph",
                "paragraph": {
                    "rich_text": [
                        {
                            "text": {
                                "content": f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
                            }
                        }
                    ]
                },
            },
            *format_ascii_for_notion(content),
        ],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Sync Operations
# ─────────────────────────────────────────────────────────────────────────────


def collect_artifacts() -> list[dict]:
    """Collect all map artifacts from archives"""
    artifacts = []

    # Check inbox for new artifacts
    inbox_path = ARCHIVE_PATH.parent / "inbox"
    if inbox_path.exists():
        for f in inbox_path.glob("*.json"):
            try:
                artifact = json.loads(f.read_text())
                artifacts.append(artifact)
            except Exception as e:
                print(f"Error loading {f}: {e}")

    # Check archives
    for artifact_type in ["maps", "diagrams", "architecture"]:
        type_path = ARCHIVE_PATH / artifact_type
        if type_path.exists():
            for building_dir in type_path.iterdir():
                if building_dir.is_dir():
                    for f in building_dir.glob("*.txt"):
                        artifacts.append(
                            {
                                "building": building_dir.name,
                                "type": artifact_type,
                                "name": f.stem,
                                "content": f.read_text(),
                            }
                        )

    return artifacts


def sync_to_notion(artifacts: list[dict], dry_run: bool = True) -> dict:
    """
    Sync artifacts to Notion.

    In actual implementation, this would use Notion MCP tools.
    For now, shows what would be synced.
    """
    manifest = load_manifest()
    results = {"created": [], "updated": [], "skipped": []}

    for artifact in artifacts:
        key = f"{artifact['building']}/{artifact['type']}/{artifact['name']}"

        # Check if already synced (by content hash)
        content_hash = hash(artifact.get("content", ""))
        existing = manifest["synced"].get(key)

        if existing and existing.get("hash") == content_hash:
            results["skipped"].append(key)
            continue

        if dry_run:
            action = "Would update" if existing else "Would create"
            print(f"{action}: {key}")
            results["created" if not existing else "updated"].append(key)
        else:
            # Actual Notion sync would happen here using MCP tools
            # Example: mcp__notion__API-post-page(payload)
            payload = create_notion_page_payload(
                title=f"{artifact['building'].title()} - {artifact['name']}",
                content=artifact.get("content", ""),
                building=artifact["building"],
            )
            print(f"Syncing: {key}")
            print(f"Payload: {json.dumps(payload, indent=2)[:500]}...")

            # Record in manifest
            manifest["synced"][key] = {
                "hash": content_hash,
                "synced_at": datetime.now().isoformat(),
                # "notion_page_id": response["id"]  # Would come from actual API
            }
            results["created" if not existing else "updated"].append(key)

    if not dry_run:
        save_manifest(manifest)

    return results


def sync_city_map(dry_run: bool = True) -> dict:
    """Sync the main city map to Notion"""
    from .guide import building_status, city_map

    artifacts = [
        {
            "building": "museum",
            "type": "maps",
            "name": "city-map",
            "content": city_map(),
        },
        {
            "building": "museum",
            "type": "maps",
            "name": "building-status",
            "content": building_status(),
        },
    ]

    return sync_to_notion(artifacts, dry_run=dry_run)


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Museum Notion Sync")
    parser.add_argument("command", choices=["push", "status", "collect"])
    parser.add_argument("--all", action="store_true", help="Sync all artifacts")
    parser.add_argument("--building", help="Sync specific building only")
    parser.add_argument(
        "--dry-run", action="store_true", default=True, help="Show what would be synced"
    )
    parser.add_argument("--execute", action="store_true", help="Actually sync (not dry-run)")

    args = parser.parse_args()
    dry_run = not args.execute

    if args.command == "collect":
        artifacts = collect_artifacts()
        print(f"Found {len(artifacts)} artifacts:")
        for a in artifacts:
            print(f"  - {a['building']}/{a['type']}/{a['name']}")

    elif args.command == "status":
        manifest = load_manifest()
        print(f"Last sync: {manifest.get('last_sync', 'Never')}")
        print(f"Synced items: {len(manifest.get('synced', {}))}")
        for key in sorted(manifest.get("synced", {}).keys()):
            print(f"  - {key}")

    elif args.command == "push":
        if args.all:
            artifacts = collect_artifacts()
        else:
            # Just sync city map by default
            results = sync_city_map(dry_run=dry_run)
            print(f"\nResults: {results}")
            return

        if args.building:
            artifacts = [a for a in artifacts if a["building"] == args.building]

        results = sync_to_notion(artifacts, dry_run=dry_run)
        print(f"\nResults: {results}")


if __name__ == "__main__":
    main()
