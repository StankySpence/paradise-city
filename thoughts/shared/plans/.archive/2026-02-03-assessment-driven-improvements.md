# Paradise City Assessment-Driven Improvements

## Overview

Implementation plan for improvements identified through correlation between the external comprehensive assessment and actual Paradise City v3 implementation. Focuses on closing gaps between documented capabilities and reality.

## Current State Analysis

### Components Assessed

| Component | Assessment Claim | Reality | Action |
|-----------|-----------------|---------|--------|
| Observability | LangSmith/Langfuse/Helicone tracing | Basic logging only | **BUILD** |
| Token Budgets | Per-task token limits | USD budgets only | **BUILD** |
| Circuit Breakers | Failure isolation | Built but not wired | **WIRE** |
| Test Track | SWE-bench harness | Fully implemented | None |
| Locksmith | Rust vault | Fully implemented | None |
| FSRS Memory | Spaced repetition | Fully implemented | None |

### Key Discoveries

- `port/client.py` tracks `tokens_in`, `tokens_out`, `latency_ms`, `cost_estimate` but no trace propagation
- `controltower/governor/` has pressure gates (LOW/MEDIUM/HIGH/CRITICAL) but no token-level caps
- `jail/circuit_breaker/breaker.py` is fully implemented (CLOSED/OPEN/HALF_OPEN states) but not imported anywhere
- `testtrack/core.py` is production-ready with Grid integration
- `locksmith/` is a complete Rust vault with AES-256-GCM + SQLcipher

## Desired End State

After this plan:
1. **Observability**: All LLM calls traced with span IDs, exportable to `~/.autonomous/paradise-city/traces/`
2. **Token Budgets**: SpawnRequest includes `token_budget`, Governor enforces before spawn approval
3. **Circuit Breakers**: Port client uses circuit breaker for provider failures, auto-fallback on open circuit
4. **Documentation**: CLAUDE.md updated to reflect actual vs claimed capabilities

### Verification

```bash
# Observability: Traces directory populated
ls ~/.autonomous/paradise-city/traces/*.jsonl

# Token Budgets: SpawnRequest accepts token_budget
python -c "from immigration.spawn_interface import SpawnRequest; print(SpawnRequest.__dataclass_fields__.keys())"

# Circuit Breakers: Imported in port client
grep -l "circuit_breaker" paradise-city/port/*.py
```

## What We're NOT Doing

- **gVisor/Firecracker sandboxing** - Docker + pf firewall is sufficient
- **MPC threshold signatures** - Overkill for current trust model
- **LangSmith/Langfuse integration** - Building local tracing first
- **OpenTelemetry** - May add later, start with simple JSON traces

---

## Phase 1: Observability Foundation

### Overview

Create local tracing infrastructure for all LLM calls. Simple JSON traces exportable for debugging.

### Changes Required

#### 1. Create Observability Module

**File**: `observability/__init__.py`

```python
"""Observability module for Paradise City."""
from .tracer import Tracer, Span
from .exporter import TraceExporter

__all__ = ["Tracer", "Span", "TraceExporter"]
```

**File**: `observability/tracer.py`

```python
"""Simple tracing for LLM calls and inter-building communication."""
import uuid
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, Any, List
from contextlib import contextmanager


@dataclass
class Span:
    """A single span in a trace."""
    span_id: str
    trace_id: str
    parent_id: Optional[str]
    name: str
    start_time: float
    end_time: Optional[float] = None
    status: str = "ok"  # ok, error
    attributes: Dict[str, Any] = field(default_factory=dict)
    events: List[Dict[str, Any]] = field(default_factory=list)

    def end(self, status: str = "ok"):
        self.end_time = time.time()
        self.status = status

    def add_event(self, name: str, attributes: Optional[Dict] = None):
        self.events.append({
            "name": name,
            "timestamp": time.time(),
            "attributes": attributes or {}
        })

    def set_attribute(self, key: str, value: Any):
        self.attributes[key] = value

    def to_dict(self) -> Dict[str, Any]:
        return {
            "span_id": self.span_id,
            "trace_id": self.trace_id,
            "parent_id": self.parent_id,
            "name": self.name,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_ms": (self.end_time - self.start_time) * 1000 if self.end_time else None,
            "status": self.status,
            "attributes": self.attributes,
            "events": self.events
        }


class Tracer:
    """Simple tracer for Paradise City operations."""

    _current_trace_id: Optional[str] = None
    _current_span_id: Optional[str] = None
    _spans: List[Span] = []

    def __init__(self, service_name: str = "paradise-city"):
        self.service_name = service_name
        self._spans = []

    def start_trace(self) -> str:
        """Start a new trace, return trace_id."""
        self._current_trace_id = str(uuid.uuid4())
        self._current_span_id = None
        return self._current_trace_id

    @contextmanager
    def span(self, name: str, attributes: Optional[Dict] = None):
        """Create a span context manager."""
        span = Span(
            span_id=str(uuid.uuid4()),
            trace_id=self._current_trace_id or str(uuid.uuid4()),
            parent_id=self._current_span_id,
            name=name,
            start_time=time.time(),
            attributes=attributes or {}
        )

        # Push span
        previous_span_id = self._current_span_id
        self._current_span_id = span.span_id

        try:
            yield span
            span.end("ok")
        except Exception as e:
            span.end("error")
            span.set_attribute("error.message", str(e))
            span.set_attribute("error.type", type(e).__name__)
            raise
        finally:
            self._spans.append(span)
            self._current_span_id = previous_span_id

    def get_spans(self) -> List[Span]:
        """Get all recorded spans."""
        return self._spans

    def clear(self):
        """Clear recorded spans."""
        self._spans = []
        self._current_trace_id = None
        self._current_span_id = None


# Global tracer instance
_tracer = Tracer()

def get_tracer() -> Tracer:
    return _tracer
```

**File**: `observability/exporter.py`

```python
"""Export traces to local storage."""
import json
from pathlib import Path
from datetime import datetime
from typing import List
from .tracer import Span


class TraceExporter:
    """Export spans to JSONL files."""

    def __init__(self, output_dir: str = "~/.autonomous/paradise-city/traces"):
        self.output_dir = Path(output_dir).expanduser()
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export(self, spans: List[Span], trace_name: str = "trace"):
        """Export spans to a JSONL file."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{trace_name}.jsonl"
        filepath = self.output_dir / filename

        with open(filepath, "w") as f:
            for span in spans:
                f.write(json.dumps(span.to_dict()) + "\n")

        return filepath

    def export_single(self, span: Span):
        """Append a single span to today's trace file."""
        today = datetime.now().strftime("%Y-%m-%d")
        filepath = self.output_dir / f"{today}.jsonl"

        with open(filepath, "a") as f:
            f.write(json.dumps(span.to_dict()) + "\n")
```

#### 2. Instrument Port Client

**File**: `port/client.py`

Add tracing to all LLM calls. Insert after imports:

```python
from observability.tracer import get_tracer
from observability.exporter import TraceExporter

_trace_exporter = TraceExporter()
```

Wrap `execute()` method with tracing:

```python
async def execute(self, request: PortRequest) -> PortResponse:
    tracer = get_tracer()

    with tracer.span("llm.execute", {
        "provider": request.provider or "auto",
        "model": request.model,
        "tier": request.tier,
        "tokens_estimate": len(request.prompt) // 4
    }) as span:
        try:
            response = await self._execute_internal(request)

            span.set_attribute("tokens_in", response.tokens_in)
            span.set_attribute("tokens_out", response.tokens_out)
            span.set_attribute("latency_ms", response.latency_ms)
            span.set_attribute("cost_estimate", response.cost_estimate)
            span.set_attribute("provider_used", response.provider)

            _trace_exporter.export_single(span)
            return response

        except Exception as e:
            span.set_attribute("error", str(e))
            raise
```

#### 3. Instrument Governor

**File**: `controltower/governor/governor.py`

Add tracing to budget checks:

```python
from observability.tracer import get_tracer

def check_feasibility(self, building: str, estimated_cost: float) -> bool:
    tracer = get_tracer()

    with tracer.span("governor.check_feasibility", {
        "building": building,
        "estimated_cost": estimated_cost,
        "current_pressure": self.get_pressure().name
    }) as span:
        result = self._check_feasibility_internal(building, estimated_cost)
        span.set_attribute("approved", result)
        return result
```

### Success Criteria

#### Automated Verification:
- [ ] Module imports cleanly: `python -c "from observability import Tracer, TraceExporter"`
- [ ] Type checking passes: `cd /Users/dru/DEV/paradise-city && python -m mypy observability/`
- [ ] Traces directory created: `ls ~/.autonomous/paradise-city/traces/`
- [ ] Integration test: `python -c "from observability.tracer import get_tracer; t = get_tracer(); t.start_trace(); print('OK')"`

#### Manual Verification:
- [ ] Make an LLM call through Port client, verify span appears in trace file
- [ ] Check span contains expected attributes (tokens, latency, cost)
- [ ] Verify nested spans work (span inside span)

**Implementation Note**: Pause after this phase for manual verification before proceeding.

---

## Phase 2: Token Budget Enforcement

### Overview

Add token-level budgets to SpawnRequest and enforce in Governor before spawn approval.

### Changes Required

#### 1. Update SpawnRequest

**File**: `immigration/spawn_interface.py`

```python
@dataclass
class SpawnRequest:
    ticket_id: str
    description: str
    building: str
    priority: str = "P2"
    model: str = "sonnet"  # haiku, sonnet, opus
    timeout_minutes: int = 30
    context: dict = field(default_factory=dict)
    requestor: str = "factory"
    # NEW: Token budget enforcement
    token_budget: Optional[int] = None  # Max tokens for this spawn (None = unlimited)
    token_warning_threshold: float = 0.8  # Warn at 80% of budget
```

#### 2. Add Token Tracking to Governor

**File**: `controltower/governor/governor.py`

Add new methods:

```python
# Token budget constants by model tier
TOKEN_BUDGETS = {
    "haiku": 50_000,      # Fast tier default
    "sonnet": 200_000,    # Balanced tier default
    "opus": 500_000,      # Powerful tier default
}

def check_token_budget(self, spawn_request: "SpawnRequest") -> tuple[bool, str]:
    """Check if spawn request is within token budget.

    Returns:
        (approved, reason)
    """
    # If no explicit budget, use model default
    budget = spawn_request.token_budget or TOKEN_BUDGETS.get(spawn_request.model, 200_000)

    # Get current token usage for this ticket
    current_usage = self._get_ticket_token_usage(spawn_request.ticket_id)

    if current_usage >= budget:
        return False, f"Token budget exhausted: {current_usage}/{budget}"

    remaining = budget - current_usage
    if remaining < 1000:  # Less than 1k tokens remaining
        return False, f"Insufficient token budget: {remaining} remaining"

    # Check warning threshold
    if current_usage >= budget * spawn_request.token_warning_threshold:
        self._emit_budget_warning(spawn_request, current_usage, budget)

    return True, f"Approved: {current_usage}/{budget} tokens used"

def _get_ticket_token_usage(self, ticket_id: str) -> int:
    """Get cumulative token usage for a ticket."""
    # Query from token_usage table
    conn = sqlite3.connect(self.db_path)
    cursor = conn.execute(
        "SELECT SUM(tokens_in + tokens_out) FROM token_usage WHERE ticket_id = ?",
        (ticket_id,)
    )
    result = cursor.fetchone()[0]
    conn.close()
    return result or 0

def record_token_usage(self, ticket_id: str, tokens_in: int, tokens_out: int, model: str):
    """Record token usage for a ticket."""
    conn = sqlite3.connect(self.db_path)
    conn.execute(
        """INSERT INTO token_usage (ticket_id, tokens_in, tokens_out, model, timestamp)
           VALUES (?, ?, ?, ?, ?)""",
        (ticket_id, tokens_in, tokens_out, model, datetime.now().isoformat())
    )
    conn.commit()
    conn.close()
```

#### 3. Create Token Usage Table

**File**: `controltower/governor/migrations/002_token_usage.sql`

```sql
CREATE TABLE IF NOT EXISTS token_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id TEXT NOT NULL,
    tokens_in INTEGER NOT NULL,
    tokens_out INTEGER NOT NULL,
    model TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    FOREIGN KEY (ticket_id) REFERENCES tickets(id)
);

CREATE INDEX IF NOT EXISTS idx_token_usage_ticket ON token_usage(ticket_id);
```

#### 4. Wire Token Check into Spawn Interface

**File**: `immigration/spawn_interface.py`

Update `request_spawn()`:

```python
async def request_spawn(request: SpawnRequest) -> SpawnResult:
    # Existing feasibility checks...

    # NEW: Token budget check
    governor = Governor.get_instance()
    approved, reason = governor.check_token_budget(request)
    if not approved:
        return SpawnResult(
            success=False,
            error=f"Token budget denied: {reason}",
            agent_id=None
        )

    # Continue with spawn...
```

### Success Criteria

#### Automated Verification:
- [ ] SpawnRequest has token_budget field: `python -c "from immigration.spawn_interface import SpawnRequest; print('token_budget' in SpawnRequest.__dataclass_fields__)"`
- [ ] Migration applies: `sqlite3 ~/.autonomous/paradise-city/governor/governor.db ".schema token_usage"`
- [ ] Governor has check_token_budget method: `python -c "from controltower.governor.governor import Governor; print(hasattr(Governor, 'check_token_budget'))"`

#### Manual Verification:
- [ ] Spawn with explicit token_budget=1000, verify budget check runs
- [ ] Exhaust budget, verify spawn is denied
- [ ] Check warning emitted at 80% threshold

**Implementation Note**: Pause after this phase for manual verification.

---

## Phase 3: Circuit Breaker Integration

### Overview

Wire the existing circuit breaker implementation into Port client for provider failure isolation.

### Changes Required

#### 1. Import Circuit Breaker in Port Client

**File**: `port/client.py`

```python
from jail.circuit_breaker.breaker import CircuitBreaker, CircuitBreakerOpen

# Provider-specific circuit breakers
_provider_breakers: Dict[str, CircuitBreaker] = {}

def get_provider_breaker(provider: str) -> CircuitBreaker:
    """Get or create circuit breaker for a provider."""
    if provider not in _provider_breakers:
        _provider_breakers[provider] = CircuitBreaker(
            name=f"port_{provider}",
            failure_threshold=3,      # Open after 3 failures
            success_threshold=2,      # Close after 2 successes in half-open
            timeout_seconds=60        # Try again after 60s
        )
    return _provider_breakers[provider]
```

#### 2. Wrap Provider Calls with Circuit Breaker

**File**: `port/client.py`

Update the provider execution logic:

```python
async def _execute_with_provider(self, provider: str, request: PortRequest) -> PortResponse:
    breaker = get_provider_breaker(provider)

    try:
        # Check if circuit is open
        if breaker.state == "open":
            raise CircuitBreakerOpen(f"Circuit open for {provider}")

        # Execute with circuit breaker
        async with breaker:
            response = await self._call_provider(provider, request)
            return response

    except CircuitBreakerOpen:
        # Fallback to next provider
        logger.warning(f"Circuit breaker open for {provider}, trying fallback")
        return await self._execute_with_fallback(request, exclude=[provider])

    except Exception as e:
        # Record failure
        breaker.record_failure()
        raise
```

#### 3. Add Circuit Breaker Status to Port Status Command

**File**: `port/client.py`

```python
def get_circuit_status() -> Dict[str, Dict]:
    """Get status of all provider circuit breakers."""
    return {
        provider: {
            "state": breaker.state,
            "failures": breaker.failure_count,
            "last_failure": breaker.last_failure_time
        }
        for provider, breaker in _provider_breakers.items()
    }
```

#### 4. Add Circuit Breaker Health Check

**File**: `streetsweeper/checks/circuit_breakers.py`

```python
"""Circuit breaker health check."""
from typing import Dict, Any, List
from port.client import get_circuit_status


def check_circuit_breakers() -> Dict[str, Any]:
    """Check circuit breaker states."""
    status = get_circuit_status()

    open_circuits = [
        provider for provider, state in status.items()
        if state["state"] == "open"
    ]

    return {
        "name": "circuit_breakers",
        "status": "warning" if open_circuits else "healthy",
        "open_circuits": open_circuits,
        "total_breakers": len(status),
        "details": status
    }
```

### Success Criteria

#### Automated Verification:
- [ ] Circuit breaker imported in port: `grep -l "CircuitBreaker" /Users/dru/DEV/paradise-city/port/*.py`
- [ ] Health check exists: `ls /Users/dru/DEV/paradise-city/streetsweeper/checks/circuit_breakers.py`
- [ ] Breaker creates per provider: `python -c "from port.client import get_provider_breaker; b = get_provider_breaker('ollama'); print(b.name)"`

#### Manual Verification:
- [ ] Simulate provider failure, verify circuit opens
- [ ] Wait 60s, verify circuit goes to half-open
- [ ] Successful call, verify circuit closes
- [ ] Verify fallback works when circuit is open

**Implementation Note**: Pause after this phase for manual verification.

---

## Phase 4: Model Routing Optimization (Opus for Planning, Sonnet for Execution)

### Overview

Optimize model routing to use Opus for complex reasoning/planning and Sonnet for execution. The key insight: once a plan exists, execution requires less reasoning power.

### Current State

`customs/config/component_routing.yaml` has task types but no **workflow phase** awareness:
- `architect: powerful` ✅
- `implement: balanced` ✅
- But no distinction between "create plan" vs "execute plan"

### Changes Required

#### 1. Add Workflow Phase to Routing

**File**: `customs/config/component_routing.yaml`

Add new section:

```yaml
# Workflow Phase → Tier Mapping
# Key insight: Planning requires complex reasoning, execution does not
workflow_phases:
  # Planning phases - need Opus-level reasoning
  planning:
    tier: powerful
    description: "Creating plans, architecture decisions, complex reasoning"
    tasks:
      - create_plan
      - architect
      - design
      - decide
      - synthesize
      - research_deep

  # Execution phases - Sonnet is sufficient
  execution:
    tier: balanced
    description: "Following established plans, implementation"
    tasks:
      - implement
      - execute_plan
      - code
      - refactor
      - test
      - fix

  # Validation phases - fast is sufficient
  validation:
    tier: fast
    description: "Checking, validating, formatting"
    tasks:
      - validate
      - lint
      - format
      - verify
```

#### 2. Update TierRouter to Support Workflow Phase

**File**: `customs/routing.py`

Add workflow phase routing:

```python
def route(
    self,
    component: str,
    task_type: Optional[str] = None,
    sensitivity: str = "public",
    respect_budget: bool = True,
    workflow_phase: Optional[str] = None,  # NEW: planning, execution, validation
) -> RoutingResult:
    """
    Route a component/task to appropriate tier.

    Args:
        component: Building or component name
        task_type: Optional specific task type
        sensitivity: Data sensitivity level
        respect_budget: If True, may downgrade tier based on Governor budget
        workflow_phase: Optional workflow phase (planning, execution, validation)

    Returns:
        RoutingResult with tier and reasoning
    """
    # NEW: Check workflow phase first (highest priority)
    if workflow_phase:
        phase_config = self.config.get("workflow_phases", {}).get(workflow_phase)
        if phase_config:
            tier = phase_config.get("tier", "balanced")
            tier = self._apply_max_tier(tier, self._get_sensitivity_override(sensitivity).get("max_tier") if self._get_sensitivity_override(sensitivity) else None)
            result = RoutingResult(
                tier=tier,
                component=component,
                task_type=task_type,
                reason=f"Workflow phase: {workflow_phase}",
            )
            if respect_budget:
                result = self._apply_budget_constraint(result)
            return result

    # ... existing routing logic ...
```

#### 3. Update SpawnRequest to Include Workflow Phase

**File**: `immigration/spawn_interface.py`

```python
@dataclass
class SpawnRequest:
    ticket_id: str
    description: str
    building: str
    priority: str = "P2"
    model: str = "sonnet"  # haiku, sonnet, opus
    timeout_minutes: int = 30
    context: dict = field(default_factory=dict)
    requestor: str = "factory"
    token_budget: Optional[int] = None
    token_warning_threshold: float = 0.8
    # NEW: Workflow phase for intelligent model routing
    workflow_phase: Optional[str] = None  # planning, execution, validation
```

#### 4. Add Model Registry to Config (No Hardcoding)

**File**: `customs/config/component_routing.yaml`

Add model registry section - this is the ONLY place model mappings are defined:

```yaml
# Model Registry - Single source of truth for tier→model mapping
# Update this when new models come out, no code changes needed
model_registry:
  # Current preferred models per tier (2026-02)
  tiers:
    powerful:
      primary: "claude-4-opus"
      fallback: "claude-3.5-sonnet"
      description: "Complex reasoning, planning, architecture"
    balanced:
      primary: "claude-4-sonnet"
      fallback: "claude-3.5-sonnet"
      description: "Standard execution, implementation"
    fast:
      primary: "claude-3.5-haiku"
      fallback: "ollama/llama3.2:3b"
      description: "Quick tasks, validation, formatting"
    embedding:
      primary: "ollama/nomic-embed-text"
      fallback: "openai/text-embedding-3-small"
      description: "Vector embeddings"

  # Aliases for convenience (map short names to full model IDs)
  aliases:
    opus: "claude-4-opus"
    sonnet: "claude-4-sonnet"
    haiku: "claude-3.5-haiku"
    local: "ollama/llama3.2:3b"
```

#### 5. Update TierRouter to Use Model Registry

**File**: `customs/routing.py`

Add methods to resolve models from config:

```python
def get_model_for_tier(self, tier: str, use_fallback: bool = False) -> str:
    """Get model name for a tier from config.

    Args:
        tier: The capability tier (powerful, balanced, fast, embedding)
        use_fallback: If True, return fallback model instead of primary

    Returns:
        Model identifier string
    """
    registry = self.config.get("model_registry", {})
    tiers = registry.get("tiers", {})

    tier_config = tiers.get(tier, {})
    key = "fallback" if use_fallback else "primary"

    return tier_config.get(key, "claude-3.5-sonnet")  # Safe default

def resolve_model_alias(self, alias: str) -> str:
    """Resolve a model alias to full model ID.

    Args:
        alias: Short name like 'opus', 'sonnet', 'haiku'

    Returns:
        Full model identifier
    """
    registry = self.config.get("model_registry", {})
    aliases = registry.get("aliases", {})

    return aliases.get(alias, alias)  # Return as-is if not an alias
```

#### 6. Wire Workflow Phase into Spawn Logic

**File**: `immigration/spawn_interface.py`

Update model selection to use config-driven routing:

```python
async def request_spawn(request: SpawnRequest) -> SpawnResult:
    # Auto-detect workflow phase if not specified
    if request.workflow_phase is None:
        request.workflow_phase = _detect_workflow_phase(request.description)

    # Route based on workflow phase
    from customs.routing import get_router
    router = get_router()

    routing = router.route(
        component=request.building,
        task_type=request.context.get("task_type"),
        workflow_phase=request.workflow_phase
    )

    # Get model from config (NOT hardcoded)
    resolved_model = router.get_model_for_tier(routing.tier)

    # Allow explicit model override, but resolve aliases
    if request.model:
        resolved_model = router.resolve_model_alias(request.model)

    request.model = resolved_model

    # Continue with spawn...


def _detect_workflow_phase(description: str) -> str:
    """Auto-detect workflow phase from description."""
    description_lower = description.lower()

    # Planning keywords
    planning_keywords = ["plan", "design", "architect", "decide", "research", "analyze", "think"]
    if any(kw in description_lower for kw in planning_keywords):
        return "planning"

    # Validation keywords
    validation_keywords = ["validate", "verify", "check", "lint", "format", "test"]
    if any(kw in description_lower for kw in validation_keywords):
        return "validation"

    # Default to execution
    return "execution"
```

#### 5. Add Workflow Phase Tracking to Observability

**File**: `observability/tracer.py`

Ensure workflow phase is captured in spans:

```python
# When creating spans for LLM calls, include workflow_phase
span.set_attribute("workflow_phase", request.workflow_phase or "unknown")
span.set_attribute("model_reasoning", f"Phase '{request.workflow_phase}' → tier '{routing.tier}' → model '{request.model}'")
```

### Success Criteria

#### Automated Verification:
- [ ] Config has workflow_phases: `grep -l "workflow_phases" /Users/dru/DEV/paradise-city/customs/config/component_routing.yaml`
- [ ] Config has model_registry: `grep -l "model_registry" /Users/dru/DEV/paradise-city/customs/config/component_routing.yaml`
- [ ] SpawnRequest has workflow_phase: `python -c "from immigration.spawn_interface import SpawnRequest; print('workflow_phase' in SpawnRequest.__dataclass_fields__)"`
- [ ] Route accepts workflow_phase: `python -c "from customs.routing import get_routing_result; r = get_routing_result('factory', workflow_phase='planning'); print(r.tier)"`
- [ ] Planning routes to powerful: `python -c "from customs.routing import get_routing_result; r = get_routing_result('factory', workflow_phase='planning'); assert r.tier == 'powerful'"`
- [ ] Execution routes to balanced: `python -c "from customs.routing import get_routing_result; r = get_routing_result('factory', workflow_phase='execution'); assert r.tier == 'balanced'"`
- [ ] Model resolved from config: `python -c "from customs.routing import get_router; r = get_router(); print(r.get_model_for_tier('powerful'))"`
- [ ] Alias resolution works: `python -c "from customs.routing import get_router; r = get_router(); print(r.resolve_model_alias('opus'))"`

#### Manual Verification:
- [ ] Create a plan task, verify Opus is selected
- [ ] Execute a plan task, verify Sonnet is selected
- [ ] Check traces show workflow_phase and model_reasoning attributes

**Implementation Note**: Pause after this phase for manual verification.

---

## Phase 5: Memory Retrieval Enhancements (Inspired by qmd)

### Overview

Incorporate proven techniques from [tobi/qmd](https://github.com/tobi/qmd) into Paradise City Memory v2:
1. **LLM Re-ranking** - Score candidates by relevance after retrieval
2. **Query Expansion** - Generate 2-3 query variants before search
3. **MCP Exposure** - Make Memory accessible as MCP tools

### Current State

`memory/retrieval/hybrid.py` has BM25 + vector + RRF fusion, but:
- No LLM re-ranking step (relies on RRF scores only)
- No query expansion (single query → single search)
- No MCP integration (internal API only)

### Changes Required

#### 1. Add LLM Re-ranking

**File**: `memory/retrieval/reranker.py`

```python
"""LLM-based re-ranking for memory retrieval."""
from dataclasses import dataclass
from typing import List, Optional
from port.client import PortClient, PortRequest


@dataclass
class RankedResult:
    """A search result with relevance score."""
    content: str
    original_score: float
    rerank_score: float
    memory_id: str
    metadata: dict


class MemoryReranker:
    """Re-rank search results using local LLM."""

    RERANK_PROMPT = """Rate the relevance of each document to the query on a scale of 0-10.
Query: {query}

Documents:
{documents}

Return JSON array of scores: [{{"id": "...", "score": N}}, ...]
Only return the JSON, no explanation."""

    def __init__(self, model: str = "ollama/qwen2.5:3b"):
        """Initialize reranker with a fast local model."""
        self.model = model
        self.port = PortClient()

    async def rerank(
        self,
        query: str,
        candidates: List[dict],
        top_k: int = 10
    ) -> List[RankedResult]:
        """Re-rank candidates using LLM relevance scoring.

        Args:
            query: The search query
            candidates: List of {content, score, memory_id, metadata}
            top_k: Number of results to return after re-ranking

        Returns:
            Re-ranked results with updated scores
        """
        if not candidates:
            return []

        # Format documents for prompt
        doc_text = "\n".join(
            f"[{i}] ID={c['memory_id']}: {c['content'][:500]}"
            for i, c in enumerate(candidates[:20])  # Limit to 20 for context
        )

        prompt = self.RERANK_PROMPT.format(query=query, documents=doc_text)

        # Use fast tier for re-ranking
        response = await self.port.execute(PortRequest(
            prompt=prompt,
            tier="fast",
            model=self.model
        ))

        # Parse scores
        import json
        try:
            scores = json.loads(response.content)
            score_map = {s["id"]: s["score"] for s in scores}
        except (json.JSONDecodeError, KeyError):
            # Fallback: keep original ordering
            score_map = {}

        # Build ranked results
        results = []
        for c in candidates:
            rerank_score = score_map.get(c["memory_id"], c["score"] * 5)  # Default to scaled original
            results.append(RankedResult(
                content=c["content"],
                original_score=c["score"],
                rerank_score=rerank_score,
                memory_id=c["memory_id"],
                metadata=c.get("metadata", {})
            ))

        # Sort by rerank score descending
        results.sort(key=lambda r: r.rerank_score, reverse=True)
        return results[:top_k]
```

#### 2. Add Query Expansion

**File**: `memory/retrieval/query_expander.py`

```python
"""Query expansion for improved recall."""
from typing import List
from port.client import PortClient, PortRequest


class QueryExpander:
    """Generate query variants for better retrieval coverage."""

    EXPANSION_PROMPT = """Generate 2-3 alternative phrasings of this search query.
Keep the same intent but use different words/structure.

Original query: {query}

Return as JSON array: ["variant1", "variant2", ...]
Only return the JSON, no explanation."""

    def __init__(self, model: str = "ollama/llama3.2:3b"):
        self.model = model
        self.port = PortClient()

    async def expand(self, query: str) -> List[str]:
        """Generate query variants.

        Args:
            query: Original search query

        Returns:
            List of query variants (including original)
        """
        response = await self.port.execute(PortRequest(
            prompt=self.EXPANSION_PROMPT.format(query=query),
            tier="fast",
            model=self.model
        ))

        import json
        try:
            variants = json.loads(response.content)
            # Always include original query first
            return [query] + [v for v in variants if v != query]
        except json.JSONDecodeError:
            return [query]  # Fallback to original only
```

#### 3. Update Hybrid Retrieval to Use Expansion + Re-ranking

**File**: `memory/retrieval/hybrid.py`

Add to the `HybridRetriever` class:

```python
from .reranker import MemoryReranker
from .query_expander import QueryExpander


class HybridRetriever:
    def __init__(self, ...):
        # ... existing init ...
        self.reranker = MemoryReranker()
        self.expander = QueryExpander()
        self.use_reranking = True  # Can be disabled for speed
        self.use_expansion = True

    async def search(
        self,
        query: str,
        top_k: int = 10,
        use_reranking: Optional[bool] = None,
        use_expansion: Optional[bool] = None
    ) -> List[dict]:
        """Enhanced hybrid search with expansion and re-ranking.

        Pipeline:
        1. Expand query into 2-3 variants
        2. Run BM25 + vector search for each variant
        3. Merge with RRF
        4. Re-rank top candidates with LLM
        """
        do_rerank = use_reranking if use_reranking is not None else self.use_reranking
        do_expand = use_expansion if use_expansion is not None else self.use_expansion

        # Step 1: Query expansion
        queries = await self.expander.expand(query) if do_expand else [query]

        # Step 2: Search with all query variants
        all_candidates = []
        for q in queries:
            bm25_results = self._bm25_search(q, top_k=top_k * 2)
            vector_results = self._vector_search(q, top_k=top_k * 2)
            all_candidates.extend(bm25_results + vector_results)

        # Step 3: Dedupe and RRF merge
        merged = self._rrf_merge(all_candidates, top_k=top_k * 3)

        # Step 4: LLM re-ranking
        if do_rerank and merged:
            results = await self.reranker.rerank(query, merged, top_k=top_k)
            return [r.__dict__ for r in results]

        return merged[:top_k]
```

#### 4. Create MCP Server for Memory

**File**: `memory/mcp_server.py`

```python
"""MCP server exposing Paradise City Memory tools."""
import json
from typing import Any
from memory.v2 import Memory


# MCP tool definitions
MEMORY_TOOLS = [
    {
        "name": "memory_search",
        "description": "Search Paradise City memory for relevant information",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"},
                "top_k": {"type": "integer", "default": 5, "description": "Number of results"},
                "use_reranking": {"type": "boolean", "default": True}
            },
            "required": ["query"]
        }
    },
    {
        "name": "memory_add",
        "description": "Add a new memory entry",
        "inputSchema": {
            "type": "object",
            "properties": {
                "content": {"type": "string", "description": "Content to remember"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "source": {"type": "string", "description": "Source of the memory"}
            },
            "required": ["content"]
        }
    },
    {
        "name": "memory_recall",
        "description": "Recall memories due for review (FSRS-6 spaced repetition)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "default": 10}
            }
        }
    }
]


class MemoryMCPServer:
    """MCP server for Paradise City Memory."""

    def __init__(self):
        self.memory = Memory()

    async def handle_tool_call(self, name: str, arguments: dict) -> Any:
        """Handle MCP tool calls."""
        if name == "memory_search":
            results = await self.memory.search(
                query=arguments["query"],
                top_k=arguments.get("top_k", 5),
                use_reranking=arguments.get("use_reranking", True)
            )
            return {"results": results}

        elif name == "memory_add":
            memory_id = await self.memory.add(
                content=arguments["content"],
                tags=arguments.get("tags", []),
                source=arguments.get("source", "mcp")
            )
            return {"memory_id": memory_id, "status": "added"}

        elif name == "memory_recall":
            due = await self.memory.get_due_for_review(
                limit=arguments.get("limit", 10)
            )
            return {"due_memories": due}

        else:
            raise ValueError(f"Unknown tool: {name}")

    def get_tools(self) -> list:
        """Return tool definitions for MCP registration."""
        return MEMORY_TOOLS
```

#### 5. Register MCP Server

**File**: `~/.mcp.json` (add to existing config)

```json
{
  "mcpServers": {
    "paradise-city-memory": {
      "command": "python",
      "args": ["-m", "memory.mcp_server"],
      "cwd": "/Users/dru/DEV/paradise-city",
      "env": {
        "PYTHONPATH": "/Users/dru/DEV/paradise-city"
      }
    }
  }
}
```

### Success Criteria

#### Automated Verification:
- [ ] Reranker module exists: `ls /Users/dru/DEV/paradise-city/memory/retrieval/reranker.py`
- [ ] Query expander exists: `ls /Users/dru/DEV/paradise-city/memory/retrieval/query_expander.py`
- [ ] MCP server exists: `ls /Users/dru/DEV/paradise-city/memory/mcp_server.py`
- [ ] Imports work: `python -c "from memory.retrieval.reranker import MemoryReranker; print('OK')"`
- [ ] MCP tools defined: `python -c "from memory.mcp_server import MEMORY_TOOLS; print(len(MEMORY_TOOLS))"`

#### Manual Verification:
- [ ] Search with reranking returns better results than without
- [ ] Query expansion generates meaningful variants
- [ ] MCP server responds to tool calls
- [ ] Claude Code can use `memory_search` via MCP

**Implementation Note**: Pause after this phase for manual verification.

---

## Phase 6: Documentation Update

### Overview

Update CLAUDE.md to accurately reflect capabilities vs assessment claims.

### Changes Required

#### 1. Update CLAUDE.md Assessment Section

**File**: `CLAUDE.md`

Add new section after Security:

```markdown
---

## Assessment Correlation (2026-02-03)

This section tracks correlation between external assessments and actual implementation.

### Accurate Claims
- FSRS-6 memory system: ✅ Fully implemented in `memory/`
- Trust Ladder (L0-L3): ✅ Implemented in `controltower/trust.py`
- Tier routing: ✅ Implemented in `customs/routing.py`
- Locksmith vault: ✅ Rust implementation with AES-256-GCM
- Charter-based isolation: ✅ Implemented in `immigration/charter.py`

### Implementation Status vs Common Misconceptions

| Feature | Often Claimed | Reality |
|---------|--------------|---------|
| Sandboxing | gVisor/Firecracker MicroVMs | Docker + macOS pf firewall |
| Observability | LangSmith/Langfuse | Local JSON tracing (`observability/`) |
| Self-improvement | SPARK recursive loops | Simpler `rnd/improve.py` |
| MPC consensus | Threshold signatures | Trust ladder (simpler) |

### Roadmap Items (Not Yet Implemented)
- OpenTelemetry integration
- External observability platform integration
- MicroVM sandboxing (if Docker proves insufficient)
```

### Success Criteria

#### Automated Verification:
- [ ] CLAUDE.md updated: `grep -l "Assessment Correlation" /Users/dru/DEV/paradise-city/CLAUDE.md`

#### Manual Verification:
- [ ] Review documentation accuracy
- [ ] Verify no misleading claims remain

---

## Testing Strategy

### Unit Tests

**File**: `tests/test_observability.py`

```python
import pytest
from observability.tracer import Tracer, Span, get_tracer
from observability.exporter import TraceExporter


def test_span_creation():
    tracer = Tracer()
    tracer.start_trace()

    with tracer.span("test.operation") as span:
        span.set_attribute("key", "value")

    spans = tracer.get_spans()
    assert len(spans) == 1
    assert spans[0].name == "test.operation"
    assert spans[0].attributes["key"] == "value"


def test_nested_spans():
    tracer = Tracer()
    tracer.start_trace()

    with tracer.span("parent") as parent:
        with tracer.span("child") as child:
            pass

    spans = tracer.get_spans()
    assert len(spans) == 2
    assert spans[0].parent_id == parent.span_id  # child's parent
```

**File**: `tests/test_token_budget.py`

```python
import pytest
from immigration.spawn_interface import SpawnRequest
from controltower.governor.governor import Governor


def test_spawn_request_has_token_budget():
    request = SpawnRequest(
        ticket_id="TKT-001",
        description="Test",
        building="factory",
        token_budget=10000
    )
    assert request.token_budget == 10000


def test_token_budget_enforcement():
    gov = Governor.get_instance()
    request = SpawnRequest(
        ticket_id="TKT-001",
        description="Test",
        building="factory",
        token_budget=100  # Very small budget
    )

    # Record usage that exceeds budget
    gov.record_token_usage("TKT-001", 50, 60, "sonnet")

    approved, reason = gov.check_token_budget(request)
    assert not approved
    assert "exhausted" in reason.lower()
```

### Integration Tests

```bash
# Run all new tests
pytest tests/test_observability.py tests/test_token_budget.py -v

# Run with coverage
pytest tests/ --cov=observability --cov=controltower/governor
```

---

## Performance Considerations

- **Tracing overhead**: JSON serialization adds ~1-2ms per span. Acceptable for LLM calls (100ms+)
- **Token tracking**: SQLite insert per call. Consider batching if >100 calls/second
- **Circuit breaker state**: In-memory with periodic persistence. Fast checks.

---

## Migration Notes

- **Observability**: No migration needed, new module
- **Token budgets**: Requires `002_token_usage.sql` migration
- **Circuit breakers**: No migration, state is ephemeral

Run migration:
```bash
sqlite3 ~/.autonomous/paradise-city/governor/governor.db < controltower/governor/migrations/002_token_usage.sql
```

---

## Summary

| Phase | Scope | Effort | Key Outcome |
|-------|-------|--------|-------------|
| **Phase 1: Observability** | Create `observability/` module | 2 days | Traces in `~/.autonomous/paradise-city/traces/` |
| **Phase 2: Token Budgets** | Add `token_budget` to SpawnRequest | 1 day | Per-ticket token limits enforced |
| **Phase 3: Circuit Breakers** | Wire `jail/circuit_breaker/` into Port | 1 day | Auto-fallback on provider failure |
| **Phase 4: Model Routing** | Config-driven tier→model mapping | 1 day | Opus for planning, Sonnet for execution |
| **Phase 5: Memory Enhancements** | LLM re-ranking, query expansion, MCP | 2 days | Better retrieval + external access |
| **Phase 6: Documentation** | Update CLAUDE.md | 0.5 day | Accurate capability claims |

**Total: ~7.5 days**

---

## References

- Assessment document: `COMPREHENSIVE_PROJECT_ASSESSMENT.md`
- Governor implementation: `controltower/governor/governor.py`
- Circuit breaker: `jail/circuit_breaker/breaker.py`
- Port client: `port/client.py`
- Spawn interface: `immigration/spawn_interface.py`
- Tier routing config: `customs/config/component_routing.yaml`
- Memory v2: `memory/v2.py`
- qmd reference: https://github.com/tobi/qmd (Tobi Lütke's local search engine)
