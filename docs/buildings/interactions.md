# 🏗️ Paradise City Building Interactions

This document describes how Paradise City's 9 core buildings communicate, the data flows between them, and the event publishing/subscribing patterns.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         PARADISE CITY                                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │                      COMMAND ANNEX                                     │ │
│  │  ┌─────────────────────────────────────────────────────────────────┐  │ │
│  │  │ 🗼 Control Tower                                                │  │ │
│  │  │  - Directives, Planning, Routing, Governance                  │  │ │
│  │  │  - Contains: Grid, Governor, Radar, TimeKeeper                 │  │ │
│  │  └─────────────────────────────────────────────────────────────────┘  │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                              │                                              │
│                              ▼                                              │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │                      FACTORY ANNEX                                     │ │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐       │ │
│  │  │ 🏭 Factory      │  │ 📚 Library      │  │ 🔬 R&D          │       │ │
│  │  │  - Execution    │  │  - Research     │  │  - Experiments  │       │ │
│  │  └─────────────────┘  └─────────────────┘  └─────────────────┘       │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                              │                                              │
│                              ▼                                              │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │                      QA ANNEX                                          │ │
│  │  ┌─────────────────┐  ┌─────────────────┐                            │ │
│  │  │ 🏎️ Test Track   │  │ 🔧 Repair Shop  │                            │ │
│  │  │  - Validation   │  │  - Debugging    │                            │ │
│  │  └─────────────────┘  └─────────────────┘                            │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                              │                                              │
│                              ▼                                              │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │                      PORT ANNEX                                        │ │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐       │ │
│  │  │ ⚓ Port         │  │ 🛂 Immigration  │  │ 🛃 Customs       │       │ │
│  │  │  - LLM API      │  │  - Agents       │  │  - Routing       │       │ │
│  │  └─────────────────┘  └─────────────────┘  └─────────────────┘       │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                              │                                              │
│                              ▼                                              │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │                      COMMONS ANNEX                                     │ │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐       │ │
│  │  │ 📢 Notifications│  │ 🏛️ Museum       │  │ 🧠 Memory       │       │ │
│  │  │  - Alerts       │  │  - Docs/Maps    │  │  - Knowledge    │       │ │
│  │  └─────────────────┘  └─────────────────┘  └─────────────────┘       │ │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐       │ │
│  │  │ 🔒 Locksmith    │  │ 📮 Postal       │  │ 🏗️ Infrastructure│      │ │
│  │  │  - Secrets      │  │  - Messaging    │  │  - Dispatch      │      │ │
│  │  └─────────────────┘  └─────────────────┘  └─────────────────┘       │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Building Communication Patterns

### 1. Directive Flow (Control Tower → Factory)

```
Control Tower                                    Factory
     │                                              │
     │ 1. Issue Directive                           │
     │─────────────────────────────────────────────>│
     │                                              │
     │ 2. Create Plan (3-5 iterations)              │
     │─────────────────────────────────────────────>│
     │                                              │
     │ 3. Generate Execution Plan                   │
     │─────────────────────────────────────────────>│
     │                                              │
     │ 4. Route to Factory                          │
     │─────────────────────────────────────────────>│
     │                                              │
     │ 5. Create Tickets from Plan                  │
     │<─────────────────────────────────────────────│
     │                                              │
     │ 6. Status Updates                            │
     │<─────────────────────────────────────────────│
     │                                              │
     │ 7. Escalations (if violations)               │
     │<─────────────────────────────────────────────│
     │                                              │
     │ 8. Completion                                │
     │<─────────────────────────────────────────────│
```

**Events Published:**
- `controltower.directive.issued`
- `controltower.plan.approved`
- `factory.ticket.created`
- `factory.ticket.completed`
- `factory.escalation`

---

### 2. Work Execution Flow (Factory → Test Track → Repair Shop)

```
Factory          Test Track          Repair Shop
   │                  │                  │
   │ 1. Complete      │                  │
   │ Work             │                  │
   │─────────────────>│                  │
   │                  │                  │
   │                  │ 2. Run Tests     │
   │                  │ (queue & execute)│
   │                  │                  │
   │                  │ 3. Test Results  │
   │                  │                  │
   │    ┌─────────────┴─────────┐        │
   │    │                       │        │
   │    ▼                       ▼        │
   │  PASS                    FAIL       │
   │    │                       │        │
   │    │                       │ 4. Send│
   │    │                       │ to     │
   │    │                       │ Repair │
   │    │                       │────────>│
   │    │                       │        │
   │    │                       │ 5. Fix │
   │    │                       │        │
   │    │                       │ 6. Send│
   │    │                       │ Back   │
   │    │                       │<────────│
   │    │                       │        │
   │    │                       │ 7. Re-run
   │    │                       │ Tests  │
   │    │                       │────────>│
   │    │                       │ (pass) │
   │    │                       │        │
   │    ▼                       ▼        │
   │  COMPLETE                                       │
```

**Events Published:**
- `factory.work.completed`
- `testtrack.test.queued`
- `testtrack.test.passed`
- `testtrack.test.failed`
- `repairshop.case.intake`
- `repairshop.case.fixed`

---

### 3. Agent Spawning Flow (Factory → Immigration → Port)

```
Factory           Immigration            Port
   │                  │                  │
   │ 1. Need Worker   │                  │
   │─────────────────>│                  │
   │                  │                  │
   │                  │ 2. Check Budget  │
   │                  │─────────────────>│
   │                  │ (Governor)       │
   │                  │                  │
   │                  │ 3. Budget OK     │
   │                  │<─────────────────│
   │                  │                  │
   │                  │ 4. Assemble Agent│
   │                  │ (with charter)   │
   │                  │                  │
   │                  │ 5. Request LLM   │
   │                  │─────────────────>│
   │                  │                  │
   │                  │ 6. LLM Response  │
   │                  │<─────────────────│
   │                  │                  │
   │ 7. Spawned Agent │                  │
   │<─────────────────│                  │
   │                  │                  │
   │ 8. Execute Work  │                  │
   │ (agent runs)     │                  │
   │                  │                  │
   │ 9. Complete      │                  │
   │─────────────────>│                  │
   │                  │                  │
   │                  │ 10. Record Stats │
   │                  │ (Trust, Memory)  │
```

**Events Published:**
- `immigration.spawn.requested`
- `immigration.spawn.approved`
- `immigration.spawn.completed`
- `factory.worker.assigned`
- `factory.worker.completed`

---

### 4. Research Flow (Factory → Library → Port)

```
Factory           Library              Port
   │                  │                  │
   │ 1. Need Research │                  │
   │─────────────────>│                  │
   │                  │                  │
   │                  │ 2. Check Cache   │
   │                  │                  │
   │                  │ 3. Cache Miss    │
   │                  │                  │
   │                  │ 4. Search/Query  │
   │                  │─────────────────>│
   │                  │ (LLM or Web)     │
   │                  │                  │
   │                  │ 5. Results       │
   │                  │<─────────────────│
   │                  │                  │
   │                  │ 6. Cache Results │
   │                  │                  │
   │ 7. Research      │                  │
   │ Results          │                  │
   │<─────────────────│                  │
```

---

### 5. Notification Flow (All Buildings → Notifications)

```
┌─────────────┐
│  Factory    │
└──────┬──────┘
       │
┌──────┴──────┐    ┌───────────────┐    ┌───────────────┐
│ Control     │    │  📢           │    │  Telegram     │
│ Tower       │───>│ Notifications │───>│  Bot          │
└─────────────┘    │               │    └───────────────┘
                   │  - Rules      │
┌─────────────┐    │  - Routing    │    ┌───────────────┐
│ Test Track  │    │  - History    │    │  Console      │
└─────────────┘    │               │───>│  (local)      │
       │           └───────────────┘    └───────────────┘
       │
┌──────┴──────┐
│ Repair Shop │
└─────────────┘
```

---

## Data Flow Summary

### Primary Data Flows

| Flow | Path | Data | Purpose |
|------|------|------|---------|
| **Work Dispatch** | Control Tower → Factory → Test Track | Directives, Plans, Tickets | Task execution |
| **Bug Fix** | Test Track → Repair Shop → Factory | Failed tests, Fixes | Quality assurance |
| **Agent Provisioning** | Factory → Immigration → Port | Spawn requests, Agents | Workforce management |
| **Research** | Factory → Library → Port | Queries, Results | Knowledge acquisition |
| **Documentation** | All → Museum | Maps, Diagrams | Knowledge preservation |
| **Alerting** | All → Notifications | Events, Alerts | Human notification |

### Data Types by Building

| Building | Input | Output | Storage |
|----------|-------|--------|---------|
| **Control Tower** | Requests, Escalations | Directives, Plans | `~/.autonomous/paradise-city/controltower/` |
| **Factory** | Directives, Agents | Completed work, Escalations | `~/.autonomous/factory/` |
| **Library** | Queries | Research results | Cache: `~/.paradise-city/library/cache` |
| **Museum** | Maps, Diagrams | City navigation | `museum/archives/` |
| **Test Track** | Code to test | Test results | `~/.autonomous/paradise-city/testtrack/` |
| **Repair Shop** | Bugs | Fixes | `~/.autonomous/paradise-city/repairshop/` |
| **Immigration** | Spawn requests | Agents | `~/.autonomous/paradise-city/immigration/` |
| **Port** | LLM requests | Responses | Cost tracking only |
| **Notifications** | Events | Alerts | `~/.paradise-city/notifications/history.jsonl` |

---

## Grid Event Catalog

### Control Tower Events

| Event | Direction | Payload | Description |
|-------|-----------|---------|-------------|
| `controltower.directive.issued` | Publish | `{directive_id, title, priority}` | New directive created |
| `controltower.directive.completed` | Publish | `{directive_id, success}` | Directive finished |
| `controltower.plan.approved` | Publish | `{plan_id, directive_id}` | Plan ready for execution |
| `controltower.escalation` | Subscribe | `{type, severity, ticket_id}` | Escalation from buildings |

### Factory Events

| Event | Direction | Payload | Description |
|-------|-----------|---------|-------------|
| `factory.ticket.created` | Publish | `{ticket_id, title, priority}` | New ticket |
| `factory.ticket.assigned` | Publish | `{ticket_id, worker_id}` | Worker assigned |
| `factory.ticket.completed` | Publish | `{ticket_id, result}` | Work finished |
| `factory.ticket.failed` | Publish | `{ticket_id, error}` | Work failed |
| `factory.escalation` | Publish | `{type, ticket_id, reason}` | Threshold violation |
| `controltower.directive` | Subscribe | `{directive_id, ...}` | Receive directives |

### Test Track Events

| Event | Direction | Payload | Description |
|-------|-----------|---------|-------------|
| `testtrack.test.queued` | Publish | `{test_id, type, target}` | Test queued |
| `testtrack.test.running` | Publish | `{test_id}` | Test started |
| `testtrack.test.passed` | Publish | `{test_id, coverage}` | All tests passed |
| `testtrack.test.failed` | Publish | `{test_id, failures}` | Tests failed |
| `factory.work.completed` | Subscribe | `{ticket_id, ...}` | Receive work to test |

### Repair Shop Events

| Event | Direction | Payload | Description |
|-------|-----------|---------|-------------|
| `repairshop.case.intake` | Publish | `{case_id, title, source}` | New bug received |
| `repairshop.case.diagnosed` | Publish | `{case_id, root_cause}` | Diagnosis complete |
| `repairshop.case.fixed` | Publish | `{case_id, files_changed}` | Fix implemented |
| `repairshop.case.verified` | Publish | `{case_id, success}` | Fix verified |
| `testtrack.test.failed` | Subscribe | `{test_id, ...}` | Receive failed tests |

### Immigration Events

| Event | Direction | Payload | Description |
|-------|-----------|---------|-------------|
| `immigration.spawn.requested` | Publish | `{request_id, building}` | Spawn requested |
| `immigration.spawn.approved` | Publish | `{agent_id, ticket_id}` | Spawn approved |
| `immigration.spawn.completed` | Publish | `{agent_id, ticket_id}` | Agent ready |
| `immigration.swarm.started` | Publish | `{swarm_id, profile}` | Swarm launched |
| `immigration.swarm.completed` | Publish | `{swarm_id, results}` | Swarm finished |
| `factory.spawn.request` | Subscribe | `{ticket_id, ...}` | Receive spawn requests |

### Notifications Events

| Event | Direction | Payload | Description |
|-------|-----------|---------|-------------|
| `notifications.alert.sent` | Publish | `{alert_id, severity, channels}` | Alert dispatched |
| `*.escalation` | Subscribe | All escalation events | Route to humans |
| `*.completed` | Subscribe | All completion events | Status updates |
| `*.failed` | Subscribe | All failure events | Error alerts |

---

## Integration Patterns

### 1. Request-Response (Synchronous)

```python
# Control Tower → Factory
result = factory.create_ticket(directive)
ticket = result.ticket
```

Used for:
- Creating tickets from directives
- Spawning agents
- Querying status

### 2. Event-Driven (Asynchronous)

```python
# Subscribe to events
grid.subscribe("factory.ticket.completed", on_ticket_complete)

# Publish events
grid.publish("factory.ticket.completed", {"ticket_id": "TKT-001"})
```

Used for:
- Status updates
- Escalations
- Completion notifications

### 3. Pub/Sub Broadcast

```python
# Broadcast to all interested parties
grid.publish("system.alert", {"severity": "critical"})
```

Used for:
- System-wide alerts
- Health status
- Policy updates

### 4. Work Queue

```python
# Queue work for later processing
testtrack.queue_test(TestRequest(...))

# Process from queue (async)
while True:
    request = testtrack.dequeue()
    process(request)
```

Used for:
- Test execution
- Ticket processing
- Notification delivery

---

## Communication Security

### Data Flow Security

| Flow | Security | Notes |
|------|----------|-------|
| Internal Building | Trusted | Within same process |
| Grid Events | Authenticated | Signed events |
| File System | Permission-based | 0600 for sensitive |
| Port → Cloud LLM | API keys | Encrypted transport |
| Telegram | Token-based | Bot authentication |

### Charter-Based Isolation

Each building's agents are restricted by their `CHARTER.md`:

```
Building Charter
       │
       ├── Allowed Tools ──► Immigration filters tools at spawn
       │
       ├── Allowed APIs ───► Port restricts LLM access
       │
       ├── Allowed Buildings ──► Grid filters subscriptions
       │
       └── Anti-Patterns ──► Enforced by validation
```

---

## Scalability Considerations

### Horizontal Scaling

```
Current: Single Machine
Future:
┌─────────────────────────────────────────────────┐
│              Load Balancer                      │
└───────────────┬─────────────────┬───────────────┘
                │                 │
        ┌───────┴───────┐ ┌───────┴───────┐
        │  Factory Node │ │  Factory Node │
        │      1        │ │      2        │
        └───────────────┘ └───────────────┘
                │                 │
                └────────┬────────┘
                         │
                ┌────────┴────────┐
                │  Shared Queue   │
                │  (Redis/Rabbit) │
                └─────────────────┘
```

### Event Volume Handling

| Volume Level | Strategy |
|--------------|----------|
| < 100 events/min | Direct Grid pub/sub |
| 100-1000/min | Buffered publishing |
| > 1000/min | Sampling + aggregation |

---

## Related Documentation

- [Factory](./factory.md) - Ticket lifecycle and orchestration
- [Control Tower](./controltower.md) - Directives and planning
- [Grid](../grid.md) - Pub/sub messaging system
- [Postal](../postal.md) - Human-facing messaging
