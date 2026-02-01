"""
Factory Protocol - Supervisor

The Factory Supervisor oversees the entire factory operation:
- Reviews all plans before execution (3-5 iterations)
- Coordinates multiple stations
- Makes final quality decisions
- Can terminate underperforming workers
- Integrates with Kiro for complex orchestration
"""

import json
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable

MIN_ITERATIONS = 3
MAX_ITERATIONS = 5


class ReviewDecision(Enum):
    APPROVE = "approve"
    ITERATE = "iterate"
    REDO = "redo"
    REJECT = "reject"


@dataclass
class SupervisorReview:
    decision: ReviewDecision
    reason: str
    suggestions: list[str]
    stations_to_involve: list[str]
    estimated_iterations_remaining: int
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()


class FactorySupervisor:
    def __init__(self):
        self.active_plans = {}
        self.reviews = []
        self.quality_checks = []

    def review_plan(self, plan) -> SupervisorReview:
        suggestions = []
        stations = []
        current_iter = getattr(plan, 'current_iteration', 0)

        if current_iter < MIN_ITERATIONS:
            remaining = MIN_ITERATIONS - current_iter
            return SupervisorReview(
                decision=ReviewDecision.ITERATE,
                reason=f"Need {remaining} more planning iterations",
                suggestions=["Continue refining the plan"],
                stations_to_involve=["coordinator"],
                estimated_iterations_remaining=remaining,
            )

        goal = getattr(plan, 'goal', '')
        if not goal or len(goal) < 20:
            suggestions.append("Goal needs more detail")
            stations.append("coordinator")

        phases = getattr(plan, 'phases', [])
        if not phases:
            suggestions.append("Plan needs concrete phases")
            stations.append("coordinator")

        if not suggestions:
            return SupervisorReview(
                decision=ReviewDecision.APPROVE,
                reason="Plan meets all quality standards",
                suggestions=[],
                stations_to_involve=getattr(plan, 'stations_needed', []),
                estimated_iterations_remaining=0,
            )

        if current_iter >= MAX_ITERATIONS:
            return SupervisorReview(
                decision=ReviewDecision.APPROVE,
                reason="Approved with notes",
                suggestions=suggestions,
                stations_to_involve=stations,
                estimated_iterations_remaining=0,
            )

        return SupervisorReview(
            decision=ReviewDecision.ITERATE,
            reason="Plan needs refinement",
            suggestions=suggestions,
            stations_to_involve=stations or ["coordinator"],
            estimated_iterations_remaining=min(2, MAX_ITERATIONS - current_iter),
        )

    def review_output(self, output: dict, station: str) -> SupervisorReview:
        if output.get("errors"):
            return SupervisorReview(
                decision=ReviewDecision.REDO,
                reason=f"Output has errors",
                suggestions=["Fix errors"],
                stations_to_involve=[station],
                estimated_iterations_remaining=1,
            )
        return SupervisorReview(
            decision=ReviewDecision.APPROVE,
            reason="Output passes quality inspection",
            suggestions=[],
            stations_to_involve=[],
            estimated_iterations_remaining=0,
        )

    def coordinate_stations(self, plan, heat: str = "medium") -> list[dict]:
        assignments = []
        for i, phase in enumerate(getattr(plan, 'phases', [])):
            assignments.append({
                "phase": i + 1,
                "name": phase.get("name", f"Phase {i+1}"),
                "station": self._phase_to_station(phase),
                "heat": heat,
            })
        return assignments

    def _phase_to_station(self, phase: dict) -> str:
        combined = f"{phase.get('name', '')} {phase.get('description', '')}".lower()
        if any(w in combined for w in ["test", "verify"]):
            return "verifier"
        if any(w in combined for w in ["research", "find"]):
            return "researcher"
        if any(w in combined for w in ["plan", "design"]):
            return "coordinator"
        return "builder"


_supervisor = None

def get_supervisor() -> FactorySupervisor:
    global _supervisor
    if _supervisor is None:
        _supervisor = FactorySupervisor()
    return _supervisor


if __name__ == "__main__":
    print("Factory Supervisor ready for service")
