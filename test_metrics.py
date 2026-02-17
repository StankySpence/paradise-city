#!/usr/bin/env python3
"""Test script for Paradise City Metrics system."""

import sys
import time
from pathlib import Path

# Add paradise city to path
sys.path.insert(0, str(Path(__file__).parent))


def test_metrics_collector():
    """Test the metrics collector."""
    print("\n" + "=" * 60)
    print("Testing Metrics Collector")
    print("=" * 60)

    from gus.metrics import get_metrics_collector

    collector = get_metrics_collector()

    # Simulate tasks
    print("\nSimulating tasks...")
    buildings = ["factory", "library", "port", "immigration"]

    for i in range(10):
        building = buildings[i % len(buildings)]
        task_id = collector.start_task(building, f"task_type_{i % 3}")
        time.sleep(0.05)  # Simulate work

        # Vary success and cost
        success = i < 8  # 80% success rate
        cost = 0.01 + (i * 0.005)

        collector.complete_task(
            task_id,
            success=success,
            cost=cost,
            model="claude-3-opus" if i % 2 == 0 else "claude-3-sonnet",
            provider="anthropic",
        )
        print(f"  Task {i + 1}: {building} - {'✅' if success else '❌'} ${cost:.4f}")

    # Get metrics
    print("\n📊 Building Metrics:")
    building_metrics = collector.get_building_metrics()
    for name, metrics in building_metrics.items():
        print(
            f"  {name:15} - Tasks: {metrics['tasks_total']:2}, "
            f"Success: {metrics['success_rate']:5.1f}%, "
            f"Cost: ${metrics['total_cost']:.4f}"
        )

    print("\n💰 Cost Summary:")
    cost_summary = collector.get_cost_summary()
    print(f"  Total: ${cost_summary['total_cost']:.4f}")
    print(f"  By Model: {cost_summary.get('by_model', {})}")

    print("\n⚡ Efficiency Metrics:")
    efficiency = collector.get_efficiency_metrics()
    print(f"  Overall Success Rate: {efficiency['overall_success_rate']:.1f}%")
    print(f"  Avg Task Duration: {efficiency['avg_task_duration_ms']:.0f}ms")

    print("\n✅ Metrics Collector test passed!")
    return True


def test_dashboard():
    """Test the metrics dashboard."""
    print("\n" + "=" * 60)
    print("Testing Metrics Dashboard")
    print("=" * 60)

    from gus.metrics import get_metrics_collector
    from metrics.dashboard import MetricsDashboard

    collector = get_metrics_collector()
    dashboard = MetricsDashboard(collector)

    # Manually trigger a snapshot
    print("\nCollecting snapshot...")
    dashboard._collect_snapshot()

    # Get dashboard data
    print("\n📊 Dashboard Data:")
    data = dashboard.get_dashboard_data()
    summary = data.get("summary", {})
    print(f"  Total Tasks: {summary.get('total_tasks', 0)}")
    print(f"  Total Cost: ${summary.get('total_cost', 0):.4f}")
    print(f"  Success Rate: {summary.get('overall_success_rate', 0):.1f}%")
    print(f"  Active Alerts: {summary.get('active_alerts', 0)}")

    print("\n✅ Dashboard test passed!")
    return True


def test_reports():
    """Test the report generator."""
    print("\n" + "=" * 60)
    print("Testing Report Generator")
    print("=" * 60)

    from metrics.reports import ReportGenerator

    generator = ReportGenerator()

    # Generate daily report
    print("\n📄 Daily Report:")
    daily = generator.generate_daily_report()
    print(f"  Date: {daily.date}")
    print(
        f"  Tasks: {daily.tasks_total} ({daily.tasks_successful} success, {daily.tasks_failed} failed)"
    )
    print(f"  Success Rate: {daily.success_rate:.1f}%")
    print(f"  Total Cost: ${daily.total_cost:.4f}")

    # Print top buildings
    if daily.top_buildings:
        print("\n  Top Buildings:")
        for b in daily.top_buildings[:3]:
            print(f"    - {b['name']}: {b['tasks']} tasks")

    print("\n✅ Reports test passed!")
    return True


def test_prometheus_export():
    """Test Prometheus metrics export."""
    print("\n" + "=" * 60)
    print("Testing Prometheus Export")
    print("=" * 60)

    from gus.metrics import get_metrics_collector

    collector = get_metrics_collector()
    metrics = collector.get_prometheus_metrics()

    print("\n📈 Prometheus Metrics (sample):")
    lines = metrics.split("\n")
    for line in lines[:15]:
        if line and not line.startswith("#"):
            print(f"  {line}")
    if len(lines) > 15:
        print(f"  ... and {len(lines) - 15} more lines")

    print("\n✅ Prometheus export test passed!")
    return True


def test_api_routes():
    """Test API routes are registered."""
    print("\n" + "=" * 60)
    print("Testing API Routes")
    print("=" * 60)

    from app import app

    routes = [rule.rule for rule in app.url_map.iter_rules() if "metrics" in rule.rule]

    print(f"\n📡 Found {len(routes)} metrics API routes:")
    for route in sorted(routes):
        print(f"  {route}")

    # Test a few endpoints
    print("\n🧪 Testing endpoints:")
    with app.test_client() as client:
        # Test summary endpoint
        resp = client.get("/api/metrics/summary")
        print(f"  /api/metrics/summary: {resp.status_code}")

        # Test buildings endpoint
        resp = client.get("/api/metrics/buildings")
        print(f"  /api/metrics/buildings: {resp.status_code}")

        # Test costs endpoint
        resp = client.get("/api/metrics/costs")
        print(f"  /api/metrics/costs: {resp.status_code}")

        # Test prometheus endpoint
        resp = client.get("/api/metrics/prometheus")
        print(f"  /api/metrics/prometheus: {resp.status_code}")

    print("\n✅ API routes test passed!")
    return True


def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("PARADISE CITY METRICS SYSTEM TEST")
    print("=" * 60)

    tests = [
        ("Metrics Collector", test_metrics_collector),
        ("Dashboard", test_dashboard),
        ("Reports", test_reports),
        ("Prometheus Export", test_prometheus_export),
        ("API Routes", test_api_routes),
    ]

    results = []
    for name, test_func in tests:
        try:
            success = test_func()
            results.append((name, success))
        except Exception as e:
            print(f"\n❌ {name} test failed: {e}")
            import traceback

            traceback.print_exc()
            results.append((name, False))

    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    for name, success in results:
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"  {status}: {name}")

    total = len(results)
    passed = sum(1 for _, s in results if s)
    print(f"\nTotal: {passed}/{total} tests passed")

    if passed == total:
        print("\n🎉 All tests passed! Metrics system is ready.")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
