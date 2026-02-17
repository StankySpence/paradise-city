#!/usr/bin/env python3
"""Paradise City Metrics Dashboard - Prometheus-compatible metrics server.

Provides time-series data storage, trend analysis, and anomaly detection.
Integrates with the main metrics collector to provide real-time dashboards.
"""

import json
import time
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Callable, Any, Tuple
from dataclasses import dataclass, field, asdict
from collections import defaultdict
import statistics
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading

# Import the metrics collector
from gus.metrics import get_metrics_collector, MetricsCollector


@dataclass
class TimeSeriesPoint:
    """A single point in a time series."""
    timestamp: float
    value: float
    labels: Dict[str, str] = field(default_factory=dict)


@dataclass
class AnomalyAlert:
    """An anomaly detection alert."""
    id: str
    timestamp: float
    severity: str  # info, warning, critical
    metric_name: str
    message: str
    expected_value: float
    actual_value: float
    deviation_percent: float
    acknowledged: bool = False


class TimeSeriesStore:
    """In-memory time-series data store with automatic downsampling."""
    
    def __init__(self, retention_hours: int = 168):  # 7 days default
        self.retention_hours = retention_hours
        self._data: Dict[str, List[TimeSeriesPoint]] = defaultdict(list)
        self._lock = threading.RLock()
    
    def add_point(self, metric_name: str, value: float, 
                  labels: Optional[Dict[str, str]] = None,
                  timestamp: Optional[float] = None):
        """Add a data point to a time series."""
        with self._lock:
            point = TimeSeriesPoint(
                timestamp=timestamp or time.time(),
                value=value,
                labels=labels or {}
            )
            self._data[metric_name].append(point)
            
            # Cleanup old data
            self._cleanup_old_data(metric_name)
    
    def _cleanup_old_data(self, metric_name: str):
        """Remove data points older than retention period."""
        cutoff = time.time() - (self.retention_hours * 3600)
        self._data[metric_name] = [
            p for p in self._data[metric_name] 
            if p.timestamp >= cutoff
        ]
    
    def get_series(self, metric_name: str, 
                   start: Optional[float] = None,
                   end: Optional[float] = None) -> List[TimeSeriesPoint]:
        """Get a time series with optional time range."""
        with self._lock:
            series = self._data.get(metric_name, [])
            
            if start is None and end is None:
                return list(series)
            
            start = start or 0
            end = end or time.time()
            
            return [p for p in series if start <= p.timestamp <= end]
    
    def get_downsampled(self, metric_name: str, 
                        bucket_seconds: int = 3600,
                        start: Optional[float] = None,
                        end: Optional[float] = None) -> List[Dict]:
        """Get downsampled time series data.
        
        Aggregates points into buckets and returns avg/min/max for each.
        """
        points = self.get_series(metric_name, start, end)
        if not points:
            return []
        
        # Group into buckets
        buckets = defaultdict(list)
        for p in points:
            bucket_ts = (int(p.timestamp) // bucket_seconds) * bucket_seconds
            buckets[bucket_ts].append(p.value)
        
        # Aggregate each bucket
        result = []
        for bucket_ts in sorted(buckets.keys()):
            values = buckets[bucket_ts]
            result.append({
                "timestamp": bucket_ts,
                "datetime": datetime.fromtimestamp(bucket_ts).isoformat(),
                "avg": statistics.mean(values),
                "min": min(values),
                "max": max(values),
                "count": len(values),
            })
        
        return result
    
    def get_latest(self, metric_name: str) -> Optional[TimeSeriesPoint]:
        """Get the most recent point for a metric."""
        with self._lock:
            series = self._data.get(metric_name, [])
            return series[-1] if series else None
    
    def list_metrics(self) -> List[str]:
        """List all available metric names."""
        with self._lock:
            return list(self._data.keys())


class AnomalyDetector:
    """Detect anomalies in metrics using statistical analysis."""
    
    def __init__(self, timeseries: TimeSeriesStore):
        self.timeseries = timeseries
        self._alerts: List[AnomalyAlert] = []
        self._alert_counter = 0
        self._lock = threading.RLock()
        
        # Detection thresholds
        self.thresholds = {
            "cost_spike": 2.0,  # 2x average = anomaly
            "error_rate": 0.25,  # 25% error rate = warning
            "high_error_rate": 0.50,  # 50% error rate = critical
            "latency_spike": 3.0,  # 3x average = anomaly
        }
    
    def check_metric(self, metric_name: str, 
                     lookback_hours: int = 24) -> Optional[AnomalyAlert]:
        """Check a metric for anomalies."""
        points = self.timeseries.get_series(
            metric_name,
            start=time.time() - (lookback_hours * 3600)
        )
        
        if len(points) < 10:
            return None
        
        values = [p.value for p in points]
        current = values[-1]
        
        # Calculate statistics
        avg = statistics.mean(values[:-1])  # Exclude current
        std_dev = statistics.stdev(values[:-1]) if len(values) > 2 else 0
        
        # Check for anomaly (2 standard deviations)
        if std_dev > 0 and abs(current - avg) > (2 * std_dev):
            deviation = ((current - avg) / avg) * 100 if avg != 0 else 0
            
            self._alert_counter += 1
            alert = AnomalyAlert(
                id=f"ALERT-{self._alert_counter:04d}",
                timestamp=time.time(),
                severity="warning" if abs(deviation) < 50 else "critical",
                metric_name=metric_name,
                message=f"{metric_name} deviation: {deviation:+.1f}%",
                expected_value=avg,
                actual_value=current,
                deviation_percent=deviation,
            )
            
            with self._lock:
                self._alerts.append(alert)
            
            return alert
        
        return None
    
    def check_all_metrics(self) -> List[AnomalyAlert]:
        """Check all metrics for anomalies."""
        alerts = []
        for metric_name in self.timeseries.list_metrics():
            alert = self.check_metric(metric_name)
            if alert:
                alerts.append(alert)
        return alerts
    
    def check_building_health(self, collector: MetricsCollector) -> List[AnomalyAlert]:
        """Check building health metrics for anomalies."""
        alerts = []
        
        building_metrics = collector.get_building_metrics()
        
        for building_name, metrics in building_metrics.items():
            # Check error rate
            error_rate = (metrics.get("tasks_failed", 0) / 
                         max(metrics.get("tasks_total", 1), 1))
            
            if error_rate > self.thresholds["high_error_rate"]:
                self._alert_counter += 1
                alerts.append(AnomalyAlert(
                    id=f"ALERT-{self._alert_counter:04d}",
                    timestamp=time.time(),
                    severity="critical",
                    metric_name=f"building.{building_name}.error_rate",
                    message=f"{building_name} error rate critically high: {error_rate*100:.1f}%",
                    expected_value=0.05,
                    actual_value=error_rate,
                    deviation_percent=(error_rate / 0.05) * 100,
                ))
            elif error_rate > self.thresholds["error_rate"]:
                self._alert_counter += 1
                alerts.append(AnomalyAlert(
                    id=f"ALERT-{self._alert_counter:04d}",
                    timestamp=time.time(),
                    severity="warning",
                    metric_name=f"building.{building_name}.error_rate",
                    message=f"{building_name} error rate elevated: {error_rate*100:.1f}%",
                    expected_value=0.05,
                    actual_value=error_rate,
                    deviation_percent=(error_rate / 0.05) * 100,
                ))
            
            # Check cost per task
            avg_cost = metrics.get("avg_cost_per_task", 0)
            if avg_cost > 0.5:  # More than 50 cents per task
                self._alert_counter += 1
                alerts.append(AnomalyAlert(
                    id=f"ALERT-{self._alert_counter:04d}",
                    timestamp=time.time(),
                    severity="warning",
                    metric_name=f"building.{building_name}.cost_per_task",
                    message=f"{building_name} high cost per task: ${avg_cost:.4f}",
                    expected_value=0.1,
                    actual_value=avg_cost,
                    deviation_percent=(avg_cost / 0.1) * 100,
                ))
        
        with self._lock:
            self._alerts.extend(alerts)
        
        return alerts
    
    def get_alerts(self, acknowledged: Optional[bool] = None,
                   severity: Optional[str] = None) -> List[Dict]:
        """Get anomaly alerts with optional filtering."""
        with self._lock:
            alerts = self._alerts
            
            if acknowledged is not None:
                alerts = [a for a in alerts if a.acknowledged == acknowledged]
            
            if severity:
                alerts = [a for a in alerts if a.severity == severity]
            
            # Sort by timestamp (newest first)
            alerts = sorted(alerts, key=lambda a: a.timestamp, reverse=True)
            
            return [{
                "id": a.id,
                "timestamp": a.timestamp,
                "datetime": datetime.fromtimestamp(a.timestamp).isoformat(),
                "severity": a.severity,
                "metric_name": a.metric_name,
                "message": a.message,
                "expected_value": a.expected_value,
                "actual_value": a.actual_value,
                "deviation_percent": round(a.deviation_percent, 2),
                "acknowledged": a.acknowledged,
            } for a in alerts]
    
    def acknowledge_alert(self, alert_id: str) -> bool:
        """Acknowledge an alert."""
        with self._lock:
            for alert in self._alerts:
                if alert.id == alert_id:
                    alert.acknowledged = True
                    return True
            return False


class MetricsDashboard:
    """Main dashboard class integrating metrics collection and visualization."""
    
    def __init__(self, collector: Optional[MetricsCollector] = None):
        self.collector = collector or get_metrics_collector()
        self.timeseries = TimeSeriesStore()
        self.anomaly_detector = AnomalyDetector(self.timeseries)
        self._running = False
        self._update_thread: Optional[threading.Thread] = None
        
        # Metric names we track in time series
        self._tracked_metrics = [
            "total_tasks",
            "total_cost",
            "success_rate",
            "avg_duration_ms",
            "active_buildings",
            "spawns_total",
            "spawn_success_rate",
        ]
    
    def start(self, update_interval: int = 60):
        """Start the background metrics collection thread."""
        if self._running:
            return
        
        self._running = True
        self._update_thread = threading.Thread(
            target=self._update_loop,
            args=(update_interval,),
            daemon=True
        )
        self._update_thread.start()
        print(f"📊 Metrics dashboard started (update interval: {update_interval}s)")
    
    def stop(self):
        """Stop the background metrics collection."""
        self._running = False
        if self._update_thread:
            self._update_thread.join(timeout=5)
        print("📊 Metrics dashboard stopped")
    
    def _update_loop(self, interval: int):
        """Background loop to collect metrics into time series."""
        while self._running:
            try:
                self._collect_snapshot()
                time.sleep(interval)
            except Exception as e:
                print(f"Dashboard update error: {e}")
                time.sleep(5)
    
    def _collect_snapshot(self):
        """Collect current metrics into time series."""
        ts = time.time()
        
        # Building metrics
        building_metrics = self.collector.get_building_metrics()
        total_tasks = sum(b.get("tasks_total", 0) for b in building_metrics.values())
        total_cost = sum(b.get("total_cost", 0) for b in building_metrics.values())
        
        # Calculate overall success rate
        total_success = sum(b.get("tasks_success", 0) for b in building_metrics.values())
        success_rate = (total_success / total_tasks * 100) if total_tasks > 0 else 100.0
        
        # Average duration
        durations = [b.get("avg_duration_ms", 0) for b in building_metrics.values()]
        avg_duration = statistics.mean(durations) if durations else 0
        
        # Active buildings (with recent activity)
        active_buildings = sum(
            1 for b in building_metrics.values() 
            if b.get("current_tasks", 0) > 0
        )
        
        # Spawn metrics
        spawn_metrics = self.collector.get_spawn_metrics()
        
        # Add to time series
        self.timeseries.add_point("total_tasks", total_tasks, timestamp=ts)
        self.timeseries.add_point("total_cost", total_cost, timestamp=ts)
        self.timeseries.add_point("success_rate", success_rate, timestamp=ts)
        self.timeseries.add_point("avg_duration_ms", avg_duration, timestamp=ts)
        self.timeseries.add_point("active_buildings", active_buildings, timestamp=ts)
        self.timeseries.add_point("spawns_total", 
                                   spawn_metrics.get("total_spawns", 0), timestamp=ts)
        self.timeseries.add_point("spawn_success_rate",
                                   spawn_metrics.get("success_rate", 100.0), timestamp=ts)
        
        # Per-building metrics
        for name, metrics in building_metrics.items():
            self.timeseries.add_point(
                f"building.{name}.tasks",
                metrics.get("tasks_total", 0),
                {"building": name},
                ts
            )
            self.timeseries.add_point(
                f"building.{name}.cost",
                metrics.get("total_cost", 0),
                {"building": name},
                ts
            )
            self.timeseries.add_point(
                f"building.{name}.success_rate",
                metrics.get("success_rate", 100.0),
                {"building": name},
                ts
            )
        
        # Check for anomalies
        self.anomaly_detector.check_building_health(self.collector)
    
    def get_dashboard_data(self) -> Dict:
        """Get complete dashboard data for display."""
        # Current metrics
        building_metrics = self.collector.get_building_metrics()
        cost_summary = self.collector.get_cost_summary()
        efficiency = self.collector.get_efficiency_metrics()
        spawn_metrics = self.collector.get_spawn_metrics()
        
        # Time series data (last 24 hours, hourly buckets)
        now = time.time()
        last_24h = now - (24 * 3600)
        
        timeseries_data = {}
        for metric in self._tracked_metrics:
            timeseries_data[metric] = self.timeseries.get_downsampled(
                metric, bucket_seconds=3600, start=last_24h, end=now
            )
        
        # Anomaly alerts
        alerts = self.anomaly_detector.get_alerts(acknowledged=False)
        
        # Recent trends
        trends = self.collector.get_trends(hours=24)
        
        return {
            "timestamp": now,
            "datetime": datetime.fromtimestamp(now).isoformat(),
            "summary": {
                "total_buildings": len(building_metrics),
                "total_tasks": sum(b.get("tasks_total", 0) for b in building_metrics.values()),
                "total_cost": round(cost_summary.get("total_cost", 0), 4),
                "overall_success_rate": efficiency.get("overall_success_rate", 100.0),
                "active_alerts": len(alerts),
            },
            "buildings": building_metrics,
            "costs": cost_summary,
            "efficiency": efficiency,
            "spawns": spawn_metrics,
            "timeseries": timeseries_data,
            "alerts": alerts,
            "trends": trends,
        }
    
    def get_building_utilization(self) -> Dict:
        """Get building utilization data for visualization."""
        building_metrics = self.collector.get_building_metrics()
        
        # Calculate utilization based on current tasks and success rates
        utilization = []
        for name, metrics in building_metrics.items():
            current = metrics.get("current_tasks", 0)
            total = metrics.get("tasks_total", 0)
            success_rate = metrics.get("success_rate", 100.0)
            
            # Utilization score combines activity and health
            if total > 0:
                activity_score = min(100, (current + 1) * 10)  # Scale up current tasks
                health_score = success_rate
                score = (activity_score * 0.6) + (health_score * 0.4)
            else:
                score = 0
            
            utilization.append({
                "building": name,
                "utilization": round(score, 1),
                "current_tasks": current,
                "total_tasks": total,
                "success_rate": success_rate,
                "health_status": "healthy" if success_rate > 90 else 
                                "warning" if success_rate > 70 else "critical",
            })
        
        return {
            "buildings": sorted(utilization, key=lambda x: x["utilization"], reverse=True),
            "avg_utilization": round(
                statistics.mean([u["utilization"] for u in utilization]), 1
            ) if utilization else 0,
        }
    
    def get_cost_breakdown(self) -> Dict:
        """Get detailed cost breakdown for visualization."""
        cost_summary = self.collector.get_cost_summary()
        building_metrics = self.collector.get_building_metrics()
        
        # By building
        building_costs = []
        for name, metrics in building_metrics.items():
            cost = metrics.get("total_cost", 0)
            tasks = metrics.get("tasks_total", 0)
            building_costs.append({
                "building": name,
                "total_cost": round(cost, 4),
                "task_count": tasks,
                "avg_per_task": round(cost / max(tasks, 1), 4),
            })
        
        # By model
        model_costs = [
            {"model": model, "cost": round(cost, 4)}
            for model, cost in cost_summary.get("by_model", {}).items()
        ]
        
        # By provider
        provider_costs = [
            {"provider": provider, "cost": round(cost, 4)}
            for provider, cost in cost_summary.get("by_provider", {}).items()
        ]
        
        return {
            "total_cost": round(cost_summary.get("total_cost", 0), 4),
            "by_building": sorted(building_costs, key=lambda x: x["total_cost"], reverse=True),
            "by_model": sorted(model_costs, key=lambda x: x["cost"], reverse=True),
            "by_provider": sorted(provider_costs, key=lambda x: x["cost"], reverse=True),
        }
    
    def get_efficiency_trends(self, days: int = 7) -> Dict:
        """Get efficiency trends over time."""
        # Get daily reports for the period
        daily_data = []
        for i in range(days):
            date = datetime.now() - timedelta(days=i)
            report = self.collector.generate_daily_report(date)
            daily_data.append({
                "date": report["date"],
                "tasks": report["tasks_total"],
                "success_rate": report["success_rate"],
                "cost": report["total_cost"],
                "avg_cost": report["avg_cost_per_task"],
            })
        
        # Reverse to chronological order
        daily_data.reverse()
        
        # Calculate trends
        if len(daily_data) >= 2:
            task_trend = ((daily_data[-1]["tasks"] - daily_data[0]["tasks"]) / 
                         max(daily_data[0]["tasks"], 1)) * 100
            cost_trend = ((daily_data[-1]["cost"] - daily_data[0]["cost"]) / 
                         max(daily_data[0]["cost"], 0.0001)) * 100
            success_trend = daily_data[-1]["success_rate"] - daily_data[0]["success_rate"]
        else:
            task_trend = cost_trend = success_trend = 0
        
        return {
            "period_days": days,
            "daily_data": daily_data,
            "trends": {
                "task_volume": round(task_trend, 2),
                "cost": round(cost_trend, 2),
                "success_rate": round(success_trend, 2),
            },
            "averages": {
                "tasks_per_day": round(
                    statistics.mean([d["tasks"] for d in daily_data]), 1
                ),
                "success_rate": round(
                    statistics.mean([d["success_rate"] for d in daily_data]), 2
                ),
                "cost_per_day": round(
                    statistics.mean([d["cost"] for d in daily_data]), 4
                ),
            },
        }


class PrometheusExporter:
    """HTTP server for Prometheus metrics scraping."""
    
    def __init__(self, dashboard: MetricsDashboard, port: int = 9090):
        self.dashboard = dashboard
        self.port = port
        self.server: Optional[HTTPServer] = None
        self._thread: Optional[threading.Thread] = None
    
    def start(self):
        """Start the Prometheus exporter HTTP server."""
        handler = self._create_handler()
        self.server = HTTPServer(("0.0.0.0", self.port), handler)
        
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self._thread.start()
        
        print(f"📈 Prometheus exporter started on port {self.port}")
    
    def stop(self):
        """Stop the Prometheus exporter."""
        if self.server:
            self.server.shutdown()
            self.server.server_close()
        print("📈 Prometheus exporter stopped")
    
    def _create_handler(self):
        """Create the HTTP request handler."""
        dashboard = self.dashboard
        
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/metrics":
                    self.send_response(200)
                    self.send_header("Content-Type", "text/plain")
                    self.end_headers()
                    
                    # Get Prometheus-formatted metrics
                    metrics = dashboard.collector.get_prometheus_metrics()
                    self.wfile.write(metrics.encode())
                
                elif self.path == "/health":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"status": "healthy"}).encode())
                
                else:
                    self.send_response(404)
                    self.end_headers()
            
            def log_message(self, format, *args):
                # Suppress request logging
                pass
        
        return Handler


def create_dashboard(collector: Optional[MetricsCollector] = None,
                     enable_prometheus: bool = True,
                     prometheus_port: int = 9090) -> MetricsDashboard:
    """Create and start a metrics dashboard.
    
    Usage:
        dashboard = create_dashboard()
        dashboard.start()
        
        # Get data
        data = dashboard.get_dashboard_data()
    """
    dashboard = MetricsDashboard(collector)
    
    if enable_prometheus:
        exporter = PrometheusExporter(dashboard, port=prometheus_port)
        exporter.start()
    
    return dashboard


if __name__ == "__main__":
    # Demo
    print("Starting Paradise City Metrics Dashboard...")
    
    dashboard = create_dashboard()
    dashboard.start(update_interval=30)
    
    try:
        while True:
            time.sleep(10)
            data = dashboard.get_dashboard_data()
            print(f"\n--- Dashboard Update ---")
            print(f"Total Tasks: {data['summary']['total_tasks']}")
            print(f"Total Cost: ${data['summary']['total_cost']:.4f}")
            print(f"Success Rate: {data['summary']['overall_success_rate']:.1f}%")
            print(f"Active Alerts: {data['summary']['active_alerts']}")
    except KeyboardInterrupt:
        dashboard.stop()
        print("\nDashboard stopped.")
