# Paradise City - Multi-Agent Collaborative Infrastructure

**Sensitivity:** INTERNAL
**Purpose:** Self-improving multi-agent orchestration framework

---

## Architecture (v3 - Annexes)

Paradise City is organized into **4 Annexes**, each containing related buildings:

### Command Annex (Thinking)
| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Control Tower** | Command center: decisions, directives, planner, feedback, trust, Governor, Grid | `directives.py`, `planner.py`, `feedback.py`, `trust.py` |
| **Academy** | Reasoning modes, agent assembly, tier routing, swarm engine | `assembly.py`, `tier_routing.py`, `swarm_engine.py` |

### Factory Annex (Building)
| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Factory** | Task orchestration, ticket lifecycle | `orchestrator.py`, `daemon.py` |
| **R&D** | Unified research + discovery (absorbs Library + Lab) | `rnd.py`, `discovery.py` |

### QA Annex (Testing)
| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Test Track** | Automated test execution | `testtrack.py` |
| **Repair Shop** | Debugging workflows | `repairshop.py` |

### Commons Annex (Shared Services)
| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Memory** | Cognee-powered knowledge management | `memory.py`, `config.py` |
| **Museum** | Documentation, maps, artifacts | `guide.py`, `curator.py` |
| **Locksmith** | Credential vault (Rust) | `src/vault/` |
| **Postal** | Human-in-the-loop output ONLY (reports, approvals) | `postal.py` |
| **Infrastructure** | Agent briefings, dispatch board | `dispatch.py`, `briefing.py` |
| **Street Sweeper** | Health monitoring, system checks (Paradise City ONLY) | `sweeper.py`, `checks/*.py` |

---

## Key Concepts

### Grid (Underground)
Fast pub/sub machine-to-machine communication layer inside Control Tower.
- Microsecond latency for inter-building messaging
- Postal is for human output only; Grid handles machine comms

### Governor (Inside Control Tower)
Budget management: tracks API costs, sets limits, pauses work when exhausted.

### Trust Ladder (Factory Protocol)
- **L0** = Review everything (new agents)
- **L1** = Review P1+ priority
- **L2** = Review P0 only
- **L3** = Exceptions only (trusted agents)
- **DB/DBN** = "Fix it yourself" - self-correct and learn
- **DBYC** = "I had to become the supervisor" - critical failure

### Model Tier Routing (Academy)
| Tier | Purpose | Primary Model |
|------|---------|---------------|
| **fast** | Quick tasks | Ollama (FREE) |
| **balanced** | Standard work | Ollama/Claude Sonnet |
| **powerful** | Complex/Human-facing | Claude Sonnet/Opus |
| **embedding** | Vector embeddings | Ollama nomic |

### Self-Improvement Flow
```
Control Tower (directive + plan) --> Factory (execute) --> Test Track (verify) --> Complete
                                         |
                                         v (if fails)
                                    Repair Shop (fix)
```

### Data Paths
- Decisions: `~/.autonomous/paradise-city/controltower/decisions/`
- Tickets: `~/.autonomous/factory/tickets/`
- Directives: `~/.autonomous/paradise-city/controltower/directives/`
- Projects DB: `~/.autonomous/paradise-city/controltower/projects.db`
- Feedback DB: `~/.autonomous/paradise-city/controltower/feedback.db`
- Trust DB: `~/.autonomous/paradise-city/controltower/trust.db`
- Research: `~/.autonomous/paradise-city/rnd/`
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

**Note:** Street Sweeper runs automatically on SessionStart via `.claude/hooks/session-start-sweeper.sh`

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

## Key Documentation

| Document | Purpose |
|----------|---------|
| `ARCHITECTURE_PLAN.md` | Master v3 architecture with 14 sprints |
| `INTEGRATION_GUIDE.md` | Building integration patterns |
| `UNIFIED_SPRINT_PLAN.md` | Sprint task breakdown |

---

**Last Updated:** 2026-01-24
