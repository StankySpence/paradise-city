#!/usr/bin/env python3
"""
Street Sweeper CLI - Health Monitoring for Paradise City.

USAGE:
    python -m streetsweeper sweep quick      # Fast health check
    python -m streetsweeper sweep standard   # Default sweep
    python -m streetsweeper sweep            # Same as standard
    python -m streetsweeper status           # Show sweeper status
    python -m streetsweeper latest           # Show latest report
"""

import argparse
import json
import sys
from datetime import datetime


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Street Sweeper - Health Monitoring for Paradise City",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s sweep quick           # Fast checks (buildings, state)
  %(prog)s sweep standard        # Full standard sweep
  %(prog)s sweep                 # Same as standard
  %(prog)s status                # Show sweeper status
  %(prog)s latest                # Show latest report
  %(prog)s latest --json         # Latest report as JSON
        """,
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # sweep command
    sweep_parser = subparsers.add_parser("sweep", help="Run a health sweep")
    sweep_parser.add_argument(
        "level",
        nargs="?",
        default="standard",
        choices=["quick", "standard", "deep", "forensic"],
        help="Sweep level (default: standard)",
    )
    sweep_parser.add_argument(
        "--json", action="store_true", help="Output as JSON"
    )

    # status command
    status_parser = subparsers.add_parser("status", help="Show sweeper status")
    status_parser.add_argument(
        "--json", action="store_true", help="Output as JSON"
    )

    # latest command
    latest_parser = subparsers.add_parser("latest", help="Show latest report")
    latest_parser.add_argument(
        "--json", action="store_true", help="Output as JSON"
    )

    args = parser.parse_args()

    from .sweeper import Sweeper, CheckStatus

    sweeper = Sweeper()

    if args.command == "sweep":
        report = sweeper.sweep(args.level)

        if args.json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            # Pretty print
            _print_header("Street Sweeper Report")
            print(f"Level: {report.level.value}")
            print(f"Started: {report.started_at.strftime('%Y-%m-%d %H:%M:%S')}")
            print()

            for check in report.checks:
                icon = _status_icon(check.status)
                print(f"  [{icon}] {check.name}: {check.message}")

            print()
            health_color = _health_color(report.overall_health)
            print(f"Overall Health: {health_color}{report.overall_health.upper()}\033[0m")

            summary = report.to_dict()["summary"]
            print(
                f"Summary: {summary['passed']} passed, "
                f"{summary['warning']} warnings, "
                f"{summary['failed']} failed"
            )

        # Exit with error code if critical
        if report.overall_health == "critical":
            sys.exit(1)

    elif args.command == "status":
        status = sweeper.status()

        if args.json:
            print(json.dumps(status, indent=2))
        else:
            _print_header("Street Sweeper Status")
            print(f"Total Reports: {status['total_reports']}")
            print(f"Latest Sweep: {status['latest_sweep'] or 'Never'}")
            print(f"Latest Health: {status['latest_health']}")
            print(f"Reports Dir: {status['reports_dir']}")

    elif args.command == "latest":
        report = sweeper.get_latest_report()

        if report is None:
            print("No sweep reports found. Run 'python -m streetsweeper sweep' first.")
            sys.exit(1)

        if args.json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            _print_header("Latest Sweep Report")
            print(f"Level: {report.level.value}")
            print(f"Run: {report.started_at.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"Health: {report.overall_health}")
            print()

            for check in report.checks:
                icon = _status_icon(check.status)
                print(f"  [{icon}] {check.name}: {check.message}")


def _print_header(text: str) -> None:
    """Print a formatted header."""
    print()
    print(f"{'=' * 50}")
    print(f"  {text}")
    print(f"{'=' * 50}")
    print()


def _status_icon(status: "CheckStatus") -> str:
    """Get icon for check status."""
    from .sweeper import CheckStatus
    icons = {
        CheckStatus.PASSED: "\033[32m✓\033[0m",   # Green check
        CheckStatus.WARNING: "\033[33m!\033[0m",  # Yellow warning
        CheckStatus.FAILED: "\033[31m✗\033[0m",   # Red X
        CheckStatus.SKIPPED: "\033[90m-\033[0m",  # Gray dash
    }
    return icons.get(status, "?")


def _health_color(health: str) -> str:
    """Get ANSI color code for health status."""
    colors = {
        "healthy": "\033[32m",   # Green
        "degraded": "\033[33m",  # Yellow
        "critical": "\033[31m",  # Red
        "unknown": "\033[90m",   # Gray
    }
    return colors.get(health, "")


if __name__ == "__main__":
    main()
