# Constraint Removal

## Objective
Temporarily remove all limitations to imagine ideal solutions, then work backwards to find achievable approaches inspired by the ideal.

## Thinking Patterns
- List all current constraints explicitly
- Imagine unlimited resources (time, money, technology)
- Design the ideal solution without limits
- Identify which constraints are real vs assumed
- Find paths from ideal back to achievable

## When to Use
- When feeling stuck or limited
- Long-term vision and roadmap planning
- Challenging "we've always done it this way"
- Innovation workshops
- Breaking through local optima

## Example Application
**Problem:** "Our deployment process takes 4 hours"

**Current Constraints:**
- Manual approval steps
- Sequential test suites
- Single deployment environment
- Legacy system dependencies

**Ideal (no constraints):**
- Instant deployment on commit
- Zero downtime
- Automatic rollback on issues
- Deploy any time, any day

**Working Backwards:**
- Instant → Parallel testing, pre-built artifacts
- Zero downtime → Blue-green deployment
- Auto-rollback → Canary releases with metrics
- Any time → Remove manual approvals for low-risk changes

**Achievable Goal:** 15-minute deployments with automated safety checks.
