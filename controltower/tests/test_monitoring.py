#!/usr/bin/env python3
"""
Tests for Control Tower Monitoring System
"""

import pytest
import tempfile
from pathlib import Path

from controltower.monitoring import (
    MetricsCollector,
    AlertManager,
    AnomalyDetector,
    ControlTowerMonitor,
    Metric,
    MetricType,
    AlertSeverity,
)


def test_metrics_collector():
    """Test metrics collection."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_metrics.db"
        collector = MetricsCollector(db_path=db_path)
        
        # Record a metric
        metric = Metric(
            name="test_metric",
            value=42.0,
            metric_type=MetricType.COUNTER,
            tags={"test": "true"},
        )
        collector.record(metric)
        
        # Retrieve recent metrics
        recent = collector.get_recent("test_metric", limit=10)
        assert len(recent) == 1
        assert recent[0].value == 42.0
        
        # Get stats
        stats = collector.get_stats("test_metric", window_minutes=60)
        assert stats["count"] == 1
        assert stats["mean"] == 42.0


def test_alert_manager():
    """Test alert management."""
    with tempfile.TemporaryDirectory() as tmpdir:
        log_path = Path(tmpdir) / "test_alerts.jsonl"
        manager = AlertManager(log_path=log_path)
        
        # Set threshold
        manager.set_threshold("test_metric", AlertSeverity.WARNING, 50.0)
        
        # Check threshold - should not trigger
        metric = Metric(
            name="test_metric",
            value=30.0,
            metric_type=MetricType.GAUGE,
        )
        alert = manager.check_thresholds(metric)
        assert alert is None
        
        # Check threshold - should trigger
        metric = Metric(
            name="test_metric",
            value=60.0,
            metric_type=MetricType.GAUGE,
        )
        alert = manager.check_thresholds(metric)
        assert alert is not None
        assert alert.severity == AlertSeverity.WARNING
        assert alert.metric_value == 60.0


def test_anomaly_detector():
    """Test anomaly detection."""
    with tempfile.TemporaryDirectory() as tmpdir:
        log_path = Path(tmpdir) / "test_anomalies.jsonl"
        detector = AnomalyDetector(log_path=log_path)
        
        # Create baseline data (mean=50, stdev~5)
        historical = [50.0 + i * 0.5 for i in range(-10, 10)]
        
        # Normal value - should not detect anomaly
        metric = Metric(
            name="test_metric",
            value=52.0,
            metric_type=MetricType.GAUGE,
        )
        anomaly = detector.detect(metric, historical)
        assert anomaly is None
        
        # Anomalous value - should detect
        metric = Metric(
            name="test_metric",
            value=100.0,  # Way outside normal range
            metric_type=MetricType.GAUGE,
        )
        anomaly = detector.detect(metric, historical)
        assert anomaly is not None
        assert anomaly.deviation_sigma >= 3.0


def test_control_tower_monitor():
    """Test the main monitoring system."""
    monitor = ControlTowerMonitor()
    
    # Record directive metrics
    monitor.record_directive_issued("DIR-001")
    monitor.record_directive_completed("DIR-001", success=True)
    
    # Record plan metrics
    monitor.record_plan_created("PLAN-001", iterations=3)
    monitor.record_plan_generation_time("PLAN-001", 2500.0)
    
    # Record routing metrics
    monitor.record_routing_decision("WORK-001", "kitchen", 150.0)
    
    # Record escalation
    monitor.record_escalation("TICKET-001", reason="time_exceeded")
    
    # Get dashboard data
    dashboard = monitor.get_dashboard_data()
    assert "success_metrics" in dashboard
    assert "recent_alerts" in dashboard
    assert "recent_anomalies" in dashboard


def test_alert_callback():
    """Test alert callback registration."""
    with tempfile.TemporaryDirectory() as tmpdir:
        log_path = Path(tmpdir) / "test_alerts.jsonl"
        manager = AlertManager(log_path=log_path)
        
        # Track callback invocations
        callback_invoked = []
        
        def test_callback(alert):
            callback_invoked.append(alert)
        
        manager.register_callback(test_callback)
        manager.set_threshold("test_metric", AlertSeverity.ERROR, 100.0)
        
        # Trigger alert
        metric = Metric(
            name="test_metric",
            value=150.0,
            metric_type=MetricType.GAUGE,
        )
        manager.check_thresholds(metric)
        
        # Verify callback was invoked
        assert len(callback_invoked) == 1
        assert callback_invoked[0].metric_value == 150.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
