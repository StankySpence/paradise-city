# Paradise City - Communication Standards

**Purpose:** Inter-building communication patterns and conventions  
**Last Updated:** 2026-01-23

---

## Postal Service

### Handoff Format

All inter-building communication uses Postal handoffs:

```json
{
  "handoff_id": "H-YYYY-XXX",
  "source_building": "kitchen",
  "destination_building": "repairshop",
  "work_item_id": "TKT-001",
  "payload": {
    "type": "bug_report",
    "data": {...}
  },
  "context": {
    "priority": "normal",
    "urgency": "medium"
  },
  "status": "queued",
  "created_at": "2026-01-23T10:00:00Z"
}
```

### Handoff Types

| Type | Purpose | Example |
|------|---------|---------|
| `work_item` | Task/ticket handoff | Kitchen → Test Track |
| `status_update` | Progress report | Kitchen → Control Tower |
| `completion` | Work complete | Test Track → Kitchen |
| `escalation` | Needs attention | Any → Control Tower |
| `map` | Architecture artifact | Building → Museum |

---

## Signals

Buildings emit signals for important events:

| Signal | Meaning | Emitted By |
|--------|---------|------------|
| `HANDOFF_QUEUED` | Handoff created | Postal |
| `WORK_STARTED` | Work began | Kitchen |
| `WORK_COMPLETE` | Work finished | Kitchen |
| `TEST_PASSED` | Tests pass | Test Track |
| `TEST_FAILED` | Tests fail | Test Track |
| `BUG_INTAKE` | Bug received | Repair Shop |
| `FIX_VERIFIED` | Fix confirmed | Repair Shop |

---

## Communication Patterns

### Request-Response
- Use Postal handoffs with `work_item_id`
- Include callback building in `context`
- Example: Kitchen requests test → Test Track responds with results

### Pub-Sub (Status Updates)
- Buildings publish status to Dispatch Board
- Control Tower subscribes to all status
- Example: Kitchen sends status updates → Infrastructure aggregates

### Event-Driven
- Buildings emit signals on events
- Other buildings can subscribe
- Example: Test Track emits `TEST_FAILED` → Repair Shop reacts

---

## Error Communication

### Escalation
- Use `escalation` handoff type
- Include error context and stack trace
- Route to Control Tower or Repair Shop

### Retry Logic
- Include `retry_count` in handoff context
- Max retries: 3 (configurable)
- After max: escalate

---

## Best Practices

1. **Always use Postal** for cross-building communication
2. **Include context** in handoffs (priority, urgency, metadata)
3. **Track handoffs** with `handoff_id` for debugging
4. **Handle failures gracefully** with fallbacks
5. **Log all handoffs** for audit trail

---

## Integration Examples

### Kitchen → Test Track
```python
from postal.postal import PostalService

postal = PostalService()
postal.send(
    source="kitchen",
    destination="testtrack",
    work_item_id="TKT-001",
    payload={"type": "test_request", "test_suite": "unit"},
    context={"priority": "normal"}
)
```

### Library → Kitchen (Research Complete)
```python
postal.send(
    source="library",
    destination="kitchen",
    work_item_id="PROJ-001",
    payload={"type": "research_complete", "synthesis": "..."},
    context={"priority": "normal"}
)
```

---

**Reference:** See `postal/PROTOCOL.md` for full Postal API and `infrastructure/standards/code.md` for code patterns.
