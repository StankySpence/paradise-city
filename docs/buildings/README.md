# 🏙️ Paradise City Building Documentation

Complete documentation for Paradise City's 9 core buildings.

---

## Overview

Paradise City is organized into **5 Annexes**, each containing related buildings:

```
┌─────────────────────────────────────────────────────────────────┐
│                     PARADISE CITY                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  COMMAND ANNEX (Strategy & Direction)                   │   │
│  │  └── 🗼 Control Tower - Planning, coordination, governance│  │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  FACTORY ANNEX (Generation)                             │   │
│  │  ├── 🏭 Factory - Task execution, builds               │   │
│  │  ├── 📚 Library - Research, documentation              │   │
│  │  └── 🔬 R&D - Experiments, discovery                   │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  QA ANNEX (Iteration & Refinement)                      │   │
│  │  ├── 🏎️ Test Track - Testing, validation               │   │
│  │  └── 🔧 Repair Shop - Debugging, fixes                 │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  PORT ANNEX (AI Interface)                              │   │
│  │  ├── ⚓ Port - LLM API, model routing                   │   │
│  │  ├── 🛂 Immigration - Agent spawning, swarms            │   │
│  │  └── 🛃 Customs - Tier routing                         │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  COMMONS ANNEX (Shared Services)                        │   │
│  │  ├── 📢 Notifications - Alerts, messaging              │   │
│  │  ├── 🏛️ Museum - Maps, visualizations                  │   │
│  │  ├── 🧠 Memory - Knowledge storage                     │   │
│  │  ├── 🔒 Locksmith - Secrets management                 │   │
│  │  └── 📮 Postal - Human-facing messaging                │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## Building Documentation

### Core Buildings (9)

| Building | Description | Doc |
|----------|-------------|-----|
| 🏭 [Factory](./factory.md) | Task orchestration, ticket lifecycle, builds | [Read](./factory.md) |
| 📚 [Library](./library.md) | Research, documentation, knowledge synthesis | [Read](./library.md) |
| 🏛️ [Museum](./museum.md) | Cartographers, maps, visualizations | [Read](./museum.md) |
| 🏎️ [Test Track](./testtrack.md) | Testing, validation, quality assurance | [Read](./testtrack.md) |
| 🔧 [Repair Shop](./repairshop.md) | Debugging, diagnostics, fixes | [Read](./repairshop.md) |
| 🛂 [Immigration](./immigration.md) | Agent spawning, swarms, staffing | [Read](./immigration.md) |
| 🗼 [Control Tower](./controltower.md) | Planning, coordination, governance | [Read](./controltower.md) |
| ⚓ [Port](./port.md) | External APIs, LLM routing | [Read](./port.md) |
| 📢 [Notifications](./notifications.md) | Alerts, Telegram, messaging | [Read](./notifications.md) |

### Additional Resources

| Document | Description |
|----------|-------------|
| [Building Interactions](./interactions.md) | How buildings communicate, data flows, events | [Read](./interactions.md) |
| [Quick Reference](./quick-reference.md) | One-page cheat sheet | [Read](./quick-reference.md) |

---

## Quick Start

### 1. Understanding the Flow

```
Control Tower (Plan) → Factory (Build) → Test Track (Validate)
                              │
                              └─(if fail)→ Repair Shop (Fix)
```

### 2. Common Operations

```bash
# Issue a directive
python controltower/directives.py issue "Implement feature X"

# Check factory status
python factory/orchestrator.py status

# Run tests
python -m testtrack.core run tests/

# Run a swarm
python -m immigration.swarm_engine run audit

# Check system health
python -m streetsweeper sweep quick
```

### 3. Key Data Locations

```
~/.autonomous/
├── factory/              # Tickets, workers
├── paradise-city/        # Directives, plans, state
└── memory/              # Knowledge base

~/.paradise-city/
├── notifications/       # Alert history
└── library/            # Research cache
```

---

## Building Relationships

### Data Flow Diagram

```
                    ┌───────────────┐
                    │ Control Tower │
                    └───────┬───────┘
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
        ▼                   ▼                   ▼
  ┌──────────┐      ┌──────────────┐    ┌──────────┐
  │  Factory │──────│ Immigration  │    │ Library  │
  └────┬─────┘      │  (Agents)    │    └────┬─────┘
       │            └──────────────┘         │
       │                   │                  │
       ▼                   │                  ▼
  ┌──────────┐            │           ┌──────────┐
  │Test Track│            │           │   Port   │
  └────┬─────┘            │           │ (LLM API)│
       │                  │           └──────────┘
       ▼                  │
  ┌──────────┐            │
  │RepairShop│            │
  └──────────┘            │
                          │
  ┌───────────────────────┴───────────────────────┐
  │              Commons Buildings                │
  │  Museum, Memory, Notifications, Postal       │
  └───────────────────────────────────────────────┘
```

---

## Documentation Structure

Each building document includes:

1. **Overview** - Purpose, metaphor, status
2. **Purpose & Responsibilities** - Core functions
3. **API / Interface** - Python API, CLI, configuration
4. **Integration Points** - What it sends/receives from other buildings
5. **Example Usage** - Common patterns and code examples
6. **Configuration** - Files, environment variables, settings
7. **Metrics & Observability** - Key metrics and health checks
8. **Anti-Patterns** - Common mistakes to avoid
9. **Decision Trees** - Flow charts for common decisions
10. **Recovery Playbooks** - How to handle failures

---

## Key Concepts

### Ticket Lifecycle (Factory)
```
PENDING → ROUTED → ACTIVE → (COMPLETE | BLOCKED | FAILED | ABORTED)
```

### Trust Ladder
| Level | Review Required |
|-------|-----------------|
| L0 | Everything |
| L1 | P1+ priority |
| L2 | P0 only |
| L3 | Exceptions only |

### Port Tiers
| Tier | Model | Cost |
|------|-------|------|
| fast | llama3.2:3b | Free |
| balanced | llama3.1:8b | Free |
| powerful | nemotron-3-nano | Free |

### Test Pyramid
```
         ╱╲
        ╱  ╲        E2E (10%)
       ╱────╲
      ╱      ╲      Integration (20%)
     ╱────────╲
    ╱          ╲    Unit (70%)
   ╱────────────╲
```

---

## Contributing

To update building documentation:

1. Edit the relevant `docs/buildings/{building}.md` file
2. Update the interaction diagrams in `interactions.md` if communication patterns change
3. Update `quick-reference.md` with new commands or metrics
4. Test all code examples

---

## See Also

- [CLAUDE.md](../../CLAUDE.md) - Project overview and commands
- [ARCHITECTURE_PLAN.md](../../ARCHITECTURE_PLAN.md) - Master architecture document
- [SECURITY.md](../../SECURITY.md) - Security architecture
- [INTEGRATION_GUIDE.md](../../INTEGRATION_GUIDE.md) - Integration patterns

---

*This documentation is the definitive guide for understanding Paradise City's building architecture.*

*Version: 2026-02-16*
