# Paradise City Optimization & Refactor Plan

**Created:** 2026-02-04
**Status:** COMPLETE
**Philosophy:** Simplify where it's bloat, keep where it's earning its weight

---

## Audit Summary

| Metric | Value |
|--------|-------|
| Total Python LOC | ~61,286 |
| Total Python files | 169 |
| Buildings | 18 |
| Health Score | 7.5/10 |

**Architecture is sound.** Issues are ceremony and overlap, not structural.

---

## Optimization Targets

### P0: Consolidate Monitoring (HIGH IMPACT)

**Current state:** 5 files, 1,412 LOC, unclear boundaries

| File | LOC | Purpose |
|------|-----|---------|
| `controltower/monitoring.py` | 713 | Core metrics/alerts |
| `controltower/performance.py` | 249 | Performance profiling |
| `controltower/monitoring_integration.py` | 122 | Setup wrapper |
| `controltower/dashboard.py` | 328 | Rendering |
| `controltower/anomaly_monitor.py` | ? | Statistical analysis |

**Target state:** 2 files, ~900 LOC

| File | Purpose |
|------|---------|
| `controltower/monitoring.py` | Unified metrics, alerts, performance, anomaly detection |
| `controltower/dashboard.py` | Rendering only |

**Action:**
1. Merge `performance.py` into `monitoring.py`
2. Merge `anomaly_monitor.py` into `monitoring.py`
3. Delete `monitoring_integration.py` (move setup into monitoring.__init__)
4. Update all imports

**Effort:** 4-6 hours
**Risk:** Medium - need to verify all consumers

---

### P1: Remove Factory Thin Wrappers (LOW EFFORT, CLEAN WIN)

**Current state:**
- `factory/escalation.py` - Thin wrapper around `controltower.escalation`
- `factory/trust.py` - Thin wrapper around `controltower.trust`

**Problem:** Adds ceremony, no real value. Code should import from source.

**Action:**
1. Find all imports of `factory.escalation` and `factory.trust`
2. Change to `controltower.escalation` and `controltower.trust`
3. Delete both wrapper files
4. Update Factory's `__init__.py`

**Effort:** 1-2 hours
**Risk:** Low - straightforward find/replace

---

### P2: Remove Deprecated Memory v1 (TRIVIAL)

**Current state:** `memory/memory.py` (435 LOC) marked DEPRECATED

**Action:**
1. Verify no active imports of `memory.memory`
2. Delete file
3. Add migration note to `memory/README.md`

**Effort:** 30 minutes
**Risk:** Low - already deprecated

---

### P3: Clarify Dual Escalation Systems (MEDIUM EFFORT)

**Current state:**
- `controltower/escalation.py` (1,099 LOC) - Ticket/work escalation
- `postal/escalation.py` (883 LOC) - Human notification escalation

**Problem:** Both implement alert patterns, both track state in JSONL. Boundary unclear.

**Options:**

A) **Document the boundary** (Low effort)
   - Add clear docstrings explaining each system's scope
   - Add architecture diagram to Museum
   - Accept the duplication

B) **Consolidate** (High effort)
   - Postal escalation delegates to Controltower for policy
   - Postal handles channel/delivery only
   - Single escalation engine with pluggable handlers

**Recommendation:** Option A for now. Consolidation is high-risk refactor for moderate gain.

**Effort:** 2 hours (Option A)
**Risk:** Low

---

### P4: Clean Archive (TRIVIAL)

**Action:**
1. Delete `.archive/factory/decisions.py` (migrated to controltower)
2. Review other .archive contents for safe deletion

**Effort:** 15 minutes
**Risk:** None

---

### P5: Split directives.py (DEFERRED)

**Current state:** `controltower/directives.py` is 1,305 LOC

**Problem:** Large file, multiple concerns (directive parsing, execution, self-improvement)

**Recommendation:** Defer. File is actively maintained, split would be disruptive. Revisit when it hits 2,000 LOC.

---

## Execution Order

| Sprint | Tasks | Effort | LOC Reduction |
|--------|-------|--------|---------------|
| **Sprint 1** | P1 (wrappers) + P2 (memory v1) + P4 (archive) | 2 hours | ~500 LOC |
| **Sprint 2** | P0 (monitoring consolidation) | 5 hours | ~500 LOC |
| **Sprint 3** | P3 (escalation docs) | 2 hours | 0 LOC (clarity) |

**Total effort:** ~9 hours
**Total LOC reduction:** ~1,000 LOC
**Complexity reduction:** High (fewer files, clearer boundaries)

---

## What We're NOT Changing

| Component | Reason to Keep |
|-----------|----------------|
| Charter system | Building-scoped isolation is valuable |
| Immigration spawn_interface | Clean separation of concerns |
| Grid pub/sub | Decouples buildings effectively |
| Memory v2 FSRS-6 | Research-backed, working well |
| Trust Ladder | Automated autonomy gating is unique value |

---

## Success Criteria

- [x] Monitoring: 5 files → 3 files (monitoring.py + dashboard.py + anomaly_monitor.py)
- [x] Factory wrappers: Deleted (escalation.py, trust.py)
- [x] Memory v1: Archived to .archive/memory/ with deprecation warnings
- [x] Escalation: Clear documentation
- [x] All imports updated and verified

---

## Relationship to Agent Relay Learnings

This optimization plan is **complementary** to the Agent Relay learnings plan:

1. **Optimization first** - Clean the house before adding features
2. **Then Shadow Workers** - P1 from Agent Relay plan
3. **Then Trajectories** - P2 from Agent Relay plan

Leaner codebase makes new features easier to integrate.

---

**Next Step:** Complete. Next: Agent Relay learnings (Shadow Workers, Trajectories)
