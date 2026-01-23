# Paradise City - Multi-Agent Collaborative Infrastructure

**Sensitivity:** INTERNAL
**Purpose:** Self-improving multi-agent orchestration framework

---

## Architecture

12 buildings, each with a specific function:

| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Kitchen** | Task orchestration, ticket lifecycle | `orchestrator.py`, `daemon.py` |
| **Postal** | Cross-building message routing | `postal.py`, `routes.py` |
| **Infrastructure** | Agent briefings, dispatch board | `dispatch.py`, `briefing.py` |
| **Test Track** | Automated test execution | `testtrack.py` |
| **Repair Shop** | Debugging workflows | `repairshop.py` |
| **Academy** | Reasoning modes, agent assembly | `catalog.py`, `assembly.py` |
| **City Hall** | Strategic decisions, directives, projects | `directives.py`, `projects.py` |
| **Port** | Multi-model routing (Ollama/Gemini/Claude) | `router.py` |
| **Library** | Research workflows | `library.py` |
| **Lab** | Experiments, improvement discovery | `lab.py` |
| **Museum** | Documentation, maps, artifacts | `guide.py`, `curator.py` |
| **Locksmith** | Credential vault (Rust) | `src/vault/` |

---

## Key Concepts

### Kitchen Protocol
- **DB/DBN** = "Fix it yourself" - self-correct and learn
- **DBYC** = "I had to become the chef" - critical failure
- Trust ladder: L0 (review everything) → L3 (exceptions only)

### Self-Improvement Flow
```
City Hall (directive) → Kitchen (implement) → Test Track (verify) → Complete
```

### Data Paths
- Decisions: `~/.autonomous/kitchen/decisions/`
- Tickets: `~/.autonomous/kitchen/tickets/`
- Directives: `~/.autonomous/kitchen/directives/`
- Projects DB: `~/.autonomous/paradise-city/cityhall/projects.db`

---

## Commands

### Kitchen Daemon
```bash
python kitchen/daemon.py --test-mode  # 60s test run
python kitchen/daemon.py              # Production daemon
```

### Project Registry
```bash
python cityhall/projects.py scan      # Discover projects in ~/DEV
python cityhall/projects.py list      # Show all registered projects
python cityhall/projects.py status    # Health summary
```

### Directives (Self-Improvement)
```bash
python cityhall/directives.py issue "add feature X"
python cityhall/directives.py status
python cityhall/directives.py complete DIR-XXX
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

---

**Last Updated:** 2026-01-23
