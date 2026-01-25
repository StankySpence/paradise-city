# Postal Service Protocol

**Building:** Postal Service
**Purpose:** Cross-Building Handoffs
**Status:** Active
**Last Updated:** 2026-01-23
**Completion:** 100%

---

## The Metaphor

The Postal Service handles all handoffs between buildings. Work items, context, and artifacts flow through the postal system with tracking.

## Workflow

```
SEND → ROUTE → TRACK → DELIVER
```

| Stage | Description |
|-------|-------------|
| **Send** | Building creates handoff |
| **Route** | Postal validates route |
| **Track** | Status is monitored |
| **Deliver** | Recipient building receives |

## Directory Structure (Runtime)

```
~/.autonomous/paradise-city/postal/
├── outbox/           # Pending sends
├── inbox/            # Received items
├── routes/
│   └── routes.json   # Valid routes
└── tracking/         # Status records
```

## Handoff Schema

```json
{
  "handoff_id": "H-2026-001",
  "source_building": "factory",
  "destination_building": "repairshop",
  "work_item_id": "TKT-001",
  "payload": {},
  "context": {},
  "priority": "normal",
  "status": "queued",
  "created_at": "2026-01-23T10:00:00Z"
}
```

## Routes

See `routes/routes.json` for valid building-to-building routes.

## Signals

| Signal | Meaning |
|--------|---------|
| `HANDOFF_QUEUED` | Handoff created |
| `HANDOFF_IN_TRANSIT` | Being processed |
| `HANDOFF_DELIVERED` | Successfully received |
| `HANDOFF_FAILED` | Delivery failed |

---

## Capabilities

- Cross-building message routing via `postal.py` and `routes.py`
- Handoff tracking and delivery confirmation
- Route validation and discovery
- Integration with all Paradise City buildings

## Integration Points

- **From/To:** All buildings (Factory, Control Tower, Repair Shop, Test Track, Lab, Library, Museum, Academy, Port, Infrastructure)
- **Routes:** Defined in `routes/routes.json`
- **Tracking:** Status updates via Postal tracking system

## Known Issues

- None

---

## Expert Patterns

### Delivery Guarantees
| Guarantee | Meaning | Use Case |
|-----------|---------|----------|
| **At-most-once** | Fire and forget | Notifications, metrics |
| **At-least-once** | Retry until ACK | Work handoffs (default) |
| **Exactly-once** | Dedupe + ACK | Financial, idempotent ops |

### Dead Letter Queue (DLQ)
Failed deliveries go to DLQ for manual review:
```
~/.autonomous/paradise-city/postal/dlq/
└── failed_handoffs.json
```

### Circuit Breaker
Protect against cascade failures:
```
CLOSED (normal) ──failures exceed threshold──► OPEN (fail fast)
       ▲                                            │
       │                                            │
       └────────────timeout─────────────────────────┘
                                                    │
                                              HALF-OPEN (test)
```

### Backpressure
When recipient overwhelmed:
1. Slow down sender (rate limit)
2. Queue locally (bounded buffer)
3. Reject with retry-after header
4. Drop lowest priority (last resort)

---

## Decision Trees

### Delivery Strategy
```
Handoff received
    │
    ├─ Priority = urgent? ─────► Immediate delivery, no queue
    │
    ├─ Recipient healthy? ─────► Normal delivery
    │
    ├─ Circuit open? ──────────► Queue locally, retry later
    │
    └─ DLQ threshold hit? ─────► Alert, stop retries
```

### Retry Policy
```
Delivery failed
    │
    ├─ Attempt 1? ─────────────► Retry in 1s
    │
    ├─ Attempt 2? ─────────────► Retry in 5s
    │
    ├─ Attempt 3? ─────────────► Retry in 30s
    │
    └─ Attempt 4+? ────────────► Move to DLQ
```

---

## Anti-Patterns

| Anti-Pattern | Why It's Bad | Fix |
|--------------|--------------|-----|
| **Fire and forget** | Lost handoffs | Require ACK for work items |
| **Infinite retries** | Resource exhaustion | Cap retries, use DLQ |
| **No timeout** | Stuck deliveries | Set delivery timeout |
| **Tight coupling** | One failure cascades | Use circuit breaker |

---

## Observability

### Metrics to Track
- **Delivery latency:** Time from send to ACK
- **Retry rate:** Retries per handoff
- **DLQ depth:** Unprocessed failures
- **Circuit state:** Open/closed per route

### Alerts
- DLQ depth > 10 = delivery pipeline broken
- Retry rate > 30% = recipient unhealthy
- Circuit open > 5min = route degraded

### Handoff Tracing
Each handoff has traceable ID:
```
H-{timestamp}-{source}-{dest}-{seq}
```

---

## Recovery Playbooks

### DLQ Overflow
1. Stop accepting new handoffs temporarily
2. Review DLQ entries for patterns
3. Fix underlying issue (recipient down?)
4. Replay DLQ in order
5. Resume normal operations

### Circuit Stuck Open
1. Check recipient building health
2. Manually test delivery to recipient
3. If healthy, reset circuit state
4. If unhealthy, fix recipient first

### Lost Handoff
1. Check outbox for pending sends
2. Check tracking for last known state
3. Check recipient inbox
4. Re-send if not delivered
5. Mark as failed if unrecoverable

### Route Misconfiguration
1. Validate routes.json syntax
2. Check both buildings exist
3. Verify bidirectional routes if needed
4. Reload routes after fix

---

## Future Enhancements

- Priority routing for urgent handoffs
- Delivery receipts and acknowledgments
- Handoff batching for efficiency
