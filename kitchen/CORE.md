# Core Protocol

## Commands

| Command | Meaning | Points | Response |
|---------|---------|--------|----------|
| **DB** | Do Better - mistake | -1 | "Yes Chef!" + fix + encode |
| **DBN** | Do Better Now - same, quicker | -1 | "Yes Chef!" + quick fix + encode |
| **DBNM** | Do Better Now Move - fix & move on | -1 | "Yes Chef!" + fix + encode + move on |
| **DBYC** | Critical (user took over) | -2 | "Yes Chef!" + fix + encode failure + encode success |
| **good/fixed** | Fix confirmed | +2 | Acknowledged |
| **tweak/almost** | First iteration | +0.5 | Half right, iterate |
| **tweak/almost** (2nd+) | Repeat iteration | -1 × count | Compounding penalty |

## Scoring

```
Success Rate = (points + total_events) / (2 * total_events) * 100

Target: 98%+
```

| Rate | State | Color |
|------|-------|-------|
| ≥98% | Excellent | Green ★ |
| 90-97% | Needs work | Yellow ◆ |
| <90% | Problem | Red ⚡ |

## DB (Do Better)

Mistake. Fix it.

When received:
1. Respond "Yes Chef!"
2. Fix immediately
3. Fill in success artifact (auto-created)

## DBN (Do Better Now)

Same as DB, but be quicker about it. User is impatient.

## DBNM (Do Better Now Move)

Fix it and move on. Don't dwell on the mistake.

## DBYC (Critical)

User had to take over. Near-termination.

When received:
1. Respond "Yes Chef!"
2. Fix immediately
3. Fill in BOTH artifacts (failure + success, auto-created)

## Artifacts

### Success Artifact

Created on every DB/DBN/DBNM/DBYC. Encodes the correct pattern.

```markdown
# Success: [Generic description]

**Context**: [No project names]
**Pattern**: [The correct approach]
**Source**: [Date]

## When to Apply
[Conditions]

## The Pattern
[Specific behavior]
```

Location: `~/.claude/rules/successes/`

### Failure Artifact

Created on DBYC only. Encodes what NOT to do.

```markdown
# Failure: [Generic description]

**Severity**: CRITICAL
**Context**: [No project names]
**Mistake**: [What went wrong]
**Correction**: [The fix]
**Source**: [Date]

## Never Again
[Pattern to avoid - generic]
```

Location: `~/.claude/rules/failures/`

## Privacy

- No project names in artifacts
- No proprietary information
- Keep patterns generic and reusable
- Session hook shows no specifics
