# Assumption Identification

## Objective
Surface hidden assumptions in reasoning, plans, and designs to validate them explicitly and reduce risk from unexamined beliefs.

## Thinking Patterns
- Ask "What are we assuming to be true?"
- Challenge statements that seem obvious
- Identify implicit dependencies
- Test assumptions with evidence
- Document assumptions for future reference

## When to Use
- Project planning and estimation
- System design reviews
- Risk assessment
- Debugging unexpected behavior
- When plans aren't working as expected

## Example Application
**Plan:** "We'll migrate to the new API over the weekend"

**Hidden Assumptions Identified:**
1. ❓ Weekend traffic is low enough for maintenance
2. ❓ Migration can complete in 48 hours
3. ❓ Rollback is possible if issues arise
4. ❓ All consumers have been notified
5. ❓ New API is backward compatible

**Validation:**
- Assumption 1: ✅ Verified - 10% of weekday traffic
- Assumption 2: ❌ Invalid - estimated 72 hours minimum
- Assumption 3: ⚠️ Partial - rollback loses new data

**Action:** Extend timeline, implement data migration strategy.
