"""
Control Tower Protocol - Coordinator

The Coordinator oversees execution plan review and building coordination:
- Reviews all plans before execution (3-5 iterations)
- Coordinates multiple buildings
- Makes final quality decisions
- Can reject underperforming plans
- Integrates with Kiro for complex orchestration
- Supports async status updates for non-blocking operations
"""

import asyncio
import json
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Optional, TYPE_CHECKING

# Import performance profiling
try:
    from .performance import profile_function
except ImportError:
    # Fallback if performance module not available
    def profile_function(name=None):
        def decorator(func):
            return func
        return decorator

if TYPE_CHECKING:
    from controltower.planner import ExecutionPlan

MIN_ITERATIONS = 3
MAX_ITERATIONS = 5


class ReviewDecision(Enum):
    APPROVE = "approve"
    ITERATE = "iterate"
    REFIRE = "refire"
    REJECT = "reject"


@dataclass
class CoordinatorReview:
    decision: ReviewDecision
    reason: str
    suggestions: list[str]
    stations_to_involve: list[str]
    estimated_iterations_remaining: int
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()


class Coordinator:
    def __init__(self):
        self.active_plans = {}
        self.reviews = []
        self.quality_checks = []
        self._status_update_queue: asyncio.Queue = None
        self._status_update_task: Optional[asyncio.Task] = None
    
    async def _process_status_updates(self):
        """Background task to process status updates asynchronously."""
        while True:
            try:
                update = await self._status_update_queue.get()
                
                # Process the status update
                plan_id = update.get("plan_id")
                status = update.get("status")
                details = update.get("details", {})
                
                if plan_id in self.active_plans:
                    plan = self.active_plans[plan_id]
                    # Update plan status
                    if hasattr(plan, "status"):
                        plan.status = status
                    
                    # Log the update
                    print(f"[Coordinator] Status update for {plan_id}: {status}")
                
                self._status_update_queue.task_done()
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"[Coordinator] Error processing status update: {e}")
    
    def start_async_updates(self):
        """Start the async status update processor."""
        if self._status_update_queue is None:
            self._status_update_queue = asyncio.Queue()
        
        if self._status_update_task is None or self._status_update_task.done():
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            
            self._status_update_task = loop.create_task(self._process_status_updates())
    
    def stop_async_updates(self):
        """Stop the async status update processor."""
        if self._status_update_task and not self._status_update_task.done():
            self._status_update_task.cancel()
    
    def queue_status_update(self, plan_id: str, status: str, details: Optional[dict] = None):
        """
        Queue a status update for async processing.
        
        Args:
            plan_id: ID of the plan to update
            status: New status value
            details: Optional additional details
        """
        if self._status_update_queue is None:
            self.start_async_updates()
        
        update = {
            "plan_id": plan_id,
            "status": status,
            "details": details or {},
            "timestamp": datetime.now().isoformat(),
        }
        
        try:
            # Try to put in queue without blocking
            self._status_update_queue.put_nowait(update)
        except asyncio.QueueFull:
            print(f"[Coordinator] Warning: Status update queue full, dropping update for {plan_id}")
        except Exception as e:
            print(f"[Coordinator] Error queuing status update: {e}")

    @profile_function("coordinator.review_plan")
    def review_plan(self, plan: "ExecutionPlan") -> CoordinatorReview:
        """Review an ExecutionPlan and provide feedback."""
        suggestions = []
        stations = []
        current_iter = plan.current_iteration
        
        if current_iter < MIN_ITERATIONS:
            remaining = MIN_ITERATIONS - current_iter
            return CoordinatorReview(
                decision=ReviewDecision.ITERATE,
                reason=f"Need {remaining} more planning iterations",
                suggestions=["Continue refining the plan"],
                stations_to_involve=["coordinator"],
                estimated_iterations_remaining=remaining,
            )

        # Check goal
        if not plan.goal or len(plan.goal) < 10:  # Reduced from 20 to 10
            suggestions.append("Goal could be more detailed")
            stations.append("coordinator")

        # Check phases
        if not plan.phases:
            suggestions.append("Plan needs concrete phases")
            stations.append("coordinator")

        # Check stations
        if not plan.stations_needed:
            suggestions.append("Plan should identify which stations are needed")
            stations.append("coordinator")

        if not suggestions:
            return CoordinatorReview(
                decision=ReviewDecision.APPROVE,
                reason="Plan meets all quality standards",
                suggestions=[],
                stations_to_involve=plan.stations_needed,
                estimated_iterations_remaining=0,
            )

        if current_iter >= MAX_ITERATIONS:
            return CoordinatorReview(
                decision=ReviewDecision.APPROVE,
                reason="Approved with notes",
                suggestions=suggestions,
                stations_to_involve=stations,
                estimated_iterations_remaining=0,
            )

        return CoordinatorReview(
            decision=ReviewDecision.ITERATE,
            reason="Plan needs refinement",
            suggestions=suggestions,
            stations_to_involve=stations or ["coordinator"],
            estimated_iterations_remaining=min(2, MAX_ITERATIONS - current_iter),
        )

    def review_output(self, output: dict, station: str) -> CoordinatorReview:
        if output.get("errors"):
            return CoordinatorReview(
                decision=ReviewDecision.REFIRE,
                reason=f"Output has errors",
                suggestions=["Fix errors"],
                stations_to_involve=[station],
                estimated_iterations_remaining=1,
            )
        return CoordinatorReview(
            decision=ReviewDecision.APPROVE,
            reason="Output passes quality inspection",
            suggestions=[],
            stations_to_involve=[],
            estimated_iterations_remaining=0,
        )

    def coordinate_stations(self, plan: "ExecutionPlan", heat: str = "medium") -> list[dict]:
        """Coordinate station assignments for an ExecutionPlan."""
        assignments = []
        for i, phase in enumerate(plan.phases):
            assignments.append({
                "phase": i + 1,
                "name": phase.get("name", f"Phase {i+1}"),
                "station": self._phase_to_station(phase),
                "heat": heat,
            })
        return assignments

    @profile_function("coordinator.coordinate_buildings")
    def coordinate_buildings(self, plan: "ExecutionPlan") -> dict:
        """
        Coordinate which buildings are needed for an ExecutionPlan.
        
        Returns dict with:
        - primary_building: Main building for execution (usually Factory)
        - supporting_buildings: Other buildings that may be needed
        - coordination_notes: Notes about cross-building coordination
        """
        primary = "factory"
        supporting = []
        notes = []
        
        # Analyze phases to determine building needs
        for phase in plan.phases:
            phase_text = f"{phase.get('name', '')} {phase.get('description', '')}".lower()
            
            # Check for test track needs
            if any(word in phase_text for word in ["test", "verify", "validate", "check"]):
                if "testtrack" not in supporting:
                    supporting.append("testtrack")
                    notes.append("Test Track needed for verification phases")
            
            # Check for repair shop needs
            if any(word in phase_text for word in ["fix", "debug", "repair", "diagnose"]):
                if "repairshop" not in supporting:
                    supporting.append("repairshop")
                    notes.append("Repair Shop may be needed for debugging")
            
            # Check for library needs
            if any(word in phase_text for word in ["research", "document", "learn", "study"]):
                if "library" not in supporting:
                    supporting.append("library")
                    notes.append("Library needed for research phases")
        
        return {
            "primary_building": primary,
            "supporting_buildings": supporting,
            "coordination_notes": notes,
            "total_buildings": 1 + len(supporting),
        }

    @profile_function("coordinator.allocate_resources")
    def allocate_resources(self, plan: "ExecutionPlan") -> dict:
        """
        Allocate resources (time, cost, tokens) for an ExecutionPlan.
        
        Returns dict with:
        - estimated_time_minutes: Total estimated time
        - estimated_cost_dollars: Total estimated cost
        - estimated_tokens: Total estimated tokens
        - resource_breakdown: Per-phase breakdown
        """
        # Base estimates per phase
        BASE_TIME_PER_PHASE = 5  # minutes
        BASE_COST_PER_MINUTE = 0.03  # dollars
        BASE_TOKENS_PER_PHASE = 2000
        
        total_time = 0
        total_cost = 0.0
        total_tokens = 0
        breakdown = []
        
        for i, phase in enumerate(plan.phases):
            # Estimate based on phase complexity
            phase_text = f"{phase.get('name', '')} {phase.get('description', '')}".lower()
            
            # Complexity multiplier
            multiplier = 1.0
            if any(word in phase_text for word in ["complex", "advanced", "integrate"]):
                multiplier = 2.0
            elif any(word in phase_text for word in ["simple", "basic", "quick"]):
                multiplier = 0.5
            
            phase_time = int(BASE_TIME_PER_PHASE * multiplier)
            phase_cost = round(phase_time * BASE_COST_PER_MINUTE, 2)
            phase_tokens = int(BASE_TOKENS_PER_PHASE * multiplier)
            
            total_time += phase_time
            total_cost += phase_cost
            total_tokens += phase_tokens
            
            breakdown.append({
                "phase": i + 1,
                "name": phase.get("name", f"Phase {i+1}"),
                "estimated_time_minutes": phase_time,
                "estimated_cost_dollars": phase_cost,
                "estimated_tokens": phase_tokens,
            })
        
        return {
            "estimated_time_minutes": total_time,
            "estimated_cost_dollars": round(total_cost, 2),
            "estimated_tokens": total_tokens,
            "resource_breakdown": breakdown,
            "allocation_notes": [
                f"Total phases: {len(plan.phases)}",
                f"Average time per phase: {total_time // len(plan.phases) if plan.phases else 0} minutes",
            ],
        }

    def _phase_to_station(self, phase: dict) -> str:
        combined = f"{phase.get('name', '')} {phase.get('description', '')}".lower()
        if any(w in combined for w in ["test", "verify"]):
            return "verifier"
        if any(w in combined for w in ["research", "find"]):
            return "researcher"
        if any(w in combined for w in ["plan", "design"]):
            return "coordinator"
        return "builder"


_coordinator = None

def get_coordinator() -> Coordinator:
    global _coordinator
    if _coordinator is None:
        _coordinator = Coordinator()
    return _coordinator


if __name__ == "__main__":
    print("Coordinator ready for service")
