# Repair Shop Protocol

**Building:** Repair Shop
**Purpose:** Debug & Code Review
**Status:** Active
**Last Updated:** 2026-01-23
**Completion:** 100%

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

- **From Factory:** Bug found during implementation
- **From Test Track:** Test failure needs debugging
- **To Factory:** Fix complete, ready to merge
- **To Test Track:** Fix needs verification

## Signals

| Signal | Meaning |
|--------|---------|
| `BUG_INTAKE` | New bug report |
| `DIAGNOSIS_COMPLETE` | Root cause found |
| `FIX_READY` | Solution implemented |
| `FIX_VERIFIED` | Fix confirmed working |

---

## Capabilities

- Diagnostic engine with pattern matching via `repairshop.py`
- Case management (intake, diagnose, fix, verify, escalate)
- Metrics tracking and resolution statistics
- Integration with diagnostic modes from `diagnostic_modes.json`

## Integration Points

- **From Factory:** Bug found during implementation
- **From Test Track:** Test failure needs debugging
- **To Factory:** Fix complete, ready to merge
- **To Test Track:** Fix needs verification

## Known Issues

- None

---

## Expert Patterns

### 5 Whys
Ask "why" 5 times to reach root cause:
```
Bug: API returns 500
Why? → Database query failed
Why? → Connection pool exhausted
Why? → Connections not released
Why? → Missing finally block
Why? → No code review caught it ← ROOT CAUSE
```

### Fishbone Diagram (Ishikawa)
```
        Environment ──┬── Code ──┬── Data
                      │          │
                      ↓          ↓
                    ┌──────────────┐
        Config ────→│    BUG      │←──── Dependencies
                    └──────────────┘
                      ↑          ↑
                      │          │
        Process ──────┴── Human ─┘
```
Check all 6 categories before declaring root cause.

### Binary Search Debugging
For "it worked before" bugs:
1. Find last known good commit
2. Bisect: test midpoint
3. If good, search later half; if bad, search earlier
4. Repeat until single commit identified

---

## Decision Trees

```
                    ┌─────────────────────┐
                    │ Bug Report Arrives  │
                    └──────────┬──────────┘
                               ↓
                    ┌─────────────────────┐
              Yes ← │ Reproducible?       │ → No
               ↓    └─────────────────────┘    ↓
        Diagnose                         Gather More Info
               ↓                               ↓
        ┌─────────────────┐              Request Logs/Steps
        │ Obvious cause?  │                    ↓
  Yes ← └─────────────────┘ → No         Wait for repro
   ↓                          ↓
Fix Directly              Run 5 Whys
   ↓                          ↓
        ┌─────────────────────────────────┐
        │ Root cause in our code?         │
        └──────────┬──────────────────────┘
             Yes ← │ → No (external)
              ↓         ↓
           Fix It    Document Workaround
              ↓
        Send to Test Track
```

---

## Anti-Patterns

| Anti-Pattern | Why Bad | Fix |
|--------------|---------|-----|
| **Symptom Fixing** | Bug returns in new form | Always find root cause |
| **Blame Game** | Hides systemic issues | Focus on process, not people |
| **Fix Without Test** | Same bug recurs | Add regression test with every fix |
| **Solo Debugging** | Tunnel vision | Rubber duck or pair after 30 min |

---

## Observability

### Key Metrics
- **MTTR:** Mean time to repair
- **Recurrence Rate:** % of bugs that come back
- **First-Time Fix Rate:** % fixed without reopening
- **Diagnosis Accuracy:** Root cause correct on first attempt

### Health Signals
```bash
# Check intake backlog
ls ~/.autonomous/paradise-city/repairshop/intake/ | wc -l

# Average time in surgery
find ~/.autonomous/paradise-city/repairshop/surgery/ -mmin +60 | wc -l

# Recurrence check
grep -r "related_to" ~/.autonomous/paradise-city/repairshop/verified/ | wc -l
```

---

## Recovery Playbooks

### Diagnosis Paralysis
1. Time-box diagnosis to 30 min
2. If stuck, add logging and reproduce
3. Use binary search on recent commits
4. Escalate if no progress after 2 hours

### Fix Breaks Something Else
1. Revert immediately
2. Add test for regression
3. Re-diagnose with broader scope
4. Consider if fix was symptom-only

### Recurring Bug
1. Review previous fix - was it root cause?
2. Check for pattern (same file/module/author)
3. Propose systemic fix (linter rule, refactor)
4. Track as "chronic" for priority attention

---

## Future Enhancements

- Machine learning for pattern recognition
- Automated fix suggestions
- Integration with external bug trackers
