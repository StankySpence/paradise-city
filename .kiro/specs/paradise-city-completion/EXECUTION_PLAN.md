# Paradise City Completion - Detailed Execution Plan

**Date:** 2026-01-23  
**Inputs:** [COMPONENT_AUDIT.md](./COMPONENT_AUDIT.md), [MULTI_AGENT_IMPLEMENTATION_PROMPT.md](./MULTI_AGENT_IMPLEMENTATION_PROMPT.md), [EXECUTION_CHECKLIST.md](./EXECUTION_CHECKLIST.md)  
**Target:** Complete Phases 2–4 + Final Verification.

---

## 1. Prerequisites and Blockers

### 1.1 Must Fix First

| # | Blocker | Action | Owner |
|---|---------|--------|-------|
| P1 | **modes.json invalid JSON** | Fix truncation (close `]`, `}`), validate parse | Academy |
| P2 | **Test collection errors** | Fix imports / env in `test_execution_plans`, `test_monitoring`, `test_repairshop` | Infra / RepairShop |

### 1.2 Recommended Before Phase 2

- Resolve Port **config schema mismatch** (router vs `providers.json`) so routing uses config correctly.
- Confirm **preamble template** for 24–80: use MULTI_AGENT template (Mode ID, Cluster, Tier, etc.) or keep current minimal style.

---

## 2. Wave Overview

| Wave | Focus | Parallel streams | Est. duration |
|------|-------|------------------|----------------|
| **0** | Prerequisites | 1 | 0.5–1 h |
| **1** | Academy + Port | 2 | 3–5 h |
| **2** | Museum + Library + Locksmith 2–3 | 3 | 5–7 h |
| **3** | Locksmith 4–6 + Docs + Standards | 3 | 5–7 h |
| **4** | Final verification | 1 | 1–2 h |

**Total (sequential):** ~20–25 h. **With parallelization:** ~10–14 h.

---

## 3. Wave 0: Prerequisites (0.5–1 h)

**Goal:** Unblock Academy and tests.

### 3.1 Fix modes.json (Academy)

| Step | Task | Detail |
|------|------|--------|
| 0.1.1 | Repair JSON | Remove errant trailing `,` after last mode; ensure `]` and `}` close correctly. |
| 0.1.2 | Validate | `python -c "import json; json.load(open('academy/catalog/modes.json'))"` |
| 0.1.3 | Add modes 21–80 | Per spec clusters (STRATEGIC, TACTICAL, COLLABORATIVE, REFLECTIVE, DIAGNOSTIC, SYNTHESIS). Reuse existing structure: `id`, `name`, `cluster`, `tier`, `description`, `preamble`, `keywords`. |
| 0.1.4 | Re-validate | Same as 0.1.2; assert `len(modes) == 80`. |

**Output:** Valid `modes.json` with 80 modes.

### 3.2 Fix Test Collection Errors

| Step | Task | Detail |
|------|------|--------|
| 0.2.1 | Inspect failures | Run `pytest controltower/tests/test_execution_plans.py controltower/tests/test_monitoring.py repairshop/tests/test_repairshop.py --collect-only` and fix import/config errors. |
| 0.2.2 | Re-run | Ensure collection succeeds and tests run (even if some skip). |

**Output:** No collection errors; all target suites collect and run.

### 3.3 (Optional) Port Config Alignment

| Step | Task | Detail |
|------|------|--------|
| 0.3.1 | Map schema | Add thin adapter in router or adjust `providers.json` so router reads `routing.strategy` → `routing_strategy`, `sensitivity_routing` → `sensitivity_rules`, `routing.fallback_chain` or equivalent → `fallback_chain`. |
| 0.3.2 | Model fields | Use `cost_per_1k` / `context_length` in router; map from `cost_per_1k_tokens` / `max_context` when reading config if needed. |

**Output:** Router uses `providers.json` for strategy, fallback, and sensitivity.

---

## 4. Wave 1: Academy + Port (3–5 h)

**Goal:** 80-mode catalog + 80 preambles; Port multi-provider + integration tests.

**Parallel:** Stream 1A (Academy), Stream 1B (Port).

---

### 4.1 Stream 1A: Academy (2–3 h)

**Prerequisite:** Wave 0 – modes.json fixed and 80 modes present.

| Step | Task | Detail |
|------|------|--------|
| 1A.1 | Confirm template | Decide template for 24–80 (MULTI_AGENT vs current). Document in `academy/preambles/README.md` or equivalent. |
| 1A.2 | Generate 24–80 | For each mode in `modes.json` 24–80: create `{id:02d}_{name_snake_case}.md` in `academy/preambles/`. |
| 1A.3 | Validate | Script or manual spot-check: all 80 preambles exist; IDs and names match `modes.json`. |
| 1A.4 | Update tasks | Mark Academy-related tasks complete in `tasks.md` (e.g. 2.1–2.27 or per current numbering). |

**Output:** 80 preambles; tasks.md updated.

---

### 4.2 Stream 1B: Port (2–3 h)

**Prerequisite:** Wave 0.3 optional but recommended.

| Step | Task | Detail |
|------|------|--------|
| 1B.1 | Config alignment | If not done in Wave 0, align router config schema with `providers.json`. |
| 1B.2 | Provider loading | Ensure router loads all enabled providers from config; no regressions. |
| 1B.3 | Integration tests | Add `port/tests/test_router_integration.py`: route with mock/config, execute with fallback, sensitivity rules, cost-aware selection. |
| 1B.4 | Update tasks | Mark Port-related tasks complete in `tasks.md` (e.g. 2.28–2.49). |

**Output:** Router validated; `test_router_integration` in place; tasks.md updated.

---

## 5. Wave 2: Museum + Library + Locksmith 2–3 (5–7 h)

**Goal:** Cartographers + Museum tests; Library MCP/LLM research; Locksmith intelligence + HUD.

**Parallel:** Stream 2A (Museum), Stream 2B (Library), Stream 2C (Locksmith).

---

### 5.1 Stream 2A: Museum (2–3 h)

| Step | Task | Detail |
|------|------|--------|
| 2A.1 | Create `museum/cartographers/` | Add `__init__.py`; optionally export cartographer classes. |
| 2A.2 | Implement 7 cartographers | Postal, TestTrack, RepairShop, Library, Lab, Academy, Port. Each subclasses `CartographerBase`, implements `scan()` → `BuildingStructure`, `map()` → markdown/ASCII. Reuse `scan_python_files`, `scan_modules`, `find_imports` as needed. |
| 2A.3 | Optional `diagram()` | Override `diagram(type)` only where a building needs custom diagrams. |
| 2A.4 | Postal in `send_to_museum` | Replace local-file-only with Postal integration (or add alongside) per cartographer_base TODO. |
| 2A.5 | Tests | Add `museum/tests/test_cartographer.py`: cartographer scan/map, Guide usage if applicable. |
| 2A.6 | Update tasks | Mark Museum tasks complete in `tasks.md` (e.g. 3.1–3.34). |

**Output:** `museum/cartographers/` with 7 cartographers; Museum tests; tasks updated.

---

### 5.2 Stream 2B: Library (2–3 h)

| Step | Task | Detail |
|------|------|--------|
| 2B.1 | `_has_mcp_tools()` | Detect MCP research tools (e.g. Perplexity, Nia, Firecrawl). Return bool. |
| 2B.2 | `_research_via_mcp()` | Call MCP tools for a topic/depth; return normalized notes structure. |
| 2B.3 | `_add_research_note()` | Internal helper to append MCP-derived notes to a project (or clarify vs `add_note()` and use accordingly). |
| 2B.4 | `_has_llm_access()` | Check Port or LLM availability. |
| 2B.5 | `_llm_synthesize()` | Use Port to synthesize project notes; fall back to existing `_generate_synthesis()` when no LLM. |
| 2B.6 | Wire into `research()` | If `_has_mcp_tools()`, use `_research_via_mcp()`; else keep current behavior. |
| 2B.7 | Wire into `synthesize()` | If `_has_llm_access()`, use `_llm_synthesize()`; else `_generate_synthesis()`. |
| 2B.8 | Tests | Add `library/tests/test_research.py`: MCP/LLM mocks, fallback behavior. |
| 2B.9 | Update tasks | Mark Library tasks complete (e.g. 3.35–3.42). |

**Output:** Library research + synthesis integrated with MCP/LLM; tests; tasks updated.

---

### 5.3 Stream 2C: Locksmith Phases 2–3 (3–4 h, Rust)

| Step | Task | Detail |
|------|------|--------|
| 2C.1 | `locksmith/src/intelligence/` | Add `mod.rs`; submodules: `usage_tracker`, `anomaly_detector`, `health_checker`, `rotation_advisor`. |
| 2C.2 | UsageTracker | Record credential usage; simple in-memory or persisted store. |
| 2C.3 | AnomalyDetector | Scan for anomalies (e.g. unusual access patterns); return `Vec<Anomaly>`. |
| 2C.4 | HealthChecker | Check vault/engine health; return `HealthReport`. |
| 2C.5 | RotationAdvisor | Analyze usage/age; return `Vec<Recommendation>`. |
| 2C.6 | `locksmith/src/hud/` | Add `mod.rs`; `status_bar`, `quick_actions`, `notifications`. |
| 2C.7 | StatusBar | Render current status (e.g. vault locked/unlocked, provider health). |
| 2C.8 | QuickActions | Register default actions (e.g. lock, unlock, status). |
| 2C.9 | Notifications | Expiring credentials, anomalies, etc. |
| 2C.10 | Unit tests | `#[cfg(test)]` in each module; `cargo test`. |
| 2C.11 | Update tasks | Mark Locksmith 2–3 complete (e.g. 3.43–3.53). |

**Output:** `intelligence/` and `hud/` implemented and tested; tasks updated.

---

## 6. Wave 3: Locksmith 4–6 + Docs + Standards (5–7 h)

**Goal:** Locksmith approval/sync/integration; PROTOCOL + INTEGRATION_GUIDE; standards + learning loop.

**Parallel:** Stream 3A (Locksmith 4–6), Stream 3B (Documentation), Stream 3C (Standards).

---

### 6.1 Stream 3A: Locksmith Phases 4–6 (4–5 h, Rust)

| Step | Task | Detail |
|------|------|--------|
| 3A.1 | `locksmith/src/approval/` | `mod.rs`; `security_tier` (Bronze/Silver/Gold/Platinum), `approval_flow`. |
| 3A.2 | ApprovalFlow | Require biometric, 2FA, or hardware key per tier. |
| 3A.3 | `locksmith/src/sync/` | `mod.rs`; `sync_engine`, `encryption` (E2E), `conflict_resolver`, `device_trust`. |
| 3A.4 | `locksmith/src/integration/` | `mod.rs`; `ecosystem` (e.g. Control Tower, Kitchen, Port, Library). |
| 3A.5 | Hooks | `authenticate_agent()`, `audit_access()` or equivalent for ecosystem. |
| 3A.6 | Unit tests | Per-module tests; `cargo test`. |
| 3A.7 | Update tasks | Mark 4.9–4.25 complete. |

**Output:** Approval, sync, integration modules; tests; tasks updated.

---

### 6.2 Stream 3B: Documentation (2–3 h)

| Step | Task | Detail |
|------|------|--------|
| 3B.1 | PROTOCOL updates | Set **Status: Active** and **Last Updated: 2026-01-23** for: postal, testtrack, academy, lab, library, museum, port, repairshop, infrastructure, locksmith. |
| 3B.2 | Sections | Add/refresh **Capabilities**, **Integration Points**, **Known Issues**, **Future Enhancements** per building. |
| 3B.3 | `INTEGRATION_GUIDE.md` | Create at repo root: how buildings interact, data flows, key commands. |
| 3B.4 | Root `README.md` | Update overview, commands, and link to INTEGRATION_GUIDE. |
| 3B.5 | `CLAUDE.md` | Update building list, data paths, and commands. |
| 3B.6 | Update tasks | Mark 4.26–4.39 complete. |

**Output:** All PROTOCOLs Active; INTEGRATION_GUIDE; README and CLAUDE.md updated.

---

### 6.3 Stream 3C: Standards + Learning (2–3 h)

| Step | Task | Detail |
|------|------|--------|
| 3C.1 | `infrastructure/standards/` | Create directory. |
| 3C.2 | `code.md` | Code style, patterns, type hints, testing. |
| 3C.3 | `docs.md` | Documentation expectations (PROTOCOL, README, docstrings). |
| 3C.4 | `comms.md` | Inter-building communication, Postal usage, handoffs. |
| 3C.5 | `infrastructure/learning.py` | `LearningLoop` class; `Outcome` dataclass; `record_outcome()`, `identify_patterns()`, `generate_recommendations()`. Persist to SQLite or similar. |
| 3C.6 | Tests | `infrastructure/tests/test_learning.py`. |
| 3C.7 | Update tasks | Mark 4.40–4.45 complete. |

**Output:** Standards docs; LearningLoop + tests; tasks updated.

---

## 7. Wave 4: Final Verification (1–2 h)

**Goal:** All tests pass; no critical placeholders or TODOs; coverage and docs checked.

| Step | Task | Detail |
|------|------|--------|
| 4.1 | Python tests | `pytest -v --tb=short`; fix any remaining failures. |
| 4.2 | Rust tests | `cd locksmith && cargo test`. |
| 4.3 | NotImplementedError | `grep -r "NotImplementedError" --include="*.py" .`; confirm only intentional (e.g. base defaults). |
| 4.4 | TODO/FIXME | `grep -r "TODO\|FIXME" --include="*.py" --include="*.rs" .`; triage; resolve or document critical ones. |
| 4.5 | Coverage | `pytest --cov=... --cov-report=term-missing`; aim >80% for critical paths. |
| 4.6 | Tasks | Mark 4.46–4.49 and 5.1–5.8 complete; set spec status to COMPLETE. |

**Output:** Green test suite; clean placeholder/TODO audit; coverage reported; spec complete.

---

## 8. Dependencies and Ordering

```
Wave 0 (P1, P2, optionally P3)
    │
    ├─► Wave 1A (Academy) ──── requires modes.json fixed
    │
    └─► Wave 1B (Port) ─────── benefits from config alignment (Wave 0.3)
                │
                ▼
Wave 2A (Museum)     Wave 2B (Library)     Wave 2C (Locksmith 2–3)
    │                     │                        │
    └─────────────────────┴────────────────────────┘
                │
                ▼
Wave 3A (Locksmith 4–6)   Wave 3B (Docs)   Wave 3C (Standards)
    │                           │                  │
    └───────────────────────────┴──────────────────┘
                │
                ▼
            Wave 4 (Verification)
```

- **Wave 0** must complete before Wave 1.
- **Wave 1** streams 1A and 1B can run in parallel.
- **Wave 2** streams 2A, 2B, 2C can run in parallel.
- **Wave 3** streams 3A, 3B, 3C can run in parallel.
- **Wave 4** runs after all Wave 3 work is done.

---

## 9. Success Criteria (Checklist)

- [ ] **modes.json** valid JSON, 80 modes.
- [ ] **80 preambles** in `academy/preambles/`, 01–80.
- [ ] **Port** router uses config; integration tests pass.
- [ ] **Museum** cartographers implemented; `send_to_museum` optionally via Postal; tests pass.
- [ ] **Library** MCP/LLM research and synthesis; tests pass.
- [ ] **Locksmith** phases 2–6 implemented; `cargo test` passes.
- [ ] **Standards** `code`, `docs`, `comms`; **LearningLoop** + tests.
- [ ] **PROTOCOL** all target buildings **Active**; **INTEGRATION_GUIDE**, **README**, **CLAUDE** updated.
- [ ] **Tests** all passing; no collection errors.
- [ ] **NotImplementedError** only where by design; **TODO/FIXME** triaged.
- [ ] **Coverage** >80% for critical paths (or documented otherwise).
- [ ] **tasks.md** and spec status **COMPLETE**.

---

## 10. References

- [COMPONENT_AUDIT.md](./COMPONENT_AUDIT.md) – current-state audit.
- [MULTI_AGENT_IMPLEMENTATION_PROMPT.md](./MULTI_AGENT_IMPLEMENTATION_PROMPT.md) – sprint breakdown and templates.
- [EXECUTION_CHECKLIST.md](./EXECUTION_CHECKLIST.md) – wave checklists and quick commands.
- [tasks.md](./tasks.md) – swarm task list and completion tracking.
- [design.md](./design.md) – architecture and target state.

---

**Document status:** Ready for execution.  
**Last updated:** 2026-01-23
