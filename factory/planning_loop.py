"""
Factory Protocol - Planning Loop

The Sous Chef's planning process:
1. Analyze the ticket (understand requirements)
2. Check mise en place (existing code, context)
3. Draft the menu (initial plan)
4. Review with Head Chef (iterate)
5. Fire when ready (execute)

Minimum 3 iterations, maximum 5 before execution.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path

# Config
PLANS_DIR = Path.home() / ".autonomous" / "thoughts" / "shared" / "plans"
MIN_ITERATIONS = 3
MAX_ITERATIONS = 5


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
class FactoryPlan:
    """A plan in the Factory Protocol."""

    id: str
    ticket: str  # Original request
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

    def add_iteration(self, changes: list[str], reviewer_notes: str = "") -> PlanIteration:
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

        # Auto-approve after MIN_ITERATIONS if no issues
        if self.current_iteration >= MIN_ITERATIONS and not reviewer_notes:
            iteration.approved = True
            self.status = PlanStatus.APPROVED

        return iteration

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

    def to_markdown(self) -> str:
        """Convert plan to markdown format."""
        lines = [
            f"# Plan: {self.id}",
            "",
            f"**Ticket:** {self.ticket}",
            f"**Restaurant:** {self.restaurant} ({self.cuisine})",
            f"**Status:** {self.status.value}",
            f"**Iterations:** {self.current_iteration}/{MAX_ITERATIONS}",
            "",
            "## Goal",
            self.goal,
            "",
        ]

        if self.constraints:
            lines.extend(
                [
                    "## Constraints",
                    *[f"- {c}" for c in self.constraints],
                    "",
                ]
            )

        if self.phases:
            lines.extend(
                [
                    "## Phases",
                    "",
                ]
            )
            for i, phase in enumerate(self.phases, 1):
                status = phase.get("status", "pending")
                marker = "[x]" if status == "done" else "[→]" if status == "in_progress" else "[ ]"
                lines.append(f"{marker} **Phase {i}:** {phase.get('name', 'Unnamed')}")
                if phase.get("description"):
                    lines.append(f"    {phase['description']}")
            lines.append("")

        if self.stations_needed:
            lines.extend(
                [
                    "## Stations",
                    *[f"- {s}" for s in self.stations_needed],
                    "",
                ]
            )

        if self.iterations:
            lines.extend(
                [
                    "## Iteration History",
                    "",
                ]
            )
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
    def from_dict(cls, data: dict) -> "FactoryPlan":
        """Create plan from dict."""
        iterations = [PlanIteration(**it) for it in data.pop("iterations", [])]
        status = PlanStatus(data.pop("status", "drafting"))
        return cls(iterations=iterations, status=status, **data)

    def to_dict(self) -> dict:
        """Convert to dict."""
        return {
            "id": self.id,
            "ticket": self.ticket,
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


def create_plan(
    ticket: str,
    restaurant: str = "",
    cuisine: str = "",
) -> FactoryPlan:
    """Create a new plan."""
    plan_id = f"plan-{datetime.now().strftime('%H%M%S')}"
    return FactoryPlan(
        id=plan_id,
        ticket=ticket,
        restaurant=restaurant,
        cuisine=cuisine,
    )


def review_plan(plan: FactoryPlan, notes: str = "") -> dict:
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

    # Check for phases
    if not plan.phases:
        result["needs_changes"] = True
        result["suggestions"].append("Plan needs at least one phase")

    # Check for stations
    if not plan.stations_needed:
        result["needs_changes"] = True
        result["suggestions"].append("Plan should identify which stations are needed")

    # If no issues, approve
    if not result["suggestions"]:
        result["approved"] = True
        plan.status = PlanStatus.APPROVED

    return result


def fire_plan(plan: FactoryPlan) -> bool:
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
        ticket="Implement user authentication with OAuth",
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
