# Factory Protocol

**Building:** Factory
**Purpose:** Task orchestration, ticket lifecycle, worker coordination
**Status:** Active
**Last Updated:** 2026-01-24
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
| `escalation.py` | Failure handling and escalation |
| `heat.py` | Load monitoring |
| `passes.py` | Worker access control |
| `trust.py` | Agent trust levels |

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

## Known Issues

- None

## Future Enhancements

- WebSocket-based live dashboard
- Distributed worker pools
- Cross-machine coordination
