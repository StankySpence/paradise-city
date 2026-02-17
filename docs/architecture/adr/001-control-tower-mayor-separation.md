# ADR 001: Control Tower vs Mayor Separation

**Status:** Accepted  
**Date:** 2026-02-16  
**Deciders:** Architecture Team  

---

## Context

Paradise City needed clear separation between:
1. **Strategic decision-making** (what should we do?)
2. **Operational oversight** (how is the system running?)
3. **Interface layer** (how do humans interact?)

We evaluated three architectural patterns:

### Option A: Monolithic Control Center
Combine all functions into a single "Mayor" component.

```
┌─────────────────────┐
│       MAYOR         │
│  (Everything)       │
│  - Decisions        │
│  - Resource mgmt    │
│  - Human interface  │
└─────────────────────┘
```

**Pros:**
- Simple mental model
- Single point of control

**Cons:**
- Blurred responsibility boundaries
- Hard to test in isolation
- Risk of mixing policy with execution

### Option B: Fully Distributed
No central authority; buildings coordinate peer-to-peer.

```
┌─────┐   ┌─────┐   ┌─────┐
│ A   │◄─►│ B   │◄─►│ C   │
└─────┘   └─────┘   └─────┘
```

**Pros:**
- No single point of failure
- True autonomy

**Cons:**
- Coordination complexity
- No global resource view
- Hard to enforce policies

### Option C: Control Tower + Mayor (Selected)
Separate strategic command (Control Tower) from interface (Mayor).

```
┌─────────────────────────────────────┐
│              MAYOR                  │
│    (Interface, Presentation)        │
│    - Dashboard                      │
│    - Notifications                  │
│    - Human escalation               │
└───────────────┬─────────────────────┘
                │
                ▼
┌─────────────────────────────────────┐
│         CONTROL TOWER               │
│    (Strategic Command)              │
│    - Governor (budget)              │
│    - Work Registry (conflicts)      │
│    - Radar (monitoring)             │
│    - Trust Manager (permissions)    │
│    - Decision Engine (strategy)     │
└──────┬──────────────┬───────────────┘
       │              │
       ▼              ▼
  ┌─────────┐   ┌─────────┐
  │ FACTORY │   │   R&D   │
  └─────────┘   └─────────┘
```

---

## Decision

We chose **Option C: Control Tower + Mayor Separation**.

The Mayor is the **interface layer**—presentation, notification, and human-facing concerns.
The Control Tower is the **strategic layer**—resource allocation, conflict detection, and high-level coordination.

### Responsibilities

| Concern | Control Tower | Mayor |
|---------|---------------|-------|
| Budget management | ✅ Governor | ❌ |
| Conflict detection | ✅ Work Registry | ❌ |
| Agent trust levels | ✅ Trust Manager | ❌ |
| Strategic decisions | ✅ Decision Engine | ❌ |
| Dashboard UI | ❌ | ✅ Flask app |
| Notifications | ❌ | ✅ Postal |
| Human escalation | Requests approval | ✅ Presents choices |
| System monitoring | ✅ Radar | Displays status |

### Why This Separation?

1. **Single Responsibility** - Control Tower manages resources; Mayor manages presentation
2. **Testability** - Can test Control Tower logic without UI
3. **Multiple Interfaces** - Same Control Tower, different Mayors (Slack, CLI, Web)
4. **Security Boundary** - Mayor can be containerized/isolated
5. **Evolution** - Can upgrade interface without changing strategy

---

## Consequences

### Positive

- Clear mental model: "Control Tower commands, Mayor communicates"
- Can run headless (Control Tower only) for automation
- Multiple Mayors can share one Control Tower
- Interface experiments don't risk core logic

### Negative

- Additional communication overhead
- More complex initial setup
- Risk of confusion about which component owns what

### Mitigations

- Well-documented API between components
- Clear naming conventions (`controltower.*` vs `mayor.*`)
- Integration tests verify contract

---

## Implementation

```python
# Control Tower - strategic decisions
from controltower import get_governor, get_registry

governor = get_governor()
approved, msg = governor.request_spawn("factory", 0.10)

registry = get_registry()
conflicts = registry.check_conflicts(["auth"])
```

```python
# Mayor - interface layer
from flask import Flask, render_template
from paradise import ParadiseCity

app = Flask(__name__)
city = ParadiseCity()

@app.route('/')
def dashboard():
    # Display Control Tower state
    status = city.controltower.status()
    return render_template('dashboard.html', status=status)
```

---

## References

- [BUILDINGS.md](../BUILDINGS.md) - Building responsibilities
- `CLAUDE.md` - Architecture overview
