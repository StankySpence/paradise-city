# 🏭 Factory Building

## Overview

| Attribute | Value |
|-----------|-------|
| **Purpose** | Task orchestration, ticket lifecycle management, worker coordination |
| **Metaphor** | A manufacturing factory with assembly lines, stations, and quality control |
| **Status** | Active |
| **Annex** | Factory Annex (Generation) |

The Factory is the execution engine of Paradise City. It manages work items called **tickets**, coordinates **workers** (agents), monitors system **heat** (load), and handles **escalation** when tasks fail or stall.

---

## Purpose & Responsibilities

### Core Functions

1. **Ticket Lifecycle Management**
   - Create, route, assign, and track work tickets
   - States: `PENDING → ROUTED → ACTIVE → (COMPLETE | BLOCKED | FAILED | ABORTED)`
   - Priority-based queueing (P0 Fire → P1 Urgent → P2 Normal → P3 Background)

2. **Worker Coordination**
   - Manage worker passes (access control to ticket types)
   - Monitor worker heartbeats
   - Handle worker timeouts and stale detection

3. **Load Management**
   - Track system "heat" (concurrent load)
   - Auto-throttle at 80% capacity
   - Prevent overload through WIP limits

4. **Cost & Budget Tracking**
   - Request budget approval from Governor before work
   - Record actual spend after completion
   - Enforce per-ticket cost thresholds

5. **Station-Based Execution**
   - **Builder Station**: Implementation and coding
   - **Researcher Station**: Investigation and analysis
   - **Verifier Station**: Testing and validation
   - **Integrator Station**: Merging and deployment

---

## API / Interface

### Python API

```python
from factory.orchestrator import (
    Orchestrator, Ticket, TicketStatus, Priority, Thresholds
)
from factory.lifecycle import record_completion, prepare_spawn

# Create orchestrator instance
orch = Orchestrator()

# Create a new ticket
ticket = orch.create_ticket(
    title="Implement OAuth",
    description="Add OAuth2 authentication to API",
    priority=Priority.P1,
    station="builder",
    estimated_cost=0.15,
    source_building="controltower",
)

# Route ticket to appropriate station
orch.route_ticket(ticket.id, station="builder")

# Assign worker to ticket
orch.assign_ticket(ticket.id, worker_id="worker-001")

# Complete ticket with results
orch.complete_ticket(ticket.id, result={"files_changed": ["auth.py"]})

# Check system status
status = orch.status()
```

### CLI Interface

```bash
# Ticket management
python factory/orchestrator.py create "Fix bug in auth" --priority P1 --station builder
python factory/orchestrator.py route TKT-001 --station researcher
python factory/orchestrator.py assign TKT-001 --worker worker-001
python factory/orchestrator.py complete TKT-001 --result '{"status": "success"}'
python factory/orchestrator.py status

# Daemon operations
python factory/daemon.py --test-mode          # 60s test run
python factory/daemon.py                      # Production daemon
python factory/daemon.py --single-cycle       # Single execution cycle

# Heat monitoring
python factory/heat.py current                # Current heat level
python factory/heat.py stations               # Per-station heat

# Pass management
python factory/passes.py list                 # List worker passes
python factory/passes.py grant --worker W001 --station builder
```

### Factory Lifecycle API

```python
from factory.lifecycle import prepare_spawn, record_completion
from immigration.spawn_interface import SpawnRequest

# Prepare agent spawn (loads charter + memory context)
context = prepare_spawn(
    ticket_id="TKT-001",
    building="factory",
    station="builder",
)

# Record completion (triggers feedback, trust, memory updates)
record_completion(
    ticket_id="TKT-001",
    worker_id="worker-001",
    success=True,
    result={"files_changed": ["auth.py"]},
)
```

---

## Integration Points

### Receives From

| Building | Data | Purpose |
|----------|------|---------|
| **Control Tower** | Directives, Execution Plans | Strategic work orders with phases and thresholds |
| **Immigration** | Spawned agents | Workers to execute tickets |
| **Repair Shop** | Fixes | Debugged solutions to re-execute |

### Sends To

| Building | Data | Purpose |
|----------|------|---------|
| **Control Tower** | Status updates, Escalations | Progress reports and threshold violations |
| **Test Track** | Completed implementations | Code for verification |
| **Repair Shop** | Failed tickets | Bugs needing diagnosis |
| **Immigration** | Spawn requests | Request new workers |

### Grid Events (Pub/Sub)

| Event | Direction | Description |
|-------|-----------|-------------|
| `factory.ticket.created` | Publish | New ticket created |
| `factory.ticket.assigned` | Publish | Worker assigned |
| `factory.ticket.completed` | Publish | Work finished |
| `factory.ticket.failed` | Publish | Work failed |
| `factory.escalation` | Publish | Threshold violation |
| `controltower.directive` | Subscribe | New directive received |

---

## Example Usage

### Basic Ticket Flow

```python
from factory.orchestrator import Orchestrator, Priority

# Initialize
orch = Orchestrator()

# Create ticket from directive
ticket = orch.create_ticket(
    title="Add user authentication",
    description="Implement JWT-based auth for API endpoints",
    priority=Priority.P1,
    source_building="controltower",
    directive_id="DIR-001",
)

# Route to appropriate station
orch.route_ticket(ticket.id)

# System assigns worker automatically
# Worker executes...

# Complete
orch.complete_ticket(
    ticket.id,
    result={
        "files_changed": ["auth.py", "models.py"],
        "tests_added": 5,
        "status": "success"
    }
)
```

### Execution Plan Processing

```python
from factory.orchestrator import Orchestrator

orch = Orchestrator()

# Receive execution plan from Control Tower
plan = {
    "plan_id": "PLAN-001",
    "goal": "Implement feature X",
    "phases": [
        {
            "name": "Phase 1: Setup",
            "station": "builder",
            "estimated_time_minutes": 5,
            "estimated_cost_dollars": 0.15,
        },
        {
            "name": "Phase 2: Implementation",
            "station": "builder",
            "estimated_time_minutes": 10,
        }
    ],
    "thresholds": {
        "max_time_minutes": 20,
        "max_cost_dollars": 0.50,
    }
}

# Convert plan to tickets and execute
for phase in plan["phases"]:
    ticket = orch.create_ticket(
        title=phase["name"],
        description=plan["goal"],
        station=phase["station"],
        estimated_cost=phase.get("estimated_cost_dollars", 0.1),
        plan_id=plan["plan_id"],
    )
    orch.route_ticket(ticket.id, station=phase["station"])
```

### Handling Escalations

```python
from factory.escalation import EscalationEngine, EscalationType

engine = EscalationEngine()

# Check ticket for threshold violations
escalation = engine.check_ticket(ticket_id="TKT-001")

if escalation:
    if escalation.type == EscalationType.TIME_EXCEEDED:
        # Request more time from Control Tower
        engine.escalate_to_control_tower(ticket_id, escalation)
    elif escalation.type == EscalationType.COST_EXCEEDED:
        # Abort or request budget increase
        engine.execute_action(EscalationAction.ABORT, ticket_id)
```

### Running the Daemon

```bash
# Development test run (60 seconds)
./scripts/run-daemon.sh --test-mode

# Production daemon
./scripts/run-daemon.sh start

# Check daemon status
python factory/orchestrator.py status

# Clean up stale state
./scripts/clean-state.sh
```

---

## Configuration

### Directory Structure

```
~/.autonomous/factory/
├── tickets/            # Active, pending, completed tickets
├── health/             # Worker heartbeat files
├── passes/             # Worker access passes
├── plates/             # Worker assignment plates
├── config/
│   ├── thresholds.json     # Time/cost/turn limits
│   ├── stations.json       # Station definitions
│   └── routing.json        # Routing rules
└── locks.db            # SQLite database for locks
```

### Thresholds Configuration

```json
{
  "time": {
    "ticket_max_minutes": 10,
    "ticket_alert_minutes": 5,
    "blocked_max_minutes": 5,
    "heartbeat_stale_seconds": 120
  },
  "turns": {
    "worker_max": 20,
    "thinker_max": 50
  },
  "cost": {
    "ticket_max_dollars": 0.50
  },
  "retries": {
    "worker_max": 3
  }
}
```

### Station Configuration

```json
{
  "stations": {
    "builder": {
      "wip_limit": 3,
      "capabilities": ["implement", "code", "create"],
      "tools": ["file_write", "file_edit", "shell"]
    },
    "researcher": {
      "wip_limit": 2,
      "capabilities": ["analyze", "investigate", "research"],
      "tools": ["web_search", "file_read"]
    },
    "verifier": {
      "wip_limit": 5,
      "capabilities": ["test", "validate", "review"],
      "tools": ["shell", "file_read"]
    },
    "integrator": {
      "wip_limit": 1,
      "capabilities": ["merge", "deploy", "integrate"],
      "tools": ["shell", "file_edit"]
    }
  }
}
```

### WIP Limits

| Station | Limit | Rationale |
|---------|-------|-----------|
| Builder | 3 | Focus prevents context-switching |
| Researcher | 2 | Deep work needs concentration |
| Verifier | 5 | Quick checks, higher throughput |
| Integrator | 1 | Merge conflicts from parallel work |

---

## Key Files

| File | Purpose |
|------|---------|
| `orchestrator.py` | Core ticket and priority management |
| `daemon.py` | Background orchestration daemon |
| `lifecycle.py` | Full agent lifecycle orchestration |
| `spawner.py` | Claude Code subprocess spawning |
| `escalation.py` | Failure handling and escalation |
| `heat.py` | Load monitoring and throttling |
| `passes.py` | Worker access control |
| `project_integration.py` | Project registry integration |

---

## Metrics & Observability

### Key Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| **Cycle Time** | Start-to-done per ticket | < 10 min |
| **Throughput** | Tickets completed/hour | > 5/hour |
| **WIP Age** | Time tickets sit in progress | < 5 min |
| **Block Rate** | % of tickets blocked | < 10% |
| **Heat Level** | Current system load | < 80% |

### Health Commands

```bash
# Check active WIP
python factory/orchestrator.py status | grep ACTIVE | wc -l

# Check heat level
python factory/heat.py current

# Find old tickets
python factory/orchestrator.py status | grep PENDING | head -10

# View recent completions
ls -lt ~/.autonomous/factory/tickets/complete/ | head -20
```

---

## Anti-Patterns

| Anti-Pattern | Why Bad | Fix |
|--------------|---------|-----|
| **Push Everything** | Overwhelms workers, thrashing | Strict pull + WIP limits |
| **Ignoring Heat** | System crashes, work lost | Auto-throttle at 80% |
| **Skip Passes** | Unauthorized work, trust erosion | Enforce pass checks |
| **Batch Transfers** | Hides problems, delays feedback | Single piece flow |
| **Micromanaging Tickets** | Bottleneck | Trust thresholds, escalate violations |

---

## Decision Trees

### New Ticket Processing
```
New Ticket Arrives
       │
       ▼
┌─────────────────────┐
│ Station at WIP?     │
└──────────┬──────────┘
    Yes    │     No
     ↓     │      ↓
  Queue  ──┴──→ Assign Worker
                  │
                  ▼
          ┌─────────────────┐
          │ Worker has pass?│
          └────────┬────────┘
         Yes       │      No
          ↓        │       ↓
      Execute  ────┴──→ Request Pass
          │               │
          ▼               ▼
  ┌─────────────────┐   Wait
  │ Heat > 80%?     │
  └────────┬────────┘
 Yes       │      No
  ↓        │       ↓
Throttle ──┴──→ Continue
```

---

## Related Documentation

- [Control Tower](./controltower.md) - Strategic direction and planning
- [Test Track](./testtrack.md) - Verification of factory output
- [Repair Shop](./repairshop.md) - Debugging failed factory work
- [Immigration](./immigration.md) - Worker spawning and management
