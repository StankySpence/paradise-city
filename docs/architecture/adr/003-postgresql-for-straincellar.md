# ADR 003: PostgreSQL for Straincellar

**Status:** Proposed  
**Date:** 2026-02-16  
**Deciders:** Architecture Team  

---

## Context

Straincellar is the data persistence layer for structured data (distinct from Memory/Cognee which handles embeddings). Currently using SQLite, we need to evaluate database options for scaling.

### Current State

Straincellar currently uses SQLite for:
- Project registry
- Ticket tracking
- Agent registry
- Feedback storage
- Trust levels

### Requirements

1. **Single-host operation** - Primary deployment is single-node
2. **Future scalability** - Path to multi-host if needed
3. **Reliability** - Data integrity is critical
4. **Query complexity** - Joins across tables
5. **Operational simplicity** - Easy backup/restore

---

## Options

### Option A: SQLite (Current)

Continue using SQLite with WAL mode.

**Pros:**
- Zero setup
- Single file backup
- No network dependency
- Excellent for single-host
- Zero configuration

**Cons:**
- Single writer bottleneck
- No replication
- Limited concurrency
- Hard to scale beyond one host

### Option B: PostgreSQL (Proposed)

Migrate to PostgreSQL for structured data.

**Pros:**
- Excellent concurrency
- Replication ready
- Rich query capabilities
- Industry standard
- Cognee already supports it

**Cons:**
- Requires PostgreSQL server
- More complex setup
- Network dependency
- Overkill for current scale

### Option C: Hybrid (Recommended)

Use SQLite for single-host, PostgreSQL for multi-host.

**Pros:**
- Simple for personal use
- Scalable for growth
- Abstracted storage layer
- Incremental migration

**Cons:**
- Two code paths to maintain
- Testing complexity

---

## Decision

We propose **Option C: Hybrid** with the following strategy:

### Phase 1: SQLite (Current)

- Continue with SQLite for single-host deployments
- Optimize with WAL mode
- Document limits (1000 agents, 10K events/min)

### Phase 2: Abstract Storage Layer

```python
# paradise/storage/__init__.py
class Storage:
    """Abstract storage backend."""
    
    def __init__(self, backend: str = "sqlite"):
        if backend == "sqlite":
            self._impl = SQLiteStorage()
        elif backend == "postgresql":
            self._impl = PostgreSQLStorage()
    
    def query(self, sql: str, params: dict) -> list:
        return self._impl.query(sql, params)
```

### Phase 3: PostgreSQL Migration

When needed:
1. Add PostgreSQL option to config
2. Migration script: SQLite → PostgreSQL
3. Gradual rollout

---

## Straincellar Schema

```sql
-- Core tables for Straincellar

CREATE TABLE projects (
    id UUID PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    path VARCHAR(512) NOT NULL,
    status VARCHAR(50) DEFAULT 'active',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE tickets (
    id VARCHAR(50) PRIMARY KEY,
    project_id UUID REFERENCES projects(id),
    directive_id VARCHAR(50),
    description TEXT,
    priority VARCHAR(10),
    status VARCHAR(50) DEFAULT 'pending',
    cost_estimate DECIMAL(10,4),
    actual_cost DECIMAL(10,4),
    created_at TIMESTAMP DEFAULT NOW(),
    completed_at TIMESTAMP
);

CREATE TABLE agents (
    id VARCHAR(50) PRIMARY KEY,
    ticket_id VARCHAR(50) REFERENCES tickets(id),
    building VARCHAR(50),
    trust_level INTEGER DEFAULT 0,
    spawned_at TIMESTAMP DEFAULT NOW(),
    completed_at TIMESTAMP
);

CREATE TABLE feedback (
    id UUID PRIMARY KEY,
    agent_id VARCHAR(50) REFERENCES agents(id),
    outcome VARCHAR(50),
    quality_score INTEGER,
    learnings TEXT,
    recorded_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for common queries
CREATE INDEX idx_tickets_status ON tickets(status);
CREATE INDEX idx_tickets_project ON tickets(project_id);
CREATE INDEX idx_agents_building ON agents(building);
CREATE INDEX idx_feedback_agent ON feedback(agent_id);
```

---

## Consequences

### Positive

- Clear migration path
- No immediate disruption
- Future-proofed for scaling
- Can test PostgreSQL without commitment

### Negative

- Maintenance of two backends
- Testing matrix expansion
- Slightly more complex code

### Mitigations

- Storage layer well-tested
- SQLite remains default
- PostgreSQL opt-in only

---

## Implementation Plan

### Step 1: Abstraction Layer

```python
# straincellar/storage.py
from abc import ABC, abstractmethod

class StorageBackend(ABC):
    @abstractmethod
    def execute(self, query: str, params: dict) -> list:
        pass
    
    @abstractmethod
    def transaction(self):
        pass

class SQLiteBackend(StorageBackend):
    def __init__(self, path: str):
        self._conn = sqlite3.connect(path)
        self._conn.execute("PRAGMA journal_mode=WAL")
```

### Step 2: Configuration

```yaml
# config/storage.yaml
storage:
  backend: sqlite  # or postgresql
  
  sqlite:
    path: ~/.autonomous/paradise-city/straincellar.db
    
  postgresql:
    url: ${DATABASE_URL}
    pool_size: 10
```

### Step 3: Migration Script

```python
# scripts/migrate_to_postgres.py
def migrate():
    sqlite = SQLiteBackend("~/.autonomous/paradise-city/straincellar.db")
    postgres = PostgreSQLBackend(os.environ["DATABASE_URL"])
    
    for table in TABLES:
        rows = sqlite.execute(f"SELECT * FROM {table}")
        postgres.execute(f"INSERT INTO {table} VALUES ...", rows)
```

---

## When to Migrate

| Trigger | Action |
|---------|--------|
| > 1000 concurrent agents | Evaluate PostgreSQL |
| > $100/day API budget | Rate limits suggest scale |
| Multi-host deployment | PostgreSQL required |
| SQLite corruption | Migrate for reliability |

---

## References

- [SCALING.md](../SCALING.md) - Database scaling options
- Cognee PostgreSQL documentation
