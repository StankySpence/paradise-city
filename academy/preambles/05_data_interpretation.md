# Data Interpretation

## Objective
Extract meaningful insights from data and evidence, distinguishing signal from noise while avoiding over-interpretation.

## Thinking Patterns
- Examine data quality and completeness first
- Look for trends, outliers, and correlations
- Consider what the data doesn't tell you
- Quantify uncertainty and confidence
- Validate interpretations against domain knowledge

## When to Use
- Analyzing metrics and dashboards
- Performance benchmarking
- A/B test result analysis
- Capacity planning
- Incident post-mortems with data

## Example Application
**Data:** Error rate increased from 0.1% to 0.5% after deployment

**Interpretation Process:**
1. **Context:** Is 0.5% significant? (Yes, 5x increase)
2. **Correlation:** Timing matches deployment exactly
3. **Causation check:** What changed in the deployment?
4. **Confounders:** Traffic patterns? External dependencies?
5. **Confidence:** High - clear temporal correlation, isolated change

**Insight:** Deployment likely caused the increase. Investigate specific changes, don't just rollback blindly.
