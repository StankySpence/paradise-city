# Library Protocol

**Building:** Library
**Purpose:** Research & Learning
**Status:** Draft

---

## The Metaphor

The Library is an academic research center. Questions come in, researchers investigate, notes accumulate, and synthesis emerges.

## Workflow

```
QUESTION → RESEARCH → NOTES → SYNTHESIS
```

| Stage | Description |
|-------|-------------|
| **Question** | A research question arrives |
| **Research** | Agents investigate using various sources |
| **Notes** | Findings are documented |
| **Synthesis** | Notes are synthesized into actionable knowledge |

## Directory Structure (Runtime)

```
~/.autonomous/paradise-city/library/
├── questions/        # Open research questions
├── notes/            # Research notes
├── synthesis/        # Completed research
└── config/
```

## Integration

- **From City Hall:** Research directives
- **To Kitchen:** Research complete, ready to implement
- **To Lab:** Research complete, ready to prototype

## Signals

| Signal | Meaning |
|--------|---------|
| `QUESTION_OPEN` | New research question |
| `RESEARCH_ACTIVE` | Investigation in progress |
| `SYNTHESIS_READY` | Research complete |

---

**Status:** Placeholder - awaiting full protocol definition
