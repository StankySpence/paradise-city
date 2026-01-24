# Paradise City - Multi-Agent Collaborative Infrastructure

**Sensitivity:** INTERNAL
**Purpose:** Self-improving multi-agent orchestration framework

---

## Architecture

13 buildings, each with a specific function:

| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Kitchen** | Task orchestration, ticket lifecycle | `orchestrator.py`, `daemon.py` |
| **Postal** | Cross-building message routing | `postal.py`, `routes.py` |
| **Infrastructure** | Agent briefings, dispatch board | `dispatch.py`, `briefing.py` |
| **Test Track** | Automated test execution | `testtrack.py` |
| **Repair Shop** | Debugging workflows | `repairshop.py` |
| **Academy** | Reasoning modes, agent assembly | `catalog/modes.json`, `preambles/`, `assembly.py` |
| **Control Tower** | Command center: strategic decisions, directives, orchestration, planning, routing, escalation | `directives.py`, `projects.py`, `planner.py`, `router.py`, `escalation.py` |
| **Port** | Multi-model routing (Ollama/Gemini/Claude/Antigrav/Kiro) | `router.py`, `embassies/*/adapter.py` |
| **Library** | Research workflows | `library.py` |
| **Lab** | Experiments, improvement discovery | `lab.py`, `discovery.py` |
| **Museum** | Documentation, maps, artifacts | `guide.py`, `curator.py`, `cartographers/*.py` |
| **Memory** | Cognee-powered knowledge management, cross-session memory | `memory.py`, `cli.py`, `config.py` |
| **Locksmith** | Credential vault (Rust) | `src/vault/` |

---

## Key Concepts

### Kitchen Protocol
- **DB/DBN** = "Fix it yourself" - self-correct and learn
- **DBYC** = "I had to become the chef" - critical failure
- Trust ladder: L0 (review everything) → L3 (exceptions only)

### Self-Improvement Flow
```
Control Tower (directive + plan + route) → Kitchen (execute) → Test Track (verify) → Complete
                                              ↓ (if fails)
                                         Repair Shop (fix)
```

### Data Paths
- Decisions: `~/.autonomous/paradise-city/controltower/decisions/`
- Tickets: `~/.autonomous/kitchen/tickets/`
- Directives: `~/.autonomous/paradise-city/controltower/directives/`
- Projects DB: `~/.autonomous/paradise-city/controltower/projects.db`
- Research: `~/.autonomous/paradise-city/library/`
- Outcomes: `~/.autonomous/paradise-city/infrastructure/outcomes.db`
- Maps: `~/.autonomous/paradise-city/museum/archives/`
- Memory: `~/.autonomous/paradise-city/memory/`

---

## Commands

### Kitchen Daemon
```bash
python kitchen/daemon.py --test-mode  # 60s test run
python kitchen/daemon.py              # Production daemon
```

### Project Registry
```bash
python controltower/projects.py scan      # Discover projects in ~/DEV
python controltower/projects.py list      # Show all registered projects
python controltower/projects.py status    # Health summary
```

### Directives (Self-Improvement)
```bash
python controltower/directives.py issue "add feature X"
python controltower/directives.py status
python controltower/directives.py complete DIR-XXX
```

### Lab Discovery
```bash
python lab/lab.py discover --project <name>  # Find improvements
python lab/lab.py summary                     # Aggregate stats
```

### Dispatch Board
```bash
python infrastructure/dispatch.py status --verbose
```

### Learning Loop
```bash
python infrastructure/learning.py patterns
python infrastructure/learning.py recommendations
python infrastructure/learning.py list --building kitchen
```

### Museum Guide
```bash
python museum/guide.py city-map
python museum/guide.py locate "orchestrator"
python museum/guide.py path --from kitchen --to repairshop
```

### Port Router
```bash
python port/router.py route --task "analyze code" --sensitivity internal
python port/router.py execute --task "what is python"
python port/router.py status
python port/router.py estimate --task "complex analysis"
```

### Library Research
```bash
python library/library.py question "best practices for X"
python library/library.py research --project PROJ-001
python library/library.py synthesize --project PROJ-001
```

---

## Testing

```bash
python integration_test.py     # Full integration test
python self_improve_test.py    # Self-improvement verification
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

## Building Maps

Each building has a cartographer that generates ASCII maps:
```bash
python museum/guide.py city-map
python kitchen/cartographer.py
```

Cartographers available for: Postal, TestTrack, RepairShop, Library, Lab, Academy, Port

---

## Integration

See [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md) for detailed integration patterns, data flows, and building interactions.

---

**Last Updated:** 2026-01-23
