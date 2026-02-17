# 🗼 Control Tower Building

## Overview

| Attribute | Value |
|-----------|-------|
| **Purpose** | Planning, coordination, governance, strategic decisions |
| **Metaphor** | Air traffic control tower - coordinating all city activity |
| **Status** | Active |
| **Annex** | Command Annex (Strategy) |

Control Tower is Paradise City's command center. It provides strategic direction, orchestrates multi-agent operations, manages directives, and governs the entire system.

---

## Purpose & Responsibilities

### Core Functions

1. **Directive Management**
   - Issue strategic directives to buildings
   - Track directive status and progress
   - Manage directive lifecycle

2. **Planning & Orchestration**
   - 3-5 iteration planning loop
   - Create execution plans for Factory
   - Review and approve plans

3. **Routing & Coordination**
   - Route work to appropriate buildings
   - Manage building capabilities registry
   - Coordinate multi-building operations

4. **Escalation Management**
   - Handle threshold violations
   - Enforce escalation policies
   - Make go/no-go decisions

5. **Swarm Coordination**
   - Launch multi-agent analysis swarms
   - Manage swarm profiles and providers
   - Aggregate swarm results

6. **Governance**
   - Budget management (via Governor)
   - Trust ladder management
   - Feedback and learning

---

## Sub-Components

Control Tower contains several internal subsystems:

| Component | Purpose | Key File |
|-----------|---------|----------|
| **Grid** | Fast pub/sub machine-to-machine messaging | `grid.py` |
| **Governor** | Budget management and cost tracking | `governor/` |
| **Radar** | Continuous monitoring for stuck work | `radar.py` |
| **TimeKeeper** | Task duration tracking | `timekeeper.py` |

---

## API / Interface

### Python API

```python
from controltower.directives import DirectiveManager, Directive
from controltower.planner import Planner, ExecutionPlan
from controltower.router import WorkRouter, RoutingDecision
from controltower.escalation import EscalationEngine
from controltower.projects import ProjectRegistry
from controltower.feedback import Feedback
from controltower.trust import TrustManager
from controltower.grid import Grid

# Directive management
dm = DirectiveManager()
directive = dm.issue(
    title="Implement OAuth2",
    description="Add OAuth2 authentication to API",
    priority="P1",
    target_building="factory",
)

# Planning
planner = Planner()
plan = planner.create_plan(directive)
for i in range(5):  # 3-5 iterations
    iteration = planner.add_iteration(plan.id, analysis=f"Iteration {i+1}")
    if planner.can_execute(plan.id):
        break

# Routing
router = WorkRouter()
decision = router.route_work("Implement auth endpoint")
print(f"Route to: {decision.building} (confidence: {decision.confidence})")

# Escalation
engine = EscalationEngine()
escalation = engine.check_ticket(ticket_id="TKT-001")
if escalation:
    engine.execute_action(escalation.action, ticket_id)

# Projects
projects = ProjectRegistry()
projects.scan()  # Discover projects
project = projects.get("paradise-city")

# Feedback
feedback = Feedback()
feedback.record_outcome(agent_id="agent-001", success=True)

# Trust
trust = TrustManager()
level = trust.get_level("agent-001")  # L0, L1, L2, L3

# Grid (pub/sub)
grid = Grid()
grid.publish("factory.ticket.completed", {"ticket_id": "TKT-001"})
grid.subscribe("factory.ticket.*", callback)
```

### CLI Interface

```bash
# Directives
python controltower/directives.py issue "Implement feature X"
python controltower/directives.py status
python controltower/directives.py complete DIR-001

# Projects
python controltower/projects.py scan
python controltower/projects.py list
python controltower/projects.py status

# Routing
python controltower/router.py "implement OAuth"
python controltower/router.py "fix bug" --priority P0

# Escalation
python controltower/escalation.py check --ticket TKT-001
python controltower/escalation.py rules
python controltower/escalation.py history

# Feedback
python -m controltower.feedback stats
python -m controltower.feedback rates

# Trust
python -m controltower.trust status
python -m controltower.trust get agent-001

# Grid
python controltower/grid.py status
python controltower/grid.py catalog

# Radar (monitoring daemon)
python controltower/radar.py start
python controltower/radar.py scan
python controltower/radar.py status
```

---

## Integration Points

### Receives From

| Building | Data | Purpose |
|----------|------|---------|
| **Factory** | Status updates, escalations | Progress and violations |
| **Test Track** | Quality reports | Test results |
| **Repair Shop** | Fix reports | Debug status |
| **Immigration** | Swarm status | Coordination updates |
| **All Buildings** | Health metrics | System monitoring |

### Sends To

| Building | Data | Purpose |
|----------|------|---------|
| **Factory** | Directives, execution plans | Work orders |
| **Immigration** | Spawn directives | Agent requests |
| **Test Track** | Validation requests | Quality checks |
| **Repair Shop** | Debug requests | Investigation orders |
| **All Buildings** | Policy updates | Governance |

### Grid Events

| Event | Direction | Description |
|-------|-----------|-------------|
| `controltower.directive.issued` | Publish | New directive |
| `controltower.directive.completed` | Publish | Directive done |
| `controltower.plan.approved` | Publish | Plan ready |
| `*.escalation` | Subscribe | Violations from all buildings |
| `*.status` | Subscribe | Status updates |

---

## Example Usage

### Directive → Execution Flow

```python
from controltower.directives import DirectiveManager
from controltower.planner import Planner
from controltower.router import WorkRouter
from controltower.execution_plans import ExecutionPlanGenerator

# 1. Issue directive
dm = DirectiveManager()
directive = dm.issue(
    title="Add user authentication",
    description="Implement JWT-based auth",
    priority="P1",
)

# 2. Planning loop (3-5 iterations)
planner = Planner()
plan = planner.create_plan(directive.id)

for i in range(3, 6):  # Minimum 3, max 5
    planner.add_iteration(
        plan.id,
        analysis=f"Refining approach - iteration {i}",
        phases=["research", "implement", "test"],
    )
    if planner.can_execute(plan.id):
        break

# 3. Routing
router = WorkRouter()
decision = router.route_work(directive.description)
print(f"Routed to: {decision.building}")

# 4. Generate execution plan
generator = ExecutionPlanGenerator()
exec_plan = generator.generate(
    plan=plan,
    target_building=decision.building,
)

# 5. Send to Factory
planner.send_to_factory(plan.id)
```

### Swarm Launch

```python
from controltower.swarms import SwarmManager

swarms = SwarmManager()

# Launch audit swarm
result = swarms.launch(
    profile="audit",
    task="Review security of auth module",
    files=["auth.py", "oauth.py"],
)

# Process results
for agent_result in result.agent_results:
    print(f"Agent {agent_result.agent_id}:")
    for finding in agent_result.findings:
        print(f"  - [{finding.severity}] {finding.message}")

# Synthesize findings
synthesis = swarms.synthesize(result)
print(f"\nSynthesis: {synthesis.summary}")
```

### Escalation Handling

```python
from controltower.escalation import EscalationEngine, EscalationAction

engine = EscalationEngine()

# Check for violations
escalation = engine.check_ticket("TKT-001")

if escalation:
    print(f"Escalation: {escalation.type}")
    print(f"Severity: {escalation.severity}")
    print(f"Recommended action: {escalation.action}")
    
    # Decide on action
    if escalation.type == "TIME_EXCEEDED":
        if escalation.severity == "HIGH":
            action = EscalationAction.NOTIFY
        else:
            action = EscalationAction.ABORT
    
    # Execute
    engine.execute_action(action, ticket_id="TKT-001")
```

### Trust Ladder

```python
from controltower.trust import TrustManager, TrustLevel

trust = TrustManager()

# Check agent trust level
level = trust.get_level("agent-001")

if level == TrustLevel.L0:
    # Review everything
    review_required = True
elif level == TrustLevel.L1:
    # Review P1+ only
    review_required = priority in ["P0", "P1"]
elif level == TrustLevel.L2:
    # Review P0 only
    review_required = priority == "P0"
elif level == TrustLevel.L3:
    # Exceptions only
    review_required = False

# Update based on outcome
trust.record_outcome(
    agent_id="agent-001",
    success=True,
    task_type="implementation",
)
# Success can promote; failure can demote
```

---

## Configuration

### Directory Structure

```
~/.autonomous/paradise-city/controltower/
├── registry.json         # City-wide work registry
├── directives/           # Directive records
├── plans/                # Execution plans
├── decisions/            # Decision records
├── projects.db           # Project registry (SQLite)
├── feedback.db           # Outcome feedback (SQLite)
├── trust.db              # Trust ladder (SQLite)
├── metrics.db            # Performance metrics (SQLite)
├── grid/                 # Grid event logs
├── config/
│   ├── buildings.json        # Building capabilities
│   ├── routing_rules.json    # Routing patterns
│   ├── escalation_policy.json
│   └── priorities.json       # Priority keywords
└── governor/
    ├── budget.json
    └── thresholds.json
```

### Building Configuration

```json
{
  "buildings": {
    "factory": {
      "capabilities": ["implement", "build", "create"],
      "stations": ["builder", "researcher", "verifier", "integrator"],
      "max_concurrent_tickets": 10,
      "accepts_execution_plans": true
    },
    "testtrack": {
      "capabilities": ["test", "validate", "benchmark"],
      "test_types": ["unit", "integration", "e2e"]
    },
    "repairshop": {
      "capabilities": ["debug", "fix", "diagnose"]
    }
  }
}
```

### Routing Rules

```json
{
  "patterns": [
    {
      "pattern": "implement|add|create|build",
      "building": "factory",
      "confidence": 0.9
    },
    {
      "pattern": "test|validate|verify",
      "building": "testtrack",
      "confidence": 0.9
    },
    {
      "pattern": "debug|fix|repair",
      "building": "repairshop",
      "confidence": 0.9
    },
    {
      "pattern": "research|investigate|analyze",
      "building": "library",
      "confidence": 0.8
    }
  ]
}
```

### Escalation Policy

```json
{
  "time_exceeded": {
    "action": "notify",
    "threshold_multiplier": 1.5
  },
  "cost_exceeded": {
    "action": "abort",
    "threshold_multiplier": 1.2
  },
  "retries_exceeded": {
    "action": "escalate_human",
    "max_retries": 3
  },
  "blocked_too_long": {
    "action": "reassign",
    "max_blocked_minutes": 10
  }
}
```

---

## Metrics

### Key Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| **Directive Throughput** | Completed/hour | > 10/hour |
| **Planning Efficiency** | Iterations to approval | 3-5 |
| **Routing Accuracy** | % correctly routed | > 90% |
| **Escalation Rate** | % needing intervention | < 10% |
| **Decision Latency** | Time to decision | < 5 min |

### Health Commands

```bash
# Directive backlog
ls ~/.autonomous/paradise-city/controltower/directives/ | wc -l

# Plan approval rate
grep -c "approved" ~/.autonomous/paradise-city/controltower/plans/*.json

# Routing confidence
python controltower/router.py "test task" --json | jq '.confidence'

# System health
python controltower/grid.py status
```

---

## Anti-Patterns

| Anti-Pattern | Why Bad | Fix |
|--------------|---------|-----|
| **Micromanaging Factory** | Bottleneck, defeats delegation | Trust thresholds |
| **Swarm Everything** | Expensive, slow | Swarms for strategy only |
| **Skipping Plan Iterations** | Half-baked plans fail | Enforce 3-iteration minimum |
| **Routing Without Confidence** | Misrouted work | Require 0.7+ confidence |
| **Escalation Storm** | Alert fatigue | Batch and prioritize |

---

## Decision Trees

### New Work Request
```
New Work Request
       │
       ▼
┌─────────────────────┐
│ Requires strategy?  │
└──────────┬──────────┘
   Yes     │      No
    ↓      │       ↓
Launch     │   Direct Route
Swarm      │       ↓
    │      └─────────────────┐
    ▼                        ▼
Record                ┌─────────────────┐
Decision              │ Complexity > 3? │
    │                 └────────┬────────┘
    │                  Yes     │     No
    │                   ↓      │      ↓
    │                Create    │   Direct Dispatch
    │                Plan      │
    │                   ↓      │
    └────────────┬──────┘      │
                 ▼              │
         Route to Factory ──────┘
```

### Escalation Decision
```
Escalation Received
       │
       ▼
┌─────────────────────┐
│ Type?               │
└──────────┬──────────┘
     │     │     │     │
     ▼     ▼     ▼     ▼
   Time  Cost Retries Blocked
     │     │     │       │
     ▼     ▼     ▼       ▼
┌─────────────────────────────┐
│ Severity?                   │
└──────────────┬──────────────┘
      Low      │      High
        ↓      │        ↓
     Notify    │      Abort/
     Continue  │   Escalate Human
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
2. Verify building capabilities
3. Add missing patterns
4. Re-route stuck work manually

### Swarm Deadlock
1. Kill stuck swarm session
2. Record partial results
3. Reduce swarm size and retry
4. Escalate to human if persists

---

## Related Documentation

- [Factory](./factory.md) - Receives directives and plans
- [Immigration](./immigration.md) - Swarm coordination
- [Governor](./governor.md) - Budget management (sub-component)
- [Grid](./grid.md) - Pub/sub messaging (sub-component)
