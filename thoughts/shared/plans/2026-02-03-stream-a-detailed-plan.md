# Stream A: Infrastructure Integration - Detailed Plan

**Branch:** `stream-a/infrastructure`
**Worktree:** `~/DEV/paradise-city-stream-a`
**Base:** `907864a` (infrastructure scaffolding commit)

## Current State Analysis

### Completed (Scaffolding - Ready to Integrate)
| Component | Status | Files |
|-----------|--------|-------|
| **Tracer** | ✅ Complete | `observability/tracer.py` |
| **Exporter** | ✅ Complete | `observability/exporter.py` |
| **CircuitBreaker** | ✅ Complete | `jail/circuit_breaker/breaker.py` |
| **RateLimiter** | ✅ Complete | `core/rate_limiter.py` |
| **Workflow Phases** | ✅ Config done | `customs/config/component_routing.yaml` |

### Needs Integration (This Plan)
| Component | Status | Target |
|-----------|--------|--------|
| Port + Tracing | ❌ Not wired | `port/client.py` |
| Port + Circuit Breakers | ❌ Not wired | `port/client.py` |
| Token Budget Enforcement | ❌ Not wired | `immigration/spawn_interface.py` |
| Health Checks | ❌ Missing | `streetsweeper/checks/` |
| Workflow Phase Detection | ❌ Not wired | `immigration/spawn_interface.py` |

---

## Sprint 1: Port Client Observability (Demoable: Traced LLM calls)

### Task 1.1: Add tracing imports to Port client
- **File**: `port/client.py`
- **Change**: Add `from observability import get_tracer` at top
- **Validation**:
  ```bash
  python -c "from port.client import PortClient; print('imports OK')"
  ```

### Task 1.2: Instrument _ollama_generate with tracing
- **File**: `port/client.py`
- **Change**: Wrap Ollama generate call in `with tracer.span("ollama.generate", {...}):`
- **Validation**:
  ```bash
  grep -q "tracer.span" /Users/dru/DEV/paradise-city/port/client.py && echo "OK"
  ```

### Task 1.3: Instrument _ollama_chat with tracing
- **File**: `port/client.py`
- **Change**: Wrap Ollama chat call in `with tracer.span("ollama.chat", {...}):`
- **Validation**:
  ```bash
  grep -c "tracer.span" /Users/dru/DEV/paradise-city/port/client.py | grep -q "2" && echo "OK"
  ```

### Task 1.4: Add trace export after successful calls
- **File**: `port/client.py`
- **Change**: After response, call `exporter.export_single(span)`
- **Validation**:
  ```bash
  grep -q "export_single" /Users/dru/DEV/paradise-city/port/client.py && echo "OK"
  ```

### Task 1.5: Create traces directory
- **File**: N/A (bash)
- **Change**: `mkdir -p ~/.autonomous/paradise-city/traces`
- **Validation**:
  ```bash
  ls -la ~/.autonomous/paradise-city/traces/
  ```

### Sprint 1 Complete When:
- [ ] `python -c "from port.client import PortClient; from observability import get_tracer"` passes
- [ ] Port client has at least 2 `tracer.span` calls
- [ ] `~/.autonomous/paradise-city/traces/` directory exists
- [ ] Running a completion creates a trace file

---

## Sprint 2: Circuit Breaker Integration (Demoable: Provider failover)

### Task 2.1: Add circuit breaker imports to Port client
- **File**: `port/client.py`
- **Change**: Add `from jail.circuit_breaker.breaker import CircuitBreaker, CircuitBreakerOpen`
- **Validation**:
  ```bash
  python -c "from port.client import PortClient; from jail.circuit_breaker.breaker import CircuitBreaker; print('OK')"
  ```

### Task 2.2: Create _provider_breakers dict in PortClient
- **File**: `port/client.py`
- **Change**: Add class attribute `_breakers: dict[str, CircuitBreaker] = {}`
- **Validation**:
  ```bash
  grep -q "_breakers" /Users/dru/DEV/paradise-city/port/client.py && echo "OK"
  ```

### Task 2.3: Create get_provider_breaker method
- **File**: `port/client.py`
- **Change**: Add method that lazily creates breakers per provider
- **Validation**:
  ```bash
  python -c "from port.client import PortClient; c = PortClient(); b = c.get_provider_breaker('ollama'); print(b.name)"
  ```

### Task 2.4: Wrap _ollama_generate with circuit breaker
- **File**: `port/client.py`
- **Change**: Use `with self.get_provider_breaker('ollama'):` around Ollama call
- **Validation**:
  ```bash
  grep -A5 "_ollama_generate" /Users/dru/DEV/paradise-city/port/client.py | grep -q "breaker" && echo "OK"
  ```

### Task 2.5: Handle CircuitBreakerOpen in complete()
- **File**: `port/client.py`
- **Change**: Catch `CircuitBreakerOpen` and trigger cloud fallback
- **Validation**:
  ```bash
  grep -q "CircuitBreakerOpen" /Users/dru/DEV/paradise-city/port/client.py && echo "OK"
  ```

### Task 2.6: Add get_circuit_status function
- **File**: `port/client.py`
- **Change**: Add module-level function to get all breaker states
- **Validation**:
  ```bash
  python -c "from port.client import get_circuit_status; print(type(get_circuit_status()))"
  ```

### Sprint 2 Complete When:
- [ ] Port client imports CircuitBreaker
- [ ] Each provider has a dedicated breaker
- [ ] `get_circuit_status()` returns dict of breaker states
- [ ] Ollama failures record in breaker, cloud fallback triggers when open

---

## Sprint 3: Token Budget Enforcement (Demoable: Budget-aware spawning)

### Task 3.1: Add token_budget field to SpawnRequest
- **File**: `immigration/spawn_interface.py`
- **Change**: Add `token_budget: Optional[int] = None` to SpawnRequest dataclass
- **Validation**:
  ```bash
  python -c "from immigration.spawn_interface import SpawnRequest; print('token_budget' in SpawnRequest.__dataclass_fields__)"
  ```

### Task 3.2: Create token_usage migration
- **File**: `controltower/governor/migrations/002_token_usage.sql`
- **Change**: Create table for tracking token usage per agent/session
- **Validation**:
  ```bash
  ls /Users/dru/DEV/paradise-city/controltower/governor/migrations/002_token_usage.sql
  ```

### Task 3.3: Add check_token_budget method to Governor
- **File**: `controltower/governor/governor.py`
- **Change**: Add method to check if token budget allows spawn
- **Validation**:
  ```bash
  python -c "from controltower.governor.governor import Governor; print(hasattr(Governor, 'check_token_budget'))"
  ```

### Task 3.4: Add record_token_usage method to Governor
- **File**: `controltower/governor/governor.py`
- **Change**: Add method to record tokens used after completion
- **Validation**:
  ```bash
  python -c "from controltower.governor.governor import Governor; print(hasattr(Governor, 'record_token_usage'))"
  ```

### Task 3.5: Wire token check into request_spawn
- **File**: `immigration/spawn_interface.py`
- **Change**: Call `governor.check_token_budget()` before spawning
- **Validation**:
  ```bash
  grep -q "check_token_budget" /Users/dru/DEV/paradise-city/immigration/spawn_interface.py && echo "OK"
  ```

### Task 3.6: Run migration
- **File**: N/A (bash)
- **Change**: Execute migration against governor.db
- **Validation**:
  ```bash
  sqlite3 ~/.autonomous/paradise-city/governor/governor.db ".schema token_usage" | grep -q "token_usage" && echo "OK"
  ```

### Sprint 3 Complete When:
- [ ] SpawnRequest has `token_budget` field
- [ ] Governor has `check_token_budget()` and `record_token_usage()` methods
- [ ] `request_spawn()` checks budget before spawn
- [ ] Token usage recorded to database

---

## Sprint 4: Health Checks (Demoable: Street Sweeper monitors infrastructure)

### Task 4.1: Create circuit_breakers.py health check
- **File**: `streetsweeper/checks/circuit_breakers.py`
- **Change**: Create check that warns on OPEN breakers
- **Validation**:
  ```bash
  python -c "from streetsweeper.checks.circuit_breakers import check_circuit_breakers; print('OK')"
  ```

### Task 4.2: Create token_budget.py health check
- **File**: `streetsweeper/checks/token_budget.py`
- **Change**: Create check that warns on budget exhaustion
- **Validation**:
  ```bash
  python -c "from streetsweeper.checks.token_budget import check_token_budget; print('OK')"
  ```

### Task 4.3: Create traces.py health check
- **File**: `streetsweeper/checks/traces.py`
- **Change**: Create check for trace file accumulation, cleanup stale
- **Validation**:
  ```bash
  python -c "from streetsweeper.checks.traces import check_traces; print('OK')"
  ```

### Task 4.4: Register health checks in __init__.py
- **File**: `streetsweeper/checks/__init__.py`
- **Change**: Import and register new checks
- **Validation**:
  ```bash
  grep -E "circuit_breakers|token_budget|traces" /Users/dru/DEV/paradise-city/streetsweeper/checks/__init__.py && echo "OK"
  ```

### Sprint 4 Complete When:
- [ ] 3 new health checks created
- [ ] All checks registered in `__init__.py`
- [ ] `python -m streetsweeper sweep quick` runs without error
- [ ] Health checks report meaningful status

---

## Sprint 5: Model Routing Optimization (Demoable: Workflow-aware model selection)

### Task 5.1: Add workflow_phase to SpawnRequest
- **File**: `immigration/spawn_interface.py`
- **Change**: Add `workflow_phase: Optional[str] = None` field
- **Validation**:
  ```bash
  python -c "from immigration.spawn_interface import SpawnRequest; print('workflow_phase' in SpawnRequest.__dataclass_fields__)"
  ```

### Task 5.2: Create _detect_workflow_phase function
- **File**: `immigration/spawn_interface.py`
- **Change**: Detect phase from task description keywords
- **Validation**:
  ```bash
  python -c "from immigration.spawn_interface import _detect_workflow_phase; print(_detect_workflow_phase('create a plan'))"
  ```

### Task 5.3: Add get_tier_for_phase to TierRouter
- **File**: `customs/routing.py`
- **Change**: Add method to resolve tier from workflow phase
- **Validation**:
  ```bash
  python -c "from customs.routing import get_router; r = get_router(); print(r.get_tier_for_phase('planning'))"
  ```

### Task 5.4: Wire workflow phase into request_spawn
- **File**: `immigration/spawn_interface.py`
- **Change**: Detect phase and pass to tier routing
- **Validation**:
  ```bash
  grep -q "get_tier_for_phase\|_detect_workflow_phase" /Users/dru/DEV/paradise-city/immigration/spawn_interface.py && echo "OK"
  ```

### Task 5.5: Add model_registry section to component_routing.yaml
- **File**: `customs/config/component_routing.yaml`
- **Change**: Add explicit model → alias mappings
- **Validation**:
  ```bash
  grep -q "model_registry" /Users/dru/DEV/paradise-city/customs/config/component_routing.yaml && echo "OK"
  ```

### Task 5.6: Add resolve_model_alias to TierRouter
- **File**: `customs/routing.py`
- **Change**: Add method to resolve aliases like "opus" → full model name
- **Validation**:
  ```bash
  python -c "from customs.routing import get_router; r = get_router(); print(r.resolve_model_alias('opus'))"
  ```

### Sprint 5 Complete When:
- [ ] Workflow phase detection works
- [ ] Tier routing respects workflow phases
- [ ] Planning tasks route to powerful tier
- [ ] Execution tasks route to balanced tier
- [ ] Model aliases resolve correctly

---

## Final Integration Test

```bash
# Run from project root
cd /Users/dru/DEV/paradise-city

# Test observability
python -c "
from observability import get_tracer, TraceExporter
t = get_tracer()
t.start_trace()
with t.span('test', {'key': 'value'}) as s:
    s.add_event('test_event')
print('Observability OK')
"

# Test circuit breakers
python -c "
from jail.circuit_breaker.breaker import CircuitBreaker
b = CircuitBreaker('test-integration')
print(f'Circuit state: {b.state().value}')
b.reset()
print('Circuit breakers OK')
"

# Test token budget (requires running migration)
python -c "
from immigration.spawn_interface import SpawnRequest
sr = SpawnRequest(ticket_id='test', description='plan', building='factory', token_budget=1000, workflow_phase='planning')
print(f'SpawnRequest has token_budget: {sr.token_budget}')
print(f'SpawnRequest has workflow_phase: {sr.workflow_phase}')
print('Token budget OK')
"

# Test model routing
python -c "
from customs.routing import get_router
r = get_router()
# This will work once get_tier_for_phase is implemented
# print(f'Planning tier: {r.get_tier_for_phase(\"planning\")}')
print('Model routing OK')
"

# Health checks
python -m streetsweeper sweep quick

echo "STREAM A INTEGRATION TEST PASSED"
```

---

## Dependency Graph

```
Sprint 1 (Observability):
  1.1 → 1.2 → 1.3 → 1.4
  1.5 (parallel)

Sprint 2 (Circuit Breakers):
  2.1 → 2.2 → 2.3 → 2.4 → 2.5
                 └→ 2.6

Sprint 3 (Token Budgets):
  3.1 ─────────────→ 3.5
  3.2 → 3.3 → 3.4 ─→ 3.5 → 3.6

Sprint 4 (Health Checks):
  [Sprint 1-3] → 4.1
              → 4.2
              → 4.3
              → 4.4

Sprint 5 (Model Routing):
  5.1 → 5.2 → 5.4
  5.3 ──────→ 5.4
  5.5 → 5.6
```

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| Governor DB not initialized | Check DB exists before migration, create if needed |
| Ollama not running locally | Circuit breaker will catch, tests should mock |
| Import cycles | Keep observability/jail imports at top of file |
| Rate limiting too aggressive | Start with conservative thresholds (3 failures, 60s timeout) |

---

## Merge Strategy

1. Complete all sprints in stream-a worktree
2. Run full integration test
3. Create PR to main
4. Review circuit breaker failure scenarios
5. Merge (no conflicts expected with Stream B - different files)

---

**Last Updated:** 2026-02-03
**Author:** Claude (implementation planning)
