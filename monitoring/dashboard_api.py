#!/usr/bin/env python3
"""
Paradise City Monitoring Dashboard API

Adds monitoring endpoints to the Paradise City Flask application:
- /api/metrics - Current metrics in JSON and Prometheus format
- /api/alerts - Active alerts with filtering
- /api/history - Historical health check data
- /api/health - Daemon health status

Usage:
    from monitoring.dashboard_api import register_monitoring_routes

    app = Flask(__name__)
    register_monitoring_routes(app)
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from flask import Blueprint, Response, jsonify, request

# Import our monitoring modules
try:
    from monitoring.alerts import AlertManager, AlertSeverity, get_alert_manager
    from monitoring.health_daemon import BUILDINGS, HealthDaemon, HealthStatus
    from monitoring.metrics import MetricsCollector, get_metrics_collector

    MONITORING_AVAILABLE = True
except ImportError:
    MONITORING_AVAILABLE = False


# Blueprint for monitoring routes
monitoring_bp = Blueprint("monitoring", __name__, url_prefix="/api")

# Global daemon instance (set by register_monitoring_routes)
health_daemon: Optional[HealthDaemon] = None
metrics_collector: Optional[MetricsCollector] = None
alert_manager: Optional[AlertManager] = None


def init_monitoring(daemon: HealthDaemon = None):
    """Initialize monitoring components."""
    global health_daemon, metrics_collector, alert_manager

    if daemon:
        health_daemon = daemon

    if MONITORING_AVAILABLE:
        if not metrics_collector:
            metrics_collector = get_metrics_collector()
        if not alert_manager:
            alert_manager = get_alert_manager()


def get_prometheus_metrics() -> str:
    """Generate Prometheus-formatted metrics."""
    lines = []

    # Add timestamp
    lines.append(f"# Generated at {datetime.now().isoformat()}")
    lines.append("")

    if metrics_collector:
        # Use the collector's prometheus export
        lines.append(metrics_collector.to_prometheus())

    if health_daemon and health_daemon.last_check:
        check = health_daemon.last_check

        # Overall health status
        lines.append("")
        lines.append("# HELP paradise_overall_health Overall system health status")
        lines.append("# TYPE paradise_overall_health gauge")
        health_val = (
            1
            if check.overall_status == HealthStatus.HEALTHY
            else (0.5 if check.overall_status == HealthStatus.DEGRADED else 0)
        )
        lines.append(
            f'paradise_overall_health{{status="{check.overall_status.value}"}} {health_val}'
        )

        # Last check timestamp
        lines.append("")
        lines.append("# HELP paradise_last_check_timestamp Unix timestamp of last health check")
        lines.append("# TYPE paradise_last_check_timestamp gauge")
        lines.append(f"paradise_last_check_timestamp {check.timestamp.timestamp()}")

    if alert_manager:
        # Active alerts count by severity
        lines.append("")
        lines.append("# HELP paradise_active_alerts_count Number of active alerts")
        lines.append("# TYPE paradise_active_alerts_count gauge")

        active_alerts = alert_manager.get_active_alerts()
        for severity in AlertSeverity:
            count = sum(1 for a in active_alerts if a.severity == severity)
            lines.append(f'paradise_active_alerts_count{{severity="{severity.value}"}} {count}')

    return "\n".join(lines)


@monitoring_bp.route("/metrics")
def get_metrics():
    """
    Get current metrics.

    Query params:
        format: 'json' (default) or 'prometheus'

    Returns:
        Current metrics for all buildings and system
    """
    format_type = request.args.get("format", "json").lower()

    if format_type == "prometheus":
        prometheus_data = get_prometheus_metrics()
        return Response(prometheus_data, mimetype="text/plain")

    # JSON format
    response = {
        "timestamp": datetime.now().isoformat(),
        "daemon_status": None,
        "buildings": {},
        "system": None,
        "uptime_summary": None,
        "alerts_count": 0,
    }

    if health_daemon:
        response["daemon_status"] = health_daemon.get_status()
        if health_daemon.last_check:
            response["buildings"] = {
                name: health.to_dict()
                for name, health in health_daemon.last_check.building_health.items()
            }
            response["system"] = health_daemon.last_check.system_metrics.to_dict()

    if metrics_collector:
        response["uptime_summary"] = metrics_collector.get_uptime_summary()
        response["response_time_stats"] = metrics_collector.get_response_time_stats()

    if alert_manager:
        response["alerts_count"] = len(alert_manager.get_active_alerts())
        response["alert_stats"] = alert_manager.get_alert_stats(hours=24)

    return jsonify(response)


@monitoring_bp.route("/alerts", methods=["GET"])
def get_alerts():
    """
    Get alerts with filtering.

    Query params:
        status: Filter by status (active, acknowledged, resolved)
        severity: Filter by severity (info, warning, critical, emergency)
        building: Filter by building name
        hours: Lookback period in hours (default: 24)

    Returns:
        List of alerts matching the filters
    """
    if not alert_manager:
        return jsonify({"error": "Alert manager not available"}), 503

    status = request.args.get("status")
    severity = request.args.get("severity")
    building = request.args.get("building")
    hours = request.args.get("hours", 24, type=int)

    # Get alerts based on status filter
    if status == "active":
        alerts = alert_manager.get_active_alerts()
    elif status == "acknowledged":
        all_alerts = alert_manager.get_alert_history(hours=hours)
        alerts = [a for a in all_alerts if a.status.value == "acknowledged"]
    elif status == "resolved":
        all_alerts = alert_manager.get_alert_history(hours=hours)
        alerts = [a for a in all_alerts if a.status.value == "resolved"]
    else:
        alerts = alert_manager.get_alert_history(hours=hours)

    # Apply additional filters
    if severity:
        alerts = [a for a in alerts if a.severity.value == severity]
    if building:
        alerts = [a for a in alerts if a.building == building]

    return jsonify(
        {
            "count": len(alerts),
            "filters": {
                "status": status,
                "severity": severity,
                "building": building,
                "hours": hours,
            },
            "alerts": [alert.to_dict() for alert in alerts],
        }
    )


@monitoring_bp.route("/alerts", methods=["POST"])
def create_alert():
    """
    Create a new alert.

    Body:
        {
            "severity": "warning" | "critical" | "emergency",
            "title": "Alert title",
            "message": "Alert message",
            "source": "Component name",
            "building": "Building name (optional)",
            "metadata": {}
        }

    Returns:
        Created alert
    """
    if not alert_manager:
        return jsonify({"error": "Alert manager not available"}), 503

    data = request.get_json()
    if not data:
        return jsonify({"error": "No JSON body provided"}), 400

    required_fields = ["severity", "title", "message", "source"]
    for field in required_fields:
        if field not in data:
            return jsonify({"error": f"Missing required field: {field}"}), 400

    try:
        severity = AlertSeverity(data["severity"])
    except ValueError:
        return jsonify({"error": f"Invalid severity: {data['severity']}"}), 400

    alert = alert_manager.trigger_alert(
        severity=severity,
        title=data["title"],
        message=data["message"],
        source=data["source"],
        building=data.get("building"),
        metadata=data.get("metadata", {}),
    )

    if alert:
        return jsonify(
            {
                "success": True,
                "alert": alert.to_dict(),
            }
        ), 201
    else:
        return jsonify(
            {
                "success": False,
                "message": "Alert not created (possibly on cooldown)",
            }
        ), 200


@monitoring_bp.route("/alerts/<alert_id>/acknowledge", methods=["POST"])
def acknowledge_alert(alert_id: str):
    """
    Acknowledge an alert.

    Body (optional):
        {
            "acknowledged_by": "user/system name"
        }

    Returns:
        Success status
    """
    if not alert_manager:
        return jsonify({"error": "Alert manager not available"}), 503

    data = request.get_json() or {}
    acknowledged_by = data.get("acknowledged_by", "api")

    success = alert_manager.acknowledge_alert(alert_id, acknowledged_by)

    if success:
        return jsonify({"success": True, "message": f"Alert {alert_id} acknowledged"})
    else:
        return jsonify({"error": f"Alert {alert_id} not found"}), 404


@monitoring_bp.route("/alerts/<alert_id>/resolve", methods=["POST"])
def resolve_alert(alert_id: str):
    """
    Resolve an alert.

    Body (optional):
        {
            "note": "Resolution note"
        }

    Returns:
        Success status
    """
    if not alert_manager:
        return jsonify({"error": "Alert manager not available"}), 503

    data = request.get_json() or {}
    note = data.get("note")

    success = alert_manager.resolve_alert(alert_id, note)

    if success:
        return jsonify({"success": True, "message": f"Alert {alert_id} resolved"})
    else:
        return jsonify({"error": f"Alert {alert_id} not found"}), 404


@monitoring_bp.route("/history")
def get_history():
    """
    Get historical health check data.

    Query params:
        hours: Number of hours to look back (default: 24)
        building: Filter by building name
        format: 'json' (default) or 'csv'

    Returns:
        Historical health check records
    """
    if not health_daemon:
        return jsonify({"error": "Health daemon not available"}), 503

    hours = request.args.get("hours", 24, type=int)
    building = request.args.get("building")
    format_type = request.args.get("format", "json").lower()

    # Get check history
    cutoff = datetime.now() - timedelta(hours=hours)
    history = [check for check in health_daemon.check_history if check.timestamp >= cutoff]

    # Filter by building if specified
    if building:
        filtered_history = []
        for check in history:
            if building in check.building_health:
                filtered_check = {
                    "timestamp": check.timestamp.isoformat(),
                    "building": check.building_health[building].to_dict(),
                    "system": check.system_metrics.to_dict(),
                }
                filtered_history.append(filtered_check)
        history = filtered_history
    else:
        history = [check.to_dict() for check in history]

    if format_type == "csv":
        # Generate CSV
        if not history:
            return Response("No data available", mimetype="text/plain")

        import csv
        import io

        output = io.StringIO()
        if building and history:
            fieldnames = ["timestamp", "status", "response_time_ms", "uptime_percentage"]
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            for record in history:
                b = record.get("building", {})
                writer.writerow(
                    {
                        "timestamp": record["timestamp"],
                        "status": b.get("status"),
                        "response_time_ms": b.get("response_time_ms"),
                        "uptime_percentage": b.get("uptime_percentage"),
                    }
                )
        else:
            fieldnames = [
                "timestamp",
                "overall_status",
                "cpu_percent",
                "memory_percent",
                "disk_percent",
            ]
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            for record in history:
                sys_metrics = record.get("system_metrics", {})
                writer.writerow(
                    {
                        "timestamp": record["timestamp"],
                        "overall_status": record.get("overall_status"),
                        "cpu_percent": sys_metrics.get("cpu_percent"),
                        "memory_percent": sys_metrics.get("memory_percent"),
                        "disk_percent": sys_metrics.get("disk_percent"),
                    }
                )

        return Response(output.getvalue(), mimetype="text/csv")

    # JSON format
    return jsonify(
        {
            "count": len(history),
            "hours": hours,
            "building_filter": building,
            "history": history,
        }
    )


@monitoring_bp.route("/health")
def get_health():
    """
    Get daemon health status.

    Returns:
        Health daemon status and statistics
    """
    if not health_daemon:
        return jsonify(
            {
                "status": "unknown",
                "message": "Health daemon not initialized",
            }
        ), 503

    status = health_daemon.get_status()

    # Determine health status
    if health_daemon.last_check:
        overall = health_daemon.last_check.overall_status
        health_status = (
            "healthy"
            if overall == HealthStatus.HEALTHY
            else ("degraded" if overall == HealthStatus.DEGRADED else "unhealthy")
        )
    else:
        health_status = "unknown"

    return jsonify(
        {
            "status": health_status,
            "daemon": status,
            "buildings_monitored": len(BUILDINGS),
            "monitoring_available": MONITORING_AVAILABLE,
        }
    )


@monitoring_bp.route("/buildings")
def get_buildings_status():
    """
    Get status of all monitored buildings.

    Returns:
        Current status for each building
    """
    if not health_daemon or not health_daemon.last_check:
        # Return static building list with unknown status
        return jsonify(
            {
                "buildings": {
                    name: {
                        "name": name,
                        "status": "unknown",
                        "configured": True,
                    }
                    for name in BUILDINGS.keys()
                }
            }
        )

    buildings_data = {}
    for name, config in BUILDINGS.items():
        if name in health_daemon.last_check.building_health:
            health = health_daemon.last_check.building_health[name]
            buildings_data[name] = {
                **health.to_dict(),
                "configured": True,
                "critical": config.get("critical", False),
            }
        else:
            buildings_data[name] = {
                "name": name,
                "status": "unknown",
                "configured": True,
                "critical": config.get("critical", False),
            }

    return jsonify(
        {
            "count": len(buildings_data),
            "buildings": buildings_data,
        }
    )


@monitoring_bp.route("/stats")
def get_stats():
    """
    Get comprehensive statistics.

    Query params:
        hours: Statistics period (default: 24)

    Returns:
        Combined statistics from all monitoring components
    """
    hours = request.args.get("hours", 24, type=int)

    response = {
        "period_hours": hours,
        "timestamp": datetime.now().isoformat(),
    }

    if health_daemon:
        response["daemon"] = {
            "running": health_daemon.running,
            "check_count": health_daemon.check_count,
            "uptime_seconds": (datetime.now() - health_daemon.start_time).total_seconds(),
        }

    if metrics_collector:
        response["uptime"] = metrics_collector.get_uptime_summary()
        response["response_times"] = metrics_collector.get_response_time_stats()

    if alert_manager:
        response["alerts"] = alert_manager.get_alert_stats(hours=hours)

    return jsonify(response)


def register_monitoring_routes(app, daemon: HealthDaemon = None):
    """
    Register monitoring routes with a Flask application.

    Args:
        app: Flask application instance
        daemon: Optional HealthDaemon instance to use

    Usage:
        from flask import Flask
        from monitoring.dashboard_api import register_monitoring_routes

        app = Flask(__name__)
        register_monitoring_routes(app)
    """
    init_monitoring(daemon)
    app.register_blueprint(monitoring_bp)

    print("✓ Monitoring dashboard API registered")
    print("  - /api/metrics - Current metrics (add ?format=prometheus)")
    print("  - /api/alerts - Active alerts")
    print("  - /api/history - Historical data")
    print("  - /api/health - Daemon health status")
    print("  - /api/buildings - Building status")
    print("  - /api/stats - Comprehensive statistics")


# For testing standalone
if __name__ == "__main__":
    from flask import Flask

    app = Flask(__name__)
    register_monitoring_routes(app)

    @app.route("/")
    def index():
        return jsonify(
            {
                "service": "Paradise City Monitoring API",
                "endpoints": [
                    "/api/metrics",
                    "/api/alerts",
                    "/api/history",
                    "/api/health",
                    "/api/buildings",
                    "/api/stats",
                ],
            }
        )

    print("\nStarting monitoring API test server on http://localhost:5001")
    app.run(host="0.0.0.0", port=5001, debug=True)
