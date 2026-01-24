# Phase 2 RISK Assessment - Academy & Port Implementations

**Assessment Date:** 2026-01-23
**Assessors:** Auditor, Skeptic, Catastrophist, Mitigator (RISK Swarm)
**Target:** Academy and Port implementations for Phase 2 completion

---

## Executive Summary

**Overall Risk Level: 🔴 HIGH**

Critical issues found in both Academy and Port implementations that will cause runtime failures if not addressed before Phase 2 completion sign-off.

| Component | Risk Level | Critical Issues |
|-----------|------------|-----------------|
| Academy modes.json | 🔴 CRITICAL | Truncated file, JSON parse error |
| Academy preambles | 🟡 MEDIUM | Directory exists but empty |
| Port Gemini adapter | 🔴 CRITICAL | File exists but empty |
| Port Claude adapter | 🔴 CRITICAL | File missing, __init__.py references it |
| Port Kiro adapter | 🔴 CRITICAL | File missing, __init__.py references it |
| Port Antigrav adapter | 🟡 MEDIUM | File exists but empty |
| Port Router | 🟡 MEDIUM | NotImplementedError for Gemini/Claude |

---

## Task 2.50: Auditor - Implementation Quality Check

### Academy Implementation

#### modes.json Quality Issues

**File:** `academy/catalog/modes.json`

| Issue | Severity | Details |
|-------|----------|---------|
| **Truncated JSON** | 🔴 CRITICAL | File ends at line 96 with trailing comma, missing closing brackets |
| **Mode Count Mismatch** | 🔴 CRITICAL | Claims `"total_modes": 80` but only contains ~20 modes (ANALYTICAL and partial CREATIVE clusters) |
| **JSON Parse Error** | 🔴 CRITICAL | `JSONDecodeError: Expecting value: line 97 column 1 (char 4796)` |
| **Missing Clusters** | 🔴 HIGH | Missing: STRATEGIC, TACTICAL, COLLABORATIVE, REFLECTIVE, DIAGNOSTIC, SYNTHESIS |

**Evidence:**
```bash
$ cat academy/catalog/modes.json | python3 -c "import json,sys; json.load(sys.stdin)"
# JSONDecodeError: Expecting value: line 97 column 1 (char 4796)

$ tail -5 academy/catalog/modes.json
    },

# File ends with trailing comma and no closing brackets
```

**Current Mode Coverage:**
- ✅ ANALYTICAL: Modes 1-10 (complete)
- ⚠️ CREATIVE: Modes 11-20 (partial, file truncated mid-cluster)
- ❌ STRATEGIC: Missing
- ❌ TACTICAL: Missing
- ❌ COLLABORATIVE: Missing
- ❌ REFLECTIVE: Missing
- ❌ DIAGNOSTIC: Missing
- ❌ SYNTHESIS: Missing

#### Preambles Directory

**Directory:** `academy/preambles/`

| Issue | Severity | Details |
|-------|----------|---------|
| **Empty Directory** | 🟡 MEDIUM | Directory exists but contains no preamble files |
| **Fallback Works** | ✅ OK | `assembly.py` has `_generate_preamble()` fallback |

**Mitigation:** The `SkillTree._generate_preamble()` method generates default preambles when files don't exist, so this is not a blocker but reduces customization.

#### Assembly.py Quality

**File:** `academy/assembly.py`

| Aspect | Status | Notes |
|--------|--------|-------|
| Error Handling | ✅ GOOD | Catches JSONDecodeError, falls back to defaults |
| Default Modes | ✅ GOOD | `_load_defaults()` provides 35 essential modes |
| Swarm Profiles | ✅ GOOD | All 6 profiles defined with correct mode references |
| Mode Clusters | ✅ GOOD | 8 clusters properly defined |

**Positive Finding:** The `assembly.py` has robust fallback logic that will use built-in defaults when `modes.json` fails to parse. This prevents complete failure but means the 80-mode catalog is not being used.

---

### Port Implementation

#### Embassy Adapter Status

| Embassy | __init__.py | adapter.py | Status |
|---------|-------------|------------|--------|
| Ollama | ✅ Exists | ✅ Complete (350+ lines) | 🟢 WORKING |
| Gemini | ✅ Exists (imports GeminiAdapter) | ❌ Empty file | 🔴 BROKEN |
| Claude | ✅ Exists (imports ClaudeAdapter) | ❌ File missing | 🔴 BROKEN |
| Antigrav | ✅ Exists | ❌ Empty file | 🔴 BROKEN |
| Kiro | ✅ Exists (imports KiroAdapter) | ❌ File missing | 🔴 BROKEN |

**Critical Import Errors:**
```python
# port/embassies/gemini/__init__.py
from .adapter import GeminiAdapter, GEMINI_MODELS  # Will fail - adapter.py is empty

# port/embassies/claude/__init__.py  
from .adapter import ClaudeAdapter, CLAUDE_MODELS  # Will fail - adapter.py doesn't exist

# port/embassies/kiro/__init__.py
from .adapter import KiroAdapter  # Will fail - adapter.py doesn't exist
```

#### Router.py Quality

**File:** `port/router.py`

| Aspect | Status | Notes |
|--------|--------|-------|
| Ollama Integration | ✅ GOOD | Full implementation with fallback |
| Gemini Execution | 🔴 BROKEN | `NotImplementedError` raised |
| Claude Execution | 🔴 BROKEN | `NotImplementedError` raised |
| Sensitivity Routing | ✅ GOOD | Proper handling of confidential/restricted |
| Cost Tracking | ✅ GOOD | Integration with CostTracker |
| Provider Status | ✅ GOOD | Checks env vars for API keys |

**Code Evidence:**
```python
def _execute_gemini(self, task: str, model: str) -> str:
    raise NotImplementedError(
        "Gemini execution requires Antigrav embassy. "
        "Use: python -m antigrav query --prompt '...' --model gemini-flash"
    )

def _execute_claude(self, task: str, model: str) -> str:
    raise NotImplementedError(
        "Claude execution requires API integration. "
        "Use Claude Code directly for complex tasks."
    )
```

#### providers.json Quality

**File:** `port/config/providers.json`

| Aspect | Status | Notes |
|--------|--------|-------|
| Schema | ✅ GOOD | Well-structured with all providers |
| Ollama Config | ✅ GOOD | Complete model definitions |
| Gemini Config | ✅ GOOD | Correct API key env var |
| Claude Config | ✅ GOOD | Correct API key env var |
| Antigrav/Kiro | ⚠️ DISABLED | `"enabled": false` |
| Routing Rules | ✅ GOOD | Sensitivity and complexity rules defined |

---

## Task 2.51: Skeptic - Edge Cases

### Academy Edge Cases

| Edge Case | Risk | Current Behavior |
|-----------|------|------------------|
| **modes.json parse failure** | 🟡 MEDIUM | Falls back to 35 default modes - works but incomplete |
| **Mode ID not in catalog** | 🟢 LOW | Creates fallback ReasoningMode with generic preamble |
| **Swarm profile references missing mode** | 🟡 MEDIUM | Uses fallback mode, may not match intended reasoning style |
| **Empty task context** | 🟢 LOW | Handled with `task_context or {}` |
| **Invalid JSON in --context CLI** | 🟢 LOW | Caught and reported to user |
| **BriefingAssembler unavailable** | 🟢 LOW | Falls back to `_default_briefing()` |

### Port Edge Cases

| Edge Case | Risk | Current Behavior |
|-----------|------|------------------|
| **Import gemini/claude/kiro embassy** | 🔴 CRITICAL | ImportError - crashes application |
| **Ollama not running** | 🟢 LOW | Graceful fallback, health check returns unavailable |
| **No API keys set** | 🟡 MEDIUM | Routes to Ollama, but if Ollama unavailable, fails |
| **Confidential data + no local model** | 🟡 MEDIUM | RuntimeError raised with clear message |
| **Unknown sensitivity level** | 🟢 LOW | Defaults to INTERNAL |
| **Task too long for model context** | 🟡 MEDIUM | No explicit check, may truncate or fail |
| **Provider returns empty response** | 🟢 LOW | Returns empty string, no error |

### Cross-Component Edge Cases

| Edge Case | Risk | Current Behavior |
|-----------|------|------------------|
| **Academy requests Port for LLM synthesis** | 🔴 CRITICAL | Would fail if Gemini/Claude needed |
| **Swarm agent needs cloud model** | 🔴 CRITICAL | Model mapping exists but execution fails |
| **Control Tower spawns agent with mode > 20** | 🟡 MEDIUM | Falls back to default, loses intended mode |

---

## Task 2.52: Catastrophist - Failure Modes

### Catastrophic Failure Scenarios

#### Scenario 1: Academy Import Cascade Failure
**Trigger:** Any code that imports from `academy.catalog` and expects 80 modes
**Impact:** 🔴 CRITICAL
**Failure Chain:**
1. `modes.json` fails to parse
2. `SkillTree._load_modes()` catches error, loads 35 defaults
3. Swarm profiles reference modes 79, 80 (Adversarial, Debiasing)
4. These modes ARE in defaults, so swarms work
5. BUT: Any code expecting modes 21-78 (except defaults) will get fallback

**Actual Impact:** Degraded functionality, not complete failure

#### Scenario 2: Port Embassy Import Failure
**Trigger:** `from port.embassies import GeminiAdapter`
**Impact:** 🔴 CRITICAL
**Failure Chain:**
1. `port/embassies/__init__.py` only exports `OllamaAdapter`
2. Direct import of `GeminiAdapter` from `port.embassies.gemini` fails
3. `ImportError: cannot import name 'GeminiAdapter' from 'port.embassies.gemini.adapter'`
4. Any service depending on Gemini crashes at startup

**Evidence:**
```python
# This will crash:
from port.embassies.gemini import GeminiAdapter
# ImportError: cannot import name 'GeminiAdapter'
```

#### Scenario 3: Router Execution Failure
**Trigger:** `router.execute()` routes to Gemini or Claude
**Impact:** 🔴 CRITICAL
**Failure Chain:**
1. Task assessed as needing cloud model (high complexity, public sensitivity)
2. Router selects `ModelProvider.GEMINI` or `ModelProvider.CLAUDE`
3. `_execute_gemini()` or `_execute_claude()` called
4. `NotImplementedError` raised
5. User task fails with unhelpful error message

#### Scenario 4: Swarm Mode Mismatch
**Trigger:** RISK swarm launched with modes [79, 49, 20, 50]
**Impact:** 🟡 MEDIUM
**Failure Chain:**
1. Modes 79, 49, 20, 50 are in defaults ✅
2. BUT if modes.json were fixed with different IDs, mismatch could occur
3. Agent gets wrong reasoning mode, produces suboptimal analysis

#### Scenario 5: Data Loss from Truncated Config
**Trigger:** Someone edits modes.json, saves, JSON still invalid
**Impact:** 🟡 MEDIUM
**Failure Chain:**
1. Edit adds modes but doesn't fix JSON structure
2. File still fails to parse
3. All edits lost, defaults used
4. No warning to user that their config is being ignored

---

## Task 2.53: Mitigator - Proposed Fixes

### Priority 1: Critical Fixes (Must Do Before Phase 2 Sign-off)

#### Fix 1.1: Complete modes.json
**File:** `academy/catalog/modes.json`
**Action:** Complete the 80-mode catalog with proper JSON structure

```json
// Current (broken):
    },

// Fix: Add remaining 60 modes and close JSON properly:
    },
    // ... modes 21-80 ...
  ]
}
```

**Effort:** 2-3 hours
**Risk if not fixed:** Academy operates in degraded mode with only 35 modes

#### Fix 1.2: Create Gemini Adapter
**File:** `port/embassies/gemini/adapter.py`
**Action:** Implement GeminiAdapter class following OllamaAdapter pattern

```python
class GeminiAdapter:
    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY")
        
    def execute(self, task: dict) -> dict:
        # Use google.generativeai SDK
        pass
        
    def health(self) -> dict:
        # Check API connectivity
        pass
```

**Effort:** 2-3 hours
**Risk if not fixed:** Any Gemini routing crashes

#### Fix 1.3: Create Claude Adapter
**File:** `port/embassies/claude/adapter.py`
**Action:** Implement ClaudeAdapter class

```python
class ClaudeAdapter:
    def __init__(self):
        self.api_key = os.getenv("ANTHROPIC_API_KEY")
        
    def execute(self, task: dict) -> dict:
        # Use anthropic SDK
        pass
```

**Effort:** 2-3 hours
**Risk if not fixed:** Any Claude routing crashes

#### Fix 1.4: Create Kiro Adapter
**File:** `port/embassies/kiro/adapter.py`
**Action:** Implement KiroAdapter class (even if stub)

**Effort:** 1 hour
**Risk if not fixed:** Import error if kiro embassy used

### Priority 2: High Priority Fixes

#### Fix 2.1: Update Router to Use Adapters
**File:** `port/router.py`
**Action:** Replace NotImplementedError with actual adapter calls

```python
def _execute_gemini(self, task: str, model: str) -> str:
    from .embassies.gemini import GeminiAdapter
    adapter = GeminiAdapter()
    return adapter.execute({"prompt": task, "model": model})
```

**Effort:** 1-2 hours

#### Fix 2.2: Add JSON Validation Warning
**File:** `academy/assembly.py`
**Action:** Log warning when falling back to defaults

```python
def _load_modes(self):
    try:
        data = json.loads(modes_file.read_text())
        # ...
    except json.JSONDecodeError as e:
        logging.warning(f"modes.json parse error: {e}. Using defaults.")
        self._load_defaults()
```

**Effort:** 30 minutes

#### Fix 2.3: Complete Antigrav Adapter
**File:** `port/embassies/antigrav/adapter.py`
**Action:** Implement or stub AntigravAdapter

**Effort:** 1-2 hours

### Priority 3: Medium Priority Fixes

#### Fix 3.1: Generate Preamble Files
**Directory:** `academy/preambles/`
**Action:** Generate 80 preamble markdown files

**Effort:** 2-3 hours (can be automated)

#### Fix 3.2: Add Context Length Validation
**File:** `port/router.py`
**Action:** Check task length against model context limits

```python
def _validate_context_length(self, task: str, model: str) -> bool:
    config = PROVIDER_CONFIGS.get(provider)
    max_tokens = config.max_tokens
    estimated_tokens = len(task) // 4
    return estimated_tokens < max_tokens * 0.9
```

**Effort:** 1 hour

#### Fix 3.3: Add Embassy Health Checks to Router
**File:** `port/router.py`
**Action:** Check embassy health before routing

**Effort:** 1 hour

---

## Recommended Action Plan

### Immediate (Before Phase 2 Sign-off)
1. ✅ Fix modes.json JSON structure (add closing brackets)
2. ✅ Complete modes.json with all 80 modes
3. ✅ Create gemini/adapter.py with basic implementation
4. ✅ Create claude/adapter.py with basic implementation
5. ✅ Create kiro/adapter.py (stub is acceptable)

### Short-term (Phase 2 Completion)
6. Update router.py to use new adapters
7. Add integration tests for each embassy
8. Generate preamble files for all 80 modes

### Medium-term (Phase 3)
9. Add comprehensive error handling
10. Add context length validation
11. Add embassy health monitoring

---

## Test Recommendations

### Academy Tests to Add
```python
def test_modes_json_parses():
    """Verify modes.json is valid JSON."""
    with open("academy/catalog/modes.json") as f:
        data = json.load(f)
    assert data["total_modes"] == len(data["modes"])

def test_all_swarm_modes_exist():
    """Verify all swarm profile modes are in catalog."""
    skill_tree = SkillTree()
    for profile in SWARM_PROFILES.values():
        for mode_id in profile["modes"]:
            assert skill_tree.get(mode_id) is not None
```

### Port Tests to Add
```python
def test_gemini_adapter_imports():
    """Verify GeminiAdapter can be imported."""
    from port.embassies.gemini import GeminiAdapter
    assert GeminiAdapter is not None

def test_claude_adapter_imports():
    """Verify ClaudeAdapter can be imported."""
    from port.embassies.claude import ClaudeAdapter
    assert ClaudeAdapter is not None

def test_router_gemini_execution():
    """Verify router can execute via Gemini (mocked)."""
    # Mock test
    pass
```

---

## Sign-off Checklist

Before marking Phase 2 RISK Assessment complete:

- [x] 2.50 Auditor: Implementation quality documented
- [x] 2.51 Skeptic: Edge cases identified
- [x] 2.52 Catastrophist: Failure modes documented
- [x] 2.53 Mitigator: Fixes proposed with effort estimates

**Recommendation:** 🔴 **DO NOT proceed to Phase 3 until Priority 1 fixes are complete.**

---

*Assessment completed by RISK Swarm (Auditor, Skeptic, Catastrophist, Mitigator)*
*Paradise City Quality Assurance*
