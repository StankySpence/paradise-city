# Control Tower Protocol

**Building:** Control Tower  
**Purpose:** Command Center - Strategic Decisions, Orchestration, Multi-Agent Swarms  
**Status:** Active (Sprint 1 Complete, Sprint 2 In Progress)

---

## The Metaphor

Control Tower is the city's command center - like an air traffic control tower coordinating all activity across Paradise City. All work is visible here, strategic decisions are made, multi-agent swarms are launched, and orchestration happens before work is dispatched to execution buildings.

**Key Concept:** Control Tower provides both **strategic direction** (what to do) and **tactical orchestration** (how to coordinate it), then delegates pure execution to specialized buildings like Factory.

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
- **Execution Plans** (`execution_plans.py`) - Detailed plan generation for Factory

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
5. Convert to Factory-compatible format
6. Send to Factory via Postal

**Key Methods:**
- `create_plan()` - Initialize new execution plan
- `add_iteration()` - Add planning iteration
- `can_execute()` - Check if plan is ready
- `send_to_factory()` - Dispatch plan to Factory
- `to_factory_format()` - Convert to Factory payload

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
- `route_to_factory_station()` - Factory station selection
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
- `handle_factory_escalation()` - Handle Factory requests

### Execution Plans Module (`execution_plans.py`)

Generates detailed plans for Factory:

**Key Classes:**
- `FactoryExecutionPlan` - Complete execution plan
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
      "station": "builder",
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

Control Tower launches reasoning swarms that combine multiple agents with different reasoning modes and providers:

| Profile | Modes | Providers | Use Case |
|---------|-------|-----------|----------|
| **AUDIT** | 79, 41, 43, 80 | ollama | "What's wrong with this?" |
| **AUDIT_NATIVE** | 79, 43 | claude-native, claude | Deep audit with file access |
| **IDEATION** | 14, 13, 17, 59 | ollama | "What features should we add?" |
| **DECISION** | 45, 11, 49, 46 | ollama | "Should we do X or Y?" |
| **POSTMORTEM** | 39, 37, 40, 73 | ollama | "Why did this fail?" |
| **STRATEGY** | 55, 43, 42, 63 | ollama | "What's our competitive move?" |
| **RISK** | 79, 49, 20, 50 | ollama | "What could go wrong?" |

### Swarm Providers

| Provider | Backend | Cost | Use Case |
|----------|---------|------|----------|
| `ollama` | OllamaAdapter (local) | FREE | Quick local analysis |
| `claude` | Port API (Anthropic SDK) | Governor-tracked | Cloud analysis, budget-gated |
| `claude-native` | Claude Code CLI subprocess | Estimated from pricing table | Full agent capability with file access |

### Governor Integration (Swarm)

Governor gates every Claude swarm spawn:
1. `Governor.request_spawn(building, cost_estimate, provider)` — pre-flight budget check
2. `Governor.record_spend(building, cost)` — post-completion cost recording
3. `Governor.record_token_usage(ticket_id, tokens_in, tokens_out, model)` — token tracking

### TimeKeeper Integration (Swarm)

TimeKeeper tracks duration for every swarm agent:
- `TimeKeeper.record_completion(task_id, task_type, building, started, completed, success)`
- Feeds estimation model for future swarm planning

## Integration

### To Factory
- **Execution Plans:** Detailed plans with phases, stations, thresholds
- **Directives:** Strategic orders for work execution
- **Escalation Responses:** Decisions on threshold violations

### From Factory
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
8. Send to Factory
   - Via Postal service
   - Factory receives plan
   ↓
9. Factory Execution
   - Creates ticket from plan
   - Executes phases
   - Reports status
```

### Escalation Flow

```
1. Factory detects threshold violation
   ↓
2. Factory reports to Control Tower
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
   - Sends command to Factory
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
| `EXECUTION_PLAN` | Detailed plan sent to Factory (Sprint 2) |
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
- Moved planning logic from Factory → `planner.py`
- Moved coordination logic from Factory → `coordinator.py`
- Extracted routing logic from Factory → `router.py`
- Moved escalation policy from Factory → `escalation.py`
- Created execution plan generation → `execution_plans.py`
- Created Control Tower configuration files

**Sprint 3 (In Progress):** ⏳
- Integration testing
- Factory simplification
- Documentation completion
- Performance validation

---

## Configuration Files

### `config/buildings.json`
Defines building capabilities and capacities:
```json
{
  "factory": {
    "capabilities": ["implement", "build", "create"],
    "stations": ["builder", "researcher", "verifier", "integrator"],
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
      "building": "factory",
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

## Expert Patterns

### ICS (Incident Command System)
- **Unified Command:** Single point of control for complex multi-building operations
- **Span of Control:** Max 5-7 buildings per directive (spawn sub-directives if more)
- **Staging Areas:** Plans queue in `plans/` before dispatch to Factory

### OODA Loop
```
OBSERVE → ORIENT → DECIDE → ACT → (repeat)
   ↓         ↓        ↓       ↓
 Intel    Swarms  Decision  Dispatch
```
Run OODA every 60s during active directives. Faster loops = faster adaptation.

### SRE Error Budgets
- **Budget:** 5% failure rate per directive type
- **Burn Rate:** Track failures/attempts over 7-day window
- **Freeze:** Auto-pause directive type when budget exhausted

---

## Decision Trees

```
                    ┌─────────────────────┐
                    │ New Work Request    │
                    └──────────┬──────────┘
                               ↓
                    ┌─────────────────────┐
              Yes ← │ Requires strategy?  │ → No
               ↓    └─────────────────────┘    ↓
        Launch Swarm                      Direct Route
               ↓                               ↓
        Record Decision              ┌─────────────────┐
               ↓                     │ Complexity > 3? │
        Create Directive       Yes ← └─────────────────┘ → No
               ↓                ↓                          ↓
        Planning Loop      Create Plan              Direct Dispatch
               ↓                ↓
        Route to Factory   Route to Factory
```

---

## Anti-Patterns

| Anti-Pattern | Why Bad | Fix |
|--------------|---------|-----|
| **Micromanaging Factory** | Bottleneck, defeats delegation | Trust thresholds, only escalate violations |
| **Swarm Everything** | Expensive, slow | Swarms for strategy only, not execution |
| **Skipping Plan Iterations** | Half-baked plans fail | Enforce 3-iteration minimum |
| **Routing Without Confidence** | Misrouted work wastes time | Require 0.7+ confidence or escalate |

---

## Observability

### Key Metrics
- **Directive Throughput:** Completed/hour
- **Planning Efficiency:** Iterations needed before approval
- **Routing Accuracy:** % routed correctly (validated post-execution)
- **Escalation Rate:** % of work requiring human intervention

### Health Signals
```bash
# Check directive backlog
ls ~/.autonomous/paradise-city/controltower/directives/ | wc -l

# Check plan approval rate
grep -c "approved" ~/.autonomous/paradise-city/controltower/plans/*.json
```

---

## Recovery Playbooks

### Directive Pile-Up
1. Check Governor budget (may be paused)
2. Review escalation queue for blockers
3. Prioritize P0/P1, defer P3
4. Spawn helper swarm for triage

### Routing Failures
1. Check `routing_rules.json` patterns
2. Verify building capabilities in `buildings.json`
3. Add missing patterns or update capabilities
4. Re-route stuck work manually

### Swarm Deadlock
1. Kill stuck swarm session
2. Record partial results
3. Reduce swarm size and retry
4. Escalate to human if persists

---

---

## Security Considerations

### Vulnerabilities - ALL FIXED ✅

| ID | Location | Issue | Status |
|----|----------|-------|--------|
| V1 | `projects.py` | `shell=True` in subprocess call | **FIXED** - Uses pathlib.rglob |

### Security Hardening Complete

See `SECURITY.md` for full security architecture.

**Implemented:**
- `core/security.py` - Path validation, identifier validation, DB permissions
- `core/schemas.py` - Payload validation with prompt injection filtering
- `controltower/charter_evolution.py` - Feedback-driven charter updates

### Secure Patterns

When implementing Control Tower features:
1. **Never use `shell=True`** - Pass argument lists to subprocess
2. **Validate all paths** - Use `core/security.py:validate_path()`
3. **Sanitize directive content** - Use `core/schemas.py:DirectivePayload`
4. **Audit sensitive operations** - Log decisions and escalations

---

**Status:** Active - Sprint 2 orchestration layer complete, Sprint 3 integration in progress
