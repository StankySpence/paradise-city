#!/usr/bin/env python3
"""
Control Tower Performance Profiling

Utilities for profiling and optimizing hot paths in Control Tower.
Provides decorators and context managers for timing critical operations.
"""

import functools
import json
import time
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional


# Configuration
CONTROLTOWER_ROOT = Path.home() / ".autonomous" / "paradise-city" / "controltower"
PROFILE_LOG = CONTROLTOWER_ROOT / "performance.jsonl"


@dataclass
class PerformanceMetric:
    """A single performance measurement."""
    operation: str
    duration_ms: float
    timestamp: str
    context: dict = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        return {
            "operation": self.operation,
            "duration_ms": self.duration_ms,
            "timestamp": self.timestamp,
            "context": self.context,
        }


class PerformanceProfiler:
    """Collects and analyzes performance metrics."""
    
    def __init__(self):
        self.metrics: list[PerformanceMetric] = []
        self.operation_stats: dict[str, list[float]] = defaultdict(list)
        PROFILE_LOG.parent.mkdir(parents=True, exist_ok=True)
    
    def record(self, operation: str, duration_ms: float, context: Optional[dict] = None):
        """Record a performance metric."""
        metric = PerformanceMetric(
            operation=operation,
            duration_ms=duration_ms,
            timestamp=datetime.now().isoformat(),
            context=context or {},
        )
        
        self.metrics.append(metric)
        self.operation_stats[operation].append(duration_ms)
        
        # Write to log file
        with open(PROFILE_LOG, "a") as f:
            f.write(json.dumps(metric.to_dict()) + "\n")
    
    def get_stats(self, operation: Optional[str] = None) -> dict:
        """Get statistics for operations."""
        if operation:
            durations = self.operation_stats.get(operation, [])
            if not durations:
                return {}
            
            return {
                "operation": operation,
                "count": len(durations),
                "min_ms": min(durations),
                "max_ms": max(durations),
                "avg_ms": sum(durations) / len(durations),
                "total_ms": sum(durations),
            }
        
        # Return stats for all operations
        stats = {}
        for op, durations in self.operation_stats.items():
            stats[op] = {
                "count": len(durations),
                "min_ms": min(durations),
                "max_ms": max(durations),
                "avg_ms": sum(durations) / len(durations),
                "total_ms": sum(durations),
            }
        
        return stats
    
    def get_hot_paths(self, top_n: int = 10) -> list[tuple[str, dict]]:
        """Get the top N operations by total time."""
        stats = self.get_stats()
        sorted_ops = sorted(
            stats.items(),
            key=lambda x: x[1]["total_ms"],
            reverse=True
        )
        return sorted_ops[:top_n]
    
    def clear(self):
        """Clear collected metrics."""
        self.metrics.clear()
        self.operation_stats.clear()


# Global profiler instance
_profiler = PerformanceProfiler()


def get_profiler() -> PerformanceProfiler:
    """Get the global profiler instance."""
    return _profiler


@contextmanager
def profile(operation: str, context: Optional[dict] = None):
    """
    Context manager for profiling a code block.
    
    Usage:
        with profile("route_work"):
            result = router.route_work(description)
    """
    start = time.perf_counter()
    try:
        yield
    finally:
        duration_ms = (time.perf_counter() - start) * 1000
        _profiler.record(operation, duration_ms, context)


def profile_function(operation: Optional[str] = None):
    """
    Decorator for profiling a function.
    
    Usage:
        @profile_function("route_work")
        def route_work(self, description):
            ...
    """
    def decorator(func: Callable) -> Callable:
        op_name = operation or f"{func.__module__}.{func.__name__}"
        
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            with profile(op_name):
                return func(*args, **kwargs)
        
        return wrapper
    
    return decorator


def optimize_hot_path(threshold_ms: float = 100):
    """
    Decorator that logs a warning if a function exceeds a time threshold.
    
    Usage:
        @optimize_hot_path(threshold_ms=50)
        def slow_function():
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            result = func(*args, **kwargs)
            duration_ms = (time.perf_counter() - start) * 1000
            
            if duration_ms > threshold_ms:
                print(f"[Performance] {func.__name__} took {duration_ms:.2f}ms "
                      f"(threshold: {threshold_ms}ms)")
            
            return result
        
        return wrapper
    
    return decorator


# CLI
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Control Tower Performance Profiler")
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    # stats command
    stats_parser = subparsers.add_parser("stats", help="Show performance statistics")
    stats_parser.add_argument("--operation", "-o", help="Specific operation to analyze")
    stats_parser.add_argument("--json", action="store_true", help="Output as JSON")
    
    # hot-paths command
    hot_parser = subparsers.add_parser("hot-paths", help="Show hot paths")
    hot_parser.add_argument("--top", "-n", type=int, default=10, help="Number of top paths")
    
    # clear command
    subparsers.add_parser("clear", help="Clear performance metrics")
    
    args = parser.parse_args()
    profiler = get_profiler()
    
    if args.command == "stats":
        stats = profiler.get_stats(args.operation)
        
        if args.json:
            print(json.dumps(stats, indent=2))
        else:
            if args.operation:
                if stats:
                    print(f"Statistics for {args.operation}:")
                    print(f"  Count: {stats['count']}")
                    print(f"  Min: {stats['min_ms']:.2f}ms")
                    print(f"  Max: {stats['max_ms']:.2f}ms")
                    print(f"  Avg: {stats['avg_ms']:.2f}ms")
                    print(f"  Total: {stats['total_ms']:.2f}ms")
                else:
                    print(f"No data for operation: {args.operation}")
            else:
                print("Performance Statistics:")
                print("-" * 60)
                for op, op_stats in stats.items():
                    print(f"{op}:")
                    print(f"  Count: {op_stats['count']}, "
                          f"Avg: {op_stats['avg_ms']:.2f}ms, "
                          f"Total: {op_stats['total_ms']:.2f}ms")
    
    elif args.command == "hot-paths":
        hot_paths = profiler.get_hot_paths(args.top)
        
        if hot_paths:
            print(f"Top {len(hot_paths)} Hot Paths (by total time):")
            print("-" * 60)
            for i, (op, stats) in enumerate(hot_paths, 1):
                print(f"{i}. {op}")
                print(f"   Total: {stats['total_ms']:.2f}ms, "
                      f"Count: {stats['count']}, "
                      f"Avg: {stats['avg_ms']:.2f}ms")
        else:
            print("No performance data collected yet")
    
    elif args.command == "clear":
        profiler.clear()
        print("Performance metrics cleared")
