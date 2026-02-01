# Control Tower API Documentation

**Complete API Reference for Control Tower Modules**

This document provides detailed API documentation for all Control Tower modules, including function signatures, parameters, return values, and usage examples.

---

## Table of Contents

1. [Directives API](#directives-api)
2. [Planner API](#planner-api)
3. [Coordinator API](#coordinator-api)
4. [Router API](#router-api)
5. [Escalation API](#escalation-api)
6. [Execution Plans API](#execution-plans-api)
7. [Decisions API](#decisions-api)
8. [Projects API](#projects-api)
9. [Swarms API](#swarms-api)
10. [Integration Patterns](#integration-patterns)

---

## Directives API

### Module: `controltower.directives`

Issue and track strategic directives.

#### `issue(description: str, priority: str = "normal") -> str`

Issue a new directive.

**Parameters:**
- `description` (str): Description of work to be done
- `priority` (str, optional): Priority level ("low", "normal", "high", "urgent"). Default: "normal"

**Returns:**
- `str`: Directive ID (e.g., "DIR-001")

**Example:**
```python
from controltower.directives import issue

directive_id = issue("Implement user authentication", priority="high")
print(f"Created directive: {directive_id}")
```

#### `status() -> list[dict]`

Get status of all directives.

**Returns:**
- `list[dict]`: List of directive status dictionaries

**Example:**
```python
from controltower.directives import status

directives = status()
for d in directives:
    print(f"{d['id']}: {d['status']} - {d['description']}")
```

#### `complete(directive_id: str) -> bool`

Mark a directive as complete.

**Parameters:**
- `directive_id` (str): Directive ID to complete

**Returns:**
- `bool`: True if successful, False otherwise

**Example:**
```python
from controltower.directives import complete

success = complete("DIR-001")
if success:
    print("Directive completed!")
```

#### `self_improve(description: str) -> str`

Issue a self-improvement directive (full flow).

**Parameters:**
- `description` (str): Description of improvement

**Returns:**
- `str`: Directive ID

**Example:**
```python
from controltower.directives import self_improve

directive_id = self_improve("Add verbose logging to router")
```

---

## Planner API

### Module: `controltower.planner`

3-5 iteration planning loop.

#### Class: `ExecutionPlan`

Represents an execution plan with iteration history.

**Attributes:**
- `id` (str): Plan ID
- `directive` (str): Original directive
- `cuisine` (str): Tech stack
- `restaurant` (str): Project name
- `iterations` (list[PlanIteration]): Planning iterations
- `current_iteration` (int): Current iteration number
- `status` (PlanStatus): Plan status
- `goal` (str): Plan goal
- `constraints` (list[str]): Constraints
- `phases` (list[dict]): Execution phases
- `stations_needed` (list[str]): Required stations
- `estimated_tokens` (int): Token estimate

**Methods:**

##### `add_iteration(changes: list[str], reviewer_notes: str = "") -> PlanIteration`

Add a planning iteration.

**Parameters:**
- `changes` (list[str]): List of changes made
- `reviewer_notes` (str, optional): Reviewer feedback

**Returns:**
- `PlanIteration`: The created iteration

**Example:**
```python
plan = create_plan("Implement OAuth")
plan.goal = "Add OAuth authentication"
plan.phases = [{"name": "Setup", "description": "Install deps"}]
iteration = plan.add_iteration(["Added initial phases"])
```

##### `can_execute() -> bool`

Check if plan is ready for execution.

**Returns:**
- `bool`: True if plan can be executed

##### `send_to_factory() -> Optional[str]`

Send plan to Factory via Postal.

**Returns:**
- `Optional[str]`: Handoff ID if successful, None otherwise

**Example:**
```python
if plan.can_execute():
    handoff_id = plan.send_to_factory()
    print(f"Sent to Factory: {handoff_id}")
```

##### `to_factory_format() -> dict`

Convert plan to Factory-compatible format.

**Returns:**
- `dict`: Plan data for Factory

##### `save() -> Path`

Save plan to disk.

**Returns:**
- `Path`: Path to saved file

#### `create_plan(directive: str, restaurant: str = "", cuisine: str = "") -> ExecutionPlan`

Create a new execution plan.

**Parameters:**
- `directive` (str): Directive description
- `restaurant` (str, optional): Project name
- `cuisine` (str, optional): Tech stack

**Returns:**
- `ExecutionPlan`: New plan instance

**Example:**
```python
from controltower.planner import create_plan

plan = create_plan(
    directive="Implement user auth",
    restaurant="my-app",
    cuisine="nextjs"
)
```

#### `review_plan(plan: ExecutionPlan, notes: str = "") -> dict`

Review a plan and provide feedback.

**Parameters:**
- `plan` (ExecutionPlan): Plan to review
- `notes` (str, optional): Review notes

**Returns:**
- `dict`: Review result with keys:
  - `approved` (bool): Whether plan is approved
  - `needs_changes` (bool): Whether changes needed
  - `suggestions` (list[str]): Improvement suggestions

**Example:**
```python
from controltower.planner import review_plan

result = review_plan(plan)
if result["approved"]:
    print("Plan approved!")
else:
    print("Suggestions:", result["suggestions"])
```

#### `fire_plan(plan: ExecutionPlan) -> bool`

Fire the plan (start execution).

**Parameters:**
- `plan` (ExecutionPlan): Plan to fire

**Returns:**
- `bool`: True if successful

---

## Coordinator API

### Module: `controltower.coordinator`

Plan review and building coordination.

#### Class: `Coordinator`

Coordinates plan review and resource allocation.

**Methods:**

##### `review_plan(plan: ExecutionPlan) -> CoordinatorReview`

Review an execution plan.

**Parameters:**
- `plan` (ExecutionPlan): Plan to review

**Returns:**
- `CoordinatorReview`: Review decision with suggestions

**Example:**
```python
from controltower.coordinator import get_coordinator

coordinator = get_coordinator()
review = coordinator.review_plan(plan)

if review.decision == ReviewDecision.APPROVE:
    print("Plan approved!")
elif review.decision == ReviewDecision.ITERATE:
    print("Needs more work:", review.suggestions)
```

##### `coordinate_buildings(plan: ExecutionPlan) -> dict`

Determine which buildings are needed.

**Parameters:**
- `plan` (ExecutionPlan): Plan to analyze

**Returns:**
- `dict`: Building coordination info with keys:
  - `primary_building` (str): Main building
  - `supporting_buildings` (list[str]): Supporting buildings
  - `coordination_notes` (list[str]): Notes
  - `total_buildings` (int): Total count

**Example:**
```python
buildings = coordinator.coordinate_buildings(plan)
print(f"Primary: {buildings['primary_building']}")
print(f"Supporting: {buildings['supporting_buildings']}")
```

##### `allocate_resources(plan: ExecutionPlan) -> dict`

Estimate resource requirements.

**Parameters:**
- `plan` (ExecutionPlan): Plan to analyze

**Returns:**
- `dict`: Resource allocation with keys:
  - `estimated_time_minutes` (int): Total time
  - `estimated_cost_dollars` (float): Total cost
  - `estimated_tokens` (int): Total tokens
  - `resource_breakdown` (list[dict]): Per-phase breakdown

**Example:**
```python
resources = coordinator.allocate_resources(plan)
print(f"Time: {resources['estimated_time_minutes']} min")
print(f"Cost: ${resources['estimated_cost_dollars']}")
```

#### `get_coordinator() -> Coordinator`

Get singleton coordinator instance.

**Returns:**
- `Coordinator`: Coordinator instance

---

## Router API

### Module: `controltower.router`

Work routing to buildings and stations.

#### Class: `WorkRouter`

Routes work to appropriate buildings and stations.

**Methods:**

##### `route_work(description: str, context: Optional[dict] = None) -> RoutingDecision`

Route work to appropriate building and station.

**Parameters:**
- `description` (str): Work description
- `context` (dict, optional): Additional context (priority, dependencies, etc.)

**Returns:**
- `RoutingDecision`: Routing decision with confidence

**Example:**
```python
from controltower.router import WorkRouter

router = WorkRouter()
decision = router.route_work(
    "Implement OAuth authentication",
    context={"priority": "P1"}
)

print(f"Building: {decision.primary_building}")
print(f"Station: {decision.primary_station}")
print(f"Priority: {decision.priority.name}")
print(f"Confidence: {decision.confidence}")
```

##### `route_to_factory_station(description: str) -> str`

Route work to specific Factory station.

**Parameters:**
- `description` (str): Work description

**Returns:**
- `str`: Station name (e.g., "builder", "researcher")

**Example:**
```python
station = router.route_to_factory_station("implement feature")
print(f"Station: {station}")
```

##### `detect_priority(description: str, priority_hint: Optional[str] = None) -> Priority`

Detect work priority.

**Parameters:**
- `description` (str): Work description
- `priority_hint` (str, optional): Explicit priority (P0-P3)

**Returns:**
- `Priority`: Priority enum value

**Example:**
```python
priority = router.detect_priority("fix critical bug")
print(f"Priority: {priority.name}")  # P0
```

##### `analyze_dependencies(description: str, context: dict) -> list[str]`

Analyze work dependencies.

**Parameters:**
- `description` (str): Work description
- `context` (dict): Additional context

**Returns:**
- `list[str]`: List of dependency identifiers

#### Class: `RoutingDecision`

Routing decision result.

**Attributes:**
- `primary_building` (str): Target building
- `primary_station` (Optional[str]): Target station (if Factory)
- `supporting_buildings` (list[str]): Supporting buildings
- `routing_reason` (str): Reason for routing
- `priority` (Priority): Work priority
- `estimated_complexity` (str): Complexity estimate
- `dependencies` (list[str]): Dependencies
- `confidence` (float): Routing confidence (0.0-1.0)

**Methods:**

##### `to_dict() -> dict`

Convert to dictionary.

**Returns:**
- `dict`: Dictionary representation

---

## Escalation API

### Module: `controltower.escalation`

Policy-driven escalation handling.

#### Class: `EscalationEngine`

Enforces escalation policy.

**Methods:**

##### `check_ticket(ticket_data: dict) -> list[Escalation]`

Check ticket for escalation conditions.

**Parameters:**
- `ticket_data` (dict): Ticket information with keys:
  - `id` (str): Ticket ID
  - `status` (str): Current status
  - `started_at` (str, optional): Start timestamp
  - `blocked_at` (str, optional): Blocked timestamp
  - `turns` (int, optional): Turn count
  - `cost` (float, optional): Cost so far
  - `retries` (int, optional): Retry count
  - `station` (str, optional): Current station

**Returns:**
- `list[Escalation]`: List of triggered escalations

**Example:**
```python
from controltower.escalation import EscalationEngine

engine = EscalationEngine()
ticket = {
    "id": "TICKET-001",
    "status": "active",
    "started_at": "2026-01-23T10:00:00",
    "turns": 25,
    "cost": 0.60,
    "station": "builder"
}

escalations = engine.check_ticket(ticket)
for esc in escalations:
    print(f"{esc.escalation_type.value}: {esc.violation_details}")
    print(f"Action: {esc.action.value}")
```

##### `execute_action(ticket: dict, action: EscalationAction, params: dict) -> Escalation`

Execute an escalation action.

**Parameters:**
- `ticket` (dict): Ticket data
- `action` (EscalationAction): Action to execute
- `params` (dict): Action parameters

**Returns:**
- `Escalation`: Escalation event record

**Example:**
```python
from controltower.escalation import EscalationAction

escalation = engine.execute_action(
    ticket=ticket,
    action=EscalationAction.NOTIFY,
    params={"level": "warn", "message": "Time threshold exceeded"}
)
```

##### `escalate_to_system(issue: dict) -> Escalation`

Escalate issue to system level.

**Parameters:**
- `issue` (dict): Issue details with keys:
  - `ticket_id` (str): Ticket ID
  - `source` (str): Source building
  - `issue_type` (str): Issue type
  - `severity` (str): Severity level
  - `description` (str): Description
  - `context` (dict, optional): Additional context

**Returns:**
- `Escalation`: System escalation record

**Example:**
```python
escalation = engine.escalate_to_system({
    "ticket_id": "TICKET-001",
    "source": "factory",
    "issue_type": "threshold_violation",
    "severity": "high",
    "description": "Cost exceeded budget",
    "context": {"cost": 0.75, "budget": 0.50}
})
```

##### `handle_factory_escalation(ticket_data: dict, violation_type: str) -> Escalation`

Handle escalation request from Factory.

**Parameters:**
- `ticket_data` (dict): Ticket information
- `violation_type` (str): Type of violation

**Returns:**
- `Escalation`: Escalation with recommended action

##### `history(limit: int = 20) -> list[dict]`

Get recent escalation events.

**Parameters:**
- `limit` (int, optional): Maximum events to return. Default: 20

**Returns:**
- `list[dict]`: Recent escalation events

---

## Execution Plans API

### Module: `controltower.execution_plans`

Detailed execution plan generation.

#### Class: `FactoryExecutionPlan`

Complete execution plan for Factory.

**Attributes:**
- `plan_id` (str): Plan ID
- `directive_id` (str): Associated directive
- `goal` (str): Plan goal
- `phases` (list[PhaseDefinition]): Work phases
- `station_assignments` (list[StationAssignment]): Station allocations
- `thresholds` (ThresholdConfig): Execution limits
- `escalation_rules` (EscalationConfig): Escalation configuration
- `success_criteria` (list[str]): Success criteria
- `created_at` (str): Creation timestamp
- `approved_at` (str, optional): Approval timestamp

**Methods:**

##### `validate() -> bool`

Validate the execution plan.

**Returns:**
- `bool`: True if valid

**Example:**
```python
from controltower.execution_plans import FactoryExecutionPlan

plan = FactoryExecutionPlan(...)
if plan.validate():
    print("Plan is valid!")
```

##### `to_dict() -> dict`

Convert to dictionary.

**Returns:**
- `dict`: Dictionary representation

##### `to_json() -> str`

Convert to JSON string.

**Returns:**
- `str`: JSON representation

##### `get_total_estimated_time() -> int`

Get total estimated time.

**Returns:**
- `int`: Total time in minutes

##### `get_total_estimated_cost() -> float`

Get total estimated cost.

**Returns:**
- `float`: Total cost in dollars

##### `get_phase_by_name(name: str) -> Optional[PhaseDefinition]`

Get phase by name.

**Parameters:**
- `name` (str): Phase name

**Returns:**
- `Optional[PhaseDefinition]`: Phase if found

##### `get_phases_for_station(station: str) -> list[PhaseDefinition]`

Get phases for a station.

**Parameters:**
- `station` (str): Station name

**Returns:**
- `list[PhaseDefinition]`: Phases for that station

#### `create_execution_plan(...) -> FactoryExecutionPlan`

Factory function to create execution plan.

**Parameters:**
- `plan_id` (str): Plan ID
- `directive_id` (str): Directive ID
- `goal` (str): Goal description
- `phases` (list[dict]): Phase dictionaries
- `thresholds` (dict): Threshold configuration
- `escalation_rules` (dict): Escalation rules
- `success_criteria` (list[str]): Success criteria

**Returns:**
- `FactoryExecutionPlan`: Created plan

**Example:**
```python
from controltower.execution_plans import create_execution_plan

plan = create_execution_plan(
    plan_id="PLAN-001",
    directive_id="DIR-001",
    goal="Implement OAuth",
    phases=[
        {
            "name": "Setup",
            "description": "Install dependencies",
            "station": "builder",
            "estimated_time_minutes": 5,
            "estimated_cost_dollars": 0.15,
            "success_criteria": ["Dependencies installed"],
            "dependencies": []
        }
    ],
    thresholds={
        "max_time_minutes": 20,
        "max_cost_dollars": 0.50,
        "max_turns": 30
    },
    escalation_rules={
        "time_exceeded_action": "notify",
        "cost_exceeded_action": "abort"
    },
    success_criteria=["OAuth working", "Tests passing"]
)
```

---

## Decisions API

### Module: `controltower.decisions`

Strategic decision recording.

#### `create(title: str, context: str, options: list[str], choice: str, rationale: str) -> str`

Record a strategic decision.

**Parameters:**
- `title` (str): Decision title
- `context` (str): Decision context
- `options` (list[str]): Available options
- `choice` (str): Chosen option
- `rationale` (str): Rationale for choice

**Returns:**
- `str`: Decision ID

**Example:**
```python
from controltower.decisions import create

decision_id = create(
    title="Choose authentication method",
    context="Need to add user authentication",
    options=["OAuth", "JWT", "Session-based"],
    choice="OAuth",
    rationale="Best security and user experience"
)
```

---

## Projects API

### Module: `controltower.projects`

Project registry and tracking.

#### `scan() -> int`

Scan workspace for projects.

**Returns:**
- `int`: Number of projects found

**Example:**
```python
from controltower.projects import scan

count = scan()
print(f"Found {count} projects")
```

#### `list() -> list[dict]`

List all registered projects.

**Returns:**
- `list[dict]`: Project information

**Example:**
```python
from controltower.projects import list as list_projects

projects = list_projects()
for p in projects:
    print(f"{p['name']}: {p['status']}")
```

---

## Swarms API

### Module: `controltower.swarms`

Multi-agent swarm coordination.

#### `launch_swarm(profile: str, question: str) -> dict`

Launch a reasoning swarm.

**Parameters:**
- `profile` (str): Swarm profile ("AUDIT", "IDEATION", "DECISION", etc.)
- `question` (str): Question for swarm

**Returns:**
- `dict`: Swarm results

**Example:**
```python
from controltower.swarms import launch_swarm

results = launch_swarm(
    profile="AUDIT",
    question="What's wrong with this authentication code?"
)
```

---

## Integration Patterns

### Pattern 1: Directive → Execution Flow

```python
from controltower.directives import issue
from controltower.planner import create_plan, review_plan, fire_plan
from controltower.coordinator import get_coordinator
from controltower.router import WorkRouter

# 1. Issue directive
directive_id = issue("Implement user authentication")

# 2. Create plan
plan = create_plan(directive="Implement user authentication")

# 3. Iterate on plan (3-5 times)
for i in range(3):
    # Add details
    plan.goal = "Add OAuth authentication"
    plan.phases.append({
        "name": f"Phase {i+1}",
        "description": "..."
    })
    plan.add_iteration([f"Iteration {i+1} changes"])

# 4. Review plan
coordinator = get_coordinator()
review = coordinator.review_plan(plan)

if review.decision == ReviewDecision.APPROVE:
    # 5. Route work
    router = WorkRouter()
    decision = router.route_work(plan.directive)
    
    # 6. Fire plan
    if fire_plan(plan):
        # 7. Send to Factory
        handoff_id = plan.send_to_factory()
        print(f"Sent to Factory: {handoff_id}")
```

### Pattern 2: Escalation Handling

```python
from controltower.escalation import EscalationEngine, EscalationAction

engine = EscalationEngine()

# Check ticket for violations
ticket = {...}  # From Factory
escalations = engine.check_ticket(ticket)

# Handle each escalation
for esc in escalations:
    if esc.action == EscalationAction.NOTIFY:
        print(f"Notification: {esc.violation_details}")
    elif esc.action == EscalationAction.ABORT:
        print(f"Aborting ticket: {esc.ticket_id}")
        # Send abort command to Factory
```

### Pattern 3: Resource Allocation

```python
from controltower.coordinator import get_coordinator
from controltower.planner import create_plan

# Create plan
plan = create_plan("Implement feature X")
# ... add phases ...

# Allocate resources
coordinator = get_coordinator()
resources = coordinator.allocate_resources(plan)

print(f"Estimated time: {resources['estimated_time_minutes']} min")
print(f"Estimated cost: ${resources['estimated_cost_dollars']}")
print(f"Estimated tokens: {resources['estimated_tokens']}")

# Check if within budget
if resources['estimated_cost_dollars'] > 0.50:
    print("Over budget! Need approval.")
```

---

## Error Handling

All API functions may raise exceptions:

- `ValueError`: Invalid parameters
- `FileNotFoundError`: Required files not found
- `json.JSONDecodeError`: Invalid JSON configuration
- `KeyError`: Missing required keys in dictionaries

**Example:**
```python
try:
    directive_id = issue("Implement feature")
except ValueError as e:
    print(f"Invalid parameters: {e}")
except Exception as e:
    print(f"Unexpected error: {e}")
```

---

## Type Hints

All modules use Python type hints:

```python
from typing import Optional, List, Dict
from controltower.planner import ExecutionPlan

def process_plan(plan: ExecutionPlan) -> Optional[str]:
    if plan.can_execute():
        return plan.send_to_factory()
    return None
```

---

## CLI Usage

All modules support CLI usage:

```bash
# Directives
python controltower/directives.py issue "add feature"
python controltower/directives.py status
python controltower/directives.py complete DIR-001

# Router
python controltower/router.py "implement OAuth" --priority P1 --json

# Escalation
python controltower/escalation.py rules
python controltower/escalation.py history --limit 10
python controltower/escalation.py test --trigger time_exceeded

# Projects
python controltower/projects.py scan
python controltower/projects.py list
python controltower/projects.py status
```

---

**API Version:** 2.0  
**Last Updated:** 2026-01-23  
**Status:** Complete (Sprint 2)
