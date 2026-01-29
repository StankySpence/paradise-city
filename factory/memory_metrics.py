#!/usr/bin/env python3
"""
Memory Injection Metrics - Observability for the memory system.

Tracks query, injection, and reinforcement metrics.

Part of GitHub Issue #2: Integrate mid-workflow memory injection (PreSpawn hook)
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional
import json


@dataclass
class MemoryInjectionMetrics:
    """Metrics for memory injection performance."""

    timestamp: datetime = field(default_factory=datetime.now)

    # Query metrics
    queries_attempted: int = 0
    queries_successful: int = 0
    queries_failed: int = 0
    query_latency_ms: list[float] = field(default_factory=list)

    # Injection metrics
    tickets_injected: int = 0
    total_memories_injected: int = 0
    critical_memories_injected: int = 0

    # Reinforcement metrics
    memories_reinforced: int = 0
    reinforcement_ratings: dict[int, int] = field(
        default_factory=lambda: {1: 0, 2: 0, 3: 0, 4: 0}
    )


class MetricsCollector:
    """Collects memory injection metrics."""

    DEFAULT_DATA_DIR = (
        Path.home() / ".autonomous" / "paradise-city" / "factory" / "metrics"
    )

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = Path(data_dir) if data_dir else self.DEFAULT_DATA_DIR
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.metrics = MemoryInjectionMetrics()

    def record_query(self, latency_ms: float, success: bool, result_count: int = 0):
        """Record a memory query."""
        self.metrics.queries_attempted += 1
        self.metrics.query_latency_ms.append(latency_ms)

        if success:
            self.metrics.queries_successful += 1
        else:
            self.metrics.queries_failed += 1

    def record_injection(self, num_memories: int, num_critical: int):
        """Record memory injection into briefing."""
        self.metrics.tickets_injected += 1
        self.metrics.total_memories_injected += num_memories
        self.metrics.critical_memories_injected += num_critical

    def record_reinforcement(self, rating: int):
        """Record memory reinforcement."""
        self.metrics.memories_reinforced += 1
        if rating in self.metrics.reinforcement_ratings:
            self.metrics.reinforcement_ratings[rating] += 1

    def get_avg_latency(self) -> float:
        """Get average query latency in ms."""
        if not self.metrics.query_latency_ms:
            return 0.0
        return sum(self.metrics.query_latency_ms) / len(self.metrics.query_latency_ms)

    def get_avg_memories_per_ticket(self) -> float:
        """Get average memories injected per ticket."""
        if self.metrics.tickets_injected == 0:
            return 0.0
        return self.metrics.total_memories_injected / self.metrics.tickets_injected

    def save(self) -> Path:
        """Save metrics to disk."""
        timestamp = datetime.now().isoformat().replace(":", "-")
        path = self.data_dir / f"metrics-{timestamp}.json"

        latencies = self.metrics.query_latency_ms
        p95_latency = 0.0
        if latencies:
            sorted_latencies = sorted(latencies)
            p95_idx = max(0, int(len(sorted_latencies) * 0.95) - 1)
            p95_latency = sorted_latencies[p95_idx]

        data = {
            "timestamp": self.metrics.timestamp.isoformat(),
            "queries": {
                "attempted": self.metrics.queries_attempted,
                "successful": self.metrics.queries_successful,
                "failed": self.metrics.queries_failed,
                "latency_avg_ms": self.get_avg_latency(),
                "latency_p95_ms": p95_latency,
            },
            "injection": {
                "tickets_injected": self.metrics.tickets_injected,
                "total_memories_injected": self.metrics.total_memories_injected,
                "avg_memories_per_ticket": self.get_avg_memories_per_ticket(),
                "critical_total": self.metrics.critical_memories_injected,
            },
            "reinforcement": {
                "total_reinforced": self.metrics.memories_reinforced,
                "by_rating": self.metrics.reinforcement_ratings,
            },
        }

        path.write_text(json.dumps(data, indent=2))
        return path

    def to_dict(self) -> dict:
        """Get metrics as dictionary."""
        return {
            "queries": {
                "attempted": self.metrics.queries_attempted,
                "successful": self.metrics.queries_successful,
                "failed": self.metrics.queries_failed,
                "success_rate": (
                    self.metrics.queries_successful / max(self.metrics.queries_attempted, 1)
                ),
                "latency_avg_ms": self.get_avg_latency(),
            },
            "injection": {
                "tickets_injected": self.metrics.tickets_injected,
                "avg_memories_per_ticket": self.get_avg_memories_per_ticket(),
                "critical_total": self.metrics.critical_memories_injected,
            },
            "reinforcement": {
                "total_reinforced": self.metrics.memories_reinforced,
                "by_rating": self.metrics.reinforcement_ratings,
            },
        }


# Global metrics collector (singleton)
_metrics: Optional[MetricsCollector] = None


def get_metrics_collector() -> MetricsCollector:
    """Get or create global metrics collector."""
    global _metrics
    if _metrics is None:
        _metrics = MetricsCollector()
    return _metrics


def reset_metrics() -> None:
    """Reset the global metrics collector."""
    global _metrics
    _metrics = None


def print_metrics_summary():
    """Print summary of current metrics."""
    m = get_metrics_collector()
    data = m.to_dict()

    print(f"""
Memory Injection Metrics
========================

Queries:
  Attempted: {data['queries']['attempted']}
  Successful: {data['queries']['successful']}
  Failed: {data['queries']['failed']}
  Success Rate: {data['queries']['success_rate'] * 100:.1f}%
  Latency (ms): {data['queries']['latency_avg_ms']:.1f} avg

Injection:
  Tickets Injected: {data['injection']['tickets_injected']}
  Avg Memories/Ticket: {data['injection']['avg_memories_per_ticket']:.1f}
  Critical Memories: {data['injection']['critical_total']}

Reinforcement:
  Total Reinforced: {data['reinforcement']['total_reinforced']}
  By Rating: {data['reinforcement']['by_rating']}
""")


if __name__ == "__main__":
    print_metrics_summary()
