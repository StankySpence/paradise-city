# R&D Protocol

**Purpose:** Unified Research and Development building combining Library (research) and Lab (experiments).

---

## Responsibilities

1. **Research** - Question intake, information gathering, synthesis
2. **Experiments** - Sketch, run, iterate, produce artifacts
3. **Pipeline** - Full workflow from question to implementation
4. **Discovery** - Automatic improvement scanning

---

## Workflows

### Research Workflow
```
QUESTION → RESEARCH → NOTES → SYNTHESIS
```

| Stage | Description | Output |
|-------|-------------|--------|
| Question | Define what to research | Project ID |
| Research | Gather information | Notes list |
| Notes | Collect findings | Note entries |
| Synthesis | Summarize findings | Synthesis document |

### Experiment Workflow
```
SKETCH → EXPERIMENT → ITERATE → ARTIFACT
```

| Stage | Description | Output |
|-------|-------------|--------|
| Sketch | Plan the experiment | Experiment ID |
| Experiment | Run first attempt | Results |
| Iterate | Refine approach | Updated results |
| Artifact | Package success | Reusable output |

### Combined Pipeline
```
QUESTION → RESEARCH → SYNTHESIS → EXPERIMENT → ARTIFACT
```

Use `rd.research_to_experiment(id)` to bridge research to experiments.

---

## Usage

### CLI
```bash
# Research
python -m rnd question "best practices for X"
python -m rnd research --id RND-XXXXXXXX
python -m rnd note --id RND-XXXXXXXX --source "url" --content "findings"
python -m rnd synthesize --id RND-XXXXXXXX

# Experiments
python -m rnd sketch --name "test" --hypothesis "X is better" --approach "Try X"
python -m rnd experiment --id EXP-XXXXXXXX
python -m rnd iterate --id EXP-XXXXXXXX --notes "attempt 2"
python -m rnd artifact --id EXP-XXXXXXXX --output "pattern"

# Pipeline
python -m rnd convert --id RND-XXXXXXXX  # Research → Experiment
python -m rnd pipelines

# Discovery
python -m rnd discover
python -m rnd status
```

### Library
```python
from rnd import RnD

rd = RnD()

# Full pipeline
pipe_id = rd.question("best practices for auth")
rd.research(pipe_id)
rd.add_note(pipe_id, "source", "content")
rd.synthesize(pipe_id)
rd.research_to_experiment(pipe_id)
rd.experiment(pipe_id)
rd.iterate(pipe_id, "notes")
rd.artifact(pipe_id, "output")
```

---

## Data Paths

| Data | Path |
|------|------|
| Pipelines | `~/.autonomous/paradise-city/rnd/pipelines/` |
| Research | `~/.autonomous/paradise-city/library/` |
| Experiments | `~/.autonomous/paradise-city/lab/` |
| Discoveries | `~/.autonomous/paradise-city/lab/discoveries/` |

---

## Integration Points

- **Factory/Factory** - Receives artifacts for implementation
- **Governor** - Research and synthesis track budget
- **WorkRegistry** - Active work registered for conflict detection
- **Postal** - Handoffs when synthesis/artifacts complete
- **Control Tower** - Discovery feeds directives

---

## Backwards Compatibility

Library and Lab still work independently:
```python
from library import Library
from lab import Lab
```

The R&D building provides unified access but doesn't replace them.

---

## Discovery Types

| Type | Severity | Description |
|------|----------|-------------|
| SECURITY | P1 | Hardcoded secrets, unsafe patterns |
| MISSING_TESTS | P2 | No test files |
| MISSING_DOCS | P2 | No CLAUDE.md |
| CODE_SMELL | P3 | TODO, FIXME comments |
| INCOMPLETE | P2 | Stub implementations |
| DX | P3 | Missing scripts, poor ergonomics |

---

## Future Enhancements

- [ ] MCP tool integration for research
- [ ] LLM-powered synthesis
- [ ] Auto-experiment from discoveries
- [ ] Metrics dashboard
