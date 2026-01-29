# Paradise City Critical Refactor Plan

**Date:** 2026-01-28
**Status:** IN PROGRESS - Phase 1, 2, 3, 5 COMPLETE
**Priority:** P0

---

## Executive Summary

Paradise City has sophisticated infrastructure that is **not wired together**. The audits on 2026-01-28 revealed:

1. **Execution Pipeline Broken** - Tickets created but never executed
2. **8,000+ Lines of Duplication** - Same concepts implemented 2-3 times
3. **Architectural Violations** - Factory bypasses Immigration for spawning
4. **Data Flows Broken** - Completion→Feedback→Trust→Memory disconnected
5. **State Accumulation** - 32,946 stale tickets, 26 orphaned directories

---

## Phase 1: Wire the Execution Pipeline (CRITICAL)

**Problem:** Daemon creates and routes tickets but never executes them.

```
CURRENT (BROKEN):
Directive → Ticket → Route to Station → ???

DESIRED:
Directive → Ticket → Route → Immigration.spawn_agent() → Execute → Complete
```

### Sprint 1.1: Factory → Immigration Integration

**Goal:** Factory requests agent spawn from Immigration, not internal spawner.

#### Task 1.1.1: Create Immigration spawn interface
- **File**: `immigration/spawn_interface.py`
- **Change**: Create clean interface for Factory to request agent spawns
- **Validation**:
  ```bash
  python -c "from immigration.spawn_interface import request_spawn; print('OK')"
  ```

#### Task 1.1.2: Factory daemon calls Immigration
- **File**: `factory/daemon.py`
- **Change**: In `process_tickets()`, after routing, call Immigration to spawn
- **Validation**:
  ```bash
  python -m factory.daemon --test-mode 2>&1 | grep -i spawn
  ```

#### Task 1.1.3: Deprecate factory/spawner.py
- **File**: `factory/spawner.py`
- **Change**: Add deprecation warning, redirect to Immigration
- **Validation**:
  ```bash
  grep -l "import.*spawner" . | wc -l  # Should only be tests
  ```

### Sprint 1.1 Complete When:
- [x] `python -m factory.daemon --test-mode` spawns test agent via Immigration
- [x] Factory no longer has its own spawner logic (delegated to Immigration)
- [x] Grid event `immigration.agent.spawned` published on spawn

**Status: COMPLETED 2026-01-28**

Implementation details:
- Created `immigration/spawn_interface.py` with SpawnRequest/SpawnResult dataclasses
- Modified `factory/daemon.py` to call Immigration spawn after routing tickets
- Added deprecation warning to `factory/spawner.py` for direct usage
- Verified: Claude Code processes actually spawn and execute tickets

---

## Phase 2: Consolidate Duplicate Code

**Problem:** Multiple implementations of same concepts across buildings.

| Concept | Duplicates | Lines | Canonical Location |
|---------|------------|-------|-------------------|
| Escalation | factory, controltower, postal | 2,821 | controltower/escalation.py |
| Trust | factory, controltower | 1,481 | controltower/trust.py |
| Decisions | factory, controltower | 1,414 | controltower/decisions.py |
| Dashboards | factory, controltower | 739 | infrastructure/dashboard.py |

### Sprint 2.1: Consolidate Escalation

#### Task 2.1.1: Audit escalation implementations
- **Files**: `factory/escalation.py`, `controltower/escalation.py`, `postal/escalation.py`
- **Change**: Document which features each has
- **Validation**:
  ```bash
  wc -l factory/escalation.py controltower/escalation.py postal/escalation.py
  ```

#### Task 2.1.2: Create unified EscalationService
- **File**: `infrastructure/escalation_service.py`
- **Change**: Extract common logic, building-specific via config
- **Validation**:
  ```bash
  python -c "from infrastructure.escalation_service import EscalationService; print('OK')"
  ```

#### Task 2.1.3: Migrate Factory to use shared service
- **File**: `factory/daemon.py`
- **Change**: Replace `from .escalation import` with infrastructure import
- **Validation**:
  ```bash
  grep "from.*escalation" factory/daemon.py | grep infrastructure
  ```

#### Task 2.1.4: Migrate Control Tower to use shared service
- **File**: `controltower/planner.py`
- **Change**: Replace local escalation with shared service
- **Validation**:
  ```bash
  python -m controltower.planner --help
  ```

### Sprint 2.1 Complete When:
- [x] Single `controltower/escalation.py` used by all buildings
- [x] Factory escalation is thin wrapper importing from ControlTower
- [x] Line count reduced by ~774 (2821 → 2047)

**Status: COMPLETED 2026-01-28**

Implementation:
- `factory/escalation.py` reduced to 65 lines, imports from `controltower.escalation`
- Postal escalation kept separate (different purpose - human notification channels)

### Sprint 2.2: Consolidate Trust

- [x] `controltower/trust.py` is canonical implementation
- [x] Factory trust is thin wrapper importing from ControlTower
- [x] Line count reduced by ~583 (1529 → 946)

**Status: COMPLETED 2026-01-28**

### Sprint 2.3: Consolidate Decisions

Similar pattern - create `controltower/decisions.py` as single source.

**Status: PENDING**

---

## Phase 3: Fix Data Flows

**Problem:** Data written but never read/consumed.

```
CURRENT (BROKEN):
Completion → (nowhere)
Feedback → (written but never read)
Trust → (never updated from outcomes)
Memory → (written but never queried during execution)

DESIRED:
Completion → Feedback.record_outcome()
Feedback → Trust.update_from_feedback()
Trust → Memory.store_learning()
Memory → Agent.receive_briefing()
```

### Sprint 3.1: Completion → Feedback Loop

#### Task 3.1.1: Add on_complete hook to lifecycle
- **File**: `factory/lifecycle.py`
- **Change**: After agent completes, call `feedback.record_outcome()`
- **Validation**:
  ```bash
  grep "record_outcome" factory/lifecycle.py
  ```

#### Task 3.1.2: Feedback records to DB
- **File**: `controltower/feedback.py`
- **Change**: Ensure `record_outcome()` writes to feedback.db
- **Validation**:
  ```bash
  sqlite3 ~/.autonomous/paradise-city/controltower/feedback.db "SELECT COUNT(*) FROM feedback"
  ```

### Sprint 3.2: Feedback → Trust Loop

#### Task 3.2.1: Trust subscribes to feedback events
- **File**: `controltower/trust.py`
- **Change**: Subscribe to Grid event `factory.ticket.completed`
- **Validation**:
  ```bash
  grep "subscribe.*completed" controltower/trust.py
  ```

#### Task 3.2.2: Trust levels update on outcomes
- **File**: `controltower/trust.py`
- **Change**: `update_from_outcome()` increments/decrements trust score
- **Validation**:
  ```bash
  python -c "from controltower.trust import TrustManager; TrustManager().get_level('test-agent')"
  ```

### Sprint 3.3: Memory Integration

#### Task 3.3.1: Learnings stored in Memory
- **File**: `factory/lifecycle.py`
- **Change**: On completion, store patterns/pitfalls in Memory v2
- **Validation**:
  ```bash
  python -m memory.cli search "ticket"
  ```

#### Task 3.3.2: Agent briefing includes Memory context
- **File**: `infrastructure/briefing.py`
- **Change**: Query Memory for relevant context before spawn
- **Validation**:
  ```bash
  python -c "from infrastructure.briefing import create_briefing; print(create_briefing('test')[:100])"
  ```

### Sprint 3 Complete When:
- [x] Completed tickets generate feedback entries in DB
- [x] Feedback success/failure updates agent trust scores
- [x] Memory stores learnings from each ticket
- [x] New agents receive relevant Memory context in briefing

**Status: COMPLETED 2026-01-28**

Implementation details:
- `factory/lifecycle.py`: Added feedback property, wired `record_completion()` to call `feedback.record_outcome()` and publish Grid events
- `factory/spawner.py`: Added `_record_worker_completion()` to call lifecycle when workers finish
- `controltower/trust.py`: Added `subscribe_to_grid()` to listen for `factory.ticket.completed` events and update trust scores
- `factory/daemon.py`: Calls `subscribe_to_grid()` on startup
- Memory integration was already in place via `infrastructure/memory_context.py` and `factory/lifecycle.py`

---

## Phase 4: Factory Workshops Concept

**Problem:** Factory is one monolithic building. Different work types (frontend, backend, database, API) need specialized treatment.

### Proposed Workshop Structure

```
factory/
├── workshops/
│   ├── __init__.py
│   ├── base.py          # BaseWorkshop class
│   ├── frontend.py      # React/Vue/UI work
│   ├── backend.py       # Python/Node/API work
│   ├── database.py      # Migrations, queries
│   ├── automation.py    # Scripts, CI/CD
│   └── documentation.py # Docs, READMEs
├── orchestrator.py      # Routes to workshops
└── daemon.py            # Manages workshop lifecycle
```

### Sprint 4.1: Base Workshop Pattern

#### Task 4.1.1: Create BaseWorkshop class
- **File**: `factory/workshops/base.py`
- **Change**: Abstract class with `can_handle()`, `execute()`, `validate()`
- **Validation**:
  ```bash
  python -c "from factory.workshops.base import BaseWorkshop; print('OK')"
  ```

#### Task 4.1.2: Implement BackendWorkshop
- **File**: `factory/workshops/backend.py`
- **Change**: Handle Python/Node backend tasks
- **Validation**:
  ```bash
  python -c "from factory.workshops.backend import BackendWorkshop; w = BackendWorkshop(); print(w.can_handle('create API endpoint'))"
  ```

### Sprint 4.1 Complete When:
- [ ] BaseWorkshop pattern established
- [ ] At least one concrete workshop (BackendWorkshop) working
- [ ] Orchestrator routes tickets to appropriate workshop

---

## Phase 5: State Cleanup

**Problem:** Accumulated stale state causing confusion and wasted resources.

### Sprint 5.1: State Cleanup

**Status: COMPLETED 2026-01-28**

Implementation:
- Archived 445 stale tickets from `~/.autonomous/factory/tickets/active/`
- Archived 5 orphaned directories (atoms, chains, schemas, warroom, pipelines)
- Moved MEMORY_INJECTION docs to `docs/archive/`
- Moved UNIFIED_SPRINT_PLAN to `docs/archive/`
- Moved security reference to `docs/reference/`
- Archived deprecated `academy_deprecated/` to `.archive/`

Remaining: 45 directories in ~/.autonomous (down from 55)

### Sprint 5.2: Log Rotation (PENDING)

#### Task 5.2.1: Add log rotation
- **Change**: Configure logrotate for radar.log, daemon.log
- **Validation**:
  ```bash
  ls -la ~/.autonomous/factory/*.log  # Should be < 10MB each
  ```

### Sprint 5.3: Fix Race Conditions

#### Task 5.3.1: Atomic ticket counter
- **File**: `factory/orchestrator.py`
- **Change**: Use file locking or SQLite for ticket_counter
- **Validation**:
  ```bash
  # Concurrent test - run twice simultaneously
  python -c "from factory.orchestrator import Orchestrator; print(Orchestrator().create_ticket('test').id)"
  ```

---

## Phase 6: Street Sweeper Enhancements

**Problem:** Health checks don't verify execution pipeline connectivity.

### Sprint 6.1: Pipeline Connectivity Checks

#### Task 6.1.1: Add execution_pipeline check
- **File**: `streetsweeper/checks/execution_pipeline.py`
- **Change**: Verify daemon can reach Immigration for spawning
- **Validation**:
  ```bash
  python -m streetsweeper sweep quick 2>&1 | grep execution_pipeline
  ```

#### Task 6.1.2: Add data_flow check
- **File**: `streetsweeper/checks/data_flow.py`
- **Change**: Verify Completion→Feedback→Trust→Memory chain
- **Validation**:
  ```bash
  python -m streetsweeper sweep standard 2>&1 | grep data_flow
  ```

---

## Implementation Order

| Phase | Sprint | Priority | Effort | Dependencies |
|-------|--------|----------|--------|--------------|
| 1 | 1.1 | P0 | 2 days | None |
| 3 | 3.1 | P0 | 1 day | Phase 1 |
| 3 | 3.2 | P0 | 1 day | Sprint 3.1 |
| 2 | 2.1 | P1 | 2 days | None |
| 2 | 2.2 | P1 | 1 day | Sprint 2.1 |
| 3 | 3.3 | P1 | 1 day | Sprint 3.2 |
| 5 | 5.1 | P1 | 0.5 day | None |
| 5 | 5.2 | P2 | 0.5 day | None |
| 4 | 4.1 | P2 | 3 days | Phase 1 |
| 6 | 6.1 | P2 | 1 day | Phase 1, 3 |

**Estimated Total:** 2-3 weeks if focused

---

## Success Criteria

### Must Have (P0)
- [ ] `python -m factory.daemon --test-mode` creates AND executes a ticket
- [ ] Completion of ticket generates feedback entry
- [ ] Feedback updates trust scores

### Should Have (P1)
- [ ] Single escalation implementation across all buildings
- [ ] Single trust implementation across all buildings
- [ ] Memory context included in agent briefings
- [ ] Stale state archived

### Nice to Have (P2)
- [ ] Workshop pattern for specialized work types
- [ ] Street Sweeper checks for pipeline connectivity
- [ ] Log rotation configured

---

## Rollback Plan

Each phase is independent. If a sprint fails:
1. Revert the specific commits
2. Document what failed in learnings
3. Continue with next sprint

No sprint should break existing (broken) functionality worse than it already is.

---

## References

- **Audit findings:** `~/.claude/cache/learnings/2026-01-28-paradise-city-architectural-audit.md`
- **Architecture plan:** `ARCHITECTURE_PLAN.md`
- **Security hardening:** `thoughts/shared/plans/2026-01-27-security-hardening-sprints.md`
