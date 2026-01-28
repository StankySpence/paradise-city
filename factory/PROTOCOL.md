# Factory Protocol

**Building:** Factory
**Purpose:** Task orchestration, ticket lifecycle, worker coordination
**Status:** Active
**Last Updated:** 2026-01-27
**Completion:** 100%

---

## The Metaphor

The Factory is the execution engine of Paradise City. It manages tickets (work items), coordinates workers (agents), monitors heat (load), and handles escalation when tasks fail or stall.

## Functions

### 1. Ticket Lifecycle
Tickets flow through states:
```
PENDING → ACTIVE → (COMPLETED | BLOCKED | FAILED)
         ↓
       BLOCKED → ACTIVE (retry)
```

### 2. Worker Coordination
- Worker passes grant access to ticket types
- Heat monitoring prevents overload
- Escalation engine handles failures

### 3. Cost Tracking
- All work goes through Governor for budget approval
- Tokens tracked per task, aggregated per building

### 4. Daemon
Background process that:
- Watches for new tickets
- Assigns workers
- Monitors timeouts
- Triggers escalations

## Files

| File | Purpose |
|------|---------|
| `orchestrator.py` | Core ticket/priority management |
| `daemon.py` | Background orchestration daemon |
| `spawner.py` | Claude Code subprocess spawning |
| `escalation.py` | Failure handling and escalation |
| `heat.py` | Load monitoring |
| `passes.py` | Worker access control |
| `lifecycle.py` | Full agent lifecycle orchestration (planned) |

## Integration

- **From Control Tower:** Directives and plans
- **To Test Track:** Completed work for verification
- **To Repair Shop:** Failed tasks for debugging
- **From Governor:** Budget approval for spawns

## CLI

```bash
python factory/daemon.py --test-mode     # 60s test run
python factory/daemon.py                 # Production daemon
python factory/orchestrator.py status    # View tickets
```

---

## Spawner Security

The `spawner.py` module spawns Claude Code subprocess agents. Security hardening in progress:

### Current Vulnerabilities (Being Fixed)
| ID | Issue | Status |
|----|-------|--------|
| V3 | Unvalidated prompt injection | **OPEN** - ticket description passed directly to LLM |
| V6 | Path traversal via ticket_id | **OPEN** - handoff path uses unvalidated ticket_id |

### Planned Security Measures
1. **Input Validation** - Validate ticket_id format (`^[A-Z]+-\d+$`)
2. **Path Validation** - Ensure handoff path within allowed directories
3. **Payload Sanitization** - Filter prompt injection patterns from descriptions
4. **Charter Injection** - Load building charter to restrict agent capabilities
5. **Agent ID Validation** - Verify agent identity before granting trust benefits

### Spawner Security Flow (Planned)
```
Spawn Request
     │
     ▼
┌─────────────────────────┐
│ 1. Validate ticket_id   │──→ Reject if invalid format
└─────────────────────────┘
     │
     ▼
┌─────────────────────────┐
│ 2. Validate paths       │──→ Reject if outside allowed dirs
└─────────────────────────┘
     │
     ▼
┌─────────────────────────┐
│ 3. Sanitize description │──→ Filter injection patterns
└─────────────────────────┘
     │
     ▼
┌─────────────────────────┐
│ 4. Load charter         │──→ Building-scoped constraints
└─────────────────────────┘
     │
     ▼
┌─────────────────────────┐
│ 5. Generate briefing    │──→ Health + memory context
└─────────────────────────┘
     │
     ▼
    Spawn with full context
```

See `SECURITY.md` for full details.

---

## Known Issues

- V3: Prompt injection in spawner (security hardening planned)
- V6: Path traversal in spawner (security hardening planned)

---

## Expert Patterns

### Lean/Kanban Flow
- **Pull-Based:** Workers pull from queue, never pushed
- **Single Piece Flow:** Complete one ticket before starting next
- **Visual Management:** All work visible in queue/active/done columns

### WIP Limits
| Station | WIP Limit | Rationale |
|---------|-----------|-----------|
| Builder | 3 | Focus prevents context-switching |
| Researcher | 2 | Deep work needs concentration |
| Verifier | 5 | Quick checks, higher throughput |
| Integrator | 1 | Merge conflicts from parallel work |

### Little's Law
```
Lead Time = WIP / Throughput

To reduce lead time: Lower WIP OR increase throughput
```
Monitor: If lead time rises, check WIP limits first.

---

## Decision Trees

```
                    ┌─────────────────────┐
                    │ New Ticket Arrives  │
                    └──────────┬──────────┘
                               ↓
                    ┌─────────────────────┐
              Yes ← │ Station at WIP?     │ → No
               ↓    └─────────────────────┘    ↓
        Queue (FIFO)                      Assign Worker
               ↓                               ↓
        Wait for slot              ┌─────────────────┐
                                   │ Worker has pass?│
                             Yes ← └─────────────────┘ → No
                              ↓                          ↓
                         Execute                   Request Pass
                              ↓                          ↓
                    ┌─────────────────┐          Wait for Grant
                    │ Heat > 80%?     │
              Yes ← └─────────────────┘ → No
               ↓                          ↓
        Throttle / Cooldown          Continue Normal
```

---

## Anti-Patterns

| Anti-Pattern | Why Bad | Fix |
|--------------|---------|-----|
| **Push Everything** | Overwhelms workers, thrashing | Strict pull + WIP limits |
| **Ignoring Heat** | System crashes, work lost | Auto-throttle at 80% |
| **Skip Passes** | Unauthorized work, trust erosion | Enforce pass checks |
| **Batch Transfers** | Hides problems, delays feedback | Single piece flow |

---

## Observability

### Key Metrics
- **Cycle Time:** Start-to-done per ticket
- **Throughput:** Tickets completed/hour
- **WIP Age:** How long tickets sit in progress
- **Block Rate:** % of tickets that get blocked

### Health Signals
```bash
# Check active WIP
python factory/orchestrator.py status | grep ACTIVE | wc -l

# Check heat level
python factory/heat.py current

# Find old tickets
python factory/orchestrator.py status | grep PENDING | head -10
```

---

## Recovery Playbooks

### WIP Explosion
1. Freeze new ticket intake
2. Focus all workers on completing existing
3. Clear blocked tickets (escalate or abort)
4. Resume intake when WIP < 50% limit

### Worker Stall
1. Check heat (may be throttled)
2. Verify pass is valid
3. Check for dependency deadlock
4. Force-reassign or spawn fresh worker

### Escalation Storm
1. Pause escalation engine temporarily
2. Batch-review violations
3. Adjust thresholds if too aggressive
4. Resume with updated policy

---

## Future Enhancements

- WebSocket-based live dashboard
- Distributed worker pools
- Cross-machine coordination
- Charter-based agent isolation
- Memory integration for context
- Shift change protocol for session continuity
