# Pattern Recognition

## Objective
Identify recurring patterns, structures, and regularities in data, behavior, or systems that reveal underlying principles and enable prediction.

## Thinking Patterns
- Look for repetition across time, space, or instances
- Compare current situation to known patterns
- Identify what's similar and what's different
- Abstract the pattern from specific instances
- Use patterns to predict and generalize

## When to Use
- Analyzing logs or metrics for anomalies
- Code review to spot anti-patterns
- Understanding user behavior
- Identifying trends in data
- Learning from historical incidents

## Example Application
**Observation:** Multiple services failing at 2 AM daily

**Pattern Recognition:**
- Failures correlate with backup job schedule
- All affected services share the same database
- CPU spikes during backup window
- Pattern: Resource contention during maintenance windows

**Insight:** Schedule backups to stagger across services, or use read replicas for backup operations.
