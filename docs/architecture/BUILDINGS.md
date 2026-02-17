# Paradise City Buildings

**Version:** 1.0.0  
**Last Updated:** 2026-02-16  

---

## Building Overview

Paradise City consists of 15+ buildings organized into 5 annexes. Each building has a specific purpose, communication patterns, and failure modes.

### Quick Reference

| Building | Annex | Purpose | Key File |
|----------|-------|---------|----------|
| Control Tower | Command | Strategy, directives, resource allocation | `controltower/__init__.py` |
| Port | Port | LLM transport layer | `port/client.py` |
| Customs | Port | Model routing & tier selection | `customs/routing.py` |
| Immigration | Port | Agent assembly & spawning | `immigration/assembly.py` |
| Embassy | Port | Provider adapters | `embassy/base.py` |
| Factory | Factory | Task orchestration | `factory/orchestrator.py` |
| R&D | Factory | Research & discovery | `rnd/rnd.py` |
| Library | Factory | Knowledge retrieval | `library/research.py` |
| Test Track | QA | Automated testing | `testtrack/core.py` |
| Repair Shop | QA | Debugging workflows | `repairshop/core.py` |
| Memory | Commons | Knowledge persistence | `memory/v2.py` |
| Museum | Commons | Documentation | `museum/guide.py` |
| Locksmith | Commons | Credential vault | `locksmith/vault/` |
| Postal | Commons | Cross-building messaging | `postal/postal.py` |
| Street Sweeper | Commons | Health monitoring | `streetsweeper/sweeper.py` |
| Infrastructure | Commons | Agent briefings | `infrastructure/dispatch.py` |

---

## Command Annex

### Control Tower

**Purpose:** Central command for strategic decisions, resource allocation, and system coordination.

**Core Components:**

| Component | File | Purpose |
|-----------|------|---------|
| Governor | `governor/governor.py` | Budget management, resource gates |
| Work Registry | `registry.py` | Active work tracking, conflict detection |
| Radar | `radar.py` | Stuck directive detection |
| TimeKeeper | `timekeeper.py` | Task duration tracking |
| Trust Manager | `trust.py` | Agent trust level management |
| Decision Engine | `decisions.py` | Strategic decision making |
| Swarm Launcher | `swarms.py` | Parallel agent execution |

**Communication Patterns:**

```python
# Buildings call Control Tower (synchronous)
from controltower import get_governor, get_registry

# Budget approval
governor = get_governor()
approved, msg = governor.request_spawn("factory", 0.10, "worker")

# Conflict detection
registry = get_registry()
conflicts = registry.check_conflicts(["auth", "security"])

# Trust check
trust = get_trust_manager()
level = trust.get_level(agent_id)
```

**Scaling Considerations:**
- Governor uses SQLite for persistence - consider WAL mode for high concurrency
- Work Registry is in-memory with periodic flush - memory usage grows with active work
- Radar runs as background daemon - single instance only

**Failure Modes:**

| Failure | Impact | Recovery |
|---------|--------|----------|
| Governor DB locked | Budget tracking stops | Retry with exponential backoff |
| Registry full | No new work accepted | Archive completed work |
| Radar down | Stuck work undetected | Manual scan via CLI |
| Trust DB corrupted | All agents L0 | Restore from backup |

---

## Port Annex

### Port

**Purpose:** LLM transport layer - unified interface to all LLM providers.

**Key Files:**
- `port/client.py` - Main client interface
- `port/transport.py` - Transport abstraction

**Communication Patterns:**

```python
from port.client import PortClient

client = PortClient()
response = client.execute("What is Python?")
```

**Scaling Considerations:**
- Connection pooling for cloud providers
- Automatic failover between providers
- Rate limiting per provider

### Customs

**Purpose:** Model tier routing and validation.

**Tiers:**

| Tier | Purpose | Default Model |
|------|---------|---------------|
| `fast` | Quick tasks | Ollama (local) |
| `balanced` | Standard work | Claude Sonnet |
| `powerful` | Complex tasks | Claude Opus |
| `embedding` | Vector search | Ollama nomic |

**Communication Patterns:**

```python
from customs import TierRouter

router = TierRouter()
model = router.route(task="analyze code", tier="balanced")
```

### Immigration

**Purpose:** Agent assembly, charter loading, and swarm coordination.

**Key Components:**
- `assembly.py` - Agent assembly from components
- `charter.py` - Charter loading and enforcement
- `swarm_engine.py` - Parallel agent execution
- `agent_registry.py` - Agent lifecycle tracking

**Communication Patterns:**

```python
from immigration.spawn_interface import request_spawn, SpawnRequest

result = await request_spawn(SpawnRequest(
    ticket_id="TKT-123",
    building="factory",
    charter_path="factory/CHARTER.md"
))
```

**Scaling Considerations:**
- Swarm execution parallelizes across available cores
- Agent registry uses SQLite - single writer

### Embassy

**Purpose:** Provider adapters for different LLM services.

**Adapters:**

| Provider | Adapter | Status |
|----------|---------|--------|
| Anthropic | `anthropic/adapter.py` | ✅ Active |
| Ollama | `ollama/adapter.py` | ✅ Active |
| Google | `gemini/adapter.py` | ✅ Active |
| Cerebras | `cerebras/adapter.py` | ✅ Active |

**Pattern:** All adapters inherit from `EmbassyAdapter` ABC.

---

## Factory Annex

### Factory

**Purpose:** Task orchestration and execution lifecycle.

**Key Components:**

| Component | File | Purpose |
|-----------|------|---------|
| Orchestrator | `orchestrator.py` | Main task coordination |
| Daemon | `daemon.py` | Background execution |
| Lifecycle | `lifecycle.py` | Agent spawn/complete flow |
| Supervisor | `supervisor.py` | Output review |
| Heat Monitor | `heat.py` | System load tracking |

**Communication Patterns:**

```python
from factory import Orchestrator, Ticket, Priority

orch = Orchestrator()
ticket = orch.create_ticket(
    directive_id="DIR-001",
    description="Add logging",
    priority=Priority.P2
)
```

**Ticket Flow:**

```
CREATE → QUEUE → ASSIGN → EXECUTE → REVIEW → COMPLETE
   │       │       │        │         │        │
   ▼       ▼       ▼        ▼         ▼        ▼
  File  Inbox  Worker   Run      Supervisor  Archive
```

**Scaling Considerations:**
- Ticket files use file-based locking - NFS not recommended
- Daemon single-instance enforced via PID file
- Workers limited by Governor budget gates

**Failure Modes:**

| Failure | Impact | Recovery |
|---------|--------|----------|
| Daemon crash | Work stops | Auto-restart via LaunchAgent |
| Ticket corruption | Single task lost | Retry from directive |
| Heat critical | No new spawns | Wait for cooldown |
| Worker stuck | Resource leak | Timeout + kill |

### R&D (Research & Development)

**Purpose:** Unified research and discovery.

**Key Files:**
- `rnd/rnd.py` - Main R&D interface
- `rnd/discovery.py` - Pattern discovery

**Communication Patterns:**

```python
from rnd import RnD

rnd = RnD()
findings = rnd.research("Python async patterns")
```

### Library

**Purpose:** Knowledge retrieval and research.

**Key Files:**
- `library/research.py` - Research interface
- `library/cartographer.py` - Code mapping

---

## QA Annex

### Test Track

**Purpose:** Automated test execution and validation.

**Key Files:**
- `testtrack/core.py` - Test runners
- `testtrack/validators.py` - Validation logic

**Communication Patterns:**

```python
from testtrack import TestRunner

runner = TestRunner()
results = runner.run_tests("tests/")
```

**Scaling Considerations:**
- Tests run in subprocesses - memory isolated
- Parallel test execution via pytest-xdist

**Failure Modes:**

| Failure | Impact | Recovery |
|---------|--------|----------|
| Test hang | CI timeout | Kill after timeout |
| Coverage drop | Block merge | Add tests |

### Repair Shop

**Purpose:** Debugging workflows and learning extraction.

**Key Files:**
- `repairshop/core.py` - Debug orchestration
- `repairshop/debuggers.py` - Debug agents

**Communication Patterns:**

```python
from repairshop import RepairShop

shop = RepairShop()
case = shop.create_case(ticket_id="TKT-001", error="ImportError")
fix = shop.debug(case)
```

**Flow:** Factory fail → Repair Shop → Extract learnings → Memory

---

## Commons Annex

### Memory

**Purpose:** Cross-session knowledge persistence with FSRS-6 spaced repetition.

**Key Components:**

| Component | File | Purpose |
|-----------|------|---------|
| Core | `v2.py` | Main memory interface |
| Decay | `decay/` | FSRS-6 implementation |
| Ingestion | `ingestion/` | Content processing |
| Retrieval | `retrieval/` | Hybrid search |
| Prospective | `prospective/` | Future intentions |

**Communication Patterns:**

```python
from memory import CogneeMemory

mem = CogneeMemory()
mem.add("Important learning", source="repair")
due = mem.get_due_reviews()
```

**Scaling Considerations:**
- Cognee uses SQLite + optional PostgreSQL
- Embeddings computed via Ollama (local, free)
- Decay calculation is CPU-bound

**Failure Modes:**

| Failure | Impact | Recovery |
|---------|--------|----------|
| Cognee unavailable | No semantic search | Fallback to keyword |
| DB locked | Can't add memory | Retry queue |

### Museum

**Purpose:** Documentation, maps, and artifact preservation.

**Key Files:**
- `museum/guide.py` - Documentation interface
- `museum/curator.py` - Artifact management

### Locksmith

**Purpose:** AES-256-GCM encrypted credential vault.

**Key Files:**
- `locksmith/vault/` - Rust-based vault implementation
- `locksmith/audit.py` - Access logging

**Communication Patterns:**

```python
from locksmith import get_credential

token = get_credential("GITHUB_TOKEN")
```

**Security:**
- Master key in macOS Keychain
- Per-credential access audit log
- Scope-based access control (planned)

### Postal

**Purpose:** Cross-building messaging and human-facing output.

**Key Components:**

| Component | File | Purpose |
|-----------|------|---------|
| Postal Service | `postal.py` | Core messaging |
| Routes | `routes.py` | Route validation |
| Slack Bots | `slack_bots.py` | Building-specific bots |
| Escalation | `escalation.py` | Human handoff |
| Grid Bridge | `grid_bridge.py` | M2M event routing |

**Communication Patterns:**

```python
from postal import PostalService

postal = PostalService()
postal.send(
    source="factory",
    destination="repairshop",
    payload={...}
)
```

**Delivery Guarantees:**

| Guarantee | Use Case |
|-----------|----------|
| At-most-once | Notifications |
| At-least-once | Work handoffs (default) |
| Exactly-once | Financial, idempotent ops |

**Failure Modes:**

| Failure | Impact | Recovery |
|---------|--------|----------|
| Route invalid | Message dropped | Dead letter queue |
| Recipient down | Queue grows | Backpressure |
| Circuit open | Fail fast | Auto-retry |

### Street Sweeper

**Purpose:** Platform-wide health monitoring.

**Sweep Types:**

| Type | Frequency | Cost | Scope |
|------|-----------|------|-------|
| Quick | 5 min | Free | Health checks |
| Standard | 1 hour | Free | State validation |
| Deep | Daily | ~$0.50 | Analysis |
| Forensic | On-demand | ~$2.00 | Full audit |

**Communication Patterns:**

```bash
# CLI
python -m streetsweeper sweep quick
python -m streetsweeper sweep standard
python -m streetsweeper sweep deep
```

**Auto-Repair:**
- Corrupted JSON → Restore backup
- Stale handoffs → Cleanup
- Import errors → Escalate

### Infrastructure

**Purpose:** Agent briefings and dispatch coordination.

**Key Files:**
- `infrastructure/dispatch.py` - Dispatch board
- `infrastructure/briefing.py` - Agent briefings
- `infrastructure/shift_change.py` - Context handoff

---

## Jail (Container Isolation)

### Purpose

Untrusted workloads run in Docker containers with network restrictions.

### Current Container

| Container | Purpose | Location |
|-----------|---------|----------|
| `openclaw-mayor` | Isolated Mayor | `jail/containers/openclaw/` |

### Configuration

```yaml
# docker-compose.yml
services:
  openclaw-mayor:
    mem_limit: 4g
    cpus: 2
    networks:
      - jail-network  # Isolated
```

---

## Building Communication Matrix

| From \ To | Control Tower | Factory | Port | Immigration | Memory | Postal |
|-----------|---------------|---------|------|-------------|--------|--------|
| **Control Tower** | - | Direct | Direct | Direct | Direct | Async |
| **Factory** | Sync | - | Sync | Sync | Async | Async |
| **Port** | Sync | Async | - | Async | - | Async |
| **Immigration** | Sync | Direct | - | - | Async | Async |
| **Memory** | Async | Async | - | - | - | Async |
| **Postal** | Async | Async | Async | Async | Async | - |

**Legend:**
- `Sync` = Synchronous call (blocking)
- `Async` = Asynchronous message
- `Direct` = Direct function call
- `-` = No direct communication

---

## Building Dependencies

```
controltower
├── governor (sqlite3)
├── registry (sqlite3)
├── trust (sqlite3)
└── decisions

factory
├── controltower (governor, registry)
├── immigration (spawning)
├── port (llm calls)
└── postal (escalation)

port
├── customs (routing)
├── embassy (adapters)
└── locksmith (credentials)

immigration
├── controltower (trust)
├── charter (file)
└── memory (briefings)

memory
├── cognee (sqlite/pg)
└── ollama (embeddings)

postal
├── routes (json)
└── slack_sdk (optional)

streetsweeper
├── ALL buildings (health checks)
└── postal (alerts)
```

---

## Per-Building Scaling Limits

| Building | Bottleneck | Max Throughput | Scaling Strategy |
|----------|------------|----------------|------------------|
| Control Tower | SQLite writes | 100 req/s | Connection pooling |
| Factory | Governor gates | Budget-limited | Horizontal agents |
| Port | API rate limits | Provider-dependent | Multi-provider |
| Immigration | Charter loading | 10 spawns/s | Pre-load charters |
| Memory | Embedding compute | Ollama-bound | GPU acceleration |
| Postal | Slack API | 1 msg/s | Queue + batch |
| Street Sweeper | Check duration | 1 sweep/min | Parallel checks |

---

## Failure Recovery Procedures

### Building Unhealthy

1. Check Street Sweeper: `python -m streetsweeper sweep quick`
2. Review logs: `~/.autonomous/paradise-city/logs/`
3. Restart building (if daemon): `launchctl unload/load`
4. Escalate via Postal if manual intervention needed

### Governor Budget Exhausted

1. Check status: `python -m controltower.governor status`
2. Add budget (if approved): `python -m controltower.governor add-budget 10.0`
3. Switch to Ollama-only mode for non-critical tasks

### Database Corruption

1. Stop all buildings using the DB
2. Backup corrupt file: `cp db.db db.db.corrupt.$(date +%s)`
3. Restore from backup: `cp db.db.backup db.db`
4. Verify with: `sqlite3 db.db "PRAGMA integrity_check;"`

---

## Related Documents

- [OVERVIEW.md](./OVERVIEW.md) - System architecture
- [SECURITY.md](./SECURITY.md) - Security architecture
- `*/PROTOCOL.md` - Per-building protocols
- `docs/buildings/*.md` - Detailed building docs
