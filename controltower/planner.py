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

from __future__ import annotations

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
        _planner = Planner()
    return _planner


def reset_planner() -> None:
    """Reset singleton planner."""
    global _planner
    _planner = None


class Planner:
    """
    Manages ExecutionPlans through the planning loop.

    Owns the lifecycle: create → iterate → review → fire → track.
    Stores active plans in PLANS_DIR and provides lookup/listing.
    """

    def __init__(self, plans_dir: Optional[Path] = None):
        self.plans_dir = plans_dir or PLANS_DIR
        self.plans_dir.mkdir(parents=True, exist_ok=True)
        self._active_plans: dict[str, "ExecutionPlan"] = {}

    def create(
        self,
        directive: str,
        restaurant: str = "",
        cuisine: str = "",
    ) -> "ExecutionPlan":
        """Create a new plan and track it."""
        plan = create_plan(directive, restaurant, cuisine)
        self._active_plans[plan.id] = plan
        return plan

    def get(self, plan_id: str) -> Optional["ExecutionPlan"]:
        """Get a tracked plan by ID."""
        return self._active_plans.get(plan_id)

    def iterate(
        self,
        plan_id: str,
        changes: list[str],
        reviewer_notes: str = "",
    ) -> Optional["PlanIteration"]:
        """Add an iteration to a plan."""
        plan = self.get(plan_id)
        if plan is None:
            return None
        return plan.add_iteration(changes, reviewer_notes)

    def review(self, plan_id: str, notes: str = "") -> Optional[dict]:
        """Review a plan and return approval result."""
        plan = self.get(plan_id)
        if plan is None:
            return None
        return review_plan(plan, notes)

    def fire(self, plan_id: str) -> bool:
        """Fire a plan for execution."""
        plan = self.get(plan_id)
        if plan is None:
            return False
        result = fire_plan(plan)
        if result:
            # Move from active to persisted
            plan.save()
        return result

    def list_active(self) -> list["ExecutionPlan"]:
        """List all active (non-completed) plans."""
        return [
            p for p in self._active_plans.values()
            if p.status not in (PlanStatus.COMPLETED, PlanStatus.REJECTED)
        ]

    def list_all(self) -> list["ExecutionPlan"]:
        """List all tracked plans."""
        return list(self._active_plans.values())

    def complete(self, plan_id: str) -> bool:
        """Mark a plan as completed."""
        plan = self.get(plan_id)
        if plan is None:
            return False
        plan.status = PlanStatus.COMPLETED
        plan.save()
        return True

    def discard(self, plan_id: str) -> bool:
        """Discard/reject a plan."""
        plan = self.get(plan_id)
        if plan is None:
            return False
        plan.status = PlanStatus.REJECTED
        plan.save()
        return True

    def _build_dependency_graph(self, steps: list) -> dict:
        """
        Build a dependency graph from plan steps.

        Args:
            steps: List of steps (dict or dataclass with 'id' and optional 'depends_on' fields)

        Returns:
            Adjacency list: {step_id: [list of step_ids it depends on]}
        """
        graph = {}

        for step in steps:
            # Handle both dict and dataclass inputs
            if isinstance(step, dict):
                step_id = step.get("id", "")
                depends_on = step.get("depends_on", [])
            else:
                step_id = getattr(step, "id", "")
                depends_on = getattr(step, "depends_on", [])

            # Normalize depends_on to list
            if depends_on is None:
                depends_on = []
            elif isinstance(depends_on, str):
                depends_on = [depends_on]

            graph[step_id] = depends_on

        return graph

    def _detect_circular_deps(self, graph: dict) -> list[list[str]]:
        """
        Detect circular dependencies using DFS-based cycle detection.

        Args:
            graph: Adjacency list {step_id: [dependencies]}

        Returns:
            List of cycles found (each cycle is a list of step IDs)
        """
        cycles = []
        visited = set()
        rec_stack = set()
        path = []

        def dfs(node: str) -> bool:
            """
            DFS helper that returns True if cycle detected.
            Uses rec_stack to track current path for cycle detection.
            """
            if node in rec_stack:
                # Found cycle - extract it from path
                cycle_start = path.index(node)
                cycle = path[cycle_start:] + [node]
                cycles.append(cycle)
                return True

            if node in visited:
                return False

            visited.add(node)
            rec_stack.add(node)
            path.append(node)

            # Visit all dependencies
            for dep in graph.get(node, []):
                if dep in graph:  # Only follow if dependency exists
                    dfs(dep)

            path.pop()
            rec_stack.remove(node)
            return False

        # Check all nodes
        for node in graph:
            if node not in visited:
                dfs(node)

        return cycles

    def get_critical_path(self, plan_id: Optional[str] = None) -> list[str]:
        """
        Compute the critical path through the dependency graph.
        The critical path is the longest path through the DAG.

        Args:
            plan_id: Plan ID to analyze (uses latest if None)

        Returns:
            Ordered list of step IDs on the critical path
        """
        # Get plan
        if plan_id:
            plan = self.get(plan_id)
        else:
            active = self.list_active()
            plan = active[-1] if active else None

        if not plan or not plan.phases:
            return []

        # Build graph from phases (treating phases as steps)
        steps = []
        for i, phase in enumerate(plan.phases):
            step = {
                "id": phase.get("id", f"phase-{i}"),
                "depends_on": phase.get("depends_on", []),
                "duration": phase.get("estimated_duration", 1)
            }
            steps.append(step)

        graph = self._build_dependency_graph(steps)

        # Build duration map
        duration_map = {}
        for step in steps:
            duration_map[step["id"]] = step["duration"]

        # Topological sort with longest path calculation
        in_degree = {node: 0 for node in graph}
        for node in graph:
            for dep in graph[node]:
                if dep in in_degree:
                    in_degree[dep] += 1

        # Distance map (longest distance to each node)
        dist = {node: 0 for node in graph}
        predecessor = {node: None for node in graph}

        # Queue of nodes with no incoming edges
        queue = [node for node in in_degree if in_degree[node] == 0]

        while queue:
            node = queue.pop(0)
            node_duration = duration_map.get(node, 1)

            # Update distances for all nodes that depend on this one
            for next_node in graph:
                if node in graph[next_node]:
                    new_dist = dist[node] + node_duration
                    if new_dist > dist[next_node]:
                        dist[next_node] = new_dist
                        predecessor[next_node] = node

                    in_degree[next_node] -= 1
                    if in_degree[next_node] == 0:
                        queue.append(next_node)

        # Find node with maximum distance (end of critical path)
        if not dist:
            return []

        max_node = max(dist, key=dist.get)

        # Reconstruct path from end to start
        path = []
        current = max_node
        while current is not None:
            path.append(current)
            current = predecessor[current]

        path.reverse()
        return path

    def validate_plan_deps(self, plan_id: Optional[str] = None) -> dict:
        """
        Validate the dependency graph of a plan.

        Args:
            plan_id: Plan ID to validate (uses latest if None)

        Returns:
            {
                "valid": bool,
                "cycles": [...],
                "orphaned_deps": [...],
                "critical_path": [...]
            }
        """
        # Get plan
        if plan_id:
            plan = self.get(plan_id)
        else:
            active = self.list_active()
            plan = active[-1] if active else None

        if not plan or not plan.phases:
            return {
                "valid": True,
                "cycles": [],
                "orphaned_deps": [],
                "critical_path": []
            }

        # Build steps from phases
        steps = []
        step_ids = set()
        for i, phase in enumerate(plan.phases):
            step_id = phase.get("id", f"phase-{i}")
            step_ids.add(step_id)
            steps.append({
                "id": step_id,
                "depends_on": phase.get("depends_on", [])
            })

        # Build graph
        graph = self._build_dependency_graph(steps)

        # Detect cycles
        cycles = self._detect_circular_deps(graph)

        # Find orphaned dependencies (dependencies on non-existent steps)
        orphaned_deps = []
        for step_id, deps in graph.items():
            for dep in deps:
                if dep not in step_ids:
                    orphaned_deps.append({
                        "step": step_id,
                        "missing_dep": dep
                    })

        # Get critical path (only if valid)
        critical_path = []
        if not cycles and not orphaned_deps:
            critical_path = self.get_critical_path(plan_id)

        # Plan is valid if no cycles and no orphaned deps
        valid = len(cycles) == 0 and len(orphaned_deps) == 0

        return {
            "valid": valid,
            "cycles": cycles,
            "orphaned_deps": orphaned_deps,
            "critical_path": critical_path
        }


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
