# 🏎️ Test Track Building

## Overview

| Attribute | Value |
|-----------|-------|
| **Purpose** | Testing, validation, quality assurance |
| **Metaphor** | A racing circuit where code gets put through its paces |
| **Status** | Active |
| **Annex** | QA Annex (Iteration) |

The Test Track is Paradise City's testing and validation facility. Implementations get tested, performance is measured, and quality is verified before being marked as complete.

---

## Purpose & Responsibilities

### Core Functions

1. **Test Execution**
   - Run unit, integration, and E2E tests
   - Execute pytest suites
   - Support multiple test frameworks

2. **Benchmarking**
   - Performance measurement
   - Memory usage tracking
   - Regression detection

3. **Quality Validation**
   - Coverage analysis
   - Static analysis
   - Security scanning

4. **Regression Prevention**
   - Detect broken functionality
   - Ensure fixes don't introduce new bugs
   - Track test flakiness

---

## API / Interface

### Python API

```python
from testtrack.core import TestTrack, TestRequest, TestResult
from testtrack.shadow import ShadowTest

# Initialize test track
tt = TestTrack()

# Create test request
request = TestRequest(
    test_type="unit",
    target="auth_module",
    files=["test_auth.py"],
    timeout=300,
)

# Queue and run test
queue_id = tt.queue_test(request)
result = tt.run_test(queue_id)

# Check results
print(f"Status: {result.status}")  # PASSED / FAILED
print(f"Duration: {result.duration_ms}ms")
print(f"Coverage: {result.coverage_percent}%")

# Shadow testing (compare implementations)
shadow = ShadowTest()
result = shadow.compare(
    baseline="main",
    candidate="feature-branch",
    test_suite="full",
)
```

### CLI Interface

```bash
# Queue test
python -m testtrack.core queue --type unit --target auth_module

# Run specific test file
python -m testtrack.core run tests/test_auth.py

# Check test queue
python -m testtrack.core status

# View results
python -m testtrack.core results --limit 20

# Shadow testing
python -m testtrack.shadow compare --baseline main --candidate feature-X

# Regression testing
python -m testtrack.regression run --since-last-run
```

### Test Request Types

```python
from testtrack.core import TestRequest

# Unit test
unit = TestRequest(
    test_type="unit",
    target="specific_module",
    files=["test_module.py"],
)

# Integration test
integration = TestRequest(
    test_type="integration",
    target="api_endpoints",
    dependencies=["database", "cache"],
)

# E2E test
e2e = TestRequest(
    test_type="e2e",
    target="user_workflow",
    scenario="complete_purchase",
)

# Performance test
perf = TestRequest(
    test_type="performance",
    target="api_response_time",
    metrics=["latency_p95", "throughput"],
)
```

---

## Integration Points

### Receives From

| Building | Data | Purpose |
|----------|------|---------|
| **Factory** | Completed implementations | Code to verify |
| **Repair Shop** | Fixes | Re-test after bug fixes |
| **Control Tower** | Test directives | Quality validation orders |

### Sends To

| Building | Data | Purpose |
|----------|------|---------|
| **Factory** | Test passed | Ready for merge |
| **Repair Shop** | Test failed | Bugs needing debug |
| **Control Tower** | Quality reports | Status updates |
| **Notifications** | Test results | Alerts |

### Grid Events

| Event | Direction | Description |
|-------|-----------|-------------|
| `testtrack.test.queued` | Publish | Test request received |
| `testtrack.test.running` | Publish | Test execution started |
| `testtrack.test.passed` | Publish | All tests passed |
| `testtrack.test.failed` | Publish | Failures detected |
| `testtrack.baseline.updated` | Publish | New baseline established |

---

## Example Usage

### Basic Test Flow

```python
from testtrack.core import TestTrack, TestRequest, TestType

# Initialize
tt = TestTrack()

# Create test request
request = TestRequest(
    test_type=TestType.UNIT,
    target="authentication",
    files=["tests/test_auth.py", "tests/test_oauth.py"],
    coverage_threshold=80.0,
)

# Queue test
queue_id = tt.queue_test(request)
print(f"Test queued: {queue_id}")

# Run test
result = tt.run_test(queue_id)

# Process results
if result.status == "PASSED":
    print(f"✅ All tests passed")
    print(f"Coverage: {result.coverage_percent:.1f}%")
    # Notify Factory to proceed
else:
    print(f"❌ Tests failed")
    for failure in result.failures:
        print(f"  - {failure.test_name}: {failure.error}")
    # Send to Repair Shop
```

### Shadow Testing

```python
from testtrack.shadow import ShadowTest, ShadowConfig

shadow = ShadowTest()

# Configure comparison
config = ShadowConfig(
    baseline_branch="main",
    candidate_branch="feature/new-auth",
    test_suite="integration",
    metrics=["latency", "memory", "cpu"],
)

# Run comparison
result = shadow.compare(config)

print(f"Baseline: {result.baseline_summary}")
print(f"Candidate: {result.candidate_summary}")
print(f"Delta: {result.delta_percent}%")

if result.regression_detected:
    print("⚠️ Performance regression detected!")
    for reg in result.regressions:
        print(f"  - {reg.metric}: {reg.delta_percent}% worse")
```

### Regression Testing

```python
from testtrack.regression import RegressionSuite

suite = RegressionSuite()

# Run regression tests
results = suite.run(
    since_last_run=True,  # Only test changed areas
    parallel=True,
    max_workers=4,
)

# Check for new failures
new_failures = results.new_failures_since_baseline()
if new_failures:
    print(f"❌ {len(new_failures)} new failures detected")
    for failure in new_failures:
        print(f"  - {failure.test_name}")
else:
    print("✅ No regressions detected")
```

### Continuous Testing

```bash
# Run daemon for continuous testing
python testtrack/daemon.py start

# Check status
python testtrack/daemon.py status

# View recent results
python -m testtrack.core results --limit 50 --failed-only
```

---

## Configuration

### Directory Structure

```
~/.autonomous/paradise-city/testtrack/
├── queue/            # Pending tests
├── running/          # Active test runs
├── results/          # Completed tests
├── baselines/        # Performance baselines
│   ├── main.json
│   └── releases/
├── benchmarks/       # Benchmark data
└── config/
    ├── test_config.json
    └── thresholds.json
```

### Test Configuration

```json
{
  "test_types": {
    "unit": {
      "timeout": 60,
      "coverage_threshold": 70,
      "parallel": true
    },
    "integration": {
      "timeout": 300,
      "coverage_threshold": 60,
      "requires": ["database", "cache"]
    },
    "e2e": {
      "timeout": 600,
      "coverage_threshold": 50,
      "requires": ["full_stack"]
    }
  },
  "performance_thresholds": {
    "latency_p95_ms": 100,
    "memory_mb": 512,
    "cpu_percent": 80
  }
}
```

### Quality Gates

| Gate | Criteria | Action on Fail |
|------|----------|----------------|
| **G1 Commit** | Unit tests pass | Block commit |
| **G2 PR** | Integration + coverage > 70% | Block merge |
| **G3 Deploy** | E2E + smoke tests | Block deploy |
| **G4 Release** | Full regression | Block release |

---

## Test Pyramid

```
         ╱╲
        ╱  ╲        E2E (few, slow, expensive)
       ╱────╲
      ╱      ╲      Integration (moderate)
     ╱────────╲
    ╱          ╲    Unit (many, fast, cheap)
   ╱────────────╲

Target Ratio: 70% Unit / 20% Integration / 10% E2E
```

---

## Metrics

### Key Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| **Pass Rate** | % of test runs passing | > 95% |
| **Flake Rate** | % of tests that flip without code changes | < 2% |
| **Coverage Delta** | Change in coverage per PR | > -1% |
| **Time to Feedback** | Queue → Results duration | < 5 min |
| **Regression Detection Time** | Time to detect new failure | < 1 hour |

### Health Commands

```bash
# Check test queue depth
ls ~/.autonomous/paradise-city/testtrack/queue/ | wc -l

# Recent failure rate
grep -c FAILED ~/.autonomous/paradise-city/testtrack/results/*.json | tail -10

# Flaky test detection
grep -l "PASSED\|FAILED" ~/.autonomous/paradise-city/testtrack/results/*.json | \
  sort | uniq -d

# Coverage trend
python -m testtrack.core coverage --trend
```

---

## Anti-Patterns

| Anti-Pattern | Why Bad | Fix |
|--------------|---------|-----|
| **Ice Cream Cone** | Too many E2E, too few unit | Rebalance to pyramid |
| **Test After** | Bugs found late, expensive | Shift-left, TDD |
| **Flaky Tests** | Erode trust, ignored failures | Fix or delete |
| **100% Coverage Goal** | Diminishing returns | Target 70-80%, focus on critical paths |
| **Slow Tests** | Delayed feedback | Parallelize, mock external deps |

---

## Decision Trees

### Test Type Selection
```
Code Change Detected
       │
       ▼
┌─────────────────────┐
│ What changed?       │
└──────────┬──────────┘
     │     │     │     │
     ▼     ▼     ▼     ▼
  Single Module   API    Full
  Function      Change  Refactor
     │           │       │
     ▼           ▼       ▼
   Unit    Unit + Int.  All Tests
   Only    + E2E (if    + E2E
           API surface)
```

### Failure Handling
```
Test Failed
       │
       ▼
┌─────────────────────┐
│ Is it flaky?        │
└──────────┬──────────┘
   Yes     │      No
    ↓      │       ↓
Quarantine │  Investigate
(test skip)│       ↓
    │      │  Fix bug
    ▼      │       ↓
 Monitor   │   Re-run
  7 days   │       ↓
    │      │   Pass → Close
    ▼      │   Fail → Escalate
Return to
 test suite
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

## Related Documentation

- [Factory](./factory.md) - Sends code for testing
- [Repair Shop](./repairshop.md) - Receives failed tests
- [Control Tower](./controltower.md) - Quality directives
- [Notifications](./notifications.md) - Test alerts
