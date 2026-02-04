# Paradise City

**Multi-agent collaborative infrastructure for autonomous AI development.**

**5 Annexes, 15 Buildings** for autonomous AI orchestration: Command (Control Tower), Port (Port, Customs, Immigration, Embassy), Factory (Factory, R&D), QA (Test Track, Repair Shop), and Commons (Postal, Memory v2, Museum, Infrastructure, Locksmith, Street Sweeper). The system issues directives, executes work, runs tests, and routes fixes through Repair Shop when needed.

---

## Status

- **Version:** 3.0.0
- **Branch:** `main` - V3 Architecture complete
- **Repo:** Clone-and-run. Use `python <building>/<module>.py` from project root.
- **Development:** Alpha. Local-first architecture with MLX primary, Ollama fallback.

---

## Quick Start

```bash
git clone https://github.com/idirectships/paradise-city.git
cd paradise-city
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Run tests
pytest museum/tests streetsweeper/tests controltower/tests factory/tests -v

# For Locksmith (Rust)
cd locksmith && cargo test --lib && cd ..
```

---

## Architecture: 5 Annexes

### Command Annex (Strategy)
| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Control Tower** | Command center: decisions, directives, planning, Governor, Grid, Radar | `controltower/directives.py`, `controltower/feedback.py`, `controltower/trust.py` |

### Port Annex (LLM Interface)
| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Port** | LLM transport (MLX primary, Ollama fallback) | `port/client.py` |
| **Customs** | Tier routing, model selection, policy | `customs/routing.py` |
| **Immigration** | Agent assembly, swarm engine, charters | `immigration/assembly.py`, `immigration/swarm_engine.py` |
| **Embassy** | Provider adapters (MLX, Ollama, Claude, Gemini) | `embassy/base.py`, `embassy/*/adapter.py` |

### Factory Annex (Building)
| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Factory** | Task orchestration, ticket lifecycle | `factory/daemon.py`, `factory/orchestrator.py` |
| **R&D** | Unified research + discovery | `rnd/rnd.py`, `rnd/discovery.py` |

### QA Annex (Testing)
| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Test Track** | Automated test execution | `testtrack/core.py` |
| **Repair Shop** | Debug workflows, diagnostics | `repairshop/core.py` |

### Commons Annex (Shared Services)
| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Postal** | Cross-building message routing | `postal/postal.py`, `postal/routes.py` |
| **Memory** | FSRS-6 decay, hybrid retrieval, prospective memory | `memory/v2.py`, `memory/cli.py` |
| **Museum** | Maps, cartographers, guide | `museum/guide.py`, `museum/cartographers/` |
| **Infrastructure** | Dispatch board, briefings, learning loop | `infrastructure/dispatch.py`, `infrastructure/briefing.py` |
| **Locksmith** | Credential vault (Rust) | `locksmith/src/vault/` |
| **Street Sweeper** | Health monitoring, system checks | `streetsweeper/sweeper.py`, `streetsweeper/checks/` |

---

## Commands

### Control Tower
```bash
python controltower/directives.py issue "add feature X"
python controltower/directives.py active
python controltower/directives.py status --directive DIR-XXX
python controltower/projects.py scan
python controltower/projects.py list
```

### Factory
```bash
scripts/run-daemon.sh --test-mode    # 60s test run
scripts/run-daemon.sh start          # Production daemon
python factory/daemon.py --test-mode # Or run directly
```

### Infrastructure
```bash
python infrastructure/dispatch.py status --verbose
python infrastructure/learning.py patterns
python infrastructure/learning.py recommendations
```

### Feedback & Trust
```bash
python controltower/feedback.py stats
python controltower/feedback.py rates
python controltower/trust.py status
```

### Customs (Tier Routing)
```bash
python -m customs.routing route --task "analyze this" --tier fast
python -m customs.routing status
```

### Immigration (Swarm Engine)
```bash
python -m immigration.swarm_engine list
python -m immigration.swarm_engine info security_hardening
python -m immigration.swarm_engine run security_hardening
```

### Port (Model Routing)
```bash
python -m port.client route --task "analyze code" --sensitivity internal
python -m port.client execute --task "what is python"
python -m port.client status
```

### Museum
```bash
python museum/guide.py city-map
python museum/guide.py locate "orchestrator"
```

### Memory
```bash
python -m memory.cli add "learning content"
python -m memory.cli search "query"
python -m memory.cli due
```

### Street Sweeper
```bash
python -m streetsweeper sweep quick
python -m streetsweeper sweep standard
python -m streetsweeper sweep deep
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

## Tier-Based Model Routing

| Tier | Purpose | Primary Model | Fallback |
|------|---------|---------------|----------|
| **fast** | Quick tasks | MLX llama3.2-3b | Ollama |
| **balanced** | Standard work | MLX llama3.1-8b | Ollama |
| **powerful** | Complex/Human-facing | MLX nemotron-nano | Claude |
| **code** | Code generation | MLX codellama-7b | Ollama |

---

## Trust Ladder (Factory Protocol)

| Level | Review Scope | Trigger |
|-------|--------------|---------|
| **L0** | Review everything | New agents |
| **L1** | Review P1+ priority | >95% success, 10+ tasks |
| **L2** | Review P0 only | Consistent performance |
| **L3** | Exceptions only | Highly trusted |

Auto-upgrade after 10+ tasks at 95%+ success. Auto-downgrade on 3 consecutive failures.

---

## Project Layout

```
paradise-city/
├── controltower/     # Command center: directives, feedback, trust, planner
├── port/             # LLM transport layer
├── customs/          # Tier routing, policy
├── immigration/      # Agent assembly, swarm engine, charters
├── embassy/          # Provider adapters (MLX, Ollama, Claude, etc.)
├── factory/          # Task orchestration, daemon
├── rnd/              # Unified research building
├── testtrack/        # Test execution
├── repairshop/       # Debugging workflows
├── postal/           # Cross-building messaging
├── memory/           # FSRS-6 knowledge persistence
├── museum/           # Maps, documentation
├── infrastructure/   # Dispatch, briefings
├── locksmith/        # Credential vault (Rust)
├── streetsweeper/    # Health monitoring
├── core/             # Shared utilities, schemas
├── CLAUDE.md         # AI instructions
└── README.md
```

---

## Data Paths

| Data | Location |
|------|----------|
| Directives | `~/.autonomous/paradise-city/controltower/directives/` |
| Decisions | `~/.autonomous/paradise-city/controltower/decisions/` |
| Projects DB | `~/.autonomous/paradise-city/controltower/projects.db` |
| Factory tickets | `~/.autonomous/factory/tickets/` |
| Feedback DB | `~/.autonomous/paradise-city/controltower/feedback.db` |
| Trust DB | `~/.autonomous/paradise-city/controltower/trust.db` |
| Memory | `~/.autonomous/paradise-city/memory/` |
| Locksmith vault | `~/.keysmith/` |

---

## Integration & Standards

- **[INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md)** - How buildings interact
- **[SECURITY.md](SECURITY.md)** - Security architecture and guidelines
- **`<building>/PROTOCOL.md`** - Per-building capabilities
- **`infrastructure/standards/`** - Code, docs, communication standards

---

## Testing

```bash
# Run all tests
pytest museum/tests streetsweeper/tests controltower/tests factory/tests -v

# Locksmith (Rust)
cd locksmith && cargo test --lib

# Street Sweeper health check
python -m streetsweeper sweep quick
```

---

## Requirements

- **Python** 3.10+
- **Rust** (for Locksmith)
- **Ollama** (optional, for local model routing)

---

## License

MIT
