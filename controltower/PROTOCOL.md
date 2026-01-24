# Control Tower Protocol

**Building:** Control Tower  
**Purpose:** Command Center - Strategic Decisions, Orchestration, Multi-Agent Swarms  
**Status:** Active (Sprint 1 Complete, Sprint 2 In Progress)

---

## The Metaphor

Control Tower is the city's command center - like an air traffic control tower coordinating all activity across Paradise City. All work is visible here, strategic decisions are made, multi-agent swarms are launched, and orchestration happens before work is dispatched to execution buildings.

**Key Concept:** Control Tower provides both **strategic direction** (what to do) and **tactical orchestration** (how to coordinate it), then delegates pure execution to specialized buildings like Kitchen.

## Workflow

```
INTEL → ANALYZE → DECIDE → DISPATCH
```

| Stage | Description |
|-------|-------------|
| **Intel** | Gather information from all buildings |
| **Analyze** | Use swarms for multi-perspective analysis |
| **Decide** | Make strategic decisions |
| **Dispatch** | Route work to appropriate buildings |

## Directory Structure (Runtime)

```
~/.autonomous/paradise-city/controltower/
├── registry.json     # All work items city-wide
├── ledger.md         # Unified command view
├── dashboard/        # Status displays
├── decisions/        # Decision records
├── directives/       # Directive tracking
├── projects.db       # Project registry
├── plans/            # Execution plans (Sprint 2)
└── swarms/
    ├── profiles/     # Pre-built swarm configs
    ├── sessions/     # Active swarms
    └── history/      # Completed swarms
```

## Current Architecture (Sprint 2 Complete)

### Strategic Layer
- **Directives** (`directives.py`) - Issue and track strategic directives
- **Decisions** (`decisions.py`) - Record and approve decisions
- **Projects** (`projects.py`) - Project registry and tracking
- **Swarms** (`swarms.py`) - Multi-agent coordination
- **Registry** (`registry.py`) - City-wide work visibility

### Orchestration Layer (Sprint 2 Complete)
- **Planner** (`planner.py`) - 3-5 iteration planning loop
- **Coordinator** (`coordinator.py`) - Plan review and approval
- **Router** (`router.py`) - Work routing decisions
- **Escalation** (`escalation.py`) - Policy enforcement
- **Execution Plans** (`execution_plans.py`) - Detailed plan generation for Kitchen

## Orchestration Layer Details

### Planner Module (`planner.py`)

The Planner implements the 3-5 iteration planning loop:

**Key Classes:**
- `ExecutionPlan` - Represents a plan with iteration history
- `PlanIteration` - Individual planning iteration
- `PlanStatus` - Plan lifecycle states (drafting, reviewing, approved, executing, completed)

**Planning Process:**
1. Create initial plan from directive
2. Iterate 3-5 times, refining with each pass
3. Add phases, constraints, and station assignments
4. Review and approve after minimum iterations
5. Convert to Kitchen-compatible format
6. Send to Kitchen via Postal

**Key Methods:**
- `create_plan()` - Initialize new execution plan
- `add_iteration()` - Add planning iteration
- `can_execute()` - Check if plan is ready
- `send_to_kitchen()` - Dispatch plan to Kitchen
- `to_kitchen_format()` - Convert to Kitchen payload

### Coordinator Module (`coordinator.py`)

The Coordinator reviews plans and coordinates buildings:

**Key Classes:**
- `Coordinator` - Main coordination logic
- `ReviewDecision` - Review outcomes (approve, iterate, refire, reject)
- `CoordinatorReview` - Review result with suggestions

**Coordination Functions:**
- `review_plan()` - Review execution plan quality
- `coordinate_buildings()` - Determine which buildings are needed
- `allocate_resources()` - Estimate time, cost, tokens
- `coordinate_stations()` - Assign phases to stations

**Review Criteria:**
- Minimum 3 iterations completed
- Clear goal defined
- Concrete phases specified
- Stations identified
- Success criteria present

### Router Module (`router.py`)

The Router determines where work should go:

**Key Classes:**
- `WorkRouter` - Main routing engine
- `RoutingDecision` - Routing result with confidence
- `Priority` - Work priority levels (P0-P3)

**Routing Logic:**
- Pattern matching against work description
- Priority detection from keywords
- Dependency analysis
- Complexity estimation
- Building capability matching

**Configuration:**
- `buildings.json` - Building capabilities
- `routing_rules.json` - Pattern-based routing
- `priorities.json` - Priority keywords

**Key Methods:**
- `route_work()` - Main routing decision
- `route_to_kitchen_station()` - Kitchen station selection
- `detect_priority()` - Priority level detection
- `analyze_dependencies()` - Dependency identification

### Escalation Module (`escalation.py`)

The Escalation Engine enforces policy:

**Key Classes:**
- `EscalationEngine` - Main escalation logic
- `EscalationRule` - Rule definition
- `Escalation` - Escalation event
- `EscalationType` - Types of violations
- `EscalationAction` - Actions to take

**Escalation Types:**
- `TIME_EXCEEDED` - Work taking too long
- `COST_EXCEEDED` - Budget overrun
- `TURNS_EXCEEDED` - Too many iterations
- `BLOCKED_TOO_LONG` - Stuck waiting
- `RETRIES_EXCEEDED` - Too many failures
- `DEADLOCK` - Circular dependencies
- `STALE_WORKER` - Unresponsive worker

**Escalation Actions:**
- `NOTIFY` - Log and alert
- `SPAWN_HELPER` - Add another worker
- `REASSIGN` - Move to different station
- `ESCALATE_HUMAN` - Require human review
- `ABORT` - Kill the work
- `RETRY` - Attempt different approach

**Key Methods:**
- `check_ticket()` - Check for violations
- `execute_action()` - Execute escalation action
- `escalate_to_system()` - System-level escalation
- `handle_kitchen_escalation()` - Handle Kitchen requests

### Execution Plans Module (`execution_plans.py`)

Generates detailed plans for Kitchen:

**Key Classes:**
- `KitchenExecutionPlan` - Complete execution plan
- `PhaseDefinition` - Individual work phase
- `StationAssignment` - Station allocation
- `ThresholdConfig` - Execution limits
- `EscalationConfig` - Escalation rules

**Plan Structure:**
```python
{
  "plan_id": "PLAN-001",
  "directive_id": "DIR-001",
  "goal": "Implement feature X",
  "phases": [
    {
      "name": "Phase 1",
      "station": "grill",
      "estimated_time_minutes": 5,
      "estimated_cost_dollars": 0.15,
      "success_criteria": [...]
    }
  ],
  "thresholds": {
    "max_time_minutes": 20,
    "max_cost_dollars": 0.50,
    "max_turns": 30
  },
  "escalation_rules": {
    "time_exceeded_action": "notify",
    "cost_exceeded_action": "abort"
  }
}
```

## Multi-Agent Swarms

Control Tower launches reasoning swarms that combine multiple agents (Claude, Gemini, Kiro) with different reasoning modes:

| Profile | Modes | Use Case |
|---------|-------|----------|
| **AUDIT** | 79, 41, 43, 80 | "What's wrong with this?" |
| **IDEATION** | 14, 13, 17, 59 | "What features should we add?" |
| **DECISION** | 45, 11, 49, 46 | "Should we do X or Y?" |
| **POSTMORTEM** | 39, 37, 40, 73 | "Why did this fail?" |
| **STRATEGY** | 55, 43, 42, 63 | "What's our competitive move?" |
| **RISK** | 79, 49, 20, 50 | "What could go wrong?" |

## Integration

### To Kitchen
- **Execution Plans:** Detailed plans with phases, stations, thresholds
- **Directives:** Strategic orders for work execution
- **Escalation Responses:** Decisions on threshold violations

### From Kitchen
- **Status Updates:** Progress reports on execution
- **Escalation Requests:** Threshold violations needing decisions
- **Completion Reports:** Final results and metrics

### To Test Track
- **Validation Requests:** Test and verification work
- **Quality Checks:** Automated testing directives

### To Repair Shop
- **Debug Requests:** Issues requiring investigation
- **Fix Directives:** Bug repair work

### To All Buildings
- **Directives:** Strategic decisions and orders
- **Policy Updates:** Changes to escalation or routing rules
- **Status Queries:** Request for building status

### From All Buildings
- **Escalations:** Issues requiring Control Tower attention
- **Status Reports:** Building health and capacity
- **Completion Notifications:** Work finished notifications

## Data Flow

### Directive → Execution Flow

```
1. User Request
   ↓
2. Control Tower receives request
   ↓
3. Strategic Analysis (optional)
   - Launch swarm for analysis
   - Record decision
   ↓
4. Create Directive
   - directives.py creates record
   ↓
5. Planning Loop (3-5 iterations)
   - planner.py creates plan
   - coordinator.py reviews
   - Iterate until approved
   ↓
6. Routing Decision
   - router.py determines target
   - Generates routing metadata
   ↓
7. Generate Execution Plan
   - execution_plans.py creates detailed plan
   - Includes phases, stations, thresholds
   ↓
8. Send to Kitchen
   - Via Postal service
   - Kitchen receives plan
   ↓
9. Kitchen Execution
   - Creates ticket from plan
   - Executes phases
   - Reports status
```

### Escalation Flow

```
1. Kitchen detects threshold violation
   ↓
2. Kitchen reports to Control Tower
   ↓
3. Control Tower evaluates
   - Checks escalation policy
   - Considers context
   ↓
4. Control Tower decides:
   - CONTINUE: Extend thresholds
   - ABORT: Stop work
   - ROUTE: Send to Repair Shop
   - ESCALATE: Notify user
   ↓
5. Control Tower executes decision
   - Sends command to Kitchen
   - Updates directive status
   - Logs decision
```

## Commands

### Directive Management
```bash
# Issue a directive
python controltower/directives.py issue "add feature X"

# Check directive status
python controltower/directives.py status

# Complete a directive
python controltower/directives.py complete DIR-XXX

# Self-improvement flow
python controltower/directives.py self-improve "improvement description"
```

### Project Management
```bash
# Scan for projects
python controltower/projects.py scan

# List all projects
python controltower/projects.py list

# Check project status
python controltower/projects.py status
```

### Routing
```bash
# Route work description
python controltower/router.py "implement OAuth authentication"

# Route with priority
python controltower/router.py "fix critical bug" --priority P0

# Output as JSON
python controltower/router.py "add tests" --json
```

### Escalation Management
```bash
# Check ticket for escalations
python controltower/escalation.py check --ticket TICKET-001

# Show escalation rules
python controltower/escalation.py rules

# View escalation history
python controltower/escalation.py history --limit 20

# Test escalation trigger
python controltower/escalation.py test --trigger time_exceeded
```

### Planning
```bash
# Plans are created programmatically via directives.py
# View plans in: ~/.autonomous/paradise-city/controltower/plans/
```

## Signals

| Signal | Meaning |
|--------|---------|
| `DIRECTIVE` | Strategic order to a building |
| `EXECUTION_PLAN` | Detailed plan sent to Kitchen (Sprint 2) |
| `ESCALATION` | Issue requiring Control Tower attention |
| `SWARM_LAUNCHED` | Multi-agent analysis started |
| `DECISION_MADE` | Strategic choice recorded |
| `PLAN_APPROVED` | Execution plan ready (Sprint 2) |
| `ABORT` | Stop work immediately |

## Migration Status

**Sprint 1 (Complete):** ✅
- Directory renamed from `cityhall/` to `controltower/`
- All imports updated across codebase
- Configuration paths updated
- Postal routes updated
- Data directories migrated

**Sprint 2 (Complete):** ✅
- Moved planning logic from Kitchen → `planner.py`
- Moved coordination logic from Kitchen → `coordinator.py`
- Extracted routing logic from Kitchen → `router.py`
- Moved escalation policy from Kitchen → `escalation.py`
- Created execution plan generation → `execution_plans.py`
- Created Control Tower configuration files

**Sprint 3 (In Progress):** ⏳
- Integration testing
- Kitchen simplification
- Documentation completion
- Performance validation

---

## Configuration Files

### `config/buildings.json`
Defines building capabilities and capacities:
```json
{
  "kitchen": {
    "capabilities": ["implement", "build", "create"],
    "stations": ["grill", "saucier", "garde-manger", "pastry"],
    "max_concurrent_tickets": 10,
    "accepts_execution_plans": true
  }
}
```

### `config/routing_rules.json`
Pattern-based routing rules:
```json
{
  "patterns": [
    {
      "pattern": "implement|add|create",
      "building": "kitchen",
      "confidence": 0.9
    }
  ]
}
```

### `config/escalation_policy.json`
Escalation thresholds and actions:
```json
{
  "time_exceeded": {
    "action": "notify",
    "threshold_multiplier": 1.5
  }
}
```

### `config/resource_limits.json`
Resource allocation limits:
```json
{
  "max_concurrent_directives": 5,
  "max_swarm_size": 4,
  "default_time_budget_minutes": 20
}
```

---

**Status:** Active - Sprint 2 orchestration layer complete, Sprint 3 integration in progress
