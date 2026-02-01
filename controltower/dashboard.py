#!/usr/bin/env python3
"""
Control Tower Dashboard

Real-time monitoring dashboard for Control Tower operations.
Provides visual representation of metrics, alerts, and system health.
"""

import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from controltower.monitoring import get_monitor
from controltower.projects import ProjectRegistry, ProjectStatus
from controltower.directives import DirectiveIssuer
from controltower.notion_sync import NotionSync


def format_duration(seconds: float) -> str:
    """Format duration in human-readable format."""
    if seconds < 60:
        return f"{seconds:.0f}s"
    elif seconds < 3600:
        return f"{seconds/60:.1f}m"
    else:
        return f"{seconds/3600:.1f}h"


def format_percentage(value: float) -> str:
    """Format percentage with color coding."""
    pct = value * 100
    if pct >= 90:
        return f"🟢 {pct:.1f}%"
    elif pct >= 70:
        return f"🟡 {pct:.1f}%"
    else:
        return f"🔴 {pct:.1f}%"


def format_rate(value: float) -> str:
    """Format rate with color coding."""
    pct = value * 100
    if pct <= 5:
        return f"🟢 {pct:.1f}%"
    elif pct <= 15:
        return f"🟡 {pct:.1f}%"
    else:
        return f"🔴 {pct:.1f}%"


def render_header():
    """Render dashboard header."""
    print("=" * 100)
    print(" " * 30 + "CONTROL TOWER MONITORING DASHBOARD")
    print("=" * 100)
    print(f"Last Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()


def render_success_metrics(metrics: dict):
    """Render success metrics section."""
    print("📊 SUCCESS METRICS (24h)")
    print("-" * 100)
    print(f"  Total Directives:      {metrics['total_directives']:>6}")
    print(f"  Successful:            {metrics['successful_directives']:>6}")
    print(f"  Success Rate:          {format_percentage(metrics['success_rate']):>12}")
    print(f"  Escalations:           {metrics['escalation_count']:>6}")
    print(f"  Escalation Rate:       {format_rate(metrics['escalation_rate']):>12}")
    print(f"  Avg Plan Iterations:   {metrics['avg_plan_iterations']:>6.1f}")
    print(f"  Avg Routing Time:      {metrics['avg_routing_time_ms']:>6.0f}ms")
    print()


def render_alerts(alerts: list):
    """Render recent alerts section."""
    print("🚨 RECENT ALERTS")
    print("-" * 100)
    
    if not alerts:
        print("  No recent alerts")
    else:
        severity_emoji = {
            "info": "ℹ️",
            "warning": "⚠️",
            "error": "❌",
            "critical": "🚨",
        }
        
        for alert in alerts[:10]:
            emoji = severity_emoji.get(alert["severity"], "")
            timestamp = datetime.fromisoformat(alert["timestamp"]).strftime("%H:%M:%S")
            print(f"  {emoji} [{timestamp}] {alert['message']}")
            print(f"     {alert['metric_name']} = {alert['metric_value']:.2f} "
                  f"(threshold: {alert['threshold']:.2f})")
    
    print()


def render_anomalies(anomalies: list):
    """Render recent anomalies section."""
    print("🔍 RECENT ANOMALIES")
    print("-" * 100)

    if not anomalies:
        print("  No anomalies detected")
    else:
        for anomaly in anomalies[:10]:
            timestamp = datetime.fromisoformat(anomaly["timestamp"]).strftime("%H:%M:%S")
            print(f"  [{timestamp}] {anomaly['metric_name']}")
            print(f"     Observed: {anomaly['observed_value']:.2f}")
            print(f"     Expected: {anomaly['expected_range'][0]:.2f} - {anomaly['expected_range'][1]:.2f}")
            print(f"     Deviation: {anomaly['deviation_sigma']:.2f}σ")

    print()


def render_projects():
    """Render project registry overview."""
    registry = ProjectRegistry()
    projects = registry.list()

    print("📁 PROJECT REGISTRY")
    print("-" * 100)

    if not projects:
        print("  No projects registered. Run: python -m controltower.projects scan")
        print()
        return

    # Group by status
    by_status = {}
    for p in projects:
        by_status.setdefault(p.status, []).append(p)

    # Summary line
    active = len(by_status.get(ProjectStatus.ACTIVE, []))
    paused = len(by_status.get(ProjectStatus.PAUSED, []))
    planning = len(by_status.get(ProjectStatus.PLANNING, []))

    print(f"  Total: {len(projects)} | 🟢 Active: {active} | 🟡 Paused: {paused} | 📋 Planning: {planning}")
    print()

    # Health distribution
    health_scores = [p.health_score() for p in projects]
    healthy = sum(1 for h in health_scores if h >= 80)
    moderate = sum(1 for h in health_scores if 60 <= h < 80)
    needs_work = sum(1 for h in health_scores if h < 60)

    print(f"  Health: 🟢 {healthy} healthy | 🟡 {moderate} moderate | 🔴 {needs_work} needs work")
    print()

    # Top projects by priority (P0, P1 only)
    priority_projects = [p for p in projects if p.priority in ("P0", "P1")]
    if priority_projects:
        print("  Priority Projects:")
        for p in sorted(priority_projects, key=lambda x: x.priority)[:5]:
            status_icon = "🟢" if p.status == ProjectStatus.ACTIVE else "🟡"
            health = p.health_score()
            health_bar = "█" * (health // 20) + "░" * (5 - health // 20)
            print(f"    {status_icon} [{p.priority}] {p.name:<20} {health_bar} {health}%")
        print()

    # Projects needing attention
    needs_attention = registry.needs_work()
    if needs_attention:
        print("  ⚠️  Needs Attention:")
        for p in needs_attention[:3]:
            print(f"    [{p.priority}] {p.name}: {p.notes}")
        if len(needs_attention) > 3:
            print(f"    ... and {len(needs_attention) - 3} more")
        print()

    # Per-project directive activity
    try:
        issuer = DirectiveIssuer()
        project_stats = issuer.project_stats()
        if project_stats:
            print("  📋 Recent Project Activity:")
            for pid, stats in list(project_stats.items())[:5]:
                status_icon = "🟢" if stats["success_rate"] >= 0.8 else "🟡" if stats["success_rate"] >= 0.5 else "🔴"
                print(f"    {status_icon} {pid}: {stats['completed']}/{stats['total']} complete, {stats['active']} active")
            if len(project_stats) > 5:
                print(f"    ... and {len(project_stats) - 5} more projects")
            print()
    except Exception:
        pass


def render_system_health():
    """Render system health indicators."""
    monitor = get_monitor()
    
    print("💚 SYSTEM HEALTH")
    print("-" * 100)
    
    # Check various health indicators
    metrics = monitor.get_success_metrics(window_hours=1)
    
    health_indicators = []
    
    # Success rate
    if metrics['success_rate'] >= 0.9:
        health_indicators.append(("Success Rate", "🟢 Healthy", f"{metrics['success_rate']:.1%}"))
    elif metrics['success_rate'] >= 0.7:
        health_indicators.append(("Success Rate", "🟡 Degraded", f"{metrics['success_rate']:.1%}"))
    else:
        health_indicators.append(("Success Rate", "🔴 Critical", f"{metrics['success_rate']:.1%}"))
    
    # Escalation rate
    if metrics['escalation_rate'] <= 0.1:
        health_indicators.append(("Escalation Rate", "🟢 Healthy", f"{metrics['escalation_rate']:.1%}"))
    elif metrics['escalation_rate'] <= 0.25:
        health_indicators.append(("Escalation Rate", "🟡 Elevated", f"{metrics['escalation_rate']:.1%}"))
    else:
        health_indicators.append(("Escalation Rate", "🔴 Critical", f"{metrics['escalation_rate']:.1%}"))
    
    # Plan iterations
    if metrics['avg_plan_iterations'] <= 3:
        health_indicators.append(("Plan Efficiency", "🟢 Optimal", f"{metrics['avg_plan_iterations']:.1f} iter"))
    elif metrics['avg_plan_iterations'] <= 4:
        health_indicators.append(("Plan Efficiency", "🟡 Acceptable", f"{metrics['avg_plan_iterations']:.1f} iter"))
    else:
        health_indicators.append(("Plan Efficiency", "🔴 Poor", f"{metrics['avg_plan_iterations']:.1f} iter"))
    
    # Routing performance
    if metrics['avg_routing_time_ms'] <= 500:
        health_indicators.append(("Routing Speed", "🟢 Fast", f"{metrics['avg_routing_time_ms']:.0f}ms"))
    elif metrics['avg_routing_time_ms'] <= 1000:
        health_indicators.append(("Routing Speed", "🟡 Acceptable", f"{metrics['avg_routing_time_ms']:.0f}ms"))
    else:
        health_indicators.append(("Routing Speed", "🔴 Slow", f"{metrics['avg_routing_time_ms']:.0f}ms"))
    
    for name, status, value in health_indicators:
        print(f"  {name:.<30} {status:.<20} {value:>10}")
    
    print()


def render_notion_sync():
    """Render Notion sync status."""
    print("📝 NOTION SYNC")
    print("-" * 100)

    try:
        sync = NotionSync()
        status = sync.status()
        print(f"  Last sync: {status['last_sync']}")
        print(f"  Synced projects: {status['synced_projects']}")
        print(f"  Synced directives: {status['synced_directives']}")
    except Exception as e:
        print(f"  Sync status unavailable: {e}")

    print()


def render_dashboard(refresh_interval: Optional[int] = None):
    """Render the complete dashboard."""
    monitor = get_monitor()
    
    while True:
        # Clear screen (works on Unix-like systems)
        print("\033[2J\033[H", end="")
        
        # Get dashboard data
        data = monitor.get_dashboard_data()
        
        # Render sections
        render_header()
        render_projects()
        render_success_metrics(data["success_metrics"])
        render_system_health()
        render_alerts(data["recent_alerts"])
        render_anomalies(data["recent_anomalies"])
        render_notion_sync()

        print("=" * 100)
        
        if refresh_interval is None:
            break
        
        print(f"Refreshing in {refresh_interval}s... (Ctrl+C to exit)")
        time.sleep(refresh_interval)


def render_compact_dashboard():
    """Render a compact one-line dashboard."""
    monitor = get_monitor()
    metrics = monitor.get_success_metrics(window_hours=1)

    # Get project count
    try:
        registry = ProjectRegistry()
        projects = registry.list()
        project_count = len(projects)
        active_count = len([p for p in projects if p.status == ProjectStatus.ACTIVE])
    except Exception:
        project_count = 0
        active_count = 0

    success_icon = "🟢" if metrics['success_rate'] >= 0.9 else "🟡" if metrics['success_rate'] >= 0.7 else "🔴"
    escalation_icon = "🟢" if metrics['escalation_rate'] <= 0.1 else "🟡" if metrics['escalation_rate'] <= 0.25 else "🔴"

    print(f"Control Tower: {success_icon} Success {metrics['success_rate']:.0%} | "
          f"{escalation_icon} Escalations {metrics['escalation_rate']:.0%} | "
          f"Directives {metrics['total_directives']} | "
          f"Projects {active_count}/{project_count} | "
          f"Routing {metrics['avg_routing_time_ms']:.0f}ms")


# CLI
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Control Tower Dashboard")
    parser.add_argument("--refresh", "-r", type=int, help="Auto-refresh interval (seconds)")
    parser.add_argument("--compact", "-c", action="store_true", help="Compact one-line view")
    
    args = parser.parse_args()
    
    try:
        if args.compact:
            render_compact_dashboard()
        else:
            render_dashboard(refresh_interval=args.refresh)
    except KeyboardInterrupt:
        print("\n\nDashboard stopped")
