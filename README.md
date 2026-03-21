# Paradise City — Multi-Agent AI Orchestration Framework

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://python.org)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Ollama-first](https://img.shields.io/badge/inference-Ollama--first-orange.svg)](https://ollama.ai)

A production-grade Python framework for orchestrating multi-agent AI workflows. Runs locally on Apple Silicon via Ollama, with optional cloud fallbacks (Claude, Gemini, Cerebras). Built for autonomous agent systems that need budget enforcement, agent isolation, parallel swarm execution, and self-healing health monitoring.

---

## Architecture

Paradise City organizes everything into **5 Annexes** — logical groupings of buildings (modules) with distinct responsibilities:

```
┌──────────────────────────────────────────────────────────────────────┐
│                        PARADISE CITY v3                              │
├─────────────────────┬───────────────────────┬────────────────────────┤
│   COMMAND ANNEX     │   PORT ANNEX          │   FACTORY ANNEX        │
│   (Strategy)        │   (AI Interface)      │   (Execution)          │
├─────────────────────┼───────────────────────┼────────────────────────┤
│ Control Tower       │ Port (LLM client)     │ Factory                │
│  ├─ Governor        │ Customs (tier routing)│  ├─ Ticket lifecycle   │
│  ├─ Grid (pub/sub)  │ Immigration           │  ├─ Priority queues    │
│  ├─ Planner         │  ├─ Agent assembly    │  ├─ Cost tracking      │
│  ├─ Directives      │  ├─ Skill tree (41    │  └─ Escalation engine  │
│  ├─ Radar (monitor) │  │   reasoning modes) │ R&D                    │
│  └─ TimeKeeper      │  └─ Swarm engine      │  ├─ Research           │
│                     │ Embassy               │  └─ Discovery          │
│                     │  ├─ OllamaAdapter     │                        │
│                     │  ├─ ClaudeAdapter     │                        │
│                     │  ├─ GeminiAdapter     │                        │
│                     │  └─ CerebrasAdapter   │                        │
├─────────────────────┴───────────────────────┴────────────────────────┤
│          QA ANNEX                │   COMMONS ANNEX                   │
│          (Quality)               │   (Shared Services)               │
├──────────────────────────────────┼───────────────────────────────────┤
│ Test Track (test execution)      │ Memory (FSRS-6 knowledge decay)   │
│ Repair Shop (debug workflows)    │ Museum (docs, maps)               │
│                                  │ Locksmith (AES-256-GCM vault/Rust)│
│                                  │ Postal (human-in-the-loop/Slack)  │
│                                  │ Infrastructure (dispatch board)   │
│                                  │ Street Sweeper (40+ health checks)│
└──────────────────────────────────┴───────────────────────────────────┘
```

**Request flow for a typical task:**

```
Directive issued
  → Control Tower plans phases
    → Factory spawns worker (via Immigration)
      → Port client routes to tier
        → Customs resolves model
          → Embassy calls provider (Ollama / Claude / Gemini)
            → Result flows to Postal (Slack approval if needed)
              → feedback → trust update → Memory stores learnings
```

---

## Key Features

- **Ollama-first inference** — all LLM calls route through the Port client; local Ollama is the default, cloud providers are explicit opt-in fallbacks
- **Budget enforcement** — the Governor enforces per-building spend limits, pressure gates, and feasibility checks before any work is spawned
- **Tier routing** — Customs classifies tasks as `fast` / `balanced` / `powerful` and resolves the right model automatically based on sensitivity and complexity
- **Agent isolation** — each building has a `CHARTER.md` scoping allowed tools and anti-patterns; agents receive charter + briefing + memory context on every spawn
- **41 reasoning modes** — the Skill Tree maps task types to specialized reasoning profiles (deep analysis, code generation, risk assessment, creative, etc.)
- **Parallel swarm execution** — Immigration runs coordinated swarms using named profiles (`audit`, `security_hardening`, `decision`, `risk`, etc.)
- **Trust ladder** — L0–L3 levels gate agent autonomy; outcomes feed back to evolve trust over time via `controltower/charter_evolution.py`
- **FSRS-6 memory** — Memory building uses spaced-repetition decay for cross-session knowledge retention and prospective memory
- **Self-healing** — Street Sweeper runs 40+ automated health checks with built-in remediation
- **Human-in-the-loop** — Postal routes sensitive operations through Slack approval workflows before execution
- **Observable** — built-in tracing; all LLM calls emit latency, cost, and token metrics

---

## Quick Start

**Prerequisites:** Python 3.10+, [Ollama](https://ollama.ai) running locally.

```bash
git clone https://github.com/idirectships/paradise-city.git
cd paradise-city

python -m venv .venv
source .venv/bin/activate

# Core install
pip install -e .

# Or everything
pip install -e ".[full]"

# Copy and configure environment
cp .env.example .env
# Edit .env — set PARADISE_OLLAMA_URL if Ollama isn't on localhost:11434

# Verify the installation
python -m streetsweeper sweep quick

# Launch the management dashboard
./start.sh
# → http://localhost:5000
```

**Recommended models for local inference:**

```bash
ollama pull qwen3:14b       # balanced / powerful tier
ollama pull llama3.2:3b     # fast tier + memory extraction
```

---

## Configuration

Copy `.env.example` to `.env`:

| Variable | Default | Description |
|---|---|---|
| `PARADISE_OLLAMA_URL` | `http://localhost:11434` | Ollama server URL |
| `PARADISE_FAST_MODEL` | `llama3.2:3b` | Model for fast-tier tasks |
| `PARADISE_BALANCED_MODEL` | `qwen3:14b` | Model for balanced-tier tasks |
| `PARADISE_POWERFUL_MODEL` | `qwen3:14b` | Model for powerful-tier tasks |
| `PARADISE_BUDGET_TOTAL` | `25.0` | Total USD budget cap (Governor) |
| `PARADISE_BUDGET_PER_BUILDING` | `5.0` | Per-building spend limit |
| `ANTHROPIC_API_KEY` | — | Claude fallback (optional) |
| `GOOGLE_API_KEY` | — | Gemini fallback (optional) |
| `CEREBRAS_API_KEY` | — | Cerebras fallback (optional) |
| `SLACK_BOT_TOKEN` | — | Postal / Slack integration (optional) |
| `SLACK_CHANNEL` | `#paradise-city` | Alert channel (optional) |

All cloud keys are optional. The framework runs fully locally without them.

---

## Core Concepts

### Tickets (Factory)

Work is represented as **tickets** with a full lifecycle (pending → active → completed/failed):

```python
from factory import Orchestrator
from factory.orchestrator import Priority

orch = Orchestrator()
ticket_id = orch.route(
    title="Implement rate limiting on the API",
    priority=Priority.HIGH,
    building="factory",
)
status = orch.get_status(ticket_id)
```

Tickets enforce thresholds: max turns, time limits, cost caps. The Governor approves each spawn; the Escalation Engine fires if a ticket exceeds bounds.

### Directives (Control Tower)

Strategic work enters via directives. The Planner decomposes them into phases; Factory executes:

```python
from controltower import DirectiveIssuer

issuer = DirectiveIssuer()
directive_id = issuer.issue("Audit all buildings for security gaps")
```

### Port Client (LLM calls)

Never call Ollama or cloud providers directly. All LLM calls go through Port:

```python
import asyncio
from port.client import complete

async def main():
    response = await complete("Summarize this code", tier="balanced")
    print(response.content)
    # → cost: $0.0000 (local), latency: 823ms, model: qwen3:14b

asyncio.run(main())
```

Tiers: `fast` (small local) → `balanced` (mid local) → `powerful` (large local or cloud).

### Governor (Budget Management)

```python
from controltower import get_governor

gov = get_governor()
feasibility = gov.check_feasibility("Phase 1 audit", estimated_cost=2.50)
if feasibility.can_complete:
    approved, msg = gov.request_spawn("factory", 0.10, "worker")
    if approved:
        # do work
        gov.record_spend("factory", 0.08, "task completed")
```

As budget pressure increases, gates close and only critical-priority work is approved.

### Trust Ladder

| Level | Meaning | Review policy |
|---|---|---|
| L0 | New / untrusted | Review everything |
| L1 | Developing | Review P1+ priority |
| L2 | Established | Review P0 only |
| L3 | Trusted | Exceptions only |

Outcomes feed back automatically via `controltower/trust.py`.

---

## Agent Development Guide

### Add a new building

1. Create a directory: `mkdir mybuilding`
2. Add `__init__.py` with a docstring: role, key responsibilities, usage example
3. Add `CHARTER.md` — scoped allowed tools and anti-patterns (see `factory/CHARTER.md`)
4. Add `PROTOCOL.md` — API surface documentation
5. Register in `paradise.py` as a lazy property on `ParadiseCity`
6. Add to `[tool.hatch.build.targets.wheel] packages` in `pyproject.toml`

### Spawn an agent through Immigration

Workers are always spawned through Immigration, not directly from Factory:

```python
from immigration.spawn_interface import request_spawn, SpawnRequest

result = await request_spawn(SpawnRequest(
    ticket_id="TKT-123",
    agent_type="analyst",
    building="rnd",
    reasoning_mode="deep_analysis",
))
```

### Run a parallel swarm

```bash
python -m immigration.swarm_engine list          # See available profiles
python -m immigration.swarm_engine run audit     # Run audit swarm
python -m immigration.swarm_engine run security_hardening --lifecycle
```

Available profiles: `audit`, `audit_native`, `security_hardening`, `charter_implementation`, `decision`, `ideation`, `risk`.

Add a new profile in `immigration/swarm_profiles/<name>.json`:

```json
{
  "name": "my_profile",
  "description": "What this swarm does",
  "agents": [
    {"role": "researcher", "building": "rnd", "mode": "deep_analysis"},
    {"role": "implementer", "building": "factory", "mode": "code_generation"}
  ],
  "max_cost": 2.00,
  "parallel": true
}
```

### Add an Embassy adapter (new LLM provider)

1. Create `embassy/<provider>/adapter.py` implementing `EmbassyAdapter` (see `embassy/base.py`)
2. Export from `embassy/__init__.py`
3. Register in `port/client.py` provider resolution

---

## API Reference

The dashboard exposes REST + WebSocket.

### HTTP Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/city/state` | City-wide statistics |
| `GET` | `/api/buildings` | All buildings with health |
| `GET` | `/api/buildings/<id>` | Single building detail |
| `POST` | `/api/buildings/<id>/repair` | Trigger repair |
| `POST` | `/api/buildings/<id>/toggle` | Toggle power |
| `GET` | `/api/directives` | Active directives |
| `POST` | `/api/directives` | Issue directive |
| `POST` | `/api/directives/<id>/cancel` | Cancel |
| `GET` | `/api/events?limit=50` | Event log |
| `GET` | `/api/swarm/status` | Swarm status |
| `POST` | `/api/swarm/control` | Update swarm settings |

### WebSocket Events (Socket.IO)

Connect to `ws://localhost:5000`.

| Event | Direction | Description |
|---|---|---|
| `init_data` | Server → Client | Full state on connect |
| `buildings_update` | Server → Client | Any building change |
| `city_state_update` | Server → Client | Stats (budget, health) |
| `directives_update` | Server → Client | Directive created/cancelled |
| `new_event` | Server → Client | Log entry with severity |
| `swarm_update` | Server → Client | Agent deployment changes |
| `ping` | Client → Server | Keepalive |

### CLI Entry Points

```bash
paradise-factory      # Start Factory daemon
paradise-dispatch     # Infrastructure dispatch board
paradise-rnd          # R&D module
paradise-sweeper      # Street Sweeper health check
paradise-memory       # Memory CLI (add/search/review)
paradise-port         # Port client diagnostics
paradise-library      # Library research runner
paradise-projects     # Control Tower project registry
```

---

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Lint
ruff check .

# Type check
mypy .

# Tests
pytest streetsweeper/tests/ controltower/tests/ factory/tests/ -v

# Integration test
python integration_test.py

# Self-improvement verification
python self_improve_test.py

# Health check
python -m streetsweeper sweep quick
```

### Wrapper scripts

Prefer these over direct module invocation — they handle `PYTHONPATH` correctly:

```bash
scripts/run-daemon.sh --test-mode    # Factory daemon, 60s test mode
scripts/run-sweeper.sh sweep quick   # Street Sweeper
scripts/run-swarm.sh list            # Swarm Engine
scripts/clean-state.sh               # Archive stale state
```

---

## Security

Defense-in-depth across 6 layers. All hardening sprints complete. See [SECURITY.md](SECURITY.md).

| Layer | Component | Description |
|---|---|---|
| Input validation | `core/security.py` | Path validation, identifier sanitization, payload schemas |
| Credentials | Locksmith | AES-256-GCM vault with macOS Keychain (Rust) |
| Approval | Postal | Human-in-the-loop gating for sensitive operations |
| Trust | Control Tower | L0–L3 trust ladder governing agent autonomy |
| Budget | Governor | Cost caps, pressure gates, spawn approval |
| Health | Street Sweeper | 40+ automated checks with remediation |

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Quick version:

1. Fork and clone
2. `git checkout -b feat/your-feature`
3. Add tests, `ruff check . && pytest`
4. Open a PR — describe which building(s) are affected

---

## License

MIT — see [LICENSE](LICENSE).
