---
date: 2026-01-28T21:06:05-07:00
session_name: paradise-city-audit
researcher: Claude
git_commit: 81eea89
branch: refactor/port-ollama-only
repository: paradise-city
topic: "Paradise City Architectural Audit and Refactor Planning"
tags: [audit, architecture, refactor, execution-pipeline, duplication]
status: complete
last_updated: 2026-01-28
last_updated_by: Claude
type: implementation_strategy
root_span_id: ""
turn_span_id: ""
---

# Handoff: Paradise City Architectural Audit & Refactor Plan

## Task(s)

| Task | Status |
|------|--------|
| Investigate why project run through Paradise City "didn't work at all" | **Completed** |
| Run Street Sweeper deep analysis | **Completed** |
| Fix ticket ID validation mismatch (spawner rejected all tickets) | **Completed** |
| Scorch all deprecated kitchen terminology from codebase | **Completed** |
| Run comprehensive architectural audits | **Completed** |
| Create refactoring plan to address critical issues | **Completed** |

**Root Cause Found:** The Factory daemon creates and routes tickets, but **never executes them**. The `factory/spawner.py` (561 lines) exists as complete code but is never imported by the daemon. Additionally, the spawner's ID validation expected `TKT-123` format while the orchestrator generated hex UUIDs - every spawn attempt would have failed validation anyway.

## Critical References

1. **Refactor Plan:** `thoughts/shared/plans/2026-01-28-paradise-city-refactor.md` - 6-phase plan with sprints
2. **Audit Learnings:** `~/.claude/cache/learnings/2026-01-28-paradise-city-architectural-audit.md` - Full audit findings
3. **Architecture Plan:** `ARCHITECTURE_PLAN.md` - Original v3 design (compare against actual state)

## Recent Changes

| File | Change |
|------|--------|
| `factory/orchestrator.py:460-475` | Added `_generate_ticket_id()` for sequential TKT-{number} format |
| `factory/spawner.py:242-252` | Updated validation to accept both TKT-123 and legacy hex formats |
| `core/schemas.py:14-17` | Updated TicketPayload validation for dual format |
| `streetsweeper/checks/buildings.py:33-54` | Removed academy, added port annex buildings |
| `streetsweeper/checks/agent_validation.py` | Updated VALID_BUILDINGS and WATCHDOG_DIR |
| `controltower/escalation.py` | Fixed deprecated term (expeditor → dispatcher) |
| `~/.autonomous/paradise-city/governor/state.json` | Reset budget from -$46 to $25 |
| 24 files | Replaced 113 deprecated kitchen terms (grill→builder, saucier→researcher, etc.) |

## Learnings

### Critical Discovery: System Never Actually Worked

The execution pipeline is **broken by design**:
```
CURRENT (BROKEN):
Directive → Ticket → Route to "Station" → ??? (nothing calls spawner)

SHOULD BE:
Directive → Ticket → Route → Immigration.spawn_agent() → Execute → Complete
```

### Massive Duplication (~8,000 lines)

| Concept | Implementations | Lines |
|---------|----------------|-------|
| Escalation | factory, controltower, postal | 2,821 |
| Trust | factory, controltower | 1,481 |
| Decisions | factory, controltower | 1,414 |
| Dashboards | factory, controltower | 739 |

### Architectural Violation

Factory has its own `spawner.py` but Immigration has `swarm_engine.py` for agent management. These are not connected. Factory should delegate spawning to Immigration, not bypass it.

### Data Flow Breaks

| Flow | Status |
|------|--------|
| Ticket → Execution | BROKEN - nobody calls spawner |
| Completion → Feedback | BROKEN - no code writes outcomes |
| Feedback → Trust | BROKEN - trust levels never update |
| Memory ↔ Agents | ISLAND - written but never read |

### Pattern: "Infrastructure Exists But Not Wired"

Paradise City has sophisticated infrastructure that's never connected:
- Spawner exists → not called
- Stations exist → not instantiated
- Grid pub/sub exists → few subscribers
- Memory exists → not read during execution

## Post-Mortem

### What Worked

- **Street Sweeper deep analysis** caught the deprecated academy import and budget issues
- **Grep-based audit** quickly identified duplication patterns across buildings
- **Parallel agent exploration** efficiently gathered comprehensive audit data
- **Learnings file pattern** captured findings for future reference

### What Failed

- **Original spawner validation** - regex pattern `^[A-Z]+-\d+$` was never tested against actual ticket IDs
- **Assumption that daemon executed tickets** - never verified the full pipeline end-to-end
- **Academy deprecation** - building removed but not from all references

### Key Decisions

- **Decision:** Fix ticket ID format to TKT-{number} instead of hex UUIDs
  - Alternatives: Keep hex format, use UUIDs with dashes
  - Reason: TKT-{number} is human-readable and matches existing validation expectations

- **Decision:** Support both old hex and new TKT formats during transition
  - Alternatives: Hard cut to new format only
  - Reason: Backwards compatibility for any existing data

- **Decision:** Create 6-phase refactor plan instead of immediate fixes
  - Alternatives: Quick patch to wire spawner
  - Reason: Issues are systemic - quick patches would add more tech debt

## Artifacts

| Artifact | Path |
|----------|------|
| Refactor Plan | `thoughts/shared/plans/2026-01-28-paradise-city-refactor.md` |
| Audit Learnings | `~/.claude/cache/learnings/2026-01-28-paradise-city-architectural-audit.md` |
| Archived Tickets | `~/.autonomous/factory/tickets/archived/2026-01-28/` (457 stale tickets) |

## Action Items & Next Steps

### P0 - Critical (Do First)

1. **Wire Factory → Immigration for agent spawning**
   - File: `factory/daemon.py:617` (`process_tickets()` method)
   - Change: After routing ticket, call Immigration to spawn agent
   - Reference: Refactor plan Phase 1, Sprint 1.1

2. **Wire Completion → Feedback loop**
   - File: `factory/lifecycle.py`
   - Change: On agent completion, call `feedback.record_outcome()`
   - Reference: Refactor plan Phase 3, Sprint 3.1

### P1 - Important

3. **Consolidate escalation implementations**
   - Create `infrastructure/escalation_service.py`
   - Migrate Factory and Postal to use it
   - Delete duplicates
   - Reference: Refactor plan Phase 2, Sprint 2.1

4. **Archive 32,946 stale kitchen tickets in orchestrator.db**
   ```bash
   sqlite3 ~/.autonomous/factory/orchestrator.db "SELECT COUNT(*) FROM tickets"
   ```

### P2 - Nice to Have

5. **Implement Factory workshops pattern** for specialized work types
6. **Add Street Sweeper checks** for pipeline connectivity
7. **Fix ticket_counter.txt race condition** with atomic operations

## Other Notes

### Key File Locations

| Purpose | Path |
|---------|------|
| Factory daemon | `factory/daemon.py` |
| Spawner (dead code) | `factory/spawner.py` |
| Immigration swarm | `immigration/swarm_engine.py` |
| Grid pub/sub | `controltower/grid.py` |
| Trust management | `controltower/trust.py` |
| Feedback tracking | `controltower/feedback.py` |
| Memory v2 | `memory/v2.py` |

### State Locations

| Data | Path |
|------|------|
| Tickets | `~/.autonomous/factory/tickets/` |
| Directives | `~/.autonomous/paradise-city/controltower/directives/` |
| Governor budget | `~/.autonomous/paradise-city/governor/state.json` |
| Trust DB | `~/.autonomous/paradise-city/controltower/trust.db` |
| Feedback DB | `~/.autonomous/paradise-city/controltower/feedback.db` |

### Audit Checklist (Use This Pattern)

When auditing Paradise City again, run these in order:
1. **Execution Pipeline Audit** - trace directive → ticket → execution → completion
2. **Duplication Audit** - search for same concepts in multiple buildings
3. **Data Flow Audit** - for each data type, verify producer and consumer exist
4. **Integration Audit** - verify Grid subscriptions exist for published events
5. **Config/State Audit** - find stale data, orphaned configs, race conditions

### Commands to Verify State

```bash
# Check budget
cat ~/.autonomous/paradise-city/governor/state.json | jq '.spent, .total_budget'

# Check pending tickets
ls ~/.autonomous/factory/tickets/pending/ | wc -l

# Run Street Sweeper
python -m streetsweeper sweep quick

# Test daemon (60 seconds)
python -m factory.daemon --test-mode
```
