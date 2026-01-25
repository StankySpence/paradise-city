# Memory Protocol

Cross-Session Knowledge Management via Cognee.

## Concept

Memory is Paradise City's **knowledge persistence building**. It stores learnings, patterns, and decisions across sessions using Cognee's graph+vector hybrid architecture. Memory enables buildings to recall past experiences and improve over time.

## Terminology

| Term | Description |
|------|-------------|
| **memory** | A stored piece of knowledge |
| **entry** | A single memory record with content and metadata |
| **feedback** | Quality signal to improve retrieval |
| **sync** | Batch indexing to Cognee for enhanced search |

## Architecture

```
                    ┌─────────────────────────────────────────┐
                    │              MEMORY (Cognee)            │
                    ├─────────────────────────────────────────┤
                    │                                         │
                    │  ┌─────────────┐    ┌─────────────┐    │
                    │  │ Local Cache │◄──►│   Cognee    │    │
                    │  │  (fast)     │    │ (graph+vec) │    │
                    │  └─────────────┘    └─────────────┘    │
                    │                                         │
                    │  Features:                              │
                    │  ├── Semantic search                    │
                    │  ├── Entity relationships               │
                    │  ├── Feedback loops                     │
                    │  └── 0.93 HotPotQA benchmark           │
                    │                                         │
                    │  Ollama-native (LOCAL · FREE)           │
                    └─────────────────────────────────────────┘
```

## Interface

### Core Operations

```python
from memory import CogneeMemory

memory = CogneeMemory()

# Store a learning
memory_id = memory.add(
    "FastAPI routes must be ordered static-before-dynamic",
    metadata={"source": "factory", "building": "repairshop"}
)

# Search for relevant memories
results = memory.search("route ordering", limit=5)

# Provide feedback to improve retrieval
memory.feedback(memory_id, quality=0.9)

# Get recent memories
recent = memory.recent(limit=3)

# Get statistics
stats = memory.stats()
```

### Data Flow

```
Factory learns something
        │
        ▼
    memory.add()
        │
        ├──► Local cache (instant)
        │
        └──► Cognee index (periodic sync)

Later, another session:
        │
        ▼
    memory.search()
        │
        ├──► Cache search (fast, keyword)
        │
        └──► Cognee search (semantic, relationships)
```

## Integration with Buildings

### Who Uses Memory

| Building | Usage |
|----------|-------|
| **Factory** | Store execution patterns, recipe improvements |
| **Repair Shop** | Store diagnostic patterns, fix recipes |
| **Library** | Store research synthesis, best practices |
| **Lab** | Store experiment results, discovery insights |
| **Control Tower** | Store decision rationale, routing patterns |
| **Infrastructure** | Learning loop captures outcomes here |

### Adding Memories

Buildings add memories when they learn something:

```python
# From Factory after completing a ticket
memory.add(
    "OAuth implementation requires 3 phases: setup, flow, test",
    metadata={
        "source": "factory",
        "ticket_id": "TICKET-001",
        "building": "factory"
    }
)

# From Repair Shop after fixing a bug
memory.add(
    "Route ordering bug: static paths must precede dynamic",
    metadata={
        "source": "repairshop",
        "case_id": "CASE-042",
        "building": "repairshop"
    }
)
```

### Searching Memories

Buildings search for relevant past knowledge:

```python
# Before starting a new ticket
relevant = memory.search("OAuth implementation")
for r in relevant:
    print(f"Past learning: {r['content']}")

# For briefing assembly
patterns = memory.search("authentication patterns", limit=3)
```

## Data Storage

### Local Cache
- Path: `~/.autonomous/paradise-city/memory/recent_cache.json`
- Content: Last 100 memories (fast access)
- Format: JSON array of entries

### Cognee Store
- Path: `~/.autonomous/paradise-city/memory/cognee/`
- Content: Graph + vector embeddings
- Sync: Periodic batch indexing via `sync_to_cognee()`

## Quality Improvement

Memory uses feedback loops to improve retrieval:

```python
# User found result helpful
memory.feedback(result_id, quality=1.0)  # Perfect

# User found result somewhat relevant
memory.feedback(result_id, quality=0.7)

# User found result irrelevant
memory.feedback(result_id, quality=0.0)
```

Higher quality scores boost search ranking.

## Commands

### CLI Operations

```bash
# Add a memory
python memory/cli.py add "learned that X" --source factory

# Search memories
python memory/cli.py search "pattern matching"

# View recent memories
python memory/cli.py recent

# Get statistics
python memory/cli.py stats

# Sync to Cognee (run periodically)
python memory/cli.py sync
```

## Files

```
memory/
├── PROTOCOL.md          # This file
├── memory.py            # CogneeMemory wrapper
├── config.py            # Cognee configuration (Ollama)
├── cli.py               # Command-line interface
└── cartographer.py      # Memory structure visualization

~/.autonomous/paradise-city/memory/
├── recent_cache.json    # Fast-access cache
└── cognee/              # Cognee graph+vector store
```

## Principles

1. **Local-first** - Ollama embeddings, no cloud dependency
2. **Fast access** - Local cache for immediate retrieval
3. **Continuous improvement** - Feedback loops enhance quality
4. **Cross-building** - All buildings share one memory
5. **Privacy-safe** - Sensitive data stays local

## Cognee vs Tesseract

Memory uses **Cognee**, not Tesseract:

| Feature | Cognee | Tesseract (deprecated) |
|---------|--------|------------------------|
| Architecture | Graph + Vector | Vector only |
| Relationships | Entity discovery | None |
| Benchmark | 0.93 HotPotQA | N/A |
| Status | **ACTIVE** | Deprecated |

---

## Expert Patterns

### Ontology Design
Structure memories in domains:
```
Memory Ontology
├── Patterns (how to do things)
├── Decisions (why we chose X)
├── Errors (what went wrong)
├── Insights (discovered truths)
└── Context (background info)
```

### RAG Patterns
Retrieval-Augmented Generation best practices:
1. **Query expansion:** Expand "auth" to "authentication, login, OAuth, session"
2. **Hybrid search:** Combine keyword (fast) + semantic (relevant)
3. **Reranking:** Score top-N results with cross-encoder
4. **Context windowing:** Include surrounding memories for coherence

### Feedback Loops
```
Search Query → Results → User Feedback
      │                       │
      │                       ▼
      │               Adjust Rankings
      │                       │
      └───────────────────────┘
```

### Knowledge Decay
Not all memories are equally fresh:
```python
effective_score = base_score * decay_factor(age) * feedback_boost
decay_factor = 0.95 ** (days_since_creation)
```

---

## Decision Trees

### Memory Type Classification
```
New content received
    │
    ├─ Is it a how-to? ────────► Pattern
    │
    ├─ Is it a choice rationale? ► Decision
    │
    ├─ Is it a failure report? ─► Error
    │
    ├─ Is it a discovery? ─────► Insight
    │
    └─ Default ────────────────► Context
```

### Search Strategy Selection
```
Query received
    │
    ├─ Exact match needed? ────► Keyword search only
    │
    ├─ Conceptual match? ──────► Semantic search only
    │
    ├─ Exploratory? ───────────► Hybrid (keyword + semantic)
    │
    └─ High precision needed? ─► Hybrid + reranking
```

---

## Anti-Patterns

| Anti-Pattern | Why It's Bad | Fix |
|--------------|--------------|-----|
| **Memory bloat** | Too many low-quality entries | Prune low-feedback memories |
| **Stale knowledge** | Outdated info misleads | Apply decay, allow updates |
| **Over-retrieval** | Too many results = noise | Limit to top-5, rerank |
| **No feedback** | Can't improve retrieval | Always capture quality signals |

---

## Observability

### Metrics to Track
- **Search latency:** p50, p95, p99
- **Cache hit rate:** Local cache effectiveness
- **Feedback distribution:** Quality scores over time
- **Memory growth rate:** Entries added per day

### Quality Indicators
| Metric | Good | Concerning |
|--------|------|------------|
| Avg feedback | > 0.7 | < 0.5 |
| Cache hit rate | > 60% | < 30% |
| Search latency p95 | < 500ms | > 2s |

---

## Recovery Playbooks

### Cognee Unavailable
1. Continue with local cache only
2. Log degraded mode
3. Queue adds for later sync
4. Alert if cache is stale (> 24h)

### Search Returns Garbage
1. Check embedding model health
2. Verify Cognee index not corrupted
3. Fall back to keyword-only search
4. Rebuild index if persistent

### Memory Corruption
1. Identify corrupted entries via validation
2. Remove invalid entries from cache
3. Trigger Cognee re-sync
4. Restore from backup if needed

### Feedback Loop Broken
1. Check feedback endpoint health
2. Review recent feedback (all zeros? all ones?)
3. Reset ranking weights if corrupted
4. Re-enable feedback collection

---

*"Those who cannot remember the past are condemned to repeat it."*
