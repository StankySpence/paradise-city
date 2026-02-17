#!/usr/bin/env python3
"""Paradise City Metrics Integration - Auto-wire metrics collection.

Provides decorators and utilities for automatically tracking metrics
across all Paradise City buildings.
"""

import functools
import time
from typing import Optional, Dict, Any, Callable

from gus.metrics import get_metrics_collector, MetricsContext


class BuildingMetricsMixin:
    """Mixin class for buildings to add metrics tracking.
    
    Usage:
        class MyBuilding(BuildingMetricsMixin):
            def __init__(self):
                super().__init__("my_building")
            
            @self.track_task("process_item")
            def process_item(self, item):
                ...
    """
    
    def __init__(self, building_name: str):
        self.building_name = building_name
        self.collector = get_metrics_collector()
    
    def track_task(self, task_type: str = "default"):
        """Decorator to track method execution."""
        def decorator(func: Callable) -> Callable:
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                task_id = self.collector.start_task(
                    self.building_name, 
                    task_type,
                    metadata={"method": func.__name__}
                )
                
                try:
                    result = func(*args, **kwargs)
                    self.collector.complete_task(task_id, success=True)
                    return result
                except Exception as e:
                    self.collector.complete_task(
                        task_id, 
                        success=False, 
                        error=str(e)
                    )
                    raise
            
            return wrapper
        return decorator
    
    def track_with_context(self, task_type: str = "default", 
                          metadata: Optional[Dict] = None):
        """Get a metrics context manager for tracking."""
        return MetricsContext(
            self.building_name, 
            task_type, 
            metadata or {}
        )


def instrument_factory(factory_class):
    """Instrument a Factory class with metrics tracking.
    
    Automatically tracks ticket creation and execution.
    """
    original_create = factory_class.create_ticket if hasattr(factory_class, 'create_ticket') else None
    original_execute = factory_class.execute_ticket if hasattr(factory_class, 'execute_ticket') else None
    
    collector = get_metrics_collector()
    
    @functools.wraps(original_create or (lambda *a, **k: None))
    def tracked_create(self, *args, **kwargs):
        task_id = collector.start_task("factory", "create_ticket")
        try:
            result = (original_create or (lambda *a, **k: None))(self, *args, **kwargs)
            collector.complete_task(task_id, success=True)
            return result
        except Exception as e:
            collector.complete_task(task_id, success=False, error=str(e))
            raise
    
    @functools.wraps(original_execute or (lambda *a, **k: None))
    def tracked_execute(self, *args, **kwargs):
        task_id = collector.start_task("factory", "execute_ticket")
        start = time.time()
        
        try:
            result = (original_execute or (lambda *a, **k: None))(self, *args, **kwargs)
            duration = time.time() - start
            
            # Extract cost info if available
            cost = getattr(result, 'cost', 0) if result else 0
            
            collector.complete_task(
                task_id, 
                success=getattr(result, 'success', True) if result else True,
                cost=cost
            )
            return result
        except Exception as e:
            collector.complete_task(task_id, success=False, error=str(e))
            raise
    
    if original_create:
        factory_class.create_ticket = tracked_create
    if original_execute:
        factory_class.execute_ticket = tracked_execute
    
    return factory_class


def instrument_library(library_class):
    """Instrument a Library class with metrics tracking."""
    original_research = library_class.research if hasattr(library_class, 'research') else None
    
    collector = get_metrics_collector()
    
    @functools.wraps(original_research or (lambda *a, **k: None))
    def tracked_research(self, *args, **kwargs):
        task_id = collector.start_task("library", "research")
        start = time.time()
        
        try:
            result = (original_research or (lambda *a, **k: None))(self, *args, **kwargs)
            duration = time.time() - start
            
            collector.complete_task(task_id, success=True)
            return result
        except Exception as e:
            collector.complete_task(task_id, success=False, error=str(e))
            raise
    
    if original_research:
        library_class.research = tracked_research
    
    return library_class


def track_api_call(building: str, model: Optional[str] = None, 
                   provider: Optional[str] = None):
    """Decorator to track API calls with cost information.
    
    Usage:
        @track_api_call("factory", model="claude-3-opus", provider="anthropic")
        def call_llm(prompt):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            collector = get_metrics_collector()
            task_id = collector.start_task(building, f"api_call_{model or 'unknown'}")
            start = time.time()
            
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start
                
                # Try to extract cost from result
                cost = 0.0
                tokens_input = 0
                tokens_output = 0
                
                if isinstance(result, dict):
                    cost = result.get('cost', 0)
                    tokens_input = result.get('tokens_input', 0)
                    tokens_output = result.get('tokens_output', 0)
                
                collector.complete_task(
                    task_id,
                    success=True,
                    cost=cost,
                    model=model,
                    provider=provider,
                    tokens_input=tokens_input,
                    tokens_output=tokens_output
                )
                
                return result
            except Exception as e:
                collector.complete_task(task_id, success=False, error=str(e))
                raise
        
        return wrapper
    return decorator


def setup_auto_instrumentation():
    """Set up automatic instrumentation for all Paradise City buildings.
    
    This should be called once at startup to enable metrics collection
    across all buildings automatically.
    """
    collector = get_metrics_collector()
    
    # Import and instrument known buildings
    try:
        from factory import Orchestrator
        instrument_factory(Orchestrator)
        print("✅ Factory instrumented")
    except ImportError:
        pass
    
    try:
        from library import Library
        instrument_library(Library)
        print("✅ Library instrumented")
    except ImportError:
        pass
    
    print("✅ Auto-instrumentation complete")
    return collector


def get_building_health_summary() -> Dict[str, Any]:
    """Get a quick health summary of all buildings."""
    collector = get_metrics_collector()
    
    building_metrics = collector.get_building_metrics()
    efficiency = collector.get_efficiency_metrics()
    
    summary = {
        "healthy_buildings": 0,
        "warning_buildings": 0,
        "critical_buildings": 0,
        "total_cost_today": 0.0,
        "buildings": {},
    }
    
    for name, metrics in building_metrics.items():
        success_rate = metrics.get("success_rate", 100)
        total_cost = metrics.get("total_cost", 0)
        
        if success_rate >= 95:
            status = "healthy"
            summary["healthy_buildings"] += 1
        elif success_rate >= 80:
            status = "warning"
            summary["warning_buildings"] += 1
        else:
            status = "critical"
            summary["critical_buildings"] += 1
        
        summary["total_cost_today"] += total_cost
        
        summary["buildings"][name] = {
            "status": status,
            "success_rate": success_rate,
            "tasks_today": metrics.get("tasks_total", 0),
            "cost_today": total_cost,
        }
    
    return summary


def print_health_dashboard():
    """Print a health dashboard to the console."""
    summary = get_building_health_summary()
    
    print("\n" + "=" * 70)
    print("🏙️  PARADISE CITY BUILDING HEALTH DASHBOARD")
    print("=" * 70)
    print(f"\nOverall Status:")
    print(f"  🟢 Healthy:   {summary['healthy_buildings']} buildings")
    print(f"  🟡 Warning:   {summary['warning_buildings']} buildings")
    print(f"  🔴 Critical:  {summary['critical_buildings']} buildings")
    print(f"\n💰 Total Cost Today: ${summary['total_cost_today']:.4f}")
    print("\nBuilding Details:")
    print("-" * 70)
    
    for name, data in sorted(summary["buildings"].items()):
        status_emoji = {"healthy": "🟢", "warning": "🟡", "critical": "🔴"}.get(
            data["status"], "⚪"
        )
        print(f"  {status_emoji} {name:<20} {data['success_rate']:>6.1f}%  "
              f"{data['tasks_today']:>4} tasks  ${data['cost_today']:>.4f}")
    
    print("=" * 70 + "\n")


if __name__ == "__main__":
    # Demo
    print_health_dashboard()
