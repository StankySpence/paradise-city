# Deep Analysis Checks

Deep analysis checks added to Street Sweeper for comprehensive code quality and security scanning.

## Overview

The deep analysis module (`streetsweeper/checks/deep.py`) provides four specialized checks:

1. **Circular Import Detection** - Finds import cycles across all buildings
2. **Dead Code Detection** - Identifies potentially unused functions and classes
3. **Credential Leak Scan** - Detects hardcoded API keys, tokens, passwords
4. **Deprecated API Check** - Finds usage of deprecated library APIs

## Usage

Deep analysis is automatically included when running a DEEP or FORENSIC level sweep:

```python
from streetsweeper.sweeper import Sweeper

sweeper = Sweeper()
report = sweeper.sweep(level='deep')
```

Or via CLI:

```bash
python -m streetsweeper sweep deep
```

## Individual Checks

### 1. Circular Import Detection

**Function:** `check_circular_imports()`

**Algorithm:**
- Parses all Python files and extracts import statements
- Builds a directed graph of module dependencies
- Uses depth-first search (DFS) to detect cycles

**Status:**
- `PASSED` - No circular imports found
- `WARNING` - Circular import chains detected

**Example Output:**
```
Status: warning
Message: Found 3 circular import chain(s)
Cycles:
  • postal -> postal
  • factory -> controltower.escalation -> factory.orchestrator -> factory
```

### 2. Dead Code Detection

**Function:** `check_dead_code()`

**Algorithm:**
- Extracts all public function/class definitions across codebase
- Counts references to each name via string search
- Reports definitions with zero external references

**Limitations:**
- May report false positives for:
  - Dynamically imported code
  - Decorator-wrapped functions
  - CLI entry points used externally

**Status:**
- `PASSED` - No obviously unused code
- `WARNING` - Potentially unused definitions found

**Example Output:**
```
Status: warning
Message: Found 773 potentially unused definition(s)
Sample:
  • controltower/directives.py:42 - function create_directive
  • factory/orchestrator.py:156 - class TaskHandler
```

### 3. Credential Leak Scan

**Function:** `check_credential_leaks()`

**Algorithm:**
- Scans all Python files using regex patterns
- Detects common secret formats:
  - API keys (generic pattern)
  - OpenAI API keys (`sk-...`)
  - Slack tokens (`xox...`)
  - GitHub PATs (`ghp_...`)
  - Google API keys (`AIza...`)
  - AWS keys (`AKIA...`)
  - Hardcoded passwords

**Status:**
- `PASSED` - No credentials found
- `FAILED` - Credentials detected (SECURITY ISSUE)

**Example Output:**
```
Status: failed
Message: SECURITY: Found 2 potential credential leak(s)
Findings:
  • embassy/openai/config.py:15 - OpenAI API Key
  • factory/worker.py:89 - Hardcoded Password
Action Required: Review and remove hardcoded credentials immediately
```

### 4. Deprecated API Detection

**Function:** `check_deprecated_apis()`

**Algorithm:**
- Scans for known deprecated APIs in common libraries
- Currently tracks:
  - Anthropic: `completion`, `complete` (use messages API)
  - OpenAI: `Completion.create` (use ChatCompletion)
  - Slack SDK: `files_upload` (use files_upload_v2)

**Status:**
- `PASSED` - No deprecated APIs
- `WARNING` - Deprecated API usage found

**Example Output:**
```
Status: warning
Message: Found 15 usage(s) of deprecated APIs
Findings:
  • port/client.py:245
    Library: anthropic
    Deprecated: completion
    Use instead: Use messages API instead
```

## Orchestration

**Function:** `run_deep_analysis()`

Runs all four checks and aggregates results:

```python
from streetsweeper.checks.deep import run_deep_analysis

results = run_deep_analysis()

# Aggregated result for overall status
print(results["aggregated"].status)  # PASSED/WARNING/FAILED

# Individual results
for name, result in results["individual"].items():
    print(f"{name}: {result.message}")
```

**Return Value:**
```python
{
    "aggregated": CheckResult,  # Overall status
    "individual": {
        "circular_imports": CheckResult,
        "dead_code": CheckResult,
        "credential_leaks": CheckResult,
        "deprecated_apis": CheckResult,
    }
}
```

## Performance

Typical execution times on Paradise City codebase (~590 Python files):

- Circular imports: ~2.5s
- Dead code: ~3.0s
- Credential leaks: ~1.5s
- Deprecated APIs: ~1.5s
- **Total: ~8.5s**

## Integration with Sweeper

Deep analysis is automatically included in DEEP and FORENSIC sweep levels:

```python
# Quick sweep - no deep analysis
sweeper.sweep(level='quick')

# Standard sweep - no deep analysis
sweeper.sweep(level='standard')

# Deep sweep - includes deep analysis
sweeper.sweep(level='deep')

# Forensic sweep - includes deep analysis + agent validation
sweeper.sweep(level='forensic')
```

The sweep report includes:
1. An aggregated `deep_analysis` check with overall status
2. Individual check results for detailed inspection

## Python 3.9 Compatibility

Uses `from __future__ import annotations` for type hint compatibility:
- `Optional[X]` instead of `X | None`
- `list[str]` with future annotations enabled

## Testing

Run the test suite:

```bash
python3 test_deep_analysis.py
```

Expected output:
```
✓ Circular imports: Found 3 circular import chain(s)
✓ Dead code: Found 773 potentially unused definition(s)
✓ Credential leaks: No credential leaks detected across 588 files
✓ Deprecated APIs: Found 1958 usage(s) of deprecated APIs
✓ Deep analysis orchestration: Deep analysis found warnings

✅ All tests passed!
```

## Future Enhancements

Potential additions:
1. Code complexity metrics (cyclomatic complexity)
2. Test coverage analysis
3. Security vulnerability scanning (bandit integration)
4. Performance profiling hooks
5. Dependency license compliance checking
