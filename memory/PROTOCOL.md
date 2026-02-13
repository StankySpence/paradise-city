# Memory Protocol v2

Cross-Session Knowledge Management with FSRS-6 Spaced Repetition.

## Status

| Field | Value |
|-------|-------|
| **Operational State** | Active |
| **Completion** | 100% |
| **Last Updated** | 2026-02-13 |
| **Known Issues** | None |

## Concept

Memory is Paradise City's **knowledge persistence building**. It stores learnings, patterns, and decisions across sessions with biologically-inspired memory dynamics. Memories fade over time unless reinforced through retrieval, mimicking human memory.

## What's New in v2

| Feature | v1 | v2 |
|---------|----|----|
| Storage | JSON cache | SQLite + FTS5 |
| Decay | Simple time-based | FSRS-6 spaced repetition |
| Deduplication | None | Prediction Error Gating |
| Search | Keyword only | Hybrid (BM25 + semantic + RRF) |
| Intentions | None | Prospective memory triggers |
| Context | None | Encoding specificity boosting |
| Scale | ~100 entries | 1000+ entries |

## Terminology

| Term | Description |
|------|-------------|
| **memory** | A stored piece of knowledge with decay parameters |
| **retrievability** | Probability of recall (0.0-1.0), decays over time |
| **stability** | How long a memory resists forgetting (days) |
| **review** | Reinforcement that boosts stability |
| **intention** | Prospective memory: something to remember to do |
| **trigger** | Time, context, or event that activates an intention |

## Memory States

```
                     ┌─────────────────────────────────────────────┐
                     │              MEMORY LIFECYCLE               │
                     ├─────────────────────────────────────────────┤
                     │                                             │
                     │   ACTIVE (R > 0.5)                          │
                     │   ↓ time passes, no review                  │
                     │   DORMANT (R 0.1-0.5)                       │
                     │   ↓ continues to decay                      │
                     │   SILENT (R < 0.1)                          │
                     │   ↓ never accessed                          │
                     │   UNAVAILABLE (archived)                    │
                     │                                             │
                     │   Review at any state → boost R, return     │
                     │   to ACTIVE with higher stability           │
                     │                                             │
                     └─────────────────────────────────────────────┘
```

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         MEMORY v2                                   │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │   Storage    │  │  FSRS-6      │  │   Hybrid     │              │
│  │ SQLite+FTS5  │  │   Decay      │  │   Search     │              │
│  └──────────────┘  └──────────────┘  └──────────────┘              │
│                                                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │    Smart     │  │  Prospective │  │   Context    │              │
│  │  Ingestion   │  │   Memory     │  │  Matching    │              │
│  └──────────────┘  └──────────────┘  └──────────────┘              │
│                                                                     │
│  Ollama-native (LOCAL - FREE) · nomic-embed-text (768d)            │
└─────────────────────────────────────────────────────────────────────┘
```

## Interface

### Quick Start

```python
from memory import Memory

m = Memory()

# Add memories (smart deduplication handles duplicates)
m.add("FastAPI routes need static before dynamic", metadata={"source": "session"})

# Search (hybrid by default: BM25 + semantic + RRF fusion)
results = m.search("route ordering", limit=5)

# Spaced repetition
due = m.get_due()  # Memories needing review
m.review(memory_id, rating=3)  # 1=Again, 2=Hard, 3=Good, 4=Easy

# Prospective memory (intentions)
m.intend("Review auth module", due="tomorrow")
triggered = m.check_intentions()
```

### Core Operations

```python
from memory import Memory

m = Memory()

# Add with automatic deduplication
# >0.92 similarity → reinforce existing
# 0.75-0.92 similarity → merge content
# <0.75 similarity → create new
memory_id = m.add(
    "OAuth implementation requires 3 phases",
    metadata={"source": "factory", "building": "factory"},
    context={"project": "weed-app"}  # For encoding specificity
)

# Get a specific memory
memory = m.get(memory_id)

# Delete a memory
m.delete(memory_id)

# Recent memories
recent = m.recent(limit=10)
```

### Search Operations

```python
# Hybrid search (default) - BM25 + semantic + RRF fusion
results = m.search("authentication patterns", limit=5)

# Keyword-only search (faster)
results = m.search("OAuth", mode="keyword")

# Semantic-only search (conceptual matching)
results = m.search("login flow", mode="semantic")

# Context-boosted search (encoding specificity)
results = m.search(
    "route ordering",
    context={"project": "weed-app"}  # Boosts matches with same context
)

# Include dormant memories
results = m.search("old patterns", include_dormant=True)
```

### Spaced Repetition (FSRS-6)

```python
# Get memories due for review
due_memories = m.get_due(limit=10)

# Review a memory (reinforces it)
# Ratings: 1=Again, 2=Hard, 3=Good, 4=Easy
result = m.review(memory_id, rating=3)
print(f"Next review in {result['interval_days']} days")

# Update decay for all memories (call periodically)
updated_count = m.update_decay()

# Forecast upcoming reviews
forecast = m.review_forecast(days=7)
# Returns: {"2026-01-26": 3, "2026-01-27": 5, ...}
```

### Prospective Memory (Intentions)

```python
# Set intention with time trigger
m.intend("Refactor auth module", due="tomorrow")
m.intend("Update tests", due="2026-02-01")
m.intend("Review PR", due="in 2 hours")

# Set intention with context trigger
m.intend(
    "Check error handling",
    context={"project": "weed-app"}  # Triggers when this context is active
)

# Set intention with event trigger
m.intend("Celebrate!", event="build_success")

# Check for triggered intentions
triggered = m.check_intentions()
triggered = m.check_intentions(context={"project": "weed-app"})
triggered = m.check_intentions(event="build_success")

# Manage intentions
m.complete_intention(intention_id)
m.snooze_intention(intention_id, until="tomorrow")
pending = m.list_intentions(status="pending")
```

### Statistics and Health

```python
# Get comprehensive stats
stats = m.stats()
# Returns: total_memories, state_counts, due_for_review, avg_retrievability, etc.

# Check system health
health = m.health()
# Returns: status, issues, storage health, search health

# Maintenance
m.rebuild_fts()  # Rebuild full-text search index
m.vacuum()       # Compact database
```

## CLI Commands

```bash
# Core operations
python -m memory.cli add "learned that X" --source factory
python -m memory.cli search "pattern matching"
python -m memory.cli recent
python -m memory.cli stats

# Spaced repetition
python -m memory.cli due                    # Show memories needing review
python -m memory.cli review <id> --rating 3 # Review a memory
python -m memory.cli forecast               # Show upcoming reviews

# Intentions
python -m memory.cli intend "Review auth" --due tomorrow
python -m memory.cli intend "Check tests" --context '{"project": "weed-app"}'
python -m memory.cli intentions             # List pending
python -m memory.cli check-intentions       # Check for triggered
python -m memory.cli complete <id>          # Mark completed

# Maintenance
python -m memory.cli health                 # System health check
python -m memory.cli migrate                # Migrate v1 → v2
python -m memory.cli vacuum                 # Compact database
```

## Migration from v1

```bash
# Preview migration
python -m memory.cli migrate --dry-run

# Full migration
python -m memory.cli migrate

# Fast migration (skip embedding generation)
python -m memory.cli migrate --skip-embeddings
```

Migration converts:
- `recent_cache.json` → SQLite memories table
- Quality scores → FSRS initial stability
- Preserves all metadata

## Data Storage

```
~/.autonomous/paradise-city/memory/
├── memory.db          # SQLite database (memories + intentions)
├── memory.db-journal  # WAL journal
└── embeddings_cache.json  # Cached Ollama embeddings
```

### Database Schema

```sql
-- Memories table
CREATE TABLE memories (
    id TEXT PRIMARY KEY,
    content TEXT NOT NULL,
    metadata TEXT,  -- JSON
    embedding BLOB,  -- 768-dim float array
    created_at TEXT,
    updated_at TEXT,
    due_date TEXT,
    stability REAL DEFAULT 1.0,
    difficulty REAL DEFAULT 0.3,
    retrievability REAL DEFAULT 1.0,
    state TEXT DEFAULT 'active',
    review_count INTEGER DEFAULT 0,
    last_review TEXT
);

-- FTS5 for keyword search
CREATE VIRTUAL TABLE memories_fts USING fts5(content, content=memories);

-- Intentions table
CREATE TABLE intentions (
    id TEXT PRIMARY KEY,
    content TEXT NOT NULL,
    created_at TEXT,
    due_date TEXT,
    due_context TEXT,  -- JSON
    due_event TEXT,
    status TEXT DEFAULT 'pending',
    snooze_until TEXT,
    related_memory_id TEXT
);
```

## Integration with Buildings

### Who Uses Memory

| Building | Usage |
|----------|-------|
| **Factory** | Store execution patterns, recipe improvements |
| **Repair Shop** | Store diagnostic patterns, fix recipes |
| **Library** | Store research synthesis, best practices |
| **R&D** | Store experiment results, discovery insights |
| **Control Tower** | Store decision rationale, routing patterns |
| **Infrastructure** | Learning loop captures outcomes here |

### Example: Factory Learning Loop

```python
from memory import Memory

m = Memory()

# After completing a ticket
m.add(
    "OAuth requires: 1) setup OIDC provider 2) implement flow 3) test tokens",
    metadata={"source": "factory", "ticket_id": "TICKET-001"},
    context={"project": "weed-app", "domain": "auth"}
)

# Set reminder for follow-up
m.intend(
    "Verify OAuth tokens expire correctly",
    due="next week",
    context={"project": "weed-app"}
)

# Later, before starting similar work
relevant = m.search("OAuth implementation", context={"project": "weed-app"})
for r in relevant:
    print(f"Past learning (R={r['retrievability']:.2f}): {r['content']}")
```

## FSRS-6 Algorithm

The Free Spaced Repetition Scheduler (FSRS-6) models memory decay:

```
Retrievability: R(t) = (1 + t/(9*S))^(-1)

Where:
  t = time since last review (days)
  S = stability (days until R drops to 0.9)

Rating effects on stability:
  1 (Again) → S *= 0.5   # Forgot, reset
  2 (Hard)  → S *= 0.8   # Struggled
  3 (Good)  → S *= 2.5   # Normal recall
  4 (Easy)  → S *= 4.0   # Effortless recall
```

## Smart Ingestion (Prediction Error Gating)

New content is compared to existing memories:

```
Similarity ≥ 0.92 → REINFORCE (boost FSRS, same content)
Similarity 0.75-0.92 → UPDATE (merge content, refresh)
Similarity < 0.75 → CREATE (new memory)
```

This prevents duplicate memories while reinforcing important patterns.

## Hybrid Search (RRF)

Reciprocal Rank Fusion combines multiple search strategies:

```python
# BM25 keyword search → ranks
# Semantic embedding search → ranks
# Combined score = Σ 1/(k + rank_i) where k=60
```

Result: Best of both exact matching and conceptual similarity.

## Files

```
memory/
├── PROTOCOL.md              # This file
├── __init__.py              # v2 exports + v1 compatibility
├── v2.py                    # Unified Memory class
├── cli.py                   # Command-line interface
├── migration.py             # v1 → v2 migration script
├── config.py                # Legacy v1 config
├── memory.py                # Legacy CogneeMemory (v1)
├── resilience.py            # Legacy ResilientMemory (v1)
│
├── core/
│   ├── __init__.py
│   ├── config.py            # Ollama configuration
│   ├── entry.py             # MemoryEntry dataclass
│   └── storage.py           # SQLite + FTS5 backend
│
├── decay/
│   ├── __init__.py
│   ├── fsrs.py              # FSRS-6 algorithm
│   └── scheduler.py         # Review scheduling
│
├── ingestion/
│   ├── __init__.py
│   ├── embeddings.py        # Ollama embeddings + cache
│   └── smart_ingest.py      # Prediction Error Gating
│
├── retrieval/
│   ├── __init__.py
│   ├── hybrid.py            # BM25 + semantic + RRF
│   └── context.py           # Encoding specificity
│
└── prospective/
    ├── __init__.py
    ├── intentions.py        # Intentions CRUD
    └── triggers.py          # Time/context/event triggers
```

## Principles

1. **Memories decay** - Unused knowledge fades, just like human memory
2. **Reinforcement strengthens** - Retrieval and review boost stability
3. **Smart deduplication** - Similar content reinforces, doesn't duplicate
4. **Context matters** - Retrieval is boosted in matching contexts
5. **Prospective memory** - Set intentions for future actions
6. **Local-first** - Ollama embeddings, SQLite storage, no cloud dependency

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

### Spaced Repetition Best Practices
1. **Review when due** - Don't let memories drop below R=0.5
2. **Rate honestly** - Accurate ratings improve scheduling
3. **Batch reviews** - Review 5-10 memories per session
4. **Focus on high-value** - Prioritize patterns you use often

### Context Design
```python
# Good: specific, reusable context
context={"project": "weed-app", "domain": "auth", "layer": "api"}

# Bad: too generic
context={"type": "code"}

# Bad: too specific (won't match)
context={"file": "auth.py", "line": 42, "timestamp": "..."}
```

### Intention Patterns
```python
# Time-based: scheduled reminders
m.intend("Weekly code review", due="next monday")

# Context-based: when entering a domain
m.intend("Check test coverage", context={"project": "weed-app"})

# Event-based: after specific events
m.intend("Update changelog", event="release")
```

---

## Anti-Patterns

| Anti-Pattern | Why It's Bad | Fix |
|--------------|--------------|-----|
| **Never reviewing** | Memories decay to useless | Review due memories weekly |
| **Over-adding** | Noise drowns signal | Let deduplication merge similar |
| **Generic context** | No retrieval boost | Use specific, reusable context keys |
| **Ignoring intentions** | Prospective memory wastes | Check intentions at session start |

---

## Observability

### Metrics to Track
- **Retrievability distribution** - How many memories in each state
- **Review velocity** - Reviews per day/week
- **Due queue depth** - How many overdue memories
- **Search latency** - p50, p95 for hybrid search
- **Embedding cache hit rate** - Ollama efficiency

### Quality Indicators
| Metric | Healthy | Concerning |
|--------|---------|------------|
| Avg retrievability | > 0.6 | < 0.4 |
| Overdue count | < 20 | > 50 |
| Search latency p95 | < 500ms | > 2s |
| Active memories % | > 60% | < 30% |

---

## Recovery Playbooks

### Ollama Unavailable
1. Search falls back to keyword-only (FTS5)
2. New memories stored without embeddings
3. Log degraded mode
4. When Ollama returns, regenerate missing embeddings

### High Overdue Count
1. Run `m.update_decay()` to refresh retrievability
2. Review most critical memories first (by metadata)
3. Consider batch archiving very old, low-R memories
4. Schedule regular review sessions

### Database Corruption
1. Run `m.health()` to identify issues
2. Try `m.rebuild_fts()` for FTS problems
3. Run `m.vacuum()` to compact
4. Restore from backup if persistent

### Intention Storm
1. Check `m.list_intentions()` for excessive pending
2. Batch complete or cancel stale intentions
3. Review intention creation patterns
4. Add more specific triggers to reduce false positives

---

*"Memories are not just stored—they live, decay, and strengthen through use."*
