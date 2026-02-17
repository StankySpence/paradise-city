# 🔧 Repair Shop Building

## Overview

| Attribute | Value |
|-----------|-------|
| **Purpose** | Debugging, diagnostics, code fixes |
| **Metaphor** | An auto shop for code - bugs come in, get fixed, leave verified |
| **Status** | Active |
| **Annex** | QA Annex (Iteration) |

The Repair Shop handles debugging workflows, root cause analysis, and code fixes. When tests fail or bugs are found, the Repair Shop diagnoses and repairs them.

---

## Purpose & Responsibilities

### Core Functions

1. **Bug Intake**
   - Receive bug reports from Test Track and Factory
   - Categorize issues by severity and type
   - Queue for diagnosis

2. **Root Cause Analysis**
   - Apply diagnostic reasoning patterns
   - Use "5 Whys" for deep analysis
   - Binary search debugging for regressions

3. **Fix Implementation**
   - Generate code fixes
   - Apply patches
   - Document changes

4. **Verification**
   - Re-run tests to confirm fix
   - Check for regressions
   - Update baselines

---

## API / Interface

### Python API

```python
from repairshop.core import RepairShop, Case, CaseStatus, DiagnosticMode

# Initialize repair shop
shop = RepairShop()

# Create new case
case = shop.intake(
    title="Auth module fails on expired tokens",
    description="Token validation throws exception instead of returning False",
    source="testtrack",
    severity="high",
    test_failure="test_auth_expired_token",
    stack_trace=traceback,
)

# Run diagnostics
shop.diagnose(case.id, mode=DiagnosticMode.DEEP)

# Get diagnosis result
diagnosis = shop.get_diagnosis(case.id)
print(f"Root cause: {diagnosis.root_cause}")
print(f"Location: {diagnosis.file}:{diagnosis.line}")

# Implement fix
fix = shop.fix(case.id)
print(f"Files changed: {fix.files_changed}")
print(f"Diff:\n{fix.diff}")

# Verify fix
result = shop.verify(case.id)
if result.success:
    shop.complete(case.id)
    # Returns to Test Track
else:
    shop.escalate(case.id, reason="Fix verification failed")
```

### CLI Interface

```bash
# Intake new bug
python -m repairshop.core intake --title "Bug title" --description "Details" \
    --source testtrack --severity high

# View case queue
python -m repairshop.core queue

# Diagnose case
python -m repairshop.core diagnose CASE-001 --mode deep

# Show diagnosis
python -m repairshop.core show CASE-001

# Implement fix
python -m repairshop.core fix CASE-001

# Verify and complete
python -m repairshop.core verify CASE-001
python -m repairshop.core complete CASE-001

# View metrics
python -m repairshop.core metrics
```

### Diagnostic Modes

```python
from repairshop.core import DiagnosticMode

# Quick diagnostic - surface level check
shop.diagnose(case_id, mode=DiagnosticMode.QUICK)

# Standard diagnostic - full analysis
shop.diagnose(case_id, mode=DiagnosticMode.STANDARD)

# Deep diagnostic - exhaustive investigation
shop.diagnose(case_id, mode=DiagnosticMode.DEEP)

# Regression diagnostic - find when bug was introduced
shop.diagnose(case_id, mode=DiagnosticMode.REGRESSION)
```

---

## Integration Points

### Receives From

| Building | Data | Purpose |
|----------|------|---------|
| **Test Track** | Failed tests | Bugs to fix |
| **Factory** | Failed tickets | Execution failures |
| **Control Tower** | Debug directives | Investigation orders |

### Sends To

| Building | Data | Purpose |
|----------|------|---------|
| **Test Track** | Fixed code | Re-verification |
| **Factory** | Fixes | Re-execution |
| **Museum** | Debug patterns | Knowledge preservation |
| **Memory** | Lessons learned | Pattern storage |

### Grid Events

| Event | Direction | Description |
|-------|-----------|-------------|
| `repairshop.case.intake` | Publish | New bug received |
| `repairshop.case.diagnosed` | Publish | Root cause found |
| `repairshop.case.fixed` | Publish | Fix implemented |
| `repairshop.case.verified` | Publish | Fix confirmed |
| `repairshop.case.completed` | Publish | Case closed |
| `repairshop.case.escalated` | Publish | Needs human help |

---

## Example Usage

### Basic Repair Flow

```python
from repairshop.core import RepairShop, CasePriority

shop = RepairShop()

# Intake bug from test failure
case = shop.intake(
    title="Null pointer in auth module",
    description="Token validation fails when user is None",
    source="testtrack",
    priority=CasePriority.HIGH,
    artifacts={
        "test_name": "test_null_user",
        "stack_trace": traceback,
        "logs": log_content,
    }
)

print(f"Case created: {case.id}")

# Diagnose
print("Running diagnostics...")
diagnosis = shop.diagnose(case.id)

print(f"\nDiagnosis complete:")
print(f"  Root cause: {diagnosis.root_cause}")
print(f"  Category: {diagnosis.category}")
print(f"  Location: {diagnosis.location}")
print(f"  Confidence: {diagnosis.confidence}%")

# Implement fix
print("\nImplementing fix...")
fix = shop.fix(case.id)

print(f"Fix applied:")
for change in fix.changes:
    print(f"  - {change.file}: {change.description}")

# Verify
print("\nVerifying fix...")
result = shop.verify(case.id)

if result.success:
    shop.complete(case.id)
    print(f"✅ Case {case.id} completed successfully")
else:
    print(f"❌ Fix verification failed: {result.error}")
    shop.escalate(case.id, reason="Verification failed")
```

### Binary Search Debugging

```python
from repairshop.core import RepairShop

shop = RepairShop()

# For "it worked before" bugs
case = shop.intake(
    title="Feature X stopped working",
    description="Works in v1.2, broken in v1.3",
    source="factory",
)

# Run regression diagnostic
result = shop.diagnose(case_id=case.id, mode="regression")

# Result includes:
# - First bad commit
# - Changes in that commit
# - Likely culprit file
print(f"Regression introduced in: {result.first_bad_commit}")
print(f"Suspect files: {result.changed_files}")
```

### 5 Whys Analysis

```python
from repairshop.core import RepairShop

shop = RepairShop()

# The 5 Whys method
case = shop.intake(title="API returns 500 error")

analysis = shop.analyze_five_whys(case.id, [
    "API returns 500",
    "Database query failed",
    "Connection pool exhausted",
    "Connections not released",
    "Missing finally block",
    "No code review caught it",  # Root cause
])

print(f"Root cause: {analysis.root_cause}")
print(f"Systemic fix: {analysis.systemic_fix}")
```

### Fishbone Diagram

```python
from repairshop.core import RepairShop, FishboneCategory

shop = RepairShop()

diagram = shop.create_fishbone_diagram(
    problem="Intermittent test failure",
    categories={
        FishboneCategory.CODE: ["Race condition", "Uncaught exception"],
        FishboneCategory.ENVIRONMENT: ["Test database state", "Network latency"],
        FishboneCategory.PROCESS: ["Missing isolation", "Shared fixtures"],
        FishboneCategory.DATA: ["Test data collision", "Stale cache"],
    }
)

# Check all categories before declaring root cause
```

---

## Configuration

### Directory Structure

```
~/.autonomous/paradise-city/repairshop/
├── intake/           # Incoming bugs/reviews
├── surgery/          # Active fixes
├── reviews/          # Code review requests
├── verified/         # Completed fixes
├── patterns/         # Detected bug patterns
├── metrics/          # Performance data
└── config/
    ├── diagnostic_modes.json
    └── categories.json
```

### Diagnostic Modes Configuration

```json
{
  "modes": {
    "quick": {
      "max_time_minutes": 5,
      "tools": ["stack_trace", "logs"],
      "depth": "surface"
    },
    "standard": {
      "max_time_minutes": 15,
      "tools": ["stack_trace", "logs", "static_analysis", "tests"],
      "depth": "module"
    },
    "deep": {
      "max_time_minutes": 60,
      "tools": ["all"],
      "depth": "system"
    },
    "regression": {
      "max_time_minutes": 30,
      "tools": ["git_bisect", "history"],
      "depth": "timeline"
    }
  }
}
```

### Case Categories

| Category | Description | Priority |
|----------|-------------|----------|
| **Logic Error** | Incorrect code behavior | High |
| **Null Safety** | Missing null checks | High |
| **Race Condition** | Concurrency issues | Critical |
| **Performance** | Slow code paths | Medium |
| **Security** | Vulnerabilities | Critical |
| **Test Failure** | Broken tests | Medium |

---

## Metrics

### Key Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| **MTTR** | Mean time to repair | < 30 min |
| **Recurrence Rate** | % of bugs that come back | < 5% |
| **First-Time Fix Rate** | % fixed without reopening | > 85% |
| **Diagnosis Accuracy** | Root cause correct on first try | > 80% |
| **Escalation Rate** | % needing human help | < 15% |

### Health Commands

```bash
# Check intake backlog
ls ~/.autonomous/paradise-city/repairshop/intake/ | wc -l

# Average time in surgery
find ~/.autonomous/paradise-city/repairshop/surgery/ -mmin +60 | wc -l

# Recurrence check
grep -r "related_to" ~/.autonomous/paradise-city/repairshop/verified/ | wc -l

# Success rate
python -m repairshop.core metrics --success-rate
```

---

## Anti-Patterns

| Anti-Pattern | Why Bad | Fix |
|--------------|---------|-----|
| **Symptom Fixing** | Bug returns in new form | Always find root cause |
| **Blame Game** | Hides systemic issues | Focus on process, not people |
| **Fix Without Test** | Same bug recurs | Add regression test with every fix |
| **Solo Debugging** | Tunnel vision | Rubber duck or pair after 30 min |
| **Diagnosis Paralysis** | Wasted time | Time-box to 30 min |
| **Chronic Bug Ignore** | Accumulating debt | Track and prioritize |

---

## Decision Trees

### Bug Processing Flow
```
Bug Report Arrives
       │
       ▼
┌─────────────────────┐
│ Reproducible?       │
└──────────┬──────────┘
   Yes     │      No
    ↓      │       ↓
Diagnose   │  Gather More Info
    │      │       ↓
    │      │  Request Logs/Steps
    │      │       ↓
    │      │  Wait for repro
    ▼      │
┌─────────────────┐
│ Obvious cause?  │
└────────┬────────┘
   Yes   │     No
    ↓    │      ↓
Fix ─────┴──── 5 Whys
    │            ↓
    │      Root cause found
    │            ↓
    └────┬───────┘
         ▼
┌─────────────────────┐
│ In our code?        │
└──────────┬──────────┘
   Yes     │      No
    ↓      │       ↓
Fix It  Document
    │    Workaround
    ▼
Send to Test Track
```

### Fix Verification
```
Fix Applied
       │
       ▼
┌─────────────────────┐
│ Re-run failed test  │
└──────────┬──────────┘
   Pass    │     Fail
    ↓      │       ↓
Run full  │  Analyze failure
regression│       ↓
    │     │  Was related?
    ▼     │
┌─────────────────┐
│ Any new failures│
└────────┬────────┘
   No    │    Yes
    ↓    │     ↓
Complete │  Revert
         │  Re-diagnose
```

---

## Recovery Playbooks

### Diagnosis Paralysis
1. Time-box diagnosis to 30 min
2. If stuck, add logging and reproduce
3. Use binary search on recent commits
4. Escalate if no progress after 2 hours

### Fix Breaks Something Else
1. Revert immediately
2. Add test for regression
3. Re-diagnose with broader scope
4. Consider if fix was symptom-only

### Recurring Bug
1. Review previous fix - was it root cause?
2. Check for pattern (same file/module/author)
3. Propose systemic fix (linter rule, refactor)
4. Track as "chronic" for priority attention

### Escalation Storm
1. Batch similar issues
2. Identify common root cause
3. Fix systemically
4. Document for future prevention

---

## Related Documentation

- [Test Track](./testtrack.md) - Sends failed tests
- [Factory](./factory.md) - Sends failed tickets, receives fixes
- [Museum](./museum.md) - Stores debug patterns
- [Memory](./memory.md) - Stores lessons learned
