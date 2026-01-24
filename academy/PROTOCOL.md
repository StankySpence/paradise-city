# Academy Protocol

**Building:** Training Academy
**Purpose:** Agent Assembly, Model Routing, 80 Reasoning Modes
**Status:** Active
**Last Updated:** 2026-01-23
**Completion:** 100%

---

## The Metaphor

The Academy trains agents. It maintains the catalog of 80 reasoning modes, assembles agents with appropriate modes and models, and routes tasks to the optimal provider (Claude, Gemini, Ollama).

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
- Model selection

### 3. Model Routing
Route to optimal provider based on:
- Task complexity
- Cost constraints
- Speed requirements
- Privacy needs

| Complexity | Provider | Cost |
|------------|----------|------|
| Trivial | Ollama | FREE |
| Simple | Gemini Flash | $ |
| Moderate | Claude Sonnet | $$ |
| Complex | Claude Opus | $$$ |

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
