# Analogical Thinking

## Objective
Apply solutions and patterns from similar domains or problems to the current challenge, leveraging cross-domain knowledge transfer.

## Thinking Patterns
- Identify the core structure of the problem
- Search for similar problems in other domains
- Map solutions from source to target domain
- Adapt for contextual differences
- Validate the analogy holds

## When to Use
- Novel problems with no direct precedent
- When stuck on a technical challenge
- Learning new domains quickly
- Explaining complex concepts
- Innovation through cross-pollination

## Example Application
**Problem:** "How do we handle traffic spikes gracefully?"

**Analogical Search:**
- How do highways handle rush hour? → Variable speed limits, ramp metering
- How do restaurants handle dinner rush? → Reservations, waitlists, overflow seating
- How do hospitals handle emergencies? → Triage, prioritization, surge capacity

**Mapped Solution (from hospitals):**
- **Triage:** Classify requests by priority
- **Prioritization:** Serve critical requests first
- **Surge capacity:** Auto-scale during peaks
- **Overflow:** Queue non-critical requests

**Implementation:** Priority queues + auto-scaling + graceful degradation for low-priority features.
