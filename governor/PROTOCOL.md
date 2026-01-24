# Governor Protocol

Dam Model Resource Allocation & Budget Management.

## Concept

The Governor is Paradise City's **resource allocation building**. It manages budget like a dam manages water - with a total pool, per-building quotas, and gates that open/close based on pressure. The Governor ensures we never leave code broken by enforcing checkpoints and feasibility checks.

## Terminology

| Term | Description |
|------|-------------|
| **pool** | Total budget available |
| **gate** | Resource control per building |
| **pressure** | Budget stress level (LOW/MEDIUM/HIGH/CRITICAL) |
| **checkpoint** | A stable, shippable state |
| **feasibility** | Pre-phase check: can this complete? |

## Architecture

```
                         ┌─────────────────┐
                         │  Budget Pool    │
                         │    $25.00       │
                         │  ═════════════  │
                         │  ▓▓▓▓▓▓▓▓░░░░  │
                         │    75% left     │
                         └────────┬────────┘
                                  │
        ┌─────────────────────────┼─────────────────────────┐
        │                         │                         │
        ▼                         ▼                         ▼
   ┌─────────┐              ┌─────────┐              ┌─────────┐
   │  GATE   │              │  GATE   │              │  GATE   │
   │ Kitchen │              │ Library │              │  Lab    │
   │  40%    │              │  25%    │              │  15%    │
   │ ════════│              │ ════════│              │ ════════│
   │ ▼▼▼▼▼▼  │              │ ▼▼▼     │              │ ▼▼      │
   │ (open)  │              │(normal) │              │(trickle)│
   └────┬────┘              └────┬────┘              └────┬────┘
        │                        │                        │
        ▼                        ▼                        ▼
   Agents spawn             Agents spawn             Agents queued
```

## Pressure Levels

| Level | Remaining | Gate Behavior |
|-------|-----------|---------------|
| **LOW** | >50% | All gates OPEN, spawn freely |
| **MEDIUM** | 25-50% | Throttle non-essential, queue Lab |
| **HIGH** | 10-25% | Kitchen/RepairShop only |
| **CRITICAL** | <10% | All closed, checkpoint + human-in-loop |

## Feasibility Checks

Before starting any phase, Governor checks:

```python
result = governor.check_feasibility(
    phase_name="Implement OAuth",
    estimated_cost=3.50,
    building="kitchen"
)

if not result.can_complete:
    # Present options to human
    # [A] Ship as-is
    # [B] Use Ollama (FREE)
    # [C] Add $X budget
    # [D] Abort with rollback
```

### Why Feasibility Matters

**WRONG (Replit-style):**
```
Phase 1: Start    [$2.50] ── running
Phase 2: Running  [$5.00] ── HARD STOP mid-function
                               └── App broken, money wasted
```

**RIGHT (Governor-style):**
```
Phase 1: Setup    [$2.50] ── checkpoint ── shippable
Phase 2: Core     [$5.00] ── checkpoint ── shippable
Phase 3: BLOCKED  [$3.00] ── "Need $3, have $0.50"
                               └── Human chooses option
```

## Checkpoints

Checkpoints are stable states we can ship from:

```python
# After completing a phase
governor.add_checkpoint(
    phase_name="Setup complete",
    description="Dependencies installed, config created"
)

# Check last shippable state
shippable = checkpoint_manager.last_shippable()
```

### Checkpoint Structure

```
Phase 1: Setup       [$2.50] ── CP-001 ── Can ship
Phase 2: Core logic  [$5.00] ── CP-002 ── Can ship
Phase 3: Tests       [$3.00] ── CP-003 ── Can ship
Phase 4: Polish      [$2.00] ── CP-004 ── Can ship
```

At any point, we know what can be deployed.

## Human-in-Loop Options

When budget is insufficient:

```
Phase 3 needs ~$3.00. You have $0.50 left.

[A] Ship current state as-is
    Deploy what's complete (CP-002)

[B] Switch to Ollama (FREE)
    Continue with local models - slower but no cost

[C] Add $3.00 more budget
    Increase budget to complete this phase

[D] Abort with rollback
    Revert to CP-002
```

## Per-Building Quotas

Default allocations (configurable):

| Building | Quota | Rationale |
|----------|-------|-----------|
| Kitchen | 40% | Primary execution |
| Library | 25% | Research synthesis |
| Lab | 15% | Experiments (v2+) |
| RepairShop | 10% | Bug fixes |
| TestTrack | 5% | Validation |
| Other | 5% | Everything else |

## Interface

```python
from governor import Governor

gov = Governor(total_budget=25.00)

# Check feasibility before phase
result = gov.check_feasibility("Phase 1", estimated_cost=5.0)

# Request to spawn agent
approved, msg = gov.request_spawn("kitchen", 0.50, "implementer")

# Record spending
gov.record_spend("kitchen", 0.45, "OAuth implementation")

# Add checkpoint
gov.add_checkpoint("Phase 1 complete")

# Add more budget if needed
gov.add_budget(10.00)

# Get status
status = gov.status()
```

## Integration with Control Tower

Control Tower consults Governor before executing plans:

```python
# In Control Tower
for phase in execution_plan.phases:
    result = governor.check_feasibility(
        phase.name,
        phase.estimated_cost,
        phase.building
    )

    if not result.can_complete:
        # Present options to human
        choice = await present_options(result.options)
        handle_choice(choice)
    else:
        # Execute phase
        execute_phase(phase)
        governor.add_checkpoint(phase.name)
```

## Files

```
governor/
├── PROTOCOL.md          # This file
├── __init__.py          # Exports
├── governor.py          # Dam model implementation
└── checkpoint.py        # Checkpoint management

~/.autonomous/paradise-city/governor/
├── state.json           # Current state
└── checkpoints/
    └── checkpoints.json # Checkpoint history
```

## Principles

1. **Never leave broken** - Always have a shippable checkpoint
2. **Check before starting** - Feasibility check every phase
3. **Human decides at boundaries** - Present options, don't hard stop
4. **Pressure-based throttling** - Intelligent resource allocation
5. **Graceful degradation** - Slow down before stopping

---

*"The Governor doesn't just stop the water - it controls the flow."*
