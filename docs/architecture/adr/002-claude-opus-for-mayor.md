# ADR 002: Claude Opus for Mayor

**Status:** Accepted  
**Date:** 2026-02-16  
**Deciders:** Architecture Team  

---

## Context

The Mayor component (interface layer) needs an AI model for:
1. Interpreting human requests
2. Coordinating with Control Tower
3. Presenting information effectively
4. Making judgment calls on escalation

We evaluated three model tiers for the Mayor:

### Option A: Fast Tier (Ollama Local)

Use local Ollama models (llama3.2:3b, phi-3-mini).

**Pros:**
- Zero API costs
- No network dependency
- Complete privacy
- Fast inference for simple queries

**Cons:**
- Limited reasoning capability
- Poor at complex coordination
- May misunderstand nuanced requests
- Requires significant RAM (4GB+ per model)

### Option B: Balanced Tier (Claude Sonnet)

Use Claude Sonnet for all Mayor operations.

**Pros:**
- Good reasoning
- Fast response times
- Lower cost than Opus
- Adequate for most tasks

**Cons:**
- May struggle with complex multi-step coordination
- Less capable at strategic analysis
- Cost still significant at scale

### Option C: Powerful Tier (Claude Opus) - Selected

Use Claude Opus for Mayor decisions.

**Pros:**
- Best-in-class reasoning
- Excellent at complex coordination
- Superior strategic analysis
- Better error recovery
- More reliable judgment calls

**Cons:**
- Higher cost (~$0.015/1K tokens vs $0.003 for Sonnet)
- Slower response times
- Overkill for simple queries

---

## Decision

We chose **Option C: Claude Opus for Mayor** with **tiered fallback**.

### Rationale

The Mayor is the **human-facing decision maker**. When the Mayor makes a poor decision:
- Humans lose trust in the system
- Mistakes cascade through Control Tower to all buildings
- Recovery requires human intervention

The cost difference is justified by:
1. **Decision quality** - Better strategic decisions
2. **Error reduction** - Fewer misunderstandings
3. **Trust preservation** - Humans remain confident
4. **Coordination complexity** - Mayor handles multiple buildings

### Tiered Fallback Strategy

```
┌─────────────────────────────────────────┐
│         MAYOR MODEL SELECTION          │
├─────────────────────────────────────────┤
│                                         │
│  Default: Opus                          │
│     ↓                                   │
│  Simple query detected? ──► Sonnet      │
│     ↓                                   │
│  Budget constraint? ──────► Ollama      │
│     ↓                                   │
│  Fallback chain:                        │
│  Opus → Sonnet → Ollama → Human         │
│                                         │
└─────────────────────────────────────────┘
```

### Usage Patterns

| Task | Model | Justification |
|------|-------|---------------|
| Strategic decisions | Opus | Complex trade-offs |
| Human escalation review | Opus | Must be correct |
| Dashboard summaries | Sonnet | Balanced cost/quality |
| Simple queries | Ollama | Cost optimization |
| Emergency mode | Ollama | No API dependency |

---

## Consequences

### Positive

- Higher quality decisions
- Better human trust
- More reliable coordination
- Easier error recovery
- Demonstrates system capability

### Negative

- 5x cost vs Sonnet for Mayor operations
- Slower response times
- API dependency for critical path

### Mitigations

1. **Governor integration** - Mayor respects budget gates
2. **Fallback chain** - Graceful degradation
3. **Caching** - Cache common decisions
4. **Pre-filtering** - Route simple queries to cheaper models

---

## Implementation

```python
# customs/routing.py - Mayor-specific routing
class MayorRouter:
    """Route Mayor requests to appropriate model."""
    
    def route(self, task: str, context: dict) -> str:
        # Simple query?
        if self.is_simple(task):
            return "ollama/llama3.2:3b"
        
        # Budget check
        governor = get_governor()
        if governor.pressure_level == PressureLevel.NORMAL:
            return "claude-opus-4-20250514"
        elif governor.pressure_level == PressureLevel.ELEVATED:
            return "claude-sonnet-4-20250514"
        else:
            return "ollama/qwen2.5:32b"
```

```python
# mayor/decisions.py - Mayor with Opus
from customs import get_model_for_mayor

class MayorDecisionEngine:
    def decide(self, situation: dict) -> Decision:
        # Use Opus for strategic decisions
        model = get_model_for_mayor(tier="powerful")
        
        response = model.complete(
            system=self.get_charter(),
            messages=[{"role": "user", "content": self.format(situation)}]
        )
        
        return self.parse_decision(response)
```

---

## Cost Analysis

| Model | Cost/1K tokens | Mayor Daily Usage | Daily Cost |
|-------|---------------|-------------------|------------|
| Opus | $0.015 | ~50K tokens | $0.75 |
| Sonnet | $0.003 | - | $0.15 |
| Ollama | $0 | - | $0 |

**Recommendation:** Accept $0.60/day premium for quality.

---

## References

- `docs/MAYOR_OPUS_LOCK.md` - Detailed rationale
- [SCALING.md](../SCALING.md) - Cost optimization
