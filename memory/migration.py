#!/usr/bin/env python3
"""
Memory v2 Migration Script

Migrates data from Memory v1 (JSON cache) to Memory v2 (SQLite).

Migration includes:
- recent_cache.json → memories table with embeddings
- Generates embeddings for all migrated memories
- Preserves metadata and quality scores

Usage:
    # Dry run (preview changes)
    python memory/migration.py --dry-run

    # Full migration
    python memory/migration.py

    # With verbose output
    python memory/migration.py -v

    # Skip embedding generation (faster, but no semantic search)
    python memory/migration.py --skip-embeddings
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from memory.core.config import get_config
from memory.core.entry import MemoryEntry, MemoryState
from memory.core.storage import Storage


def load_v1_cache(cache_path: Path) -> list[dict]:
    """Load the v1 JSON cache."""
    if not cache_path.exists():
        return []

    try:
        data = json.loads(cache_path.read_text())
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError) as e:
        print(f"Error loading cache: {e}")
        return []


def migrate_entry(entry: dict, generate_embedding: bool = True) -> MemoryEntry:
    """Convert a v1 cache entry to a v2 MemoryEntry."""
    # Parse dates
    created_at = entry.get("created_at")
    if isinstance(created_at, str):
        try:
            created_at = datetime.fromisoformat(created_at)
        except ValueError:
            created_at = datetime.now()
    else:
        created_at = datetime.now()

    # Map quality_score to initial FSRS parameters
    quality_score = entry.get("quality_score", 1.0)

    # Higher quality = higher initial stability
    initial_stability = 1.0 + (quality_score * 4.0)  # 1-5 days

    # Quality affects initial difficulty inversely
    initial_difficulty = max(0.1, 1.0 - quality_score) * 0.5  # 0-0.5

    # Generate embedding if requested
    embedding = None
    if generate_embedding:
        try:
            from memory.ingestion.embeddings import embed

            embedding = embed(entry["content"])
        except Exception as e:
            print(f"  Warning: Could not generate embedding: {e}")

    return MemoryEntry(
        id=entry.get("id", str(hash(entry["content"]))[:8]),
        content=entry["content"],
        metadata=entry.get("metadata", {}),
        created_at=created_at,
        updated_at=created_at,
        stability=initial_stability,
        difficulty=initial_difficulty,
        retrievability=1.0,  # Fresh migration = fully retrievable
        state=MemoryState.ACTIVE,
        embedding=embedding,
    )


def run_migration(
    dry_run: bool = False,
    verbose: bool = False,
    skip_embeddings: bool = False,
) -> dict:
    """
    Run the migration.

    Args:
        dry_run: Preview changes without writing
        verbose: Print detailed progress
        skip_embeddings: Skip embedding generation

    Returns:
        Dict with migration statistics
    """
    config = get_config()
    cache_path = config.data_dir / "recent_cache.json"
    db_path = config.data_dir / "memory.db"

    result = {
        "cache_path": str(cache_path),
        "db_path": str(db_path),
        "total_entries": 0,
        "migrated": 0,
        "skipped": 0,
        "errors": [],
        "dry_run": dry_run,
    }

    # Check for existing v1 data
    if not cache_path.exists():
        print(f"No v1 cache found at {cache_path}")
        return result

    # Load v1 cache
    print(f"Loading v1 cache from {cache_path}...")
    v1_entries = load_v1_cache(cache_path)
    result["total_entries"] = len(v1_entries)

    if not v1_entries:
        print("No entries to migrate.")
        return result

    print(f"Found {len(v1_entries)} entries to migrate.")

    if dry_run:
        print("\n[DRY RUN] Would migrate the following entries:")
        for i, entry in enumerate(v1_entries[:10]):
            content_preview = entry.get("content", "")[:50]
            print(f"  {i + 1}. {content_preview}...")
        if len(v1_entries) > 10:
            print(f"  ... and {len(v1_entries) - 10} more")
        return result

    # Initialize v2 storage
    storage = Storage(db_path)

    # Check for existing v2 data
    existing_count = storage.count()
    if existing_count > 0:
        print(f"\nWarning: v2 database already has {existing_count} entries.")
        confirm = input("Continue and add migrated entries? [y/N] ")
        if confirm.lower() != "y":
            print("Migration cancelled.")
            return result

    # Migrate entries
    print(f"\nMigrating entries (embeddings: {'skip' if skip_embeddings else 'generate'})...")

    for i, entry in enumerate(v1_entries):
        try:
            if verbose:
                content_preview = entry.get("content", "")[:40]
                print(f"  [{i + 1}/{len(v1_entries)}] {content_preview}...")

            # Check if already exists (by ID)
            existing = storage.get(entry.get("id", ""))
            if existing:
                if verbose:
                    print("    Skipping (already exists)")
                result["skipped"] += 1
                continue

            # Convert and save
            memory_entry = migrate_entry(entry, generate_embedding=not skip_embeddings)
            storage.add(memory_entry)
            result["migrated"] += 1

        except Exception as e:
            error_msg = f"Entry {i}: {e}"
            result["errors"].append(error_msg)
            if verbose:
                print(f"    Error: {e}")

    # Print summary
    print(f"\n{'=' * 50}")
    print("Migration Complete")
    print(f"{'=' * 50}")
    print(f"  Total entries: {result['total_entries']}")
    print(f"  Migrated:      {result['migrated']}")
    print(f"  Skipped:       {result['skipped']}")
    print(f"  Errors:        {len(result['errors'])}")

    if result["errors"] and verbose:
        print("\nErrors:")
        for err in result["errors"]:
            print(f"  - {err}")

    # Verify migration
    new_count = storage.count()
    print(f"\n  v2 database now has {new_count} total entries.")

    # Suggest backup
    if result["migrated"] > 0:
        backup_path = cache_path.with_suffix(".json.bak")
        print("\nBackup recommendation:")
        print(f"  mv {cache_path} {backup_path}")

    return result


def main():
    parser = argparse.ArgumentParser(
        description="Migrate Memory v1 (JSON) to Memory v2 (SQLite)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview migration without making changes",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print detailed progress",
    )
    parser.add_argument(
        "--skip-embeddings",
        action="store_true",
        help="Skip embedding generation (faster but no semantic search)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON",
    )

    args = parser.parse_args()

    result = run_migration(
        dry_run=args.dry_run,
        verbose=args.verbose,
        skip_embeddings=args.skip_embeddings,
    )

    if args.json:
        print(json.dumps(result, indent=2))

    # Exit with error code if there were errors
    if result["errors"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
