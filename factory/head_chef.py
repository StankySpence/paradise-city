"""
Factory Protocol - Head Chef

The Head Chef oversees the entire factory operation:
- Reviews all plans before execution (3-5 iterations)
- Coordinates multiple stations
- Makes final quality decisions
- Can fire (error) underperforming cooks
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
    REFIRE = "refire"
    REJECT = "reject"


@dataclass
class HeadChefReview:
    decision: ReviewDecision
    reason: str
    suggestions: list[str]
    stations_to_involve: list[str]
    estimated_iterations_remaining: int
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()


class HeadChef:
    def __init__(self):
        self.active_plans = {}
        self.reviews = []
        self.quality_checks = []

    def review_plan(self, plan) -> HeadChefReview:
        suggestions = []
        stations = []
        current_iter = getattr(plan, 'current_iteration', 0)
        
        if current_iter < MIN_ITERATIONS:
            remaining = MIN_ITERATIONS - current_iter
            return HeadChefReview(
                decision=ReviewDecision.ITERATE,
                reason=f"Need {remaining} more planning iterations",
                suggestions=["Continue refining the plan"],
                stations_to_involve=["sous_chef"],
                estimated_iterations_remaining=remaining,
            )

        goal = getattr(plan, 'goal', '')
        if not goal or len(goal) < 20:
            suggestions.append("Goal needs more detail")
            stations.append("sous_chef")

        phases = getattr(plan, 'phases', [])
        if not phases:
            suggestions.append("Plan needs concrete phases")
            stations.append("sous_chef")

        if not suggestions:
            return HeadChefReview(
                decision=ReviewDecision.APPROVE,
                reason="Plan meets all quality standards",
                suggestions=[],
                stations_to_involve=getattr(plan, 'stations_needed', []),
                estimated_iterations_remaining=0,
            )

        if current_iter >= MAX_ITERATIONS:
            return HeadChefReview(
                decision=ReviewDecision.APPROVE,
                reason="Approved with notes",
                suggestions=suggestions,
                stations_to_involve=stations,
                estimated_iterations_remaining=0,
            )

        return HeadChefReview(
            decision=ReviewDecision.ITERATE,
            reason="Plan needs refinement",
            suggestions=suggestions,
            stations_to_involve=stations or ["sous_chef"],
            estimated_iterations_remaining=min(2, MAX_ITERATIONS - current_iter),
        )

    def review_output(self, output: dict, station: str) -> HeadChefReview:
        if output.get("errors"):
            return HeadChefReview(
                decision=ReviewDecision.REFIRE,
                reason=f"Output has errors",
                suggestions=["Fix errors"],
                stations_to_involve=[station],
                estimated_iterations_remaining=1,
            )
        return HeadChefReview(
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
            return "dishwasher"
        if any(w in combined for w in ["research", "find"]):
            return "saucier"
        if any(w in combined for w in ["plan", "design"]):
            return "sous_chef"
        return "grill"


_head_chef = None

def get_head_chef() -> HeadChef:
    global _head_chef
    if _head_chef is None:
        _head_chef = HeadChef()
    return _head_chef


if __name__ == "__main__":
    print("Head Chef ready for service")
