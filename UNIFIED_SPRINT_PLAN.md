# Paradise City: Unified Sprint Plan

**Created:** 2026-01-24
**Status:** READY FOR APPROVAL
**Total Sprints:** 10 (reconciled from v3 Architecture + Implementation plans)
**Total Tasks:** ~85 atomic tasks

---

## Executive Summary

This plan unifies:
1. **ARCHITECTURE_PLAN.md** (v3 refactoring - Governor, Street Sweeper, Factory rename)
2. **Paradise City Implementation Plan** (multi-agent infrastructure - Port, Swarms, Synthesis)

### Current State (What's DONE)
- 13 buildings exist with functional code
- Kitchen orchestration, Control Tower, Academy, Postal all working
- 80 reasoning modes cataloged with preambles
- Memory (Cognee) integrated
- Port adapters for Ollama/Gemini/Claude/Kiro/Antigrav

### Critical Blockers (What's BROKEN)
- Governor is ORPHANED (exists but no building calls it)
- Registry exists but NOT USED for conflict detection
- Duplicate cost trackers in Academy/Port (should use Governor)
- Street Sweeper doesn't exist (no health monitoring)

---

## Sprint Overview

| Sprint | Goal | Critical Path? | Tasks |
|--------|------|----------------|-------|
| **1** | Governor Integration | YES | 6 |
| **2** | Work Registry + Conflict Detection | YES | 6 |
| **3** | Wire All Buildings to Governor | YES | 8 |
| **4** | Kitchen → Factory Rename | YES | 7 |
| **5** | Street Sweeper Foundation | NO | 8 |
| **6** | R&D Unification (Library + Lab) | NO | 6 |
| **7** | Model Tier Router | YES | 9 |
| **8** | Swarm Engine Enhancements | NO | 6 |
| **9** | Feedback Loop + Trust Ladder | NO | 7 |
| **10** | Documentation + Cleanup | NO | 5 |

**Critical Path:** 1 → 2 → 3 → 4 → 7 → 10

---

## SPRINT 1: Governor Integration Foundation

**Goal:** Governor becomes single source of truth for cost tracking.
**Demo:** `python -m controltower.governor status` shows accurate budget state.
**Priority:** CRITICAL (blocks autonomy)

### Task 1.1: Move Governor into Control Tower
- **File**: `controltower/governor/__init__.py` (new)
- **Change**: Move `governor/` directory to `controltower/governor/`
- **Validation**:
  ```bash
  python -c "from controltower.governor import Governor; print('OK')"
  ```

### Task 1.2: Update Control Tower exports
- **File**: `controltower/__init__.py`
- **Change**: Add `from .governor import Governor, get_governor` to exports
- **Validation**:
  ```bash
  python -c "from controltower import Governor; g = Governor(); print(g.status())"
  ```

### Task 1.3: Create Governor CLI
- **File**: `controltower/governor/__main__.py` (new)
- **Change**: CLI with `status`, `reset`, `add-budget` commands
- **Validation**:
  ```bash
  python -m controltower.governor status
  ```

### Task 1.4: Add Governor integration test
- **File**: `controltower/tests/test_governor_integration.py` (new)
- **Change**: Test lifecycle: init → request_spawn → record_spend → status
- **Validation**:
  ```bash
  pytest controltower/tests/test_governor_integration.py -v
  ```

### Task 1.5: Delete old governor directory
- **File**: `governor/` directory
- **Change**: Remove after confirming imports work from new location
- **Validation**:
  ```bash
  test ! -d governor/ && echo "Removed"
  ```

### Task 1.6: Delete duplicate cost trackers
- **Files**: `academy/cost_tracker.py`, `port/cost_tracker.py`
- **Change**: Delete both (Governor is the single source)
- **Validation**:
  ```bash
  test ! -f academy/cost_tracker.py && test ! -f port/cost_tracker.py && echo "Deleted"
  ```

### Sprint 1 Complete When:
- [x] `from controltower.governor import Governor` works
- [x] `python -m controltower.governor status` runs
- [x] Old `governor/` directory removed
- [x] Duplicate cost trackers deleted
- [x] Integration test passes

**COMPLETED:** 2026-01-24

---

## SPRINT 2: Work Registry + Conflict Detection

**Goal:** Registry tracks active work and prevents parallel conflicts.
**Demo:** Start two tasks with overlapping topics, second one gets blocked.
**Priority:** CRITICAL (prevents wasted budget)

### Task 2.1: Activate Registry in controltower
- **File**: `controltower/registry.py`
- **Change**: Ensure register_work, complete_work, check_conflicts all functional
- **Validation**:
  ```bash
  python -c "from controltower.registry import WorkRegistry; r = WorkRegistry(); print(r.get_all_active())"
  ```

### Task 2.2: Add topic extraction utility
- **File**: `controltower/topics.py` (new)
- **Change**: Extract topic tags from task descriptions for conflict matching
- **Validation**:
  ```bash
  python -c "
  from controltower.topics import extract_topics
  topics = extract_topics('Fix authentication bug in login flow')
  print(f'Topics: {topics}')
  "
  ```

### Task 2.3: Implement conflict detection
- **File**: `controltower/registry.py`
- **Change**: `check_conflicts(topics)` returns list of conflicting active work
- **Validation**:
  ```bash
  python -c "
  from controltower.registry import WorkRegistry
  r = WorkRegistry()
  r.register_work('test', 'work-1', ['auth', 'security'])
  conflicts = r.check_conflicts(['auth'])
  assert len(conflicts) >= 1, 'Should find conflict'
  print('Conflict detection works')
  r.complete_work('work-1')
  "
  ```

### Task 2.4: Add orphan detection
- **File**: `controltower/registry.py`
- **Change**: `get_orphaned(max_age_hours=1)` for work that never completed
- **Validation**:
  ```bash
  python -c "
  from controltower.registry import WorkRegistry
  r = WorkRegistry()
  orphaned = r.get_orphaned(max_age_hours=24)
  print(f'Found {len(orphaned)} orphaned items')
  "
  ```

### Task 2.5: Export Registry from Control Tower
- **File**: `controltower/__init__.py`
- **Change**: Add `from .registry import WorkRegistry, get_registry`
- **Validation**:
  ```bash
  python -c "from controltower import WorkRegistry; print('OK')"
  ```

### Task 2.6: Registry unit tests
- **File**: `controltower/tests/test_registry.py` (new)
- **Change**: Test all Registry methods including edge cases
- **Validation**:
  ```bash
  pytest controltower/tests/test_registry.py -v
  ```

### Sprint 2 Complete When:
- [x] `from controltower import WorkRegistry` works
- [x] Conflict detection blocks overlapping topics
- [x] Orphan detection finds stale entries
- [x] All tests pass

**COMPLETED:** 2026-01-24

---

## SPRINT 3: Wire All Buildings to Governor

**Goal:** Every token-burning building calls Governor before/after work.
**Demo:** Run tasks across buildings, Governor shows accurate spend from all.
**Priority:** CRITICAL (enables cost control)

### Task 3.1: Create cost tracking wrapper
- **File**: `controltower/cost_wrapper.py` (new)
- **Change**: Decorator/context manager for Governor + Registry integration
- **Validation**:
  ```bash
  python -c "from controltower.cost_wrapper import track_cost; print('OK')"
  ```

### Task 3.2: Wire Kitchen to Governor
- **File**: `kitchen/orchestrator.py`
- **Change**: Add Governor/Registry calls at execute_ticket entry/exit
- **Validation**:
  ```bash
  pytest kitchen/tests/test_orchestrator_cost.py -v
  ```

### Task 3.3: Wire Library to Governor
- **File**: `library/library.py`
- **Change**: Add Governor/Registry calls around research operations
- **Validation**:
  ```bash
  pytest library/tests/test_cost_tracking.py -v
  ```

### Task 3.4: Wire Repair Shop to Governor
- **File**: `repairshop/repairshop.py`
- **Change**: Add Governor/Registry calls around debugging
- **Validation**:
  ```bash
  pytest repairshop/tests/test_cost_tracking.py -v
  ```

### Task 3.5: Wire Lab to Governor
- **File**: `lab/lab.py`
- **Change**: Add Governor/Registry calls around discovery
- **Validation**:
  ```bash
  pytest lab/tests/test_cost_tracking.py -v
  ```

### Task 3.6: Wire Test Track to Governor
- **File**: `testtrack/testtrack.py`
- **Change**: Add Governor/Registry calls around test execution
- **Validation**:
  ```bash
  pytest testtrack/tests/test_cost_tracking.py -v
  ```

### Task 3.7: Wire Memory to Governor
- **File**: `memory/memory.py`
- **Change**: Track embedding costs (even if $0 for Ollama)
- **Validation**:
  ```bash
  python -c "from memory.memory import CogneeMemory; print('Governor-aware')"
  ```

### Task 3.8: Full integration cost test
- **File**: `tests/test_governor_full_integration.py` (new)
- **Change**: Test that exercises all buildings and verifies Governor accuracy
- **Validation**:
  ```bash
  pytest tests/test_governor_full_integration.py -v
  ```

### Sprint 3 Complete When:
- [x] All 6 token-burning buildings call Governor
- [x] Kitchen checks Registry for conflicts before work
- [x] Full integration test passes
- [x] `python -m controltower.governor status` shows all building spend

**COMPLETED:** 2026-01-24

---

## SPRINT 4: Kitchen → Factory Rename

**Goal:** Rename Kitchen to Factory (94 files affected).
**Demo:** `from factory import orchestrator` works, Kitchen shim shows deprecation.
**Priority:** CRITICAL (architecture alignment)

### Task 4.1: Create factory directory structure
- **Files**: `factory/__init__.py`, `factory/orchestrator.py`, etc. (new)
- **Change**: Create factory/ mirroring kitchen/ structure
- **Validation**:
  ```bash
  ls factory/ && python -c "from factory import orchestrator; print('OK')"
  ```

### Task 4.2: Create workshops subdirectory
- **Files**: `factory/workshops/{assembly,foundry,studio}.py` (new)
- **Change**: Workshop modules (stubs initially)
- **Validation**:
  ```bash
  python -c "from factory.workshops import assembly, foundry, studio; print('OK')"
  ```

### Task 4.3: Move orchestrator logic to factory
- **File**: `factory/orchestrator.py`
- **Change**: Copy and adapt kitchen/orchestrator.py
- **Validation**:
  ```bash
  python -c "from factory.orchestrator import FactoryOrchestrator; print('OK')"
  ```

### Task 4.4: Create backwards compatibility shim
- **File**: `kitchen/__init__.py`
- **Change**: Deprecation warning, re-export from factory
- **Validation**:
  ```bash
  python -c "from kitchen import orchestrator" 2>&1 | grep -i deprecat
  ```

### Task 4.5: Update all imports (94 files)
- **Files**: All files referencing kitchen
- **Change**: Update to factory imports
- **Validation**:
  ```bash
  grep -r "from kitchen" . --include="*.py" | grep -v kitchen/__init__.py | wc -l
  # Should be 0
  ```

### Task 4.6: Update Postal routes
- **File**: `postal/routes.py`
- **Change**: Add "factory" to VALID_ROUTES, keep "kitchen" as alias
- **Validation**:
  ```bash
  python -c "from postal.routes import VALID_ROUTES; assert 'factory' in VALID_ROUTES"
  ```

### Task 4.7: Factory PROTOCOL.md
- **File**: `factory/PROTOCOL.md` (new)
- **Change**: Document Factory building
- **Validation**:
  ```bash
  test -f factory/PROTOCOL.md && grep -q "Factory" factory/PROTOCOL.md
  ```

### Sprint 4 Complete When:
- [x] `from factory import orchestrator` works
- [x] `from kitchen import` shows deprecation warning
- [x] All imports updated (0 direct kitchen imports)
- [x] Postal routes include "factory"
- [x] All tests pass

**COMPLETED:** 2026-01-24

---

## SPRINT 5: Street Sweeper Foundation

**Goal:** Street Sweeper runs quick and standard sweeps.
**Demo:** `python -m streetsweeper sweep quick` outputs health report.
**Priority:** HIGH (enables proactive monitoring)

### Task 5.1: Create streetsweeper directory
- **Files**: `streetsweeper/__init__.py`, `streetsweeper/sweeper.py` (new)
- **Validation**:
  ```bash
  python -c "from streetsweeper import Sweeper; print('OK')"
  ```

### Task 5.2: Building health checks
- **File**: `streetsweeper/checks/buildings.py` (new)
- **Change**: Verify all buildings importable
- **Validation**:
  ```bash
  python -c "from streetsweeper.checks.buildings import check_all_buildings; print('OK')"
  ```

### Task 5.3: State file checks
- **File**: `streetsweeper/checks/state.py` (new)
- **Change**: Verify JSON state files valid
- **Validation**:
  ```bash
  python -c "from streetsweeper.checks.state import check_state_files; print('OK')"
  ```

### Task 5.4: Governor budget check
- **File**: `streetsweeper/checks/budget.py` (new)
- **Change**: Check budget level, alert if critical
- **Validation**:
  ```bash
  python -c "from streetsweeper.checks.budget import check_budget; print('OK')"
  ```

### Task 5.5: Orphan detection check
- **File**: `streetsweeper/checks/orphans.py` (new)
- **Change**: Find orphaned work in Registry
- **Validation**:
  ```bash
  python -c "from streetsweeper.checks.orphans import check_orphaned_work; print('OK')"
  ```

### Task 5.6: Sweep runner
- **File**: `streetsweeper/runner.py` (new)
- **Change**: Orchestrate checks by sweep level
- **Validation**:
  ```bash
  python -c "from streetsweeper.runner import run_sweep; run_sweep('quick')"
  ```

### Task 5.7: Street Sweeper CLI
- **File**: `streetsweeper/__main__.py` (new)
- **Change**: CLI with `sweep quick|standard|deep|forensic`
- **Validation**:
  ```bash
  python -m streetsweeper sweep quick
  ```

### Task 5.8: Unit tests
- **File**: `streetsweeper/tests/test_checks.py` (new)
- **Validation**:
  ```bash
  pytest streetsweeper/tests/ -v
  ```

### Sprint 5 Complete When:
- [x] `python -m streetsweeper sweep quick` runs
- [x] Quick sweep checks: buildings, state, budget, orphans
- [x] Sweep report shows pass/fail for each check

**COMPLETED:** 2026-01-24

---

## SPRINT 6: R&D Unification

**Goal:** Library and Lab merged into single R&D building.
**Demo:** `from rnd import research, discover` works seamlessly.
**Priority:** MEDIUM (architectural cleanup)

### Task 6.1: Create R&D directory
- **Files**: `rnd/__init__.py`, `rnd/research.py`, `rnd/discovery.py` (new)
- **Validation**:
  ```bash
  python -c "from rnd import research, discovery; print('OK')"
  ```

### Task 6.2: Move Library functionality
- **File**: `rnd/research.py`
- **Change**: Adapt library/library.py
- **Validation**:
  ```bash
  python -c "from rnd.research import Research; print('OK')"
  ```

### Task 6.3: Move Lab functionality
- **File**: `rnd/discovery.py`
- **Change**: Adapt lab/lab.py
- **Validation**:
  ```bash
  python -c "from rnd.discovery import Discovery; print('OK')"
  ```

### Task 6.4: Create unified pipeline
- **File**: `rnd/pipeline.py` (new)
- **Change**: Research → Discovery seamless flow
- **Validation**:
  ```bash
  python -c "from rnd.pipeline import RnDPipeline; print('OK')"
  ```

### Task 6.5: Create backwards compat shims
- **Files**: `library/__init__.py`, `lab/__init__.py`
- **Change**: Deprecation warnings, re-export from rnd
- **Validation**:
  ```bash
  python -c "from library import library" 2>&1 | grep -i deprecat
  ```

### Task 6.6: R&D PROTOCOL.md
- **File**: `rnd/PROTOCOL.md` (new)
- **Validation**:
  ```bash
  test -f rnd/PROTOCOL.md
  ```

### Sprint 6 Complete When:
- [x] `from rnd import RnD` works (unified facade)
- [x] Library and Lab continue to work directly (no breaking changes)
- [x] Pipeline connects research → experiment (`research_to_experiment`)
- [x] R&D PROTOCOL.md exists

**COMPLETED:** 2026-01-24

**Note:** Implementation kept Library/Lab as-is and created RnD as a unified
facade rather than deprecating the originals. This preserves backwards compat.

---

## SPRINT 7: Model Tier Router

**Goal:** Academy routes to capability tiers (fast/balanced/powerful), not hardcoded models.
**Demo:** Task routing selects appropriate tier, then resolves to current model.
**Priority:** CRITICAL (enables model updates without code changes)

### Task 7.1: Create model tiers config
- **File**: `academy/config/model_tiers.yaml` (new)
- **Change**: Define fast/balanced/powerful/embedding tiers
- **Validation**:
  ```bash
  python -c "import yaml; print(yaml.safe_load(open('academy/config/model_tiers.yaml')))"
  ```

### Task 7.2: Create component routing config
- **File**: `academy/config/component_routing.yaml` (new)
- **Change**: Map components to tiers
- **Validation**:
  ```bash
  python -c "import yaml; print(yaml.safe_load(open('academy/config/component_routing.yaml')))"
  ```

### Task 7.3: Model resolution module
- **File**: `academy/models.py` (new)
- **Change**: `get_model(tier)` resolves tier to current model
- **Validation**:
  ```bash
  python -c "from academy.models import get_model; print(get_model('fast'))"
  ```

### Task 7.4: Component routing module
- **File**: `academy/tier_routing.py` (new)
- **Change**: `route_task(component, task_type)` returns tier
- **Validation**:
  ```bash
  python -c "from academy.tier_routing import route_task; print(route_task('factory', 'worker'))"
  ```

### Task 7.5: Tier-based escalation
- **File**: `academy/tier_escalation.py` (new)
- **Change**: fast → balanced → powerful escalation
- **Validation**:
  ```bash
  python -c "from academy.tier_escalation import Escalator; e = Escalator(); print(e.get_next_tier('fast'))"
  ```

### Task 7.6: Quality check gate
- **File**: `academy/quality.py` (new)
- **Change**: Check output quality, trigger escalation if below threshold
- **Validation**:
  ```bash
  python -c "from academy.quality import QualityChecker; print('OK')"
  ```

### Task 7.7: Powerful-tier review for human-facing
- **File**: `academy/human_review.py` (new)
- **Change**: All human output goes through POWERFUL tier
- **Validation**:
  ```bash
  python -c "from academy.human_review import review_for_human; print('OK')"
  ```

### Task 7.8: Model availability checking
- **File**: `academy/availability.py` (new)
- **Change**: Check model available, trigger fallback if not
- **Validation**:
  ```bash
  python -c "from academy.availability import is_model_available; print('OK')"
  ```

### Task 7.9: Update assembly.py to use tiers
- **File**: `academy/assembly.py`
- **Change**: Replace hardcoded models with tier resolution
- **Validation**:
  ```bash
  python -c "from academy.assembly import AgentBuilder; print('OK')"
  ```

### Sprint 7 Complete When:
- [x] Model tiers config exists
- [x] Component routing config maps to tiers
- [x] `get_model(tier)` resolves correctly
- [x] Escalation follows fast → balanced → powerful
- [x] assembly.py uses tier routing

**COMPLETED:** 2026-01-24

**Implementation Details:**
- Created `academy/config/model_tiers.yaml` - 4 tiers (fast/balanced/powerful/embedding) with fallback chains
- Created `academy/config/component_routing.yaml` - Building→tier mappings + sensitivity overrides
- Created `academy/models.py` - ModelResolver with get_model(), privacy constraints
- Created `academy/tier_routing.py` - TierRouter with route_task(), sensitivity handling
- Created `academy/tier_escalation.py` - Escalator with quality-based tier promotion
- Created `academy/quality.py` - QualityChecker with heuristic checks (completeness, format, clarity)
- Created `academy/human_review.py` - HumanReviewer for POWERFUL tier human-facing output
- Created `academy/availability.py` - AvailabilityChecker for Ollama/cloud providers
- Updated `academy/assembly.py` - AgentBuilder now uses tier routing with fallback to legacy matrix

---

## SPRINT 8: Swarm Engine Enhancements

**Goal:** Multi-agent swarms with cross-provider synthesis.
**Demo:** `/swarm audit "..."` spawns mixed Claude + Gemini agents, produces consensus.
**Priority:** MEDIUM (enhances multi-agent capability)

### Task 8.1: Update swarm profiles for multi-agent mix
- **Files**: `academy/swarm_profiles/*.json`
- **Change**: Each profile specifies agent_mix (Claude/Gemini proportions)
- **Validation**:
  ```bash
  jq '.agent_mix' academy/swarm_profiles/audit.json
  ```

### Task 8.2: Multi-provider spawning
- **File**: `academy/swarm_engine.py`
- **Change**: Spawn via Task tool (Claude) and Antigrav adapter (Gemini)
- **Validation**:
  ```bash
  python -c "from academy.swarm_engine import spawn_agents; print('OK')"
  ```

### Task 8.3: Cross-provider consensus detection
- **File**: `academy/synthesis.py`
- **Change**: Find claims agreed on by multiple providers
- **Validation**:
  ```bash
  python -c "from academy.synthesis import find_consensus; print('OK')"
  ```

### Task 8.4: Partial results handling
- **File**: `academy/swarm_engine.py`
- **Change**: Synthesize even if not all agents complete
- **Validation**:
  ```bash
  python -c "from academy.swarm_engine import SwarmEngine; e = SwarmEngine(); print(e.min_agents_for_synthesis)"
  ```

### Task 8.5: Swarm display with provider indicators
- **File**: `academy/swarm_display.py`
- **Change**: Show provider type (Claude/Gemini) in progress display
- **Validation**:
  ```bash
  python -c "from academy.swarm_display import render_progress; print('OK')"
  ```

### Task 8.6: Timeout handling
- **File**: `academy/swarm_engine.py`
- **Change**: Agent-level timeouts without blocking swarm
- **Validation**:
  ```bash
  python -c "from academy.swarm_engine import SwarmEngine; print(SwarmEngine().timeout_per_agent)"
  ```

### Sprint 8 Complete When:
- [x] Swarm profiles have agent_mix
- [x] Mixed Claude + Gemini agents spawn
- [x] Cross-provider consensus works
- [x] Partial results synthesize
- [x] Timeouts don't block swarm

**COMPLETED:** 2026-01-24

**Implementation Details:**
- Created `academy/swarm_profiles/` with 6 profile JSONs (audit, ideation, decision, postmortem, strategy, risk)
- Each profile specifies agent_mix ratios and per-agent provider assignments
- Created `academy/swarm_engine.py` - SwarmEngine with async multi-provider spawning
- Created `academy/synthesis.py` - Cross-provider consensus detection with claim extraction
- SwarmEngine handles partial results (min_agents_for_synthesis=2)
- Created `academy/swarm_display.py` - Provider indicators and progress visualization
- Timeout handling per-agent without blocking swarm (asyncio.gather with return_exceptions)

---

## SPRINT 9: Feedback Loop + Trust Ladder

**Goal:** Outcomes improve routing, trust adjusts automatically.
**Demo:** After N tasks, show routing accuracy improvements and trust level changes.
**Priority:** MEDIUM (enables self-improvement)

### Task 9.1: Outcome tracking
- **File**: `controltower/feedback.py` (new)
- **Change**: Track task outcomes (success/failure, model, cost)
- **Validation**:
  ```bash
  python -c "from controltower.feedback import Feedback; f = Feedback(); print('OK')"
  ```

### Task 9.2: Success rate by model
- **File**: `controltower/feedback.py`
- **Change**: Calculate success rate per model, per task type
- **Validation**:
  ```bash
  python -c "from controltower.feedback import Feedback; f = Feedback(); print(f.get_success_rates())"
  ```

### Task 9.3: Routing rule adjustment
- **File**: `controltower/feedback.py`
- **Change**: If model consistently fails, adjust routing default
- **Validation**:
  ```bash
  python -c "from controltower.feedback import Feedback; print(Feedback().get_recommended_adjustments())"
  ```

### Task 9.4: Move trust tracking to Control Tower
- **File**: `controltower/trust.py` (new)
- **Change**: Centralize trust level management
- **Validation**:
  ```bash
  python -c "from controltower.trust import TrustManager; t = TrustManager(); print(t.get_level('kitchen'))"
  ```

### Task 9.5: Automatic trust adjustment
- **File**: `controltower/trust.py`
- **Change**: Adjust trust based on outcome patterns
- **Validation**:
  ```bash
  python -c "
  from controltower.trust import TrustManager
  t = TrustManager()
  for _ in range(10): t.record_outcome('agent-1', 'success')
  print(t.get_level('agent-1'))
  "
  ```

### Task 9.6: Review requirements by trust
- **File**: `controltower/trust.py`
- **Change**: L0 = review everything, L3 = exceptions only
- **Validation**:
  ```bash
  python -c "from controltower.trust import TrustManager; print(TrustManager().get_review_requirements('L0'))"
  ```

### Task 9.7: Trust dashboard
- **File**: `controltower/trust.py`
- **Change**: CLI to view trust levels
- **Validation**:
  ```bash
  python -m controltower.trust status
  ```

### Sprint 9 Complete When:
- [x] Outcomes tracked per task
- [x] Success rates calculated
- [x] Trust adjusts automatically
- [x] Review requirements vary by level
- [x] Trust status viewable via CLI

**COMPLETED:** 2026-01-24

**Implementation Details:**
- Created `controltower/feedback.py` - Outcome tracking with SQLite persistence
- Feedback tracks task_id, building, task_type, model, provider, success, cost, duration
- Success rates calculated by model/task_type with configurable min_samples
- Routing adjustments recommended based on failure/success thresholds
- Created `controltower/trust.py` - Trust ladder (L0-L3) with automatic adjustment
- Trust upgrades after 10+ successful tasks at 95%+ success rate
- Trust downgrades on 3 consecutive failures or <80% success rate
- Review requirements vary by level: L0=all, L1=P1+, L2=P0, L3=exceptions
- CLI: `python -m controltower.trust status` shows all trust levels

---

## SPRINT 10: Documentation + Cleanup

**Goal:** Remove deprecated code, update all docs.
**Demo:** Clean codebase, accurate PROTOCOL.md files, updated CLAUDE.md.
**Priority:** REQUIRED (finalization)

### Task 10.1: Remove deprecated directories
- **Files**: Keep only shims in `kitchen/`, `library/`, `lab/`
- **Validation**:
  ```bash
  ls kitchen/  # Should only show __init__.py
  ```

### Task 10.2: Update all PROTOCOL.md files
- **Files**: All building PROTOCOL.md
- **Change**: Ensure accuracy with new architecture
- **Validation**:
  ```bash
  for f in */PROTOCOL.md; do head -5 "$f"; done
  ```

### Task 10.3: Update CLAUDE.md
- **File**: `CLAUDE.md`
- **Change**: Reflect Factory, R&D, model tiers, Street Sweeper
- **Validation**:
  ```bash
  grep -q "Factory" CLAUDE.md && grep -q "R&D" CLAUDE.md
  ```

### Task 10.4: Update ARCHITECTURE_PLAN.md status
- **File**: `ARCHITECTURE_PLAN.md`
- **Change**: Status = IMPLEMENTED
- **Validation**:
  ```bash
  grep -q "IMPLEMENTED" ARCHITECTURE_PLAN.md
  ```

### Task 10.5: Final integration test
- **File**: `tests/test_v3_integration.py` (new)
- **Change**: Comprehensive v3 architecture test
- **Validation**:
  ```bash
  pytest tests/test_v3_integration.py -v
  ```

### Sprint 10 Complete When:
- [ ] Deprecated directories contain only shims
- [ ] All PROTOCOL.md files accurate
- [ ] CLAUDE.md updated
- [ ] Full integration test passes

---

## Dependency Graph

```
Sprint 1 ──► Sprint 2 ──► Sprint 3 ──► Sprint 4 ──► Sprint 7 ──► Sprint 10
   │                                      │            │
   │                                      │            └──► Sprint 8
   │                                      │
   │                                      └──► Sprint 5
   │
   └──────────────────────────────────────────► Sprint 6

                                                        Sprint 9 ──► Sprint 10
```

**Critical Path:** 1 → 2 → 3 → 4 → 7 → 10

---

## Removed/Deferred Items

### Removed (Separate Projects)
- Tesseract integration (separate memory project)
- macOS menu bar app (future phase)

### Deferred to Future Sprints
- Forge (self-skill creation from patterns)
- Pattern Recognizer (cross-session learning)
- Deep/Forensic Street Sweeper sweeps with Sonnet/Opus analysis

---

## Resource Requirements

| Resource | Purpose |
|----------|---------|
| Python 3.10+ | Core runtime |
| pytest | Testing |
| jsonschema | Schema validation |
| PyYAML | Config files |
| Ollama | Local model routing |
| Claude API | Claude agents |
| Antigrav | Gemini agents |

---

## Success Metrics

After Sprint 10:
- [ ] Governor shows accurate spend across all buildings
- [ ] Registry prevents parallel work on same topics
- [ ] Factory rename complete (0 kitchen imports)
- [ ] Street Sweeper quick sweep runs successfully
- [ ] R&D pipeline connects research → discovery
- [ ] Model tier routing works (no hardcoded models)
- [ ] Trust levels tracked and adjusted
- [ ] All tests pass

---

**Status:** READY FOR MAYOR APPROVAL
**Estimated Effort:** 10 sprints, ~85 atomic tasks
