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

*"Those who cannot remember the past are condemned to repeat it."*
