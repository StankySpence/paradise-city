# Paradise City Architecture Overview

**Version:** 1.0.0  
**Last Updated:** 2026-02-16  
**Status:** Active / Production  

---

## Executive Summary

Paradise City is a multi-agent collaborative infrastructure framework that organizes AI agents into a city metaphor. Buildings represent functional units, annexes organize related buildings, and a sophisticated communication layer (the Grid and Postal Service) enables coordination.

The architecture prioritizes:
- **Autonomous operation** with human oversight
- **Defense-in-depth security**
- **Cost-aware resource allocation**
- **Observable and maintainable systems**

---

## System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           PARADISE CITY v4                                      │
│                     Multi-Agent Collaborative Infrastructure                    │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │                         MAYOR INTERFACE LAYER                           │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐   │   │
│  │  │  Dashboard  │  │  Slack Bots │  │   Web API   │  │   CLI Tools │   │   │
│  │  │  (Flask)    │  │  (per bldg) │  │  (REST)     │  │  (argparse) │   │   │
│  │  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘   │   │
│  │         └─────────────────┴─────────────────┴─────────────────┘        │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
│                                    │                                            │
│                                    ▼                                            │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │                      PARADISE CITY FACADE (paradise.py)                 │   │
│  │              Unified entry point: ParadiseCity class                    │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
│                                    │                                            │
│                                    ▼                                            │
│  ╔═════════════════════════════════════════════════════════════════════════╗   │
│  ║                        THE 5 ANNEXES                                     ║   │
│  ╠═════════════════════════════════════════════════════════════════════════╣   │
│  ║                                                                          ║   │
│  ║  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐          ║   │
│  ║  │  COMMAND ANNEX  │  │   PORT ANNEX    │  │  FACTORY ANNEX  │          ║   │
│  ║  │   (Strategy)    │  │  (AI Interface) │  │  (Generation)   │          ║   │
│  ║  ├─────────────────┤  ├─────────────────┤  ├─────────────────┤          ║   │
│  ║  │ Control Tower   │  │ Port            │  │ Factory         │          ║   │
│  ║  │ ├─ Governor     │  │ ├─ Client       │  │ ├─ Orchestrator │          ║   │
│  ║  │ ├─ WorkRegistry │  │ └─ Transport    │  │ ├─ Daemon       │          ║   │
│  ║  │ ├─ Radar        │  │ Customs         │  │ ├─ Supervisor   │          ║   │
│  ║  │ ├─ TimeKeeper   │  │ ├─ TierRouter   │  │ └─ Lifecycle    │          ║   │
│  ║  │ └─ TrustManager │  │ └─ Validation   │  │ R&D             │          ║   │
│  ║  │                 │  │ Immigration     │  │ ├─ Library      │          ║   │
│  ║  │                 │  │ ├─ Assembly     │  │ └─ Discovery    │          ║   │
│  ║  │                 │  │ ├─ Charters     │  │                 │          ║   │
│  ║  │                 │  │ └─ SwarmEngine  │  │                 │          ║   │
│  ║  │                 │  │ Embassy         │  │                 │          ║   │
│  ║  │                 │  │ └─ Adapters     │  │                 │          ║   │
│  ║  └─────────────────┘  └─────────────────┘  └─────────────────┘          ║   │
│  ║                                                                          ║   │
│  ║  ┌─────────────────┐  ┌─────────────────────────────────────────────┐   ║   │
│  ║  │    QA ANNEX     │  │              COMMONS ANNEX                  │   ║   │
│  ║  │  (Iteration)    │  │           (Shared Services)                 │   ║   │
│  ║  ├─────────────────┤  ├─────────────────────────────────────────────┤   ║   │
│  ║  │ Test Track      │  │ Memory (Cognee)  │  Museum (Docs)           │   ║   │
│  ║  │ ├─ Validators   │  │ Postal (I/O)     │  Locksmith (Secrets)     │   ║   │
│  ║  │ └─ Runners      │  │ Infrastructure   │  Street Sweeper          │   ║   │
│  ║  │ Repair Shop     │  │ └─ Dispatch      │  Notifications           │   ║   │
│  ║  │ └─ Debuggers    │  │                  │                          │   ║   │
│  ║  └─────────────────┘  └─────────────────────────────────────────────┘   ║   │
│  ║                                                                          ║   │
│  ╚═════════════════════════════════════════════════════════════════════════╝   │
│                                    │                                            │
│                                    ▼                                            │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │                         COMMUNICATION LAYER                              │   │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐          │   │
│  │  │      GRID       │  │     POSTAL      │  │   JAIL/DOCKER   │          │   │
│  │  │  (Machine-M2M)  │  │ (Human-facing)  │  │  (Isolation)    │          │   │
│  │  │  Synchronous    │  │  Asynchronous   │  │  Containment    │          │   │
│  │  │  Fast pub/sub   │  │  Slack/email    │  │  Untrusted code │          │   │
│  │  └─────────────────┘  └─────────────────┘  └─────────────────┘          │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
│                                    │                                            │
│                                    ▼                                            │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │                      EXTERNAL INTEGRATIONS                              │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐      │   │
│  │  │Anthropic │ │  Ollama  │ │  GitHub  │ │  Slack   │ │  Notion  │      │   │
│  │  │(Claude)  │ │ (Local)  │ │   API    │ │   API    │ │   API    │      │   │
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └──────────┘      │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐                    │   │
│  │  │  Google  │ │ Cerebras │ │Telegram  │ │  Gmail   │                    │   │
│  │  │ (Gemini) │ │ (Llama)  │ │   Bot    │ │  (IMAP)  │                    │   │
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘                    │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## Component Relationships

### Core Relationships

```
┌─────────────────────────────────────────────────────────────────┐
│                    RELATIONSHIP MAP                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  CONTROL TOWER (Central Command)                                │
│  │                                                              │
│  ├─► GOVERNOR ───────► All buildings (budget approval)         │
│  ├─► WORK REGISTRY ──► All buildings (conflict detection)      │
│  ├─► RADAR ──────────► All buildings (stuck work detection)    │
│  ├─► TRUST MANAGER ──► All buildings (agent trust levels)      │
│  └─► DIRECTIVES ─────► Factory (work assignment)               │
│                                                                 │
│  FACTORY (Work Execution)                                       │
│  │                                                              │
│  ├─► Request spawn ──► Immigration ──► Governor approval       │
│  ├─► Complete work ──► Test Track (verification)               │
│  ├─► Fail work ──────► Repair Shop (debugging)                 │
│  ├─► Learnings ──────► Memory (persistence)                    │
│  └─► Human output ───► Postal (notifications)                  │
│                                                                 │
│  PORT (AI Interface)                                            │
│  │                                                              │
│  ├─► Customs ────────► Embassy (model routing)                 │
│  └─► All LLM calls ──► Governor (cost tracking)                │
│                                                                 │
│  IMMIGRATION (Agent Lifecycle)                                  │
│  │                                                              │
│  ├─► Spawning ───────► Charter loading                         │
│  ├─► Assembly ───────► Academy (skills catalog)                │
│  └─► Swarm mode ─────► Multiple parallel agents                │
│                                                                 │
│  MEMORY (Knowledge Persistence)                                 │
│  │                                                              │
│  ├─► FSRS-6 spaced repetition for decay                        │
│  ├─► Prospective memory (future intentions)                    │
│  ├─► Pattern recognition ──► R&D (discovery)                   │
│  └─► Cognee integration (knowledge graph)                      │
│                                                                 │
│  STREET SWEEPER (Health Monitoring)                             │
│  │                                                              │
│  ├─► All buildings (health checks)                             │
│  ├─► Postal (alerts)                                           │
│  └─► Control Tower (escalation)                                │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## Data Flow Between Buildings

### 1. Task Execution Flow (The Main Loop)

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   HUMAN     │────►│   MAYOR     │────►│   CONTROL   │────►│   FACTORY   │
│  (Request)  │     │  (Review)   │     │   TOWER     │     │ (Execute)   │
└─────────────┘     └─────────────┘     └─────────────┘     └──────┬──────┘
                                                                   │
                    ┌──────────────────────────────────────────────┘
                    │
                    ▼
           ┌─────────────────┐
           │  Decision Point │
           └────────┬────────┘
                    │
        ┌───────────┼───────────┐
        ▼           ▼           ▼
   ┌─────────┐ ┌─────────┐ ┌─────────┐
   │  PASS   │ │  FAIL   │ │ HUMAN   │
   │(Complete)│ │(Repair) │ │(Review) │
   └────┬────┘ └────┬────┘ └────┬────┘
        │           │           │
        ▼           ▼           ▼
   ┌─────────┐ ┌─────────┐ ┌─────────┐
   │  TEST   │ │ REPAIR  │ │  POSTAL │
   │  TRACK  │ │  SHOP   │ │ (Queue) │
   └─────────┘ └────┬────┘ └─────────┘
                    │
                    └────────────────┐
                                     ▼
                              ┌─────────────┐
                              │   FACTORY   │
                              │  (Re-gen)   │
                              └─────────────┘
```

### 2. Budget Tracking Flow (Synchronous)

```
┌──────────────────────────────────────────────────────────────────────┐
│                     GOVERNOR INTEGRATION FLOW                        │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   Building (Factory/Library/etc)                                     │
│        │                                                             │
│        ▼                                                             │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  BEFORE WORK (Synchronous)                                   │   │
│   │  1. work_registry.check_conflicts(["topic1", "topic2"])     │   │
│   │  2. governor.request_spawn(building, cost, agent_type)      │   │
│   │  3. work_registry.register_work(building, work_id, topics)  │   │
│   └─────────────────────────────────────────────────────────────┘   │
│        │                                                             │
│        ▼                                                             │
│   [Execute LLM call / Do work]                                       │
│        │                                                             │
│        ▼                                                             │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  AFTER WORK (Synchronous)                                    │   │
│   │  1. governor.record_spend(building, actual_cost, notes)     │   │
│   │  2. work_registry.complete_work(work_id)                    │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

### 3. Knowledge Flow

```
┌──────────────────────────────────────────────────────────────────────┐
│                      KNOWLEDGE FLOW                                  │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐                         │
│  │  TASK    │──►│ COMPLETE │──►│ FEEDBACK │                         │
│  │  DONE    │   │  WORK    │   │  CAPTURE │                         │
│  └──────────┘   └────┬─────┘   └────┬─────┘                         │
│                      │              │                                │
│                      ▼              ▼                                │
│               ┌─────────────────────┐                                │
│               │     PATTERNS        │                                │
│               │  (Success/Failure)  │                                │
│               └──────────┬──────────┘                                │
│                          │                                           │
│              ┌───────────┼───────────┐                               │
│              ▼           ▼           ▼                               │
│        ┌─────────┐ ┌─────────┐ ┌─────────┐                          │
│        │  R&D    │ │  TRUST  │ │  MEMORY │                          │
│        │(Discover│ │ (Update │ │ (Store  │                          │
│        │  improv)│ │  level) │ │  fact)  │                          │
│        └─────────┘ └─────────┘ └─────────┘                          │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

---

## External Integrations

### LLM Providers (via Embassy Adapters)

| Provider | Adapter | Use Case | Cost Model |
|----------|---------|----------|------------|
| **Anthropic** | `anthropic/adapter.py` | Primary cloud LLM (Claude) | Governor-tracked |
| **Ollama** | `ollama/adapter.py` | Local inference (FREE) | Free |
| **Google** | `gemini/adapter.py` | Alternative cloud option | TBD |
| **Cerebras** | `cerebras/adapter.py` | Fast inference | TBD |
| **OpenAI** | Planned | GPT models | TBD |

### Communication Channels

| Channel | Building | Purpose |
|---------|----------|---------|
| **Slack** | Postal | Building-specific bots, approvals |
| **Telegram** | Mayor | Direct messaging, notifications |
| **Email (IMAP)** | Postal | Inbound email processing |
| **GitHub** | Factory | PR creation, issue management |
| **Notion** | Various | Documentation, knowledge base |

### Infrastructure

| Service | Integration | Purpose |
|---------|-------------|---------|
| **Cognee** | Memory | Knowledge graph, semantic search |
| **SQLite** | All buildings | Local persistence |
| **PostgreSQL** | Straincellar | Structured data (planned) |
| **Docker** | Jail | Container isolation |

---

## Trust Boundaries

```
┌──────────────────────────────────────────────────────────────────────┐
│                        TRUST BOUNDARIES                              │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  BOUNDARY 1: HOST SYSTEM                                      │   │
│  │  - macOS with user permissions                                │   │
│  │  - SSH keys in ~/.ssh/                                        │   │
│  │  - API keys in Locksmith vault                                │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                              │                                       │
│                              ▼                                       │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  BOUNDARY 2: PARADISE CITY PROCESS                            │   │
│  │  - Python runtime with PYTHONPATH isolation                   │   │
│  │  - Governor budget enforcement                                │   │
│  │  - Charter-based agent scoping                                │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                              │                                       │
│                              ▼                                       │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  BOUNDARY 3: CONTAINER ISOLATION (Jail)                       │   │
│  │  - Docker containers for untrusted code                       │   │
│  │  - Network-restricted environments                            │   │
│  │  - OpenClaw Mayor runs here                                   │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

---

## File Organization

### Runtime Data

```
~/.autonomous/
├── paradise-city/
│   ├── controltower/
│   │   ├── projects.db       # Project registry
│   │   ├── feedback.db       # Outcome feedback
│   │   ├── trust.db          # Agent trust levels
│   │   ├── directives.db     # Directive history
│   │   ├── metrics.db        # Performance metrics
│   │   ├── decisions/        # Decision records
│   │   ├── directives/       # Directive files
│   │   ├── plans/            # Execution plans
│   │   └── grid/             # Grid event logs
│   ├── postal/
│   │   ├── inbox/            # Received messages
│   │   ├── outbox/           # Pending sends
│   │   └── tracking/         # Status records
│   ├── repairshop/           # Repair cases
│   ├── memory/               # Memory v2 storage
│   └── archive/              # Archived stale state
├── factory/
│   ├── tickets/              # Ticket files
│   └── health/               # Worker heartbeat files
└── .secrets/                 # API keys (Locksmith vault)
```

---

## Key Metrics

| Metric | Target | Current |
|--------|--------|---------|
| Buildings | 15+ | 15 |
| Health Checks | 40+ | 40+ |
| Average Response Time | <5s | ~2s |
| Daily Budget | $5-10 | Variable |
| Test Coverage | 80%+ | In progress |

---

## Documentation Map

| Document | Purpose |
|----------|---------|
| `README.md` | Quick start guide |
| `CLAUDE.md` | Developer reference |
| `SECURITY.md` | Security architecture |
| `ARCHITECTURE_PLAN.md` | v3 migration plan |
| `INTEGRATION_GUIDE.md` | Building integration patterns |
| `docs/architecture/` | This documentation |
| `docs/buildings/` | Per-building documentation |
| `*/PROTOCOL.md` | Building-specific protocols |

---

## Next Steps

See the other architecture documents for detailed coverage:
- [BUILDINGS.md](./BUILDINGS.md) - Building deep dives
- [SECURITY.md](./SECURITY.md) - Security architecture
- [SCALING.md](./SCALING.md) - Scaling strategies
- [DEPLOYMENT.md](./DEPLOYMENT.md) - Deployment guide
- [adr/](./adr/) - Architecture Decision Records
