# Paradise City

**Multi-agent collaborative infrastructure for autonomous AI development.**

Fifteen "buildings" work together: task orchestration (Factory), cross-building messaging (Postal), strategic control (Control Tower), agent training (Academy), model routing (Port), research (Library), experiments (Lab), knowledge management (Memory), docs & maps (Museum), beautiful diagrams (Art Studio), credentials (Locksmith), health monitoring (Street Sweeper), R&D, and shared services (Infrastructure). The system can issue directives, execute work, run tests, and route fixes through Repair Shop when needed.

---

## Status

- **Branch:** `refactor/port-ollama-only` - Unified sprint implementation complete
- **Repo:** Clone-and-run. Use `python <building>/<module>.py` from project root. Optional: `pip install -e ".[dev]"` for tests.
- **Development:** Alpha. Local-first architecture with Ollama as primary provider.

---

## Quick Start

```bash
git clone https://github.com/idirectships/paradise-city.git
cd paradise-city
python -m venv .venv && source .venv/bin/activate   # or .venv\Scripts\activate on Windows
pip install -e ".[dev]"
pytest lab/tests infrastructure/tests repairshop/tests controltower/tests \
  port/tests/test_router_integration.py port/tests/test_antigrav_adapter.py \
  museum/tests library/tests -q
cd locksmith && cargo test --lib && cd ..
```

---

## Buildings

| Building | Purpose | Key entry points |
|----------|---------|------------------|
| **Factory** | Task orchestration, ticket lifecycle | `factory/daemon.py`, `factory/orchestrator.py` |
| **Postal** | Cross-building message routing | `postal/postal.py`, `postal/routes.py` |
| **Control Tower** | Directives, planning, routing, escalation, feedback, trust | `controltower/directives.py`, `controltower/feedback.py`, `controltower/trust.py` |
| **Infrastructure** | Dispatch board, briefings, learning loop, standards | `infrastructure/dispatch.py`, `infrastructure/learning.py` |
| **Test Track** | Test execution | `testtrack/testtrack.py` |
| **Repair Shop** | Debug workflows, diagnostics | `repairshop/repairshop.py` |
| **Academy** | 80 reasoning modes, tier routing, swarm engine | `academy/tier_routing.py`, `academy/swarm_engine.py`, `academy/assembly.py` |
| **Port** | Multi-model routing (Ollama, Gemini, Claude, Antigrav, Kiro) | `port/router.py` |
| **Library** | Research (question → research → notes → synthesis) | `library/library.py` |
| **Lab** | Experiments, improvement discovery | `lab/lab.py`, `lab/discovery.py` |
| **Museum** | Maps, cartographers, guide | `museum/guide.py`, `museum/cartographers/` |
| **Art Studio** | Beautiful diagrams (Mermaid, ASCII) | `python -m artstudio` |
| **Memory** | Cognee-powered knowledge management | `memory/memory.py`, `memory/cli.py` |
| **Street Sweeper** | Health monitoring, system checks | `streetsweeper/sweeper.py`, `streetsweeper/checks/` |
| **R&D** | Unified research building | `rnd/researcher.py` |
| **Locksmith** | Credential vault (Rust) | `locksmith/` → `cargo build`, `cargo test` |

---

## Commands (run from repo root)

```bash
# Control Tower
python controltower/directives.py issue "add feature X"
python controltower/directives.py active
python controltower/directives.py status --directive DIR-XXX
python controltower/directives.py complete DIR-XXX
python controltower/projects.py scan
python controltower/projects.py list
python controltower/projects.py status

# Factory
python factory/daemon.py --test-mode
python factory/daemon.py

# Infrastructure
python infrastructure/dispatch.py status --verbose
python infrastructure/learning.py patterns
python infrastructure/learning.py recommendations

# Feedback & Trust (Control Tower)
python controltower/feedback.py stats
python controltower/feedback.py rates
python controltower/trust.py status
python controltower/trust.py get <entity-id>

# Tier Routing (Academy)
python academy/tier_routing.py factory --task "quick analysis"

# Lab
python lab/lab.py discover --project <name>
python lab/lab.py summary

# Port (model routing)
python port/router.py route --task "analyze code" --sensitivity internal
python port/router.py execute --task "what is python"
python port/router.py status

# Museum
python museum/guide.py city-map
python museum/guide.py city-map --format mermaid  # Art Studio Mermaid
python museum/guide.py locate "orchestrator"

# Library
python library/library.py question "best practices for X"
python library/library.py research -p PROJ-001
python library/library.py synthesize -p PROJ-001

# Art Studio (diagrams)
python -m artstudio city-map --format mermaid
python -m artstudio self-improvement --format ascii
python -m artstudio city-map --format mermaid --fence -o docs/city-map.md
```

---

## Self-Improvement Flow

```mermaid
flowchart LR
    subgraph FLOW["Self-Improvement Flow"]
        A["📋 Issue Directive"] --> B["📐 Plan & Route"]
        B --> C["🍳 Factory Execute"]
        C --> D["🧪 Test Track Verify"]
        D -->|"pass"| E["✅ Complete"]
        D -->|"fail"| F["🔧 Repair Shop Fix"]
        F --> D
    end
```

---

## City Map (Art Studio)

```mermaid
flowchart TB
    subgraph STRATEGIC["🗼 Strategic"]
        CT["Control Tower"]
        AC["🎓 Academy"]
        INF["🏗️ Infrastructure"]
    end

    subgraph EXEC["🍳 Execution"]
        K["Factory"]
        TT["🧪 Test Track"]
        RS["🔧 Repair Shop"]
    end

    subgraph COMMS["📮 Comms & Knowledge"]
        PO["Postal"]
        PT["⚓ Port"]
        LIB["📚 Library"]
        LAB["🔬 Lab"]
        MU["🏛️ Museum"]
    end

    CT --> K
    K --> TT
    TT -->|"pass"| DONE["✅ Complete"]
    TT -->|"fail"| RS
    RS --> TT
    K <-.-> PO
    AC --> PT
```

Generated via **Art Studio**: `python -m artstudio city-map --format mermaid`.

---

## Port (Model Routing)

Routes requests by task, sensitivity, and cost. Supports Ollama (local), Gemini, Claude, Antigrav, Kiro. Sensitivity: `PUBLIC` (any) → `INTERNAL` (prefer local) → `CONFIDENTIAL` (local only) → `RESTRICTED` (local + audit).

---

## Academy

80 reasoning modes in 8 clusters: **ANALYTICAL**, **CREATIVE**, **STRATEGIC**, **TACTICAL**, **COLLABORATIVE**, **REFLECTIVE**, **DIAGNOSTIC**, **SYNTHESIS**. Catalog: `academy/catalog/modes.json`. Preambles: `academy/preambles/` (01–80).

### Tier-Based Model Routing

| Tier | Purpose | Primary Model | Fallback |
|------|---------|---------------|----------|
| **fast** | Quick tasks | Ollama (FREE) | Gemini Flash |
| **balanced** | Standard work | Ollama/Claude Sonnet | Gemini Pro |
| **powerful** | Complex/Human-facing | Claude Sonnet/Opus | Gemini Pro |
| **embedding** | Vector embeddings | Ollama nomic | OpenAI |

### Swarm Engine

Multi-agent orchestration with cross-provider synthesis. Profiles: AUDIT, IDEATION, DECISION, POSTMORTEM, STRATEGY, RISK.

---

## Trust Ladder (Factory Protocol)

| Level | Review Scope | Trigger |
|-------|--------------|---------|
| **L0** | Review everything | New agents |
| **L1** | Review P1+ priority | >95% success, 10+ tasks |
| **L2** | Review P0 only | Consistent performance |
| **L3** | Exceptions only | Highly trusted |

Auto-upgrade after 10+ tasks at 95%+ success. Auto-downgrade on 3 consecutive failures or <80% success.

---

## Project Layout

```
paradise-city/
├── factory/          # Orchestration, daemon, stations
├── postal/           # Messaging, routes
├── controltower/     # Directives, feedback, trust, planner, router
├── infrastructure/   # Dispatch, briefing, learning, standards
├── testtrack/        # Test execution
├── repairshop/       # Diagnostics, fixes
├── academy/          # Modes, tier routing, swarm engine, assembly
├── port/             # Router, embassies (Ollama, Gemini, Claude, …)
├── library/          # Research workflow
├── lab/              # Discovery, experiments
├── museum/           # Guide, cartographers, curator
├── artstudio/        # Beautiful diagrams (Mermaid, ASCII)
├── memory/           # Cognee-powered knowledge management
├── streetsweeper/    # Health monitoring, system checks
├── rnd/              # Unified research building
├── locksmith/        # Credentials (Rust)
├── INTEGRATION_GUIDE.md
├── CLAUDE.md
└── README.md
```

---

## Integration & Standards

- **[INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md)** — How buildings interact, data flows, handoffs.
- **`infrastructure/standards/`** — `code.md`, `docs.md`, `comms.md`.
- **`<building>/PROTOCOL.md`** — Per-building capabilities, integration points, status.
- **Art Studio** — `python -m artstudio <diagram> --format mermaid|ascii` for city-map, self-improvement, port-routing, building-connections.

---

## Testing

```bash
pytest lab/tests infrastructure/tests repairshop/tests controltower/tests \
  port/tests/test_router_integration.py port/tests/test_antigrav_adapter.py \
  museum/tests library/tests artstudio/tests -v
cd locksmith && cargo test --lib
```

Omit Claude/Gemini/Kiro adapter tests if optional deps are not installed.

---

## Data Paths

| Data | Location |
|------|----------|
| Directives | `~/.autonomous/paradise-city/controltower/directives/` |
| Decisions | `~/.autonomous/paradise-city/controltower/decisions/` |
| Projects DB | `~/.autonomous/paradise-city/controltower/projects.db` |
| Factory tickets | `~/.autonomous/factory/tickets/` |
| Factory plates | `~/.autonomous/factory/plates/` |
| Feedback DB | `~/.autonomous/paradise-city/controltower/feedback.db` |
| Trust DB | `~/.autonomous/paradise-city/controltower/trust.db` |
| Outcomes (learning) | `~/.autonomous/paradise-city/infrastructure/outcomes.db` |
| Memory (Cognee) | `~/.autonomous/paradise-city/memory/` |
| Locksmith vault | `~/.keysmith/` |

---

## Requirements

- **Python** 3.10+
- **Rust** (for Locksmith)
- **Ollama** (optional, for local model routing)

---

## License

MIT
