# Mayor API Lock - Claude Opus

**Date:** 2026-02-16  
**Decision:** Lock Mayor (Gus Runtime) to Claude Opus only

## Why Opus for the Mayor

**Role of Mayor:** Make operational decisions that affect the entire city
- Route tasks to correct buildings
- Spawn agents for parallel work  
- Analyze situations and respond to events
- Make judgment calls on priorities

**Why Opus (not cheaper models):**
1. **High-stakes decisions** - Wrong routing wastes time/money
2. **Complex reasoning** - Need to understand context across buildings
3. **Quality over cost** - Mayor runs occasionally, not continuously
4. **Trust building** - Good decisions build trust with Director

## Configuration

**Required Environment Variable:**
```bash
export ANTHROPIC_API_KEY="sk-ant-..."
```

**Cost Tracking:**
- Input: $0.015 / 1K tokens
- Output: $0.075 / 1K tokens
- Average Mayor decision: ~$0.02-0.05
- Budgeted in Governor under "mayor_opus" category

## Fallback Chain

If Claude Opus fails:
1. Try Ollama (llama3.2:3b) - local, free
2. If both fail, return error to Control Tower

**No other cloud models** - Opus or Ollama only.

## When Mayor Uses Opus

**Always for:**
- Routing decisions (which building?)
- Situation analysis (complex events)
- Priority assessments
- Spawn decisions (how many agents?)
- Error interpretation

**Never for:**
- Simple Q&A (use Port building directly)
- Code generation (use Factory)
- Research (use Library)
- Testing (use Test Track)

## Code Location

```python
# gus/runtime.py
async def _act_port(self, building, event, situation):
    # Uses anthropic.Anthropic() with claude-3-opus-20240229
    # Records cost to Governor
    # Falls back to Ollama if needed
```

## Cost Management

**Governor tracks:**
- Total Mayor Opus spend per day
- Average cost per decision
- Fallback rate (should be <5%)

**Alerts:**
- Daily spend > $10 → Warning
- Daily spend > $25 → Alert Director
- Fallback rate > 10% → Check API key

## Migration

**Before:** Mayor used tier routing (fast/balanced/powerful)
**After:** Mayor locked to Opus only

**Impact:**
- Higher cost per decision (~10x)
- Much higher quality
- Simpler mental model (Mayor = premium reasoning)

## Future Considerations

**Keep Opus unless:**
- Cost becomes prohibitive (> $50/day)
- Latency unacceptable (> 5s per decision)
- Quality plateau (no better than cheaper model)

**Re-evaluate monthly.**
