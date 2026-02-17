# Paradise City Scaling Architecture

**Version:** 1.0.0  
**Last Updated:** 2026-02-16  

---

## Scaling Philosophy

Paradise City is designed as a **single-node system** with clear scaling paths. The architecture prioritizes:

1. **Simplicity over scale** - Works well on a single machine
2. **Horizontal agent scaling** - Multiple agents, same node
3. **Vertical resource scaling** - Bigger machines, same code
4. **Clear boundaries** - Know when to split

---

## Horizontal Scaling Options

### 1. Agent Replication

The primary scaling mechanism is **more agents**, not more nodes.

```
┌─────────────────────────────────────────────────────────────────┐
│                    SINGLE HOST (Current)                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │   Agent 1   │  │   Agent 2   │  │   Agent 3   │             │
│  │   (Sonnet)  │  │   (Sonnet)  │  │   (Ollama)  │             │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘             │
│         │                │                │                    │
│         └────────────────┴────────────────┘                    │
│                          │                                     │
│                    ┌─────┴─────┐                               │
│                    │ Governor  │  ← Budget gatekeeper          │
│                    │ (SQLite)  │                               │
│                    └───────────┘                               │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

**Scaling Factors:**
- Budget limits concurrent agents
- SQLite can handle 100s of agents
- Memory is main constraint

### 2. Swarm Execution

Parallel execution via `immigration.swarm_engine`:

```python
from immigration.swarm_engine import run_swarm

# Launch 5 parallel agents
results = run_swarm(
    profile="audit",
    input="review code",
    count=5
)
```

**Benefits:**
- Linear speedup for parallelizable tasks
- Cost remains similar (same total tokens)
- Automatic result aggregation

**Limitations:**
- Shared SQLite for coordination
- Memory-bound (all agents on same host)

### 3. Multi-Process Workers

Factory daemon spawns multiple worker processes:

```python
# factory/daemon.py
MAX_CONCURRENT_WORKERS = 5  # Configurable

# Each worker is a separate process
# Governor controls total concurrent
```

---

## Building Replication

### Stateless Buildings

These can be replicated across processes:

| Building | State | Replication |
|----------|-------|-------------|
| Port | None | Unlimited |
| Customs | Config | Read-only replicas |
| Embassy | Connection pool | Per-process instance |
| Immigration | Registry | SQLite serialization |

### Stateful Buildings

These require coordination:

| Building | State | Coordination |
|----------|-------|--------------|
| Control Tower | Governor DB | SQLite WAL mode |
| Factory | Ticket files | File locking |
| Memory | Cognee DB | Single writer |
| Postal | Message queues | SQLite queue |

---

## Load Balancing

### Current: Static Assignment

```python
# Governor allocates based on budget, not load
approved, msg = governor.request_spawn(
    building="factory",
    cost=0.10,
    agent_type="worker"
)
```

### Future: Work Queue

```python
# Planned: Central work queue
from controltower.queue import WorkQueue

queue = WorkQueue()
queue.submit(task)

# Workers pull from queue
# Natural load balancing
```

### Model Tier Load Balancing

Customs already balances across providers:

```python
from customs.routing import TierRouter

router = TierRouter()
# Falls back through providers:
# 1. Ollama (local, free)
# 2. Anthropic (cloud, paid)
# 3. Google (cloud, backup)
```

---

## Database Scaling

### SQLite (Current)

**Suitable for:**
- Single host
- < 1000 agents
- < 10k events/minute

**Optimizations:**
```python
# WAL mode for better concurrency
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
```

### PostgreSQL (Future Path)

When to migrate:
- Multiple hosts
- > 1000 concurrent agents
- Need for replication

**Migration Plan:**

```python
# Phase 1: Abstract storage
from paradise.storage import Storage
storage = Storage()  # SQLite or PostgreSQL

# Phase 2: PostgreSQL option
storage = Storage(backend="postgresql", url="...")

# Phase 3: Migration
# 1. Dump SQLite
# 2. Load PostgreSQL
# 3. Update config
# 4. Restart
```

### Cognee (Memory)

Already supports PostgreSQL:

```python
# memory/config.py
COGNEE_BACKEND = "postgresql"  # or "sqlite"
COGNEE_URL = "postgresql://..."
```

---

## Resource Scaling

### Memory Scaling

| Component | Base | Per Agent | Formula |
|-----------|------|-----------|---------|
| Python runtime | 100MB | - | Fixed |
| Ollama (if local) | 4GB | +2GB | Per loaded model |
| Cognee embeddings | 500MB | +50MB | Per 1000 memories |
| Agent processes | - | +100MB | Per concurrent agent |

**Example:**
```
Base: 100MB
Ollama (3 models): 12GB
Cognee: 500MB
10 agents: 1GB
Total: ~14GB
```

### CPU Scaling

| Workload | Threads | Notes |
|----------|---------|-------|
| Ollama inference | GPU/Metal | Offload to GPU |
| Agent execution | 1 per agent | Python GIL |
| Street Sweeper | 1 | Background |
| Radar | 1 | Background |

**Recommendation:**
- 4+ cores for base system
- 8+ cores for heavy workloads
- GPU for Ollama (optional)

### Storage Scaling

| Data Type | Growth Rate | Retention |
|-----------|-------------|-----------|
| Tickets | ~1MB/day | Archive after 30d |
| Events | ~10MB/day | Rotate after 90d |
| Memories | ~1MB/1000 | FSRS decay |
| Logs | ~50MB/day | Rotate daily |

**Storage Planning:**
```
Year 1: ~50GB
Year 2: ~100GB
Year 3: ~150GB
```

---

## Network Scaling

### Current: Single Host

All communication is local:
- File-based (tickets, state)
- SQLite (databases)
- Socket/Queue (inter-process)

### Future: Multi-Host

```
┌─────────────────────────────────────────────────────────────────┐
│                    MULTI-HOST (Future)                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────┐      ┌──────────────┐      ┌──────────────┐  │
│  │    Host 1    │◄────►│    Host 2    │◄────►│    Host 3    │  │
│  │  (Control)   │      │  (Factory)   │      │   (Memory)   │  │
│  │              │      │              │      │              │  │
│  │ - Governor   │      │ - Workers    │      │ - Cognee     │  │
│  │ - Registry   │      │ - Daemon     │      │ - Embeddings │  │
│  │ - Radar      │      │              │      │              │  │
│  └──────────────┘      └──────────────┘      └──────────────┘  │
│                                                                 │
│  Communication:                                                 │
│  - Redis (queue)                                                │
│  - PostgreSQL (state)                                           │
│  - gRPC (inter-service)                                         │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

**When to Consider:**
- > 1000 concurrent agents
- > $100/day API budget (rate limits)
- Need for geographic distribution

---

## Caching Strategy

### Application-Level Caching

| Cache | TTL | Invalidation |
|-------|-----|--------------|
| Model list | 1 hour | Manual |
| Routing rules | 5 min | File watch |
| Charter files | 10 min | File watch |
| Embeddings | Forever | Version key |

### Implementation

```python
from functools import lru_cache

@lru_cache(maxsize=100)
def get_model_config(tier: str) -> dict:
    """Cached model configuration."""
    return load_from_file(tier)
```

---

## Performance Tuning

### SQLite Performance

```sql
-- PRAGMAs for performance
PRAGMA journal_mode=WAL;        -- Better concurrency
PRAGMA synchronous=NORMAL;      -- Speed over durability
PRAGMA cache_size=10000;        -- 40MB cache
PRAGMA temp_store=MEMORY;       -- Temp tables in memory
PRAGMA mmap_size=30000000000;   -- Memory-mapped I/O
```

### Ollama Performance

```yaml
# ollama config
num_gpu: 1              # Use GPU if available
num_thread: 8           # CPU threads
batch_size: 512         # Inference batch
```

### Python Performance

```python
# Use uvloop for async
import uvloop
uvloop.install()

# Process pool for CPU work
from concurrent.futures import ProcessPoolExecutor
executor = ProcessPoolExecutor(max_workers=4)
```

---

## Monitoring Scale

### Metrics to Track

| Metric | Warning | Critical |
|--------|---------|----------|
| Governor budget % | > 75% | > 90% |
| Active agents | > 20 | > 50 |
| SQLite connections | > 50 | > 100 |
| Memory usage | > 80% | > 95% |
| Disk usage | > 80% | > 95% |

### Scaling Alerts

```python
# alerts/scaling.py
def check_scale():
    if governor.remaining_percent < 10:
        alert("Budget critical - stop non-essential work")
    
    if psutil.virtual_memory().percent > 90:
        alert("Memory critical - reduce agent count")
    
    if get_active_agents() > 50:
        alert("Agent count high - consider multi-host")
```

---

## Cost Scaling

### Budget Planning

| Scale | Daily Budget | Monthly | Notes |
|-------|--------------|---------|-------|
| Personal | $5-10 | $150-300 | Current target |
| Team | $25-50 | $750-1500 | 3-5 users |
| Org | $100-500 | $3k-15k | Many agents |

### Cost Optimization

1. **Ollama-first policy** - Use local inference when possible
2. **Tier routing** - Fast tier for simple tasks
3. **Caching** - Cache embeddings and model configs
4. **Batching** - Group similar requests

---

## Migration Paths

### Phase 1: Single Host Optimization

**Current state - optimize:**
- [ ] SQLite WAL mode
- [ ] Ollama GPU acceleration
- [ ] Agent pool tuning
- [ ] Cache implementation

### Phase 2: Vertical Scaling

**Bigger machine:**
- [ ] More RAM (32GB+)
- [ ] More cores (16+)
- [ ] GPU for Ollama
- [ ] NVMe storage

### Phase 3: Horizontal (Future)

**Multiple hosts:**
- [ ] PostgreSQL migration
- [ ] Redis queue
- [ ] Service discovery
- [ ] Load balancer

---

## Related Documents

- [OVERVIEW.md](./OVERVIEW.md) - System architecture
- [BUILDINGS.md](./BUILDINGS.md) - Building details
- [DEPLOYMENT.md](./DEPLOYMENT.md) - Deployment guide
