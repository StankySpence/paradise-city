# Kitchen Protocol

The Restaurant Model for Tactical Execution.

## Concept

The Kitchen is Paradise City's **tactical execution building**. It receives **execution plans** from Control Tower and executes them using specialized **stations** (cooks). The Kitchen focuses purely on execution - all strategic planning and routing happens in Control Tower.

Every execution is a **service** (shift). Every agent is a **cook** working a **station**. Every work item is a **ticket**.

## Terminology

| Old Term | Kitchen Term | Description |
|----------|--------------|-------------|
| execution plan | order | Detailed plan from Control Tower |
| work item | ticket | A unit of work to execute |
| agent | cook | A worker at a station |
| agent type | station | Where a cook works (grill, saucier, etc.) |
| learning | recipe | Knowledge captured for the recipe book |
| reflection | special | Synthesized insight (daily special) |
| project | restaurant | The codebase being worked on |
| tech stack | cuisine | The project's technology flavor |
| model | heat level | Intensity (haiku=low, sonnet=medium, opus=high) |

## Stations

Kitchen stations execute specific types of work. Strategic planning and routing are handled by Control Tower.

| Station | Role | Maps To | Heat |
|---------|------|---------|------|
| **Grill** | Main implementation | general-purpose | Medium |
| **Saucier** | Research, integration | research-agent | Medium |
| **Garde Manger** | Cold prep, exploration | Explore | Low |
| **Pastry** | UI/frontend work | frontend-agent | Medium |
| **Dishwasher** | Testing, cleanup | general-purpose | Low |
| **Expeditor** | Quality control at The Pass | review-agent | High |

**Note:** Head Chef and Sous Chef roles have moved to Control Tower's orchestration layer.

## Control Tower Integration

The Kitchen receives execution plans from Control Tower and reports status back.

### Receiving Execution Plans

Control Tower sends detailed execution plans via Postal:

```python
{
    "type": "execution_plan",
    "plan": {
        "plan_id": "PLAN-001",
        "directive_id": "DIR-001",
        "goal": "Implement OAuth authentication",
        "phases": [
            {
                "name": "Setup",
                "description": "Install dependencies",
                "station": "grill",
                "estimated_time_minutes": 5,
                "estimated_cost_dollars": 0.25,
                "success_criteria": ["Dependencies installed", "Config created"],
                "dependencies": []
            },
            {
                "name": "Implementation",
                "description": "Implement OAuth flow",
                "station": "grill",
                "estimated_time_minutes": 15,
                "estimated_cost_dollars": 0.75,
                "success_criteria": ["OAuth flow working", "Tests passing"],
                "dependencies": ["Setup"]
            }
        ],
        "thresholds": {
            "max_time_minutes": 30,
            "max_cost_dollars": 2.0,
            "max_turns": 50
        },
        "escalation_rules": {
            "time_exceeded": "notify",
            "cost_exceeded": "abort",
            "turns_exceeded": "route_repair"
        },
        "success_criteria": [
            "All phases complete",
            "Tests passing",
            "Documentation updated"
        ]
    }
}
```

### Kitchen Response

Kitchen acknowledges receipt and creates a ticket:

```python
{
    "type": "plan_accepted",
    "plan_id": "PLAN-001",
    "ticket_id": "TICKET-001",
    "status": "accepted",
    "estimated_start": "2026-01-23T10:00:00Z"
}
```

### Status Reporting

Kitchen sends regular status updates to Control Tower:

```python
{
    "type": "status_update",
    "ticket_id": "TICKET-001",
    "plan_id": "PLAN-001",
    "status": "in_progress",  # queued, in_progress, completed, failed, blocked
    "progress": {
        "current_phase": 2,
        "total_phases": 5,
        "phases_completed": 1,
        "elapsed_minutes": 5,
        "cost_so_far": 0.25,
        "turns_used": 10
    },
    "current_station": "grill",
    "message": "Implementing OAuth flow"
}
```

### Escalation Reporting

When thresholds are violated, Kitchen reports to Control Tower:

```python
{
    "type": "escalation",
    "ticket_id": "TICKET-001",
    "plan_id": "PLAN-001",
    "violation_type": "time_exceeded",  # time_exceeded, cost_exceeded, turns_exceeded, blocked
    "details": {
        "threshold": 10,
        "actual": 12,
        "reason": "Complex implementation required additional refactoring",
        "recommendation": "extend"  # extend, abort, route_repair
    },
    "current_status": {
        "phase": 2,
        "progress": "75%",
        "blocking_issue": null
    }
}
```

### Control Tower Commands

Control Tower can send commands to Kitchen:

```python
# Continue with extended thresholds
{
    "type": "command",
    "command": "extend_thresholds",
    "ticket_id": "TICKET-001",
    "new_thresholds": {
        "max_time_minutes": 45,
        "max_cost_dollars": 3.0
    }
}

# Abort work
{
    "type": "command",
    "command": "abort",
    "ticket_id": "TICKET-001",
    "reason": "Cost exceeded budget"
}

# Route to Repair Shop
{
    "type": "command",
    "command": "route_repair",
    "ticket_id": "TICKET-001",
    "issue_description": "Persistent test failures"
}
```

## Execution Flow

```
┌──────────────────┐
│ Control Tower    │
│                  │
│ - Planning       │
│ - Routing        │
│ - Coordination   │
└────────┬─────────┘
         │ Execution Plan
         ↓
    ┌─────────┐
    │ Kitchen │
    │         │
    │ Receive │ ← Execution plan arrives
    │    ↓    │
    │ Create  │ ← Create ticket from plan
    │ Ticket  │
    │    ↓    │
    │ Assign  │ ← Route to station
    │ Station │
    │    ↓    │
    │ Execute │ ← Cook executes work
    │ Phases  │
    │    ↓    │
    │ Monitor │ ← Track thresholds
    │    ↓    │
    │ Report  │ ← Send status to Control Tower
    │ Status  │
    │    ↓    │
    │Complete │ ← Mark ticket done
    └─────────┘
         │ Status Updates
         ↓
┌──────────────────┐
│ Control Tower    │
│                  │
│ - Track progress │
│ - Handle issues  │
│ - Update records │
└──────────────────┘
```

## Cuisines

| Cuisine | Tech Stack | Characteristics |
|---------|------------|-----------------|
| Asian Fusion | Next.js | Modern, full-stack |
| Italian | Python/FastAPI | Backend-focused, hearty |
| French | Rust | Precise, efficient |
| American | Node/Express | Versatile |
| Mexican | React | Component-focused |
| Korean | Vue | Progressive |
| Fusion | Monorepo | Multi-cuisine |

## Database Schema

Kitchen tables for execution tracking:

- `services` (was `sessions`) - Work shifts
- `cooks` (was `agents`) - Station workers
- `tickets` (was `events`) - Work items from execution plans
- `equipment_usage` (was `mcp_usage`) - Tool usage tracking
- `recipes` (was `learnings`) - Knowledge capture
- `specials` (was `reflections`) - Synthesized insights

**New fields in tickets table:**
- `plan_id` - Links to Control Tower execution plan
- `directive_id` - Links to Control Tower directive
- `thresholds` - JSON with time/cost/turn limits
- `escalation_rules` - JSON with escalation policy

## Files

```
kitchen/
├── PROTOCOL.md          # This file
├── orchestrator.py      # Ticket lifecycle management
├── passes.py            # Quality control
├── heat.py              # Model selection
├── trust.py             # Trust scoring
├── heartbeat.py         # Health monitoring
└── stations/
    ├── grill.yaml       # Implementation config
    ├── saucier.yaml     # Research config
    ├── garde_manger.yaml # Exploration config
    ├── pastry.yaml      # Frontend config
    ├── dishwasher.yaml  # Testing config
    └── expeditor.yaml   # QA config

kitchen/config/
├── stations.json        # Station configurations
├── thresholds.json      # Default execution thresholds
└── trust.json           # Trust level configs

~/.autonomous/paradise-city/kitchen/
├── tickets/             # Active and completed tickets
├── recipes/             # Captured knowledge
└── specials/            # Synthesized insights
```

**Note:** Planning and routing configs have moved to Control Tower.

## Usage

### Receiving an Execution Plan
```python
from kitchen import receive_execution_plan

# Kitchen receives plan from Control Tower via Postal
plan = receive_execution_plan(plan_id="PLAN-001")

# Create ticket from plan
ticket = create_ticket_from_plan(plan)

# Assign to station
station = assign_station(ticket)

# Execute
execute_ticket(ticket, station)
```

### Reporting Status
```python
from kitchen import report_status

# Send status update to Control Tower
report_status(
    ticket_id="TICKET-001",
    status="in_progress",
    progress={
        "current_phase": 2,
        "elapsed_minutes": 5,
        "cost_so_far": 0.25
    }
)
```

### Escalating Issues
```python
from kitchen import escalate_to_control_tower

# Report threshold violation
escalate_to_control_tower(
    ticket_id="TICKET-001",
    violation_type="time_exceeded",
    details={
        "threshold": 10,
        "actual": 12,
        "reason": "Complex implementation"
    }
)
```

## Principles

1. **Execute the plan** - Follow Control Tower's execution plan faithfully
2. **Quality over speed** - Every dish inspected before completion
3. **Clear communication** - Report status regularly and escalate early
4. **Station ownership** - Each cook owns their output
5. **Continuous improvement** - Capture recipes and specials
6. **Respect thresholds** - Monitor time, cost, and turns; escalate when exceeded

## Threshold Monitoring

Kitchen monitors execution against thresholds defined in the execution plan:

### Time Threshold
- Track elapsed time per phase and overall
- Warn at 80% of threshold
- Escalate at 100% of threshold

### Cost Threshold
- Track API costs (model usage)
- Warn at 80% of threshold
- Escalate at 100% of threshold

### Turn Threshold
- Track conversation turns
- Warn at 80% of threshold
- Escalate at 100% of threshold

### Quality Threshold
- Run tests and validation
- Escalate on repeated failures
- Request Repair Shop routing if needed

## Escalation Policy

When thresholds are violated, Kitchen follows this policy:

1. **Detect** - Monitor detects threshold violation
2. **Assess** - Determine severity and cause
3. **Report** - Send escalation to Control Tower with details
4. **Wait** - Pause execution pending Control Tower decision
5. **Execute** - Follow Control Tower's command (extend, abort, or route)

**Kitchen does NOT make strategic decisions** - all escalations go to Control Tower.

## Integration with Other Buildings

### Control Tower
- **Receives:** Execution plans, commands, threshold extensions
- **Sends:** Status updates, escalations, completion reports

### Test Track
- **Receives:** Test requests (if routed by Control Tower)
- **Sends:** Test results

### Repair Shop
- **Receives:** Debug requests (if routed by Control Tower)
- **Sends:** Fix reports

### Postal Service
- All inter-building communication goes through Postal
- Kitchen subscribes to `kitchen` channel
- Kitchen sends to `controltower` channel

---

*"Yes Chef!" - The Kitchen Protocol*

*Strategic planning happens in Control Tower. Tactical execution happens in Kitchen.*
