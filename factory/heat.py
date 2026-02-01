#!/usr/bin/env python3
"""
Factory Heat Management System

Routes tasks to appropriate AI models based on station "heat level" -
how busy/complex a station is. Low heat = cheaper models, high heat = powerful models.

Usage:
    python heat.py status                      # Show all station heat
    python heat.py status --station builder    # Show specific station
    python heat.py model --station builder     # Get recommended model
    python heat.py simulate --station builder --load 0.8
    python heat.py record --station builder --activity "ticket_complete"
"""

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Optional


# Configuration
FACTORY_ROOT = Path.home() / ".autonomous" / "factory"
CONFIG_DIR = Path(__file__).parent / "config"
ACTIVITY_LOG = FACTORY_ROOT / "heat" / "activity.jsonl"


class HeatLevel(Enum):
    LOW = "low"          # < 30% capacity
    MEDIUM = "medium"    # 30-70% capacity
    HIGH = "high"        # > 70% capacity
    CRITICAL = "critical"  # > 90% or backlog


# Model mapping by heat level and task type
MODEL_MAP = {
    HeatLevel.LOW: {
        "general": "haiku",
        "code": "haiku",
        "research": "haiku"
    },
    HeatLevel.MEDIUM: {
        "general": "sonnet",
        "code": "sonnet",
        "research": "sonnet"
    },
    HeatLevel.HIGH: {
        "general": "opus",
        "code": "sonnet",  # Code still uses sonnet (cost)
        "research": "opus"
    },
    HeatLevel.CRITICAL: {
        "general": "opus",
        "code": "opus",
        "research": "opus"
    }
}


@dataclass
class HeatConfig:
    """Heat configuration loaded from config/heat.json."""
    low_max: float = 0.3
    medium_max: float = 0.7
    high_max: float = 0.9

    # Weights for heat calculation factors
    weight_active_tickets: float = 0.4
    weight_pending_passes: float = 0.2
    weight_failure_rate: float = 0.2
    weight_queue_time: float = 0.2

    # Model costs for reporting
    model_costs: dict = field(default_factory=lambda: {
        "haiku": 0.01,
        "sonnet": 0.10,
        "opus": 0.50
    })

    @classmethod
    def load(cls, config_path: Optional[Path] = None) -> "HeatConfig":
        path = config_path or (CONFIG_DIR / "heat.json")
        if path.exists():
            data = json.loads(path.read_text())
            thresholds = data.get("thresholds", {})
            weights = data.get("weights", {})
            return cls(
                low_max=thresholds.get("low_max", 0.3),
                medium_max=thresholds.get("medium_max", 0.7),
                high_max=thresholds.get("high_max", 0.9),
                weight_active_tickets=weights.get("active_tickets", 0.4),
                weight_pending_passes=weights.get("pending_passes", 0.2),
                weight_failure_rate=weights.get("failure_rate", 0.2),
                weight_queue_time=weights.get("queue_time", 0.2),
                model_costs=data.get("model_costs", {
                    "haiku": 0.01,
                    "sonnet": 0.10,
                    "opus": 0.50
                })
            )
        return cls()


@dataclass
class StationMetrics:
    """Metrics for a single station."""
    station: str
    active_tickets: int = 0
    pending_passes: int = 0
    recent_failures: int = 0
    recent_completions: int = 0
    avg_queue_time_seconds: float = 0.0
    capacity: int = 5  # Default workers capacity

    @property
    def failure_rate(self) -> float:
        total = self.recent_failures + self.recent_completions
        return self.recent_failures / total if total > 0 else 0.0

    @property
    def utilization(self) -> float:
        """Calculate utilization as fraction of capacity."""
        if self.capacity == 0:
            return 1.0  # No capacity = fully utilized
        return min(1.0, self.active_tickets / self.capacity)


class HeatManager:
    """Manages heat levels for factory stations."""

    def __init__(self, config_path: Optional[Path] = None):
        self.config = HeatConfig.load(config_path)
        self._load_stations()
        self._ensure_dirs()

    def _ensure_dirs(self):
        """Create required directories."""
        (FACTORY_ROOT / "heat").mkdir(parents=True, exist_ok=True)
        (FACTORY_ROOT / "tickets" / "active").mkdir(parents=True, exist_ok=True)
        (FACTORY_ROOT / "passes" / "pending").mkdir(parents=True, exist_ok=True)
        (FACTORY_ROOT / "plates" / "failed").mkdir(parents=True, exist_ok=True)
        (FACTORY_ROOT / "plates" / "success").mkdir(parents=True, exist_ok=True)

    def _load_stations(self):
        """Load station configurations."""
        stations_path = CONFIG_DIR / "stations.json"
        if stations_path.exists():
            data = json.loads(stations_path.read_text())
            self.stations = data.get("stations", {})
        else:
            self.stations = {
                "dispatcher": {"workers": 0, "thinkers": 1},
                "builder": {"workers": 5, "thinkers": 2},
                "researcher": {"workers": 3, "thinkers": 2},
                "verifier": {"workers": 3, "thinkers": 2},
                "integrator": {"workers": 2, "thinkers": 1},
            }

    def _get_station_capacity(self, station: str) -> int:
        """Get worker capacity for a station."""
        station_config = self.stations.get(station, {})
        return station_config.get("workers", 5) + station_config.get("thinkers", 0)

    def _count_active_tickets(self, station: str) -> int:
        """Count active tickets for a station."""
        active_dir = FACTORY_ROOT / "tickets" / "active"
        count = 0
        if active_dir.exists():
            for ticket_file in active_dir.glob("*.json"):
                try:
                    data = json.loads(ticket_file.read_text())
                    if data.get("station") == station:
                        count += 1
                except (json.JSONDecodeError, KeyError):
                    continue
        return count

    def _count_pending_passes(self, station: str) -> int:
        """Count pending passes awaiting this station."""
        pending_dir = FACTORY_ROOT / "passes" / "pending"
        count = 0
        if pending_dir.exists():
            for pass_file in pending_dir.glob("*.json"):
                try:
                    data = json.loads(pass_file.read_text())
                    # Count if this station is the requesting station
                    if data.get("requesting_station") == station:
                        count += 1
                except (json.JSONDecodeError, KeyError):
                    continue
        return count

    def _get_failure_stats(self, station: str, hours: int = 1) -> tuple[int, int]:
        """Get recent failure and completion counts for a station."""
        cutoff = datetime.now() - timedelta(hours=hours)
        failures = 0
        completions = 0

        # Count failures
        failed_dir = FACTORY_ROOT / "plates" / "failed"
        if failed_dir.exists():
            for plate_file in failed_dir.glob("*.json"):
                try:
                    data = json.loads(plate_file.read_text())
                    if data.get("station") == station:
                        completed_at = data.get("completed_at")
                        if completed_at:
                            completed_time = datetime.fromisoformat(completed_at)
                            if completed_time > cutoff:
                                failures += 1
                except (json.JSONDecodeError, KeyError):
                    continue

        # Count successes
        success_dir = FACTORY_ROOT / "plates" / "success"
        if success_dir.exists():
            for plate_file in success_dir.glob("*.json"):
                try:
                    data = json.loads(plate_file.read_text())
                    if data.get("station") == station:
                        completed_at = data.get("completed_at")
                        if completed_at:
                            completed_time = datetime.fromisoformat(completed_at)
                            if completed_time > cutoff:
                                completions += 1
                except (json.JSONDecodeError, KeyError):
                    continue

        return failures, completions

    def _get_avg_queue_time(self, station: str) -> float:
        """Get average queue time in seconds for recent tickets."""
        active_dir = FACTORY_ROOT / "tickets" / "active"
        queue_times = []

        if active_dir.exists():
            for ticket_file in active_dir.glob("*.json"):
                try:
                    data = json.loads(ticket_file.read_text())
                    if data.get("station") == station:
                        created = data.get("created_at")
                        started = data.get("started_at")
                        if created and started:
                            created_time = datetime.fromisoformat(created)
                            started_time = datetime.fromisoformat(started)
                            queue_time = (started_time - created_time).total_seconds()
                            queue_times.append(queue_time)
                except (json.JSONDecodeError, KeyError):
                    continue

        return sum(queue_times) / len(queue_times) if queue_times else 0.0

    def _get_station_metrics(self, station: str) -> StationMetrics:
        """Gather all metrics for a station."""
        failures, completions = self._get_failure_stats(station)
        return StationMetrics(
            station=station,
            active_tickets=self._count_active_tickets(station),
            pending_passes=self._count_pending_passes(station),
            recent_failures=failures,
            recent_completions=completions,
            avg_queue_time_seconds=self._get_avg_queue_time(station),
            capacity=self._get_station_capacity(station),
        )

    def _calculate_heat_score(self, metrics: StationMetrics) -> float:
        """Calculate heat score (0.0 to 1.0) from station metrics."""
        c = self.config

        # Normalize each factor to 0-1 range
        utilization = metrics.utilization

        # Pending passes normalized against capacity
        pass_factor = min(1.0, metrics.pending_passes / max(1, metrics.capacity))

        # Failure rate is already 0-1
        failure_factor = metrics.failure_rate

        # Queue time normalized (assume 300 seconds = 5 min is "full" queue)
        queue_factor = min(1.0, metrics.avg_queue_time_seconds / 300)

        # Weighted combination
        score = (
            c.weight_active_tickets * utilization +
            c.weight_pending_passes * pass_factor +
            c.weight_failure_rate * failure_factor +
            c.weight_queue_time * queue_factor
        )

        return min(1.0, score)

    def _score_to_heat_level(self, score: float) -> HeatLevel:
        """Convert numeric score to heat level."""
        c = self.config
        if score < c.low_max:
            return HeatLevel.LOW
        elif score < c.medium_max:
            return HeatLevel.MEDIUM
        elif score < c.high_max:
            return HeatLevel.HIGH
        else:
            return HeatLevel.CRITICAL

    def get_heat(self, station: str) -> HeatLevel:
        """Get current heat level for station."""
        metrics = self._get_station_metrics(station)
        score = self._calculate_heat_score(metrics)
        return self._score_to_heat_level(score)

    def get_heat_score(self, station: str) -> float:
        """Get raw heat score for station (0.0 to 1.0)."""
        metrics = self._get_station_metrics(station)
        return self._calculate_heat_score(metrics)

    def record_activity(self, station: str, activity: str, cost: float = 0.0) -> None:
        """Record station activity for heat calculation."""
        entry = {
            "station": station,
            "activity": activity,
            "cost": cost,
            "timestamp": datetime.now().isoformat(),
        }

        ACTIVITY_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(ACTIVITY_LOG, "a") as f:
            f.write(json.dumps(entry) + "\n")

    def get_model_for_heat(self, heat: HeatLevel, task_type: str = "general") -> str:
        """Map heat level to model."""
        task_map = MODEL_MAP.get(heat, MODEL_MAP[HeatLevel.MEDIUM])
        return task_map.get(task_type, task_map["general"])

    def get_model_for_station(self, station: str, task_type: str = "general") -> str:
        """Get recommended model for a station based on current heat."""
        heat = self.get_heat(station)
        return self.get_model_for_heat(heat, task_type)

    def status(self) -> dict:
        """Return heat levels for all stations."""
        result = {}
        for station in self.stations:
            metrics = self._get_station_metrics(station)
            score = self._calculate_heat_score(metrics)
            heat = self._score_to_heat_level(score)
            model = self.get_model_for_heat(heat)

            result[station] = {
                "heat": heat.value,
                "score": round(score, 3),
                "model": model,
                "metrics": {
                    "active_tickets": metrics.active_tickets,
                    "pending_passes": metrics.pending_passes,
                    "failure_rate": round(metrics.failure_rate, 3),
                    "avg_queue_time_seconds": round(metrics.avg_queue_time_seconds, 1),
                    "capacity": metrics.capacity,
                    "utilization": round(metrics.utilization, 3),
                }
            }
        return result

    def simulate(self, station: str, load: float) -> dict:
        """Simulate heat level for testing."""
        # Create synthetic metrics based on load
        capacity = self._get_station_capacity(station)
        metrics = StationMetrics(
            station=station,
            active_tickets=int(load * capacity),
            pending_passes=int(load * capacity * 0.5),
            recent_failures=int(load * 2),
            recent_completions=int(10 - load * 5),
            avg_queue_time_seconds=load * 300,
            capacity=capacity,
        )

        score = self._calculate_heat_score(metrics)
        heat = self._score_to_heat_level(score)
        model = self.get_model_for_heat(heat)

        result = {
            "station": station,
            "simulated_load": load,
            "heat": heat.value,
            "score": round(score, 3),
            "model": model,
            "cost_per_task": self.config.model_costs.get(model, 0.0),
        }

        # If critical, add dispatcher notification flag
        if heat == HeatLevel.CRITICAL:
            result["dispatcher_notification"] = True
            result["reason"] = f"Station {station} at CRITICAL heat ({score:.0%})"

        return result


# CLI
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Factory Heat Management")
    subparsers = parser.add_subparsers(dest="command")

    # status command
    status_parser = subparsers.add_parser("status", help="Show heat status")
    status_parser.add_argument("--station", "-s", help="Specific station")
    status_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # model command
    model_parser = subparsers.add_parser("model", help="Get recommended model")
    model_parser.add_argument("--station", "-s", required=True, help="Station name")
    model_parser.add_argument("--task", "-t", default="general",
                             choices=["general", "code", "research"],
                             help="Task type")

    # simulate command
    sim_parser = subparsers.add_parser("simulate", help="Simulate heat level")
    sim_parser.add_argument("--station", "-s", required=True, help="Station name")
    sim_parser.add_argument("--load", "-l", type=float, required=True,
                           help="Load factor (0.0 to 1.0)")

    # record command
    record_parser = subparsers.add_parser("record", help="Record activity")
    record_parser.add_argument("--station", "-s", required=True, help="Station name")
    record_parser.add_argument("--activity", "-a", required=True, help="Activity type")
    record_parser.add_argument("--cost", "-c", type=float, default=0.0, help="Cost in dollars")

    args = parser.parse_args()
    hm = HeatManager()

    if args.command == "status":
        status = hm.status()

        if args.station:
            if args.station not in status:
                print(f"Unknown station: {args.station}")
                print(f"Available: {', '.join(status.keys())}")
                exit(1)
            status = {args.station: status[args.station]}

        if args.json:
            print(json.dumps(status, indent=2))
        else:
            for station, data in status.items():
                heat = data["heat"].upper()
                score = data["score"]
                model = data["model"]
                metrics = data["metrics"]

                # Color heat level
                if heat == "LOW":
                    heat_display = f"\033[32m{heat}\033[0m"  # Green
                elif heat == "MEDIUM":
                    heat_display = f"\033[33m{heat}\033[0m"  # Yellow
                elif heat == "HIGH":
                    heat_display = f"\033[91m{heat}\033[0m"  # Light red
                else:
                    heat_display = f"\033[31m{heat}\033[0m"  # Red

                print(f"{station}: {heat_display} (score: {score:.1%}) -> model: {model}")
                if metrics["active_tickets"] > 0 or metrics["pending_passes"] > 0:
                    print(f"  tickets: {metrics['active_tickets']}, "
                          f"passes: {metrics['pending_passes']}, "
                          f"util: {metrics['utilization']:.0%}")

    elif args.command == "model":
        model = hm.get_model_for_station(args.station, args.task)
        heat = hm.get_heat(args.station)
        print(f"{model} (heat: {heat.value})")

    elif args.command == "simulate":
        if not 0.0 <= args.load <= 1.0:
            print("Load must be between 0.0 and 1.0")
            exit(1)

        result = hm.simulate(args.station, args.load)
        heat = result["heat"].upper()

        # Color heat level
        if heat == "LOW":
            heat_display = f"\033[32m{heat}\033[0m"
        elif heat == "MEDIUM":
            heat_display = f"\033[33m{heat}\033[0m"
        elif heat == "HIGH":
            heat_display = f"\033[91m{heat}\033[0m"
        else:
            heat_display = f"\033[31m{heat}\033[0m"

        print(f"{args.station}: {heat_display} -> recommended model: {result['model']}")
        print(f"  cost per task: ${result['cost_per_task']:.2f}")

        if result.get("dispatcher_notification"):
            print(f"  DISPATCHER ALERT: {result['reason']}")

    elif args.command == "record":
        hm.record_activity(args.station, args.activity, args.cost)
        print(f"Recorded: {args.activity} at {args.station}")
        if args.cost > 0:
            print(f"  cost: ${args.cost:.2f}")

    else:
        parser.print_help()
