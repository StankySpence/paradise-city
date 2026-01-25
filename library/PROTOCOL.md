# Library Protocol

**Building:** Library
**Purpose:** Research & Learning
**Status:** Active
**Last Updated:** 2026-01-23
**Completion:** 100%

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
- **To Factory:** Research complete, ready to implement
- **To Lab:** Research complete, ready to prototype

## Signals

| Signal | Meaning |
|--------|---------|
| `QUESTION_OPEN` | New research question |
| `RESEARCH_ACTIVE` | Investigation in progress |
| `SYNTHESIS_READY` | Research complete |

---

## Capabilities

- Research workflow management via `library.py`
- Question → Research → Notes → Synthesis pipeline
- MCP integration hooks (`_has_mcp_tools`, `_research_via_mcp`)
- LLM synthesis integration (`_has_llm_access`, `_llm_synthesize`)
- Graceful fallback when MCP/LLM unavailable

## Integration Points

- **From Control Tower:** Research directives
- **To Factory:** Research complete, ready to implement
- **To Lab:** Research complete, ready to prototype
- **To Port:** LLM synthesis requests

## Known Issues

- None

## Future Enhancements

- Enhanced MCP tool integration (Perplexity, Nia, Firecrawl)
- Research note templates
- Citation management
