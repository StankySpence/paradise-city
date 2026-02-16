#!/usr/bin/env python3
"""
Notifications CLI - Command-line interface for Paradise Notifications.

Usage:
    python -m notifications.cli status
    python -m notifications.cli send "Test Alert" "This is a test" --severity warning
    python -m notifications.cli history --limit 50
    python -m notifications.cli prefs list-users
    python -m notifications.cli rules list
"""

import argparse
import json
import sys
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from notifications import (
    NotificationCenter,
    AlertSeverity,
    NotificationType,
    NotificationHistory,
)


def cmd_status(args):
    """Show notification system status."""
    center = NotificationCenter()
    status = center.status()
    
    print("🔔 Paradise City Notifications")
    print("=" * 40)
    print(f"Channels: {', '.join(status['channels'])}")
    print(f"Channel Health:")
    for name, healthy in status['channel_health'].items():
        status_icon = "✅" if healthy else "❌"
        print(f"  {status_icon} {name}")
    print(f"Recent History: {status['history_count']} notifications")


def cmd_send(args):
    """Send a test notification."""
    center = NotificationCenter()
    
    mentions = args.mentions.split(",") if args.mentions else None
    
    notification = center.send_alert(
        title=args.title,
        message=args.message,
        severity=AlertSeverity(args.severity),
        notification_type=NotificationType(args.type),
        building=args.building,
        mentions=mentions,
    )
    
    print(f"✅ Sent notification: {notification.id}")
    print(f"   Severity: {notification.severity.value}")
    print(f"   Type: {notification.notification_type.value}")


def cmd_history(args):
    """Show notification history."""
    center = NotificationCenter()
    
    entries = center.history.get_recent(
        limit=args.limit,
        severity=AlertSeverity(args.severity) if args.severity else None,
        building=args.building,
    )
    
    print(f"📋 Recent Notifications (showing {len(entries)})")
    print("=" * 60)
    
    for entry in entries:
        n = entry.notification
        emoji = {
            "info": "ℹ️",
            "warning": "⚠️",
            "error": "❌",
            "critical": "🚨",
            "urgent": "🔴",
        }.get(n.severity.value, "📢")
        
        print(f"{emoji} [{n.severity.value.upper()}] {n.title}")
        print(f"   {n.message[:80]}{'...' if len(n.message) > 80 else ''}")
        print(f"   ID: {n.id} | Building: {n.building or 'N/A'} | Time: {n.timestamp.strftime('%Y-%m-%d %H:%M')}")
        if entry.delivered_channels:
            print(f"   Delivered: {', '.join(entry.delivered_channels)}")
        print()


def cmd_stats(args):
    """Show notification statistics."""
    center = NotificationCenter()
    stats = center.history.get_stats(days=args.days)
    
    print(f"📊 Notification Statistics (last {args.days} days)")
    print("=" * 40)
    print(f"Total Notifications: {stats['total']}")
    print(f"Delivery Success Rate: {stats['delivery_success_rate']:.1%}")
    
    if stats['by_severity']:
        print("\nBy Severity:")
        for sev, count in sorted(stats['by_severity'].items()):
            print(f"  {sev}: {count}")
    
    if stats['by_type']:
        print("\nBy Type:")
        for typ, count in sorted(stats['by_type'].items())[:10]:
            print(f"  {typ}: {count}")
    
    if stats['by_building']:
        print("\nBy Building:")
        for bld, count in sorted(stats['by_building'].items(), key=lambda x: -x[1])[:10]:
            print(f"  {bld}: {count}")


def cmd_prefs(args):
    """Manage preferences."""
    center = NotificationCenter()
    
    if args.subcommand == "list-users":
        users = center.preferences.list_users()
        print("👥 Users")
        print("=" * 40)
        for user in users:
            status = "✅" if user.enabled else "❌"
            print(f"{status} {user.user_id} ({user.username or 'no username'})")
            print(f"   Channels: {', '.join(k for k, v in user.channels.items() if v)}")
            print(f"   Min Severity: {user.min_severity.value}")
    
    elif args.subcommand == "list-buildings":
        buildings = center.preferences.list_buildings()
        print("🏢 Buildings")
        print("=" * 40)
        for bld in buildings:
            status = "✅" if bld.enabled else "❌"
            print(f"{status} {bld.building_id}")
            print(f"   Channels: {', '.join(bld.channels)}")
            print(f"   Severities: {', '.join(bld.allowed_severities)}")


def cmd_rules(args):
    """Manage notification rules."""
    from notifications.rules import RuleEngine
    
    engine = RuleEngine()
    
    if args.subcommand == "list":
        rules = engine.list_rules()
        print("📜 Notification Rules")
        print("=" * 60)
        for rule in rules:
            status = "✅" if rule.enabled else "❌"
            print(f"{status} [{rule.priority:3d}] {rule.name} ({rule.id})")
            print(f"   {rule.description}")
            print(f"   Channels: {', '.join(rule.channels)}")
            if rule.conditions:
                print(f"   Conditions: {len(rule.conditions)}")
            print()


def main():
    parser = argparse.ArgumentParser(
        description="Paradise City Notifications CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s status                    # Show system status
  %(prog)s send "Alert" "Message"    # Send test alert
  %(prog)s history --limit 20        # Show recent history
  %(prog)s stats --days 7            # Show weekly stats
        """,
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Command to run")
    
    # Status
    status_parser = subparsers.add_parser("status", help="Show notification system status")
    status_parser.set_defaults(func=cmd_status)
    
    # Send
    send_parser = subparsers.add_parser("send", help="Send a notification")
    send_parser.add_argument("title", help="Notification title")
    send_parser.add_argument("message", help="Notification message")
    send_parser.add_argument("--severity", default="info", choices=["info", "warning", "error", "critical", "urgent"])
    send_parser.add_argument("--type", default="custom", help="Notification type")
    send_parser.add_argument("--building", help="Source building")
    send_parser.add_argument("--mentions", help="Comma-separated list of user IDs to mention")
    send_parser.set_defaults(func=cmd_send)
    
    # History
    history_parser = subparsers.add_parser("history", help="Show notification history")
    history_parser.add_argument("--limit", type=int, default=50, help="Number of entries to show")
    history_parser.add_argument("--severity", choices=["info", "warning", "error", "critical", "urgent"])
    history_parser.add_argument("--building", help="Filter by building")
    history_parser.set_defaults(func=cmd_history)
    
    # Stats
    stats_parser = subparsers.add_parser("stats", help="Show notification statistics")
    stats_parser.add_argument("--days", type=int, default=7, help="Number of days to analyze")
    stats_parser.set_defaults(func=cmd_stats)
    
    # Preferences
    prefs_parser = subparsers.add_parser("prefs", help="Manage preferences")
    prefs_sub = prefs_parser.add_subparsers(dest="subcommand")
    prefs_sub.add_parser("list-users", help="List user preferences")
    prefs_sub.add_parser("list-buildings", help="List building preferences")
    prefs_parser.set_defaults(func=cmd_prefs)
    
    # Rules
    rules_parser = subparsers.add_parser("rules", help="Manage notification rules")
    rules_sub = rules_parser.add_subparsers(dest="subcommand")
    rules_sub.add_parser("list", help="List notification rules")
    rules_parser.set_defaults(func=cmd_rules)
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    try:
        args.func(args)
        return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
