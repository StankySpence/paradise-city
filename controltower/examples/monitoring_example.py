#!/usr/bin/env python3
"""
Example: Using Control Tower Monitoring System

This example demonstrates how to integrate monitoring into Control Tower operations.
"""

import time
from controltower.monitoring import get_monitor
from controltower.monitoring_integration import initialize_monitoring


def example_directive_flow():
    """Example of monitoring a complete directive flow."""
    print("=" * 80)
    print("EXAMPLE: Monitoring a Directive Flow")
    print("=" * 80)
    print()
    
    # Initialize monitoring
    initialize_monitoring()
    monitor = get_monitor()
    
    # Simulate directive issuance
    directive_id = "DIR-EXAMPLE-001"
    print(f"1. Issuing directive {directive_id}...")
    monitor.record_directive_issued(directive_id)
    
    # Simulate plan creation
    plan_id = "PLAN-EXAMPLE-001"
    print(f"2. Creating execution plan {plan_id}...")
    
    # Simulate planning iterations
    start = time.perf_counter()
    time.sleep(0.1)  # Simulate work
    duration_ms = (time.perf_counter() - start) * 1000
    
    iterations = 3
    monitor.record_plan_created(plan_id, iterations=iterations)
    monitor.record_plan_generation_time(plan_id, duration_ms)
    print(f"   Plan created in {duration_ms:.0f}ms with {iterations} iterations")
    
    # Simulate routing decision
    work_id = "WORK-EXAMPLE-001"
    print(f"3. Routing work {work_id}...")
    
    start = time.perf_counter()
    time.sleep(0.05)  # Simulate work
    duration_ms = (time.perf_counter() - start) * 1000
    
    building = "kitchen"
    monitor.record_routing_decision(work_id, building, duration_ms)
    print(f"   Routed to {building} in {duration_ms:.0f}ms")
    
    # Simulate kitchen execution
    ticket_id = "TICKET-EXAMPLE-001"
    print(f"4. Kitchen executing {ticket_id}...")
    
    execution_time = 2.5  # minutes
    monitor.record_kitchen_execution_time(ticket_id, execution_time)
    print(f"   Execution completed in {execution_time} minutes")
    
    # Simulate directive completion
    print(f"5. Completing directive {directive_id}...")
    monitor.record_directive_completed(directive_id, success=True)
    print(f"   Directive completed successfully")
    
    print()
    print("=" * 80)
    print("METRICS SUMMARY")
    print("=" * 80)
    
    # Show success metrics
    metrics = monitor.get_success_metrics(window_hours=1)
    print(f"Success Rate: {metrics['success_rate']:.1%}")
    print(f"Total Directives: {metrics['total_directives']}")
    print(f"Avg Plan Iterations: {metrics['avg_plan_iterations']:.1f}")
    print(f"Avg Routing Time: {metrics['avg_routing_time_ms']:.0f}ms")
    print()


def example_escalation_monitoring():
    """Example of monitoring escalations."""
    print("=" * 80)
    print("EXAMPLE: Monitoring Escalations")
    print("=" * 80)
    print()
    
    monitor = get_monitor()
    
    # Simulate escalations
    escalation_scenarios = [
        ("TICKET-001", "time_exceeded"),
        ("TICKET-002", "cost_exceeded"),
        ("TICKET-003", "quality_failed"),
    ]
    
    for ticket_id, reason in escalation_scenarios:
        print(f"Escalation: {ticket_id} - {reason}")
        monitor.record_escalation(ticket_id, reason)
    
    print()
    print("Escalations recorded. Check with:")
    print("  python -m controltower.success_tracker escalation --hours 1")
    print()


def example_alert_handling():
    """Example of custom alert handling."""
    print("=" * 80)
    print("EXAMPLE: Custom Alert Handling")
    print("=" * 80)
    print()
    
    monitor = get_monitor()
    
    # Register custom alert handler
    def custom_handler(alert):
        print(f"🚨 CUSTOM HANDLER: {alert.severity.value.upper()} - {alert.message}")
    
    monitor.alerts.register_callback(custom_handler)
    
    # Simulate slow operations that trigger alerts
    print("Simulating slow operations...")
    
    # Slow routing (should trigger warning at 1000ms)
    monitor.record_routing_decision("WORK-SLOW-001", "kitchen", 1500.0)
    
    # Excessive plan iterations (should trigger warning at 4)
    monitor.record_plan_created("PLAN-SLOW-001", iterations=5)
    
    print()


def example_anomaly_detection():
    """Example of anomaly detection."""
    print("=" * 80)
    print("EXAMPLE: Anomaly Detection")
    print("=" * 80)
    print()
    
    monitor = get_monitor()
    
    # Create baseline data (normal routing times around 200ms)
    print("Creating baseline data...")
    for i in range(20):
        monitor.record_routing_decision(f"WORK-{i}", "kitchen", 200.0 + i * 5)
    
    # Record an anomalous value
    print("Recording anomalous value...")
    monitor.record_routing_decision("WORK-ANOMALY", "kitchen", 5000.0)
    
    # Check for anomalies
    print("Checking for anomalies...")
    monitor.check_for_anomalies("routing_time_ms")
    
    print()


def example_dashboard_data():
    """Example of getting dashboard data."""
    print("=" * 80)
    print("EXAMPLE: Dashboard Data")
    print("=" * 80)
    print()
    
    monitor = get_monitor()
    
    # Get dashboard data
    dashboard = monitor.get_dashboard_data()
    
    print("Dashboard Data:")
    print(f"  Success Metrics: {len(dashboard['success_metrics'])} fields")
    print(f"  Recent Alerts: {len(dashboard['recent_alerts'])}")
    print(f"  Recent Anomalies: {len(dashboard['recent_anomalies'])}")
    print(f"  Timestamp: {dashboard['timestamp']}")
    print()
    
    # Show success metrics
    metrics = dashboard['success_metrics']
    print("Success Metrics:")
    for key, value in metrics.items():
        if isinstance(value, float):
            print(f"  {key}: {value:.2f}")
        else:
            print(f"  {key}: {value}")
    
    print()


if __name__ == "__main__":
    import sys
    
    examples = {
        "directive": example_directive_flow,
        "escalation": example_escalation_monitoring,
        "alert": example_alert_handling,
        "anomaly": example_anomaly_detection,
        "dashboard": example_dashboard_data,
    }
    
    if len(sys.argv) > 1 and sys.argv[1] in examples:
        examples[sys.argv[1]]()
    else:
        print("Available examples:")
        for name in examples.keys():
            print(f"  python monitoring_example.py {name}")
        print()
        print("Running all examples...")
        print()
        
        for name, func in examples.items():
            func()
            print()
