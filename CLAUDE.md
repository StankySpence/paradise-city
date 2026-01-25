# Paradise City - Multi-Agent Collaborative Infrastructure

**Sensitivity:** INTERNAL
**Purpose:** Self-improving multi-agent orchestration framework

---

## Architecture

14 buildings, each with a specific function:

| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Factory** | Task orchestration, ticket lifecycle | `orchestrator.py`, `daemon.py` |
| **Postal** | Cross-building message routing | `postal.py`, `routes.py` |
| **Infrastructure** | Agent briefings, dispatch board | `dispatch.py`, `briefing.py` |
| **Test Track** | Automated test execution | `testtrack.py` |
| **Repair Shop** | Debugging workflows | `repairshop.py` |
| **Academy** | Reasoning modes, agent assembly, tier routing, swarm engine | `assembly.py`, `tier_routing.py`, `swarm_engine.py` |
| **Control Tower** | Command center: decisions, directives, planning, routing, feedback, trust | `directives.py`, `planner.py`, `feedback.py`, `trust.py` |
| **Port** | Multi-model routing (Ollama/Gemini/Claude/Antigrav/Kiro) | `router.py`, `embassies/*/adapter.py` |
| **Library** | Research workflows | `library.py` |
| **Lab** | Experiments, improvement discovery | `lab.py`, `discovery.py` |
| **R&D** | Unified research + discovery pipeline | `rnd.py` |
| **Museum** | Documentation, maps, artifacts | `guide.py`, `curator.py` |
| **Memory** | Cognee-powered knowledge management | `memory.py`, `config.py` |
| **Street Sweeper** | Health monitoring, system checks | `sweeper.py`, `checks/*.py` |
| **Locksmith** | Credential vault (Rust) | `src/vault/` |

---

## Key Concepts

### Trust Ladder (Kitchen Protocol)
- **L0** = Review everything (new agents)
- **L1** = Review P1+ priority
- **L2** = Review P0 only
- **L3** = Exceptions only (trusted agents)
- **DB/DBN** = "Fix it yourself" - self-correct and learn
- **DBYC** = "I had to become the chef" - critical failure

### Model Tier Routing
| Tier | Purpose | Primary Model |
|------|---------|---------------|
| **fast** | Quick tasks | Ollama (FREE) |
| **balanced** | Standard work | Ollama/Claude Sonnet |
| **powerful** | Complex/Human-facing | Claude Sonnet/Opus |
| **embedding** | Vector embeddings | Ollama nomic |

### Self-Improvement Flow
```
Control Tower (directive + plan) → Factory (execute) → Test Track (verify) → Complete
                                      ↓ (if fails)
                                 Repair Shop (fix)
```

### Data Paths
- Decisions: `~/.autonomous/paradise-city/controltower/decisions/`
- Tickets: `~/.autonomous/factory/tickets/`
- Directives: `~/.autonomous/paradise-city/controltower/directives/`
- Projects DB: `~/.autonomous/paradise-city/controltower/projects.db`
- Feedback DB: `~/.autonomous/paradise-city/controltower/feedback.db`
- Trust DB: `~/.autonomous/paradise-city/controltower/trust.db`
- Research: `~/.autonomous/paradise-city/library/`
- Memory: `~/.autonomous/paradise-city/memory/`

---

## Commands

### Factory Daemon
```bash
python factory/daemon.py --test-mode  # 60s test run
python factory/daemon.py              # Production daemon
```

### Project Registry
```bash
python controltower/projects.py scan      # Discover projects in ~/DEV
python controltower/projects.py list      # Show all registered projects
python controltower/projects.py status    # Health summary
```

### Trust Management
```bash
python -m controltower.trust status       # Show trust levels
python -m controltower.trust get agent-1  # Get agent trust
```

### Feedback
```bash
python -m controltower.feedback stats     # Show feedback statistics
python -m controltower.feedback rates     # Show success rates
python -m controltower.feedback adjustments  # Routing recommendations
```

### Street Sweeper
```bash
python -m streetsweeper sweep quick       # Quick health check
python -m streetsweeper sweep standard    # Standard check
python -m streetsweeper sweep deep        # Deep analysis
```

### Swarm Engine
```bash
python -m academy.swarm_engine list       # List profiles
python -m academy.swarm_engine info audit # Show profile details
python -m academy.swarm_engine run audit  # Run swarm
```

### Port Router
```bash
python port/router.py route --task "analyze code" --sensitivity internal
python port/router.py execute --task "what is python"
python port/router.py status
```

---

## Testing

```bash
python integration_test.py     # Full integration test
python self_improve_test.py    # Self-improvement verification
pytest streetsweeper/tests/    # Street Sweeper tests
```

---

## Code Style

- Python 3.10+ with type hints
- Dataclasses for structured data
- SQLite for persistence
- CLI via argparse with subcommands
- Each building is self-contained with its own PROTOCOL.md

---

## Model Routing (Port)

| Sensitivity | Provider | Reason |
|-------------|----------|--------|
| PUBLIC | Any | Cost optimize |
| INTERNAL | Prefer Ollama | Privacy |
| CONFIDENTIAL | Ollama only | Local |
| RESTRICTED | Ollama + audit | Compliance |

---

**Last Updated:** 2026-01-24
