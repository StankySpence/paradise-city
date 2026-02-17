#!/usr/bin/env python3
"""
Paradise City Metrics - Performance Metrics & Prometheus Export

Tracks building uptime, response times, and historical performance data.
Provides Prometheus-compatible metrics endpoint.

Usage:
    from monitoring.metrics import MetricsCollector
    
    collector = MetricsCollector()
    collector.record_check(building_name, response_time, healthy)
    
    # Get Prometheus format
    prometheus_data = collector.to_prometheus()
"""

from __future__ import annotations

import json
import statistics
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Optional
from collections import deque
import threading

# Data storage path
DATA_DIR = Path.home() / ".autonomous" / "paradise-city" / "metrics"
DATA_DIR.mkdir(parents=True, exist_ok=True)


class MetricType(Enum):
    """Prometheus metric types."""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    SUMMARY = "summary"


@dataclass
class MetricSample:
    """A single metric sample."""
    name: str
    value: float
    labels: dict[str, str] = field(default_factory=dict)
    timestamp: Optional[datetime] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()
    
    def to_prometheus(self) -> str:
        """Convert to Prometheus format."""
        labels_str = ""
        if self.labels:
            labels_str = "{" + ",".join(f'{k}="{v}"' for k, v in self.labels.items()) + "}"
        return f"{self.name}{labels_str} {self.value}"


@dataclass
class BuildingMetrics:
    """Metrics for a single building."""
    name: str
    total_checks: int = 0
    successful_checks: int = 0
    failed_checks: int = 0
    response_times_ms: deque = field(default_factory=lambda: deque(maxlen=1000))
    last_check: Optional[datetime] = None
    last_response_time_ms: float = 0.0
    last_status: str = "unknown"
    downtime_start: Optional[datetime] = None
    total_downtime_seconds: float = 0.0
    
    # Calculated properties
    @property
    def uptime_percentage(self) -> float:
        if self.total_checks == 0:
            return 100.0
        return (self.successful_checks / self.total_checks) * 100
    
    @property
    def avg_response_time_ms(self) -> float:
        if not self.response_times_ms:
            return 0.0
        return statistics.mean(self.response_times_ms)
    
    @property
    def min_response_time_ms(self) -> float:
        if not self.response_times_ms:
            return 0.0
        return min(self.response_times_ms)
    
    @property
    def max_response_time_ms(self) -> float:
        if not self.response_times_ms:
            return 0.0
        return max(self.response_times_ms)
    
    @property
    def p95_response_time_ms(self) -> float:
        if not self.response_times_ms:
            return 0.0
        sorted_times = sorted(self.response_times_ms)
        idx = int(len(sorted_times) * 0.95)
        return sorted_times[min(idx, len(sorted_times) - 1)]
    
    @property
    def p99_response_time_ms(self) -> float:
        if not self.response_times_ms:
            return 0.0
        sorted_times = sorted(self.response_times_ms)
        idx = int(len(sorted_times) * 0.99)
        return sorted_times[min(idx, len(sorted_times) - 1)]
    
    def record_check(self, response_time_ms: float, healthy: bool):
        """Record a health check result."""
        self.total_checks += 1
        self.last_check = datetime.now()
        self.last_response_time_ms = response_time_ms
        self.response_times_ms.append(response_time_ms)
        
        if healthy:
            self.successful_checks += 1
            self.last_status = "healthy"
            # Track downtime recovery
            if self.downtime_start:
                downtime = (datetime.now() - self.downtime_start).total_seconds()
                self.total_downtime_seconds += downtime
                self.downtime_start = None
        else:
            self.failed_checks += 1
            self.last_status = "unhealthy"
            # Track downtime start
            if not self.downtime_start:
                self.downtime_start = datetime.now()
    
    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "total_checks": self.total_checks,
            "successful_checks": self.successful_checks,
            "failed_checks": self.failed_checks,
            "uptime_percentage": round(self.uptime_percentage, 4),
            "avg_response_time_ms": round(self.avg_response_time_ms, 2),
            "min_response_time_ms": round(self.min_response_time_ms, 2),
            "max_response_time_ms": round(self.max_response_time_ms, 2),
            "p95_response_time_ms": round(self.p95_response_time_ms, 2),
            "p99_response_time_ms": round(self.p99_response_time_ms, 2),
            "last_check": self.last_check.isoformat() if self.last_check else None,
            "last_response_time_ms": round(self.last_response_time_ms, 2),
            "last_status": self.last_status,
            "total_downtime_seconds": round(self.total_downtime_seconds, 2),
        }


@dataclass
class SystemMetricsSnapshot:
    """System-wide metrics snapshot."""
    timestamp: datetime
    cpu_percent: float
    memory_percent: float
    memory_available_mb: float
    disk_percent: float
    disk_free_gb: float
    load_average_1m: float
    load_average_5m: float
    load_average_15m: float
    
    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp.isoformat(),
            "cpu_percent": round(self.cpu_percent, 2),
            "memory_percent": round(self.memory_percent, 2),
            "memory_available_mb": round(self.memory_available_mb, 2),
            "disk_percent": round(self.disk_percent, 2),
            "disk_free_gb": round(self.disk_free_gb, 2),
            "load_average_1m": round(self.load_average_1m, 2),
            "load_average_5m": round(self.load_average_5m, 2),
            "load_average_15m": round(self.load_average_15m, 2),
        }


class MetricsCollector:
    """
    Collects and manages metrics for Paradise City.
    
    Tracks:
    - Building uptime and availability
    - Response times (avg, min, max, p95, p99)
    - System resource usage
    - Historical performance data
    """
    
    def __init__(self, data_dir: Path = DATA_DIR):
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        self.building_metrics: dict[str, BuildingMetrics] = {}
        self.system_history: deque[SystemMetricsSnapshot] = deque(maxlen=10080)  # 1 week at 1 min intervals
        self.check_history: deque[dict] = deque(maxlen=10080)
        
        self._lock = threading.RLock()
        self._load_data()
    
    def _load_data(self):
        """Load persisted metrics data."""
        metrics_file = self.data_dir / "building_metrics.json"
        if metrics_file.exists():
            try:
                with open(metrics_file) as f:
                    data = json.load(f)
                    for name, metrics_data in data.items():
                        bm = BuildingMetrics(name=name)
                        bm.total_checks = metrics_data.get("total_checks", 0)
                        bm.successful_checks = metrics_data.get("successful_checks", 0)
                        bm.failed_checks = metrics_data.get("failed_checks", 0)
                        bm.total_downtime_seconds = metrics_data.get("total_downtime_seconds", 0)
                        self.building_metrics[name] = bm
            except Exception as e:
                print(f"Error loading metrics: {e}")
    
    def _save_data(self):
        """Persist metrics data."""
        metrics_file = self.data_dir / "building_metrics.json"
        try:
            with self._lock:
                data = {name: bm.to_dict() for name, bm in self.building_metrics.items()}
                with open(metrics_file, 'w') as f:
                    json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error saving metrics: {e}")
    
    def record_check(
        self,
        building_name: str,
        response_time_ms: float,
        healthy: bool,
        metadata: dict = None
    ):
        """Record a health check result."""
        with self._lock:
            if building_name not in self.building_metrics:
                self.building_metrics[building_name] = BuildingMetrics(name=building_name)
            
            self.building_metrics[building_name].record_check(response_time_ms, healthy)
            
            # Record in history
            self.check_history.append({
                "timestamp": datetime.now().isoformat(),
                "building": building_name,
                "response_time_ms": response_time_ms,
                "healthy": healthy,
                "metadata": metadata or {},
            })
            
            # Save periodically (every 10 checks per building)
            bm = self.building_metrics[building_name]
            if bm.total_checks % 10 == 0:
                self._save_data()
    
    def record_system_metrics(
        self,
        cpu_percent: float,
        memory_percent: float,
        memory_available_mb: float,
        disk_percent: float,
        disk_free_gb: float,
        load_average: tuple[float, float, float],
    ):
        """Record system-wide metrics."""
        snapshot = SystemMetricsSnapshot(
            timestamp=datetime.now(),
            cpu_percent=cpu_percent,
            memory_percent=memory_percent,
            memory_available_mb=memory_available_mb,
            disk_percent=disk_percent,
            disk_free_gb=disk_free_gb,
            load_average_1m=load_average[0],
            load_average_5m=load_average[1],
            load_average_15m=load_average[2],
        )
        
        with self._lock:
            self.system_history.append(snapshot)
    
    def get_building_metrics(self, building_name: str) -> Optional[BuildingMetrics]:
        """Get metrics for a specific building."""
        with self._lock:
            return self.building_metrics.get(building_name)
    
    def get_all_building_metrics(self) -> dict[str, BuildingMetrics]:
        """Get metrics for all buildings."""
        with self._lock:
            return dict(self.building_metrics)
    
    def get_uptime_summary(self) -> dict:
        """Get summary of uptime across all buildings."""
        with self._lock:
            if not self.building_metrics:
                return {"overall_uptime": 100.0, "buildings": {}}
            
            total_checks = sum(bm.total_checks for bm in self.building_metrics.values())
            total_success = sum(bm.successful_checks for bm in self.building_metrics.values())
            
            overall_uptime = (total_success / total_checks * 100) if total_checks > 0 else 100.0
            
            return {
                "overall_uptime": round(overall_uptime, 4),
                "total_checks": total_checks,
                "buildings": {
                    name: {
                        "uptime_percentage": round(bm.uptime_percentage, 4),
                        "total_checks": bm.total_checks,
                        "avg_response_ms": round(bm.avg_response_time_ms, 2),
                    }
                    for name, bm in self.building_metrics.items()
                },
            }
    
    def get_response_time_stats(self, building_name: Optional[str] = None) -> dict:
        """Get response time statistics."""
        with self._lock:
            if building_name:
                bm = self.building_metrics.get(building_name)
                if not bm:
                    return {}
                return {
                    "building": building_name,
                    "avg_ms": round(bm.avg_response_time_ms, 2),
                    "min_ms": round(bm.min_response_time_ms, 2),
                    "max_ms": round(bm.max_response_time_ms, 2),
                    "p95_ms": round(bm.p95_response_time_ms, 2),
                    "p99_ms": round(bm.p99_response_time_ms, 2),
                    "samples": len(bm.response_times_ms),
                }
            else:
                # Aggregate across all buildings
                all_times = []
                for bm in self.building_metrics.values():
                    all_times.extend(bm.response_times_ms)
                
                if not all_times:
                    return {}
                
                sorted_times = sorted(all_times)
                p95_idx = int(len(sorted_times) * 0.95)
                p99_idx = int(len(sorted_times) * 0.99)
                
                return {
                    "avg_ms": round(statistics.mean(all_times), 2),
                    "min_ms": round(min(all_times), 2),
                    "max_ms": round(max(all_times), 2),
                    "p95_ms": round(sorted_times[min(p95_idx, len(sorted_times) - 1)], 2),
                    "p99_ms": round(sorted_times[min(p99_idx, len(sorted_times) - 1)], 2),
                    "samples": len(all_times),
                }
    
    def get_historical_data(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        building: Optional[str] = None,
    ) -> list[dict]:
        """Get historical check data with optional filtering."""
        with self._lock:
            data = list(self.check_history)
        
        if start_time:
            data = [d for d in data if datetime.fromisoformat(d["timestamp"]) >= start_time]
        if end_time:
            data = [d for d in data if datetime.fromisoformat(d["timestamp"]) <= end_time]
        if building:
            data = [d for d in data if d["building"] == building]
        
        return data
    
    def get_system_history(
        self,
        hours: int = 24,
    ) -> list[dict]:
        """Get system metrics history."""
        cutoff = datetime.now() - timedelta(hours=hours)
        
        with self._lock:
            return [
                snapshot.to_dict()
                for snapshot in self.system_history
                if snapshot.timestamp >= cutoff
            ]
    
    def to_prometheus(self) -> str:
        """
        Export metrics in Prometheus format.
        
        Returns a string in Prometheus exposition format.
        """
        lines = []
        
        with self._lock:
            # Building uptime percentage
            lines.append("# HELP paradise_building_uptime_percent Building uptime percentage")
            lines.append("# TYPE paradise_building_uptime_percent gauge")
            for name, bm in self.building_metrics.items():
                lines.append(f'paradise_building_uptime_percent{{building="{name}"}} {bm.uptime_percentage}')
            
            # Total checks
            lines.append("")
            lines.append("# HELP paradise_building_checks_total Total number of health checks")
            lines.append("# TYPE paradise_building_checks_total counter")
            for name, bm in self.building_metrics.items():
                lines.append(f'paradise_building_checks_total{{building="{name}"}} {bm.total_checks}')
            
            # Failed checks
            lines.append("")
            lines.append("# HELP paradise_building_checks_failed_total Total number of failed checks")
            lines.append("# TYPE paradise_building_checks_failed_total counter")
            for name, bm in self.building_metrics.items():
                lines.append(f'paradise_building_checks_failed_total{{building="{name}"}} {bm.failed_checks}')
            
            # Response times
            lines.append("")
            lines.append("# HELP paradise_building_response_time_ms Average response time in milliseconds")
            lines.append("# TYPE paradise_building_response_time_ms gauge")
            for name, bm in self.building_metrics.items():
                lines.append(f'paradise_building_response_time_ms{{building="{name}"}} {bm.avg_response_time_ms}')
            
            # P95 response times
            lines.append("")
            lines.append("# HELP paradise_building_response_time_p95_ms P95 response time in milliseconds")
            lines.append("# TYPE paradise_building_response_time_p95_ms gauge")
            for name, bm in self.building_metrics.items():
                lines.append(f'paradise_building_response_time_p95_ms{{building="{name}"}} {bm.p95_response_time_ms}')
            
            # Last check status
            lines.append("")
            lines.append("# HELP paradise_building_last_check_status Last check status (1=healthy, 0=unhealthy)")
            lines.append("# TYPE paradise_building_last_check_status gauge")
            for name, bm in self.building_metrics.items():
                status_val = 1 if bm.last_status == "healthy" else 0
                lines.append(f'paradise_building_last_check_status{{building="{name}"}} {status_val}')
            
            # System metrics (use latest)
            if self.system_history:
                latest = self.system_history[-1]
                lines.append("")
                lines.append("# HELP paradise_system_cpu_percent System CPU usage percentage")
                lines.append("# TYPE paradise_system_cpu_percent gauge")
                lines.append(f"paradise_system_cpu_percent {latest.cpu_percent}")
                
                lines.append("")
                lines.append("# HELP paradise_system_memory_percent System memory usage percentage")
                lines.append("# TYPE paradise_system_memory_percent gauge")
                lines.append(f"paradise_system_memory_percent {latest.memory_percent}")
                
                lines.append("")
                lines.append("# HELP paradise_system_disk_percent System disk usage percentage")
                lines.append("# TYPE paradise_system_disk_percent gauge")
                lines.append(f"paradise_system_disk_percent {latest.disk_percent}")
                
                lines.append("")
                lines.append("# HELP paradise_system_load_average_1m System load average (1 minute)")
                lines.append("# TYPE paradise_system_load_average_1m gauge")
                lines.append(f"paradise_system_load_average_1m {latest.load_average_1m}")
        
        return "\n".join(lines)
    
    def to_dict(self) -> dict:
        """Export all metrics as a dictionary."""
        with self._lock:
            return {
                "timestamp": datetime.now().isoformat(),
                "buildings": {
                    name: bm.to_dict()
                    for name, bm in self.building_metrics.items()
                },
                "uptime_summary": self.get_uptime_summary(),
                "response_time_stats": self.get_response_time_stats(),
            }
    
    def reset(self, building_name: Optional[str] = None):
        """Reset metrics for a building or all buildings."""
        with self._lock:
            if building_name:
                if building_name in self.building_metrics:
                    self.building_metrics[building_name] = BuildingMetrics(name=building_name)
            else:
                self.building_metrics.clear()
            self._save_data()


# Singleton instance
_metrics_collector: Optional[MetricsCollector] = None


def get_metrics_collector() -> MetricsCollector:
    """Get the singleton metrics collector instance."""
    global _metrics_collector
    if _metrics_collector is None:
        _metrics_collector = MetricsCollector()
    return _metrics_collector


if __name__ == "__main__":
    # Test the metrics collector
    collector = MetricsCollector()
    
    # Simulate some checks
    for i in range(10):
        collector.record_check("controltower", 50 + i * 5, True)
        collector.record_check("factory", 100 + i * 10, i % 5 != 0)
    
    # Print metrics
    print("=== Building Metrics ===")
    for name, metrics in collector.get_all_building_metrics().items():
        print(f"\n{name}:")
        print(f"  Uptime: {metrics.uptime_percentage:.2f}%")
        print(f"  Avg Response: {metrics.avg_response_time_ms:.2f}ms")
        print(f"  P95 Response: {metrics.p95_response_time_ms:.2f}ms")
    
    print("\n=== Prometheus Format ===")
    print(collector.to_prometheus())
