"""
Governor CLI - Budget management command line interface.

Usage:
    python -m controltower.governor status
    python -m controltower.governor reset [--budget AMOUNT]
    python -m controltower.governor add-budget AMOUNT
    python -m controltower.governor checkpoints
"""

import argparse
import json
import sys

from . import get_governor


def cmd_status(args):
    """Show current budget status."""
    gov = get_governor()
    status = gov.status()

    print("=" * 60)
    print("GOVERNOR STATUS")
    print("=" * 60)
    print(f"Total Budget:    ${status['total_budget']:.2f}")
    print(f"Spent:           ${status['spent']:.2f}")
    print(f"Remaining:       ${status['remaining']:.2f} ({status['remaining_percent']}%)")
    print(f"Pressure:        {status['pressure'].upper()}")
    print(f"Checkpoints:     {status['checkpoints']}")
    print()

    print("BUILDING GATES:")
    print("-" * 60)
    for building, gate in status["gates"].items():
        if gate["spent"] > 0 or gate["agents_active"] > 0:
            print(
                f"  {building:12} | {gate['state']:8} | "
                f"${gate['spent']:.2f} spent | "
                f"{gate['agents_active']} active | "
                f"{gate['quota_percent']}% quota"
            )

    if args.json:
        print()
        print("JSON:")
        print(json.dumps(status, indent=2))


def cmd_reset(args):
    """Reset Governor state."""
    gov = get_governor()
    new_budget = args.budget if args.budget else None
    gov.reset(new_budget)
    print(f"Governor reset. Budget: ${gov.budget.total_budget:.2f}")


def cmd_add_budget(args):
    """Add budget."""
    gov = get_governor()
    gov.add_budget(args.amount)
    print(f"Added ${args.amount:.2f}. New total: ${gov.budget.total_budget:.2f}")


def cmd_checkpoints(args):
    """List checkpoints."""
    gov = get_governor()
    checkpoints = gov.budget.checkpoints

    if not checkpoints:
        print("No checkpoints recorded.")
        return

    print("=" * 60)
    print("CHECKPOINTS")
    print("=" * 60)
    for cp in checkpoints:
        print(f"  {cp['id']}: {cp['phase']}")
        print(
            f"    Spent: ${cp['spent_at_checkpoint']:.2f} | "
            f"Remaining: ${cp['remaining_at_checkpoint']:.2f}"
        )
        print(f"    Created: {cp['created_at']}")
        if cp.get("description"):
            print(f"    {cp['description']}")
        print()


def main():
    parser = argparse.ArgumentParser(
        description="Governor - Budget Management CLI", prog="python -m controltower.governor"
    )
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # status
    status_parser = subparsers.add_parser("status", help="Show current status")
    status_parser.add_argument("--json", action="store_true", help="Output as JSON")
    status_parser.set_defaults(func=cmd_status)

    # reset
    reset_parser = subparsers.add_parser("reset", help="Reset Governor state")
    reset_parser.add_argument("--budget", type=float, help="New total budget")
    reset_parser.set_defaults(func=cmd_reset)

    # add-budget
    add_parser = subparsers.add_parser("add-budget", help="Add budget")
    add_parser.add_argument("amount", type=float, help="Amount to add in dollars")
    add_parser.set_defaults(func=cmd_add_budget)

    # checkpoints
    cp_parser = subparsers.add_parser("checkpoints", help="List checkpoints")
    cp_parser.set_defaults(func=cmd_checkpoints)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()
