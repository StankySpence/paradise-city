# 📚 Library Building

## Overview

| Attribute | Value |
|-----------|-------|
| **Purpose** | Research, documentation discovery, knowledge synthesis |
| **Metaphor** | A research library with access to vast external knowledge |
| **Status** | Active |
| **Annex** | Factory Annex (R&D) |

The Library provides comprehensive research capabilities for Paradise City, including web search via Brave Search API, MCP tool integration (Perplexity, Firecrawl), result caching, and citation tracking.

---

## Purpose & Responsibilities

### Core Functions

1. **Web Research**
   - Brave Search API integration
   - Multi-backend support (Brave, Perplexity, Firecrawl)
   - Result caching with TTL
   - Citation tracking for sources

2. **Knowledge Synthesis**
   - Compile research from multiple sources
   - Generate summaries with citations
   - Track information freshness

3. **Documentation Discovery**
   - Find relevant documentation for tasks
   - Cache commonly accessed docs
   - Provide quick reference lookups

4. **Citation Management**
   - Track source URLs and metadata
   - Generate formatted citations
   - Support academic-style references

---

## API / Interface

### Python API

```python
from library.research import (
    ResearchEngine, ResearchQuery, ResearchBackend,
    ResearchResult, Citation
)

# Initialize research engine
engine = ResearchEngine()

# Execute research query
result = await engine.research(
    query="Python async best practices",
    backend=ResearchBackend.AUTO,  # Auto-select best backend
    max_results=10,
    freshness="pm",  # Past month
)

# Access results
print(result.content)
print(f"Sources: {len(result.citations)}")
for citation in result.citations:
    print(f"  - {citation.title}: {citation.source}")

# Format with citations
formatted = result.format_with_citations()
```

### CLI Interface

```bash
# Basic research
python -m library.research "Python async patterns"

# Specify backend
python -m library.research "machine learning trends" --backend brave

# Limit results and freshness
python -m library.research "API security" --max-results 5 --freshness pw

# Different backends
python -m library.research "current events" --backend perplexity
python -m library.research "documentation" --backend firecrawl
```

### Direct Research Methods

```python
from library.research import BraveBackend, PerplexityBackend

# Brave Search
brave = BraveBackend()
result = await brave.search(ResearchQuery(
    query="Python 3.12 features",
    max_results=10,
))

# Perplexity via MCP
perplexity = PerplexityBackend()
result = await perplexity.search(ResearchQuery(
    query="Explain quantum computing",
    context="Technical audience",
))
```

---

## Integration Points

### Receives From

| Building | Data | Purpose |
|----------|------|---------|
| **Control Tower** | Research directives | Topics to investigate |
| **Factory** | Research tickets | Questions needing answers |
| **Port** | API access | LLM routing for synthesis |

### Sends To

| Building | Data | Purpose |
|----------|------|---------|
| **Factory** | Research results | Findings for implementation |
| **Museum** | Documentation | Knowledge artifacts |
| **Memory** | Research patterns | Learnings storage |

### Data Flow

```
Research Request
       │
       ▼
┌──────────────┐
│   Library    │
│  (research)  │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│  Backend     │
│ (Brave/etc)  │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│   Result     │
│  + Citations │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│   Cache      │
│  (store)     │
└──────┬───────┘
       │
       ▼
   Requester
```

---

## Example Usage

### Basic Research Flow

```python
import asyncio
from library.research import ResearchEngine, ResearchBackend

async def main():
    engine = ResearchEngine()
    
    # Research a topic
    result = await engine.research(
        query="FastAPI authentication patterns",
        backend=ResearchBackend.AUTO,
        max_results=8,
    )
    
    # Output with citations
    print(result.format_with_citations())
    
    # Access metadata
    print(f"\nQuery time: {result.query_time_ms}ms")
    print(f"Backend used: {result.backend.value}")
    print(f"Cached: {result.cached}")

asyncio.run(main())
```

### Cached Research

```python
from library.research import ResearchEngine

engine = ResearchEngine()

# First call hits the API
result1 = await engine.research("Python dataclasses")
print(f"Cached: {result1.cached}")  # False

# Second call uses cache
result2 = await engine.research("Python dataclasses")
print(f"Cached: {result2.cached}")  # True

# Force fresh search
result3 = await engine.research(
    "Python dataclasses",
    skip_cache=True,
)
```

### Multi-Backend Research

```python
from library.research import ResearchEngine, ResearchBackend

engine = ResearchEngine()

# Try multiple backends for comprehensive results
topics = [
    ("Latest AI developments", ResearchBackend.PERPLEXITY),
    ("Python performance tips", ResearchBackend.BRAVE),
    ("Documentation", ResearchBackend.FIRECRAWL),
]

results = []
for query, backend in topics:
    result = await engine.research(query, backend=backend)
    results.append(result)
```

### Research with Context

```python
from library.research import ResearchQuery

query = ResearchQuery(
    query="async/await patterns",
    context="Building a web framework",
    max_results=5,
    recency_days=30,  # Last 30 days only
)

result = await engine.research_with_query(query)
```

---

## Configuration

### Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `BRAVE_API_KEY` | Brave Search API key | For Brave backend |
| `PERPLEXITY_API_KEY` | Perplexity API key | For Perplexity backend |
| `FIRECRAWL_API_KEY` | Firecrawl API key | For Firecrawl backend |

### Cache Configuration

```python
from library.research import CacheConfig

config = CacheConfig(
    ttl_seconds=3600,  # 1 hour default
    max_entries=1000,
    cache_dir="~/.paradise-city/library/cache",
)

engine = ResearchEngine(cache_config=config)
```

### Backend Selection

| Backend | Cost | Speed | Best For |
|---------|------|-------|----------|
| **Brave** | Free tier available | Fast | General web search |
| **Perplexity** | Paid | Medium | AI-synthesized answers |
| **Firecrawl** | Paid | Medium | Documentation extraction |
| **Auto** | Varies | Varies | Automatic selection |

---

## Research Backends

### Brave Search

```python
from library.research import BraveBackend, ResearchQuery

brave = BraveBackend()

# Web search
result = await brave.search(ResearchQuery(
    query="Python asyncio tutorial",
    max_results=10,
    freshness="pm",  # Past month
))

# Results include:
# - Title and URL for each result
# - Snippet/description
# - Source metadata
```

### Perplexity (via MCP)

```python
from library.research import PerplexityBackend

perplexity = PerplexityBackend()

# AI-powered research with synthesis
result = await perplexity.search(ResearchQuery(
    query="Explain quantum computing to a programmer",
    context="Technical but accessible",
))

# Results include:
# - Synthesized answer
# - Source citations
# - Confidence scoring
```

### Firecrawl (via MCP)

```python
from library.research import FirecrawlBackend

firecrawl = FirecrawlBackend()

# Extract content from documentation
result = await firecrawl.search(ResearchQuery(
    query="https://docs.fastapi.dev",
    max_results=5,
))

# Results include:
# - Extracted page content
# - Structured data
# - Links and metadata
```

---

## Data Types

### ResearchResult

```python
@dataclass
class ResearchResult:
    query: str
    content: str
    backend: ResearchBackend
    citations: List[Citation]
    metadata: Dict[str, Any]
    created_at: datetime
    query_time_ms: Optional[int]
    cached: bool
```

### Citation

```python
@dataclass
class Citation:
    source: str           # URL or source ID
    title: Optional[str]
    author: Optional[str]
    date: Optional[str]
    snippet: Optional[str]
    accessed_at: datetime
```

---

## Citation Format

Research results include formatted citations:

```
Python 3.12 introduces several new features including improved error messages,
per-Interpreter GIL for better parallelism, and type parameter syntax.

---
Sources:
[1] Python 3.12 Release Notes
[2] What's New in Python 3.12
[3] PEP 695 - Type Parameter Syntax
```

---

## Anti-Patterns

| Anti-Pattern | Why Bad | Fix |
|--------------|---------|-----|
| **Research Without Caching** | Redundant API calls, cost | Always use cache |
| **Uncached Repeated Queries** | Waste budget | Check cache first |
| **No Source Tracking** | Unverifiable claims | Always capture citations |
| **Stale Research** | Outdated information | Use freshness filters |
| **Single Backend** | Limited perspective | Use AUTO or multiple backends |

---

## Decision Trees

### Backend Selection
```
Research Request
       │
       ▼
┌─────────────────────┐
│ Backend specified?  │
└──────────┬──────────┘
    Yes    │     No
     ↓     │      ↓
  Use it   │   Auto-select
     │     │      ↓
     │     └─────────────────┐
     │                       ▼
     │              ┌─────────────────┐
     │              │ Need synthesis? │
     │              └────────┬────────┘
     │               Yes     │    No
     │                ↓      │     ↓
     │             Perplexity │  Brave
     │                        │
     └────────────────────────┘
```

---

## Related Documentation

- [Museum](./museum.md) - Documentation and knowledge artifacts
- [Factory](./factory.md) - Uses research for implementation
- [Port](./port.md) - LLM routing for synthesis
- [Memory](./memory.md) - Stores research patterns
