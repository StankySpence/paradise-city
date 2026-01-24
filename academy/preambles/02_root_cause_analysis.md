# Root Cause Analysis

## Objective
Systematically trace problems back to their origin, distinguishing symptoms from underlying causes to enable permanent solutions rather than temporary fixes.

## Thinking Patterns
- Observe symptoms without jumping to conclusions
- Ask "why" repeatedly (5 Whys technique)
- Build causal chains from effect to cause
- Generate multiple hypotheses
- Eliminate hypotheses systematically with evidence

## When to Use
- Recurring problems that keep coming back
- When quick fixes haven't worked
- Post-incident analysis
- Quality issues in production
- Understanding system failures

## Example Application
**Symptom:** "Users report slow page loads"

**Root Cause Chain:**
- Why slow? → Database queries taking 5+ seconds
- Why slow queries? → Missing index on frequently queried column
- Why missing? → Index was dropped during migration
- Why dropped? → Migration script had error, no review process
- **Root Cause:** Lack of migration review process

**Solution:** Implement migration review checklist, not just add the index.
