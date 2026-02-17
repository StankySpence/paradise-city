#!/usr/bin/env python3
"""
Memory Building CLI v2

Command-line interface for Paradise City memory operations.

Core Commands:
    python memory/cli.py add "learned X" --source factory
    python memory/cli.py search "pattern matching"
    python memory/cli.py recent --limit 5
    python memory/cli.py stats

Review Commands (FSRS-6):
    python memory/cli.py due                    # Show memories due for review
    python memory/cli.py review <id> --rating 3 # Review (1=Again, 2=Hard, 3=Good, 4=Easy)
    python memory/cli.py forecast               # Show upcoming review counts

Intention Commands (Prospective Memory):
    python memory/cli.py intend "do X" --due tomorrow
    python memory/cli.py intend "check Y" --context '{"project": "weed-app"}'
    python memory/cli.py intentions             # List pending intentions
    python memory/cli.py check-intentions       # Check for triggered intentions
    python memory/cli.py complete <id>          # Complete an intention

Maintenance:
    python memory/cli.py migrate                # Migrate from v1 (JSON) to v2 (SQLite)
    python memory/cli.py health                 # Check system health
    python memory/cli.py vacuum                 # Compact database
"""

import argparse
import json
import sys

from memory.core.config import check_ollama
from memory.v2 import Memory


def cmd_add(args):
    """Add a new memory."""
    memory = Memory()

    metadata = {}
    if args.source:
        metadata["source"] = args.source
    if args.building:
        metadata["building"] = args.building

    context = None
    if args.context:
        try:
            context = json.loads(args.context)
        except json.JSONDecodeError:
            print(f"Error: Invalid JSON for context: {args.context}")
            sys.exit(1)

    mem_id = memory.add(args.content, metadata=metadata, context=context)
    print(f"Added memory: {mem_id}")


def cmd_search(args):
    """Search memories."""
    memory = Memory()

    context = None
    if args.context:
        try:
            context = json.loads(args.context)
        except json.JSONDecodeError:
            print(f"Error: Invalid JSON for context: {args.context}")
            sys.exit(1)

    results = memory.search(
        args.query,
        limit=args.limit,
        mode=args.mode,
        context=context,
        include_dormant=args.include_dormant,
    )

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        if not results:
            print(f"No results for: {args.query}")
            return

        print(f"Found {len(results)} results for '{args.query}':\n")
        for i, entry in enumerate(results, 1):
            score = entry.get("score", 0)
            r = entry.get("retrievability", 1.0)
            state = entry.get("state", "active")
            boost = entry.get("context_boost", 0)

            status = f"[{state}]"
            if r < 0.5:
                status = f"[{state}, r={r:.2f}]"

            print(f"{i}. [{entry.get('id', '?')}] (score: {score:.3f}) {status}")
            print(f"   {entry['content'][:80]}...")
            if boost > 0:
                print(f"   Context boost: +{boost:.2f}")
            if entry.get("metadata"):
                meta = ", ".join(
                    f"{k}={v}" for k, v in entry["metadata"].items() if not k.startswith("_")
                )
                if meta:
                    print(f"   Meta: {meta}")
            print()


def cmd_recent(args):
    """Show recent memories."""
    memory = Memory()
    recent = memory.recent(limit=args.limit)

    if args.json:
        print(json.dumps(recent, indent=2))
    else:
        if not recent:
            print("No memories found.")
            return

        for i, entry in enumerate(recent, 1):
            state = entry.get("state", "active")
            print(f"{i}. [{entry.get('id', '?')}] [{state}] {entry['content'][:60]}...")
            if entry.get("metadata"):
                meta = ", ".join(
                    f"{k}={v}" for k, v in entry["metadata"].items() if not k.startswith("_")
                )
                if meta:
                    print(f"   Meta: {meta}")


def cmd_stats(args):
    """Show memory statistics."""
    memory = Memory()
    stats = memory.stats()

    if args.json:
        print(json.dumps(stats, indent=2))
    else:
        print("Memory v2 Statistics")
        print("=" * 50)
        print(f"  Total memories:     {stats['total_memories']}")
        print(f"  Database size:      {stats['db_size_mb']} MB")
        print(f"  Embeddings:         {stats['embeddings_count']}")
        print()
        print("State Distribution:")
        for state, count in stats.get("state_counts", {}).items():
            print(f"    {state}: {count}")
        print()
        print("Spaced Repetition:")
        print(f"  Due for review:     {stats['due_for_review']}")
        print(f"  Overdue:            {stats['overdue']}")
        print(f"  Avg retrievability: {stats['avg_retrievability']}")
        print(f"  Total reviews:      {stats['total_reviews']}")
        print()
        print("Prospective Memory:")
        print(f"  Pending intentions: {stats['pending_intentions']}")
        print()
        print("System Status:")
        print(f"  FTS available:      {stats['fts_available']}")
        print(f"  Ollama available:   {stats['ollama_available']}")


def cmd_due(args):
    """Show memories due for review."""
    memory = Memory()
    due = memory.get_due(limit=args.limit)

    if args.json:
        print(json.dumps(due, indent=2))
    else:
        if not due:
            print("No memories due for review.")
            return

        print(f"Memories due for review ({len(due)}):\n")
        for i, entry in enumerate(due, 1):
            r = entry.get("retrievability", 1.0)
            review_count = entry.get("review_count", 0)
            due_date = entry.get("due_date", "N/A")

            print(f"{i}. [{entry.get('id', '?')}] r={r:.2f} reviews={review_count}")
            print(f"   Due: {due_date}")
            print(f"   {entry['content'][:70]}...")
            print()


def cmd_review(args):
    """Review a memory."""
    if args.rating < 1 or args.rating > 4:
        print("Error: Rating must be 1-4 (1=Again, 2=Hard, 3=Good, 4=Easy)")
        sys.exit(1)

    memory = Memory()

    try:
        result = memory.review(args.id, args.rating)
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)

    rating_names = {1: "Again", 2: "Hard", 3: "Good", 4: "Easy"}

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Reviewed {args.id} with rating: {rating_names[args.rating]}")
        print(f"  Stability: {result['old_stability']:.2f} → {result['new_stability']:.2f}")
        print(f"  Next review: {result['next_review'][:10]} ({result['interval_days']} days)")


def cmd_forecast(args):
    """Show upcoming review forecast."""
    memory = Memory()
    forecast = memory.review_forecast(days=args.days)

    if args.json:
        print(json.dumps(forecast, indent=2))
    else:
        print(f"Review Forecast (next {args.days} days):\n")
        for date, count in forecast.items():
            bar = "█" * min(count, 30) if count > 0 else "·"
            print(f"  {date}: {bar} ({count})")


def cmd_intend(args):
    """Set an intention."""
    memory = Memory()

    context = None
    if args.context:
        try:
            context = json.loads(args.context)
        except json.JSONDecodeError:
            print(f"Error: Invalid JSON for context: {args.context}")
            sys.exit(1)

    intent_id = memory.intend(
        content=args.content,
        due=args.due,
        context=context,
        event=args.event,
    )
    print(f"Set intention: {intent_id}")

    if args.due:
        print(f"  Due: {args.due}")
    if context:
        print(f"  Context trigger: {context}")
    if args.event:
        print(f"  Event trigger: {args.event}")


def cmd_intentions(args):
    """List intentions."""
    memory = Memory()
    intentions = memory.list_intentions(status=args.status)

    if args.json:
        print(json.dumps(intentions, indent=2))
    else:
        if not intentions:
            print(f"No {args.status} intentions.")
            return

        print(f"Intentions ({args.status}):\n")
        for i, intent in enumerate(intentions, 1):
            print(f"{i}. [{intent['id'][:8]}] {intent['content'][:60]}...")
            if intent.get("due_date"):
                print(f"   Due: {intent['due_date'][:10]}")
            if intent.get("due_context"):
                print(f"   Context: {intent['due_context']}")
            if intent.get("due_event"):
                print(f"   Event: {intent['due_event']}")
            print()


def cmd_check_intentions(args):
    """Check for triggered intentions."""
    memory = Memory()

    context = None
    if args.context:
        try:
            context = json.loads(args.context)
        except json.JSONDecodeError:
            print(f"Error: Invalid JSON for context: {args.context}")
            sys.exit(1)

    triggered = memory.check_intentions(context=context, event=args.event)

    if args.json:
        print(json.dumps(triggered, indent=2))
    else:
        if not triggered:
            print("No triggered intentions.")
            return

        print(f"Triggered intentions ({len(triggered)}):\n")
        for i, intent in enumerate(triggered, 1):
            print(f"{i}. [{intent['id'][:8]}] {intent['content']}")
            if intent.get("due_date"):
                print(f"   Due: {intent['due_date'][:10]}")
            print()


def cmd_complete(args):
    """Complete an intention."""
    memory = Memory()
    success = memory.complete_intention(args.id)

    if success:
        print(f"Completed intention: {args.id}")
    else:
        print(f"Intention not found or already completed: {args.id}")
        sys.exit(1)


def cmd_migrate(args):
    """Run migration from v1 to v2."""
    from memory.migration import run_migration

    run_migration(
        dry_run=args.dry_run,
        verbose=args.verbose,
        skip_embeddings=args.skip_embeddings,
    )


def cmd_health(args):
    """Check system health."""
    memory = Memory()
    health = memory.health()

    if args.json:
        print(json.dumps(health, indent=2, default=str))
    else:
        status = health["status"].upper()
        print(f"Memory v2 Health: {status}")
        print("=" * 50)

        if health["issues"]:
            print("\nIssues:")
            for issue in health["issues"]:
                print(f"  ⚠ {issue}")

        # Check Ollama
        ollama_ok, ollama_msg = check_ollama()
        print(f"\nOllama: {'✓' if ollama_ok else '✗'} {ollama_msg}")

        storage = health.get("storage", {})
        print("\nStorage:")
        print(f"  Database: {storage.get('db_path', 'N/A')}")
        print(f"  Size: {storage.get('db_size_mb', 0)} MB")
        print(f"  FTS Index: {'✓' if storage.get('fts_index_ok') else '✗'}")

        search = health.get("search", {})
        print("\nSearch:")
        print(f"  FTS: {'✓' if search.get('fts_available') else '✗'}")
        print(f"  Embeddings: {search.get('embeddings_count', 0)}")


def cmd_vacuum(args):
    """Compact the database."""
    memory = Memory()
    print("Compacting database...")
    memory.vacuum()
    print("Done.")


def cmd_clear(args):
    """Clear all memories."""
    if not args.force:
        confirm = input("Are you sure you want to clear all memories? [y/N] ")
        if confirm.lower() != "y":
            print("Cancelled.")
            return

    memory = Memory()
    memory.clear()
    print("All memories cleared.")


def main():
    parser = argparse.ArgumentParser(
        description="Memory Building CLI v2",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command")

    # -------------------------------------------------------------------------
    # Core commands
    # -------------------------------------------------------------------------

    # add
    add_parser = subparsers.add_parser("add", help="Add a memory")
    add_parser.add_argument("content", help="Memory content")
    add_parser.add_argument("--source", "-s", help="Source (e.g., factory, immigration)")
    add_parser.add_argument("--building", "-b", help="Building name")
    add_parser.add_argument("--context", "-c", help="Context JSON for retrieval matching")
    add_parser.set_defaults(func=cmd_add)

    # search
    search_parser = subparsers.add_parser("search", help="Search memories")
    search_parser.add_argument("query", help="Search query")
    search_parser.add_argument("--limit", "-n", type=int, default=5, help="Max results")
    search_parser.add_argument(
        "--mode", "-m", choices=["keyword", "semantic", "hybrid"], default="hybrid"
    )
    search_parser.add_argument("--context", "-c", help="Context JSON for matching")
    search_parser.add_argument(
        "--include-dormant", action="store_true", help="Include dormant memories"
    )
    search_parser.add_argument("--json", action="store_true", help="Output as JSON")
    search_parser.set_defaults(func=cmd_search)

    # recent
    recent_parser = subparsers.add_parser("recent", help="Show recent memories")
    recent_parser.add_argument("--limit", "-n", type=int, default=5, help="Number of entries")
    recent_parser.add_argument("--json", action="store_true", help="Output as JSON")
    recent_parser.set_defaults(func=cmd_recent)

    # stats
    stats_parser = subparsers.add_parser("stats", help="Show statistics")
    stats_parser.add_argument("--json", action="store_true", help="Output as JSON")
    stats_parser.set_defaults(func=cmd_stats)

    # -------------------------------------------------------------------------
    # Review commands (FSRS-6)
    # -------------------------------------------------------------------------

    # due
    due_parser = subparsers.add_parser("due", help="Show memories due for review")
    due_parser.add_argument("--limit", "-n", type=int, default=10, help="Max results")
    due_parser.add_argument("--json", action="store_true", help="Output as JSON")
    due_parser.set_defaults(func=cmd_due)

    # review
    review_parser = subparsers.add_parser("review", help="Review a memory")
    review_parser.add_argument("id", help="Memory ID")
    review_parser.add_argument(
        "--rating", "-r", type=int, required=True, help="Rating (1=Again, 2=Hard, 3=Good, 4=Easy)"
    )
    review_parser.add_argument("--json", action="store_true", help="Output as JSON")
    review_parser.set_defaults(func=cmd_review)

    # forecast
    forecast_parser = subparsers.add_parser("forecast", help="Show review forecast")
    forecast_parser.add_argument("--days", "-d", type=int, default=7, help="Days to forecast")
    forecast_parser.add_argument("--json", action="store_true", help="Output as JSON")
    forecast_parser.set_defaults(func=cmd_forecast)

    # -------------------------------------------------------------------------
    # Intention commands (Prospective Memory)
    # -------------------------------------------------------------------------

    # intend
    intend_parser = subparsers.add_parser("intend", help="Set an intention")
    intend_parser.add_argument("content", help="What to remember to do")
    intend_parser.add_argument("--due", "-d", help="Due date (e.g., 'tomorrow', '2026-01-30')")
    intend_parser.add_argument("--context", "-c", help="Context trigger as JSON")
    intend_parser.add_argument("--event", "-e", help="Event trigger (e.g., 'build_success')")
    intend_parser.set_defaults(func=cmd_intend)

    # intentions
    intentions_parser = subparsers.add_parser("intentions", help="List intentions")
    intentions_parser.add_argument(
        "--status",
        "-s",
        default="pending",
        choices=["pending", "completed", "snoozed", "cancelled"],
    )
    intentions_parser.add_argument("--json", action="store_true", help="Output as JSON")
    intentions_parser.set_defaults(func=cmd_intentions)

    # check-intentions
    check_parser = subparsers.add_parser("check-intentions", help="Check for triggered intentions")
    check_parser.add_argument("--context", "-c", help="Current context as JSON")
    check_parser.add_argument("--event", "-e", help="Event that occurred")
    check_parser.add_argument("--json", action="store_true", help="Output as JSON")
    check_parser.set_defaults(func=cmd_check_intentions)

    # complete
    complete_parser = subparsers.add_parser("complete", help="Complete an intention")
    complete_parser.add_argument("id", help="Intention ID")
    complete_parser.set_defaults(func=cmd_complete)

    # -------------------------------------------------------------------------
    # Maintenance commands
    # -------------------------------------------------------------------------

    # migrate
    migrate_parser = subparsers.add_parser("migrate", help="Migrate from v1 to v2")
    migrate_parser.add_argument("--dry-run", action="store_true", help="Preview changes")
    migrate_parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output")
    migrate_parser.add_argument(
        "--skip-embeddings", action="store_true", help="Skip embedding generation"
    )
    migrate_parser.set_defaults(func=cmd_migrate)

    # health
    health_parser = subparsers.add_parser("health", help="Check system health")
    health_parser.add_argument("--json", action="store_true", help="Output as JSON")
    health_parser.set_defaults(func=cmd_health)

    # vacuum
    vacuum_parser = subparsers.add_parser("vacuum", help="Compact database")
    vacuum_parser.set_defaults(func=cmd_vacuum)

    # clear
    clear_parser = subparsers.add_parser("clear", help="Clear all memories")
    clear_parser.add_argument("--force", "-f", action="store_true", help="Skip confirmation")
    clear_parser.set_defaults(func=cmd_clear)

    # -------------------------------------------------------------------------
    # Parse and execute
    # -------------------------------------------------------------------------

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    args.func(args)


if __name__ == "__main__":
    main()
