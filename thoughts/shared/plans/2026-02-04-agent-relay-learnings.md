# Agent Relay Learnings Integration Plan

**Created:** 2026-02-04
**Source:** Agent Relay article analysis
**Status:** IN PROGRESS

---

## Context

Compared Paradise City architecture against Agent Relay's multi-agent orchestration patterns. Found gaps and honest differences worth addressing.

---

## Gap Analysis

### 1. Shadow Agents (HIGH VALUE)

**What they have:** Shadow agents that mirror work and catch lazy implementations before review.

**What we have:** Trust Ladder (passive gating) + Test Track (post-hoc verification).

**Gap:** No active parallel verification. Trust Ladder gates autonomy but doesn't inspect work. Test Track runs after completion.

**Proposed Solution:** Shadow Worker pattern in QA Annex.

```
Factory assigns ticket → Worker executes
                      → Shadow Worker executes same task (different approach)
                      → Comparator evaluates both outputs
                      → Best result wins, discrepancies flagged
```

**Implementation:**
- New module: `testtrack/shadow.py`
- Shadow profiles in `immigration/shadow_profiles/`
- Grid events: `shadow.assigned`, `shadow.completed`, `shadow.divergence`
- Trigger: P0/P1 tickets automatically get shadows

**Effort:** Medium (2-3 days)
**Risk:** Doubles compute cost. Need selective triggering.

---

### 2. Trajectory Narratives (MEDIUM VALUE)

**What they have:** Structured chapter-based narratives of how tasks were solved.

```json
{
  "chapters": [
    {"title": "Investigation", "events": [...]},
    {"title": "Implementation", "events": [...]},
    {"title": "Retrospective", "summary": "..."}
  ]
}
```

**What we have:** Memory v2 stores discrete facts with FSRS-6 decay. Loses the narrative thread.

**Gap:** Can retrieve "what we learned" but not "how we got there."

**Proposed Solution:** Trajectory layer on top of Memory v2.

```
Ticket Complete → lifecycle.record_completion()
              → trajectory.capture(ticket, events, decisions)
              → Stored as narrative in ~/.autonomous/paradise-city/trajectories/
              → Memory v2 indexes key learnings from trajectory
```

**Implementation:**
- New module: `infrastructure/trajectory.py`
- Schema: chapters, events, retrospective, confidence
- CLI: `python -m infrastructure.trajectory show TKT-123`
- Hook into lifecycle.py completion flow

**Effort:** Low-Medium (1-2 days)
**Risk:** Low. Additive, doesn't change existing flows.

---

### 3. CLI Personality Matching (LOW-MEDIUM VALUE)

**What they have:** Match CLI to communication style.
- Claude → Lead/Reviewer (communicates well, interruptible)
- Codex → Deep implementation (heads-down, hard to interrupt)
- Cursor → Rapid iteration (fast feedback loops)

**What we have:** Customs routes by task complexity tier (fast/balanced/powerful), not by agent personality.

**Gap:** We optimize for capability, not communication fit.

**Proposed Solution:** Extend Customs with personality dimension.

```python
# Current
route(task="implement auth", tier="balanced")

# Proposed
route(task="implement auth", tier="balanced", style="deep_focus")
route(task="coordinate team", tier="fast", style="communicative")
```

**Implementation:**
- Extend `customs/models.py` with `CommunicationStyle` enum
- Add style hints to routing logic
- Map styles to provider preferences in Embassy

**Effort:** Low (half day)
**Risk:** Low. Optional parameter, backward compatible.

---

### 4. Simplicity Audit (ONGOING)

**Honest assessment:** Paradise City has more infrastructure but Agent Relay ships with ~10 lines of config.

**Question:** Is the complexity justified?

**Proposed Action:** Audit each building for:
1. Is it actually used?
2. Could it be simpler?
3. Is the abstraction earning its keep?

**Candidates for simplification:**
- Charter system: Do we need full CHARTER.md files or would a simpler capability list suffice?
- Spawn interface: Is the Immigration → Factory handshake too ceremonial?
- Grid: Is microsecond latency actually needed when agents think in seconds?

**Effort:** Ongoing, 1 sprint
**Risk:** Simplification might remove power we'll want later.

---

## Priority Ranking

| Gap | Value | Effort | Priority |
|-----|-------|--------|----------|
| Shadow Agents | High | Medium | **P1** |
| Trajectory Narratives | Medium | Low-Medium | **P2** |
| CLI Personality | Low-Medium | Low | **P3** |
| Simplicity Audit | Medium | Ongoing | **P4** |

---

## Sprint Proposal

### Sprint A: Shadow Workers (3 days)

- [x] 1. Design shadow worker protocol
- [x] 2. Implement `testtrack/shadow.py`
- [x] 3. Create shadow spawn profiles
- [x] 4. Add Grid events for shadow lifecycle
- [x] 5. Integrate with Factory ticket assignment
- [ ] 6. Test with P1 ticket

### Sprint B: Trajectories (2 days)

- [x] 1. Design trajectory schema
- [x] 2. Implement `infrastructure/trajectory.py`
- [x] 3. Hook into lifecycle completion
- [x] 4. Add CLI for trajectory viewing (in trajectory.py main())
- [x] 5. Index key learnings into Memory v2 (_index_to_memory())

### Sprint C: Personality Routing (0.5 days)

- [x] 1. Add `CommunicationStyle` to Customs (customs/models.py)
- [x] 2. Map styles to Embassy providers (_apply_style_constraint)
- [x] 3. Update routing logic (route_with_style)

---

## Open Questions

1. **Shadow cost:** How do we decide which tickets get shadows? All P0/P1? Random sampling?

2. **Trajectory storage:** Flat files or SQLite? Trajectories are narrative, might benefit from full-text search.

3. **Personality data:** Where do we get communication style data for each provider? Hardcode from article's observations or measure empirically?

4. **Simplicity vs Power:** Is the goal to match Agent Relay's simplicity or to justify our complexity with demonstrable value?

---

## Success Criteria

- [ ] Shadow worker catches at least one lazy implementation in first week
- [ ] Trajectory helps agent in new session understand past work (qualitative)
- [ ] No increase in ticket completion time despite added overhead
- [ ] At least one simplification shipped from audit

---

**Next Step:** Complete Sprint A (Factory integration + P1 test), then finish Sprint B lifecycle hooks.
