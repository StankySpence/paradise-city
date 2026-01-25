# Lab Protocol

**Building:** Lab
**Purpose:** Experiments & Prototypes
**Status:** Active
**Last Updated:** 2026-01-23
**Completion:** 100%

---

## The Metaphor

The Lab is where ideas get tested. Sketches become experiments, experiments iterate, and successful iterations become artifacts ready for production.

## Workflow

```
SKETCH → EXPERIMENT → ITERATE → ARTIFACT
```

| Stage | Description |
|-------|-------------|
| **Sketch** | Initial concept or idea |
| **Experiment** | Quick test of the concept |
| **Iterate** | Refine based on results |
| **Artifact** | Polished prototype ready for implementation |

## Directory Structure (Runtime)

```
~/.autonomous/paradise-city/lab/
├── sketches/         # Early concepts
├── experiments/      # Active experiments
├── iterations/       # Work in progress
├── artifacts/        # Finished prototypes
└── config/
```

## Integration

- **From Library:** Research complete, prototype needed
- **From City Hall:** Design directive
- **To Factory:** Prototype complete, ready to implement

## Signals

| Signal | Meaning |
|--------|---------|
| `SKETCH_NEW` | New concept |
| `EXPERIMENT_RUNNING` | Testing in progress |
| `ARTIFACT_READY` | Prototype complete |

---

## Capabilities

- Discovery system via `lab.py` and `discovery.py`
- Issue scanning (DX issues, missing docs, code smells, performance, security)
- Improvement tracking and prioritization
- Integration with Factory for implementation

## Integration Points

- **From Library:** Research complete, prototype needed
- **From Control Tower:** Design directive
- **To Factory:** Prototype complete, ready to implement

## Known Issues

- None

## Future Enhancements

- Automated experiment execution
- A/B testing framework
- Prototype versioning
