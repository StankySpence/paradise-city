#!/bin/bash
# Paradise City Metrics - Startup Script
# Starts the metrics dashboard and Prometheus exporter

echo "🏙️  Paradise City Metrics System"
echo "================================"

# Check Python
echo "Checking Python environment..."
python3 --version || { echo "❌ Python 3 not found"; exit 1; }

# Change to project directory
cd "$(dirname "$0")" || exit 1

# Check if metrics modules are available
echo "Checking metrics modules..."
python3 -c "from gus.metrics import get_metrics_collector; print('✅ Metrics collector available')" || { echo "❌ Metrics module not available"; exit 1; }

# Start the dashboard with Prometheus exporter
echo ""
echo "Starting Metrics Dashboard..."
python3 -c "
from metrics.dashboard import create_dashboard
from metrics.reports import ReportGenerator

# Create and start dashboard
dashboard = create_dashboard(enable_prometheus=True, prometheus_port=9090)
dashboard.start(update_interval=60)

# Print status
print('\\n📊 Dashboard Status')
print('=' * 40)
data = dashboard.get_dashboard_data()
summary = data.get('summary', {})
print(f\"Buildings: {summary.get('total_buildings', 0)}\")
print(f\"Total Tasks: {summary.get('total_tasks', 0)}\")
print(f\"Total Cost: \${summary.get('total_cost', 0):.4f}\")
print(f\"Success Rate: {summary.get('overall_success_rate', 0):.1f}%\")
print(f\"Active Alerts: {summary.get('active_alerts', 0)}\")

print('\\n📡 Endpoints')
print('=' * 40)
print('Prometheus: http://localhost:9090/metrics')
print('Dashboard API: http://localhost:5000/api/metrics')
print('Summary: http://localhost:5000/api/metrics/summary')
print('Buildings: http://localhost:5000/api/metrics/buildings')
print('Costs: http://localhost:5000/api/metrics/costs')

print('\\n✅ Metrics system running. Press Ctrl+C to stop.')

# Keep running
try:
    import time
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print('\\n\\n🛑 Stopping metrics dashboard...')
    dashboard.stop()
    print('👋 Goodbye!')
"
