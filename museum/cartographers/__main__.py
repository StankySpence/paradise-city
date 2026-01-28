#!/usr/bin/env python3
"""
Museum Cartographer CLI - Generate building diagrams.

USAGE:
    python -m museum.cartographer generate factory     # Generate factory map
    python -m museum.cartographer generate --all       # Generate all building maps
    python -m museum.cartographer diagram factory ticket_flow  # Specific diagram
    python -m museum.cartographer list                 # List available cartographers
    python -m museum.cartographer view factory         # View existing diagram
    python -m museum.cartographer status               # Show status
"""

import argparse
import json
import sys
from pathlib import Path

from museum.cartographers import get_cartographer, list_cartographers


# Storage for generated diagrams
DIAGRAMS_DIR = Path.home() / ".autonomous" / "paradise-city" / "museum" / "diagrams"


def cmd_generate(args):
    """Generate building diagrams."""
    if args.all:
        # Generate all
        buildings = list_cartographers()
        # Skip deprecated
        buildings = [b for b in buildings if b not in ("library", "lab")]

        results = []
        for building in buildings:
            c = get_cartographer(building)
            if c:
                try:
                    diagram = c.map()
                    # Save to file
                    DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)
                    path = DIAGRAMS_DIR / f"{building}-map.txt"
                    path.write_text(diagram)
                    results.append({"building": building, "success": True, "path": str(path)})
                except Exception as e:
                    results.append({"building": building, "success": False, "error": str(e)})
            else:
                results.append({"building": building, "success": False, "error": "No cartographer"})

        if args.json:
            print(json.dumps(results, indent=2))
        else:
            success = sum(1 for r in results if r["success"])
            print(f"Generated {success}/{len(results)} diagrams")
            for r in results:
                status = "[OK]" if r["success"] else "[FAIL]"
                print(f"  {status} {r['building']}")

    elif args.building:
        c = get_cartographer(args.building)
        if c is None:
            print(f"No cartographer found for: {args.building}")
            print(f"Available: {', '.join(list_cartographers())}")
            sys.exit(1)

        diagram = c.map()

        if args.output:
            Path(args.output).write_text(diagram)
            print(f"Saved to: {args.output}")
        elif args.save:
            DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)
            path = DIAGRAMS_DIR / f"{args.building}-map.txt"
            path.write_text(diagram)
            print(f"Saved to: {path}")
        else:
            print(diagram)
    else:
        print("Error: Specify a building name or use --all")
        sys.exit(1)


def cmd_diagram(args):
    """Generate specific diagram type."""
    c = get_cartographer(args.building)
    if c is None:
        print(f"No cartographer found for: {args.building}")
        sys.exit(1)

    try:
        diagram = c.diagram(args.diagram_type)
        if args.output:
            Path(args.output).write_text(diagram)
            print(f"Saved to: {args.output}")
        else:
            print(diagram)
    except NotImplementedError:
        print(f"Diagram type '{args.diagram_type}' not supported by {args.building}")
        sys.exit(1)


def cmd_list(args):
    """List available cartographers."""
    buildings = list_cartographers()
    if args.json:
        print(json.dumps(buildings, indent=2))
    else:
        print("Available Cartographers:")
        for b in sorted(buildings):
            print(f"  - {b}")


def cmd_view(args):
    """View existing diagram."""
    path = DIAGRAMS_DIR / f"{args.building}-map.txt"
    if path.exists():
        print(path.read_text())
    else:
        print(f"No diagram found for: {args.building}")
        print(f"Generate with: python -m museum.cartographer generate {args.building}")
        sys.exit(1)


def cmd_status(args):
    """Show cartography status."""
    DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)

    diagrams = list(DIAGRAMS_DIR.glob("*-map.txt"))
    available = list_cartographers()

    status = {
        "diagrams_dir": str(DIAGRAMS_DIR),
        "total_diagrams": len(diagrams),
        "available_cartographers": len(available),
        "generated": [d.stem.replace("-map", "") for d in diagrams],
    }

    if args.json:
        print(json.dumps(status, indent=2))
    else:
        print(f"Diagrams Directory: {status['diagrams_dir']}")
        print(f"Generated Diagrams: {status['total_diagrams']}")
        print(f"Available Cartographers: {status['available_cartographers']}")
        if status["generated"]:
            print(f"Generated: {', '.join(status['generated'])}")


def main():
    parser = argparse.ArgumentParser(
        prog="python -m museum.cartographer",
        description="Museum Cartographer - Generate building diagrams",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m museum.cartographer generate factory     # Show factory map
  python -m museum.cartographer generate factory --save  # Save to file
  python -m museum.cartographer generate --all       # Generate all maps
  python -m museum.cartographer diagram factory ticket_flow
  python -m museum.cartographer list
  python -m museum.cartographer view factory
  python -m museum.cartographer status
        """,
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # generate command
    gen_parser = subparsers.add_parser("generate", help="Generate building diagrams")
    gen_parser.add_argument("building", nargs="?", help="Building name")
    gen_parser.add_argument("--all", action="store_true", help="Generate all diagrams")
    gen_parser.add_argument("--save", action="store_true", help="Save to standard location")
    gen_parser.add_argument("--output", "-o", help="Output file path")
    gen_parser.add_argument("--json", action="store_true", help="JSON output (with --all)")
    gen_parser.set_defaults(func=cmd_generate)

    # diagram command
    diag_parser = subparsers.add_parser("diagram", help="Generate specific diagram type")
    diag_parser.add_argument("building", help="Building name")
    diag_parser.add_argument("diagram_type", help="Diagram type")
    diag_parser.add_argument("--output", "-o", help="Output file path")
    diag_parser.set_defaults(func=cmd_diagram)

    # list command
    list_parser = subparsers.add_parser("list", help="List available cartographers")
    list_parser.add_argument("--json", action="store_true", help="JSON output")
    list_parser.set_defaults(func=cmd_list)

    # view command
    view_parser = subparsers.add_parser("view", help="View existing diagram")
    view_parser.add_argument("building", help="Building name")
    view_parser.set_defaults(func=cmd_view)

    # status command
    status_parser = subparsers.add_parser("status", help="Show cartography status")
    status_parser.add_argument("--json", action="store_true", help="JSON output")
    status_parser.set_defaults(func=cmd_status)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
