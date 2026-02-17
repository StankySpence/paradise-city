#!/usr/bin/env python3
"""Paradise City Metrics API Routes.

Adds REST API endpoints for metrics data to the main Flask app.
"""

from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request

# Import metrics modules
try:
    from gus.metrics import get_metrics_collector
    from metrics.dashboard import MetricsDashboard, create_dashboard

    METRICS_AVAILABLE = True
except ImportError:
    METRICS_AVAILABLE = False
    print("Warning: Metrics modules not available")


# Create blueprint
metrics_bp = Blueprint("metrics", __name__, url_prefix="/api/metrics")

# Global dashboard instance
_dashboard: MetricsDashboard = None


def get_dashboard() -> MetricsDashboard:
    """Get or create the metrics dashboard."""
    global _dashboard
    if _dashboard is None and METRICS_AVAILABLE:
        _dashboard = create_dashboard(enable_prometheus=False)
        _dashboard.start(update_interval=60)
    return _dashboard


@metrics_bp.route("/buildings")
def get_building_metrics():
    """Get building utilization metrics.

    Returns:
        - Building list with task counts, success rates, costs
        - Utilization scores for each building
        - Health status indicators
    """
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    dashboard = get_dashboard()
    collector = get_metrics_collector()

    building_data = collector.get_building_metrics()
    utilization = dashboard.get_building_utilization()

    return jsonify(
        {
            "timestamp": datetime.now().isoformat(),
            "buildings": building_data,
            "utilization": utilization,
        }
    )


@metrics_bp.route("/buildings/<building_name>")
def get_single_building(building_name: str):
    """Get metrics for a specific building."""
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    collector = get_metrics_collector()
    metrics = collector.get_building_metrics(building_name)

    if not metrics:
        return jsonify({"error": f"Building '{building_name}' not found"}), 404

    return jsonify(
        {
            "timestamp": datetime.now().isoformat(),
            "building": building_name,
            "metrics": metrics,
        }
    )


@metrics_bp.route("/costs")
def get_cost_metrics():
    """Get API cost tracking data.

    Returns:
        - Total API spend
        - Costs broken down by building, model, provider
        - Average cost per task
        - Cost trends
    """
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    dashboard = get_dashboard()
    breakdown = dashboard.get_cost_breakdown()

    return jsonify(
        {
            "timestamp": datetime.now().isoformat(),
            **breakdown,
        }
    )


@metrics_bp.route("/costs/history")
def get_cost_history():
    """Get historical cost data."""
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    days = request.args.get("days", 7, type=int)

    collector = get_metrics_collector()

    # Generate daily cost reports
    daily_costs = []
    for i in range(days):
        date = datetime.now() - timedelta(days=i)
        report = collector.generate_daily_report(date)
        daily_costs.append(
            {
                "date": report["date"],
                "total_cost": report["total_cost"],
                "avg_cost_per_task": report["avg_cost_per_task"],
                "task_count": report["tasks_total"],
            }
        )

    daily_costs.reverse()

    return jsonify(
        {
            "period_days": days,
            "daily_costs": daily_costs,
            "total": sum(d["total_cost"] for d in daily_costs),
        }
    )


@metrics_bp.route("/efficiency")
def get_efficiency_metrics():
    """Get task completion efficiency metrics.

    Returns:
        - Overall success rate
        - Per-building success rates
        - Average task duration
        - Efficiency scores
    """
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    collector = get_metrics_collector()
    efficiency = collector.get_efficiency_metrics()
    spawn_metrics = collector.get_spawn_metrics()

    return jsonify(
        {
            "timestamp": datetime.now().isoformat(),
            "efficiency": efficiency,
            "spawns": spawn_metrics,
        }
    )


@metrics_bp.route("/efficiency/trends")
def get_efficiency_trends():
    """Get efficiency trends over time."""
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    days = request.args.get("days", 7, type=int)

    dashboard = get_dashboard()
    trends = dashboard.get_efficiency_trends(days=days)

    return jsonify(trends)


@metrics_bp.route("/trends")
def get_trends():
    """Get historical trend data.

    Query params:
        hours: Number of hours to look back (default: 24)

    Returns:
        - Hourly aggregated data
        - Task volume trends
        - Cost trends
        - Success rate trends
    """
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    hours = request.args.get("hours", 24, type=int)

    collector = get_metrics_collector()
    trends = collector.get_trends(hours=hours)

    return jsonify(
        {
            "timestamp": datetime.now().isoformat(),
            **trends,
        }
    )


@metrics_bp.route("/timeseries/<metric_name>")
def get_timeseries(metric_name: str):
    """Get time series data for a specific metric.

    Query params:
        hours: Number of hours to look back (default: 24)
        bucket: Bucket size in seconds (default: 3600 = 1 hour)
    """
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    hours = request.args.get("hours", 24, type=int)
    bucket = request.args.get("bucket", 3600, type=int)

    dashboard = get_dashboard()

    now = datetime.now().timestamp()
    start = now - (hours * 3600)

    data = dashboard.timeseries.get_downsampled(
        metric_name, bucket_seconds=bucket, start=start, end=now
    )

    return jsonify(
        {
            "metric": metric_name,
            "hours": hours,
            "bucket_seconds": bucket,
            "data_points": len(data),
            "data": data,
        }
    )


@metrics_bp.route("/alerts")
def get_alerts():
    """Get anomaly alerts.

    Query params:
        acknowledged: Filter by acknowledged status (true/false)
        severity: Filter by severity (info/warning/critical)
    """
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    dashboard = get_dashboard()

    acknowledged = request.args.get("acknowledged")
    severity = request.args.get("severity")

    # Convert string to bool if provided
    if acknowledged is not None:
        acknowledged = acknowledged.lower() == "true"

    alerts = dashboard.anomaly_detector.get_alerts(acknowledged=acknowledged, severity=severity)

    return jsonify(
        {
            "timestamp": datetime.now().isoformat(),
            "count": len(alerts),
            "alerts": alerts,
        }
    )


@metrics_bp.route("/alerts/<alert_id>/acknowledge", methods=["POST"])
def acknowledge_alert(alert_id: str):
    """Acknowledge an alert."""
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    dashboard = get_dashboard()
    success = dashboard.anomaly_detector.acknowledge_alert(alert_id)

    if success:
        return jsonify({"success": True, "message": f"Alert {alert_id} acknowledged"})
    else:
        return jsonify({"error": f"Alert {alert_id} not found"}), 404


@metrics_bp.route("/summary")
def get_summary():
    """Get a quick summary of all metrics."""
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    dashboard = get_dashboard()
    data = dashboard.get_dashboard_data()

    return jsonify(
        {
            "timestamp": data["datetime"],
            "summary": data["summary"],
        }
    )


@metrics_bp.route("/reports/daily")
def get_daily_report():
    """Generate daily report.

    Query params:
        date: Date in YYYY-MM-DD format (default: today)
    """
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    date_str = request.args.get("date")

    if date_str:
        try:
            date = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            return jsonify({"error": "Invalid date format. Use YYYY-MM-DD"}), 400
    else:
        date = datetime.now()

    collector = get_metrics_collector()
    report = collector.generate_daily_report(date)

    return jsonify(report)


@metrics_bp.route("/reports/weekly")
def get_weekly_report():
    """Generate weekly report.

    Query params:
        end_date: End date in YYYY-MM-DD format (default: today)
    """
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    date_str = request.args.get("end_date")

    if date_str:
        try:
            end_date = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            return jsonify({"error": "Invalid date format. Use YYYY-MM-DD"}), 400
    else:
        end_date = datetime.now()

    collector = get_metrics_collector()
    report = collector.generate_weekly_report(end_date)

    return jsonify(report)


@metrics_bp.route("/spawns")
def get_spawn_metrics():
    """Get agent spawn metrics."""
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    collector = get_metrics_collector()
    metrics = collector.get_spawn_metrics()

    return jsonify(
        {
            "timestamp": datetime.now().isoformat(),
            **metrics,
        }
    )


@metrics_bp.route("/prometheus")
def get_prometheus_metrics():
    """Export metrics in Prometheus format."""
    if not METRICS_AVAILABLE:
        return "# Metrics not available\n", 503

    collector = get_metrics_collector()
    return collector.get_prometheus_metrics(), 200, {"Content-Type": "text/plain"}


@metrics_bp.route("/reports/monthly")
def get_monthly_report():
    """Generate monthly report.

    Query params:
        year: Year (default: current)
        month: Month number 1-12 (default: current)
    """
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    year = request.args.get("year", datetime.now().year, type=int)
    month = request.args.get("month", datetime.now().month, type=int)

    if month < 1 or month > 12:
        return jsonify({"error": "Month must be between 1 and 12"}), 400

    from metrics.reports import ReportGenerator

    generator = ReportGenerator()

    try:
        report = generator.generate_monthly_report(year, month)
        return jsonify(report.to_dict())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@metrics_bp.route("/reports/generate", methods=["POST"])
def generate_all_reports():
    """Generate and save all report types for a date."""
    if not METRICS_AVAILABLE:
        return jsonify({"error": "Metrics not available"}), 503

    data = request.json or {}
    date_str = data.get("date")

    if date_str:
        try:
            date = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            return jsonify({"error": "Invalid date format. Use YYYY-MM-DD"}), 400
    else:
        date = datetime.now()

    from metrics.reports import ReportGenerator

    generator = ReportGenerator()

    try:
        saved = generator.generate_and_save_all(date)
        return jsonify(
            {
                "success": True,
                "reports_saved": {k: str(v) for k, v in saved.items()},
            }
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


def register_metrics_routes(app):
    """Register metrics routes with the Flask app.

    Usage:
        from metrics.routes import register_metrics_routes
        register_metrics_routes(app)
    """
    app.register_blueprint(metrics_bp)

    # Initialize dashboard on first request
    @app.before_request
    def init_dashboard():
        if METRICS_AVAILABLE and not hasattr(app, "_metrics_initialized"):
            get_dashboard()
            app._metrics_initialized = True

    print("✅ Metrics API routes registered")


# Socket.IO event handlers for real-time metrics updates
def register_socketio_handlers(socketio):
    """Register Socket.IO handlers for real-time metrics."""

    @socketio.on("metrics_subscribe")
    def handle_metrics_subscribe():
        """Client subscribes to metrics updates."""
        if METRICS_AVAILABLE:
            dashboard = get_dashboard()
            data = dashboard.get_dashboard_data()
            socketio.emit("metrics_update", data)

    @socketio.on("metrics_request")
    def handle_metrics_request(data):
        """Client requests specific metrics."""
        if not METRICS_AVAILABLE:
            socketio.emit("metrics_error", {"error": "Metrics not available"})
            return

        metric_type = data.get("type", "summary")
        dashboard = get_dashboard()

        if metric_type == "summary":
            result = dashboard.get_dashboard_data()
        elif metric_type == "buildings":
            result = dashboard.get_building_utilization()
        elif metric_type == "costs":
            result = dashboard.get_cost_breakdown()
        elif metric_type == "efficiency":
            result = dashboard.get_efficiency_trends()
        else:
            result = {"error": f"Unknown metric type: {metric_type}"}

        socketio.emit(
            "metrics_response",
            {
                "type": metric_type,
                "data": result,
            },
        )


if __name__ == "__main__":
    # Test the routes
    from flask import Flask

    app = Flask(__name__)
    register_metrics_routes(app)

    print("\nAvailable routes:")
    for rule in app.url_map.iter_rules():
        if "metrics" in str(rule):
            print(f"  {rule}")
