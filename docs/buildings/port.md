# ⚓ Port Building

## Overview

| Attribute | Value |
|-----------|-------|
| **Purpose** | External APIs, LLM routing, model abstraction |
| **Metaphor** | A port where ships (requests) dock to load cargo (responses) |
| **Status** | Active |
| **Annex** | Port Annex (AI Interface) |

The Port provides a unified interface for calling LLM models. It handles tier-based routing, provider fallback, and cost tracking for all LLM interactions in Paradise City.

---

## Purpose & Responsibilities

### Core Functions

1. **Unified LLM API**
   - Single interface for all LLM calls
   - Provider-agnostic requests
   - Consistent response format

2. **Tier-Based Routing**
   - Map task complexity to model capability
   - Automatic model selection
   - Cost/quality trade-offs

3. **Provider Management**
   - Ollama (local) - free
   - Claude (cloud) - tracked
   - Fallback chain

4. **Cost Tracking**
   - Track tokens and estimated cost
   - Log to Governor
   - Support budget enforcement

5. **Embedding Support**
   - Text embedding generation
   - Batch embedding
   - Vector operations

---

## API / Interface

### Python API

```python
from port.client import PortClient, PortResponse, CompletionRequest
from port import complete, chat, embed

# Simple completion
response = await complete(
    "What is Python?",
    tier="balanced",
    temperature=0.7,
    max_tokens=2048,
)

print(response.content)
print(f"Tokens: {response.tokens_in} in, {response.tokens_out} out")
print(f"Model: {response.model}")
print(f"Cost: ${response.cost_estimate:.4f}")

# Chat completion
response = await chat(
    messages=[
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Explain async/await"},
    ],
    tier="powerful",
)

# Embeddings
vector = await embed("text to embed")
# Returns: list[float]

vectors = await embed(["text 1", "text 2", "text 3"])
# Returns: list[list[float]]

# Direct client usage
client = PortClient()
response = await client.complete(CompletionRequest(
    prompt="Write a function",
    tier="fast",
    system="You are a Python expert",
    temperature=0.5,
))
```

### CLI Interface

```bash
# Simple completion
python -m port.client "What is Python?"

# With tier
python -m port.client "Explain quantum computing" --tier powerful

# Chat mode
python -m port.client "Hello!" --chat

# With system prompt
python -m port.client "Review this code" --system "You are a code reviewer"

# Status check
python -m port.client status
```

### Response Format

```python
@dataclass
class PortResponse:
    content: str           # Generated text
    model: str            # Model name used
    provider: str         # Provider (ollama, anthropic, etc.)
    tier: str             # Requested tier
    tokens_in: int        # Input tokens
    tokens_out: int       # Output tokens
    latency_ms: float     # Request latency
    is_fallback: bool     # Whether fallback was used
    cost_estimate: float  # Estimated USD cost
```

---

## Integration Points

### Receives From

| Building | Data | Purpose |
|----------|------|---------|
| **Customs** | Tier routing decisions | Model selection |
| **Immigration** | Agent requests | LLM calls for swarms |
| **All Buildings** | LLM requests | Text generation |

### Sends To

| Building | Data | Purpose |
|----------|------|---------|
| **Governor** | Cost data | Budget tracking |
| **TimeKeeper** | Duration | Task estimation |
| **Customs** | Outcomes | Routing feedback |

### Data Flow

```
Request
   │
   ▼
┌─────────────────────────────────────────┐
│ 1. Customs Tier Routing                 │
│    "balanced" → "llama3.1:8b"           │
└──────────────────┬──────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────┐
│ 2. Try Providers (in order)             │
│    - Ollama (local, free)               │
│    - Antigrav (local)                   │
│    - Claude (cloud, tracked)            │
└──────────────────┬──────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────┐
│ 3. Track Cost (if cloud)                │
│    → Governor.record_spend()            │
└──────────────────┬──────────────────────┘
                   │
                   ▼
            PortResponse
```

---

## Example Usage

### Basic LLM Call

```python
from port import complete

async def analyze_code(code: str):
    response = await complete(
        prompt=f"Review this code:\n```python\n{code}\n```",
        tier="balanced",
        system="You are an expert Python code reviewer",
    )
    
    return {
        "analysis": response.content,
        "model": response.model,
        "cost": response.cost_estimate,
    }
```

### Tier Selection

```python
from port import complete

async def route_by_complexity(task: str, complexity: int):
    # complexity: 1-5
    tier_map = {
        1: "fast",       # Quick queries
        2: "fast",
        3: "balanced",   # Standard work
        4: "balanced",
        5: "powerful",   # Complex reasoning
    }
    
    response = await complete(
        prompt=task,
        tier=tier_map[complexity],
    )
    
    return response
```

### Chat Conversation

```python
from port import chat

async def conversation():
    messages = [
        {"role": "system", "content": "You are a helpful coding assistant."},
    ]
    
    # User message
    messages.append({"role": "user", "content": "How do I use async/await?"})
    
    response = await chat(messages, tier="balanced")
    print(response.content)
    
    # Continue conversation
    messages.append({"role": "assistant", "content": response.content})
    messages.append({"role": "user", "content": "Can you show an example?"})
    
    response = await chat(messages, tier="balanced")
    print(response.content)
```

### Batch Embeddings

```python
from port import embed

async def index_documents(documents: list[str]):
    # Get embeddings for all documents
    embeddings = await embed(documents)
    
    # Store in vector database
    for doc, vector in zip(documents, embeddings):
        await vector_db.store(doc, vector)
    
    return len(embeddings)
```

### Fallback Handling

```python
from port import complete

async def resilient_completion(prompt: str):
    try:
        # Try balanced tier first
        response = await complete(prompt, tier="balanced")
        
        if response.is_fallback:
            print(f"Note: Used fallback provider ({response.provider})")
        
        return response
        
    except Exception as e:
        # If all providers fail, try powerful tier
        print(f"Balanced tier failed: {e}")
        print("Trying powerful tier...")
        
        response = await complete(prompt, tier="powerful")
        return response
```

---

## Configuration

### Tier Configuration

| Tier | Default Model | Cost | Best For |
|------|---------------|------|----------|
| **fast** | llama3.2:3b | FREE | Quick tasks, drafts |
| **balanced** | llama3.1:8b | FREE | Standard work |
| **powerful** | nemotron-3-nano | FREE | Complex reasoning |
| **embedding** | nomic-embed-text | FREE | Vector embeddings |

### Provider Priority

1. **Ollama** (local) - Always try first, $0 cost
2. **Antigrav** (local) - Alternative local provider
3. **Claude** (cloud) - Fallback for complex tasks
4. **Gemini** (cloud) - Secondary cloud fallback

### Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `OLLAMA_HOST` | Ollama server URL | Optional (default: localhost:11434) |
| `ANTHROPIC_API_KEY` | Claude API key | For cloud fallback |
| `GOOGLE_API_KEY` | Gemini API key | For Gemini fallback |

---

## Cost Tracking

```python
from port import complete
from controltower.governor import get_governor

governor = get_governor()

async def tracked_completion(prompt: str, building: str):
    # Check budget first
    approved, msg = governor.request_spawn(
        building=building,
        estimated_cost=0.05,
        agent_type="llm_call",
    )
    
    if not approved:
        raise BudgetExceededError(msg)
    
    # Make LLM call
    response = await complete(prompt, tier="balanced")
    
    # Record actual spend
    governor.record_spend(building, response.cost_estimate)
    governor.record_token_usage(
        ticket_id="TKT-001",
        tokens_in=response.tokens_in,
        tokens_out=response.tokens_out,
        model=response.model,
    )
    
    return response
```

---

## Anti-Patterns

| Anti-Pattern | Why Bad | Fix |
|--------------|---------|-----|
| **Cloud-First** | Expensive, slow | Always try Ollama first |
| **No Timeouts** | Hung requests | Set 30s timeout |
| **Ignoring Cost** | Budget blowout | Log to Governor |
| **Single Model** | No fallback | Configure tier chain |
| **Wrong Tier** | Poor quality or waste | Match complexity to tier |

---

## Decision Trees

### Provider Selection
```
Request Received
       │
       ▼
┌─────────────────────┐
│ Force cloud?        │ (SwarmEngine with force_cloud=True)
└──────────┬──────────┘
   Yes     │      No
    ↓      │       ↓
Use Claude │  ┌─────────────────┐
    │      │  │ Ollama avail?   │
    │      │  └────────┬────────┘
    │      │     Yes   │    No
    │      │      ↓    │     ↓
    │      │  Use Ollama  Try Antigrav
    │      │              │
    │      └──────────────┤
    │                     ▼
    │              ┌─────────────────┐
    │              │ Sensitivity?    │
    └──────────────┤ Restricted?     │
                   └────────┬────────┘
                      Yes   │    No
                       ↓    │     ↓
                    Error   │  Use Claude
                   (local    │  (fallback)
                    only)    │
                             │
                        ┌────┴────┐
                        ▼         ▼
                     Gemini   (last resort)
```

### Tier Escalation
```
Response Quality Check
       │
       ├─ Quality OK? ───────────► Done
       │
       └─ Quality Low?
              │
              ├─ fast → balanced ──► Retry
              │
              ├─ balanced → powerful ► Retry
              │
              └─ powerful ─────────► Human review
```

---

## Health & Monitoring

### Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| **Latency p50** | Median response time | < 2s |
| **Latency p95** | 95th percentile | < 10s |
| **Fallback Rate** | How often fallback triggered | < 20% |
| **Error Rate** | Failed requests | < 1% |
| **Cost per Call** | Average cloud cost | < $0.05 |

### Health Checks

```bash
# Check Ollama status
curl http://localhost:11434/api/tags

# Port status
python -m port.client status

# Provider health
python -m port.client health
```

### Recovery

#### Ollama Unavailable
1. Check if Ollama is running: `ollama list`
2. If not running: `ollama serve`
3. If still failing, check port: `lsof -i :11434`
4. Fall back to cloud (if allowed by sensitivity)

#### Model Not Found
1. List available models: `ollama list`
2. Pull missing model: `ollama pull <model>`
3. Update config if model name changed

#### High Latency
1. Check model size vs available RAM
2. Consider smaller model for tier
3. Check concurrent requests (queue depth)
4. Monitor GPU/CPU usage

---

## Related Documentation

- [Customs](./customs.md) - Tier routing decisions
- [Governor](./governor.md) - Budget tracking
- [Immigration](./immigration.md) - Swarm LLM calls
- [Factory](./factory.md) - Uses for task execution
