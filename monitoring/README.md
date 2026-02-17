# Paradise City Monitoring System

Comprehensive health monitoring and alerting system for Paradise City.

## Overview

The monitoring system provides autonomous health checking, metrics collection, and alerting for all Paradise City buildings.

### Components

| Component | Purpose |
|-----------|---------|
| `health_daemon.py` | Autonomous daemon that checks all buildings every 60 seconds |
| `metrics.py` | Performance metrics collection and Prometheus export |
| `alerts.py` | Alert management with escalation rules |
| `dashboard_api.py` | Flask API endpoints for monitoring data |

## Features

- **Health Checks**: Monitors all 9 buildings every 60 seconds
- **System Metrics**: Tracks CPU, memory, disk usage, and load average
- **Alert Escalation**: Automatic escalation (warning → critical → emergency)
- **Telegram Notifications**: Real-time alerts via Telegram bot
- **Prometheus Export**: Compatible metrics endpoint for Prometheus
- **REST API**: Full API for metrics, alerts, and history
- **Auto-Start**: LaunchAgent (macOS) or systemd (Linux) integration

## Quick Start

### 1. Install Dependencies

```bash
cd ~/DEV/paradise-city
pip install psutil requests flask
```

### 2. Configure Telegram (Optional)

For Telegram notifications, set environment variables:

```bash
export TELEGRAM_BOT_TOKEN="your_bot_token"
export TELEGRAM_CHAT_ID="your_chat_id"
```

### 3. Install Auto-Start (macOS)

```bash
./monitoring/setup_monitoring.sh install
```

### 4. Start Manually (if not using auto-start)

```bash
python monitoring/health_daemon.py
```

## API Endpoints

Once running, the monitoring API is available at:

### Metrics

```bash
# Get current metrics (JSON)
curl http://localhost:5000/api/metrics

# Get metrics (Prometheus format)
curl http://localhost:5000/api/metrics?format=prometheus
```

### Alerts

```bash
# Get active alerts
curl http://localhost:5000/api/alerts?status=active

# Get critical alerts
curl http://localhost:5000/api/alerts?severity=critical

# Create an alert
curl -X POST http://localhost:5000/api/alerts \
  -H "Content-Type: application/json" \
  -d '{
    "severity": "warning",
    "title": "Custom Alert",
    "message": "Something needs attention",
    "source": "my_service"
  }'

# Acknowledge an alert
curl -X POST http://localhost:5000/api/alerts/ALERT_ID/acknowledge

# Resolve an alert
curl -X POST http://localhost:5000/api/alerts/ALERT_ID/resolve
```

### History

```bash
# Get last 24 hours of history
curl http://localhost:5000/api/history

# Get history for specific building
curl http://localhost:5000/api/history?building=controltower&hours=48

# Export as CSV
curl http://localhost:5000/api/history?format=csv > history.csv
```

### Health Status

```bash
# Check daemon health
curl http://localhost:5000/api/health

# Get building statuses
curl http://localhost:5000/api/buildings

# Get comprehensive stats
curl http://localhost:5000/api/stats
```

## Buildings Monitored

The system monitors these Paradise City buildings:

| Building | Type | Critical | Endpoint/Module |
|----------|------|----------|-----------------|
| controltower | API | Yes | `/api/city/state` |
| factory | API | Yes | `/api/buildings` |
| customs | Module | Yes | `customs` |
| postal | Module | Yes | `postal` |
| memory | Module | No | `memory` |
| museum | Module | No | `museum` |
| testtrack | Module | No | `testtrack` |
| repairshop | Module | No | `repairshop` |
| streetsweeper | Module | No | `streetsweeper` |

## Alert Thresholds

Default thresholds (configurable in `alerts.py`):

| Metric | Warning | Critical | Emergency |
|--------|---------|----------|-----------|
| CPU Usage | 70% | 85% | 95% |
| Memory Usage | 80% | 90% | 95% |
| Disk Usage | 80% | 90% | 95% |
| Response Time | 500ms | 2000ms | 5000ms |
| Error Rate | 5% | 15% | 30% |

## Escalation Rules

1. **Warning → Critical**: After 30 minutes if not acknowledged
2. **Critical → Emergency**: After 15 minutes if not acknowledged

## Logging

Logs are stored in:

```
~/.autonomous/paradise-city/logs/
├── health.log          # Main health check logs
├── health_daemon.out   # Daemon stdout
└── health_daemon.err   # Daemon stderr
```

View logs:

```bash
# Via setup script
./monitoring/setup_monitoring.sh logs

# Or directly
tail -f ~/.autonomous/paradise-city/logs/health.log
```

## Management Commands

```bash
# Check status
./monitoring/setup_monitoring.sh status

# Start daemon
./monitoring/setup_monitoring.sh start

# Stop daemon
./monitoring/setup_monitoring.sh stop

# View logs
./monitoring/setup_monitoring.sh logs

# Uninstall auto-start
./monitoring/setup_monitoring.sh uninstall
```

## Manual Operation

### Run in Foreground

```bash
python monitoring/health_daemon.py
```

### Run as Daemon

```bash
python monitoring/health_daemon.py --daemon
```

### Stop Daemon

```bash
python monitoring/health_daemon.py --stop
```

## Integration with Flask App

To add monitoring endpoints to the main Paradise City Flask app:

```python
from monitoring.dashboard_api import register_monitoring_routes

# Register routes
register_monitoring_routes(app)
```

This adds:
- `/api/metrics` - Current metrics
- `/api/alerts` - Active alerts
- `/api/history` - Historical data
- `/api/health` - Daemon health status
- `/api/buildings` - Building status
- `/api/stats` - Comprehensive statistics

## Prometheus Integration

Add to your `prometheus.yml`:

```yaml
scrape_configs:
  - job_name: 'paradise-city'
    static_configs:
      - targets: ['localhost:5000']
    metrics_path: '/api/metrics'
    params:
      format: ['prometheus']
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Health Daemon                            │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │  Building   │  │   System    │  │   Alert Manager     │  │
│  │   Checks    │  │   Metrics   │  │  (with escalation)  │  │
│  └──────┬──────┘  └──────┬──────┘  └──────────┬──────────┘  │
│         │                │                    │             │
│         └────────────────┼────────────────────┘             │
│                          │                                  │
│                   ┌──────▼──────┐                          │
│                   │   Logger    │                          │
│                   └──────┬──────┘                          │
└──────────────────────────┼──────────────────────────────────┘
                           │
              ┌────────────┼────────────┐
              │            │            │
       ┌──────▼─────┐ ┌────▼─────┐ ┌────▼─────┐
       │  Log File  │ │ Telegram │ │  Flask   │
       │            │ │   Bot    │ │   API    │
       └────────────┘ └──────────┘ └──────────┘
```

## Troubleshooting

### Daemon won't start

1. Check Python dependencies:
   ```bash
   pip install psutil requests flask
   ```

2. Check log files for errors:
   ```bash
   cat ~/.autonomous/paradise-city/logs/health_daemon.err
   ```

3. Verify the repository path in the plist file

### No Telegram notifications

1. Verify environment variables are set
2. Check bot token and chat ID are correct
3. Ensure `python-telegram-bot` is installed:
   ```bash
   pip install python-telegram-bot
   ```

### High CPU usage

The daemon runs checks every 60 seconds. If CPU usage is high:
- Check if buildings are responding slowly
- Review response time metrics in logs
- Consider adjusting check intervals

## Configuration

Configuration files are stored in:

```
~/.autonomous/paradise-city/
├── metrics/
│   ├── building_metrics.json
│   └── config.json
├── alerts/
│   ├── alerts.jsonl
│   └── config.json
└── logs/
    └── health.log
```

## Development

### Running Tests

```bash
cd ~/DEV/paradise-city
python -m pytest monitoring/ -v
```

### Adding New Buildings

Edit `BUILDINGS` dictionary in `health_daemon.py`:

```python
BUILDINGS = {
    "my_new_building": {
        "port": 5000,
        "endpoint": "/api/my_endpoint",
        "critical": True
    },
    # ... existing buildings
}
```

### Custom Alert Thresholds

```python
from monitoring.alerts import get_alert_manager

manager = get_alert_manager()
manager.set_threshold(
    name="custom_metric",
    warning=50,
    critical=75,
    emergency=90,
    unit="%"
)
```

## License

Part of Paradise City - Internal Use Only
