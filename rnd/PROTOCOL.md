# R&D Protocol

**Purpose:** Unified Research and Development building combining Library (research) and Lab (experiments).

## Status

| Field | Value |
|-------|-------|
| **Operational State** | Active |
| **Completion** | 100% |
| **Last Updated** | 2026-02-13 |
| **Known Issues** | None |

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

---

## Expert Patterns

### Scientific Method
```
OBSERVE → HYPOTHESIZE → PREDICT → EXPERIMENT → ANALYZE → CONCLUDE
    ↑                                                        │
    └────────────────────────────────────────────────────────┘
```
Every experiment MUST have a falsifiable hypothesis before starting.

### Hypothesis Testing Framework
| Component | Required | Example |
|-----------|----------|---------|
| **Null Hypothesis (H0)** | Yes | "Caching has no effect on latency" |
| **Alternative (H1)** | Yes | "Caching reduces latency by >20%" |
| **Success Criteria** | Yes | "p < 0.05, effect size > 20%" |
| **Sample Size** | Yes | "N=100 requests" |

### A/B Experiment Framework
1. **Control:** Current implementation (baseline)
2. **Treatment:** New approach
3. **Metric:** Single primary metric to decide
4. **Duration:** Run until statistical significance OR max time
5. **Rollback:** Always have instant rollback ready

---

## Decision Trees

```
                    ┌─────────────────────┐
                    │ Research Question   │
                    └──────────┬──────────┘
                               ↓
                    ┌─────────────────────┐
              Yes ← │ Actionable answer   │ → No
               ↓    │ exists?             │    ↓
        Synthesize  └─────────────────────┘  Design Experiment
        & Document                                 ↓
               ↓                          ┌─────────────────┐
        Send to Factory                   │ Can isolate     │
                                          │ single variable?│
                                    Yes ← └─────────────────┘ → No
                                     ↓                          ↓
                                 Run A/B                   Run Exploratory
                                     ↓                          ↓
                              ┌─────────────────┐         Document Findings
                              │ Significant?    │               ↓
                        Yes ← └─────────────────┘ → No    More Research
                         ↓                          ↓
                    Adopt Winner              Inconclusive
                         ↓                          ↓
                    Send to Factory           Refine Hypothesis
```

---

## Anti-Patterns

| Anti-Pattern | Why Bad | Fix |
|--------------|---------|-----|
| **HiPPO** (Highest Paid Person's Opinion) | Ignores data | Require hypothesis + data |
| **Premature Optimization** | Wasted effort | Research before building |
| **Confirmation Bias** | Miss real insights | Pre-register hypothesis |
| **Changing Metrics Mid-Experiment** | Invalid results | Lock metrics before start |

---

## Observability

### Key Metrics
- **Research Velocity:** Questions answered/week
- **Experiment Success Rate:** % with conclusive results
- **Time to Insight:** Question → Actionable finding
- **Discovery Conversion:** % of discoveries acted on

### Health Signals
```bash
# Active pipelines
ls ~/.autonomous/paradise-city/rnd/pipelines/ | wc -l

# Pending discoveries
cat ~/.autonomous/paradise-city/lab/discoveries/*.json | grep -c '"status": "pending"'

# Research queue depth
ls ~/.autonomous/paradise-city/library/queue/ 2>/dev/null | wc -l
```

---

## Recovery Playbooks

### Inconclusive Experiment
1. Check sample size (may need more data)
2. Review measurement (noisy metric?)
3. Consider confounding variables
4. Either: increase N, refine metric, or pivot hypothesis

### Research Rabbit Hole
1. Time-box research phases (max 2 hours)
2. Synthesize partial findings
3. Document open questions
4. Move to experiment with best available knowledge

### Discovery Backlog
1. Triage by severity (P1 first)
2. Auto-convert P1 discoveries to directives
3. Batch P3 for weekly review
4. Archive stale discoveries (>30 days untouched)

---

## Future Enhancements

- [ ] MCP tool integration for research
- [ ] LLM-powered synthesis
- [ ] Auto-experiment from discoveries
- [ ] Metrics dashboard
