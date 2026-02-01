# Infrastructure Protocol

**Building:** Infrastructure
**Purpose:** Shared Services
**Status:** Active
**Last Updated:** 2026-01-23
**Completion:** 100%

---

## Components

### Briefing Room
Assembles context packets for agents before they start work.

```
~/.autonomous/paradise-city/infrastructure/briefing/
```

### Dispatch Board
City-wide visibility into active work.

```
~/.autonomous/paradise-city/infrastructure/dispatch/
```

### Standards Office
Code, documentation, and communication standards.

```
~/.autonomous/paradise-city/infrastructure/standards/
├── code.md
├── docs.md
└── comms.md
```

### Learning Loop
Records outcomes and improves over time.

```
~/.autonomous/paradise-city/infrastructure/learning/
├── successes/
└── failures/
```

### Escalation
Rules for when to escalate to the Mayor.

```
~/.autonomous/paradise-city/infrastructure/escalation/
└── rules.json
```

## Integration

All buildings use infrastructure services:
- Agents get briefings before work
- Status flows to dispatch board
- All work follows standards
- Outcomes are recorded for learning

---

## Capabilities

- **Briefing Room:** Context packet assembly via `briefing.py` (BriefingAssembler, BriefingPacket)
- **Dispatch Board:** City-wide work aggregation via `dispatch.py` (DispatchBoard, WorkItem)
- **Standards Office:** Code, documentation, and communication standards (see `standards/`)
- **Learning Loop:** Outcome recording and pattern identification (see `learning.py`)

## Integration Points

- **To All Buildings:** Briefing packets before work starts
- **From All Buildings:** Work status and completion reports
- **Standards:** Referenced by all buildings for consistency

## Known Issues

- None

---

## Expert Patterns

### Double-Loop Learning
```
Single Loop: Outcome → Adjust Action
Double Loop: Outcome → Question Assumptions → Adjust Strategy
```
- **Single loop:** "That failed, try different parameters"
- **Double loop:** "That failed, was our approach wrong?"

### SECI Model (Knowledge Creation)
```
┌───────────────┬───────────────┐
│ Socialization │Externalization│
│ (tacit→tacit) │(tacit→explicit)│
├───────────────┼───────────────┤
│Internalization│  Combination  │
│(explicit→tacit)│(explicit→exp) │
└───────────────┴───────────────┘
```
- **Socialization:** Agents learn by observing each other
- **Externalization:** Capture learnings in documentation
- **Combination:** Merge learnings into patterns
- **Internalization:** Apply patterns automatically

### Briefing Assembly Pattern
```
Context Sources:
├── Task description (what to do)
├── Relevant memories (what we learned)
├── Active constraints (budget, time)
├── Related work (what else is happening)
└── Escalation rules (when to ask for help)
```

### Outcome Recording
Every completed task records:
1. **What:** Task ID, description
2. **How:** Approach taken, tools used
3. **Result:** Success/failure, metrics
4. **Why:** Root cause if failed, key factor if succeeded
5. **Learn:** Generalized insight

---

## Decision Trees

### Briefing Depth Selection
```
Agent starting work
    │
    ├─ New domain? ────────────► Full briefing (all context)
    │
    ├─ Continuation? ──────────► Delta briefing (what changed)
    │
    ├─ Routine task? ──────────► Minimal briefing (just task)
    │
    └─ Emergency? ─────────────► Critical only (constraints + escalation)
```

### Escalation Path
```
Issue encountered
    │
    ├─ Within budget/time? ────► Handle locally
    │
    ├─ Exceeds local authority? ► Escalate to Control Tower
    │
    ├─ Affects other buildings? ► Escalate + notify affected
    │
    └─ Critical/security? ─────► Escalate to Mayor (human)
```

---

## Anti-Patterns

| Anti-Pattern | Why It's Bad | Fix |
|--------------|--------------|-----|
| **Briefing bloat** | Too much context = noise | Prioritize relevance |
| **Learning amnesia** | Not recording outcomes | Require outcome capture |
| **Silo learning** | One building learns, others don't | Share via Memory |
| **Escalation fear** | Problems fester | Clear escalation rules |

---

## Observability

### Metrics to Track
- **Briefing assembly time:** Latency to prepare context
- **Learning capture rate:** % of tasks with recorded outcomes
- **Escalation frequency:** How often rules trigger
- **Dispatch board accuracy:** Active vs actual work

### Health Indicators
| Metric | Good | Concerning |
|--------|------|------------|
| Learning capture | > 90% | < 70% |
| Escalation rate | < 10% | > 25% |
| Briefing latency | < 500ms | > 2s |

---

## Recovery Playbooks

### Briefing Assembly Failure
1. Use minimal briefing (task only)
2. Log degraded mode
3. Alert if Memory unavailable
4. Continue work with reduced context

### Dispatch Board Stale
1. Force refresh from all buildings
2. Reconcile active work vs board state
3. Remove completed/orphaned entries
4. Set refresh interval if needed

### Learning Loop Broken
1. Check outcome recording is enabled
2. Verify disk space for storage
3. Review recent entries for corruption
4. Restore from backup if needed

### Escalation Storm
1. Detect high escalation rate (>30%)
2. Review escalation rules for over-sensitivity
3. Adjust thresholds temporarily
4. Batch similar escalations

---

## Future Enhancements

- Automated briefing generation
- Real-time dispatch board updates
- Machine learning for pattern recognition in learning loop
