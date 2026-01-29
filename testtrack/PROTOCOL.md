# Test Track Protocol

**Building:** Test Track
**Purpose:** Testing & Benchmarks
**Status:** Active
**Last Updated:** 2026-01-27
**Completion:** 100%

---

## The Metaphor

The Test Track is a racing circuit for code. Implementations get put through their paces, performance is measured, and quality is verified.

## Workflow

```
QUEUE → RUN → ANALYZE → REPORT
```

| Stage | Description |
|-------|-------------|
| **Queue** | Test request arrives |
| **Run** | Execute test suite |
| **Analyze** | Evaluate results |
| **Report** | Generate pass/fail report |

## Directory Structure (Runtime)

```
~/.autonomous/paradise-city/testtrack/
├── queue/            # Pending tests
├── running/          # Active test runs
├── results/          # Completed tests
├── benchmarks/       # Performance benchmarks
└── config/
```

## Test Types

| Type | Description |
|------|-------------|
| **Unit** | Individual function tests |
| **Integration** | Multi-component tests |
| **E2E** | Full workflow tests |
| **Performance** | Speed/memory benchmarks |
| **Regression** | Ensure no breakage |

## Reasoning Modes

Test Track uses modes for quality assessment:
- **#10 Statistical** - What do the numbers say?
- **#49 Robust** - Does it handle edge cases?
- **#80 Debiasing** - Are we missing test cases?

## Integration

- **From Factory:** Implementation ready for testing
- **From Repair Shop:** Fix needs verification
- **To Factory:** Tests passed, ready for merge
- **To Repair Shop:** Tests failed, needs debugging

## Signals

| Signal | Meaning |
|--------|---------|
| `TEST_QUEUED` | Test request received |
| `TEST_RUNNING` | Execution in progress |
| `TEST_PASSED` | All tests pass |
| `TEST_FAILED` | Failures detected |

---

## Capabilities

- Test execution and result analysis via `testtrack.py`
- Test queue management
- Performance benchmarking
- Integration with pytest and other test frameworks

## Integration Points

- **From Factory:** Implementation ready for testing
- **From Repair Shop:** Fix needs verification
- **To Factory:** Tests passed, ready for merge
- **To Repair Shop:** Tests failed, needs debugging

## Known Issues

### Security Vulnerabilities - ALL FIXED ✅

| ID | Location | Issue | Status |
|----|----------|-------|--------|
| V2 | `core.py` | `shell=True` in subprocess call | **FIXED** - Uses shlex.split |

### Security Hardening Complete

See `SECURITY.md` for full security architecture.

**Implemented:**
- Uses `shlex.split()` to parse commands safely
- Catches `ValueError` from malformed commands
- Uses `shell=False` for all subprocess calls
- Timeouts prevent runaway processes

### Secure Patterns

When implementing Test Track features:
1. **Never use `shell=True`** - Use `shlex.split()` + `shell=False`
2. **Validate test paths** - Ensure paths stay within allowed directories
3. **Sanitize test names** - Filter special characters from test identifiers
4. **Use timeouts** - Prevent runaway test processes

---

## Expert Patterns

### Test Pyramid
```
         ╱╲
        ╱  ╲        E2E (few, slow, expensive)
       ╱────╲
      ╱      ╲      Integration (moderate)
     ╱────────╲
    ╱          ╲    Unit (many, fast, cheap)
   ╱────────────╲
```
**Target Ratio:** 70% Unit / 20% Integration / 10% E2E

### Shift-Left Testing
- Test early in pipeline, not at the end
- Unit tests run on every commit
- Integration tests run on PR
- E2E tests run on merge to main

### Quality Gates
| Gate | Criteria | Action on Fail |
|------|----------|----------------|
| **G1 Commit** | Unit tests pass | Block commit |
| **G2 PR** | Integration + coverage > 70% | Block merge |
| **G3 Deploy** | E2E + smoke tests | Block deploy |
| **G4 Release** | Full regression | Block release |

---

## Decision Trees

```
                    ┌─────────────────────┐
                    │ Test Request        │
                    └──────────┬──────────┘
                               ↓
                    ┌─────────────────────┐
                    │ What changed?       │
                    └──────────┬──────────┘
            ┌──────────┬───────┴───────┬──────────┐
            ↓          ↓               ↓          ↓
         Single     Module          API        Full
         Function   Change         Change     Refactor
            ↓          ↓               ↓          ↓
         Unit      Unit +         Unit +      All Tests
         Only      Integration   Integration    + E2E
                                    + E2E
```

---

## Anti-Patterns

| Anti-Pattern | Why Bad | Fix |
|--------------|---------|-----|
| **Ice Cream Cone** | Too many E2E, too few unit | Rebalance to pyramid |
| **Test After** | Bugs found late, expensive | Shift-left, TDD |
| **Flaky Tests** | Erode trust, ignored failures | Fix or delete flaky tests |
| **100% Coverage Goal** | Diminishing returns, slow tests | Target 70-80%, focus on critical paths |

---

## Observability

### Key Metrics
- **Pass Rate:** % of test runs passing
- **Flake Rate:** % of tests that flip without code changes
- **Coverage Delta:** Change in coverage per PR
- **Time to Feedback:** Queue → Results duration

### Health Signals
```bash
# Check test queue depth
ls ~/.autonomous/paradise-city/testtrack/queue/ | wc -l

# Recent failure rate
grep -c FAILED ~/.autonomous/paradise-city/testtrack/results/*.json | tail -10

# Flaky test detection
grep -l "PASSED\|FAILED" ~/.autonomous/paradise-city/testtrack/results/*.json | sort | uniq -d
```

---

## Recovery Playbooks

### Test Queue Backup
1. Check for hung test runs in `running/`
2. Kill stale runs (> 30 min)
3. Increase parallelism if capacity allows
4. Prioritize P0/P1 tests, defer P3

### Flaky Test Outbreak
1. Quarantine flaky tests (skip, don't delete)
2. Investigate common causes (timing, state, external deps)
3. Fix or rewrite offenders
4. Graduate back when stable for 7 days

### Coverage Drop
1. Identify uncovered new code
2. Generate test stubs for critical paths
3. Assign to Repair Shop if complex
4. Block merge until coverage restored

---

## Future Enhancements

- Parallel test execution
- Test result caching
- Coverage reporting integration
