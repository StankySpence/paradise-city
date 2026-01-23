# Postal Service Protocol

**Building:** Postal Service
**Purpose:** Cross-Building Handoffs
**Status:** Draft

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
  "source_building": "kitchen",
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

**Status:** Placeholder - awaiting full protocol definition
