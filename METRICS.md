# Paradise City Performance Metrics

Comprehensive metrics collection and analytics for Paradise City operations.

## Overview

The metrics system provides real-time visibility into:

- **Building Utilization** - Track which buildings are most active and efficient
- **Task Performance** - Measure completion times and success rates
- **Cost Tracking** - Monitor API spend per building, model, and provider
- **Spawn Analytics** - Track agent creation success/failure rates
- **Trend Analysis** - Historical data with anomaly detection

## Quick Start

### Basic Usage

```python
from gus.metrics import get_metrics_collector, MetricsContext

# Get the global collector
collector = get_metrics_collector()

# Track a task manually
task_id = collector.start_task("factory", "create_ticket")
# ... do work ...
collector.complete_task(task_id, success=True, cost=0.01)

# Or use context manager
with MetricsContext("library", "research") as ctx:
    result = do_research()
    ctx.set_cost(result['cost'], model="claude-3-opus")
```

### Using the Dashboard

```python
from metrics.dashboard import create_dashboard

# Create and start dashboard
dashboard = create_dashboard(enable_prometheus=True, prometheus_port=9090)
dashboard.start(update_interval=60)

# Get current data
data = dashboard.get_dashboard_data()
print(f"Total tasks: {data['summary']['total_tasks']}")
print(f"Total cost: ${data['summary']['total_cost']:.4f}")
```

## API Endpoints

The metrics system adds these REST endpoints to the main app:

### Buildings
- `GET /api/metrics/buildings` - Building utilization metrics
- `GET /api/metrics/buildings/<name>` - Specific building metrics

### Costs
- `GET /api/metrics/costs` - Cost breakdown by building/model/provider
- `GET /api/metrics/costs/history?days=7` - Historical cost data

### Efficiency
- `GET /api/metrics/efficiency` - Task completion metrics
- `GET /api/metrics/efficiency/trends?days=7` - Efficiency trends

### Trends
- `GET /api/metrics/trends?hours=24` - Historical trend data
- `GET /api/metrics/timeseries/<metric>?hours=24` - Time series data

### Alerts
- `GET /api/metrics/alerts` - Active anomaly alerts
- `POST /api/metrics/alerts/<id>/acknowledge` - Acknowledge alert

### Reports
- `GET /api/metrics/reports/daily?date=2024-01-15` - Daily report
- `GET /api/metrics/reports/weekly?end_date=2024-01-15` - Weekly report
- `GET /api/metrics/reports/monthly?year=2024&month=1` - Monthly report

### Prometheus
- `GET /api/metrics/prometheus` - Prometheus-formatted metrics export

## Reports

Generate comprehensive reports:

```python
from metrics.reports import ReportGenerator

generator = ReportGenerator()

# Daily report
daily = generator.generate_daily_report()
print(f"Tasks: {daily.tasks_total}, Cost: ${daily.total_cost:.4f}")

# Weekly report
weekly = generator.generate_weekly_report()
print(f"Weekly tasks: {weekly.tasks_total}")
print(f"Recommendations: {weekly.recommendations}")

# Monthly report with cost analysis
monthly = generator.generate_monthly_report(2024, 1)
print(f"Budget utilization: {monthly.budget_utilization:.1f}%")
print(f"Efficiency trend: {monthly.efficiency_trend}")

# Generate and save all
saved = generator.generate_and_save_all()
# Returns paths to saved report files
```

## Prometheus Integration

The metrics system exposes Prometheus-compatible endpoints:

```yaml
# prometheus.yml
scrape_configs:
  - job_name: 'paradise-city'
    static_configs:
      - targets: ['localhost:9090']
    metrics_path: /metrics
```

Available metrics:
- `paradise_building_tasks_total` - Total tasks per building
- `paradise_building_tasks_success` - Successful tasks per building
- `paradise_building_tasks_failed` - Failed tasks per building
- `paradise_building_cost_total` - Total API cost per building
- `paradise_building_current_tasks` - Active tasks per building
- `paradise_spawn_total` - Total agent spawns
- `paradise_spawn_success` - Successful spawns
- `paradise_api_cost_total` - API costs by model

## Visual Dashboard

The metrics panel is integrated into the Mission Control dashboard at `/api/metrics`. It shows:

- **Summary Cards** - Total cost, success rate, avg duration, active tasks
- **Cost Chart** - Cost per building visualization
- **Efficiency Chart** - Building efficiency breakdown
- **Success Rate Chart** - Success rates over time
- **Building Utilization** - Real-time utilization bars
- **Active Alerts** - Anomaly detection alerts

## Anomaly Detection

The system automatically detects:

- **Cost Spikes** - Unusual increases in API spending
- **Error Rate Anomalies** - Elevated failure rates
- **Latency Spikes** - Unusual task duration increases

Alerts are accessible via the API and shown in the dashboard.

## Data Storage

Metrics are persisted to disk at `~/.paradise-city/metrics/`:

- `tasks-YYYY-MM-DD.jsonl` - Daily task records
- `spawns-YYYY-MM-DD.jsonl` - Daily spawn records

Reports are saved to `~/.paradise-city/reports/`.

Data retention is configurable (default: 7 days for in-memory, unlimited on disk).

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Gus Runtime                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │   Factory   │  │   Library   │  │    Port     │         │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘         │
│         │                │                │                │
│         └────────────────┴────────────────┘                │
│                          │                                  │
│              ┌───────────▼────────────┐                     │
│              │  MetricsCollector      │                     │
│              │  - Task tracking       │                     │
│              │  - Cost recording      │                     │
│              │  - Building metrics    │                     │
│              └───────────┬────────────┘                     │
│                          │                                  │
│         ┌────────────────┼────────────────┐                │
│         ▼                ▼                ▼                │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │  Dashboard  │  │   Reports   │  │  Prometheus │         │
│  │  - Realtime │  │  - Daily    │  │  - Export   │         │
│  │  - Trends   │  │  - Weekly   │  │  - Metrics  │         │
│  │  - Alerts   │  │  - Monthly  │  │             │         │
│  └─────────────┘  └─────────────┘  └─────────────┘         │
└─────────────────────────────────────────────────────────────┘
```

## Configuration

Environment variables:

```bash
# Metrics data directory
export PARADISE_METRICS_DIR=~/.paradise-city/metrics

# Data retention (days)
export PARADISE_METRICS_RETENTION=7

# Prometheus port
export PARADISE_METRICS_PORT=9090
```

## Integration with Buildings

Buildings can be instrumented automatically:

```python
from metrics.integration import BuildingMetricsMixin

class MyBuilding(BuildingMetricsMixin):
    def __init__(self):
        super().__init__("my_building")
    
    @self.track_task("process")
    def process_item(self, item):
        # Automatically tracked
        return result
    
    def manual_tracking(self):
        with self.track_with_context("special_task") as ctx:
            result = do_work()
            ctx.set_cost(result.get('cost', 0))
            return result
```

Or use decorators directly:

```python
from metrics.integration import track_api_call

@track_api_call("factory", model="claude-3-opus", provider="anthropic")
def call_llm(prompt):
    # API call automatically tracked with cost
    return response
```

## CLI Usage

Generate reports from command line:

```bash
# Generate daily report
python -m metrics.reports --type daily --print

# Generate weekly report
python -m metrics.reports --type weekly --date 2024-01-15

# Generate all reports
python -m metrics.reports --type all
```

## Testing

Run a quick test:

```python
# Test metrics collection
python -c "
from gus.metrics import get_metrics_collector
collector = get_metrics_collector()

# Simulate some tasks
import time
for i in range(5):
    task = collector.start_task('factory', 'test')
    time.sleep(0.1)
    collector.complete_task(task, success=i < 4, cost=0.01 * (i + 1))

print('Building metrics:', collector.get_building_metrics())
print('Cost summary:', collector.get_cost_summary())
"
```

## Performance

The metrics system is designed for minimal overhead:

- Async-safe operations with threading locks
- In-memory aggregation for hot data
- Background persistence to disk
- Configurable sampling rates
- Automatic data downsampling for historical queries

## Future Enhancements

Planned features:

- [ ] Custom metric definitions
- [ ] Alert webhooks (Slack, email)
- [ ] Cost forecasting
- [ ] Building efficiency recommendations
- [ ] Custom dashboard widgets
- [ ] Export to CSV/Excel
- [ ] Integration with external APM tools
