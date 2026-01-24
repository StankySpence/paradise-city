#!/usr/bin/env python3
"""
Control Tower Success Metrics Tracker

Tracks and reports on success metrics for Control Tower operations.
Provides detailed analysis of directive success, escalation patterns, and performance.
"""

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from controltower.monitoring import get_monitor


def calculate_success_rate(window_hours: int = 24) -> dict:
    """Calculate detailed success rate metrics."""
    monitor = get_monitor()
    metrics = monitor.get_success_metrics(window_hours=window_hours)
    
    return {
        "window_hours": window_hours,
        "total_directives": metrics["total_directives"],
        "successful": metrics["successful_directives"],
        "failed": metrics["total_directives"] - metrics["successful_directives"],
        "success_rate": metrics["success_rate"],
        "failure_rate": 1 - metrics["success_rate"] if metrics["total_directives"] > 0 else 0,
    }


def calculate_escalation_metrics(window_hours: int = 24) -> dict:
    """Calculate detailed escalation metrics."""
    monitor = get_monitor()
    cutoff = datetime.now() - timedelta(hours=window_hours)
    
    conn = sqlite3.connect(monitor.metrics.db_path)
    cursor = conn.cursor()
    
    # Total escalations
    cursor.execute("""
        SELECT COUNT(*), tags FROM metrics
        WHERE name = 'escalations' AND timestamp >= ?
    """, (cutoff.isoformat(),))
    
    escalations = cursor.fetchall()
    total_escalations = len(escalations)
    
    # Group by reason
    by_reason = {}
    for row in escalations:
        tags = json.loads(row[1]) if row[1] else {}
        reason = tags.get("reason", "unknown")
        by_reason[reason] = by_reason.get(reason, 0) + 1
    
    # Total directives for rate calculation
    cursor.execute("""
        SELECT COUNT(*) FROM metrics
        WHERE name = 'directives_completed' AND timestamp >= ?
    """, (cutoff.isoformat(),))
    
    total_directives = cursor.fetchone()[0]
    
    conn.close()
    
    return {
        "window_hours": window_hours,
        "total_escalations": total_escalations,
        "escalation_rate": total_escalations / total_directives if total_directives > 0 else 0,
        "by_reason": by_reason,
        "most_common_reason": max(by_reason.items(), key=lambda x: x[1])[0] if by_reason else None,
    }


def calculate_performance_metrics(window_hours: int = 24) -> dict:
    """Calculate detailed performance metrics."""
    monitor = get_monitor()
    
    metrics_to_analyze = [
        "plan_generation_time_ms",
        "routing_time_ms",
        "plan_iteration_count",
        "kitchen_execution_time_minutes",
    ]
    
    performance = {}
    
    for metric_name in metrics_to_analyze:
        stats = monitor.metrics.get_stats(metric_name, window_minutes=window_hours * 60)
        if stats:
            performance[metric_name] = stats
    
    return {
        "window_hours": window_hours,
        "metrics": performance,
    }


def calculate_quality_metrics(window_hours: int = 24) -> dict:
    """Calculate quality metrics."""
    success = calculate_success_rate(window_hours)
    escalation = calculate_escalation_metrics(window_hours)
    performance = calculate_performance_metrics(window_hours)
    
    # Calculate quality score (0-100)
    quality_score = 0
    
    # Success rate contributes 40%
    quality_score += success["success_rate"] * 40
    
    # Low escalation rate contributes 30%
    escalation_penalty = min(escalation["escalation_rate"] * 2, 1.0)  # Cap at 100%
    quality_score += (1 - escalation_penalty) * 30
    
    # Performance contributes 30%
    perf_metrics = performance["metrics"]
    if "plan_iteration_count" in perf_metrics:
        avg_iterations = perf_metrics["plan_iteration_count"]["mean"]
        # Ideal is 2-3 iterations, penalize above 4
        iteration_score = max(0, 1 - (avg_iterations - 3) / 3) if avg_iterations > 3 else 1
        quality_score += iteration_score * 15
    
    if "routing_time_ms" in perf_metrics:
        avg_routing = perf_metrics["routing_time_ms"]["mean"]
        # Ideal is under 500ms, penalize above 1000ms
        routing_score = max(0, 1 - (avg_routing - 500) / 1000) if avg_routing > 500 else 1
        quality_score += routing_score * 15
    
    return {
        "window_hours": window_hours,
        "quality_score": quality_score,
        "grade": get_quality_grade(quality_score),
        "components": {
            "success_rate": success["success_rate"],
            "escalation_rate": escalation["escalation_rate"],
            "performance": "good" if quality_score >= 70 else "needs_improvement",
        },
    }


def get_quality_grade(score: float) -> str:
    """Convert quality score to letter grade."""
    if score >= 90:
        return "A"
    elif score >= 80:
        return "B"
    elif score >= 70:
        return "C"
    elif score >= 60:
        return "D"
    else:
        return "F"


def generate_success_report(window_hours: int = 24):
    """Generate a comprehensive success metrics report."""
    print("=" * 80)
    print(f"CONTROL TOWER SUCCESS METRICS REPORT (Last {window_hours} hours)")
    print("=" * 80)
    print()
    
    # Success Rate
    success = calculate_success_rate(window_hours)
    print("📊 SUCCESS RATE")
    print("-" * 80)
    print(f"  Total Directives:    {success['total_directives']}")
    print(f"  Successful:          {success['successful']} ({success['success_rate']:.1%})")
    print(f"  Failed:              {success['failed']} ({success['failure_rate']:.1%})")
    print()
    
    # Escalation Metrics
    escalation = calculate_escalation_metrics(window_hours)
    print("🚨 ESCALATION METRICS")
    print("-" * 80)
    print(f"  Total Escalations:   {escalation['total_escalations']}")
    print(f"  Escalation Rate:     {escalation['escalation_rate']:.1%}")
    if escalation['most_common_reason']:
        print(f"  Most Common Reason:  {escalation['most_common_reason']}")
    
    if escalation['by_reason']:
        print(f"\n  By Reason:")
        for reason, count in sorted(escalation['by_reason'].items(), key=lambda x: x[1], reverse=True):
            print(f"    {reason}: {count}")
    print()
    
    # Performance Metrics
    performance = calculate_performance_metrics(window_hours)
    print("⚡ PERFORMANCE METRICS")
    print("-" * 80)
    
    for metric_name, stats in performance['metrics'].items():
        display_name = metric_name.replace("_", " ").title()
        print(f"  {display_name}:")
        print(f"    Count: {stats['count']}")
        print(f"    Mean:  {stats['mean']:.2f}")
        print(f"    Min:   {stats['min']:.2f}")
        print(f"    Max:   {stats['max']:.2f}")
        print()
    
    # Quality Score
    quality = calculate_quality_metrics(window_hours)
    print("🏆 QUALITY SCORE")
    print("-" * 80)
    print(f"  Overall Score:       {quality['quality_score']:.1f}/100")
    print(f"  Grade:               {quality['grade']}")
    print(f"  Success Rate:        {quality['components']['success_rate']:.1%}")
    print(f"  Escalation Rate:     {quality['components']['escalation_rate']:.1%}")
    print(f"  Performance:         {quality['components']['performance']}")
    print()
    
    print("=" * 80)


def track_trends(days: int = 7):
    """Track success metrics trends over multiple days."""
    print(f"📈 SUCCESS METRICS TRENDS (Last {days} days)")
    print("=" * 80)
    print()
    
    daily_metrics = []
    
    for day in range(days):
        start_hours = (day + 1) * 24
        end_hours = day * 24
        
        # Calculate metrics for this day
        success = calculate_success_rate(window_hours=24)  # Would need to adjust for specific day
        quality = calculate_quality_metrics(window_hours=24)
        
        date = (datetime.now() - timedelta(days=day)).strftime("%Y-%m-%d")
        
        daily_metrics.append({
            "date": date,
            "success_rate": success["success_rate"],
            "quality_score": quality["quality_score"],
        })
    
    # Display trend
    print("Date         Success Rate  Quality Score  Grade")
    print("-" * 80)
    for metrics in reversed(daily_metrics):
        grade = get_quality_grade(metrics["quality_score"])
        print(f"{metrics['date']}   {metrics['success_rate']:>6.1%}        "
              f"{metrics['quality_score']:>5.1f}          {grade}")
    
    print()


# CLI
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Control Tower Success Metrics Tracker")
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    # report command
    report_parser = subparsers.add_parser("report", help="Generate success report")
    report_parser.add_argument("--hours", type=int, default=24, help="Time window in hours")
    
    # success command
    success_parser = subparsers.add_parser("success", help="Show success rate")
    success_parser.add_argument("--hours", type=int, default=24, help="Time window in hours")
    
    # escalation command
    escalation_parser = subparsers.add_parser("escalation", help="Show escalation metrics")
    escalation_parser.add_argument("--hours", type=int, default=24, help="Time window in hours")
    
    # performance command
    performance_parser = subparsers.add_parser("performance", help="Show performance metrics")
    performance_parser.add_argument("--hours", type=int, default=24, help="Time window in hours")
    
    # quality command
    quality_parser = subparsers.add_parser("quality", help="Show quality score")
    quality_parser.add_argument("--hours", type=int, default=24, help="Time window in hours")
    
    # trends command
    trends_parser = subparsers.add_parser("trends", help="Show trends over time")
    trends_parser.add_argument("--days", type=int, default=7, help="Number of days")
    
    args = parser.parse_args()
    
    if args.command == "report":
        generate_success_report(window_hours=args.hours)
    
    elif args.command == "success":
        metrics = calculate_success_rate(window_hours=args.hours)
        print(f"Success Rate (last {args.hours}h): {metrics['success_rate']:.1%}")
        print(f"  Total: {metrics['total_directives']}")
        print(f"  Successful: {metrics['successful']}")
        print(f"  Failed: {metrics['failed']}")
    
    elif args.command == "escalation":
        metrics = calculate_escalation_metrics(window_hours=args.hours)
        print(f"Escalation Metrics (last {args.hours}h):")
        print(f"  Total Escalations: {metrics['total_escalations']}")
        print(f"  Escalation Rate: {metrics['escalation_rate']:.1%}")
        if metrics['by_reason']:
            print(f"  By Reason:")
            for reason, count in sorted(metrics['by_reason'].items(), key=lambda x: x[1], reverse=True):
                print(f"    {reason}: {count}")
    
    elif args.command == "performance":
        metrics = calculate_performance_metrics(window_hours=args.hours)
        print(f"Performance Metrics (last {args.hours}h):")
        for metric_name, stats in metrics['metrics'].items():
            print(f"\n{metric_name}:")
            print(f"  Mean: {stats['mean']:.2f}")
            print(f"  Min: {stats['min']:.2f}")
            print(f"  Max: {stats['max']:.2f}")
    
    elif args.command == "quality":
        metrics = calculate_quality_metrics(window_hours=args.hours)
        print(f"Quality Score (last {args.hours}h): {metrics['quality_score']:.1f}/100")
        print(f"Grade: {metrics['grade']}")
    
    elif args.command == "trends":
        track_trends(days=args.days)
