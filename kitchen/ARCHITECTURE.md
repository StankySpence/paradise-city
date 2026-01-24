# Kitchen Protocol v2 - Architecture

## Core Principle
**Fractal kitchen**: Each station IS a kitchen. Same patterns at every level.

## Roles

### Human (Owner/Iterator)
- Sets direction, reviews iterations
- NOT involved in execution
- Veto points at iteration boundaries only
- As system improves → less involvement needed

### Thinkers (Deliberate)
- Debate, iterate, refine approaches
- Pass decisions via files (not conversation)
- Expensive, few in number
- Own the "what" and "why"

### Workers (Execute)
- Stateless, parallelizable
- Get ticket → do work → return result
- No debate, just pump output
- Own the "how"

## Directory Structure

```
~/.autonomous/kitchen/
├── sprints/              # Sprint groupings
│   ├── active/           # Current sprint
│   └── completed/        # Historical sprints
├── tickets/              # Incoming work
│   ├── pending/          # Unassigned
│   ├── active/           # In progress
│   └── blocked/          # Waiting on dependencies
├── passes/               # Cross-station handoffs (THE WINDOW)
│   └── {ticket-id}/      # Dependencies for a ticket
├── plates/               # Completed work
│   ├── success/
│   └── failed/
├── stations/
│   ├── grill/            # Core implementation
│   ├── saucier/          # Integration
│   ├── garde-manger/     # Research
│   ├── pastry/           # Polish/UX
│   └── expeditor/        # Orchestration
└── config/
    ├── thresholds.json   # Abort conditions + validation/planning rules
    ├── priorities.json   # Priority definitions
    ├── stations.json     # Station capabilities
    └── schemas/
        ├── ticket.schema.json   # Ticket validation schema
        └── sprint.schema.json   # Sprint validation schema
```

## Sprints

Sprints group related tickets into demoable increments.

### Sprint Structure

```
~/.autonomous/kitchen/sprints/active/sprint-001.json
{
  "id": "sprint-001",
  "goal": "Fix scoring accuracy",
  "tickets": ["ticket-1.0", "ticket-1.1", "ticket-1.2"],
  "status": "active",
  "created": "2026-01-22T10:00:00Z",
  "demo_criteria": "StatusLine shows correct % matching CORE.md spec"
}
```

### Sprint Requirements

Every sprint MUST:
1. **Result in demoable software** - Something you can run and verify
2. **Build incrementally** - Each sprint extends previous work
3. **Have clear completion criteria** - Measurable, testable outcomes

### Sprint Lifecycle

```
PLANNED → ACTIVE → REVIEW → COMPLETE
    ↓
  Tickets created
    ↓
  Sub-agent reviews plan
    ↓
  Human approves
    ↓
  Execute tickets
    ↓
  Demo to human
```

## Ticket Lifecycle

```
NEW → ROUTED → ACTIVE → [BLOCKED] → COMPLETE/FAILED
         ↓
    Station assigned
         ↓
    Workers spawned
         ↓
    Thinkers iterate (human can observe/veto)
         ↓
    Pass to next station OR plate
```

## Ticket Schema

Every ticket MUST include validation criteria.

```json
{
  "id": "ticket-1.1",
  "sprint": "sprint-001",
  "title": "Update point values in dbgt-detector.sh",
  "file": "~/.claude/hooks/dbgt-detector.sh",
  "change": "DBYC: -2 points (line 56), good/fixed: +2 points (line 61)",
  "validation": {
    "type": "command",
    "command": "echo '{\"user_prompt\": \"DBYC\"}' | ~/.claude/hooks/dbgt-detector.sh",
    "expected_pattern": "points.*-2",
    "timeout_ms": 5000
  },
  "status": "pending",
  "station": "grill",
  "priority": "P2"
}
```

### Validation Types

| Type | Description | Example |
|------|-------------|---------|
| `command` | Run shell command, match output | `echo '...' \| hook.sh` |
| `file_exists` | Check file was created | `~/.claude/rules/successes/*.md` |
| `file_contains` | Check file has content | `grep "pattern" file.md` |
| `manual` | Human verifies (last resort) | "Check StatusLine shows %" |

**No validation = ticket rejected.** Every task must be verifiable.

## Thresholds (Abort Conditions)

| Metric | Default | Escalation |
|--------|---------|------------|
| Time per ticket | 10 min | Alert at 5 min |
| Turns per worker | 20 | Alert at 15 |
| Cost per ticket | $0.50 | Alert at $0.25 |
| Blocked duration | 5 min | Auto-escalate |
| Retry count | 3 | Fail ticket |

## Priority Levels

| Level | Name | Behavior |
|-------|------|----------|
| P0 | FIRE | Drop everything, all resources |
| P1 | Urgent | Next in queue, preempt P2+ |
| P2 | Normal | Standard FIFO |
| P3 | Background | Only when idle |

## Cross-Station Collaboration

1. Station A needs input from Station B
2. A writes to `passes/{ticket-id}/need-{station-b}-{what}.md`
3. B picks up, processes, writes `passes/{ticket-id}/have-{what}.md`
4. A polls for `have-*` files, continues when found
5. Timeout → escalate to expeditor

## Heartbeat/Health

Workers write heartbeat every 30s:
```
~/.autonomous/kitchen/health/{worker-id}.json
{
  "last_beat": "2026-01-21T20:00:00",
  "ticket_id": "abc123",
  "station": "grill",
  "status": "working"
}
```

Health Inspector kills workers with stale heartbeats (>2 min).

## Deadlock Detection

Thinker dependency graph checked every 60s:
- A waits for B, B waits for A → cycle detected
- Expeditor breaks tie (oldest request wins)
- Failed thinker gets DB event logged

## File Locking

SQLite-based locks in `~/.autonomous/kitchen/locks.db`:
```sql
CREATE TABLE locks (
  path TEXT PRIMARY KEY,
  holder TEXT,
  acquired_at TEXT,
  expires_at TEXT
);
```

30-second TTL, auto-release on expiry.

## Live Status

Dashboard shows:
- Active tickets per station
- Worker count/health
- Pass queue depth
- Recent completions/failures
- Current cost burn rate

Available via:
- Terminal: `~/.autonomous/dashboard/start.sh`
- API: `localhost:3847/api/kitchen/status`

## Human Role: Iterator, Not Executor

The human is an **Iterator** - they participate in deciding direction, NOT in doing work.

### Human IS Involved In:
- **Iteration boundaries**: Review plan before major phases
- **Direction changes**: "Actually, let's do X instead of Y"
- **Priority calls**: "This is P0, drop everything"
- **Quality gates**: "This meets the bar" or "Try again"
- **Abort decisions**: "This isn't working, stop"

### Human is NOT Involved In:
- Implementation details (workers handle)
- Error recovery (auto-retry handles)
- Resource allocation (orchestrator handles)
- Debugging execution issues (thinkers handle)
- Cross-station coordination (passes handle)

### Iteration Boundary Flow

```
PROPOSE OPTIONS → SUB-AGENT REVIEW → HUMAN CHOOSES → RECORD DECISION → EXECUTE
       ↑                                                                  ↓
       └──────────────────────────────────────────────────────────────────┘

1. Thinkers propose plan (file-based):
   - Sprint goal
   - Tickets with validation criteria
   - Completion checklist

2. SUB-AGENT REVIEW (NEVER SKIP):
   - Check for redundant work (already done?)
   - Verify validation commands are correct
   - Identify missing dependencies
   - Flag technical inaccuracies
   - Returns: REMOVE / ADD / MODIFY suggestions

3. Integrate review feedback into plan

4. Human reviews and chooses:
   - ✅ "Approved" → Execute
   - 🔄 "Modify X" → Refine, re-propose
   - ❌ "Reject" → Thinkers try again

5. RECORD the decision (NEVER SKIP):
   - What was chosen
   - Why (human's reasoning)
   - What was rejected and why
   - Stored in decisions/ directory

6. Workers execute tickets in sprint order

7. Demo completed sprint to human

8. If iteration needed → back to step 1 with context
```

### Sub-Agent Review Gate

Before human review, a sub-agent MUST review the plan:

```
Task(subagent_type="Plan", prompt="Review plan at {path}. Check for:
1. Tasks already done by existing code
2. Missing tasks
3. Incorrect validation commands
4. Wrong task ordering
Return: REMOVE / ADD / MODIFY list")
```

This catches errors that would waste human attention or execution time.

**Skip review = plan rejected.** All plans must pass sub-agent review.

### Decision Recording (NEVER SKIP)

Every iteration boundary creates a decision record:

```
~/.autonomous/kitchen/decisions/{ticket-id}/{timestamp}.md

## Decision: {title}
**Ticket:** {ticket-id}
**Phase:** {iteration number}
**Timestamp:** {ISO timestamp}

### Options Presented
- **A:** {description}
- **B:** {description}
- **C:** {description}

### Choice: {A/B/C/Modified}

### Reasoning
{Human's explanation of why this choice}

### Rejected Alternatives
- **B rejected because:** {reason}
- **C rejected because:** {reason}

### Context for Future
{What should future sessions know about this decision}
```

This creates a learning corpus - the system gets better by studying past decisions.

### Trust Ladder

As system proves itself, human involvement decreases:

| Level | Human Involvement | Trigger |
|-------|-------------------|---------|
| 0 - Learning | Review everything | New system |
| 1 - Apprentice | Review P1+ tickets | <5% failure rate |
| 2 - Journeyman | Review P0 only | <2% failure rate |
| 3 - Master | Exception-based | <1% failure rate |

Currently operating at **Level 0** - human reviews all iteration boundaries.

## Integration with Existing Systems

| System | Role |
|--------|------|
| Audit DB | Tracks all events, occurrence patterns |
| Kitchen Protocol (DB/DBN/DBNM/DBYC) | Feedback on quality |
| Memory Building (Cognee) | Cross-session memory, pattern learning |
| Notion | External sync of learnings |
