#!/usr/bin/env python3
"""
Street Sweeper CLI - Health Monitoring for Paradise City.

USAGE:
    python -m streetsweeper sweep quick      # Fast health check
    python -m streetsweeper sweep standard   # Default sweep
    python -m streetsweeper sweep            # Same as standard
    python -m streetsweeper sweep --fix      # Sweep and fix issues
    python -m streetsweeper fix              # Fix issues from last sweep
    python -m streetsweeper fix --dry-run    # Show what would be fixed
    python -m streetsweeper plan             # Show remediation plan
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
  %(prog)s sweep --fix           # Sweep and auto-fix safe issues
  %(prog)s sweep --fix --force   # Sweep and fix all issues (including destructive)
  %(prog)s fix                   # Fix issues without re-sweeping
  %(prog)s fix --dry-run         # Preview what would be fixed
  %(prog)s fix --check orphans   # Fix only orphan issues
  %(prog)s plan                  # Show remediation plan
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
    sweep_parser.add_argument(
        "--fix", action="store_true", help="Attempt to fix detected issues"
    )
    sweep_parser.add_argument(
        "--force", action="store_true", help="Force fix even destructive actions"
    )

    # fix command
    fix_parser = subparsers.add_parser("fix", help="Fix detected issues")
    fix_parser.add_argument(
        "--dry-run", action="store_true", help="Show what would be fixed without making changes"
    )
    fix_parser.add_argument(
        "--force", action="store_true", help="Proceed with destructive actions without confirmation"
    )
    fix_parser.add_argument(
        "--check", "-c", action="append", dest="checks",
        help="Only fix specific check(s): buildings, state_files, budget, orphans"
    )
    fix_parser.add_argument(
        "--json", action="store_true", help="Output as JSON"
    )

    # plan command
    plan_parser = subparsers.add_parser("plan", help="Show remediation plan")
    plan_parser.add_argument(
        "--check", "-c", action="append", dest="checks",
        help="Only show plan for specific check(s)"
    )
    plan_parser.add_argument(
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

        if args.json and not args.fix:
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

        # If --fix was specified, attempt remediation
        if args.fix and (summary['warning'] > 0 or summary['failed'] > 0):
            print()
            _print_header("Attempting Remediation")

            if args.force:
                remediation_report = sweeper.fix(force=True)
            else:
                remediation_report = sweeper.fix(force=False)

            if args.json:
                combined = {
                    "sweep": report.to_dict(),
                    "remediation": remediation_report.to_dict(),
                }
                print(json.dumps(combined, indent=2))
            else:
                _print_remediation_report(remediation_report)

        # Exit with error code if critical
        if report.overall_health == "critical":
            sys.exit(1)

    elif args.command == "fix":
        if args.dry_run:
            remediation_report = sweeper.remediate(
                check_names=args.checks,
                dry_run=True,
            )
        elif args.force:
            remediation_report = sweeper.fix(
                check_names=args.checks,
                force=True,
            )
        else:
            # Interactive confirmation for destructive actions
            def confirm_callback(description: str) -> bool:
                print(description)
                print()
                response = input("Proceed with these actions? [y/N]: ").strip().lower()
                return response in ("y", "yes")

            remediation_report = sweeper.remediate(
                check_names=args.checks,
                dry_run=False,
                confirm_callback=confirm_callback,
            )

        if args.json:
            print(json.dumps(remediation_report.to_dict(), indent=2))
        else:
            _print_header("Remediation Report" if not args.dry_run else "Remediation Plan (Dry Run)")
            _print_remediation_report(remediation_report)

    elif args.command == "plan":
        plan_report = sweeper.get_remediation_plan(check_names=args.checks)

        if args.json:
            print(json.dumps(plan_report.to_dict(), indent=2))
        else:
            _print_header("Remediation Plan")
            if not plan_report.results:
                print("No issues detected that can be remediated.")
            else:
                for result in plan_report.results:
                    plan_data = result.details.get("plan", {}) if result.details else {}
                    print(f"\n{result.check_name}:")
                    print(f"  Actions available: {plan_data.get('action_count', 0)}")
                    print(f"  Impact: {plan_data.get('estimated_impact', 'unknown')}")

                    actions = plan_data.get("actions", [])
                    for i, action in enumerate(actions[:5], 1):
                        marker = "[!]" if action.get("destructive") else "[*]"
                        print(f"    {i}. {marker} {action.get('description', 'N/A')}")

                    if len(actions) > 5:
                        print(f"    ... and {len(actions) - 5} more")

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


def _print_remediation_report(report) -> None:
    """Print a remediation report in a human-readable format."""
    from .remediation import RemediationStatus

    if report.dry_run:
        print("Mode: Dry Run (no changes made)")
    else:
        print("Mode: Live")

    print()

    if not report.results:
        print("No remediation actions were taken.")
        return

    for result in report.results:
        # Status icon
        status_icons = {
            RemediationStatus.SUCCESS: "\033[32m+\033[0m",      # Green +
            RemediationStatus.PARTIAL: "\033[33m~\033[0m",      # Yellow ~
            RemediationStatus.FAILED: "\033[31m-\033[0m",       # Red -
            RemediationStatus.SKIPPED: "\033[90m.\033[0m",      # Gray .
            RemediationStatus.NOT_APPLICABLE: "\033[90m-\033[0m",  # Gray -
        }
        icon = status_icons.get(result.status, "?")

        print(f"  [{icon}] {result.check_name}: {result.message}")

        if result.actions_attempted > 0:
            print(f"      Actions: {result.actions_succeeded}/{result.actions_attempted} succeeded")

        # Show details for dry-run plans
        if report.dry_run and result.details:
            plan = result.details.get("plan", {})
            actions = plan.get("actions", [])
            if actions:
                print("      Planned actions:")
                for i, action in enumerate(actions[:3], 1):
                    marker = "[!]" if action.get("destructive") else "[*]"
                    desc = action.get("description", "N/A")
                    if len(desc) > 60:
                        desc = desc[:57] + "..."
                    print(f"        {i}. {marker} {desc}")
                if len(actions) > 3:
                    print(f"        ... and {len(actions) - 3} more")

    print()

    # Summary
    summary = report.to_dict()["summary"]
    print(
        f"Summary: {summary['success']} success, "
        f"{summary['partial']} partial, "
        f"{summary['failed']} failed, "
        f"{summary['skipped']} skipped"
    )


if __name__ == "__main__":
    main()
