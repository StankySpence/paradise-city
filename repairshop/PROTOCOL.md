# Repair Shop Protocol

**Building:** Repair Shop
**Purpose:** Debug & Code Review
**Status:** Draft

---

## The Metaphor

The Repair Shop is an auto shop for code. Bugs come in for diagnosis, get fixed in surgery, and leave verified. Code reviews happen here too.

## Workflow

```
INTAKE → DIAGNOSE → FIX → VERIFY
```

| Stage | Description |
|-------|-------------|
| **Intake** | Bug report or review request arrives |
| **Diagnose** | Root cause analysis |
| **Fix** | Implement the solution |
| **Verify** | Confirm fix works |

## Directory Structure (Runtime)

```
~/.autonomous/paradise-city/repairshop/
├── intake/           # Incoming bugs/reviews
├── surgery/          # Active fixes
├── reviews/          # Code review requests
├── verified/         # Completed fixes
└── config/
```

## Reasoning Modes

Repair Shop primarily uses DIAGNOSTIC cluster modes:
- **#41 Diagnostic Reasoning** - What symptoms indicate what causes?
- **#39 Counterfactual** - What if we changed X?
- **#40 Mechanistic** - How does this system actually work?
- **#79 Adversarial** - How could this fail?

## Integration

- **From Kitchen:** Bug found during implementation
- **From Test Track:** Test failure needs debugging
- **To Kitchen:** Fix complete, ready to merge
- **To Test Track:** Fix needs verification

## Signals

| Signal | Meaning |
|--------|---------|
| `BUG_INTAKE` | New bug report |
| `DIAGNOSIS_COMPLETE` | Root cause found |
| `FIX_READY` | Solution implemented |
| `FIX_VERIFIED` | Fix confirmed working |

---

**Status:** Placeholder - awaiting full protocol definition
