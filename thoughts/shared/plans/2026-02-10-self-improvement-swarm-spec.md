# Paradise City Self-Improvement Swarm Specification

**Date:** 2026-02-10
**Branch:** `feat/reflection-agent`
**Status:** SPEC - Awaiting Director approval
**Estimated Total Agents:** ~85 Sonnet workers + 5 Opus overseers
**Execution Model:** 6 Waves, 5 Annexes, 15 Buildings

---

## Architecture Overview

```
DIRECTOR (Dru)
    |
    v
5x OPUS OVERSEERS (one per Annex)
    |
    +-- Command Annex Overseer (Opus)
    |       +-- Wave 1-6 Sonnet workers for Control Tower
    |
    +-- Port Annex Overseer (Opus)
    |       +-- Wave 1-6 Sonnet workers for Port, Customs, Immigration, Embassy
    |
    +-- Factory Annex Overseer (Opus)
    |       +-- Wave 1-6 Sonnet workers for Factory, R&D
    |
    +-- QA Annex Overseer (Opus)
    |       +-- Wave 1-6 Sonnet workers for Test Track, Repair Shop
    |
    +-- Commons Annex Overseer (Opus)
            +-- Wave 1-6 Sonnet workers for Memory, Museum, Locksmith,
                Postal, Infrastructure, Street Sweeper, Core
```

### Execution Rules

1. **File Locks Are Sacred:** No two agents touch the same file in the same wave
2. **Waves Are Sequential:** Wave N+1 starts only after Wave N completes and passes validation
3. **Within a Wave:** All agents run concurrently (max parallelism)
4. **Opus Overseers:** Run between waves to validate, synthesize, and re-plan if needed
5. **Tests Run After Every Wave:** `python3 -m pytest testtrack/functional_tests/ -v`
6. **Governor Budget:** Each wave has a cost cap. Overseer can abort if exceeded

### Model Assignments

| Role | Model | Cost | Reasoning |
|------|-------|------|-----------|
| Annex Overseer | Opus | $$$ | Cross-building coordination, conflict resolution, quality gates |
| Implementation Worker | Sonnet | $$ | Code writing, refactoring, feature implementation |
| Test Writer | Sonnet | $$ | Test creation requires understanding implementation |
| Documentation Worker | Haiku | $ | Doc updates, comments, README changes |
| Validation Worker | Haiku | $ | Linting, type checking, format verification |

---

## Wave 0: Foundation (Pre-requisites)

**Purpose:** Create shared utilities and patterns that later waves depend on.
**Overseer:** All 5 Opus overseers validate their annex's foundation.

### Agent 0.1: Core Security Hardening
- **Model:** Sonnet
- **Building:** Core
- **File Locks:** `core/security.py`
- **Task:** Add `validate_identifier()` for all ID patterns (ticket, agent, escalation, directive). Add `sanitize_log_message()` to strip secrets from log output. Add `RateLimiter` class for API call throttling.
- **Validation:** `python3 -c "from core.security import validate_identifier, sanitize_log_message, RateLimiter"`

### Agent 0.2: Core Schemas Enhancement
- **Model:** Sonnet
- **Building:** Core
- **File Locks:** `core/schemas.py`
- **Task:** Add `GovernorBudgetPayload`, `TrustUpdatePayload`, `GridEventPayload` Pydantic-style dataclasses. Add `validate_payload()` generic validator.
- **Validation:** `python3 -c "from core.schemas import GovernorBudgetPayload, TrustUpdatePayload"`

### Agent 0.3: Shared Test Fixtures
- **Model:** Sonnet
- **Building:** Test Track
- **File Locks:** `testtrack/functional_tests/conftest.py`
- **Task:** Create shared pytest fixtures: `tmp_state_dir`, `mock_grid`, `mock_governor`, `mock_trust_manager`, `sample_ticket`, `sample_directive`. Every future test file imports from here instead of recreating mocks.
- **Validation:** `python3 -m pytest testtrack/functional_tests/conftest.py --collect-only`

---

## Wave 1: Control Tower Improvements (Command Annex)

**Overseer:** Command Annex Opus
**Parallel Agents:** 8
**Cost Cap:** $5.00

### Agent 1.1: Governor Spawn Enforcement
- **Model:** Sonnet
- **File Locks:** `controltower/governor/governor.py`
- **Task:** Implement `request_spawn(building, estimated_cost, agent_type)` method. Add `check_token_budget(ticket_id, token_budget)`. Wire into pressure gate logic so spawns are denied when budget is exhausted. Add `record_token_usage()`.
- **Depends On:** Wave 0
- **Validation:** `python3 -c "from controltower.governor.governor import Governor; g = Governor(); print(g.request_spawn)"`

### Agent 1.2: Trust Grid Integration
- **Model:** Sonnet
- **File Locks:** `controltower/trust.py`
- **Task:** After `record_outcome()`, publish `controltower.trust.updated` event to Grid with `{agent_id, old_level, new_level, reason}`. Import Grid lazily. Add `get_trust_summary()` method returning aggregate stats per building.
- **Depends On:** Wave 0
- **Validation:** `python3 -c "from controltower.trust import TrustManager"`

### Agent 1.3: Feedback Pattern Detector
- **Model:** Sonnet
- **File Locks:** `controltower/feedback.py`
- **Task:** Add `detect_patterns(window_days=7)` that scans feedback.db for repeated failure modes (same building + same error category). Return top-5 recurring failures. Add `get_routing_adjustments()` that suggests model tier changes based on success/fail ratios per building.
- **Depends On:** Wave 0
- **Validation:** `python3 -c "from controltower.feedback import FeedbackManager; fm = FeedbackManager(); print(fm.detect_patterns)"`

### Agent 1.4: Planner Dependency Graph
- **Model:** Sonnet
- **File Locks:** `controltower/planner.py`
- **Task:** Add `_build_dependency_graph(steps)` that creates a DAG from plan steps. Add `_detect_circular_deps()`. Add `get_critical_path()` for estimating plan duration. Support `depends_on` field in plan steps.
- **Depends On:** Wave 0
- **Validation:** `python3 -c "from controltower.planner import Planner"`

### Agent 1.5: Radar Metric Trends
- **Model:** Sonnet
- **File Locks:** `controltower/radar.py`
- **Task:** Add `_calculate_trends(metric_name, window_hours=24)` computing slope via linear regression on recent metric values. Add `_detect_drift(metric_name)` using CUSUM algorithm. Publish anomalies to Grid.
- **Depends On:** Wave 0
- **Validation:** `python3 -c "from controltower.radar import Radar"`

### Agent 1.6: TimeKeeper Estimation
- **Model:** Sonnet
- **File Locks:** `controltower/timekeeper.py`
- **Task:** Add `estimate_duration(task_type, building)` using historical completion data. Add `get_overdue_tasks(threshold_multiplier=2.0)` returning tasks exceeding 2x estimated duration. Add `get_efficiency_report(building)`.
- **Depends On:** Wave 0
- **Validation:** `python3 -c "from controltower.timekeeper import TimeKeeper"`

### Agent 1.7: Notion Sync Directive Push
- **Model:** Sonnet
- **File Locks:** `controltower/notion_sync.py`
- **Task:** Implement `sync_directives_to_notion()` reading from directives.db and creating/updating Notion pages. Implement `sync_from_notion()` polling for status changes. Add `_map_directive_to_notion_props()` field mapper.
- **Depends On:** Wave 0
- **Validation:** `python3 -c "from controltower.notion_sync import NotionSync; ns = NotionSync(); print(ns.sync_directives_to_notion)"`

### Agent 1.8: Control Tower Tests
- **Model:** Sonnet
- **File Locks:** `testtrack/functional_tests/test_controltower_wave1.py`
- **Task:** Write tests for ALL Wave 1 changes: Governor spawn enforcement (3 tests), Trust Grid publishing (2 tests), Feedback pattern detection (3 tests), Planner dependency graph (3 tests), Radar trends (2 tests), TimeKeeper estimation (2 tests). Use conftest fixtures.
- **Depends On:** Agents 1.1-1.7
- **Validation:** `python3 -m pytest testtrack/functional_tests/test_controltower_wave1.py -v`

---

## Wave 2: Port Annex Improvements

**Overseer:** Port Annex Opus
**Parallel Agents:** 10
**Cost Cap:** $6.00

### Agent 2.1: Port Connection Pooling
- **Model:** Sonnet
- **File Locks:** `port/client.py`
- **Task:** Add connection pool for Ollama HTTP client (max 5 concurrent). Add `_health_check_loop()` background thread pinging `/api/tags` every 30s. Add `get_latency_stats()` returning p50/p95/p99 from recent requests. Cache model availability for 60s.
- **Validation:** `python3 -c "from port.client import get_client; c = get_client(); print(c.get_latency_stats)"`

### Agent 2.2: Port Retry Logic
- **Model:** Sonnet
- **File Locks:** `port/retry.py` (NEW)
- **Task:** Create `RetryPolicy` dataclass with `max_retries`, `backoff_factor`, `retry_on_status`. Create `retry_with_backoff(fn, policy)` decorator. Create `CircuitBreaker` class (closed/open/half-open states, failure threshold, recovery timeout).
- **Validation:** `python3 -c "from port.retry import RetryPolicy, retry_with_backoff, CircuitBreaker"`

### Agent 2.3: Customs Sensitivity Routing
- **Model:** Sonnet
- **File Locks:** `customs/routing.py`
- **Task:** Add `_enforce_sensitivity(tier, sensitivity)` that blocks RESTRICTED data from cloud tiers. Add `get_routing_stats()` returning tier distribution over last N requests. Add `_log_routing_decision()` for audit trail.
- **Validation:** `python3 -c "from customs.routing import route_task"`

### Agent 2.4: Customs Quality Tracking
- **Model:** Sonnet
- **File Locks:** `customs/quality.py`
- **Task:** Add `record_quality_score(request_id, score, dimensions)` storing per-request quality. Add `get_quality_trends(building, window_days=7)` returning quality metrics over time. Add `should_escalate_tier(building)` based on quality scores.
- **Validation:** `python3 -c "from customs.quality import check_quality"`

### Agent 2.5: Immigration Charter Evolution
- **Model:** Sonnet
- **File Locks:** `immigration/charter.py`, `immigration/charter_evolution.py`
- **Task:** Implement `evolve_charter(building, feedback_data)` that reads feedback patterns and suggests charter updates. Add `_diff_charter(old, new)` for version comparison. Add `get_evolution_history(building)`.
- **Validation:** `python3 -c "from immigration.charter import load_charter"`

### Agent 2.6: Immigration Agent Registry Cleanup
- **Model:** Sonnet
- **File Locks:** `immigration/agent_registry.py`
- **Task:** Add `cleanup_stale(max_age_hours=24)` removing dead agent records. Add `get_agent_stats(building)` returning spawn count, success rate, avg duration per building. Add `find_agent(agent_id)` lookup.
- **Validation:** `python3 -c "from immigration.agent_registry import AgentRegistry"`

### Agent 2.7: Embassy Ollama Structured Output
- **Model:** Sonnet
- **File Locks:** `embassy/ollama/adapter.py`
- **Task:** Add `query_json(prompt, schema)` method that appends JSON formatting instructions and validates response against schema. Add `query_with_retry(prompt, max_retries=3)` using exponential backoff. Add `get_model_info(model_name)` returning context length and capabilities.
- **Validation:** `python3 -c "from embassy.ollama.adapter import OllamaAdapter"`

### Agent 2.8: Embassy Gemini Adapter
- **Model:** Sonnet
- **File Locks:** `embassy/gemini/adapter.py`
- **Task:** Implement real Gemini API calls in `query()` and `execute_stream()` (currently stubs). Use `google-generativeai` SDK. Add `health()` checking API key and connectivity. Add `list_models()` returning available Gemini models.
- **Validation:** `python3 -c "from embassy.gemini.adapter import GeminiAdapter; a = GeminiAdapter(); print(a.health())"`

### Agent 2.9: Embassy Provider Health Dashboard
- **Model:** Sonnet
- **File Locks:** `embassy/health.py` (NEW)
- **Task:** Create `ProviderHealthDashboard` that polls all adapters (Ollama, Claude, Grok, Gemini, MLX) via `health()`. Return unified status dict. Add `get_cheapest_available(capability)` returning the cheapest provider that supports a given capability. Add `get_fastest_available()`.
- **Validation:** `python3 -c "from embassy.health import ProviderHealthDashboard"`

### Agent 2.10: Port Annex Tests
- **Model:** Sonnet
- **File Locks:** `testtrack/functional_tests/test_port_wave2.py`
- **Task:** Tests for: Port connection pooling (2), Port retry/circuit breaker (4), Customs sensitivity routing (2), Customs quality tracking (2), Immigration charter evolution (2), Agent registry cleanup (2), Ollama structured output (2), Embassy health dashboard (2). Total: 18 tests.
- **Validation:** `python3 -m pytest testtrack/functional_tests/test_port_wave2.py -v`

---

## Wave 3: Factory + QA Annex Improvements

**Overseer:** Factory Annex Opus + QA Annex Opus (joint)
**Parallel Agents:** 10
**Cost Cap:** $6.00

### Agent 3.1: Factory Memory Recording
- **Model:** Sonnet
- **File Locks:** `factory/orchestrator.py`
- **Task:** In `_complete_ticket()`, after recording feedback and trust, call `memory.add()` with ticket summary tagged by building. In `_handle_failure()`, add pitfall memory. Ensure both paths use consistent Memory v2 API. Add `_extract_learning(ticket_result)` method.
- **Validation:** `python3 -c "from factory.orchestrator import Orchestrator"`

### Agent 3.2: Factory Lifecycle Shift Handoff
- **Model:** Sonnet
- **File Locks:** `factory/lifecycle.py`
- **Task:** In `record_completion()`, capture shift context (tickets completed, errors seen, patterns detected). Add `get_shift_summary()` returning structured handoff for next agent. Store shift data in `~/.autonomous/paradise-city/controltower/shifts/`.
- **Validation:** `python3 -c "from factory.lifecycle import LifecycleOrchestrator"`

### Agent 3.3: Factory Daemon Graceful Shutdown
- **Model:** Sonnet
- **File Locks:** `factory/daemon.py`
- **Task:** Add SIGTERM/SIGINT handler that: (1) sets shutdown flag, (2) waits for active workers to complete (max 60s), (3) saves state to disk, (4) publishes `factory.daemon.shutdown` to Grid. Add `_save_checkpoint()` and `_restore_checkpoint()`.
- **Validation:** `python3 -c "from factory.daemon import FactoryDaemon"`

### Agent 3.4: R&D Discovery Engine
- **Model:** Sonnet
- **File Locks:** `rnd/discovery.py`
- **Task:** Implement `discover_opportunities(codebase_path)` that scans for: TODO/FIXME comments, functions >50 lines, files with no tests, circular imports. Return ranked list of improvement opportunities. Add `_scan_complexity(file_path)` using AST analysis.
- **Validation:** `python3 -c "from rnd.discovery import discover_opportunities"`

### Agent 3.5: R&D Research with Port Integration
- **Model:** Sonnet
- **File Locks:** `rnd/research.py`
- **Task:** Wire `_research_via_port()` to use tiered model selection: fast for summaries, balanced for analysis, powerful for synthesis. Add `research_codebase(path, question)` that combines file reading + LLM analysis. Add result caching with TTL.
- **Validation:** `python3 -c "from rnd.research import ResearchEngine"`

### Agent 3.6: R&D Experiment Framework
- **Model:** Sonnet
- **File Locks:** `rnd/experiments.py` (NEW)
- **Task:** Create `Experiment` dataclass with `hypothesis`, `method`, `metrics`, `result`. Create `ExperimentRunner` that: (1) records baseline, (2) applies change, (3) measures metrics, (4) compares to baseline. Store results in `~/.autonomous/paradise-city/rnd/experiments/`.
- **Validation:** `python3 -c "from rnd.experiments import Experiment, ExperimentRunner"`

### Agent 3.7: Test Track Coverage Reporting
- **Model:** Sonnet
- **File Locks:** `testtrack/core.py`
- **Task:** Add `_measure_coverage(test_results)` that calculates: buildings tested, buildings untested, test count per building, pass rate per building. Add `generate_coverage_report()` writing to `testtrack/reports/`. Add `get_untested_buildings()`.
- **Validation:** `python3 -c "from testtrack.core import TestRunner"`

### Agent 3.8: Test Track Regression Detection
- **Model:** Sonnet
- **File Locks:** `testtrack/regression.py` (NEW)
- **Task:** Create `RegressionDetector` that compares current test results against historical baselines. Detect: new failures, flaky tests (pass/fail alternation), performance regressions (>20% slower). Store baselines in `testtrack/baselines/`.
- **Validation:** `python3 -c "from testtrack.regression import RegressionDetector"`

### Agent 3.9: Repair Shop Diagnostic Patterns
- **Model:** Sonnet
- **File Locks:** `repairshop/core.py`
- **Task:** Add `_classify_error(error_message)` categorizing errors into: import_error, attribute_error, type_error, runtime_error, timeout. Add `suggest_fix(error_category, context)` returning repair strategies. Add `get_common_repairs(building)` from historical data.
- **Validation:** `python3 -c "from repairshop.core import RepairShop"`

### Agent 3.10: Factory+QA Tests
- **Model:** Sonnet
- **File Locks:** `testtrack/functional_tests/test_factory_qa_wave3.py`
- **Task:** Tests for: Factory memory recording (2), lifecycle shift handoff (2), daemon graceful shutdown (2), R&D discovery (3), R&D experiments (2), Test Track coverage (2), regression detection (3), Repair Shop diagnostics (2). Total: 18 tests.
- **Validation:** `python3 -m pytest testtrack/functional_tests/test_factory_qa_wave3.py -v`

---

## Wave 4: Commons Annex Improvements (Part 1 - Memory, Museum, Locksmith)

**Overseer:** Commons Annex Opus
**Parallel Agents:** 9
**Cost Cap:** $5.00

### Agent 4.1: Memory Trajectory-to-Memory Bridge
- **Model:** Sonnet
- **File Locks:** `memory/v2.py`
- **Task:** Add `ingest_from_trajectory(trajectory_file)` that reads a trajectory JSON (sequence of actions/observations), extracts key learnings, and stores each as a MemoryEntry with `source="trajectory"`. Add `get_trajectory_learnings(building)`.
- **Validation:** `python3 -c "from memory.v2 import MemoryV2"`

### Agent 4.2: Memory FSRS-6 Decay Tuning
- **Model:** Sonnet
- **File Locks:** `memory/decay/fsrs.py`
- **Task:** Add `auto_tune_parameters(review_history)` that adjusts FSRS parameters based on actual recall rates. Add `get_retention_stats()` returning current retention rate, optimal interval distribution, overdue count. Add `bulk_reschedule(entries)`.
- **Validation:** `python3 -c "from memory.decay.fsrs import FSRSScheduler"`

### Agent 4.3: Memory Hybrid Retrieval Ranking
- **Model:** Sonnet
- **File Locks:** `memory/retrieval/hybrid.py`
- **Task:** Add `_rerank_results(query, candidates, method='rrf')` implementing Reciprocal Rank Fusion for combining keyword + semantic results. Add `_compute_relevance_score(query, entry)` using TF-IDF + cosine similarity blend. Add configurable weights.
- **Validation:** `python3 -c "from memory.retrieval.hybrid import HybridRetriever"`

### Agent 4.4: Memory Prospective Reminders
- **Model:** Sonnet
- **File Locks:** `memory/core/prospective.py`
- **Task:** Add `check_due_intentions(now=None)` returning intentions whose `due_at` has passed. Add `snooze_intention(intention_id, minutes)`. Add `complete_intention(intention_id, result)`. Add `get_overdue_count()` for dashboard.
- **Validation:** `python3 -c "from memory.core.prospective import ProspectiveMemory"`

### Agent 4.5: Museum Complete Cartographers
- **Model:** Sonnet
- **File Locks:** `museum/guide.py`
- **Task:** Complete the 6 stub cartographer methods: `_map_port()`, `_map_customs()`, `_map_immigration()`, `_map_embassy()`, `_map_repairshop()`, `_map_infrastructure()`. Each should return a building map dict with `files`, `entry_points`, `dependencies`, `protocols`. Pattern: follow existing `_map_factory()` and `_map_controltower()`.
- **Validation:** `python3 -c "from museum.guide import MuseumGuide; g = MuseumGuide(); print(len(g.generate_city_map()['buildings']))"`

### Agent 4.6: Museum Curator Auto-Documentation
- **Model:** Sonnet
- **File Locks:** `museum/curator.py`
- **Task:** Add `auto_document_building(building_name)` that: (1) reads all .py files in building, (2) extracts docstrings, classes, functions, (3) generates a structured markdown doc. Add `detect_undocumented(building)` finding functions without docstrings. Add `generate_api_reference(building)`.
- **Validation:** `python3 -c "from museum.curator import Curator"`

### Agent 4.7: Locksmith Key Rotation
- **Model:** Sonnet
- **File Locks:** `locksmith/src/vault/rotation.rs` (NEW)
- **Task:** Add `rotate_key(key_name, new_value)` that: (1) archives old value with timestamp, (2) stores new value, (3) logs rotation event. Add `check_key_age(key_name)` returning days since last rotation. Add `get_expiring_keys(max_age_days=90)`. **Note:** If Rust compilation is not available, create a Python wrapper at `locksmith/rotation.py` instead.
- **Validation:** `python3 -c "from locksmith.rotation import check_key_age"` OR `cargo test -p locksmith`

### Agent 4.8: Locksmith Audit Trail
- **Model:** Sonnet
- **File Locks:** `locksmith/audit.py` (NEW)
- **Task:** Create `AuditLog` class that records all credential access: `who`, `what_key`, `action` (read/write/rotate), `timestamp`, `source_building`. Store in append-only JSONL file. Add `get_access_log(key_name, days=30)`. Add `detect_anomalous_access()`.
- **Validation:** `python3 -c "from locksmith.audit import AuditLog"`

### Agent 4.9: Commons Part 1 Tests
- **Model:** Sonnet
- **File Locks:** `testtrack/functional_tests/test_commons_wave4.py`
- **Task:** Tests for: Memory trajectory ingestion (2), FSRS tuning (2), Hybrid retrieval ranking (2), Prospective reminders (3), Museum cartographers (2), Museum curator (2), Locksmith rotation (2), Locksmith audit (2). Total: 17 tests.
- **Validation:** `python3 -m pytest testtrack/functional_tests/test_commons_wave4.py -v`

---

## Wave 5: Commons Annex Improvements (Part 2 - Postal, Infrastructure, Street Sweeper)

**Overseer:** Commons Annex Opus
**Parallel Agents:** 9
**Cost Cap:** $5.00

### Agent 5.1: Postal Per-Building Slack Channels
- **Model:** Sonnet
- **File Locks:** `postal/slack_bots.py`
- **Task:** Implement `get_channel_for_building(building)` mapping each building to a Slack channel name. Add `send_building_notification(building, message, urgency)` routing to correct channel. Add `get_channel_config()` returning all building→channel mappings. Support override via env vars.
- **Validation:** `python3 -c "from postal.slack_bots import get_channel_for_building"`

### Agent 5.2: Postal Escalation Chain
- **Model:** Sonnet
- **File Locks:** `postal/escalation.py`
- **Task:** Add `_build_escalation_chain(urgency)` returning ordered list: stdout → log → slack → email. Add `escalate_with_chain(reason, urgency, source_building)` that tries each channel in order, stopping on first success. Add `get_chain_stats()` showing which channels are most used.
- **Validation:** `python3 -c "from postal.escalation import EscalationManager"`

### Agent 5.3: Postal Approval Templates
- **Model:** Sonnet
- **File Locks:** `postal/approval_watcher.py`
- **Task:** Add `_format_approval_message(request, template="default")` with templates for: budget_approval, deploy_approval, trust_promotion, security_override. Add `get_pending_approvals_summary()`. Add `bulk_approve(escalation_ids, responder)`.
- **Validation:** `python3 -c "from postal.approval_watcher import ApprovalWatcher"`

### Agent 5.4: Infrastructure Dispatch Board
- **Model:** Sonnet
- **File Locks:** `infrastructure/dispatch.py`
- **Task:** Add `get_board_state()` returning: active agents by building, pending tickets by priority, recent completions (last hour). Add `assign_next(building)` pulling highest-priority unassigned ticket. Add `get_bottlenecks()` identifying buildings with queue depth > 3.
- **Validation:** `python3 -c "from infrastructure.dispatch import DispatchBoard"`

### Agent 5.5: Infrastructure Briefing Templates
- **Model:** Sonnet
- **File Locks:** `infrastructure/briefing.py`
- **Task:** Add per-building briefing templates with building-specific context: factory briefing includes active ticket count, controltower briefing includes current directives, rnd briefing includes recent discoveries. Add `get_template(building)` and `render_briefing(building, context)`.
- **Validation:** `python3 -c "from infrastructure.briefing import BriefingAssembler"`

### Agent 5.6: Infrastructure Shift Change Protocol
- **Model:** Sonnet
- **File Locks:** `infrastructure/shift_change.py`
- **Task:** Add `create_handoff(outgoing_agent_id, building)` collecting: completed tickets, pending tickets, known issues, memory notes. Add `receive_handoff(incoming_agent_id, handoff)` loading context. Add `get_recent_handoffs(building, count=5)`.
- **Validation:** `python3 -c "from infrastructure.shift_change import ShiftChangeManager"`

### Agent 5.7: Street Sweeper Deep Checks
- **Model:** Sonnet
- **File Locks:** `streetsweeper/checks/deep.py` (NEW if needed, else `streetsweeper/sweeper.py`)
- **Task:** Add deep analysis checks: (1) circular import detection across all buildings, (2) dead code detection (unused functions/classes), (3) credential leak scan (regex for API keys, tokens in .py files), (4) dependency freshness check (are imports using deprecated APIs?). Add `run_deep_analysis()` orchestrating all checks.
- **Validation:** `python3 -c "from streetsweeper.sweeper import StreetSweeper"`

### Agent 5.8: Street Sweeper Auto-Remediation
- **Model:** Sonnet
- **File Locks:** `streetsweeper/remediation.py` (NEW)
- **Task:** Create `AutoRemediator` that can fix common issues: (1) add missing `from __future__ import annotations` where needed, (2) remove unused imports, (3) add missing `__init__.py` files, (4) fix common type annotation issues. Each fix is logged and reversible. Add `get_fixable_issues()` and `apply_fixes(issues, dry_run=True)`.
- **Validation:** `python3 -c "from streetsweeper.remediation import AutoRemediator"`

### Agent 5.9: Commons Part 2 Tests
- **Model:** Sonnet
- **File Locks:** `testtrack/functional_tests/test_commons_wave5.py`
- **Task:** Tests for: Postal per-building channels (2), escalation chain (3), approval templates (2), dispatch board (3), briefing templates (2), shift change (3), deep checks (2), auto-remediation (3). Total: 20 tests.
- **Validation:** `python3 -m pytest testtrack/functional_tests/test_commons_wave5.py -v`

---

## Wave 6: Integration, Swarm Profiles, and Cross-Building Wiring

**Overseer:** ALL 5 Opus overseers collaborate
**Parallel Agents:** 8
**Cost Cap:** $5.00

### Agent 6.1: Swarm Profile - Building Self-Audit
- **Model:** Sonnet
- **File Locks:** `immigration/swarm_profiles/building_self_audit.json`
- **Task:** Create new swarm profile that each building can use to audit itself. 4 agents: (1) code quality analyzer (Mode 79), (2) test coverage checker (Mode 41), (3) documentation auditor (Mode 43), (4) security reviewer (Mode 80). Each receives building name and scans only that building's files.
- **Validation:** `python3 -c "from immigration.swarm_engine import SwarmEngine; e = SwarmEngine(); e.load_profile('building_self_audit')"`

### Agent 6.2: Swarm Profile - Cross-Building Integration
- **Model:** Sonnet
- **File Locks:** `immigration/swarm_profiles/integration_test.json`
- **Task:** Create swarm profile for testing cross-building integration. 4 agents: (1) Factory→ControlTower flow tester, (2) Immigration→Factory spawn flow tester, (3) Postal→ControlTower escalation tester, (4) Memory→Factory learning loop tester.
- **Validation:** `python3 -c "from immigration.swarm_engine import SwarmEngine; e = SwarmEngine(); e.load_profile('integration_test')"`

### Agent 6.3: Grid Event Catalog
- **Model:** Sonnet
- **File Locks:** `controltower/grid_catalog.py` (NEW)
- **Task:** Create `GridEventCatalog` enumerating all Grid topics with their schemas: `factory.ticket.completed`, `controltower.trust.updated`, `immigration.agent.spawned`, `postal.escalation.created`, etc. Add `validate_event(topic, data)`. Add `get_subscribers(topic)`. This is the contract between buildings.
- **Validation:** `python3 -c "from controltower.grid_catalog import GridEventCatalog; print(len(GridEventCatalog.ALL_TOPICS))"`

### Agent 6.4: Cross-Building Health Dashboard
- **Model:** Sonnet
- **File Locks:** `controltower/dashboard.py` (NEW)
- **Task:** Create `CityDashboard` aggregating: per-building agent count, per-building success rate, Governor budget remaining, Trust ladder distribution, Memory stats, Postal pending escalations. Add `to_json()` and `to_text()` formatters. Add `get_building_health(building)` detail view.
- **Validation:** `python3 -c "from controltower.dashboard import CityDashboard"`

### Agent 6.5: Governor Cross-Building Budget
- **Model:** Sonnet
- **File Locks:** `controltower/governor/budget_policy.py` (NEW)
- **Task:** Create `BudgetPolicy` with per-building limits. Add `get_building_budget(building)`. Add `redistribute_unused(from_building, to_building)`. Add `get_spending_report(period='daily')`. Add `set_emergency_budget(building, amount)` for critical overrides.
- **Validation:** `python3 -c "from controltower.governor.budget_policy import BudgetPolicy"`

### Agent 6.6: Immigration Swarm Coordinator
- **Model:** Sonnet
- **File Locks:** `immigration/swarm_coordinator.py` (NEW)
- **Task:** Create `SwarmCoordinator` that manages multi-wave swarm execution. Add `plan_waves(tasks, file_locks)` that partitions tasks into conflict-free waves. Add `execute_wave(wave)` running all agents concurrently. Add `validate_wave_results(wave)` checking all agents succeeded. Add `abort_wave(wave)` cancelling remaining agents.
- **Validation:** `python3 -c "from immigration.swarm_coordinator import SwarmCoordinator"`

### Agent 6.7: Factory Lifecycle Full Integration
- **Model:** Sonnet
- **File Locks:** `factory/integration.py` (NEW)
- **Task:** Create integration test module that exercises the full lifecycle: spawn → execute → complete → feedback → trust → memory → shift handoff. Use mocks for actual LLM calls. Verify all 7 subsystems fire. Add `run_integration_check()` returning pass/fail per subsystem.
- **Validation:** `python3 -c "from factory.integration import run_integration_check"`

### Agent 6.8: Full Integration Tests
- **Model:** Sonnet
- **File Locks:** `testtrack/functional_tests/test_integration_wave6.py`
- **Task:** Integration tests: Grid event catalog validation (2), City dashboard (2), Budget policy (2), Swarm coordinator wave planning (3), Factory lifecycle integration (3), Cross-building health (2). Total: 14 tests.
- **Validation:** `python3 -m pytest testtrack/functional_tests/test_integration_wave6.py -v`

---

## Opus Overseer Responsibilities

Each Opus overseer runs **between waves** (not during) and performs:

### Pre-Wave (Planning)
1. Read previous wave's test results
2. Verify all file locks for current wave are conflict-free
3. Check Governor budget remaining
4. Adjust wave scope if budget tight (defer low-priority agents)
5. Publish wave plan to Grid: `overseer.wave.planned`

### Post-Wave (Validation)
1. Run all validation commands for the wave
2. Run `python3 -m pytest testtrack/functional_tests/ -v` (full suite)
3. Check for regressions (compare against previous wave baseline)
4. If failures: create repair tickets, defer to next wave
5. Publish wave results to Grid: `overseer.wave.completed`
6. Update progress report

### Cross-Annex Coordination (Wave 6 only)
1. All 5 overseers exchange building health summaries
2. Identify cross-building integration gaps
3. Prioritize remaining work
4. Generate final city health report

---

## File Lock Matrix

This matrix ensures NO TWO AGENTS in the same wave touch the same file.

### Wave 0 Locks
| Agent | Locked Files |
|-------|-------------|
| 0.1 | `core/security.py` |
| 0.2 | `core/schemas.py` |
| 0.3 | `testtrack/functional_tests/conftest.py` |

### Wave 1 Locks
| Agent | Locked Files |
|-------|-------------|
| 1.1 | `controltower/governor/governor.py` |
| 1.2 | `controltower/trust.py` |
| 1.3 | `controltower/feedback.py` |
| 1.4 | `controltower/planner.py` |
| 1.5 | `controltower/radar.py` |
| 1.6 | `controltower/timekeeper.py` |
| 1.7 | `controltower/notion_sync.py` |
| 1.8 | `testtrack/functional_tests/test_controltower_wave1.py` |

### Wave 2 Locks
| Agent | Locked Files |
|-------|-------------|
| 2.1 | `port/client.py` |
| 2.2 | `port/retry.py` |
| 2.3 | `customs/routing.py` |
| 2.4 | `customs/quality.py` |
| 2.5 | `immigration/charter.py`, `immigration/charter_evolution.py` |
| 2.6 | `immigration/agent_registry.py` |
| 2.7 | `embassy/ollama/adapter.py` |
| 2.8 | `embassy/gemini/adapter.py` |
| 2.9 | `embassy/health.py` |
| 2.10 | `testtrack/functional_tests/test_port_wave2.py` |

### Wave 3 Locks
| Agent | Locked Files |
|-------|-------------|
| 3.1 | `factory/orchestrator.py` |
| 3.2 | `factory/lifecycle.py` |
| 3.3 | `factory/daemon.py` |
| 3.4 | `rnd/discovery.py` |
| 3.5 | `rnd/research.py` |
| 3.6 | `rnd/experiments.py` |
| 3.7 | `testtrack/core.py` |
| 3.8 | `testtrack/regression.py` |
| 3.9 | `repairshop/core.py` |
| 3.10 | `testtrack/functional_tests/test_factory_qa_wave3.py` |

### Wave 4 Locks
| Agent | Locked Files |
|-------|-------------|
| 4.1 | `memory/v2.py` |
| 4.2 | `memory/decay/fsrs.py` |
| 4.3 | `memory/retrieval/hybrid.py` |
| 4.4 | `memory/core/prospective.py` |
| 4.5 | `museum/guide.py` |
| 4.6 | `museum/curator.py` |
| 4.7 | `locksmith/rotation.py` (or `.rs`) |
| 4.8 | `locksmith/audit.py` |
| 4.9 | `testtrack/functional_tests/test_commons_wave4.py` |

### Wave 5 Locks
| Agent | Locked Files |
|-------|-------------|
| 5.1 | `postal/slack_bots.py` |
| 5.2 | `postal/escalation.py` |
| 5.3 | `postal/approval_watcher.py` |
| 5.4 | `infrastructure/dispatch.py` |
| 5.5 | `infrastructure/briefing.py` |
| 5.6 | `infrastructure/shift_change.py` |
| 5.7 | `streetsweeper/sweeper.py` or `streetsweeper/checks/deep.py` |
| 5.8 | `streetsweeper/remediation.py` |
| 5.9 | `testtrack/functional_tests/test_commons_wave5.py` |

### Wave 6 Locks
| Agent | Locked Files |
|-------|-------------|
| 6.1 | `immigration/swarm_profiles/building_self_audit.json` |
| 6.2 | `immigration/swarm_profiles/integration_test.json` |
| 6.3 | `controltower/grid_catalog.py` |
| 6.4 | `controltower/dashboard.py` |
| 6.5 | `controltower/governor/budget_policy.py` |
| 6.6 | `immigration/swarm_coordinator.py` |
| 6.7 | `factory/integration.py` |
| 6.8 | `testtrack/functional_tests/test_integration_wave6.py` |

---

## Budget Estimate

| Wave | Agents | Model | Est. Tokens (in/out per agent) | Est. Cost |
|------|--------|-------|-------------------------------|-----------|
| 0 | 3 Sonnet | Sonnet | 3K/2K | $0.45 |
| 0-6 | 5 Opus overseers (7 runs each) | Opus | 5K/3K | $12.25 |
| 1 | 8 Sonnet | Sonnet | 4K/3K | $1.44 |
| 2 | 10 Sonnet | Sonnet | 4K/3K | $1.80 |
| 3 | 10 Sonnet | Sonnet | 4K/3K | $1.80 |
| 4 | 9 Sonnet | Sonnet | 4K/3K | $1.62 |
| 5 | 9 Sonnet | Sonnet | 4K/3K | $1.62 |
| 6 | 8 Sonnet | Sonnet | 4K/3K | $1.44 |
| **Total** | **57 Sonnet + 35 Opus runs** | | | **~$22.42** |

**Note:** These are API-route estimates. Using `claude-native` (CLI subprocess) mode, token costs are covered by subscription. If running via Claude Code CLI, cost is effectively $0 beyond subscription.

---

## Execution Runbook

### How to Execute Each Wave

```bash
# 1. Opus Overseer pre-wave check
python3 -m immigration.swarm_coordinator plan \
  --spec thoughts/shared/plans/2026-02-10-self-improvement-swarm-spec.md \
  --wave 1

# 2. Run wave agents (all concurrent within wave)
python3 -m immigration.swarm_engine run self_improve_wave1 \
  --lifecycle --timeout 300

# 3. Validate
python3 -m pytest testtrack/functional_tests/ -v

# 4. Opus Overseer post-wave synthesis
python3 -m immigration.swarm_coordinator validate --wave 1

# 5. Advance to next wave
python3 -m immigration.swarm_coordinator advance --wave 2
```

### Manual Execution (via Claude Code Task tool)

For each wave, launch agents in parallel using the Task tool:
- Each agent gets a dedicated `subagent_type: "general-purpose"`
- Each agent prompt includes: wave number, task description, file locks, validation command
- Agent model set per the spec (mostly `sonnet`)
- After all agents complete, run tests, then proceed to next wave

### Recovery Protocol

If an agent fails:
1. Check output for partial work
2. Run `git diff` to see what was written
3. If partial work is viable: fix errors, commit, continue
4. If partial work is broken: `git checkout -- <locked_files>`, re-run agent
5. If budget exhausted: defer to next wave, reduce scope

---

## Success Criteria

After all 6 waves complete:

1. **All tests pass:** `python3 -m pytest testtrack/functional_tests/ -v` shows 0 failures
2. **Coverage:** Every building has at least 4 functional tests
3. **No regressions:** Existing 34 tests still pass
4. **Integration verified:** Full lifecycle (spawn→execute→complete→feedback→trust→memory) works end-to-end
5. **Documentation complete:** All new functions have docstrings
6. **File locks respected:** `git log --oneline` shows no file touched by two agents in same wave
7. **Budget within cap:** Total spend < $25 (or $0 if CLI mode)

---

## Appendix: Agent-to-Building Mapping

| Building | Wave 1 | Wave 2 | Wave 3 | Wave 4 | Wave 5 | Wave 6 |
|----------|--------|--------|--------|--------|--------|--------|
| Control Tower | 1.1-1.7 | - | - | - | - | 6.3, 6.4, 6.5 |
| Port | - | 2.1, 2.2 | - | - | - | - |
| Customs | - | 2.3, 2.4 | - | - | - | - |
| Immigration | - | 2.5, 2.6 | - | - | - | 6.1, 6.2, 6.6 |
| Embassy | - | 2.7, 2.8, 2.9 | - | - | - | - |
| Factory | - | - | 3.1-3.3 | - | - | 6.7 |
| R&D | - | - | 3.4-3.6 | - | - | - |
| Test Track | - | - | 3.7, 3.8 | - | - | - |
| Repair Shop | - | - | 3.9 | - | - | - |
| Memory | - | - | - | 4.1-4.4 | - | - |
| Museum | - | - | - | 4.5, 4.6 | - | - |
| Locksmith | - | - | - | 4.7, 4.8 | - | - |
| Postal | - | - | - | - | 5.1-5.3 | - |
| Infrastructure | - | - | - | - | 5.4-5.6 | - |
| Street Sweeper | - | - | - | - | 5.7, 5.8 | - |
| Core | 0.1, 0.2 | - | - | - | - | - |

---

**Total Agents:** 57 Sonnet workers + 5 Opus overseers (35 runs)
**Total Waves:** 7 (Wave 0 + Waves 1-6)
**Total Tasks:** 59 discrete implementation tasks
**Total Tests:** ~87 new tests across 6 test files
**Estimated Duration:** 3-4 hours wall clock (waves are sequential, agents within waves are parallel)
