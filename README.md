# Paradise City

**Multi-agent collaborative infrastructure for autonomous AI development.**

Thirteen “buildings” (modules) work together: task orchestration (Kitchen), cross-building messaging (Postal), strategic control (Control Tower), model routing (Port), research (Library), experiments (Lab), docs & maps (Museum), beautiful diagrams (Art Studio), credentials (Locksmith), and shared services (Infrastructure). The system can issue directives, execute work, run tests, and route fixes through Repair Shop when needed.

---

## Status

- **GitHub:** Not updated. Current branch `refactor/port-ollama-only` has many uncommitted changes; Paradise City completion (Waves 0–4) has not been pushed. To update: commit, then `git push origin refactor/port-ollama-only` (or merge to `main` and push).
- **Repo:** Clone-and-run. Use `python <building>/<module>.py` from project root. Optional: `pip install -e ".[dev]"` for tests.
- **Development:** Alpha. Some optional deps (Claude/Gemini adapters) and legacy `paradise` CLI entry points in `pyproject.toml` are not fully wired; use the `python` commands above.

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
| **Kitchen** | Task orchestration, ticket lifecycle | `kitchen/daemon.py`, `kitchen/orchestrator.py` |
| **Postal** | Cross-building message routing | `postal/postal.py`, `postal/routes.py` |
| **Control Tower** | Directives, planning, routing, escalation | `controltower/directives.py`, `controltower/planner.py`, `controltower/router.py`, `controltower/projects.py` |
| **Infrastructure** | Dispatch board, briefings, learning loop, standards | `infrastructure/dispatch.py`, `infrastructure/learning.py` |
| **Test Track** | Test execution | `testtrack/testtrack.py` |
| **Repair Shop** | Debug workflows, diagnostics | `repairshop/repairshop.py` |
| **Academy** | 80 reasoning modes, preambles, agent assembly | `academy/catalog/modes.json`, `academy/preambles/`, `academy/assembly.py` |
| **Port** | Multi-model routing (Ollama, Gemini, Claude, Antigrav, Kiro) | `port/router.py` |
| **Library** | Research (question → research → notes → synthesis) | `library/library.py` |
| **Lab** | Experiments, improvement discovery | `lab/lab.py`, `lab/discovery.py` |
| **Museum** | Maps, cartographers, guide | `museum/guide.py`, `museum/cartographers/` |
| **Art Studio** | Beautiful diagrams (Mermaid, ASCII) | `python -m artstudio` |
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

# Kitchen
python kitchen/daemon.py --test-mode
python kitchen/daemon.py

# Infrastructure
python infrastructure/dispatch.py status --verbose
python infrastructure/learning.py patterns
python infrastructure/learning.py recommendations
python infrastructure/learning.py list --building kitchen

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
        B --> C["🍳 Kitchen Execute"]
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
        K["Kitchen"]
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

---

## Project Layout

```
paradise-city/
├── kitchen/          # Orchestration, daemon, stations
├── postal/           # Messaging, routes
├── controltower/     # Directives, planner, router, projects
├── infrastructure/   # Dispatch, briefing, learning, standards
├── testtrack/        # Test execution
├── repairshop/       # Diagnostics, fixes
├── academy/          # Modes, preambles, assembly
├── port/             # Router, embassies (Ollama, Gemini, Claude, …)
├── library/          # Research workflow
├── lab/              # Discovery, experiments
├── museum/           # Guide, cartographers, curator
├── artstudio/        # Beautiful diagrams (Mermaid, ASCII)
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
| Kitchen tickets | `~/.autonomous/kitchen/tickets/` |
| Outcomes (learning) | `~/.autonomous/paradise-city/infrastructure/outcomes.db` |
| Locksmith vault | `~/.keysmith/` |

---

## Requirements

- **Python** 3.10+
- **Rust** (for Locksmith)
- **Ollama** (optional, for local model routing)

---

## License

MIT
