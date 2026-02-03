# Paradise City Assessment Improvements - Swarm Execution Plan

## Overview

Atomic task breakdown for boost mode swarm execution. Each task is:
- **Atomic** - Completes one thing fully
- **File-locked** - No conflicts between parallel agents
- **Validated** - Has explicit verification command
- **Dependency-mapped** - Clear execution order

## Execution Strategy

**Mode**: Boost (10 agents max, GUPP enabled)
**Estimated Duration**: 4-6 hours with parallel execution
**Sequential Phases**: 6 (some tasks within phases can parallelize)

---

## Phase 1: Observability Foundation

### Task 1.1: Create observability module structure
- **Files**: `observability/__init__.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: None
- **Validation**: `python -c "import observability"`

```python
# observability/__init__.py
"""Observability module for Paradise City."""
from .tracer import Tracer, Span, get_tracer
from .exporter import TraceExporter

__all__ = ["Tracer", "Span", "get_tracer", "TraceExporter"]
```

### Task 1.2: Create Span dataclass and Tracer
- **Files**: `observability/tracer.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: None (parallel with 1.1)
- **Validation**: `python -c "from observability.tracer import Tracer, Span, get_tracer; t = get_tracer(); t.start_trace(); print('OK')"`

### Task 1.3: Create TraceExporter
- **Files**: `observability/exporter.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 1.2
- **Validation**: `python -c "from observability.exporter import TraceExporter; e = TraceExporter(); print(e.output_dir)"`

### Task 1.4: Instrument Port client with tracing
- **Files**: `port/client.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 1.1, 1.2, 1.3
- **Validation**: `grep -l "get_tracer" /Users/dru/DEV/paradise-city/port/client.py`

### Task 1.5: Instrument Governor with tracing
- **Files**: `controltower/governor/governor.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 1.1, 1.2, 1.3
- **Validation**: `grep -l "get_tracer" /Users/dru/DEV/paradise-city/controltower/governor/governor.py`

### Task 1.6: Create traces directory
- **Files**: None (bash)
- **Agent**: bash
- **Dependencies**: None
- **Validation**: `ls -la ~/.autonomous/paradise-city/traces/`

```bash
mkdir -p ~/.autonomous/paradise-city/traces
```

---

## Phase 2: Token Budget Enforcement

### Task 2.1: Add token_budget to SpawnRequest
- **Files**: `immigration/spawn_interface.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: None
- **Validation**: `python -c "from immigration.spawn_interface import SpawnRequest; print('token_budget' in SpawnRequest.__dataclass_fields__)"`

### Task 2.2: Create token_usage migration
- **Files**: `controltower/governor/migrations/002_token_usage.sql`
- **Agent**: implementer (haiku)
- **Dependencies**: None (parallel with 2.1)
- **Validation**: `ls /Users/dru/DEV/paradise-city/controltower/governor/migrations/002_token_usage.sql`

### Task 2.3: Add token tracking methods to Governor
- **Files**: `controltower/governor/governor.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 2.2
- **Validation**: `python -c "from controltower.governor.governor import Governor; print(hasattr(Governor, 'check_token_budget'))"`

### Task 2.4: Wire token check into spawn logic
- **Files**: `immigration/spawn_interface.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 2.1, 2.3
- **Validation**: `grep -l "check_token_budget" /Users/dru/DEV/paradise-city/immigration/spawn_interface.py`

### Task 2.5: Run migration
- **Files**: None (bash)
- **Agent**: bash
- **Dependencies**: 2.2
- **Validation**: `sqlite3 ~/.autonomous/paradise-city/governor/governor.db ".schema token_usage"`

```bash
sqlite3 ~/.autonomous/paradise-city/governor/governor.db < /Users/dru/DEV/paradise-city/controltower/governor/migrations/002_token_usage.sql
```

---

## Phase 3: Circuit Breaker Integration

### Task 3.1: Add circuit breaker imports to Port client
- **Files**: `port/client.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: Phase 1 complete
- **Validation**: `grep -l "CircuitBreaker" /Users/dru/DEV/paradise-city/port/client.py`

### Task 3.2: Create get_provider_breaker function
- **Files**: `port/client.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 3.1
- **Validation**: `python -c "from port.client import get_provider_breaker; print(get_provider_breaker('ollama').name)"`

### Task 3.3: Wrap provider calls with circuit breaker
- **Files**: `port/client.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 3.2
- **Validation**: `grep -l "_execute_with_fallback" /Users/dru/DEV/paradise-city/port/client.py`

### Task 3.4: Add get_circuit_status function
- **Files**: `port/client.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 3.2
- **Validation**: `python -c "from port.client import get_circuit_status; print(type(get_circuit_status()))"`

### Task 3.5: Create circuit breaker health check
- **Files**: `streetsweeper/checks/circuit_breakers.py`
- **Agent**: implementer (haiku)
- **Dependencies**: 3.4
- **Validation**: `python -c "from streetsweeper.checks.circuit_breakers import check_circuit_breakers; print('OK')"`

### Task 3.6: Register health check in sweeper
- **Files**: `streetsweeper/checks/__init__.py`
- **Agent**: implementer (haiku)
- **Dependencies**: 3.5
- **Validation**: `grep -l "circuit_breakers" /Users/dru/DEV/paradise-city/streetsweeper/checks/__init__.py`

---

## Phase 4: Model Routing Optimization

### Task 4.1: Add workflow_phases to component_routing.yaml
- **Files**: `customs/config/component_routing.yaml`
- **Agent**: implementer (sonnet)
- **Dependencies**: None
- **Validation**: `grep -l "workflow_phases" /Users/dru/DEV/paradise-city/customs/config/component_routing.yaml`

### Task 4.2: Add model_registry to component_routing.yaml
- **Files**: `customs/config/component_routing.yaml`
- **Agent**: implementer (sonnet)
- **Dependencies**: 4.1 (same file, sequential)
- **Validation**: `grep -l "model_registry" /Users/dru/DEV/paradise-city/customs/config/component_routing.yaml`

### Task 4.3: Add workflow_phase parameter to TierRouter.route()
- **Files**: `customs/routing.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 4.1
- **Validation**: `python -c "from customs.routing import get_routing_result; r = get_routing_result('factory', workflow_phase='planning'); print(r.tier)"`

### Task 4.4: Add get_model_for_tier method to TierRouter
- **Files**: `customs/routing.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 4.2, 4.3
- **Validation**: `python -c "from customs.routing import get_router; r = get_router(); print(r.get_model_for_tier('powerful'))"`

### Task 4.5: Add resolve_model_alias method to TierRouter
- **Files**: `customs/routing.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 4.2, 4.4
- **Validation**: `python -c "from customs.routing import get_router; r = get_router(); print(r.resolve_model_alias('opus'))"`

### Task 4.6: Add workflow_phase to SpawnRequest
- **Files**: `immigration/spawn_interface.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: Phase 2 complete (same file)
- **Validation**: `python -c "from immigration.spawn_interface import SpawnRequest; print('workflow_phase' in SpawnRequest.__dataclass_fields__)"`

### Task 4.7: Add _detect_workflow_phase function
- **Files**: `immigration/spawn_interface.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 4.6
- **Validation**: `python -c "from immigration.spawn_interface import _detect_workflow_phase; print(_detect_workflow_phase('create a plan'))"`

### Task 4.8: Wire workflow phase into request_spawn
- **Files**: `immigration/spawn_interface.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 4.4, 4.5, 4.6, 4.7
- **Validation**: `grep -l "get_model_for_tier" /Users/dru/DEV/paradise-city/immigration/spawn_interface.py`

---

## Phase 5: Memory Retrieval Enhancements

### Task 5.1: Create MemoryReranker class
- **Files**: `memory/retrieval/reranker.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: None
- **Validation**: `python -c "from memory.retrieval.reranker import MemoryReranker, RankedResult; print('OK')"`

### Task 5.2: Create QueryExpander class
- **Files**: `memory/retrieval/query_expander.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: None (parallel with 5.1)
- **Validation**: `python -c "from memory.retrieval.query_expander import QueryExpander; print('OK')"`

### Task 5.3: Update retrieval __init__.py
- **Files**: `memory/retrieval/__init__.py`
- **Agent**: implementer (haiku)
- **Dependencies**: 5.1, 5.2
- **Validation**: `python -c "from memory.retrieval import MemoryReranker, QueryExpander; print('OK')"`

### Task 5.4: Integrate reranker into HybridRetriever
- **Files**: `memory/retrieval/hybrid.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 5.1, 5.3
- **Validation**: `grep -l "MemoryReranker" /Users/dru/DEV/paradise-city/memory/retrieval/hybrid.py`

### Task 5.5: Integrate query expander into HybridRetriever
- **Files**: `memory/retrieval/hybrid.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 5.2, 5.4
- **Validation**: `grep -l "QueryExpander" /Users/dru/DEV/paradise-city/memory/retrieval/hybrid.py`

### Task 5.6: Create MCP server for Memory
- **Files**: `memory/mcp_server.py`
- **Agent**: implementer (sonnet)
- **Dependencies**: 5.4, 5.5
- **Validation**: `python -c "from memory.mcp_server import MEMORY_TOOLS, MemoryMCPServer; print(len(MEMORY_TOOLS))"`

### Task 5.7: Create MCP server __main__ entry point
- **Files**: `memory/__main__.py`
- **Agent**: implementer (haiku)
- **Dependencies**: 5.6
- **Validation**: `ls /Users/dru/DEV/paradise-city/memory/__main__.py`

---

## Phase 6: Documentation Update

### Task 6.1: Add Assessment Correlation section to CLAUDE.md
- **Files**: `CLAUDE.md`
- **Agent**: documentor (gemini)
- **Dependencies**: Phases 1-5 complete
- **Validation**: `grep -l "Assessment Correlation" /Users/dru/DEV/paradise-city/CLAUDE.md`

### Task 6.2: Update model registry in CLAUDE.md commands section
- **Files**: `CLAUDE.md`
- **Agent**: documentor (gemini)
- **Dependencies**: 6.1
- **Validation**: `grep -l "model_registry" /Users/dru/DEV/paradise-city/CLAUDE.md`

### Task 6.3: Add MCP server documentation
- **Files**: `CLAUDE.md`
- **Agent**: documentor (gemini)
- **Dependencies**: 5.6, 6.1
- **Validation**: `grep -l "paradise-city-memory" /Users/dru/DEV/paradise-city/CLAUDE.md`

---

## Dependency Graph

```
Phase 1 (Observability):
  1.1 ─┬─→ 1.4 ─→ [Phase 2]
  1.2 ─┤
  1.3 ─┘
       └─→ 1.5
  1.6 (parallel, no deps)

Phase 2 (Token Budgets):
  2.1 ─────────→ 2.4 ─→ [Phase 4.6]
  2.2 ─→ 2.3 ─→─┘
       └─→ 2.5

Phase 3 (Circuit Breakers):
  [Phase 1] → 3.1 → 3.2 → 3.3
                    └─→ 3.4 → 3.5 → 3.6

Phase 4 (Model Routing):
  4.1 ─→ 4.2 ─→ 4.4 ─→ 4.5 ─┐
       └─→ 4.3 ─────────────┤
  [Phase 2] → 4.6 → 4.7 ────┴→ 4.8

Phase 5 (Memory):
  5.1 ─┬─→ 5.3 ─→ 5.4 ─→ 5.5 ─→ 5.6 ─→ 5.7
  5.2 ─┘

Phase 6 (Docs):
  [Phases 1-5] → 6.1 → 6.2
                     └→ 6.3
```

---

## Swarm Execution Order

### Wave 1 (Parallel - No Dependencies)
| Task | File Lock | Agent |
|------|-----------|-------|
| 1.1 | `observability/__init__.py` | sonnet |
| 1.2 | `observability/tracer.py` | sonnet |
| 1.6 | (bash) | bash |
| 2.1 | `immigration/spawn_interface.py` | sonnet |
| 2.2 | `controltower/governor/migrations/002_token_usage.sql` | haiku |
| 4.1 | `customs/config/component_routing.yaml` | sonnet |
| 5.1 | `memory/retrieval/reranker.py` | sonnet |
| 5.2 | `memory/retrieval/query_expander.py` | sonnet |

### Wave 2 (After Wave 1)
| Task | File Lock | Agent |
|------|-----------|-------|
| 1.3 | `observability/exporter.py` | sonnet |
| 2.3 | `controltower/governor/governor.py` | sonnet |
| 2.5 | (bash - migration) | bash |
| 4.2 | `customs/config/component_routing.yaml` | sonnet |
| 4.3 | `customs/routing.py` | sonnet |
| 5.3 | `memory/retrieval/__init__.py` | haiku |

### Wave 3 (After Wave 2)
| Task | File Lock | Agent |
|------|-----------|-------|
| 1.4 | `port/client.py` | sonnet |
| 1.5 | `controltower/governor/governor.py` | sonnet |
| 2.4 | `immigration/spawn_interface.py` | sonnet |
| 4.4 | `customs/routing.py` | sonnet |
| 5.4 | `memory/retrieval/hybrid.py` | sonnet |

### Wave 4 (After Wave 3)
| Task | File Lock | Agent |
|------|-----------|-------|
| 3.1-3.4 | `port/client.py` | sonnet (sequential) |
| 4.5 | `customs/routing.py` | sonnet |
| 4.6 | `immigration/spawn_interface.py` | sonnet |
| 5.5 | `memory/retrieval/hybrid.py` | sonnet |

### Wave 5 (After Wave 4)
| Task | File Lock | Agent |
|------|-----------|-------|
| 3.5 | `streetsweeper/checks/circuit_breakers.py` | haiku |
| 4.7 | `immigration/spawn_interface.py` | sonnet |
| 5.6 | `memory/mcp_server.py` | sonnet |

### Wave 6 (After Wave 5)
| Task | File Lock | Agent |
|------|-----------|-------|
| 3.6 | `streetsweeper/checks/__init__.py` | haiku |
| 4.8 | `immigration/spawn_interface.py` | sonnet |
| 5.7 | `memory/__main__.py` | haiku |

### Wave 7 (Documentation - After All Implementation)
| Task | File Lock | Agent |
|------|-----------|-------|
| 6.1 | `CLAUDE.md` | gemini |
| 6.2 | `CLAUDE.md` | gemini |
| 6.3 | `CLAUDE.md` | gemini |

---

## Validation Commands (Full Suite)

```bash
# Phase 1: Observability
python -c "from observability import Tracer, TraceExporter; print('Phase 1 OK')"
ls ~/.autonomous/paradise-city/traces/
grep -l "get_tracer" /Users/dru/DEV/paradise-city/port/client.py

# Phase 2: Token Budgets
python -c "from immigration.spawn_interface import SpawnRequest; assert 'token_budget' in SpawnRequest.__dataclass_fields__; print('Phase 2.1 OK')"
sqlite3 ~/.autonomous/paradise-city/governor/governor.db ".schema token_usage" | grep -q "token_usage" && echo "Phase 2 Migration OK"
python -c "from controltower.governor.governor import Governor; assert hasattr(Governor, 'check_token_budget'); print('Phase 2.3 OK')"

# Phase 3: Circuit Breakers
python -c "from port.client import get_provider_breaker, get_circuit_status; print('Phase 3 OK')"
python -c "from streetsweeper.checks.circuit_breakers import check_circuit_breakers; print('Phase 3.5 OK')"

# Phase 4: Model Routing
python -c "from customs.routing import get_router; r = get_router(); assert r.get_model_for_tier('powerful'); print('Phase 4.4 OK')"
python -c "from customs.routing import get_routing_result; r = get_routing_result('factory', workflow_phase='planning'); assert r.tier == 'powerful'; print('Phase 4 Routing OK')"
python -c "from immigration.spawn_interface import SpawnRequest, _detect_workflow_phase; assert _detect_workflow_phase('plan this') == 'planning'; print('Phase 4.7 OK')"

# Phase 5: Memory
python -c "from memory.retrieval.reranker import MemoryReranker; print('Phase 5.1 OK')"
python -c "from memory.retrieval.query_expander import QueryExpander; print('Phase 5.2 OK')"
python -c "from memory.mcp_server import MEMORY_TOOLS; assert len(MEMORY_TOOLS) == 3; print('Phase 5.6 OK')"

# Phase 6: Documentation
grep -q "Assessment Correlation" /Users/dru/DEV/paradise-city/CLAUDE.md && echo "Phase 6 OK"

# Final integration test
cd /Users/dru/DEV/paradise-city && python -c "
from observability import get_tracer
from customs.routing import get_router
from immigration.spawn_interface import SpawnRequest
from memory.retrieval import MemoryReranker, QueryExpander

t = get_tracer()
r = get_router()
sr = SpawnRequest(ticket_id='test', description='plan', building='factory', workflow_phase='planning')

print('All modules import OK')
print(f'Model for planning: {r.get_model_for_tier(\"powerful\")}')
print(f'SpawnRequest has workflow_phase: {\"workflow_phase\" in sr.__dataclass_fields__}')
print('INTEGRATION TEST PASSED')
"
```

---

## Swarm Profile

See `immigration/swarm_profiles/assessment_improvements.json` for the executable swarm configuration.
