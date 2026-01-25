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

## Future Enhancements

- Mode effectiveness tracking
- Adaptive mode selection based on outcomes
- Custom mode creation
