#!/usr/bin/env python3
"""
Paradise City Project Health CLI

Command-line interface for checking project health.
"""

import sys
import argparse
import json
from datetime import datetime
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from health_dashboard import (
    ProjectHealthMonitor, 
    HealthStatus, 
    format_status,
    print_health_table
)


def check_command(args):
    """Check health of projects"""
    monitor = ProjectHealthMonitor()
    
    if args.project and args.project != "all":
        # Check single project
        projects = dict(monitor.projects)
        if args.project not in projects:
            print(f"❌ Unknown project: {args.project}")
            print(f"Available projects: {', '.join(projects.keys())}")
            return 1
        
        result = monitor.check_project(args.project, projects[args.project])
        print(f"\n🔍 Health Check: {result.name}")
        print("-" * 50)
        print(f"Status:        {format_status(result.status)}")
        print(f"Health Score:  {result.health_score}%")
        print(f"Path:          {result.path}")
        print(f"Git Branch:    {result.git_branch or 'N/A'}")
        print(f"Git Clean:     {'Yes' if result.git_clean else 'No'}")
        print(f"Uncommitted:   {result.uncommitted_changes} changes")
        print(f"Untracked:     {result.untracked_files} files")
        print(f"Has Tests:     {'Yes' if result.has_tests else 'No'}")
        print(f"Test Status:   {result.test_status or 'N/A'}")
        print(f"Last Commit:   {result.last_commit_date or 'N/A'}")
        if result.days_since_commit is not None:
            print(f"Days Ago:      {result.days_since_commit}")
        print(f"Open Issues:   {result.open_issues or 'N/A'}")
        
        if result.alerts:
            print("\n⚠️  Alerts:")
            for alert in result.alerts:
                print(f"   • {alert}")
        
        return 0 if result.status == HealthStatus.HEALTHY else 1
    
    else:
        # Check all projects
        results = monitor.check_all()
        summary = monitor.get_summary()
        
        print_health_table(results, summary)
        
        # Save snapshot if requested
        if args.save:
            snapshot_path = monitor.save_snapshot()
            print(f"💾 Snapshot saved: {snapshot_path}")
        
        # Show unhealthy projects
        unhealthy = monitor.get_unhealthy_projects()
        if unhealthy:
            print(f"\n🔴 {len(unhealthy)} project(s) need attention:")
            for proj in unhealthy:
                print(f"   • {proj.name}: {', '.join(proj.alerts)}")
            return 1
        else:
            print("\n✅ All projects are healthy!")
            return 0


def trend_command(args):
    """Show health trends over time"""
    monitor = ProjectHealthMonitor()
    trend = monitor.load_trend(days=args.days)
    
    if not trend:
        print(f"\n📊 No trend data available for the last {args.days} days.")
        print("   Run 'python health.py --all --save' to generate snapshots.")
        return 0
    
    print(f"\n📈 Health Trend (Last {args.days} days)")
    print("-" * 60)
    print(f"{'Date':<20} {'Avg Health':<15} {'Healthy':<10} {'Critical':<10}")
    print("-" * 60)
    
    for point in trend:
        date = point['timestamp'][:10]
        avg = f"{point['average_health']}%"
        healthy = str(point['healthy_count'])
        critical = str(point['critical_count'])
        print(f"{date:<20} {avg:<15} {healthy:<10} {critical:<10}")
    
    # Show trend direction
    if len(trend) >= 2:
        first = trend[0]['average_health']
        last = trend[-1]['average_health']
        change = last - first
        
        if change > 5:
            direction = "📈 Improving"
        elif change < -5:
            direction = "📉 Declining"
        else:
            direction = "➡️  Stable"
        
        print("-" * 60)
        print(f"\nTrend: {direction} ({change:+.1f}% change)")
    
    return 0


def alert_command(args):
    """Check for alerts and optionally send notifications"""
    monitor = ProjectHealthMonitor()
    results = monitor.check_all()
    unhealthy = monitor.get_unhealthy_projects()
    
    if unhealthy:
        print(f"\n🔴 ALERT: {len(unhealthy)} project(s) need attention!")
        for proj in unhealthy:
            print(f"\n   ⚠️  {proj.name} ({proj.status.value.upper()})")
            for alert in proj.alerts:
                print(f"      • {alert}")
        
        if args.json:
            print(json.dumps({
                "alert": True,
                "count": len(unhealthy),
                "projects": [p.to_dict() for p in unhealthy]
            }, indent=2))
        
        return 1
    else:
        print("\n✅ All projects are healthy. No alerts.")
        
        if args.json:
            print(json.dumps({"alert": False, "count": 0}, indent=2))
        
        return 0


def export_command(args):
    """Export health data to JSON"""
    monitor = ProjectHealthMonitor()
    results = monitor.check_all()
    summary = monitor.get_summary()
    
    data = {
        "timestamp": datetime.now().isoformat(),
        "summary": summary,
        "projects": [r.to_dict() for r in results]
    }
    
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(data, f, indent=2)
        print(f"✅ Exported to {args.output}")
    else:
        print(json.dumps(data, indent=2))
    
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Paradise City Project Health Dashboard CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python health.py --all                 Check all projects
  python health.py --all --save          Check all and save snapshot
  python health.py -p straincellar       Check specific project
  python health.py trend                 Show health trends
  python health.py alert                 Check for alerts
  python health.py export -o health.json Export to JSON
        """
    )
    
    parser.add_argument(
        "--all", "-a",
        action="store_true",
        help="Check all projects (default behavior)"
    )
    parser.add_argument(
        "--project", "-p",
        metavar="NAME",
        help="Check specific project (use 'all' for all projects)"
    )
    parser.add_argument(
        "--save", "-s",
        action="store_true",
        help="Save snapshot to logs directory"
    )
    parser.add_argument(
        "--json", "-j",
        action="store_true",
        help="Output as JSON"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # Trend command
    trend_parser = subparsers.add_parser("trend", help="Show health trends")
    trend_parser.add_argument(
        "--days", "-d",
        type=int,
        default=7,
        help="Number of days to show (default: 7)"
    )
    
    # Alert command
    alert_parser = subparsers.add_parser("alert", help="Check for alerts")
    alert_parser.add_argument(
        "--json", "-j",
        action="store_true",
        help="Output as JSON"
    )
    
    # Export command
    export_parser = subparsers.add_parser("export", help="Export health data")
    export_parser.add_argument(
        "--output", "-o",
        metavar="FILE",
        help="Output file (default: stdout)"
    )
    
    args = parser.parse_args()
    
    # Default to check all if no command specified
    if args.command is None:
        return check_command(args)
    elif args.command == "trend":
        return trend_command(args)
    elif args.command == "alert":
        return alert_command(args)
    elif args.command == "export":
        return export_command(args)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
