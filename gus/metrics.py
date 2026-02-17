#!/usr/bin/env python3
"""Paradise City Metrics - Comprehensive metrics collection and tracking.

Tracks building utilization, task completion times, spawn success/failure rates,
and API costs per building. Provides time-series data storage and Prometheus-compatible exports.
"""

import json
import time
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Callable, Any
from threading import Lock
from collections import defaultdict
import statistics


@dataclass
class TaskMetric:
    """Metrics for a single task execution."""
    task_id: str
    building: str
    task_type: str
    start_time: float
    end_time: Optional[float] = None
    success: bool = False
    error: Optional[str] = None
    cost: float = 0.0  # API cost in USD
    tokens_input: int = 0
    tokens_output: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def duration_ms(self) -> float:
        """Calculate task duration in milliseconds."""
        if self.end_time is None:
            return 0.0
        return (self.end_time - self.start_time) * 1000
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "task_id": self.task_id,
            "building": self.building,
            "task_type": self.task_type,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_ms": self.duration_ms,
            "success": self.success,
            "error": self.error,
            "cost": self.cost,
            "tokens_input": self.tokens_input,
            "tokens_output": self.tokens_output,
            "metadata": self.metadata,
        }


@dataclass
class BuildingMetrics:
    """Aggregated metrics for a single building."""
    name: str
    tasks_total: int = 0
    tasks_success: int = 0
    tasks_failed: int = 0
    total_cost: float = 0.0
    total_duration_ms: float = 0.0
    avg_duration_ms: float = 0.0
    min_duration_ms: float = float('inf')
    max_duration_ms: float = 0.0
    last_activity: Optional[float] = None
    current_tasks: int = 0
    utilization_score: float = 0.0  # 0-100 scale
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate percentage."""
        if self.tasks_total == 0:
            return 100.0
        return (self.tasks_success / self.tasks_total) * 100
    
    @property
    def avg_cost_per_task(self) -> float:
        """Calculate average cost per task."""
        if self.tasks_total == 0:
            return 0.0
        return self.total_cost / self.tasks_total
    
    def add_task(self, task: TaskMetric):
        """Add a task metric to this building."""
        self.tasks_total += 1
        self.total_cost += task.cost
        self.total_duration_ms += task.duration_ms
        
        if task.success:
            self.tasks_success += 1
        else:
            self.tasks_failed += 1
        
        # Update duration stats
        if task.duration_ms > 0:
            self.min_duration_ms = min(self.min_duration_ms, task.duration_ms)
            self.max_duration_ms = max(self.max_duration_ms, task.duration_ms)
            self.avg_duration_ms = self.total_duration_ms / self.tasks_total
        
        self.last_activity = task.end_time or task.start_time
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "tasks_total": self.tasks_total,
            "tasks_success": self.tasks_success,
            "tasks_failed": self.tasks_failed,
            "success_rate": round(self.success_rate, 2),
            "total_cost": round(self.total_cost, 4),
            "avg_cost_per_task": round(self.avg_cost_per_task, 4),
            "avg_duration_ms": round(self.avg_duration_ms, 2),
            "min_duration_ms": round(self.min_duration_ms, 2) if self.min_duration_ms != float('inf') else 0,
            "max_duration_ms": round(self.max_duration_ms, 2),
            "last_activity": self.last_activity,
            "current_tasks": self.current_tasks,
            "utilization_score": round(self.utilization_score, 2),
        }


@dataclass
class SpawnMetric:
    """Metrics for agent spawn operations."""
    spawn_id: str
    agent_type: str
    building: str
    start_time: float
    end_time: Optional[float] = None
    success: bool = False
    error: Optional[str] = None
    cost: float = 0.0
    
    @property
    def duration_ms(self) -> float:
        if self.end_time is None:
            return 0.0
        return (self.end_time - self.start_time) * 1000
    
    def to_dict(self) -> dict:
        return {
            "spawn_id": self.spawn_id,
            "agent_type": self.agent_type,
            "building": self.building,
            "duration_ms": self.duration_ms,
            "success": self.success,
            "error": self.error,
            "cost": self.cost,
        }


class MetricsCollector:
    """Central metrics collector for Paradise City.
    
    Collects metrics across all buildings with thread-safe operations.
    Persists data to disk for historical analysis.
    """
    
    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = data_dir or Path.home() / ".paradise-city" / "metrics"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        self._lock = Lock()
        self._tasks: Dict[str, TaskMetric] = {}
        self._active_tasks: Dict[str, TaskMetric] = {}
        self._buildings: Dict[str, BuildingMetrics] = defaultdict(
            lambda: BuildingMetrics(name="unknown")
        )
        self._spawns: Dict[str, SpawnMetric] = {}
        self._hourly_stats: Dict[str, dict] = defaultdict(lambda: {
            "tasks": 0,
            "success": 0,
            "failed": 0,
            "cost": 0.0,
            "duration_ms": 0.0,
        })
        
        # Cost tracking per model/provider
        self._cost_by_model: Dict[str, float] = defaultdict(float)
        self._cost_by_provider: Dict[str, float] = defaultdict(float)
        
        # Load historical data
        self._load_data()
    
    def _get_hour_key(self, timestamp: float) -> str:
        """Get hour bucket key for time-series aggregation."""
        dt = datetime.fromtimestamp(timestamp)
        return dt.strftime("%Y-%m-%d-%H")
    
    def _get_day_key(self, timestamp: float) -> str:
        """Get day bucket key for time-series aggregation."""
        dt = datetime.fromtimestamp(timestamp)
        return dt.strftime("%Y-%m-%d")
    
    def start_task(self, building: str, task_type: str, 
                   metadata: Optional[Dict] = None) -> str:
        """Start tracking a new task.
        
        Returns task ID for later completion.
        """
        task_id = f"{building}-{uuid.uuid4().hex[:8]}"
        
        with self._lock:
            task = TaskMetric(
                task_id=task_id,
                building=building,
                task_type=task_type,
                start_time=time.time(),
                metadata=metadata or {},
            )
            self._active_tasks[task_id] = task
            
            # Update building current tasks
            if building not in self._buildings:
                self._buildings[building] = BuildingMetrics(name=building)
            self._buildings[building].current_tasks += 1
        
        return task_id
    
    def complete_task(self, task_id: str, success: bool = True,
                      error: Optional[str] = None,
                      cost: float = 0.0,
                      tokens_input: int = 0,
                      tokens_output: int = 0,
                      model: Optional[str] = None,
                      provider: Optional[str] = None) -> TaskMetric:
        """Complete a tracked task."""
        with self._lock:
            if task_id not in self._active_tasks:
                raise ValueError(f"Unknown task: {task_id}")
            
            task = self._active_tasks.pop(task_id)
            task.end_time = time.time()
            task.success = success
            task.error = error
            task.cost = cost
            task.tokens_input = tokens_input
            task.tokens_output = tokens_output
            
            # Store completed task
            self._tasks[task_id] = task
            
            # Update building metrics
            building = self._buildings.get(task.building)
            if building:
                building.add_task(task)
                building.current_tasks = max(0, building.current_tasks - 1)
            
            # Update hourly stats
            hour_key = self._get_hour_key(task.start_time)
            self._hourly_stats[hour_key]["tasks"] += 1
            self._hourly_stats[hour_key]["cost"] += cost
            self._hourly_stats[hour_key]["duration_ms"] += task.duration_ms
            if success:
                self._hourly_stats[hour_key]["success"] += 1
            else:
                self._hourly_stats[hour_key]["failed"] += 1
            
            # Update cost tracking
            if model:
                self._cost_by_model[model] += cost
            if provider:
                self._cost_by_provider[provider] += cost
            
            # Persist
            self._persist_task(task)
            
            return task
    
    def record_spawn(self, agent_type: str, building: str,
                     success: bool = True, error: Optional[str] = None,
                     cost: float = 0.0, duration_ms: float = 0.0) -> SpawnMetric:
        """Record an agent spawn operation."""
        spawn_id = f"spawn-{uuid.uuid4().hex[:8]}"
        
        spawn = SpawnMetric(
            spawn_id=spawn_id,
            agent_type=agent_type,
            building=building,
            start_time=time.time() - (duration_ms / 1000),
            end_time=time.time(),
            success=success,
            error=error,
            cost=cost,
        )
        
        with self._lock:
            self._spawns[spawn_id] = spawn
            self._persist_spawn(spawn)
        
        return spawn
    
    def record_api_cost(self, building: str, cost: float, 
                        model: str, provider: str,
                        tokens_input: int = 0, tokens_output: int = 0):
        """Record API cost for a building operation."""
        with self._lock:
            self._cost_by_model[model] += cost
            self._cost_by_provider[provider] += cost
            
            # Update building cost
            if building in self._buildings:
                self._buildings[building].total_cost += cost
    
    def get_building_metrics(self, building: Optional[str] = None) -> Dict:
        """Get metrics for a specific building or all buildings."""
        with self._lock:
            if building:
                b = self._buildings.get(building)
                return b.to_dict() if b else {}
            
            return {name: b.to_dict() for name, b in self._buildings.items()}
    
    def get_spawn_metrics(self) -> Dict:
        """Get aggregated spawn metrics."""
        with self._lock:
            total = len(self._spawns)
            successful = sum(1 for s in self._spawns.values() if s.success)
            failed = total - successful
            total_cost = sum(s.cost for s in self._spawns.values())
            
            durations = [s.duration_ms for s in self._spawns.values() if s.duration_ms > 0]
            avg_duration = statistics.mean(durations) if durations else 0
            
            # By agent type
            by_type = defaultdict(lambda: {"total": 0, "success": 0, "failed": 0})
            for spawn in self._spawns.values():
                by_type[spawn.agent_type]["total"] += 1
                if spawn.success:
                    by_type[spawn.agent_type]["success"] += 1
                else:
                    by_type[spawn.agent_type]["failed"] += 1
            
            return {
                "total_spawns": total,
                "successful": successful,
                "failed": failed,
                "success_rate": (successful / total * 100) if total > 0 else 100.0,
                "total_cost": round(total_cost, 4),
                "avg_duration_ms": round(avg_duration, 2),
                "by_agent_type": dict(by_type),
            }
    
    def get_cost_summary(self) -> Dict:
        """Get cost summary across all operations."""
        with self._lock:
            total_cost = sum(self._cost_by_model.values())
            
            # Cost by building
            building_costs = {
                name: b.total_cost 
                for name, b in self._buildings.items()
            }
            
            return {
                "total_cost": round(total_cost, 4),
                "by_model": dict(self._cost_by_model),
                "by_provider": dict(self._cost_by_provider),
                "by_building": building_costs,
            }
    
    def get_efficiency_metrics(self) -> Dict:
        """Get efficiency metrics across all buildings."""
        with self._lock:
            if not self._buildings:
                return {"overall_success_rate": 100.0, "buildings": {}}
            
            total_tasks = sum(b.tasks_total for b in self._buildings.values())
            total_success = sum(b.tasks_success for b in self._buildings.values())
            
            # Calculate average task duration
            all_durations = []
            for task in self._tasks.values():
                if task.duration_ms > 0:
                    all_durations.append(task.duration_ms)
            
            avg_duration = statistics.mean(all_durations) if all_durations else 0
            
            # Building efficiency scores
            building_scores = {}
            for name, b in self._buildings.items():
                # Efficiency = success_rate * (1 / avg_duration normalized)
                duration_score = min(100, 1000 / (b.avg_duration_ms + 1))
                efficiency = (b.success_rate * 0.7) + (duration_score * 0.3)
                building_scores[name] = {
                    "success_rate": round(b.success_rate, 2),
                    "avg_duration_ms": round(b.avg_duration_ms, 2),
                    "efficiency_score": round(efficiency, 2),
                }
            
            return {
                "overall_success_rate": round(
                    (total_success / total_tasks * 100) if total_tasks > 0 else 100.0, 2
                ),
                "avg_task_duration_ms": round(avg_duration, 2),
                "total_tasks": total_tasks,
                "buildings": building_scores,
            }
    
    def get_trends(self, hours: int = 24) -> Dict:
        """Get trend data for the last N hours."""
        with self._lock:
            now = time.time()
            cutoff = now - (hours * 3600)
            
            # Filter hourly stats
            filtered = {}
            for key, stats in self._hourly_stats.items():
                # Parse hour key
                try:
                    dt = datetime.strptime(key, "%Y-%m-%d-%H")
                    ts = dt.timestamp()
                    if ts >= cutoff:
                        filtered[key] = stats
                except ValueError:
                    continue
            
            # Sort by time
            sorted_keys = sorted(filtered.keys())
            
            # Calculate trends
            if len(sorted_keys) >= 2:
                first = filtered[sorted_keys[0]]
                last = filtered[sorted_keys[-1]]
                
                task_trend = ((last["tasks"] - first["tasks"]) / max(first["tasks"], 1)) * 100
                cost_trend = ((last["cost"] - first["cost"]) / max(first["cost"], 0.0001)) * 100
            else:
                task_trend = 0
                cost_trend = 0
            
            return {
                "period_hours": hours,
                "hourly_data": [{"hour": k, **v} for k, v in filtered.items()],
                "task_volume_trend": round(task_trend, 2),
                "cost_trend": round(cost_trend, 2),
                "summary": {
                    "total_tasks": sum(s["tasks"] for s in filtered.values()),
                    "total_cost": round(sum(s["cost"] for s in filtered.values()), 4),
                    "avg_success_rate": round(
                        sum(s["success"] for s in filtered.values()) / 
                        max(sum(s["tasks"] for s in filtered.values()), 1) * 100, 2
                    ),
                },
            }
    
    def get_prometheus_metrics(self) -> str:
        """Export metrics in Prometheus format."""
        lines = []
        
        with self._lock:
            # Building metrics
            lines.append("# HELP paradise_building_tasks_total Total tasks by building")
            lines.append("# TYPE paradise_building_tasks_total counter")
            for name, b in self._buildings.items():
                lines.append(f'paradise_building_tasks_total{{building="{name}"}} {b.tasks_total}')
            
            lines.append("# HELP paradise_building_tasks_success Successful tasks by building")
            lines.append("# TYPE paradise_building_tasks_success counter")
            for name, b in self._buildings.items():
                lines.append(f'paradise_building_tasks_success{{building="{name}"}} {b.tasks_success}')
            
            lines.append("# HELP paradise_building_tasks_failed Failed tasks by building")
            lines.append("# TYPE paradise_building_tasks_failed counter")
            for name, b in self._buildings.items():
                lines.append(f'paradise_building_tasks_failed{{building="{name}"}} {b.tasks_failed}')
            
            lines.append("# HELP paradise_building_cost_total Total API cost by building")
            lines.append("# TYPE paradise_building_cost_total counter")
            for name, b in self._buildings.items():
                lines.append(f'paradise_building_cost_total{{building="{name}"}} {b.total_cost}')
            
            lines.append("# HELP paradise_building_current_tasks Current active tasks")
            lines.append("# TYPE paradise_building_current_tasks gauge")
            for name, b in self._buildings.items():
                lines.append(f'paradise_building_current_tasks{{building="{name}"}} {b.current_tasks}')
            
            # Spawn metrics
            spawn_stats = self.get_spawn_metrics()
            lines.append("# HELP paradise_spawn_total Total agent spawns")
            lines.append("# TYPE paradise_spawn_total counter")
            lines.append(f'paradise_spawn_total {{}} {spawn_stats["total_spawns"]}')
            
            lines.append("# HELP paradise_spawn_success Successful agent spawns")
            lines.append("# TYPE paradise_spawn_success counter")
            lines.append(f'paradise_spawn_success {{}} {spawn_stats["successful"]}')
            
            # Cost metrics
            lines.append("# HELP paradise_api_cost_total Total API costs")
            lines.append("# TYPE paradise_api_cost_total counter")
            for model, cost in self._cost_by_model.items():
                safe_model = model.replace('"', '\\"')
                lines.append(f'paradise_api_cost_total{{model="{safe_model}"}} {cost}')
        
        return "\n".join(lines)
    
    def _persist_task(self, task: TaskMetric):
        """Persist a task to disk."""
        date = datetime.fromtimestamp(task.start_time).strftime("%Y-%m-%d")
        file_path = self.data_dir / f"tasks-{date}.jsonl"
        
        with open(file_path, 'a') as f:
            f.write(json.dumps(task.to_dict()) + "\n")
    
    def _persist_spawn(self, spawn: SpawnMetric):
        """Persist a spawn to disk."""
        date = datetime.fromtimestamp(spawn.start_time).strftime("%Y-%m-%d")
        file_path = self.data_dir / f"spawns-{date}.jsonl"
        
        with open(file_path, 'a') as f:
            f.write(json.dumps(spawn.to_dict()) + "\n")
    
    def _load_data(self):
        """Load historical data from disk."""
        # Load recent task data (last 7 days)
        cutoff = datetime.now() - timedelta(days=7)
        
        for file_path in self.data_dir.glob("tasks-*.jsonl"):
            try:
                date_str = file_path.stem.replace("tasks-", "")
                file_date = datetime.strptime(date_str, "%Y-%m-%d")
                
                if file_date >= cutoff:
                    with open(file_path) as f:
                        for line in f:
                            try:
                                data = json.loads(line)
                                task = TaskMetric(**data)
                                self._tasks[task.task_id] = task
                                
                                # Rebuild building metrics
                                if task.building not in self._buildings:
                                    self._buildings[task.building] = BuildingMetrics(name=task.building)
                                self._buildings[task.building].add_task(task)
                            except Exception:
                                continue
            except Exception:
                continue
        
        # Load spawn data
        for file_path in self.data_dir.glob("spawns-*.jsonl"):
            try:
                with open(file_path) as f:
                    for line in f:
                        try:
                            data = json.loads(line)
                            spawn = SpawnMetric(**data)
                            self._spawns[spawn.spawn_id] = spawn
                        except Exception:
                            continue
            except Exception:
                continue
    
    def generate_daily_report(self, date: Optional[datetime] = None) -> Dict:
        """Generate a daily report."""
        if date is None:
            date = datetime.now()
        
        date_str = date.strftime("%Y-%m-%d")
        file_path = self.data_dir / f"tasks-{date_str}.jsonl"
        
        tasks = []
        if file_path.exists():
            with open(file_path) as f:
                for line in f:
                    try:
                        tasks.append(json.loads(line))
                    except Exception:
                        continue
        
        if not tasks:
            return {
                "date": date_str,
                "summary": "No activity recorded",
                "tasks_total": 0,
                "tasks_successful": 0,
                "tasks_failed": 0,
                "total_cost": 0.0,
                "buildings": {},
            }
        
        # Aggregate by building
        by_building = defaultdict(lambda: {"tasks": 0, "success": 0, "failed": 0, "cost": 0.0})
        for task in tasks:
            b = task.get("building", "unknown")
            by_building[b]["tasks"] += 1
            if task.get("success"):
                by_building[b]["success"] += 1
            else:
                by_building[b]["failed"] += 1
            by_building[b]["cost"] += task.get("cost", 0)
        
        total_tasks = len(tasks)
        successful = sum(1 for t in tasks if t.get("success"))
        failed = total_tasks - successful
        total_cost = sum(t.get("cost", 0) for t in tasks)
        
        # Hourly breakdown
        hourly = defaultdict(lambda: {"tasks": 0, "cost": 0.0})
        for task in tasks:
            hour = datetime.fromtimestamp(task.get("start_time", 0)).hour
            hourly[hour]["tasks"] += 1
            hourly[hour]["cost"] += task.get("cost", 0)
        
        return {
            "date": date_str,
            "summary": f"{total_tasks} tasks, ${total_cost:.4f} spent",
            "tasks_total": total_tasks,
            "tasks_successful": successful,
            "tasks_failed": failed,
            "success_rate": round(successful / total_tasks * 100, 2) if total_tasks > 0 else 100.0,
            "total_cost": round(total_cost, 4),
            "avg_cost_per_task": round(total_cost / total_tasks, 4) if total_tasks > 0 else 0.0,
            "buildings": dict(by_building),
            "hourly_breakdown": {f"{h:02d}:00": v for h, v in sorted(hourly.items())},
        }
    
    def generate_weekly_report(self, end_date: Optional[datetime] = None) -> Dict:
        """Generate a weekly report."""
        if end_date is None:
            end_date = datetime.now()
        
        start_date = end_date - timedelta(days=7)
        
        daily_reports = []
        current = start_date
        while current <= end_date:
            daily_reports.append(self.generate_daily_report(current))
            current += timedelta(days=1)
        
        # Aggregate
        total_tasks = sum(r["tasks_total"] for r in daily_reports)
        total_cost = sum(r["total_cost"] for r in daily_reports)
        total_successful = sum(r["tasks_successful"] for r in daily_reports)
        
        # Trend analysis
        tasks_by_day = [r["tasks_total"] for r in daily_reports]
        costs_by_day = [r["total_cost"] for r in daily_reports]
        
        return {
            "period": f"{start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}",
            "summary": f"{total_tasks} tasks, ${total_cost:.4f} spent over 7 days",
            "tasks_total": total_tasks,
            "tasks_successful": total_successful,
            "tasks_failed": sum(r["tasks_failed"] for r in daily_reports),
            "success_rate": round(total_successful / total_tasks * 100, 2) if total_tasks > 0 else 100.0,
            "total_cost": round(total_cost, 4),
            "avg_tasks_per_day": round(total_tasks / 7, 1),
            "avg_cost_per_day": round(total_cost / 7, 4),
            "daily_breakdown": daily_reports,
            "peak_day": max(daily_reports, key=lambda x: x["tasks_total"])["date"] if daily_reports else None,
        }


# Global singleton instance
_metrics_collector: Optional[MetricsCollector] = None


def get_metrics_collector() -> MetricsCollector:
    """Get the global metrics collector instance."""
    global _metrics_collector
    if _metrics_collector is None:
        _metrics_collector = MetricsCollector()
    return _metrics_collector


def track_task(building: str, task_type: str = "default"):
    """Decorator to track function execution as a task.
    
    Usage:
        @track_task("factory", "ticket_creation")
        def create_ticket(...):
            ...
    """
    def decorator(func: Callable) -> Callable:
        def wrapper(*args, **kwargs):
            collector = get_metrics_collector()
            task_id = collector.start_task(building, task_type)
            
            try:
                result = func(*args, **kwargs)
                collector.complete_task(task_id, success=True)
                return result
            except Exception as e:
                collector.complete_task(task_id, success=False, error=str(e))
                raise
        
        return wrapper
    return decorator


class MetricsContext:
    """Context manager for tracking task metrics.
    
    Usage:
        with MetricsContext("factory", "heavy_computation") as ctx:
            result = do_work()
            ctx.set_cost(0.05, model="claude-3-opus")
    """
    
    def __init__(self, building: str, task_type: str = "default",
                 metadata: Optional[Dict] = None):
        self.building = building
        self.task_type = task_type
        self.metadata = metadata or {}
        self.task_id: Optional[str] = None
        self.collector = get_metrics_collector()
    
    def __enter__(self):
        self.task_id = self.collector.start_task(
            self.building, self.task_type, self.metadata
        )
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        success = exc_type is None
        error = str(exc_val) if exc_val else None
        self.collector.complete_task(self.task_id, success=success, error=error)
        return False  # Don't suppress exceptions
    
    def set_cost(self, cost: float, model: Optional[str] = None,
                 provider: Optional[str] = None,
                 tokens_input: int = 0, tokens_output: int = 0):
        """Set cost information for this task."""
        if self.task_id and self.task_id in self.collector._active_tasks:
            task = self.collector._active_tasks[self.task_id]
            task.cost = cost
            task.tokens_input = tokens_input
            task.tokens_output = tokens_output
            
            if model:
                self.collector._cost_by_model[model] += cost
            if provider:
                self.collector._cost_by_provider[provider] += cost


if __name__ == "__main__":
    # Demo
    collector = MetricsCollector()
    
    # Simulate some tasks
    for i in range(5):
        task_id = collector.start_task("factory", "ticket_creation")
        time.sleep(0.1)
        collector.complete_task(
            task_id, 
            success=i < 4,
            cost=0.01 + (i * 0.005),
            model="claude-3-opus",
            tokens_input=1000,
            tokens_output=500
        )
    
    print("Building Metrics:")
    print(json.dumps(collector.get_building_metrics(), indent=2))
    
    print("\nCost Summary:")
    print(json.dumps(collector.get_cost_summary(), indent=2))
    
    print("\nEfficiency Metrics:")
    print(json.dumps(collector.get_efficiency_metrics(), indent=2))
    
    print("\nDaily Report:")
    print(json.dumps(collector.generate_daily_report(), indent=2))
