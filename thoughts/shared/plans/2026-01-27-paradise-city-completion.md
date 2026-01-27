# Paradise City Completion Plan: The Final 20%

**Generated:** 2026-01-27
**Status:** PLAN - Ready for Implementation

---

## Executive Summary

Paradise City is ~80% complete with working core orchestration, Control Tower infrastructure, Academy reasoning modes, and Memory v2. The remaining work focuses on:

1. **Missing dependency** - slack_sdk import fails
2. **Cloud adapters** - Only Ollama works; Claude/Gemini/Kiro/Antigrav stubs
3. **Auto-wiring gaps** - Buildings don't talk to Memory or notify humans
4. **Workshops** - Heavy-duty task execution stubs only

This plan presents three strategic approaches, analyzes tradeoffs, and recommends a prioritized path.

---

## Current State Analysis

### Working (80%)

| Component | Status | Notes |
|-----------|--------|-------|
| Port Client | Working | Ollama-only, tier routing functional |
| Factory Orchestrator | Working | Ticket lifecycle, Governor integration |
| Control Tower | Working | Grid, Governor, Trust, Feedback, Directives |
| Academy | Working | 80 skill modes, tier routing, swarm engine |
| Memory v2 | Working | FSRS-6, ingestion, retrieval |
| Postal | Partial | Routes work, Slack needs slack_sdk |
| TestTrack | Working | Core execution functional |
| RepairShop | Working | Basic debugging workflows |

### Gaps (20%)

| Gap | Blocking? | Effort |
|-----|-----------|--------|
| slack_sdk missing | No (graceful fallback) | 1 hour |
| Port cloud adapters | No (Ollama fallback) | 4 hours |
| Embassy adapters | No (unused currently) | 8 hours |
| Workshops implementation | No (uses base Factory) | 6 hours |
| Memory auto-wiring | Yes (learnings not persisted) | 4 hours |
| Postal notifications | Yes (humans not notified) | 2 hours |
| Grid routing completion | Partial | 2 hours |

---

## Three Strategic Approaches

### Strategy A: "Minimal Viable Ship"
**Focus:** Fix only what blocks autonomous operation

**What:**
1. Install slack_sdk dependency
2. Wire Factory -> Memory (persist completed work)
3. Wire Control Tower -> Postal (notify on directives)
4. Defer cloud adapters (Ollama is primary anyway)

**Pros:**
- 8-hour effort total
- Autonomous loop closes immediately
- Aligns with local-first philosophy
- Cloud adapters are truly optional

**Cons:**
- Cloud fallback unavailable
- Embassy adapters remain stubs
- Workshops stay basic

**ROI:** Highest - fixes blocking issues only

---

### Strategy B: "Cloud-Ready Platform"
**Focus:** Complete all provider integrations

**What:**
1. Fix slack_sdk
2. Implement Port cloud adapters (Claude, Gemini)
3. Update Embassy adapters to use Port
4. Wire auto-learning and notifications
5. Add Governor budget gates for cloud usage

**Pros:**
- Full provider flexibility
- Proper escalation ladder (local -> cloud)
- Production-ready platform

**Cons:**
- 20-hour effort
- Cloud adds cost (though Governor gates it)
- Embassies may still be unnecessary

**ROI:** Medium - nice to have but not blocking

---

### Strategy C: "Kitchen-Sink Completion"
**Focus:** Implement everything in ARCHITECTURE_PLAN.md

**What:**
1. All of Strategy B
2. Implement Workshops (Foundry, Studio, Assembly)
3. Complete Grid pub/sub routing
4. Add Pattern Recognizer in Memory
5. Implement Forge for self-skill creation

**Pros:**
- Full architecture realized
- Self-improvement pipeline complete
- Maximum capability

**Cons:**
- 40+ hours effort
- Workshops may be over-engineering
- Forge/Pattern Recognizer speculative value

**ROI:** Lowest - scope creep territory

---

## Recommended Path: Strategy A + Cloud Adapters

**Why:**
- Strategy A closes the autonomous loop (must have)
- Cloud adapters provide real value (escalation fallback)
- Workshops/Forge can be deferred (not blocking)

**Total Effort:** ~14 hours across 4 sprints

---

## Implementation Plan

### Phase 1: Dependencies & Slack (Sprint 1)
**Goal:** Postal can send Slack messages
**Time:** 1 hour
**Demo:** `python -m postal.slack_channel test` succeeds

The slack_sdk is already in pyproject.toml but may not be installed. Verify and fix.

#### Task 1.1: Verify slack_sdk installation
- **File**: Environment
- **Change**: `uv pip install slack_sdk`
- **Validation**:
  ```bash
  python -c "from slack_sdk import WebClient; print('OK')"
  ```

#### Task 1.2: Test Slack channel
- **File**: `postal/slack_channel.py`
- **Change**: Run health check
- **Validation**:
  ```bash
  python -m postal.slack_channel test
  ```

### Sprint 1 Complete When:
- [ ] `from slack_sdk import WebClient` works
- [ ] `python -m postal.slack_channel test` shows connection status

---

### Phase 2: Auto-Wiring (Sprint 2)
**Goal:** Buildings persist learnings and notify humans
**Time:** 6 hours
**Demo:** Complete a ticket, see Memory entry and Slack notification

#### Task 2.1: Wire Factory -> Memory on completion
- **File**: `factory/orchestrator.py`
- **Change**: Add `_persist_to_memory()` call in `complete_ticket()`
- **Validation**:
  ```bash
  # After completing a ticket:
  python -c "from memory import Memory; m = Memory(); print(m.search('completed ticket'))"
  ```

#### Task 2.2: Create memory persistence helper
- **File**: `factory/memory_integration.py` (new)
- **Change**: Helper to format and store ticket outcomes in Memory
- **Validation**:
  ```bash
  python -c "from factory.memory_integration import persist_outcome; print('OK')"
  ```

#### Task 2.3: Wire RepairShop -> Memory for fix patterns
- **File**: `repairshop/core.py`
- **Change**: Store successful fixes in Memory for future recall
- **Validation**:
  ```bash
  python -c "from repairshop.core import RepairShop; r = RepairShop(); print(r.memory_enabled)"
  ```

#### Task 2.4: Wire Control Tower -> Postal for directive notifications
- **File**: `controltower/directives.py`
- **Change**: Send Slack alert when directive created/completed
- **Validation**:
  ```bash
  # Create a directive, check Slack channel
  python -c "from controltower.directives import DirectiveManager; d = DirectiveManager(); print(d.postal_enabled)"
  ```

#### Task 2.5: Wire Academy -> Memory for feedback learning
- **File**: `academy/integration.py`
- **Change**: Store routing outcomes for future reference
- **Validation**:
  ```bash
  python -c "from academy.integration import store_routing_outcome; print('OK')"
  ```

#### Task 2.6: Create integration test
- **File**: `tests/test_auto_wiring.py` (new)
- **Change**: End-to-end test that verifies wiring
- **Validation**:
  ```bash
  pytest tests/test_auto_wiring.py -v
  ```

### Sprint 2 Complete When:
- [ ] Completed tickets appear in Memory
- [ ] Directives trigger Slack notifications
- [ ] RepairShop fixes stored for recall
- [ ] `pytest tests/test_auto_wiring.py` passes

---

### Phase 3: Port Cloud Adapters (Sprint 3)
**Goal:** Port can route to Claude/Gemini when Ollama insufficient
**Time:** 4 hours
**Demo:** `python -m port.client --tier powerful` uses cloud model

#### Task 3.1: Implement Claude adapter in Port
- **File**: `port/client.py`
- **Change**: Add `_anthropic_generate()` and `_anthropic_chat()` methods
- **Validation**:
  ```bash
  python -c "
  from port.client import PortClient
  c = PortClient()
  # This would use Claude if tier=powerful and cloud enabled
  "
  ```

#### Task 3.2: Implement Gemini adapter in Port
- **File**: `port/client.py`
- **Change**: Add `_gemini_generate()` method
- **Validation**:
  ```bash
  python -c "from port.client import PortClient; print('Gemini adapter ready')"
  ```

#### Task 3.3: Add provider fallback logic
- **File**: `port/client.py`
- **Change**: Try Ollama first, fallback to cloud if fails or tier requires it
- **Validation**:
  ```bash
  # With Ollama down, should fallback
  python -m port.client "test query" --tier balanced
  ```

#### Task 3.4: Wire Governor budget checks
- **File**: `port/client.py`
- **Change**: Check Governor before cloud calls, track spend
- **Validation**:
  ```bash
  python -c "
  from port.client import PortClient
  from controltower.governor import get_governor
  g = get_governor()
  # Cloud call should update Governor spend
  "
  ```

#### Task 3.5: Add cloud adapter tests
- **File**: `port/tests/test_cloud_adapters.py` (new)
- **Change**: Mock tests for Claude/Gemini adapters
- **Validation**:
  ```bash
  pytest port/tests/test_cloud_adapters.py -v
  ```

### Sprint 3 Complete When:
- [ ] Port can call Claude via `_anthropic_*` methods
- [ ] Port can call Gemini via `_gemini_*` methods
- [ ] Fallback logic works (Ollama -> Cloud)
- [ ] Governor tracks cloud spend
- [ ] `pytest port/tests/test_cloud_adapters.py` passes

---

### Phase 4: Embassy Unification (Sprint 4)
**Goal:** Embassy adapters use Port client instead of direct API calls
**Time:** 3 hours
**Demo:** `from academy.embassies.claude import ClaudeAdapter; a.execute(task)` uses Port

This is a simplification - Embassies become thin wrappers around Port.

#### Task 4.1: Update Claude Embassy to use Port
- **File**: `academy/embassies/claude/adapter.py`
- **Change**: Delegate to Port client instead of direct anthropic API
- **Validation**:
  ```bash
  python -c "
  from academy.embassies.claude import ClaudeAdapter
  a = ClaudeAdapter()
  print('Uses Port internally:', hasattr(a, '_port_client'))
  "
  ```

#### Task 4.2: Update Gemini Embassy to use Port
- **File**: `academy/embassies/gemini/adapter.py`
- **Change**: Delegate to Port client
- **Validation**:
  ```bash
  python -c "from academy.embassies.gemini import GeminiAdapter; print('OK')"
  ```

#### Task 4.3: Mark Kiro/Antigrav as experimental
- **Files**: `academy/embassies/kiro/adapter.py`, `academy/embassies/antigrav/adapter.py`
- **Change**: Add clear "not implemented" errors with context
- **Validation**:
  ```bash
  python -c "
  from academy.embassies.kiro import KiroAdapter
  a = KiroAdapter()
  try:
      a.execute({})
  except NotImplementedError as e:
      print(f'Expected: {e}')
  "
  ```

#### Task 4.4: Update Embassy base class
- **File**: `academy/embassies/base.py`
- **Change**: Add Port client integration as default
- **Validation**:
  ```bash
  python -c "from academy.embassies.base import BaseAdapter; print('OK')"
  ```

### Sprint 4 Complete When:
- [ ] Claude Embassy delegates to Port
- [ ] Gemini Embassy delegates to Port
- [ ] Kiro/Antigrav clearly marked experimental
- [ ] Embassy -> Port -> Provider flow works

---

## What We're NOT Doing

1. **Workshops** - Foundry/Studio/Assembly are over-engineering for current needs
2. **Forge** - Self-skill creation is speculative; defer until patterns emerge
3. **Pattern Recognizer** - Memory search is sufficient for now
4. **Grid completion** - Current pub/sub handles existing needs
5. **Full ARCHITECTURE_PLAN.md** - 14 sprints is overkill; 4 sprints gets us shipping

---

## Testing Strategy

### Automated
```bash
# Run all tests
pytest tests/ -v

# Specific tests
pytest tests/test_auto_wiring.py -v
pytest port/tests/test_cloud_adapters.py -v
pytest factory/tests/ -v
```

### Manual Verification

1. **Slack notifications:**
   - Create a directive
   - Verify message appears in Slack

2. **Memory persistence:**
   - Complete a Factory ticket
   - Search Memory for the ticket
   - Verify it's found

3. **Cloud fallback:**
   - Set Governor budget to low
   - Request a task
   - Verify local Ollama used (not cloud)
   - Reset budget, request powerful tier
   - Verify cloud fallback available

---

## Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Slack token invalid | Medium | Low | Graceful fallback to file logging |
| Cloud API keys missing | Medium | Low | Ollama primary, cloud optional |
| Memory integration performance | Low | Medium | Batch writes, async where possible |
| Governor budget math drift | Low | High | Add reconciliation in Street Sweeper |

---

## Estimated Complexity

| Sprint | Complexity | Hours | Risk |
|--------|------------|-------|------|
| 1. Dependencies | Low | 1 | Very Low |
| 2. Auto-Wiring | Medium | 6 | Low |
| 3. Port Cloud | Medium | 4 | Medium |
| 4. Embassy Unification | Low | 3 | Low |
| **Total** | | **14** | |

---

## Success Criteria

### MVP ("Ship It")
- [ ] Slack notifications work
- [ ] Completed tickets persist to Memory
- [ ] Local-first routing works end-to-end
- [ ] Integration test passes

### Full Completion
- [ ] All MVP criteria
- [ ] Cloud adapters functional
- [ ] Embassy -> Port -> Provider flow works
- [ ] Governor tracks all spend accurately

---

## Next Steps

1. **Review this plan** - Any concerns about scope?
2. **Start Sprint 1** - 1 hour to verify slack_sdk
3. **Sprint 2 in parallel** - Auto-wiring can start immediately
4. **Sprints 3-4** - Cloud adapters after core wiring done

The key insight: **Local-first means cloud is a fallback, not a requirement.** Sprint 1-2 close the autonomous loop. Sprints 3-4 add safety net.
