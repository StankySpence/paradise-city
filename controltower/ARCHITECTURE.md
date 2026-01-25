# Control Tower Architecture

**Deep Dive into Design Decisions and Implementation**

This document provides a comprehensive architectural overview of Control Tower, explaining design decisions, implementation patterns, and the rationale behind key choices.

## Table of Contents

1. [Architectural Overview](#architectural-overview)
2. [Design Principles](#design-principles)
3. [Layer Architecture](#layer-architecture)
4. [Module Design](#module-design)
5. [Data Flow Patterns](#data-flow-patterns)
6. [Configuration System](#configuration-system)
7. [Integration Patterns](#integration-patterns)
8. [Scalability Considerations](#scalability-considerations)
9. [Migration Journey](#migration-journey)
10. [Future Evolution](#future-evolution)

---

## Architectural Overview

### The Problem We Solved

Before Control Tower, Paradise City had a distributed orchestration problem:

**Original Architecture (City Hall + Factory):**
```
┌─────────────┐
│  City Hall  │ Strategic decisions, swarms, directives
└──────┬──────┘
       │ Directive
       ↓
┌─────────────┐
│   Factory   │ Planning + Routing + Escalation + Execution
└─────────────┘
```

**Problems:**
1. Factory had both strategic (planning, routing) and tactical (execution) responsibilities
2. Unclear separation of concerns
3. Difficult to scale orchestration independently from execution
4. Escalation policy buried in execution layer
5. "City Hall" metaphor didn't convey command/control nature

### The Solution: Control Tower

**New Architecture:**
```
┌──────────────────────────────────────────────────────┐
│                  Control Tower                        │
│                                                       │
│  Strategic Layer:                                     │
│  • Swarms      • Decisions    • Directives           │
│  • Projects    • Registry                            │
│                                                       │
│  Orchestration Layer:                                │
│  • Planner     • Coordinator  • Router               │
│  • Escalation  • Execution Plans                     │
│                                                       │
└───────────────────┬──────────────────────────────────┘
                    │ Execution Plans
                    ↓
            ┌───────────────┐
            │    Factory    │
            │  (Pure Exec)  │
            └───────────────┘
```

**Benefits:**
1. Clear separation: Command (Control Tower) vs Execution (Factory)
2. Centralized orchestration logic
3. Better metaphor (air traffic control)
4. Scalable architecture
5. Easier to test and maintain

---

## Design Principles

### 1. Separation of Concerns

**Strategic vs Tactical vs Execution:**

- **Strategic (Control Tower):** What should we do? Why?
- **Tactical (Control Tower):** How should we coordinate? Who does what?
- **Execution (Factory):** Do the work. Report status.

This separation allows each layer to evolve independently.

### 2. Iterative Planning

**3-5 Iteration Loop:**

Plans are not created in one shot. They go through 3-5 iterations of refinement:

```
Iteration 1: Initial draft
Iteration 2: Add constraints
Iteration 3: Refine phases
Iteration 4: Optimize resources (optional)
Iteration 5: Final polish (optional)
```

**Rationale:**
- Complex work needs refinement
- Early iterations catch issues
- Coordinator provides feedback
- Quality improves with iteration

### 3. Policy-Driven Escalation

Escalation is not ad-hoc. It follows defined policies:

```
Threshold Violation → Policy Lookup → Action Execution → Logging
```

**Benefits:**
- Consistent handling
- Auditable decisions
- Configurable without code changes
- Predictable behavior

### 4. Configuration Over Code

Routing rules, escalation policies, and resource limits are in JSON config files, not hardcoded.

**Benefits:**
- Easy to adjust without code changes
- Environment-specific configurations
- Version controlled
- Testable

### 5. Message-Based Integration

Buildings communicate via Postal (message passing), not direct calls.

**Benefits:**
- Loose coupling
- Async communication
- Scalable
- Traceable

---

## Layer Architecture

### Strategic Layer

**Purpose:** High-level decision making and multi-agent coordination

**Components:**

#### Directives (`directives.py`)
- **Responsibility:** Issue and track strategic orders
- **State:** Stored in `~/.autonomous/paradise-city/controltower/directives/`
- **Lifecycle:** Created → Planning → Executing → Completed
- **Integration:** Triggers planning loop, receives completion reports

#### Decisions (`decisions.py`)
- **Responsibility:** Record strategic decisions with rationale
- **State:** Stored in `~/.autonomous/paradise-city/controltower/decisions/`
- **Format:** Markdown with context, options, choice, rationale
- **Use Case:** Audit trail, learning from past decisions

#### Projects (`projects.py`)
- **Responsibility:** Project registry and health tracking
- **State:** SQLite database `projects.db`
- **Discovery:** Scans workspace for project markers
- **Tracking:** Status, health, last activity

#### Swarms (`swarms.py`)
- **Responsibility:** Multi-agent reasoning coordination
- **Profiles:** Pre-configured swarm types (AUDIT, IDEATION, etc.)
- **Agents:** Claude, Gemini, Kiro with different reasoning modes
- **Output:** Synthesized multi-perspective analysis

#### Registry (`registry.py`)
- **Responsibility:** City-wide work visibility
- **State:** `registry.json` with all work items
- **Purpose:** Single source of truth for what's happening
- **Queries:** Status, dependencies, bottlenecks

### Orchestration Layer

**Purpose:** Tactical coordination and policy enforcement

#### Planner (`planner.py`)

**Design Pattern:** Iterative Refinement

```python
class ExecutionPlan:
    iterations: list[PlanIteration]  # History of refinements
    current_iteration: int           # Where we are
    status: PlanStatus               # Lifecycle state
    
    def add_iteration(changes) -> PlanIteration
    def can_execute() -> bool
    def send_to_factory() -> str
```

**Key Decisions:**
- Minimum 3 iterations (quality threshold)
- Maximum 5 iterations (prevent infinite refinement)
- Auto-approve after 3 if no issues
- Iteration history preserved for learning

**State Management:**
- Plans saved as markdown in `~/.autonomous/paradise-city/controltower/plans/`
- Filename: `YYYY-MM-DD-plan-HHMMSS.md`
- Human-readable format for debugging

#### Coordinator (`coordinator.py`)

**Design Pattern:** Quality Gate

```python
class Coordinator:
    def review_plan(plan) -> CoordinatorReview
    def coordinate_buildings(plan) -> dict
    def allocate_resources(plan) -> dict
```

**Review Criteria:**
1. Minimum iterations met
2. Goal is clear and detailed
3. Phases are concrete
4. Stations identified
5. Success criteria defined

**Resource Allocation:**
- Base estimates per phase
- Complexity multipliers
- Per-phase breakdown
- Total aggregation

**Key Decisions:**
- Coordinator is stateless (functional)
- Reviews are deterministic
- Resource estimates are conservative

#### Router (`router.py`)

**Design Pattern:** Rule-Based Routing with Confidence Scores

```python
class WorkRouter:
    buildings: dict          # Building capabilities
    routing_rules: dict      # Pattern matching rules
    
    def route_work(description, context) -> RoutingDecision
```

**Routing Algorithm:**
1. Pattern matching against description
2. Priority detection from keywords
3. Dependency analysis
4. Complexity estimation
5. Confidence scoring

**Key Decisions:**
- Pattern-based (not ML) for predictability
- Confidence scores for transparency
- Fallback to default building (Factory)
- Supporting buildings identified

**Configuration:**
- `buildings.json` - Capabilities and capacities
- `routing_rules.json` - Pattern → Building mappings
- `priorities.json` - Priority keyword detection

#### Escalation (`escalation.py`)

**Design Pattern:** Policy Engine with Action Execution

```python
class EscalationEngine:
    rules: list[EscalationRule]
    
    def check_ticket(ticket_data) -> list[Escalation]
    def execute_action(ticket, action, params) -> Escalation
```

**Escalation Flow:**
```
1. Check ticket against rules
2. Identify violations
3. Lookup action for violation type
4. Check cooldown period
5. Execute action
6. Log escalation
7. Create action artifacts (files for orchestrator)
```

**Action Execution:**
- `NOTIFY` → Write to notifications.log
- `SPAWN_HELPER` → Create helper_requests/*.json
- `REASSIGN` → Create reassign_requests/*.json
- `ESCALATE_HUMAN` → Create human_review/*.json
- `ABORT` → Create abort_requests/*.json

**Key Decisions:**
- File-based action artifacts (orchestrator picks up)
- Cooldown periods prevent spam
- Configurable thresholds
- Audit trail in escalation.jsonl

#### Execution Plans (`execution_plans.py`)

**Design Pattern:** Structured Data Transfer Object

```python
@dataclass
class FactoryExecutionPlan:
    plan_id: str
    directive_id: str
    goal: str
    phases: list[PhaseDefinition]
    station_assignments: list[StationAssignment]
    thresholds: ThresholdConfig
    escalation_rules: EscalationConfig
    success_criteria: list[str]
    
    def validate() -> bool
    def to_dict() -> dict
```

**Validation:**
- All required fields present
- All phases valid
- Dependencies satisfied
- Station assignments match phases
- Thresholds reasonable

**Key Decisions:**
- Immutable once created
- Self-validating
- JSON serializable
- Factory-agnostic format

---

## Data Flow Patterns

### Pattern 1: Directive Issuance

```
User → directives.py
         ↓
    Create Directive
         ↓
    Trigger Planning Loop
         ↓
    planner.py creates ExecutionPlan
         ↓
    coordinator.py reviews (3-5 iterations)
         ↓
    router.py determines target
         ↓
    execution_plans.py generates detailed plan
         ↓
    Postal sends to Factory
         ↓
    Factory creates ticket
         ↓
    Factory executes
         ↓
    Factory reports status → Control Tower
```

### Pattern 2: Escalation Handling

```
Factory detects threshold violation
         ↓
    Postal sends escalation request
         ↓
    escalation.py receives request
         ↓
    Check against escalation rules
         ↓
    Determine action (NOTIFY/ABORT/etc)
         ↓
    Execute action
         ↓
    Create action artifact file
         ↓
    Log escalation event
         ↓
    Postal sends response to Factory
         ↓
    Factory applies decision
```

### Pattern 3: Status Monitoring

```
Control Tower (periodic check)
         ↓
    escalation.py.check_factory_tickets()
         ↓
    Read Factory ticket files
         ↓
    Check each against rules
         ↓
    Proactive escalation if needed
         ↓
    Execute actions
         ↓
    Factory receives commands
```

---

## Configuration System

### Design Philosophy

**Principle:** Configuration is code, but easier to change.

All configuration is:
1. JSON format (human-readable, version-controllable)
2. Validated on load
3. Has sensible defaults
4. Environment-specific (dev/prod)

### Configuration Files

#### `config/buildings.json`

**Purpose:** Define building capabilities and capacities

```json
{
  "factory": {
    "capabilities": ["implement", "build", "create", "add", "modify"],
    "stations": ["builder", "researcher", "verifier", "integrator"],
    "max_concurrent_tickets": 10,
    "cost_per_hour": 5.0,
    "accepts_execution_plans": true
  },
  "testtrack": {
    "capabilities": ["test", "verify", "validate", "check"],
    "max_concurrent_tests": 5,
    "cost_per_hour": 2.0,
    "accepts_execution_plans": false
  }
}
```

**Usage:**
- Router uses capabilities for routing decisions
- Coordinator uses capacities for resource allocation
- Planner uses accepts_execution_plans flag

#### `config/routing_rules.json`

**Purpose:** Pattern-based routing rules

```json
{
  "patterns": [
    {
      "pattern": "implement|add|create|build",
      "building": "factory",
      "confidence": 0.9,
      "keywords": ["feature", "functionality", "component"]
    },
    {
      "pattern": "test|verify|validate",
      "building": "testtrack",
      "confidence": 0.9,
      "keywords": ["test", "spec", "validation"]
    }
  ],
  "default_building": "factory",
  "multi_building_keywords": ["integrate", "end-to-end", "full-stack"]
}
```

**Pattern Matching:**
- Regex patterns against work description
- Confidence scores for transparency
- Keywords for additional context
- Default fallback

#### `config/escalation_policy.json`

**Purpose:** Escalation thresholds and actions

```json
{
  "time_exceeded": {
    "action": "notify",
    "threshold_multiplier": 1.5,
    "max_extensions": 2
  },
  "cost_exceeded": {
    "action": "abort",
    "threshold_multiplier": 2.0,
    "notify_user": true
  },
  "turns_exceeded": {
    "action": "route_repair",
    "threshold_multiplier": 1.5,
    "max_retries": 3
  }
}
```

**Policy Enforcement:**
- Threshold multipliers allow flexibility
- Max extensions prevent infinite loops
- Actions are configurable per violation type

#### `config/resource_limits.json`

**Purpose:** System-wide resource limits

```json
{
  "max_concurrent_directives": 5,
  "max_swarm_size": 4,
  "default_time_budget_minutes": 20,
  "default_cost_budget_dollars": 0.50,
  "max_plan_iterations": 5,
  "min_plan_iterations": 3
}
```

**Resource Management:**
- Prevents resource exhaustion
- Provides defaults for planning
- Enforces system limits

---

## Integration Patterns

### Pattern 1: Message-Based Communication (Postal)

**Design:** Async message passing via Postal service

```python
# Control Tower → Factory
postal.send(
    source="controltower",
    destination="factory",
    work_item_id=plan_id,
    payload={
        "type": "execution_plan",
        "plan": {...}
    },
    priority="normal"
)

# Factory → Control Tower
postal.send(
    source="factory",
    destination="controltower",
    work_item_id=ticket_id,
    payload={
        "type": "status_update",
        "status": "in_progress",
        "progress": {...}
    }
)
```

**Benefits:**
- Loose coupling
- Async (non-blocking)
- Traceable (Postal logs)
- Scalable

### Pattern 2: File-Based Action Artifacts

**Design:** Escalation actions create files that orchestrator picks up

```
escalations/
├── notifications.log
├── human_review/
│   └── ESC-20260123-001.json
├── helper_requests/
│   └── ESC-20260123-002.json
├── reassign_requests/
│   └── ESC-20260123-003.json
└── abort_requests/
    └── ESC-20260123-004.json
```

**Benefits:**
- Decoupled (no direct calls)
- Persistent (survives restarts)
- Auditable (files are records)
- Testable (easy to mock)

### Pattern 3: Polling for Proactive Monitoring

**Design:** Control Tower periodically checks Factory tickets

```python
def check_factory_tickets() -> list[Escalation]:
    escalations = []
    for ticket_file in factory_tickets_dir.glob("*.json"):
        ticket_data = load_ticket(ticket_file)
        violations = check_ticket(ticket_data)
        escalations.extend(violations)
    return escalations
```

**Benefits:**
- Proactive (catches issues early)
- Independent (doesn't rely on Factory reporting)
- Comprehensive (checks all tickets)

---

## Scalability Considerations

### Current Scale

**Designed for:**
- 1-10 concurrent directives
- 10-50 concurrent Factory tickets
- 1-5 concurrent swarms
- Single Control Tower instance

### Scaling Strategies

#### Horizontal Scaling (Future)

**Multiple Control Towers:**
```
┌─────────────────┐     ┌─────────────────┐
│ Control Tower A │     │ Control Tower B │
│   (Region 1)    │     │   (Region 2)    │
└────────┬────────┘     └────────┬────────┘
         │                       │
         └───────────┬───────────┘
                     ↓
              ┌──────────────┐
              │ Load Balancer│
              └──────────────┘
```

**Challenges:**
- Directive coordination
- Shared state management
- Escalation routing

#### Vertical Scaling (Current)

**Optimization Opportunities:**
1. Cache routing decisions
2. Parallel plan iterations
3. Async status updates
4. Database indexing
5. Connection pooling

### Performance Targets

**Current Performance:**
- Planning loop: < 30 seconds
- Routing decision: < 1 second
- Execution plan generation: < 5 seconds
- Escalation check: < 1 second
- Status update processing: < 1 second

**Optimization Needed If:**
- Planning loop > 60 seconds
- Routing decision > 5 seconds
- Escalation check > 5 seconds

---

## Migration Journey

### Phase 1: Rename (Sprint 1)

**Goal:** Rename City Hall → Control Tower

**Changes:**
- Directory: `cityhall/` → `controltower/`
- Imports: All references updated
- Paths: Configuration paths updated
- Postal: Routes updated
- Data: Directories migrated

**Challenges:**
- Finding all references
- Updating Postal routes
- Migrating data safely

**Solutions:**
- Migration script with verification
- Backup before changes
- Comprehensive search for references

### Phase 2: Move Orchestration (Sprint 2)

**Goal:** Move planning, routing, escalation from Factory

**Changes:**
- `factory/planning_loop.py` → `controltower/planner.py`
- `factory/supervisor.py` → `controltower/coordinator.py`
- Extract routing → `controltower/router.py`
- `factory/escalation.py` → `controltower/escalation.py`
- Create `controltower/execution_plans.py`

**Challenges:**
- Maintaining backward compatibility
- Updating Factory integration
- Testing new interfaces

**Solutions:**
- Phased migration
- Comprehensive tests
- Integration testing

### Phase 3: Integration (Sprint 3 - In Progress)

**Goal:** Full integration and documentation

**Tasks:**
- Update directives.py to use orchestration
- Simplify Factory orchestrator
- Integration testing
- Documentation completion
- Performance validation

---

## Future Evolution

### Near-Term Enhancements

#### 1. Advanced Routing

**Current:** Pattern-based routing  
**Future:** ML-based routing with learning

```python
class MLRouter(WorkRouter):
    def __init__(self):
        self.model = load_routing_model()
    
    def route_work(self, description, context):
        features = extract_features(description, context)
        prediction = self.model.predict(features)
        return RoutingDecision(...)
```

#### 2. Predictive Escalation

**Current:** Reactive (check after violation)  
**Future:** Predictive (forecast violations)

```python
def predict_violations(ticket_data) -> list[PredictedViolation]:
    trajectory = analyze_trajectory(ticket_data)
    predictions = []
    if will_exceed_time(trajectory):
        predictions.append(PredictedViolation(...))
    return predictions
```

#### 3. Multi-Building Coordination

**Current:** Single building per directive  
**Future:** Parallel multi-building execution

```python
def coordinate_multi_building(plan):
    factory_plan = extract_factory_phases(plan)
    testtrack_plan = extract_test_phases(plan)
    
    # Execute in parallel
    factory_result = execute_async(factory_plan)
    testtrack_result = execute_async(testtrack_plan)
    
    # Synchronize results
    return merge_results([factory_result, testtrack_result])
```

### Long-Term Vision

#### 1. Regional Control Towers

Multiple Control Towers for different regions/domains:

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│ Control Tower   │     │ Control Tower   │     │ Control Tower   │
│   (Frontend)    │     │   (Backend)     │     │   (Infra)       │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

#### 2. Autonomous Optimization

Control Tower learns and optimizes itself:

- Routing rules learned from outcomes
- Escalation policies tuned automatically
- Resource estimates improved over time
- Planning iterations optimized

#### 3. Multi-Agent Orchestration

Beyond swarms - full multi-agent workflows:

```
Control Tower orchestrates:
- Research agents
- Implementation agents
- Testing agents
- Review agents
- Deployment agents
```

---

## Design Decisions Log

### Decision 1: Why 3-5 Iterations?

**Context:** How many planning iterations?

**Options:**
1. Single-shot planning
2. Fixed 3 iterations
3. Variable 3-5 iterations
4. Unlimited iterations

**Choice:** Variable 3-5 iterations

**Rationale:**
- 3 minimum ensures quality
- 5 maximum prevents infinite refinement
- Variable allows flexibility
- Empirically tested sweet spot

### Decision 2: Why File-Based Action Artifacts?

**Context:** How should escalation actions be communicated?

**Options:**
1. Direct function calls
2. Message passing
3. File-based artifacts
4. Database records

**Choice:** File-based artifacts

**Rationale:**
- Decoupled (no direct dependencies)
- Persistent (survives restarts)
- Auditable (files are records)
- Simple (no complex messaging)
- Testable (easy to mock)

### Decision 3: Why JSON Configuration?

**Context:** How to configure routing, escalation, etc.?

**Options:**
1. Hardcoded in Python
2. JSON files
3. YAML files
4. Database tables

**Choice:** JSON files

**Rationale:**
- Human-readable
- Version-controllable
- Standard library support
- No external dependencies
- Easy to validate

### Decision 4: Why Message-Based Integration?

**Context:** How should buildings communicate?

**Options:**
1. Direct function calls
2. REST APIs
3. Message passing (Postal)
4. Shared database

**Choice:** Message passing (Postal)

**Rationale:**
- Loose coupling
- Async (non-blocking)
- Traceable (logs)
- Scalable (can add queue later)
- Consistent pattern

### Decision 5: Why Separate Strategic and Orchestration Layers?

**Context:** Should these be separate or combined?

**Options:**
1. Single monolithic layer
2. Separate strategic and orchestration
3. Three layers (strategic, tactical, operational)

**Choice:** Separate strategic and orchestration

**Rationale:**
- Clear separation of concerns
- Strategic can evolve independently
- Orchestration can be reused
- Easier to test
- Better modularity

---

## Conclusion

Control Tower represents a significant architectural evolution for Paradise City. By separating command from execution, centralizing orchestration logic, and implementing policy-driven escalation, we've created a scalable, maintainable, and extensible system.

The architecture is designed to evolve: from pattern-based routing to ML-based routing, from reactive escalation to predictive escalation, from single Control Tower to regional Control Towers.

The key to this evolution is the strong separation of concerns, configuration-driven behavior, and message-based integration that allows components to evolve independently while maintaining system coherence.

---

**Document Version:** 1.0  
**Last Updated:** 2026-01-23  
**Status:** Living Document (will evolve with system)
