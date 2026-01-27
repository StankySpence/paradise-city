# Gap Analysis

## Objective
Identify discrepancies between current state and desired state, then determine what's needed to bridge the gap.

## Thinking Patterns
- Define current state clearly and honestly
- Define desired state with specific criteria
- Measure the gap quantitatively where possible
- Identify root causes of the gap
- Prioritize actions to close the gap

## When to Use
- Roadmap planning
- Skills assessment and training needs
- Compliance and audit preparation
- Performance improvement initiatives
- Migration planning

## Example Application
**Context:** Team wants to achieve 99.9% uptime

**Current State:**
- Actual uptime: 99.5%
- Monthly downtime: ~3.6 hours
- Main causes: Deployment failures, database issues

**Desired State:**
- Target uptime: 99.9%
- Allowed downtime: ~43 minutes/month
- Zero unplanned outages

**Gap:** 3.1 hours of downtime to eliminate

**Bridge Actions:**
1. Implement blue-green deployments (saves ~2 hours)
2. Add database failover (saves ~1 hour)
3. Improve monitoring for faster response (saves ~30 min)
