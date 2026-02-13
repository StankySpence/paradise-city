# Paradise City - Multi-Agent Collaborative Infrastructure

**Sensitivity:** INTERNAL
**Purpose:** Self-improving multi-agent orchestration framework
**Security Status:** ✅ All hardening sprints complete (2026-01-28)

---

## Architecture (v3 - Annexes)

Paradise City is organized into **5 Annexes**, each containing related buildings:

### Command Annex (Thinking)
| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Control Tower** | Command center: decisions, directives, planner, feedback, trust, Governor, Grid, Radar, TimeKeeper | `directives.py`, `planner.py`, `feedback.py`, `trust.py`, `radar.py`, `timekeeper.py` |

### Port Annex (AI Interface)
| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Port** | LLM transport (Ollama + cloud) | `client.py` |
| **Customs** | Tier routing, policy, validation | `routing.py`, `models.py`, `integration.py` |
| **Immigration** | Agent assembly, skill tree, swarm, charters, registry | `assembly.py`, `skill_tree.py`, `swarm_engine.py`, `charter.py`, `agent_registry.py` |
| **Embassy** | Provider adapters: ollama, claude, gemini, cerebras, grok, mlx, antigrav (experimental), kiro (experimental). All conform to `EmbassyAdapter` ABC. | `base.py`, `*/adapter.py` |

> **Note:** The `academy/` module is deprecated (archived to `.archive/`). Use `customs/`, `immigration/`, and `embassy/` directly.

### Factory Annex (Building)
| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Factory** | Task orchestration, ticket lifecycle, lifecycle | `orchestrator.py`, `daemon.py`, `lifecycle.py` |
| **Immigration** | Agent spawning (canonical interface) | `spawn_interface.py`, `spawner.py` (internal) |

> **Note:** Factory spawning now goes through `immigration.spawn_interface`. Factory's `escalation.py` and `trust.py` are thin wrappers that import from ControlTower.
| **R&D** | Unified research + discovery (absorbs Library + Lab) | `rnd.py`, `discovery.py` |

### QA Annex (Testing)
| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Test Track** | Automated test execution | `core.py` |
| **Repair Shop** | Debugging workflows | `core.py` |

### Commons Annex (Shared Services)
| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Memory** | v2: FSRS-6 decay, smart ingestion, hybrid retrieval, prospective memory | `v2.py`, `core/`, `decay/`, `retrieval/` |
| **Museum** | Documentation, maps, artifacts | `guide.py`, `curator.py` |
| **Locksmith** | Credential vault (Rust). Phase 1 complete, Phase 2 (Intelligence) planned. | `src/vault/` |
| **Postal** | Human-in-the-loop output, Slack bots per building, Grid Bridge for machine-to-human event routing | `escalation.py`, `slack_bots.py`, `approval_watcher.py`, `grid_bridge.py` |
| **Infrastructure** | Agent briefings, dispatch board, memory context, shift change | `dispatch.py`, `briefing.py`, `memory_context.py`, `shift_change.py` |
| **Street Sweeper** | Health monitoring, system checks (Paradise City ONLY) with remediation support for all checks | `sweeper.py`, `checks/*.py`, `remediation.py` |

---

## Security ✅

Paradise City implements defense-in-depth security. **All 6 hardening sprints complete.** See `SECURITY.md` for full details.

### Security Layers
| Layer | Component | Purpose | Status |
|-------|-----------|---------|--------|
| Input Validation | `core/security.py`, `core/schemas.py` | Path validation, identifier patterns, payload sanitization | ✅ |
| Credentials | Locksmith | AES-256-GCM vault with macOS Keychain (Phase 1 complete, Phase 2 Intelligence planned) | ✅ |
| Approval | Postal | Human-in-the-loop for sensitive operations | ✅ |
| Trust | Control Tower | L0-L3 trust ladder for agent autonomy | ✅ |
| Budget | Governor | Cost tracking, pressure gates, auto-throttle | ✅ |
| Health | Street Sweeper | 40+ automated checks with remediation support | ✅ |
| Agent Isolation | Charter System | Building-scoped capabilities via CHARTER.md | ✅ |

### Charter System
Building-scoped agent isolation via `CHARTER.md` files:
- Each building defines allowed tools, integrations, and anti-patterns
- Agents receive charter + briefing + memory context on spawn
- Feedback evolves charters over time via `controltower/charter_evolution.py`
- Version history tracked in `immigration/charter_history.py`

Current charters: `factory/CHARTER.md`, `controltower/CHARTER.md`, `rnd/CHARTER.md`

### Agent Lifecycle
Full lifecycle management via `factory/lifecycle.py`:
1. **Spawn**: charter + briefing + memory context + shift context (via `immigration.spawn_interface`)
2. **Execute**: agent runs with full building-scoped context
3. **Complete**: feedback + learning + shift handoff + trust update

**Data Flow on Completion:**
```
Ticket Complete → lifecycle.record_completion()
                      ↓
              feedback.record_outcome() → feedback.db
                      ↓
              Grid: factory.ticket.completed
                      ↓
              trust.record_outcome() → trust.db
                      ↓
              memory.add() → patterns/pitfalls
```

---

## Key Concepts

### Grid (Underground)
Fast pub/sub machine-to-machine communication layer inside Control Tower.
- Microsecond latency for inter-building messaging
- Postal is for human output only; Grid handles machine comms

### Governor (Inside Control Tower)
Budget management: tracks API costs, sets limits, pauses work when exhausted.

### Radar (Inside Control Tower)
Continuous monitoring daemon that scans for stuck directives, stale tickets, and orphaned work.

### TimeKeeper (Inside Control Tower)
Tracks how long agents spend on tasks for metrics and billing.

### Spawner (Via Immigration)
Agent spawning is owned by Immigration. Factory requests spawns via `immigration.spawn_interface`:
```python
from immigration.spawn_interface import request_spawn, SpawnRequest
result = await request_spawn(SpawnRequest(ticket_id="TKT-123", ...))
```
The underlying `factory/spawner.py` is internal implementation (deprecated for direct use).

### Trust Ladder (Factory Protocol)
- **L0** = Review everything (new agents)
- **L1** = Review P1+ priority
- **L2** = Review P0 only
- **L3** = Exceptions only (trusted agents)
- **DB/DBN** = "Fix it yourself" - self-correct and learn
- **DBYC** = "I had to become the supervisor" - critical failure

### Model Tier Routing (Customs)
| Tier | Purpose | Primary Model |
|------|---------|---------------|
| **fast** | Quick tasks | Ollama (FREE) |
| **balanced** | Standard work | Ollama/Claude Sonnet |
| **powerful** | Complex/Human-facing | Claude Sonnet/Opus |
| **embedding** | Vector embeddings | Ollama nomic |

### Swarm Providers
| Provider | Backend | Budget |
|----------|---------|--------|
| `ollama` | Local OllamaAdapter | Free |
| `claude` | Port API (Anthropic SDK) | Governor-tracked |
| `claude-native` | Claude Code CLI subprocess | Estimated |
| `gemini` | Antigrav adapter | TBD |

### Self-Improvement Flow
```
Control Tower (directive + plan) --> Factory (execute) --> Test Track (verify) --> Complete
                                         |
                                         v (if fails)
                                    Repair Shop (fix)
```

### Data Paths
| Path | Purpose |
|------|---------|
| `~/.autonomous/factory/tickets/` | Ticket files (active, pending, completed) |
| `~/.autonomous/factory/health/` | Worker heartbeat files |
| `~/.autonomous/paradise-city/controltower/` | Control Tower state |
| `~/.autonomous/paradise-city/controltower/decisions/` | Decision records |
| `~/.autonomous/paradise-city/controltower/directives/` | Directive files |
| `~/.autonomous/paradise-city/controltower/plans/` | Execution plans |
| `~/.autonomous/paradise-city/controltower/grid/` | Grid event logs |
| `~/.autonomous/paradise-city/postal/inbox/` | Inter-building messages |
| `~/.autonomous/paradise-city/repairshop/` | Repair cases |
| `~/.autonomous/paradise-city/archive/` | Archived stale state |
| `~/.autonomous/paradise-city/memory/` | Memory v2 storage |

**Databases:**
- `controltower/projects.db` - Project registry
- `controltower/feedback.db` - Outcome feedback
- `controltower/trust.db` - Trust ladder
- `controltower/directives.db` - Directive history
- `controltower/metrics.db` - Performance metrics

---

## Commands

### Wrapper Scripts (Recommended)
```bash
scripts/run-daemon.sh --test-mode     # Factory daemon (60s test)
scripts/run-daemon.sh start           # Factory daemon (production)
scripts/run-sweeper.sh sweep quick    # Street Sweeper
scripts/run-swarm.sh list             # Swarm Engine
scripts/clean-state.sh                # Archive stale state
```

### Factory Daemon
```bash
scripts/run-daemon.sh --test-mode     # 60s test run (recommended)
scripts/run-daemon.sh start           # Production daemon
# Or with manual PYTHONPATH:
PYTHONPATH=. python factory/daemon.py --test-mode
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

### Swarm Engine (Immigration)
```bash
python -m immigration.swarm_engine list       # List profiles
python -m immigration.swarm_engine info audit # Show profile details
python -m immigration.swarm_engine run audit  # Run swarm
python -m immigration.swarm_engine run audit --lifecycle  # Run with full lifecycle integration
python -m immigration.swarm_engine run audit_native  # Run with Claude Code native agents
```

### Port Client
```bash
python -m port.client route --task "analyze code" --sensitivity internal
python -m port.client execute --task "what is python"
python -m port.client status
```

### Customs (Tier Routing)
```bash
python -m customs.routing route --task "analyze this" --tier fast
python -m customs.routing status
python -m customs.integration test              # Test Customs integration
```

### Radar Daemon
```bash
python controltower/radar.py start              # Run radar (foreground)
python controltower/radar.py start --background # Run radar (background)
python controltower/radar.py stop               # Stop background radar
python controltower/radar.py status             # Check radar status
python controltower/radar.py scan               # Run one scan cycle
```

### Memory v2
```bash
python -m memory.cli add "learning content"     # Add memory
python -m memory.cli search "query"             # Search memories
python -m memory.cli due                        # Get memories due for review
python -m memory.cli review <id> --rating 3     # Review memory (1-4)
python -m memory.cli intend "task" --due tomorrow  # Add intention
```

---

## Testing

```bash
python integration_test.py     # Full integration test
python self_improve_test.py    # Self-improvement verification
pytest streetsweeper/tests/    # Street Sweeper tests
pytest factory/tests/          # Factory test suite (orchestrator, lifecycle, daemon)
```

---

## Troubleshooting

### "ModuleNotFoundError: No module named 'core'"
Use wrapper scripts or set PYTHONPATH:
```bash
scripts/run-daemon.sh --test-mode  # Recommended
# Or: PYTHONPATH=. python factory/daemon.py --test-mode
```

### Daemon floods with stale messages
Run cleanup script to archive old state:
```bash
scripts/clean-state.sh
```

### "TrustManager has no attribute X"
Trust API was migrated. Use:
- `get_all_records()` instead of `status()`
- Trust updates via Grid events, not `sync_from_plates()`

### Workers keep respawning as stale
Clear heartbeat files:
```bash
rm -f ~/.autonomous/factory/health/*.json
```

### Tickets have empty descriptions
Check that directives include `goal` field in execution plans.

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
| `SECURITY.md` | Security architecture and guidelines |
| `thoughts/shared/plans/2026-01-27-security-hardening-sprints.md` | Security hardening sprint plan |

---

## Swarm Profiles

For parallel execution, use swarm profiles in `immigration/swarm_profiles/`:

| Profile | Purpose |
|---------|---------|
| `audit.json` | Critical analysis of code/architecture |
| `audit_native.json` | Deep audit with Claude Code native agents |
| `security_hardening.json` | Security fixes with file locks |
| `charter_implementation.json` | Create CHARTER.md files in parallel |
| `decision.json` | Multi-perspective decision making |
| `ideation.json` | Creative brainstorming |
| `risk.json` | Risk assessment |

```bash
python -m immigration.swarm_engine run security_hardening
python -m immigration.swarm_engine run charter_implementation
```

---

**Last Updated:** 2026-02-13
