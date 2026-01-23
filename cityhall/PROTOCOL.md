# City Hall Protocol

**Building:** City Hall
**Purpose:** Strategy, Oversight, Multi-Agent Swarms
**Status:** Draft

---

## The Metaphor

City Hall is the Mayor's command center. All work across the city is visible here. Strategic decisions are made, multi-agent swarms are launched, and the overall direction is set.

## Workflow

```
INTEL → ANALYZE → DECIDE → DISPATCH
```

| Stage | Description |
|-------|-------------|
| **Intel** | Gather information from all buildings |
| **Analyze** | Use swarms for multi-perspective analysis |
| **Decide** | Make strategic decisions |
| **Dispatch** | Route work to appropriate buildings |

## Directory Structure (Runtime)

```
~/.autonomous/paradise-city/cityhall/
├── registry.json     # All work items city-wide
├── ledger.md         # Mayor's unified view
├── dashboard/        # Status displays
├── decisions/        # Decision records
└── swarms/
    ├── profiles/     # Pre-built swarm configs
    ├── sessions/     # Active swarms
    └── history/      # Completed swarms
```

## Multi-Agent Swarms

City Hall launches reasoning swarms that combine multiple agents (Claude, Gemini, Kiro) with different reasoning modes:

| Profile | Modes | Use Case |
|---------|-------|----------|
| **AUDIT** | 79, 41, 43, 80 | "What's wrong with this?" |
| **IDEATION** | 14, 13, 17, 59 | "What features should we add?" |
| **DECISION** | 45, 11, 49, 46 | "Should we do X or Y?" |
| **POSTMORTEM** | 39, 37, 40, 73 | "Why did this fail?" |
| **STRATEGY** | 55, 43, 42, 63 | "What's our competitive move?" |
| **RISK** | 79, 49, 20, 50 | "What could go wrong?" |

## Integration

- **To All Buildings:** Directives and decisions
- **From All Buildings:** Escalations and status updates

## Signals

| Signal | Meaning |
|--------|---------|
| `DIRECTIVE` | Order to a building |
| `ESCALATION` | Issue requiring Mayor attention |
| `SWARM_LAUNCHED` | Multi-agent analysis started |
| `DECISION_MADE` | Strategic choice recorded |

---

**Status:** Placeholder - awaiting full protocol definition
