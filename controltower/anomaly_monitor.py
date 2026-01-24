#!/usr/bin/env python3
"""
Control Tower Anomaly Monitor

Continuous monitoring for anomalies in Control Tower metrics.
Uses statistical analysis to detect unusual patterns and behaviors.
"""

import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from controltower.monitoring import get_monitor


# Metrics to monitor for anomalies
MONITORED_METRICS = [
    "plan_iteration_count",
    "plan_generation_time_ms",
    "routing_time_ms",
    "kitchen_execution_time_minutes",
    "escalation_rate",
    "directive_success_rate",
]


def check_all_metrics():
    """Check all monitored metrics for anomalies."""
    monitor = get_monitor()
    anomalies_found = []
    
    for metric_name in MONITORED_METRICS:
        recent = monitor.metrics.get_recent(metric_name, limit=200)
        
        if len(recent) < 10:
            continue  # Not enough data
        
        latest = recent[-1]
        historical = [m.value for m in recent[:-1]]
        
        anomaly = monitor.anomalies.detect(latest, historical)
        if anomaly:
            anomalies_found.append(anomaly)
            print(f"🔍 Anomaly detected in {metric_name}:")
            print(f"   Time: {anomaly.timestamp}")
            print(f"   Observed: {anomaly.observed_value:.2f}")
            print(f"   Expected: {anomaly.expected_range[0]:.2f} - {anomaly.expected_range[1]:.2f}")
            print(f"   Deviation: {anomaly.deviation_sigma:.2f}σ")
            print()
    
    return anomalies_found


def analyze_anomaly_patterns():
    """Analyze patterns in detected anomalies."""
    monitor = get_monitor()
    anomalies = monitor.anomalies.get_recent_anomalies(limit=100)
    
    if not anomalies:
        print("No anomalies to analyze")
        return
    
    # Group by metric
    by_metric = {}
    for anomaly in anomalies:
        metric = anomaly.metric_name
        if metric not in by_metric:
            by_metric[metric] = []
        by_metric[metric].append(anomaly)
    
    print("📊 ANOMALY PATTERN ANALYSIS")
    print("-" * 80)
    print()
    
    for metric, metric_anomalies in sorted(by_metric.items(), key=lambda x: len(x[1]), reverse=True):
        count = len(metric_anomalies)
        avg_deviation = sum(a.deviation_sigma for a in metric_anomalies) / count
        
        print(f"{metric}:")
        print(f"  Count: {count}")
        print(f"  Avg Deviation: {avg_deviation:.2f}σ")
        print(f"  Latest: {metric_anomalies[-1].timestamp}")
        print()


def continuous_monitoring(interval_seconds: int = 60):
    """Continuously monitor for anomalies."""
    print(f"🔍 Starting continuous anomaly monitoring (interval: {interval_seconds}s)")
    print("Press Ctrl+C to stop")
    print()
    
    iteration = 0
    
    try:
        while True:
            iteration += 1
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            print(f"[{timestamp}] Checking for anomalies (iteration {iteration})...")
            
            anomalies = check_all_metrics()
            
            if anomalies:
                print(f"⚠️  Found {len(anomalies)} anomalies")
            else:
                print("✅ No anomalies detected")
            
            print()
            time.sleep(interval_seconds)
    
    except KeyboardInterrupt:
        print("\n\nMonitoring stopped")


def generate_anomaly_report(hours: int = 24):
    """Generate a report of anomalies over a time period."""
    monitor = get_monitor()
    anomalies = monitor.anomalies.get_recent_anomalies(limit=1000)
    
    # Filter by time window
    from datetime import timedelta
    cutoff = datetime.now() - timedelta(hours=hours)
    
    recent_anomalies = [
        a for a in anomalies
        if datetime.fromisoformat(a.timestamp) >= cutoff
    ]
    
    print(f"📋 ANOMALY REPORT (Last {hours} hours)")
    print("=" * 80)
    print()
    
    if not recent_anomalies:
        print("No anomalies detected in this time period")
        return
    
    print(f"Total Anomalies: {len(recent_anomalies)}")
    print()
    
    # Group by metric
    by_metric = {}
    for anomaly in recent_anomalies:
        metric = anomaly.metric_name
        if metric not in by_metric:
            by_metric[metric] = []
        by_metric[metric].append(anomaly)
    
    print("By Metric:")
    print("-" * 80)
    for metric, metric_anomalies in sorted(by_metric.items(), key=lambda x: len(x[1]), reverse=True):
        count = len(metric_anomalies)
        avg_deviation = sum(a.deviation_sigma for a in metric_anomalies) / count
        max_deviation = max(a.deviation_sigma for a in metric_anomalies)
        
        print(f"\n{metric}:")
        print(f"  Count: {count}")
        print(f"  Avg Deviation: {avg_deviation:.2f}σ")
        print(f"  Max Deviation: {max_deviation:.2f}σ")
        
        # Show most severe anomalies
        severe = sorted(metric_anomalies, key=lambda a: a.deviation_sigma, reverse=True)[:3]
        print(f"  Most Severe:")
        for a in severe:
            timestamp = datetime.fromisoformat(a.timestamp).strftime("%H:%M:%S")
            print(f"    [{timestamp}] {a.observed_value:.2f} ({a.deviation_sigma:.2f}σ)")
    
    print()
    print("=" * 80)


# CLI
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Control Tower Anomaly Monitor")
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    # check command
    subparsers.add_parser("check", help="Check for anomalies once")
    
    # monitor command
    monitor_parser = subparsers.add_parser("monitor", help="Continuous monitoring")
    monitor_parser.add_argument("--interval", "-i", type=int, default=60,
                               help="Check interval in seconds")
    
    # analyze command
    subparsers.add_parser("analyze", help="Analyze anomaly patterns")
    
    # report command
    report_parser = subparsers.add_parser("report", help="Generate anomaly report")
    report_parser.add_argument("--hours", type=int, default=24,
                              help="Time window in hours")
    
    args = parser.parse_args()
    
    if args.command == "check":
        anomalies = check_all_metrics()
        if anomalies:
            print(f"Found {len(anomalies)} anomalies")
        else:
            print("No anomalies detected")
    
    elif args.command == "monitor":
        continuous_monitoring(interval_seconds=args.interval)
    
    elif args.command == "analyze":
        analyze_anomaly_patterns()
    
    elif args.command == "report":
        generate_anomaly_report(hours=args.hours)
