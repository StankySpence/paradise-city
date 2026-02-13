# Port Building - LLM API Gateway

**Purpose:** Unified interface for calling LLM models
**Status:** Active
**Last Updated:** 2026-01-25
**Completion:** 100%

**Metaphor:** The Port is where ships (requests) dock to load cargo (responses) from different providers. Ollama ships are local and free; cloud ships cost money.

---

## Core Concepts

### Tier-Based Routing

| Tier | Purpose | Default Model | Cost |
|------|---------|---------------|------|
| **fast** | Quick tasks, drafts | llama3.2:3b | FREE |
| **balanced** | Standard work | llama3.1:8b | FREE |
| **powerful** | Complex reasoning | nemotron-3-nano | FREE |
| **embedding** | Vector embeddings | nomic-embed-text | FREE |

### Provider Priority
1. **Ollama** (local) - Always try first, $0 cost
2. **Antigrav** (local) - Alternative local provider
3. **Claude** (cloud) - Fallback for complex tasks
4. **Gemini** (cloud) - Secondary cloud fallback

---

## API

### Complete
```python
from port import complete

response = await complete(
    "What is Python?",
    tier="fast",
    temperature=0.7,
    max_tokens=2048,
)

print(response.content)
print(response.tokens_out)
print(response.latency_ms)
```

### Chat
```python
from port import chat

response = await chat([
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "Hello!"},
], tier="balanced")

print(response.content)
```

### Embed
```python
from port import embed

vector = await embed("text to embed")
# Returns list[float]

vectors = await embed(["text 1", "text 2"])
# Returns list[list[float]]
```

---

## PortResponse

| Field | Type | Description |
|-------|------|-------------|
| `content` | str | Generated text |
| `model` | str | Model name used |
| `provider` | str | Provider (ollama, anthropic, etc.) |
| `tier` | str | Requested tier |
| `tokens_in` | int | Input tokens |
| `tokens_out` | int | Output tokens |
| `latency_ms` | float | Request latency |
| `is_fallback` | bool | Whether fallback was used |
| `cost_estimate` | float | Estimated USD cost |

---

## Integration with Customs

Port uses Customs tier routing to translate tiers to concrete models:

```
Customs Tier Routing → Port Client → Ollama API
         ↓                               ↓
    "balanced"              "llama3.1:8b"
```

If Customs config isn't available, Port falls back to built-in defaults.

## Integration with SwarmEngine

SwarmEngine uses Port for `"claude"` provider agents with `force_cloud=True`:

```python
response = await port_client.complete(
    prompt=agent_prompt,
    tier="balanced",       # mapped from model name
    system=system_prompt,
    force_cloud=True,      # bypass Ollama, go direct to Anthropic
    max_tokens=4096,
)
```

This ensures Claude swarm agents always hit the cloud API even when Ollama is available. Cost tracking flows through Governor.

---

## Commands

```bash
# Simple completion
python -m port.client "What is Python?"

# With tier
python -m port.client "Explain quantum computing" --tier powerful

# Chat mode
python -m port.client "Hello!" --chat
```

---

## Expert Patterns

### Circuit Breaker
Track consecutive failures per provider:
```
if consecutive_failures > 3:
    mark_provider_unhealthy(provider)
    skip_for(duration=60s)
```

### Request Coalescing
Batch similar embedding requests:
```
embeddings = await embed(["doc1", "doc2", "doc3"])  # 1 batch call
# vs
await embed("doc1"); await embed("doc2"); await embed("doc3")  # 3 calls
```

### Cost Tracking
Log every cloud call for Governor:
```python
if provider != "ollama":
    governor.log_cost(response.cost_estimate)
```

---

## Decision Trees

### Provider Selection
```
Request received
    │
    ├─ Ollama available? ──────► Use Ollama
    │
    ├─ Antigrav available? ────► Use Antigrav
    │
    ├─ Sensitivity = restricted? ► Error (must be local)
    │
    └─ Cloud allowed? ─────────► Use Claude/Gemini
```

### Tier Escalation
```
Response quality check
    │
    ├─ Quality OK? ────────────► Done
    │
    └─ Quality low?
           │
           ├─ fast → balanced ──► Retry
           │
           ├─ balanced → powerful ► Retry
           │
           └─ powerful ─────────► Human review
```

---

## Anti-Patterns

| Anti-Pattern | Why It's Bad | Fix |
|--------------|--------------|-----|
| **Cloud-first** | Expensive, slow | Always try Ollama first |
| **No timeouts** | Hung requests | Set 30s timeout |
| **Ignoring cost** | Budget blowout | Log to Governor |
| **Single model** | No fallback | Configure tier chain |

---

## Observability

### Metrics
- **Latency p50/p95**: Per provider/model
- **Token usage**: In/out per request
- **Cost**: Cumulative cloud spend
- **Fallback rate**: How often fallback triggered

### Health Check
```bash
curl http://localhost:11434/api/tags
# Should return list of available models
```

---

## Recovery Playbooks

### Ollama Unavailable
1. Check if Ollama is running: `ollama list`
2. If not running: `ollama serve`
3. If still failing, check port: `lsof -i :11434`
4. Fall back to cloud (if allowed by sensitivity)

### Model Not Found
1. List available models: `ollama list`
2. Pull missing model: `ollama pull <model>`
3. Update config if model name changed

### High Latency
1. Check model size vs available RAM
2. Consider smaller model for tier
3. Check concurrent requests (queue depth)
4. Monitor GPU/CPU usage

---

## Future Enhancements

- [ ] Streaming response support
- [ ] Request caching
- [ ] Automatic model pulling
- [ ] Multi-provider load balancing
