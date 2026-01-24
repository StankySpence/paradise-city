#!/usr/bin/env python3
"""
Memory Building CLI

Command-line interface for Paradise City memory operations.

Usage:
    python memory/cli.py recent --limit 3
    python memory/cli.py search "pattern matching"
    python memory/cli.py stats
    python memory/cli.py add "learned X" --source kitchen
    python memory/cli.py sync  # Batch index to Cognee
"""

import argparse
import json
import sys

from memory.memory import CogneeMemory
from memory.config import check_ollama


def cmd_recent(args):
    """Show recent memories."""
    memory = CogneeMemory()
    recent = memory.recent(limit=args.limit)

    if args.json:
        print(json.dumps(recent, indent=2))
    else:
        if not recent:
            print("No memories found.")
            return

        for i, entry in enumerate(recent, 1):
            print(f"{i}. [{entry.get('id', '?')}] {entry['content'][:60]}...")
            if entry.get("metadata"):
                meta = ", ".join(f"{k}={v}" for k, v in entry["metadata"].items())
                print(f"   Meta: {meta}")


def cmd_search(args):
    """Search memories."""
    memory = CogneeMemory()
    results = memory.search(args.query, limit=args.limit)

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        if not results:
            print(f"No results for: {args.query}")
            return

        print(f"Found {len(results)} results for '{args.query}':\n")
        for i, entry in enumerate(results, 1):
            score = entry.get("score", 0)
            print(f"{i}. [{entry.get('id', '?')}] (score: {score:.2f})")
            print(f"   {entry['content'][:80]}...")
            if entry.get("metadata"):
                meta = ", ".join(f"{k}={v}" for k, v in entry["metadata"].items())
                print(f"   Meta: {meta}")
            print()


def cmd_stats(args):
    """Show memory statistics."""
    memory = CogneeMemory()
    stats = memory.stats()

    if args.json:
        print(json.dumps(stats, indent=2))
    else:
        print("Memory Statistics")
        print("=" * 40)
        print(f"  Total memories: {stats['total_memories']}")
        print(f"  Average quality: {stats['avg_quality']}")
        print(f"  Sources:")
        for source, count in stats.get("sources", {}).items():
            print(f"    - {source}: {count}")


def cmd_add(args):
    """Add a new memory."""
    memory = CogneeMemory()

    metadata = {}
    if args.source:
        metadata["source"] = args.source
    if args.building:
        metadata["building"] = args.building

    mem_id = memory.add(args.content, metadata)
    print(f"Added memory: {mem_id}")


def cmd_sync(args):
    """Sync memories to Cognee."""
    # Check Ollama first
    success, message = check_ollama()
    if not success:
        print(f"Error: {message}")
        sys.exit(1)

    print(f"Ollama: {message}")
    print("Syncing memories to Cognee...")

    memory = CogneeMemory()
    result = memory.sync_to_cognee(batch_size=args.batch_size)

    print(f"Indexed: {result['indexed']} memories")
    if result["errors"]:
        print(f"Errors: {len(result['errors'])}")
        for err in result["errors"]:
            print(f"  - {err}")


def cmd_clear(args):
    """Clear all memories."""
    if not args.force:
        confirm = input("Are you sure you want to clear all memories? [y/N] ")
        if confirm.lower() != "y":
            print("Cancelled.")
            return

    memory = CogneeMemory()
    memory.clear()
    print("All memories cleared.")


def main():
    parser = argparse.ArgumentParser(
        description="Memory Building CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command")

    # recent
    recent_parser = subparsers.add_parser("recent", help="Show recent memories")
    recent_parser.add_argument(
        "--limit", "-n", type=int, default=5, help="Number of entries"
    )
    recent_parser.add_argument("--json", action="store_true", help="Output as JSON")
    recent_parser.set_defaults(func=cmd_recent)

    # search
    search_parser = subparsers.add_parser("search", help="Search memories")
    search_parser.add_argument("query", help="Search query")
    search_parser.add_argument(
        "--limit", "-n", type=int, default=5, help="Max results"
    )
    search_parser.add_argument("--json", action="store_true", help="Output as JSON")
    search_parser.set_defaults(func=cmd_search)

    # stats
    stats_parser = subparsers.add_parser("stats", help="Show statistics")
    stats_parser.add_argument("--json", action="store_true", help="Output as JSON")
    stats_parser.set_defaults(func=cmd_stats)

    # add
    add_parser = subparsers.add_parser("add", help="Add a memory")
    add_parser.add_argument("content", help="Memory content")
    add_parser.add_argument("--source", "-s", help="Source (e.g., kitchen, academy)")
    add_parser.add_argument("--building", "-b", help="Building name")
    add_parser.set_defaults(func=cmd_add)

    # sync
    sync_parser = subparsers.add_parser("sync", help="Sync to Cognee")
    sync_parser.add_argument(
        "--batch-size", type=int, default=10, help="Batch size"
    )
    sync_parser.set_defaults(func=cmd_sync)

    # clear
    clear_parser = subparsers.add_parser("clear", help="Clear all memories")
    clear_parser.add_argument("--force", "-f", action="store_true", help="Skip confirmation")
    clear_parser.set_defaults(func=cmd_clear)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    args.func(args)


if __name__ == "__main__":
    main()
