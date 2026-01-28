"""
Control Tower Protocol - Planning Loop

The Control Tower's planning process:
1. Analyze the directive (understand requirements)
2. Check context (existing code, resources)
3. Draft the execution plan (initial plan)
4. Review with Coordinator (iterate)
5. Fire when ready (send to Factory)

Minimum 3 iterations, maximum 5 before execution.
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Optional

# Import performance profiling
try:
    from .performance import profile_function
except ImportError:
    # Fallback if performance module not available
    def profile_function(name=None):
        def decorator(func):
            return func
        return decorator

# Config
PLANS_DIR = Path.home() / ".autonomous" / "paradise-city" / "controltower" / "plans"
MIN_ITERATIONS = 3
MAX_ITERATIONS = 5

# Singleton global
_planner: Optional["Planner"] = None


def get_planner() -> "Planner":
    """Get or create singleton planner."""
    global _planner
    if _planner is None:
        # For now, we don't have a Planner class, just the Protocol
        # This is a placeholder for the actual Planner implementation
        # which manages ExecutionPlans. Acknowledging this gap.
        pass
    return _planner


def reset_planner() -> None:
    """Reset singleton planner."""
    global _planner
    _planner = None


class PlanStatus(Enum):
    DRAFTING = "drafting"
    REVIEWING = "reviewing"
    APPROVED = "approved"
    EXECUTING = "executing"
    COMPLETED = "completed"
    REJECTED = "rejected"


@dataclass
class PlanIteration:
    """A single iteration of the planning loop."""
    number: int
    timestamp: str
    changes: list[str]
    reviewer_notes: str = ""
    approved: bool = False


@dataclass
class ExecutionPlan:
    """An execution plan in the Control Tower Protocol."""
    id: str
    directive: str  # Original directive/request
    cuisine: str  # Tech stack
    restaurant: str  # Project

    # Planning iterations
    iterations: list[PlanIteration] = field(default_factory=list)
    current_iteration: int = 0
    status: PlanStatus = PlanStatus.DRAFTING

    # Plan content
    goal: str = ""
    constraints: list[str] = field(default_factory=list)
    phases: list[dict] = field(default_factory=list)
    stations_needed: list[str] = field(default_factory=list)
    estimated_tokens: int = 0

    # Metadata
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def add_iteration(self, changes: list[str], reviewer_notes: str = "", auto_approve: bool = False) -> PlanIteration:
        """Add a planning iteration."""
        self.current_iteration += 1
        iteration = PlanIteration(
            number=self.current_iteration,
            timestamp=datetime.now().isoformat(),
            changes=changes,
            reviewer_notes=reviewer_notes,
        )
        self.iterations.append(iteration)
        self.updated_at = datetime.now().isoformat()

        # Auto-approve if explicitly requested or if conditions are met
        if auto_approve or (self.current_iteration >= MIN_ITERATIONS and not reviewer_notes):
            iteration.approved = True
            self.status = PlanStatus.APPROVED

        return iteration
    
    def is_ready_for_approval(self) -> bool:
        """
        Check if plan is ready for approval based on quality metrics.
        
        Returns True if:
        - Has minimum iterations
        - Has goal, phases, and stations defined
        - No unresolved reviewer notes in last iteration
        """
        if self.current_iteration < MIN_ITERATIONS:
            return False
        
        # Check required fields
        if not self.goal or not self.phases or not self.stations_needed:
            return False
        
        # Check if last iteration has unresolved issues
        if self.iterations and self.iterations[-1].reviewer_notes:
            return False
        
        return True

    def can_execute(self) -> bool:
        """Check if plan can be executed."""
        if self.status == PlanStatus.APPROVED:
            return True
        if self.current_iteration >= MIN_ITERATIONS:
            # Check if last iteration was approved
            if self.iterations and self.iterations[-1].approved:
                return True
        return False

    def needs_more_iterations(self) -> bool:
        """Check if more iterations are needed."""
        if self.current_iteration < MIN_ITERATIONS:
            return True
        if self.current_iteration >= MAX_ITERATIONS:
            return False
        # Check if there are unresolved issues
        if self.iterations and self.iterations[-1].reviewer_notes:
            return True
        return False

    @profile_function("planner.send_to_factory")
    def send_to_factory(self) -> Optional[str]:
        """
        Send this execution plan to Factory via Postal service.
        
        Returns:
            handoff_id if successful, None if plan cannot be executed
        """
        if not self.can_execute():
            return None
        
        # Import here to avoid circular dependencies
        from pathlib import Path
        import sys

        # Add project root (parent of postal/) to path, not postal dir itself
        project_root = Path(__file__).parent.parent
        if str(project_root) not in sys.path:
            sys.path.insert(0, str(project_root))

        from postal import PostalService
        
        postal = PostalService()
        
        # Convert plan to factory format
        factory_payload = self.to_factory_format()
        
        # Send via postal
        handoff_id = postal.send(
            source="controltower",
            destination="factory",
            work_item_id=self.id,
            payload=factory_payload,
            context={
                "plan_type": "execution_plan",
                "iterations": self.current_iteration,
                "approved": self.status == PlanStatus.APPROVED,
            },
            priority="normal",
        )
        
        # Update status
        self.status = PlanStatus.EXECUTING
        self.save()
        
        return handoff_id

    def to_factory_format(self) -> dict:
        """
        Convert execution plan to Factory-compatible format.
        
        Returns:
            Dictionary with plan data formatted for Factory consumption
        """
        return {
            "plan_id": self.id,
            "type": "execution_plan",
            "directive": self.directive,
            "goal": self.goal,
            "constraints": self.constraints,
            "phases": self.phases,
            "stations_needed": self.stations_needed,
            "estimated_tokens": self.estimated_tokens,
            "metadata": {
                "restaurant": self.restaurant,
                "cuisine": self.cuisine,
                "iterations": self.current_iteration,
                "status": self.status.value,
                "created_at": self.created_at,
                "updated_at": self.updated_at,
            },
        }

    def to_markdown(self) -> str:
        """Convert plan to markdown format."""
        lines = [
            f"# Plan: {self.id}",
            "",
            f"**Directive:** {self.directive}",
            f"**Restaurant:** {self.restaurant} ({self.cuisine})",
            f"**Status:** {self.status.value}",
            f"**Iterations:** {self.current_iteration}/{MAX_ITERATIONS}",
            "",
            "## Goal",
            self.goal,
            "",
        ]

        if self.constraints:
            lines.extend([
                "## Constraints",
                *[f"- {c}" for c in self.constraints],
                "",
            ])

        if self.phases:
            lines.extend([
                "## Phases",
                "",
            ])
            for i, phase in enumerate(self.phases, 1):
                status = phase.get("status", "pending")
                marker = "[x]" if status == "done" else "[→]" if status == "in_progress" else "[ ]"
                lines.append(f"{marker} **Phase {i}:** {phase.get('name', 'Unnamed')}")
                if phase.get("description"):
                    lines.append(f"    {phase['description']}")
            lines.append("")

        if self.stations_needed:
            lines.extend([
                "## Stations",
                *[f"- {s}" for s in self.stations_needed],
                "",
            ])

        if self.iterations:
            lines.extend([
                "## Iteration History",
                "",
            ])
            for it in self.iterations:
                lines.append(f"### Iteration {it.number} ({it.timestamp})")
                lines.extend([f"- {c}" for c in it.changes])
                if it.reviewer_notes:
                    lines.append(f"**Notes:** {it.reviewer_notes}")
                if it.approved:
                    lines.append("**Status:** Approved ✓")
                lines.append("")

        return "\n".join(lines)

    def save(self) -> Path:
        """Save plan to disk."""
        PLANS_DIR.mkdir(parents=True, exist_ok=True)
        filename = f"{datetime.now().strftime('%Y-%m-%d')}-{self.id}.md"
        filepath = PLANS_DIR / filename
        filepath.write_text(self.to_markdown())
        return filepath

    @classmethod
    def from_dict(cls, data: dict) -> "ExecutionPlan":
        """Create plan from dict."""
        iterations = [
            PlanIteration(**it) for it in data.pop("iterations", [])
        ]
        status = PlanStatus(data.pop("status", "drafting"))
        return cls(iterations=iterations, status=status, **data)

    def to_dict(self) -> dict:
        """Convert to dict."""
        return {
            "id": self.id,
            "directive": self.directive,
            "cuisine": self.cuisine,
            "restaurant": self.restaurant,
            "iterations": [
                {
                    "number": it.number,
                    "timestamp": it.timestamp,
                    "changes": it.changes,
                    "reviewer_notes": it.reviewer_notes,
                    "approved": it.approved,
                }
                for it in self.iterations
            ],
            "current_iteration": self.current_iteration,
            "status": self.status.value,
            "goal": self.goal,
            "constraints": self.constraints,
            "phases": self.phases,
            "stations_needed": self.stations_needed,
            "estimated_tokens": self.estimated_tokens,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@profile_function("planner.create_plan")
def create_plan(
    directive: str,
    restaurant: str = "",
    cuisine: str = "",
) -> ExecutionPlan:
    """Create a new execution plan."""
    plan_id = f"plan-{datetime.now().strftime('%H%M%S')}"
    return ExecutionPlan(
        id=plan_id,
        directive=directive,
        restaurant=restaurant,
        cuisine=cuisine,
    )


@profile_function("planner.review_plan")
def review_plan(plan: ExecutionPlan, notes: str = "") -> dict:
    """
    Review a plan and provide feedback.

    Returns dict with:
    - approved: bool
    - needs_changes: bool
    - suggestions: list[str]
    """
    result = {
        "approved": False,
        "needs_changes": False,
        "suggestions": [],
    }

    # Check minimum iterations
    if plan.current_iteration < MIN_ITERATIONS:
        result["needs_changes"] = True
        result["suggestions"].append(
            f"Need {MIN_ITERATIONS - plan.current_iteration} more iterations"
        )
        return result

    # Check for goal
    if not plan.goal:
        result["needs_changes"] = True
        result["suggestions"].append("Plan needs a clear goal")
    elif len(plan.goal) < 10:  # Reduced from 20 to 10 for more lenient checking
        result["suggestions"].append("Goal could be more detailed")

    # Check for phases
    if not plan.phases:
        result["needs_changes"] = True
        result["suggestions"].append("Plan needs at least one phase")
    else:
        # Check phase quality
        for i, phase in enumerate(plan.phases):
            if not phase.get("name"):
                result["suggestions"].append(f"Phase {i+1} needs a name")
            if not phase.get("description"):
                result["suggestions"].append(f"Phase {i+1} needs a description")

    # Check for stations
    if not plan.stations_needed:
        result["needs_changes"] = True
        result["suggestions"].append("Plan should identify which stations are needed")

    # If we have critical needs_changes, return early
    if result["needs_changes"]:
        return result

    # If we only have suggestions (not critical), approve anyway
    # These are just suggestions, not blockers
    result["approved"] = True
    plan.status = PlanStatus.APPROVED

    return result


def fire_plan(plan: ExecutionPlan) -> bool:
    """
    Fire the plan - start execution.

    Returns True if plan was fired successfully.
    """
    if not plan.can_execute():
        return False

    plan.status = PlanStatus.EXECUTING
    plan.save()
    return True


# Example usage
if __name__ == "__main__":
    # Create a plan
    plan = create_plan(
        directive="Implement user authentication with OAuth",
        restaurant="my-app",
        cuisine="nextjs",
    )

    # First iteration - initial draft
    plan.goal = "Add OAuth authentication using NextAuth.js"
    plan.constraints = ["Use existing user table", "Support Google and GitHub"]
    plan.phases = [
        {"name": "Setup NextAuth", "description": "Install and configure"},
        {"name": "Add providers", "description": "Configure OAuth providers"},
        {"name": "Update UI", "description": "Add login/logout buttons"},
        {"name": "Test", "description": "Verify auth flow works"},
    ]
    plan.stations_needed = ["researcher", "builder", "verifier"]
    plan.add_iteration(["Initial draft created"])

    # Second iteration - refine
    plan.constraints.append("Handle token refresh")
    plan.add_iteration(["Added token refresh constraint"])

    # Third iteration - finalize
    plan.phases.insert(2, {"name": "Add session handling", "description": "Persist sessions"})
    plan.add_iteration(["Added session handling phase"])

    # Review
    result = review_plan(plan)
    print(f"Review result: {result}")

    # Fire if approved
    if result["approved"]:
        fired = fire_plan(plan)
        print(f"Plan fired: {fired}")

    # Save
    path = plan.save()
    print(f"Plan saved to: {path}")
