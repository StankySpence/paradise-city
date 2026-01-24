# Port Multi-Provider Architecture Design

**Stream:** 2B - STRATEGY Swarm
**Target:** Design embassy pattern for Gemini, Claude, Antigrav, Kiro providers
**Current State:** Ollama-only implementation
**Created:** 2026-01-23

---

## Task 2.5: Strategist - Provider Selection Strategy

### Executive Summary

The Port district requires a sophisticated provider selection strategy that balances:
- **Cost optimization** - Route to cheapest capable provider
- **Privacy compliance** - Respect data sensitivity levels
- **Performance** - Meet latency requirements
- **Reliability** - Graceful fallback on failures

### Provider Hierarchy

```
┌─────────────────────────────────────────────────────────────────┐
│                    PROVIDER SELECTION MATRIX                     │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Sensitivity    │ Primary      │ Secondary    │ Fallback        │
│  ───────────────┼──────────────┼──────────────┼─────────────────│
│  PUBLIC         │ Gemini Flash │ Claude Haiku │ Ollama          │
│  INTERNAL       │ Ollama       │ Gemini Flash │ Claude Haiku    │
│  CONFIDENTIAL   │ Ollama       │ Antigrav     │ (none - fail)   │
│  RESTRICTED     │ Ollama+Audit │ (none)       │ (none - fail)   │
│                                                                  │
│  Complexity     │ Primary      │ Secondary    │ Fallback        │
│  ───────────────┼──────────────┼──────────────┼─────────────────│
│  LOW            │ Gemini Flash │ Ollama 3.2   │ Deepseek        │
│  MEDIUM         │ Claude Haiku │ Ollama       │ Gemini Pro      │
│  HIGH           │ Claude Sonnet│ Nemotron     │ Claude Opus     │
│  CRITICAL       │ Claude Opus  │ Kiro         │ Claude Sonnet   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Selection Algorithm

```python
def select_provider(task: Task) -> tuple[Provider, Model]:
    """
    Multi-factor provider selection algorithm.
    
    Factors (weighted):
    1. Sensitivity compliance (MUST PASS)
    2. Cost optimization (40%)
    3. Capability match (35%)
    4. Latency requirements (15%)
    5. Provider health (10%)
    """
    
    # Phase 1: Filter by sensitivity (hard constraint)
    eligible = filter_by_sensitivity(task.sensitivity, all_providers)
    if not eligible:
        raise NoEligibleProviderError(task.sensitivity)
    
    # Phase 2: Filter by capability (hard constraint)
    capable = filter_by_capability(task.requirements, eligible)
    if not capable:
        # Try capability fallback
        capable = find_capability_fallback(task, eligible)
    
    # Phase 3: Score remaining providers
    scored = []
    for provider in capable:
        score = (
            cost_score(provider, task) * 0.40 +
            capability_score(provider, task) * 0.35 +
            latency_score(provider, task) * 0.15 +
            health_score(provider) * 0.10
        )
        scored.append((provider, score))
    
    # Phase 4: Select best with health check
    for provider, score in sorted(scored, key=lambda x: -x[1]):
        if provider.health_check():
            return provider, select_model(provider, task)
    
    # Phase 5: Fallback chain
    return execute_fallback_chain(task)
```

### Cost Optimization Strategy

| Provider | Model | Cost/1K Tokens | Best For |
|----------|-------|----------------|----------|
| Ollama | All | $0.00 | Privacy, development, simple tasks |
| Gemini | Flash | $0.0001 | High-volume, low-complexity |
| Gemini | Pro | $0.0005 | Medium complexity, good value |
| Claude | Haiku | $0.00025 | Quick responses, chat |
| Claude | Sonnet | $0.003 | Complex reasoning, code |
| Claude | Opus | $0.015 | Critical decisions, architecture |
| Antigrav | Local | $0.00 | Air-gapped, custom models |
| Kiro | Agent | Variable | Agent-to-agent, orchestration |

### Routing Decision Tree

```
START
  │
  ├─► Is data RESTRICTED?
  │     YES ──► Ollama + Audit Trail ──► END
  │     NO ───┐
  │           │
  ├─► Is data CONFIDENTIAL?
  │     YES ──► Ollama or Antigrav ──► END
  │     NO ───┐
  │           │
  ├─► Is task CRITICAL complexity?
  │     YES ──► Claude Opus (or Kiro for agents) ──► END
  │     NO ───┐
  │           │
  ├─► Is cost priority HIGH?
  │     YES ──► Gemini Flash (or Ollama if available) ──► END
  │     NO ───┐
  │           │
  ├─► Is task CODE-related?
  │     YES ──► CodeLlama (local) or Claude Sonnet ──► END
  │     NO ───┐
  │           │
  └─► Default: Score-based selection ──► END
```

---

## Task 2.6: Competitor - Provider Capability Comparison

### Capability Matrix

```
┌────────────────────────────────────────────────────────────────────────────┐
│                        PROVIDER CAPABILITY MATRIX                           │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Capability          │ Ollama │ Gemini │ Claude │ Antigrav │ Kiro         │
│  ────────────────────┼────────┼────────┼────────┼──────────┼──────────────│
│  Text Generation     │   ★★★  │  ★★★★  │ ★★★★★  │   ★★★    │    ★★★★      │
│  Code Generation     │  ★★★★  │  ★★★   │ ★★★★★  │   ★★★    │    ★★★★      │
│  Reasoning           │   ★★★  │  ★★★★  │ ★★★★★  │   ★★★    │    ★★★★      │
│  Context Length      │   8K   │  32K   │  200K  │   8K     │    100K      │
│  Streaming           │   ✓    │   ✓    │   ✓    │    ✓     │     ✓        │
│  Function Calling    │   ✗    │   ✓    │   ✓    │    ✗     │     ✓        │
│  Vision              │   ✗    │   ✓    │   ✓    │    ✗     │     ✓        │
│  Privacy Safe        │   ✓    │   ✗    │   ✗    │    ✓     │     ✓        │
│  Offline             │   ✓    │   ✗    │   ✗    │    ✓     │     ✗        │
│  Cost                │  FREE  │  LOW   │  MED   │   FREE   │   VARIABLE   │
│  Latency             │  LOW   │  LOW   │  MED   │   LOW    │    MED       │
│  Rate Limits         │  NONE  │  HIGH  │  MED   │   NONE   │    HIGH      │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Provider Strengths & Weaknesses

#### Ollama (Local)
**Strengths:**
- Zero cost, unlimited usage
- Complete privacy (data never leaves machine)
- No rate limits
- Works offline
- Fast for small models

**Weaknesses:**
- Limited model capabilities
- Smaller context windows
- No function calling
- Requires local GPU/CPU resources
- Model quality varies

**Best Use Cases:**
- Development and testing
- Privacy-sensitive data
- High-volume simple tasks
- Offline environments

#### Gemini (Google)
**Strengths:**
- Excellent cost/performance ratio
- Large context window (32K)
- Fast response times
- Good multimodal support
- High rate limits

**Weaknesses:**
- Data sent to Google
- Occasional availability issues
- Less capable than Claude for complex reasoning
- API changes frequently

**Best Use Cases:**
- High-volume production workloads
- Cost-sensitive applications
- Multimodal tasks
- Quick responses needed

#### Claude (Anthropic)
**Strengths:**
- Best-in-class reasoning
- Excellent code generation
- Massive context window (200K)
- Strong safety features
- Consistent quality

**Weaknesses:**
- Higher cost
- Data sent to Anthropic
- Moderate rate limits
- Can be slower than alternatives

**Best Use Cases:**
- Complex reasoning tasks
- Code review and generation
- Long document analysis
- Critical decision support

#### Antigrav (Local/Custom)
**Strengths:**
- Air-gapped deployment
- Custom model support
- Full control over infrastructure
- No external dependencies

**Weaknesses:**
- Requires infrastructure setup
- Limited to available models
- Maintenance overhead
- No cloud scaling

**Best Use Cases:**
- Air-gapped environments
- Custom fine-tuned models
- Regulatory compliance
- Research and experimentation

#### Kiro (Agent Platform)
**Strengths:**
- Agent-to-agent communication
- Orchestration capabilities
- Tool integration
- Context management

**Weaknesses:**
- Requires Kiro platform
- Variable pricing
- Platform dependency
- Learning curve

**Best Use Cases:**
- Multi-agent workflows
- Complex orchestration
- Tool-heavy tasks
- Paradise City integration

### Competitive Analysis Summary

```
Task Type Recommendations:
─────────────────────────────────────────────────────────
Simple Q&A          → Gemini Flash (cost) or Ollama (privacy)
Code Generation     → Claude Sonnet (quality) or CodeLlama (privacy)
Complex Reasoning   → Claude Opus (best) or Nemotron (local)
Document Analysis   → Claude (context) or Gemini Pro (cost)
Agent Orchestration → Kiro (native) or Claude (capability)
Privacy-Critical    → Ollama (local) or Antigrav (air-gapped)
High-Volume         → Gemini Flash (cost) or Ollama (free)
─────────────────────────────────────────────────────────
```

---

## Task 2.7: Futurist - Future Provider Integration

### Emerging Provider Landscape

```
┌─────────────────────────────────────────────────────────────────┐
│                    FUTURE PROVIDER ROADMAP                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  2024 Q4 (Current)                                              │
│  ├── Ollama ✓                                                   │
│  ├── Gemini (planned)                                           │
│  ├── Claude (planned)                                           │
│  ├── Antigrav (planned)                                         │
│  └── Kiro (planned)                                             │
│                                                                  │
│  2025 Q1 (Near-term)                                            │
│  ├── OpenAI GPT-4/5                                             │
│  ├── Mistral AI                                                 │
│  ├── Cohere                                                     │
│  └── Local fine-tuned models                                    │
│                                                                  │
│  2025 Q2-Q4 (Medium-term)                                       │
│  ├── Specialized domain models                                  │
│  ├── Multi-modal providers                                      │
│  ├── Edge deployment models                                     │
│  └── Federated learning providers                               │
│                                                                  │
│  2026+ (Long-term)                                              │
│  ├── Quantum-enhanced models                                    │
│  ├── Neuromorphic computing                                     │
│  ├── Decentralized AI networks                                  │
│  └── AGI-capable systems                                        │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Extensible Embassy Architecture

To support future providers, the embassy pattern must be:

1. **Plugin-based**: New providers added without core changes
2. **Configuration-driven**: Provider settings in JSON/YAML
3. **Interface-stable**: Consistent API across all providers
4. **Version-aware**: Support multiple API versions
5. **Feature-flagged**: Gradual rollout of new providers

### Future-Proof Interface Design

```python
class EmbassyAdapter(ABC):
    """
    Base embassy adapter interface.
    
    All future providers MUST implement this interface.
    Version: 2.0 (supports streaming, tools, multimodal)
    """
    
    # Core Methods (Required)
    @abstractmethod
    def execute(self, request: ExecutionRequest) -> ExecutionResponse:
        """Execute a task and return response."""
        pass
    
    @abstractmethod
    def health_check(self) -> HealthStatus:
        """Check provider availability and health."""
        pass
    
    @abstractmethod
    def get_models(self) -> list[ModelInfo]:
        """List available models with capabilities."""
        pass
    
    @abstractmethod
    def estimate_cost(self, request: ExecutionRequest) -> CostEstimate:
        """Estimate cost before execution."""
        pass
    
    # Streaming Methods (Optional)
    def execute_stream(self, request: ExecutionRequest) -> Iterator[StreamChunk]:
        """Stream response chunks."""
        raise NotImplementedError("Streaming not supported")
    
    # Tool Methods (Optional)
    def execute_with_tools(
        self, 
        request: ExecutionRequest,
        tools: list[ToolDefinition]
    ) -> ExecutionResponse:
        """Execute with tool/function calling."""
        raise NotImplementedError("Tools not supported")
    
    # Multimodal Methods (Optional)
    def execute_multimodal(
        self,
        request: MultimodalRequest
    ) -> ExecutionResponse:
        """Execute with images/audio/video."""
        raise NotImplementedError("Multimodal not supported")
    
    # Batch Methods (Optional)
    def execute_batch(
        self,
        requests: list[ExecutionRequest]
    ) -> list[ExecutionResponse]:
        """Execute multiple requests efficiently."""
        return [self.execute(r) for r in requests]
    
    # Capability Discovery
    @property
    def capabilities(self) -> ProviderCapabilities:
        """Return provider capabilities."""
        return ProviderCapabilities(
            streaming=False,
            tools=False,
            multimodal=False,
            batch=False,
            max_context=8192,
            privacy_safe=False,
        )
```

### Provider Registration System

```python
# port/config/providers.json
{
    "providers": {
        "ollama": {
            "enabled": true,
            "adapter": "port.embassies.ollama.OllamaAdapter",
            "config": {
                "endpoint": "http://localhost:11434"
            },
            "priority": 1,
            "capabilities": ["text", "code", "streaming"]
        },
        "gemini": {
            "enabled": true,
            "adapter": "port.embassies.gemini.GeminiAdapter",
            "config": {
                "api_key_env": "GEMINI_API_KEY"
            },
            "priority": 2,
            "capabilities": ["text", "code", "streaming", "multimodal"]
        },
        "claude": {
            "enabled": true,
            "adapter": "port.embassies.claude.ClaudeAdapter",
            "config": {
                "api_key_env": "ANTHROPIC_API_KEY"
            },
            "priority": 3,
            "capabilities": ["text", "code", "streaming", "tools"]
        },
        "antigrav": {
            "enabled": false,
            "adapter": "port.embassies.antigrav.AntigravAdapter",
            "config": {
                "endpoint": "http://localhost:8080"
            },
            "priority": 4,
            "capabilities": ["text", "code"]
        },
        "kiro": {
            "enabled": false,
            "adapter": "port.embassies.kiro.KiroAdapter",
            "config": {
                "endpoint": "http://localhost:9000"
            },
            "priority": 5,
            "capabilities": ["text", "code", "streaming", "tools", "agents"]
        }
    },
    "future_providers": {
        "openai": {
            "status": "planned",
            "eta": "2025-Q1",
            "adapter": "port.embassies.openai.OpenAIAdapter"
        },
        "mistral": {
            "status": "planned",
            "eta": "2025-Q1",
            "adapter": "port.embassies.mistral.MistralAdapter"
        }
    }
}
```

### Migration Strategy for New Providers

1. **Phase 1: Interface Implementation**
   - Create adapter class implementing EmbassyAdapter
   - Implement core methods (execute, health_check, get_models, estimate_cost)
   - Add unit tests for adapter

2. **Phase 2: Integration**
   - Register in providers.json
   - Add to router selection logic
   - Update cost tracker with pricing

3. **Phase 3: Validation**
   - Integration tests with router
   - Performance benchmarking
   - Cost validation

4. **Phase 4: Rollout**
   - Feature flag enabled
   - Gradual traffic increase
   - Monitor metrics

---

## Task 2.8: Executor - Implementation Roadmap

### Implementation Phases

```
┌─────────────────────────────────────────────────────────────────┐
│                    IMPLEMENTATION ROADMAP                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  PHASE 1: Foundation (Week 1)                                   │
│  ─────────────────────────────────────────────────────────────  │
│  □ Create EmbassyAdapter base class                             │
│  □ Define data models (ExecutionRequest, ExecutionResponse)     │
│  □ Create provider configuration system                         │
│  □ Update router to use new adapter interface                   │
│  □ Add comprehensive unit tests                                 │
│                                                                  │
│  PHASE 2: Gemini Embassy (Week 1-2)                             │
│  ─────────────────────────────────────────────────────────────  │
│  □ Create port/embassies/gemini/adapter.py                      │
│  □ Implement GeminiAdapter with google.generativeai             │
│  □ Add streaming support                                        │
│  □ Integrate cost tracking                                      │
│  □ Add health checks                                            │
│  □ Create unit and integration tests                            │
│                                                                  │
│  PHASE 3: Claude Embassy (Week 2)                               │
│  ─────────────────────────────────────────────────────────────  │
│  □ Create port/embassies/claude/adapter.py                      │
│  □ Implement ClaudeAdapter with anthropic SDK                   │
│  □ Add streaming support                                        │
│  □ Add tool/function calling support                            │
│  □ Integrate cost tracking                                      │
│  □ Create unit and integration tests                            │
│                                                                  │
│  PHASE 4: Antigrav Embassy (Week 2-3)                           │
│  ─────────────────────────────────────────────────────────────  │
│  □ Create port/embassies/antigrav/adapter.py                    │
│  □ Implement AntigravAdapter for local deployment               │
│  □ Add custom model support                                     │
│  □ Create unit tests                                            │
│                                                                  │
│  PHASE 5: Kiro Embassy (Week 3)                                 │
│  ─────────────────────────────────────────────────────────────  │
│  □ Create port/embassies/kiro/adapter.py                        │
│  □ Implement KiroAdapter for agent communication                │
│  □ Add agent-to-agent protocol support                          │
│  □ Create unit tests                                            │
│                                                                  │
│  PHASE 6: Integration & Testing (Week 3-4)                      │
│  ─────────────────────────────────────────────────────────────  │
│  □ Update router with all providers                             │
│  □ Implement fallback chain logic                               │
│  □ Add circuit breaker pattern                                  │
│  □ Create integration test suite                                │
│  □ Performance benchmarking                                     │
│  □ Documentation                                                │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Detailed Task Breakdown

#### Phase 1: Foundation

**Task 1.1: Create Base Classes**
```
Files to create:
- port/embassies/base.py (EmbassyAdapter ABC)
- port/models.py (ExecutionRequest, ExecutionResponse, etc.)
- port/config/providers.json (provider configuration)

Estimated time: 4 hours
Dependencies: None
```

**Task 1.2: Update Router**
```
Files to modify:
- port/router.py (use new adapter interface)
- port/embassies/__init__.py (export all adapters)

Estimated time: 2 hours
Dependencies: Task 1.1
```

**Task 1.3: Refactor Ollama Adapter**
```
Files to modify:
- port/embassies/ollama/adapter.py (implement EmbassyAdapter)

Estimated time: 2 hours
Dependencies: Task 1.1
```

#### Phase 2: Gemini Embassy

**Task 2.1: Create Gemini Adapter**
```
Files to create:
- port/embassies/gemini/__init__.py
- port/embassies/gemini/adapter.py

External dependency: google-generativeai package
Estimated time: 4 hours
Dependencies: Phase 1
```

**Task 2.2: Implement Core Methods**
```
Methods:
- execute() - Basic text generation
- health_check() - API availability
- get_models() - List gemini-flash, gemini-pro
- estimate_cost() - Token-based estimation

Estimated time: 3 hours
Dependencies: Task 2.1
```

**Task 2.3: Add Streaming**
```
Methods:
- execute_stream() - Streaming response

Estimated time: 2 hours
Dependencies: Task 2.2
```

**Task 2.4: Tests**
```
Files to create:
- port/embassies/gemini/tests/test_adapter.py

Estimated time: 2 hours
Dependencies: Task 2.3
```

#### Phase 3: Claude Embassy

**Task 3.1: Create Claude Adapter**
```
Files to create:
- port/embassies/claude/__init__.py
- port/embassies/claude/adapter.py

External dependency: anthropic package
Estimated time: 4 hours
Dependencies: Phase 1
```

**Task 3.2: Implement Core Methods**
```
Methods:
- execute() - Basic text generation
- health_check() - API availability
- get_models() - List haiku, sonnet, opus
- estimate_cost() - Token-based estimation

Estimated time: 3 hours
Dependencies: Task 3.1
```

**Task 3.3: Add Streaming & Tools**
```
Methods:
- execute_stream() - Streaming response
- execute_with_tools() - Function calling

Estimated time: 4 hours
Dependencies: Task 3.2
```

**Task 3.4: Tests**
```
Files to create:
- port/embassies/claude/tests/test_adapter.py

Estimated time: 2 hours
Dependencies: Task 3.3
```

#### Phase 4: Antigrav Embassy

**Task 4.1: Create Antigrav Adapter**
```
Files to create:
- port/embassies/antigrav/__init__.py
- port/embassies/antigrav/adapter.py

Estimated time: 3 hours
Dependencies: Phase 1
```

**Task 4.2: Tests**
```
Files to create:
- port/embassies/antigrav/tests/test_adapter.py

Estimated time: 1 hour
Dependencies: Task 4.1
```

#### Phase 5: Kiro Embassy

**Task 5.1: Create Kiro Adapter**
```
Files to create:
- port/embassies/kiro/__init__.py
- port/embassies/kiro/adapter.py

Estimated time: 3 hours
Dependencies: Phase 1
```

**Task 5.2: Tests**
```
Files to create:
- port/embassies/kiro/tests/test_adapter.py

Estimated time: 1 hour
Dependencies: Task 5.1
```

#### Phase 6: Integration

**Task 6.1: Router Integration**
```
Files to modify:
- port/router.py (integrate all providers)
- port/config/providers.json (enable all)

Estimated time: 3 hours
Dependencies: Phases 2-5
```

**Task 6.2: Fallback & Circuit Breaker**
```
Files to create:
- port/fallback.py (fallback chain logic)
- port/circuit_breaker.py (failure handling)

Estimated time: 4 hours
Dependencies: Task 6.1
```

**Task 6.3: Integration Tests**
```
Files to create:
- port/tests/test_integration.py
- port/tests/test_router.py

Estimated time: 3 hours
Dependencies: Task 6.2
```

**Task 6.4: Documentation**
```
Files to create/update:
- port/README.md
- port/PROTOCOL.md
- port/API.md

Estimated time: 2 hours
Dependencies: Task 6.3
```

### Resource Requirements

| Resource | Requirement |
|----------|-------------|
| Developer Time | ~40 hours |
| External APIs | Gemini API key, Anthropic API key |
| Python Packages | google-generativeai, anthropic |
| Testing | Mock servers for offline testing |
| Documentation | API docs, integration guide |

### Risk Mitigation

| Risk | Mitigation |
|------|------------|
| API changes | Version pinning, adapter abstraction |
| Rate limits | Circuit breaker, request queuing |
| Cost overruns | Budget alerts, cost caps |
| Provider outages | Fallback chain, health monitoring |
| Security | API key rotation, audit logging |

### Success Criteria

- [ ] All 5 providers implemented (Ollama, Gemini, Claude, Antigrav, Kiro)
- [ ] Router correctly selects provider based on task/sensitivity
- [ ] Cost tracking accurate for all providers
- [ ] Health checks working for all providers
- [ ] Fallback logic handles provider failures
- [ ] Streaming support for Ollama, Gemini, Claude
- [ ] >80% test coverage
- [ ] Documentation complete

---

## Appendix A: Data Models

```python
@dataclass
class ExecutionRequest:
    """Request to execute a task."""
    task: str
    model: Optional[str] = None
    max_tokens: int = 4096
    temperature: float = 0.7
    stream: bool = False
    tools: Optional[list[dict]] = None
    metadata: Optional[dict] = None

@dataclass
class ExecutionResponse:
    """Response from task execution."""
    content: str
    model: str
    provider: str
    tokens_used: int
    cost: float
    latency_ms: int
    metadata: Optional[dict] = None

@dataclass
class HealthStatus:
    """Provider health status."""
    available: bool
    latency_ms: int
    models: list[str]
    error: Optional[str] = None

@dataclass
class CostEstimate:
    """Cost estimate for a request."""
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    estimated_cost: float
    is_free: bool

@dataclass
class ProviderCapabilities:
    """Provider capability flags."""
    streaming: bool = False
    tools: bool = False
    multimodal: bool = False
    batch: bool = False
    max_context: int = 8192
    privacy_safe: bool = False
```

## Appendix B: Configuration Schema

```json
{
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "properties": {
        "providers": {
            "type": "object",
            "additionalProperties": {
                "type": "object",
                "properties": {
                    "enabled": {"type": "boolean"},
                    "adapter": {"type": "string"},
                    "config": {"type": "object"},
                    "priority": {"type": "integer"},
                    "capabilities": {
                        "type": "array",
                        "items": {"type": "string"}
                    }
                },
                "required": ["enabled", "adapter"]
            }
        },
        "routing": {
            "type": "object",
            "properties": {
                "strategy": {"enum": ["cost_optimized", "performance", "balanced"]},
                "fallback_enabled": {"type": "boolean"},
                "circuit_breaker_threshold": {"type": "integer"}
            }
        }
    }
}
```

---

**Document Status:** Complete
**Next Steps:** Begin Phase 1 implementation (Task 2.28+)
**Estimated Total Effort:** 40 hours
**Recommended Team Size:** 1-2 developers
