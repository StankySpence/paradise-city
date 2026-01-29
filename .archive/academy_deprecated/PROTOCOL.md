# Academy Protocol

**Building:** Training Academy
**Purpose:** Agent Assembly, Tier-Based Model Routing, 80 Reasoning Modes, Swarm Orchestration
**Status:** Active
**Last Updated:** 2026-01-24
**Completion:** 100%

---

## The Metaphor

The Academy trains agents. It maintains the catalog of 80 reasoning modes, assembles agents with appropriate modes and models, routes tasks to capability tiers (fast/balanced/powerful), and orchestrates multi-agent swarms with cross-provider synthesis.

## Functions

### 1. Mode Catalog
All 80 reasoning modes from the NTM taxonomy, organized into 8 clusters:

| Cluster | Purpose | Key Modes |
|---------|---------|-----------|
| **DIAGNOSTIC** | Find what's wrong | 13, 37, 39, 40, 41 |
| **CRITICAL** | Stress test ideas | 35, 49, 79, 80 |
| **GENERATIVE** | Create new ideas | 9, 14, 15, 17 |
| **PREDICTIVE** | Forecast outcomes | 10, 11, 18, 19 |
| **SYSTEMIC** | See big picture | 29, 42, 43 |
| **STRATEGIC** | Plan actions | 45, 47, 55, 57 |
| **NORMATIVE** | Evaluate values | 65, 72, 77 |
| **META** | Reason about reasoning | 59, 63, 75, 76 |

### 2. Agent Assembly
Build agents with:
- Task context
- Building assignment
- Reasoning mode(s)
- Model selection via tier routing

### 3. Tier-Based Model Routing
Route to capability tiers (not hardcoded models):

| Tier | Purpose | Primary Model | Fallback |
|------|---------|---------------|----------|
| **fast** | Quick tasks | Ollama (FREE) | Gemini Flash |
| **balanced** | Standard work | Ollama/Claude Sonnet | Gemini Pro |
| **powerful** | Complex/Human-facing | Claude Sonnet/Opus | Gemini Pro |
| **embedding** | Vector embeddings | Ollama nomic | OpenAI |

### 4. Quality Gates
- **Quality Checker:** Heuristic checks (completeness, format, clarity)
- **Tier Escalation:** Auto-upgrade fast → balanced → powerful on quality failure
- **Human Review:** All human-facing output requires POWERFUL tier

### 5. Swarm Engine
Multi-agent orchestration with cross-provider synthesis:

| Profile | Purpose | Agent Mix |
|---------|---------|-----------|
| **AUDIT** | Find weaknesses | Claude + Gemini (50/50) |
| **IDEATION** | Generate ideas | Claude-heavy (75/25) |
| **DECISION** | Evaluate options | Balanced (50/50) |
| **POSTMORTEM** | Analyze failures | Claude-heavy (75/25) |
| **STRATEGY** | Plan moves | Claude-heavy (75/25) |
| **RISK** | Assess risks | Balanced (50/50) |

## Directory Structure (Runtime)

```
~/.autonomous/paradise-city/academy/
├── catalog/
│   ├── modes.json       # 80 modes
│   └── clusters.json    # Mode groupings
├── preambles/           # Mode prompt templates
├── templates/           # Agent templates
└── roster/
    └── models.json      # Available models
```

## Integration

- **To All Buildings:** Assembled agents
- **From Control Tower:** Swarm agent requests

---

## Capabilities

- **80-mode catalog:** Complete NTM taxonomy in `catalog/modes.json`
- **80 preambles:** Full preamble library in `preambles/` (01-80)
- **Agent assembly:** Build agents with modes, models, and context via `assembly.py`
- **Mode selection:** Choose optimal reasoning modes for tasks
- **Integration with Port:** Routes to optimal AI providers

## Integration Points

- **From Control Tower:** Agent assembly requests
- **To Port:** Model routing decisions
- **To All Buildings:** Reasoning mode selection

## Known Issues

- None

---

## Expert Patterns

### Ensemble Learning
Combine multiple models for robust outputs:
- **Voting:** Majority wins for classification tasks
- **Averaging:** Blend outputs for generative tasks
- **Stacking:** Use meta-learner to combine predictions

### Diversity Analysis
Maximize ensemble value through model diversity:
```
Diversity Score = (unique_responses / total_responses) * agreement_penalty
```
If all models agree, diversity is low but confidence is high. Optimize for the tradeoff.

### Confidence Voting
Weight votes by model confidence:
```python
final = sum(model.confidence * model.output for model in ensemble) / sum(confidences)
```

### Transfer Learning
Apply learnings from one task to related tasks:
- Track mode effectiveness per task type
- Boost similar modes when one succeeds
- Decay unused modes gradually

---

## Decision Trees

### Mode Selection
```
Task received
    │
    ├─ Is debugging? ──────────► DIAGNOSTIC cluster (13, 37, 39)
    │
    ├─ Needs creativity? ──────► GENERATIVE cluster (9, 14, 15)
    │
    ├─ Evaluating options? ────► CRITICAL cluster (35, 49, 79)
    │
    ├─ Planning future? ───────► STRATEGIC cluster (45, 47, 55)
    │
    └─ Default ────────────────► SYSTEMIC cluster (29, 42, 43)
```

### Tier Escalation
```
Task starts at FAST tier
    │
    ├─ Quality check passes? ──► Done
    │
    └─ Quality check fails?
           │
           ├─ Attempt 1 ───────► Escalate to BALANCED
           │
           ├─ Attempt 2 ───────► Escalate to POWERFUL
           │
           └─ Attempt 3 ───────► Human review required
```

---

## Anti-Patterns

| Anti-Pattern | Why It's Bad | Fix |
|--------------|--------------|-----|
| **Single-model dependency** | No fallback when model fails | Always configure fallbacks |
| **Mode overload** | Too many modes = confusion | Max 3 modes per task |
| **Tier skipping** | Wastes expensive models | Always try cheaper tier first |
| **Static routing** | Ignores task complexity | Use quality gates |

---

## Observability

### Metrics to Track
- **Mode hit rate:** Which modes are selected most
- **Tier escalation rate:** How often fast → balanced → powerful
- **Ensemble agreement:** Do models agree?
- **Quality gate pass rate:** First-try success rate

### Alerts
- Escalation rate > 50% = models undertrained for task type
- Agreement < 60% = high uncertainty, flag for human review
- Single mode > 80% usage = potential mode selection bias

---

## Recovery Playbooks

### Model Unavailable
1. Check fallback model in tier config
2. Route to fallback automatically
3. Log degraded mode for review
4. Alert if no fallbacks available

### Quality Gate Loop
1. Detect 3+ consecutive failures
2. Pause task, don't escalate further
3. Create ticket for Repair Shop
4. Notify Control Tower for human review

### Swarm Deadlock
1. Timeout after 2x expected duration
2. Collect partial results from responding agents
3. Synthesize best-effort output
4. Flag incomplete synthesis in output

---

## Future Enhancements

- Mode effectiveness tracking
- Adaptive mode selection based on outcomes
- Custom mode creation
