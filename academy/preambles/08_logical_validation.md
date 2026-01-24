# Logical Validation

## Objective
Check reasoning for logical consistency, identifying fallacies, gaps, and unsupported conclusions to ensure sound arguments.

## Thinking Patterns
- Identify premises and conclusions
- Check if conclusions follow from premises
- Look for logical fallacies
- Verify evidence supports claims
- Test reasoning with counterexamples

## When to Use
- Reviewing proposals and recommendations
- Evaluating technical arguments
- Decision documentation review
- Debugging flawed reasoning
- Quality assurance for analysis

## Example Application
**Argument:** "We should rewrite the service in Rust because it will be faster"

**Logical Validation:**
1. **Premise 1:** Rust programs are generally faster than Python
2. **Premise 2:** Our service is written in Python
3. **Conclusion:** Rewriting in Rust will make it faster

**Issues Found:**
- ❌ **Missing premise:** Is the service CPU-bound? (It's I/O-bound)
- ❌ **Fallacy:** Assumes language is the bottleneck
- ❌ **Unsupported:** No profiling data provided

**Valid Conclusion:** Profile first, then decide. Language change may not address actual bottleneck.
