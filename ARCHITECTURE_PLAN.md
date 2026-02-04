# Paradise City v3 Architecture Plan

**Status:** PLANNING ONLY - DO NOT IMPLEMENT
**Date:** 2026-01-24

---

## Design Principles

1. **Generation ≠ Iteration** - Building things vs refining things are separate concerns
2. **Inline Cost Tracking** - Every token-burning operation must record cost synchronously (no drift)
3. **Research → Development** - R&D must stay unified to prevent context loss
4. **Conflict Prevention** - No parallel work on same topics (wasted budget)
5. **Simplify by Grouping** - 4 annexes containing related buildings

---

## The 4 Annexes

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           PARADISE CITY v3                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐             │
│  │  COMMAND ANNEX  │  │  FACTORY ANNEX  │  │   QA ANNEX      │             │
│  │  (Strategy)     │  │  (Generation)   │  │   (Iteration)   │             │
│  ├─────────────────┤  ├─────────────────┤  ├─────────────────┤             │
│  │ Control Tower   │  │ Factory         │  │ Test Track      │             │
│  │   └─ Grid       │  │   ├─ Assembly   │  │   └─ Validators │             │
│  │   └─ Governor   │  │   ├─ Foundry    │  │ Repair Shop     │             │
│  │   └─ Board      │  │   └─ Studio     │  │   └─ Debuggers  │             │
│  │ Academy         │  │ R&D             │  │                 │             │
│  │   └─ Modes      │  │   ├─ Library    │  │                 │             │
│  │   └─ Routing    │  │   └─ Lab        │  │                 │             │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘             │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────┐           │
│  │                    COMMONS ANNEX (Shared Services)          │           │
│  ├─────────────────────────────────────────────────────────────┤           │
│  │ Memory (Cognee)  │  Museum (Docs)  │  Locksmith (Secrets)   │           │
│  │ Postal (Output)  │  Infrastructure (Dispatch)               │           │
│  └─────────────────────────────────────────────────────────────┘           │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Annex Details

### 1. COMMAND ANNEX (Strategy & Direction)
**Purpose:** Where decisions are made, resources allocated, work routed

| Building | Role | Contains |
|----------|------|----------|
| **Control Tower** | Central command | Grid (pub/sub), Governor (budget), Board (complexity) |
| **Academy** | Agent assembly | Modes, Routing, Embassies (from Port) |

**Key insight:** Governor and Board live inside Control Tower, not standalone. They're functions of command, not separate buildings.

### 2. FACTORY ANNEX (Generation)
**Purpose:** Where things get built - code, content, artifacts

| Building | Role | Contains |
|----------|------|----------|
| **Factory** | Task execution | Assembly (orchestrator), Foundry (specialized workshops), Studio (creative) |
| **R&D** | Research + Development | Library (research), Lab (experiments → code) |

**Workshops inside Factory:**
- **Assembly Line** - Standard task execution (was Factory)
- **Foundry** - Heavy lifting, complex builds
- **Studio** - Creative work, design (absorbs Art Studio)

**R&D unification:** Library findings flow directly to Lab. No handoff, no context loss.

### 3. QA ANNEX (Iteration & Refinement)
**Purpose:** Where things get tested, debugged, improved

| Building | Role | Contains |
|----------|------|----------|
| **Test Track** | Validation | Validators, test runners, coverage |
| **Repair Shop** | Debugging | Debuggers, fix workflows, learning extraction |

**The Loop:**
```
Factory → Test Track → [pass] → Complete
              ↓
           [fail]
              ↓
         Repair Shop → Factory (re-gen)
```

Test Track and Repair Shop stay separate but work as a pair. Iteration is their shared purpose.

### 4. COMMONS ANNEX (Shared Services)
**Purpose:** Cross-cutting infrastructure all annexes need

| Building | Role |
|----------|------|
| **Memory** | Cross-session knowledge (Cognee) |
| **Museum** | Documentation, maps, artifacts |
| **Locksmith** | Credentials, secrets |
| **Postal** | Human-facing output (reports, approvals, notifications) |
| **Infrastructure** | Dispatch board, briefings, outcomes |
| **Jail** | Container isolation for untrusted workloads (OpenClaw Mayor) |

---

## Communication Architecture

### Grid (Inside Control Tower)
- **Type:** Fast pub/sub
- **Purpose:** Machine-to-machine, internal routing
- **Channels:** Topics per annex, priority queues
- **Speed:** Synchronous where possible

### Postal (Commons)
- **Type:** Async message delivery
- **Purpose:** Human-in-the-loop, reports, approvals
- **Format:** Structured notifications, not raw data
- **Destination:** User, logs, external systems

```
┌──────────────────────────────────────────────────────┐
│                      GRID                            │
│  ┌──────┐    ┌──────┐    ┌──────┐    ┌──────┐       │
│  │Cmd   │←──→│Factory│←──→│ QA   │←──→│Commons│      │
│  │Annex │    │Annex │    │Annex │    │Annex │       │
│  └──────┘    └──────┘    └──────┘    └──────┘       │
│       ↑                                              │
│       └─── Control Tower manages routing ───────────│
└──────────────────────────────────────────────────────┘
                          │
                          ↓
┌──────────────────────────────────────────────────────┐
│                     POSTAL                           │
│  Async → Human-facing → Reports → Approvals          │
└──────────────────────────────────────────────────────┘
```

---

## Data Flow (The "Sewer System")

### Inbound Pipeline
```
External → Control Tower (classify, route) → Appropriate Annex
```

### Internal Pipeline
```
Command → Factory (generate) → QA (validate) → [iterate or complete]
```

### Outbound Pipeline
```
Any Annex → Postal → Human/External
```

### Cleanup/Learning
```
Completed Tasks → Memory (learnings)
Failed Tasks → Repair Shop (extract lessons) → Memory
```

---

## Migration Path

### CRITICAL ERRORS (Fix First)

These are blocking issues that prevent the system from working correctly:

| Error | Impact | Fix |
|-------|--------|-----|
| **Governor is orphaned** | No budget enforcement | Wire all buildings to Governor |
| **Duplicate cost trackers** | Inconsistent data | Consolidate to Governor |
| **No conflict detection** | Wasted budget on parallel work | Create Registry |
| **Factory name** | Confusion, outdated references | Rename to Factory |

### Phase 0: Wire Governor (CRITICAL)

**Goal:** Every token-burning building calls Governor before/after work.

**Step 0.1: Move Governor into Control Tower**
```bash
mv governor/ controltower/governor/
# Update imports in controltower/__init__.py
```

**Step 0.2: Create Registry**
```python
# controltower/registry.py
class WorkRegistry:
    def register_work(building, work_id, topics): ...
    def check_conflicts(topics) -> list[ActiveWork]: ...
    def complete_work(work_id): ...
    def get_active_by_building(building) -> list[ActiveWork]: ...
```

**Step 0.3: Wire Factory/Factory (highest priority)**
```python
# factory/orchestrator.py
from controltower import governor, registry

def execute_ticket(ticket):
    # BEFORE
    conflicts = registry.check_conflicts(ticket.topics)
    if conflicts:
        return defer_or_block(conflicts)

    approved, msg = governor.request_spawn("factory", ticket.estimated_cost, "worker")
    if not approved:
        return handle_budget_denial(msg)

    registry.register_work("factory", ticket.id, ticket.topics)

    # WORK
    result = do_work(ticket)

    # AFTER
    governor.record_spend("factory", result.actual_cost)
    registry.complete_work(ticket.id)
```

**Step 0.4: Wire remaining buildings (in order of token burn)**
1. Library - research burns significant tokens
2. Repair Shop - debugging can be expensive
3. Lab - discovery/analysis
4. Test Track - test agents
5. Memory - embeddings (usually free via Ollama, but track anyway)

**Step 0.5: Delete duplicate trackers**
```bash
rm academy/cost_tracker.py
rm port/cost_tracker.py
```

**Step 0.6: Add budget request capability**
```python
# controltower/governor/governor.py
def request_budget_increase(
    building: str,
    amount: float,
    justification: str,
    priority: str,
    can_defer: bool,
    fallback: str
) -> BudgetRequestResult: ...
```

**Validation:**
- [ ] Governor.status() shows accurate spend across all buildings
- [ ] Registry shows all active work
- [ ] No token-burning operation happens without Governor approval
- [ ] Street Sweeper can detect buildings that bypass Governor

### Phase 1: Factory → Factory Rename (94 files affected)

**Impact Assessment:**
- 94 files reference "factory"
- Core imports: `from factory import`, `factory.`
- String literals: `"factory"`, `'factory'`
- Postal routes: `factory` as source/destination
- Config files: `buildings.json`, `routing_rules.json`

**Step 1.1: Create factory/ directory structure**
```
factory/
├── __init__.py          # Re-export from factory for backwards compat
├── orchestrator.py      # Was factory/orchestrator.py
├── daemon.py            # Was factory/daemon.py
├── workshops/
│   ├── assembly.py      # Standard task execution
│   ├── foundry.py       # Heavy/complex builds
│   └── studio.py        # Creative work (absorbs artstudio/)
├── passes.py
├── heat.py
├── trust.py
├── escalation.py
└── PROTOCOL.md
```

**Step 1.2: Update imports (in order)**
1. `core.py` - facade
2. `controltower/` - coordinator, router, planner
3. `postal/routes.py` - route definitions
4. `infrastructure/` - dispatch, briefing
5. `lab/`, `library/`, `repairshop/`, `testtrack/`
6. `memory/`, `museum/`
7. Test files
8. Config files (JSON)

**Step 1.3: Backwards compatibility shim**
```python
# factory/__init__.py (TEMPORARY - remove in Phase 4)
import warnings
warnings.warn("factory is deprecated, use factory", DeprecationWarning)
from factory import *
```

**Step 1.4: Update Postal routes**
```python
# postal/routes.py
VALID_ROUTES = {
    "factory": ["testtrack", "repairshop", "library", "lab", "controltower"],
    # ... keep "factory" as alias during transition
}
```

**Step 1.5: Validation**
- [ ] All tests pass with new imports
- [ ] Street Sweeper can verify no "factory" references remain (after transition)
- [ ] Postal routes work with "factory"

### Phase 1b: Other Structural Changes
- [ ] Library + Lab → R&D (merge into single building)
- [ ] Art Studio → Factory/Studio workshop

### Phase 2: Communication
- [ ] Postal for human-only output (already there, verify)
- [ ] Direct imports for cost-critical paths (Governor, Registry)

### Phase 3: Street Sweeper
- [ ] Create `streetsweeper/` building in Commons
- [ ] Implement Quick sweep (health checks)
- [ ] Implement Standard sweep (state validation)
- [ ] Implement Deep sweep (integration tests)
- [ ] Add sweep scheduling daemon
- [ ] Wire escalation to Postal

### Phase 4: Cleanup
- [ ] Remove Port (absorbed into Academy)
- [ ] Update all PROTOCOL.md files
- [ ] Update CLAUDE.md
- [ ] Test integration flows
- [ ] Verify Street Sweeper catches orphaned work

---

## Cost Tracking Architecture (CRITICAL)

### The Problem

Governor exists but **no building calls it**. Two separate cost trackers exist (`academy/cost_tracker.py`, `port/cost_tracker.py`) that don't integrate with Governor. This means:
- No pre-work budget gates
- Costs recorded after-the-fact (if at all)
- No conflict detection (parallel work wastes budget)
- Budget math drifts from reality

### Building Audit

| Building | Burns Tokens? | Has Cost Tracking? | Calls Governor? | Status |
|----------|--------------|-------------------|-----------------|--------|
| Factory/Factory | Yes | No | No | **CRITICAL** |
| Library | Yes | No | No | **CRITICAL** |
| Lab | Yes | No | No | **CRITICAL** |
| Repair Shop | Yes | No | No | **CRITICAL** |
| Test Track | Yes | No | No | **HIGH** |
| Memory | Yes (embeddings) | No | No | **MEDIUM** |
| Academy | Yes | Has tracker | No Governor | Needs integration |
| Port | Yes | Has tracker | No Governor | Needs integration |
| Infrastructure | Maybe | No | No | **LOW** |
| Art Studio | Maybe | No | No | **LOW** |
| Museum | No | N/A | N/A | Passive |
| Postal | No | N/A | N/A | Passive |
| Locksmith | No | N/A | N/A | Passive |

### Required Pattern

Every token-burning building must follow this pattern:

```python
from controltower import governor, registry

# BEFORE any model call
conflicts = registry.check_conflicts(["auth", "security"])  # topic tags
if conflicts:
    return "BLOCKED: Repair Shop already working on auth"

approved, msg = governor.request_spawn(
    building="library",
    estimated_cost=0.50,
    agent_type="researcher"
)
if not approved:
    return msg  # Stop before burning tokens

registry.register_work(building="library", work_id=work_id, topics=["auth", "security"])

# DO THE WORK (model calls happen here)
result = do_research(...)

# AFTER work completes
governor.record_spend(building="library", amount=actual_cost)
registry.complete_work(work_id)
```

### Control Tower Integration

Governor and Registry become **synchronous services** inside Control Tower:

```
┌─────────────────────────────────────────────────────────────────┐
│                       CONTROL TOWER                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │  Governor   │  │  Registry   │  │   Board     │              │
│  │  - budget   │  │  - active   │  │ - complexity│              │
│  │  - gates    │  │  - topics   │  │ - routing   │              │
│  │  - spend    │  │  - conflicts│  │             │              │
│  └──────┬──────┘  └──────┬──────┘  └─────────────┘              │
│         │                │                                       │
│         └────────┬───────┘                                       │
│                  │ SYNCHRONOUS CALLS (not Postal)                │
└──────────────────┼───────────────────────────────────────────────┘
                   │
    ┌──────────────┼──────────────┬──────────────┬──────────────┐
    ↓              ↓              ↓              ↓              ↓
┌────────┐  ┌──────────┐  ┌───────────┐  ┌──────────┐  ┌────────┐
│Factory │  │ Library  │  │RepairShop │  │   Lab    │  │ Memory │
└────────┘  └──────────┘  └───────────┘  └──────────┘  └────────┘
```

### Migration: Consolidate Cost Tracking

1. Delete `academy/cost_tracker.py`
2. Delete `port/cost_tracker.py`
3. Governor becomes single source of truth
4. All buildings import from `controltower.governor`

---

## Governor: Autonomous Budget Management

### Current Problem

Governor returns options to human when budget is low:
```python
options = ["ship", "ollama", "add_budget", "abort"]
# Human must pick - blocks autonomous operation
```

### Proposal: Building Budget Requests

Buildings can request budget increases. Governor auto-approves within rules, escalates when needed.

```python
# Building requests more budget
request = governor.request_budget_increase(
    building="library",
    amount=2.00,
    justification="Research for critical security fix",
    priority="high",  # low, normal, high, critical
    can_defer=False,  # True = can wait for human, False = need decision now
    fallback="ollama"  # What to do if denied
)

if request.approved:
    proceed_with_work()
elif request.use_fallback:
    use_ollama_instead()
elif request.escalated:
    # Queued for human decision via Postal
    wait_or_defer()
```

### Ollama-First Policy

Before any budget decision, check if Ollama can handle it:

```python
OLLAMA_CAPABLE_TASKS = {
    "reasoning": "nemotron-3-nano",
    "quick_query": "llama3.2:3b",
    "code_analysis": "codellama:7b",
    "formatting": "deepseek-r1:1.5b",
}

# If Ollama can do it → use Ollama, skip Governor entirely
if task_type in OLLAMA_CAPABLE_TASKS:
    use_ollama(OLLAMA_CAPABLE_TASKS[task_type])
    return  # No budget hit
```

Cloud is only used when:
- Task type not in Ollama capabilities
- Previous Ollama attempt failed
- User explicitly requests cloud
- Time-critical and local is too slow

### Auto-Approval Rules (Percentage-Based)

Thresholds are **relative to session budget**, not fixed dollar amounts:

| Budget Remaining | Auto-Approve Threshold | Example ($25 budget) |
|------------------|------------------------|----------------------|
| >50% | Any reasonable request | Basically everything |
| 25-50% | <5% of total budget | <$1.25 |
| 10-25% | <2% of total budget | <$0.50 |
| <10% | **Escalate all** | Human decision |

```python
def should_auto_approve(request, budget_state):
    remaining_pct = budget_state.remaining_percent
    request_pct = (request.amount / budget_state.total_budget) * 100

    if remaining_pct > 50:
        return AutoApprovalResult(approved=True)
    if remaining_pct > 25 and request_pct < 5:
        return AutoApprovalResult(approved=True)
    if remaining_pct > 10 and request_pct < 2:
        return AutoApprovalResult(approved=True)
    return AutoApprovalResult(escalated=True)
```

### Anomaly Detection (Still Needed)

| Pattern | Action |
|---------|--------|
| 3+ requests in 1 hour from same building | Escalate (possible loop) |
| Building repeatedly over-quota | Alert + suggest quota adjustment |
| Budget discrepancy > 10% | Alert human |

### Future: Multi-Project Budgets

Not needed now (just cloud vs local), but architecture supports:
```python
budgets = {
    "paradise-city": BudgetState(total=25.00),
    "client-project": BudgetState(total=50.00),
}
governor.request_spawn(..., project="paradise-city")
```

### Street Sweeper Integration

Street Sweeper monitors budget request patterns:

| Pattern Detected | Action |
|-----------------|--------|
| Building repeatedly over-quota | Alert + suggest quota increase |
| Building never uses allocation | Suggest rebalancing |
| Burst of requests (possible loop) | Alert + temporary throttle |
| Budget discrepancy > 10% | Alert human + freeze non-critical |

### Removing Human-in-Loop

With this system, human intervention only needed for:
1. Requests > $5.00
2. Pattern anomalies (possible bugs)
3. Critical budget pressure (<10%)
4. Daily/weekly budget reviews (proactive, not blocking)

**Result:** Autonomous operation 90%+ of the time, human oversight for edge cases.

---

## Street Sweeper: Platform-Wide Maintenance Agent

### Concept

The Street Sweeper is a **maintenance overseer** that runs continuously in the background, verifying system health and auto-fixing issues. Unlike Repair Shop (which fixes specific bugs when called), Street Sweeper proactively patrols the entire platform.

### Responsibilities

1. **Health Monitoring**
   - Verify all buildings are importable and functional
   - Check database integrity (SQLite files, JSON state)
   - Validate configuration files (PROTOCOL.md, settings)
   - Monitor disk usage in data directories

2. **Cost Tracking Verification**
   - Ensure Governor's budget state matches reality
   - Detect orphaned work (registered but never completed)
   - Flag buildings that bypass cost tracking
   - Reconcile Academy/Port trackers with Governor (during migration)

3. **Integration Testing**
   - Run lightweight smoke tests across building boundaries
   - Verify Postal routes are valid
   - Check that Control Tower can reach all buildings
   - Test Registry conflict detection

4. **Auto-Repair**
   - Fix corrupted state files (atomic write recovery)
   - Clear stale locks and zombie processes
   - Reset stuck handoffs in Postal
   - Prune orphaned tickets/passes

5. **Drift Detection**
   - Compare running state vs persisted state
   - Flag when buildings diverge from their PROTOCOL.md
   - Detect missing dependencies between buildings
   - Alert on configuration mismatches

### Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      STREET SWEEPER                              │
│                   (Background Daemon)                            │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │   PATROL     │  │   DIAGNOSE   │  │    REPAIR    │           │
│  │  (schedule)  │  │  (analyze)   │  │    (fix)     │           │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘           │
│         │                 │                 │                    │
│         ↓                 ↓                 ↓                    │
│  ┌─────────────────────────────────────────────────────┐        │
│  │                   SWEEP REPORT                       │        │
│  │  - Issues found                                      │        │
│  │  - Auto-repairs applied                              │        │
│  │  - Escalations needed (human attention)              │        │
│  └─────────────────────────────────────────────────────┘        │
│                          │                                       │
│                          ↓                                       │
│                    ┌───────────┐                                 │
│                    │  Postal   │ → Human notification            │
│                    └───────────┘                                 │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Sweep Schedule

| Sweep Type | Frequency | Scope |
|------------|-----------|-------|
| **Quick** | Every 5 min | Basic health, active work |
| **Standard** | Every hour | Full building check, state validation |
| **Deep** | Daily | Integration tests, drift detection |
| **Forensic** | On-demand | Full system audit after incidents |

### Street Sweeper vs Other Components

| Component | Scope | Trigger | Repairs? |
|-----------|-------|---------|----------|
| **Repair Shop** | Single bug/issue | Called by Factory | Yes (targeted) |
| **Test Track** | Code validation | After builds | No (reports only) |
| **Street Sweeper** | Entire platform | Scheduled + on-demand | Yes (system-level) |
| **Lab** | Improvement discovery | Periodic analysis | No (proposes only) |

### Key Difference from Debug Agent

Debug Agent investigates **a specific problem** when called.
Street Sweeper **proactively finds problems** before they're reported.

Think of it as:
- Debug Agent = Doctor (called when you're sick)
- Street Sweeper = Building inspector (routine checks to prevent problems)

### Escalation Rules

Street Sweeper auto-repairs what it can, escalates what it can't:

| Issue | Auto-Repair? | Escalation |
|-------|-------------|------------|
| Corrupted JSON state | ✅ Restore from backup | None |
| Stale Postal handoff | ✅ Clear after 24h | None |
| Missing building | ❌ | Control Tower |
| Budget discrepancy > 10% | ❌ | Human + Control Tower |
| Test failure | ❌ | Repair Shop |
| PROTOCOL.md violation | ❌ | Human notification |

### Location in Architecture

Street Sweeper lives in **Commons Annex** alongside Infrastructure:

```
┌─────────────────────────────────────────────────────────────┐
│                    COMMONS ANNEX (Shared Services)          │
├─────────────────────────────────────────────────────────────┤
│ Memory (Cognee)       │  Museum (Docs)   │  Locksmith       │
│ Postal (Output)       │  Infrastructure  │  Street Sweeper* │
└─────────────────────────────────────────────────────────────┘
```

Why Commons:
- Cross-cutting concern (touches all buildings)
- Not strategic (Control Tower) or generative (Factory)
- Maintenance is infrastructure

---

## Missing Capabilities (Gap Analysis)

### 1. SELF-SKILL CREATION (Critical Gap)

The city can discover improvements (Lab) but cannot **create new capabilities** from those learnings.

**Current state:**
- Lab discovers improvements → creates Beads (issue tracking)
- Repair Shop fixes bugs → learnings go to Memory
- No mechanism to generate new skills/modes from patterns

**Needed: Forge (inside R&D)**

```
Pattern Detection → Skill Proposal → Validation → Registration
     (Lab)            (Forge)        (QA)        (Academy)
```

**Forge responsibilities:**
1. **Pattern extraction** - Find recurring solutions across sessions
2. **Skill templating** - Generate SKILL.md from patterns
3. **Mode creation** - Create new reasoning modes from successful approaches
4. **Preamble generation** - Generate agent preambles from effective prompts
5. **Swarm profile creation** - Auto-create SWARM_PROFILES from mode combinations that work

**Flow:**
```
Memory (patterns) → Forge (synthesize) → QA (validate) → Academy (register)
                         ↑                    ↓
                    Lab (discoveries)    [if fails, iterate]
```

### 2. CROSS-SESSION PATTERN RECOGNITION

**Current state:**
- Memory stores facts (Cognee)
- No automatic pattern detection
- Manual learning extraction (Factory Protocol DB/DBN)

**Needed: Pattern Recognizer (inside Memory or Forge)**
- Scans completed sessions
- Identifies recurring solutions
- Extracts reusable patterns
- Feeds Forge for skill creation

### 3. FEEDBACK LOOP CLOSURE

**Current state:**
- Tasks complete → outcome logged
- No structured feedback to improve routing decisions

**Needed: Feedback Integrator (inside Control Tower)**
```
Outcome Data → Analyze Success/Failure → Update Routing Rules
                                              ↓
                                    Adjust Complexity Assessment
                                              ↓
                                    Refine Model Selection
```

### 4. AUTONOMOUS IMPROVEMENT PIPELINE

**Full self-improvement loop (missing pieces in bold):**

```
1. Lab: Discover improvement opportunities
2. **Forge: Propose capability (skill/mode/preamble)**
3. Factory: Generate implementation
4. QA: Validate it works
5. **Registry: Add to Academy catalog**
6. Memory: Record the learning
7. **Feedback: Measure if it improved outcomes**
```

### 5. TRUST LADDER INTEGRATION

**Current state:**
- Factory Protocol defines L0-L3 trust
- No automated trust level adjustment
- Manual promotion/demotion

**Needed: Trust Manager (inside Control Tower)**
- Tracks task outcomes by agent type
- Automatically adjusts review requirements
- Escalates on failure patterns
- Relaxes on success streaks

---

## Expanded Architecture with Missing Pieces

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           PARADISE CITY v3                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐             │
│  │  COMMAND ANNEX  │  │  FACTORY ANNEX  │  │   QA ANNEX      │             │
│  │  (Strategy)     │  │  (Generation)   │  │   (Iteration)   │             │
│  ├─────────────────┤  ├─────────────────┤  ├─────────────────┤             │
│  │ Control Tower   │  │ Factory         │  │ Test Track      │             │
│  │   ├─ Governor*  │  │   ├─ Assembly   │  │   └─ Validators │             │
│  │   ├─ Registry*  │  │   ├─ Foundry    │  │ Repair Shop     │             │
│  │   ├─ Board      │  │   └─ Studio     │  │   └─ Debuggers  │             │
│  │   ├─ Feedback*  │  │ R&D             │  │                 │             │
│  │   └─ Trust*     │  │   ├─ Library    │  │                 │             │
│  │ Academy         │  │   ├─ Lab        │  │                 │             │
│  │   ├─ Modes      │  │   └─ Forge*     │  │                 │             │
│  │   └─ Routing    │  │                 │  │                 │             │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘             │
│         ↑                    ↑                    ↑                        │
│         └────────────────────┴────────────────────┘                        │
│                   SYNCHRONOUS: request_spawn(), record_spend()             │
│                   SYNCHRONOUS: register_work(), check_conflicts()          │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────┐           │
│  │                    COMMONS ANNEX (Shared Services)          │           │
│  ├─────────────────────────────────────────────────────────────┤           │
│  │ Memory (Cognee)       │  Museum (Docs)   │  Locksmith       │           │
│  │   └─ Pattern Rec*     │                  │                  │           │
│  │ Postal (Output)       │  Infrastructure  │  Street Sweeper* │           │
│  └─────────────────────────────────────────────────────────────┘           │
│                                                                             │
│  * = New/Missing component                                                 │
│  Governor* = EXISTS but needs integration                                  │
│  Registry* = NEW - active work tracking + conflict detection               │
│  Street Sweeper* = NEW - platform-wide maintenance daemon                  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Self-Skill Creation Flow (Detailed)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     SELF-SKILL CREATION PIPELINE                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────┐     ┌─────────────┐     ┌─────────────┐                   │
│  │   DETECT    │────→│  PROPOSE    │────→│  VALIDATE   │                   │
│  │ (Lab/Memory)│     │   (Forge)   │     │    (QA)     │                   │
│  └─────────────┘     └─────────────┘     └─────────────┘                   │
│        ↑                    │                   │                          │
│        │                    ↓                   ↓                          │
│        │            ┌─────────────┐     ┌─────────────┐                   │
│        └────────────│   REFINE    │←────│  REGISTER   │                   │
│          (feedback) │  (iterate)  │     │  (Academy)  │                   │
│                     └─────────────┘     └─────────────┘                   │
│                                                                             │
│  OUTPUTS:                                                                   │
│  ├─ New SKILL.md files → ~/.claude/skills/                                 │
│  ├─ New ReasoningMode entries → academy/catalog/modes.json                 │
│  ├─ New preambles → academy/preambles/                                     │
│  ├─ New SWARM_PROFILES → academy/assembly.py                               │
│  └─ New rules → ~/.claude/rules/                                           │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Open Questions

### Resolved
1. ~~**Grid vs Capabilities Registry**~~ → **Direct synchronous calls** for cost-critical paths, Postal for non-critical
2. ~~**Board of Directors**~~ → Inside Control Tower (functions of command, not separate)
3. ~~**Trust score location**~~ → Move to Control Tower (Governor and routing need it)
4. ~~**Ollama failure handling**~~ → Escalation ladder: local → qwen2.5:32b → Sonnet → Opus
5. ~~**Street Sweeper cost**~~ → Quick/Standard FREE (code only), Deep can use qwen, Forensic can use Opus
6. ~~**Automated fixes**~~ → Street Sweeper can spawn Claude Code + Opus for critical failures

### Still Open
7. **Infrastructure building** - Does it stay in Commons or get absorbed elsewhere?
8. **Core module** - Keep as facade or distribute to annexes?
9. **Forge location** - Inside R&D (Factory Annex) or part of Academy (Command)?
10. **Pattern recognition** - Inside Memory or separate component?
11. **Skill validation** - Does QA validate skills, or is that Academy's job?

---

## Model Strategy (Configurable)

### Design Principles

1. **No hardcoded model names** - Use capability tiers, not specific models
2. **Config-driven** - All model assignments in one config file
3. **Progressive updates** - New models slot into existing tiers
4. **Graceful fallback** - If preferred model unavailable, use tier fallback

### Capability Tiers (The Standard)

Instead of hardcoding "haiku" or "opus", we define **capability tiers**:

```yaml
# academy/config/model_tiers.yaml
tiers:
  fast:
    description: "Quick, cheap, good enough for simple tasks"
    current: "claude-3-5-haiku-20241022"
    fallback: "claude-3-haiku-20240307"
    cost_per_1k: 0.00025

  balanced:
    description: "Balance of speed, cost, and capability"
    current: "claude-sonnet-4-20250514"
    fallback: "claude-3-5-sonnet-20241022"
    cost_per_1k: 0.003

  powerful:
    description: "Maximum capability for complex tasks"
    current: "claude-opus-4-20250514"
    fallback: "claude-3-opus-20240229"
    cost_per_1k: 0.015

  embedding:
    description: "Vector embeddings only"
    current: "ollama/nomic-embed-text"
    fallback: "ollama/all-minilm"
    cost_per_1k: 0.0  # Free local
```

### Component → Tier Mapping

Components reference tiers, not models:

```yaml
# academy/config/component_routing.yaml
routing:
  street_sweeper:
    default: powerful     # Must solve problems
    quick_sweep: fast     # Health checks only
    standard_sweep: fast  # State validation
    deep_sweep: balanced  # Analysis needed
    forensic_sweep: powerful

  board_of_directors:
    strategic: powerful   # Big decisions
    operational: balanced # Routine decisions

  factory:
    worker: fast          # Atomic tasks
    complex: balanced     # Multi-step
    critical: powerful    # Must not fail

  human_facing:
    review: powerful      # Always highest tier

  memory:
    embedding: embedding  # Always local
```

### Escalation Flow (Tier-Based)

```
┌─────────────────────────────────────────────────────────────────┐
│                    ESCALATION LADDER                             │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Level 0: FAST tier                                             │
│     ↓ fails or quality < threshold                              │
│                                                                  │
│  Level 1: BALANCED tier                                         │
│     ↓ fails or task is critical                                 │
│                                                                  │
│  Level 2: POWERFUL tier - Final authority                       │
│                                                                  │
│  Human-facing? → Always POWERFUL tier review                    │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Model Resolution

```python
# academy/models.py
def get_model(tier: str, task_context: dict = None) -> str:
    """Resolve tier to actual model name."""
    config = load_model_config()
    tier_config = config["tiers"][tier]

    # Check if current model is available
    if is_model_available(tier_config["current"]):
        return tier_config["current"]

    # Fall back
    if is_model_available(tier_config["fallback"]):
        return tier_config["fallback"]

    # Escalate to next tier
    return get_fallback_tier_model(tier)
```

### Updating Models

When a new model is released:

1. **Update config file only** - no code changes
2. **Test with new model** - verify quality thresholds still work
3. **Gradual rollout** - update `current` field, keep old as `fallback`

```yaml
# Example: Claude 4 release
tiers:
  balanced:
    current: "claude-4-sonnet-20260601"    # New
    fallback: "claude-sonnet-4-20250514"   # Was current
```

### Local Model Support

Local models can be added as additional tier options:

```yaml
tiers:
  fast_local:
    description: "Free local option for simple tasks"
    current: "ollama/llama3.2:3b"
    fallback: "ollama/phi-3-mini"
    cost_per_1k: 0.0
    constraints:
      max_context: 4096
      ram_required_gb: 8
```

Components can prefer local when appropriate:

```yaml
routing:
  factory:
    worker: fast_local    # Try local first
    worker_fallback: fast # If local fails, use cloud
```

### Key Rule: Powerful Tier Reviews Before Human

**Any output presented to human must pass POWERFUL tier review first.**

```python
def present_to_human(output):
    model = get_model("powerful")
    review = run_review(model, output)
    if review.quality_score < 0.8:
        output = run_fix(model, output)
    return output
```

### Escalation Triggers

| Trigger | Action |
|---------|--------|
| Model returns error | Try fallback, then escalate tier |
| Output fails quality check | Escalate tier |
| Task marked "critical" | Skip to BALANCED minimum |
| Task is "present to human" | POWERFUL tier required |
| 3+ escalations same task | Alert + human review |

### Cost Estimation (Tier-Based)

Costs reference tier, not specific model:

| Activity | Tier | Est. Cost |
|----------|------|-----------|
| Quick sweep | fast | ~$0.01 |
| Standard sweep | fast | ~$0.05 |
| Deep sweep | balanced | ~$0.50 |
| Forensic sweep | powerful | ~$2.00 |
| Factory worker | fast | ~$0.02 |
| Human review | powerful | ~$0.10 |

Budget: ~$5-10/day for healthy system.

---

## Street Sweeper Cost Model (Tier-Based)

### Sweep Types

| Sweep | Frequency | Tier | Est. Cost |
|-------|-----------|------|-----------|
| **Quick** | Every 5 min | fast | ~$0.01 |
| **Standard** | Every hour | fast | ~$0.05 |
| **Deep** | Daily | balanced | ~$0.50 |
| **Forensic** | On-demand | powerful | ~$2.00 |

### What Each Sweep Does

**Quick (fast tier):**
- Check all buildings importable
- Verify state files exist
- Check Governor budget level
- Detect orphaned work (>1 hour)

**Standard (fast tier):**
- All quick checks +
- Validate JSON state files
- Verify Postal routes valid
- Reconcile Governor vs actual spend

**Deep (balanced tier):**
- All standard checks +
- Run integration smoke tests
- Analyze issues and suggest fixes
- Cross-reference patterns across buildings

**Forensic (powerful tier):**
- Full system audit
- Root cause analysis
- Architecture recommendations
- Notify human of findings

### Automated Fix Flow

When Street Sweeper finds an issue:

```
Issue detected (any sweep level)
    ↓
FAST tier: Can classify issue type?
    ↓ Yes
Is it auto-fixable category?
    ↓ Yes                       ↓ No
BALANCED tier: Generate fix → Notify human
    ↓
POWERFUL tier: Review fix quality
    ↓ Approved
Apply fix + commit
    ↓
Notify human of fix applied
```

### Auto-Fix Cost Controls

| Control | Value |
|---------|-------|
| Daily auto-fix budget | $15.00 |
| Max per fix attempt | $5.00 |
| Cooldown same component | 4 hours |
| Required POWERFUL tier review | Always |

### Auto-Fixable vs Human Decision

| Issue Type | Auto-Fix? | Tiers Used |
|------------|-----------|------------|
| Corrupted JSON | Yes (restore backup) | None (code only) |
| Stale handoffs | Yes (cleanup) | None (code only) |
| Import error | **Yes** | balanced + powerful review |
| Integration test failure | **Yes** | balanced + powerful review |
| Budget discrepancy > 20% | **Yes** | balanced + powerful review |
| 3+ failures same component | **Yes** | balanced + powerful review |
| PROTOCOL.md violation | No | Human decision |
| Architecture question | No | Human decision |

---

## What This Plan Does NOT Do

- Over-simplify (learned from feedback)
- Collapse Generation into Iteration
- Merge Test Track and Repair Shop
- Ignore the Grid/Postal distinction
- Implement anything (this is PLAN ONLY)

---

## Sprint Breakdown

Each sprint produces a demoable, testable increment. Every task is atomic and committable.

---

### SPRINT 1: Governor Integration Foundation
**Goal:** Governor becomes the single source of truth for cost tracking. All buildings can call it.
**Demo:** Run `python -m controltower.governor status` and see accurate spend from a test execution.

#### Task 1.1: Move Governor into Control Tower
- **File**: `controltower/governor/__init__.py` (new)
- **Change**: Move `governor/` directory to `controltower/governor/`
- **Validation**:
  ```bash
  python -c "from controltower.governor import Governor; print('OK')"
  ```

#### Task 1.2: Update Control Tower exports
- **File**: `controltower/__init__.py`
- **Change**: Add `from .governor import Governor, get_governor` to exports
- **Validation**:
  ```bash
  python -c "from controltower import Governor; g = Governor(); print(g.status())"
  ```

#### Task 1.3: Create Governor CLI
- **File**: `controltower/governor/__main__.py` (new)
- **Change**: Add CLI with `status`, `reset`, `add-budget` commands
- **Validation**:
  ```bash
  python -m controltower.governor status
  python -m controltower.governor --help
  ```

#### Task 1.4: Add Governor integration test
- **File**: `controltower/tests/test_governor_integration.py` (new)
- **Change**: Test Governor lifecycle: init → request_spawn → record_spend → status
- **Validation**:
  ```bash
  pytest controltower/tests/test_governor_integration.py -v
  ```

#### Task 1.5: Delete old governor directory reference
- **File**: `governor/` directory
- **Change**: Remove after confirming imports work from new location
- **Validation**:
  ```bash
  test ! -d governor/ && echo "Removed"
  python -c "from controltower.governor import Governor; print('Still works')"
  ```

### Sprint 1 Complete When:
- [ ] `from controltower.governor import Governor` works
- [ ] `python -m controltower.governor status` shows budget state
- [ ] `pytest controltower/tests/test_governor_integration.py` passes
- [ ] Old `governor/` directory removed

---

### SPRINT 2: Work Registry
**Goal:** Registry tracks active work and prevents conflicts.
**Demo:** Start two tasks with overlapping topics, second one gets blocked.

#### Task 2.1: Create Registry dataclass and storage
- **File**: `controltower/registry.py` (new)
- **Change**: Create `ActiveWork` dataclass, `WorkRegistry` class with SQLite storage
- **Validation**:
  ```bash
  python -c "from controltower.registry import WorkRegistry; r = WorkRegistry(); print(r.get_all_active())"
  ```

#### Task 2.2: Implement register_work and complete_work
- **File**: `controltower/registry.py`
- **Change**: Add methods to register new work and mark complete
- **Validation**:
  ```bash
  python -c "
  from controltower.registry import WorkRegistry
  r = WorkRegistry()
  r.register_work('test', 'work-1', ['auth'])
  print(r.get_all_active())
  r.complete_work('work-1')
  print(r.get_all_active())
  "
  ```

#### Task 2.3: Implement conflict detection
- **File**: `controltower/registry.py`
- **Change**: Add `check_conflicts(topics)` that returns list of conflicting active work
- **Validation**:
  ```bash
  python -c "
  from controltower.registry import WorkRegistry
  r = WorkRegistry()
  r.register_work('test', 'work-1', ['auth', 'security'])
  conflicts = r.check_conflicts(['auth'])
  assert len(conflicts) == 1, 'Should find conflict'
  print('Conflict detection works')
  "
  ```

#### Task 2.4: Add orphan detection
- **File**: `controltower/registry.py`
- **Change**: Add `get_orphaned(max_age_hours=1)` for work that never completed
- **Validation**:
  ```bash
  python -c "
  from controltower.registry import WorkRegistry
  r = WorkRegistry()
  orphaned = r.get_orphaned(max_age_hours=0)  # 0 = all active is orphaned
  print(f'Found {len(orphaned)} orphaned items')
  "
  ```

#### Task 2.5: Export Registry from Control Tower
- **File**: `controltower/__init__.py`
- **Change**: Add `from .registry import WorkRegistry, get_registry`
- **Validation**:
  ```bash
  python -c "from controltower import WorkRegistry, get_registry; print(get_registry())"
  ```

#### Task 2.6: Registry unit tests
- **File**: `controltower/tests/test_registry.py` (new)
- **Change**: Test all Registry methods including conflict detection edge cases
- **Validation**:
  ```bash
  pytest controltower/tests/test_registry.py -v
  ```

### Sprint 2 Complete When:
- [ ] `from controltower import WorkRegistry` works
- [ ] Registering work with overlapping topics triggers conflict
- [ ] Orphaned work detection finds stale entries
- [ ] `pytest controltower/tests/test_registry.py` passes

---

### SPRINT 3: Wire Factory/Factory to Governor
**Goal:** Factory calls Governor before/after every token-burning operation.
**Demo:** Run a Factory task and see the cost recorded in Governor.

#### Task 3.1: Create cost tracking wrapper
- **File**: `factory/cost_wrapper.py` (new)
- **Change**: Create decorator/context manager for Governor integration
- **Validation**:
  ```bash
  python -c "from factory.cost_wrapper import track_cost; print('Import OK')"
  ```

#### Task 3.2: Add topic extraction for tickets
- **File**: `factory/topics.py` (new)
- **Change**: Function to extract topic tags from ticket content for conflict detection
- **Validation**:
  ```bash
  python -c "
  from factory.topics import extract_topics
  topics = extract_topics('Fix authentication bug in login flow')
  print(f'Topics: {topics}')
  assert 'auth' in topics or 'login' in topics
  "
  ```

#### Task 3.3: Wire orchestrator entry point
- **File**: `factory/orchestrator.py`
- **Change**: Add Governor/Registry calls at start and end of `execute_ticket()`
- **Validation**:
  ```bash
  # Run integration test that checks Governor state before/after
  pytest factory/tests/test_orchestrator_cost.py -v
  ```

#### Task 3.4: Create orchestrator cost test
- **File**: `factory/tests/test_orchestrator_cost.py` (new)
- **Change**: Test that executing a ticket updates Governor spend
- **Validation**:
  ```bash
  pytest factory/tests/test_orchestrator_cost.py -v
  ```

#### Task 3.5: Wire daemon to check budget before starting
- **File**: `factory/daemon.py`
- **Change**: Daemon checks Governor feasibility before accepting work
- **Validation**:
  ```bash
  # Start daemon with nearly exhausted budget, verify it refuses work
  python -c "
  from controltower.governor import Governor
  g = Governor(total_budget=0.01)
  g.record_spend('factory', 0.01, 'exhaust')
  print(f'Remaining: {g.budget.remaining}')
  # Daemon should refuse work now
  "
  ```

### Sprint 3 Complete When:
- [ ] Factory orchestrator calls `governor.request_spawn()` before work
- [ ] Factory orchestrator calls `governor.record_spend()` after work
- [ ] Factory orchestrator calls `registry.check_conflicts()` and blocks on conflict
- [ ] `pytest factory/tests/test_orchestrator_cost.py` passes

---

### SPRINT 4: Wire Remaining Buildings
**Goal:** All token-burning buildings call Governor.
**Demo:** Run full integration test, Governor shows accurate spend across all buildings.

#### Task 4.1: Wire Library to Governor
- **File**: `library/library.py`
- **Change**: Add Governor/Registry calls around research operations
- **Validation**:
  ```bash
  python -c "
  from controltower.governor import Governor
  g = Governor()
  initial = g.budget.spent
  # Simulate library call (mock the actual model call)
  from library.library import research  # This should update Governor
  # Verify spend increased
  "
  ```

#### Task 4.2: Wire Repair Shop to Governor
- **File**: `repairshop/repairshop.py`
- **Change**: Add Governor/Registry calls around debugging operations
- **Validation**:
  ```bash
  pytest repairshop/tests/test_cost_tracking.py -v
  ```

#### Task 4.3: Wire Lab to Governor
- **File**: `lab/lab.py`
- **Change**: Add Governor/Registry calls around discovery operations
- **Validation**:
  ```bash
  pytest lab/tests/test_cost_tracking.py -v
  ```

#### Task 4.4: Wire Test Track to Governor
- **File**: `testtrack/testtrack.py`
- **Change**: Add Governor/Registry calls around test execution
- **Validation**:
  ```bash
  pytest testtrack/tests/test_cost_tracking.py -v
  ```

#### Task 4.5: Wire Memory to Governor (embeddings)
- **File**: `memory/memory.py`
- **Change**: Track embedding costs (even if $0 for Ollama)
- **Validation**:
  ```bash
  python -c "
  from controltower.governor import Governor
  from memory.memory import CogneeMemory
  g = Governor()
  # Memory operations should register with Governor
  "
  ```

#### Task 4.6: Delete duplicate cost trackers
- **File**: `academy/cost_tracker.py`, `port/cost_tracker.py`
- **Change**: Delete both files after confirming Governor handles all tracking
- **Validation**:
  ```bash
  test ! -f academy/cost_tracker.py && test ! -f port/cost_tracker.py && echo "Deleted"
  ```

#### Task 4.7: Full integration cost test
- **File**: `tests/test_governor_integration_full.py` (new)
- **Change**: Test that exercises multiple buildings and verifies Governor accuracy
- **Validation**:
  ```bash
  pytest tests/test_governor_integration_full.py -v
  ```

### Sprint 4 Complete When:
- [ ] All 5 token-burning buildings call Governor
- [ ] Duplicate cost trackers deleted
- [ ] `pytest tests/test_governor_integration_full.py` passes
- [ ] `python -m controltower.governor status` shows spend from all buildings

---

### SPRINT 5: Factory → Factory Rename (Phase 1)
**Goal:** Create factory directory structure, Factory still works via shim.
**Demo:** Both `from factory import` and `from factory import` work.

#### Task 5.1: Create factory directory structure
- **File**: `factory/__init__.py`, `factory/orchestrator.py`, etc. (new)
- **Change**: Create factory/ mirroring factory/ structure
- **Validation**:
  ```bash
  ls factory/
  python -c "from factory import orchestrator; print('OK')"
  ```

#### Task 5.2: Create workshops subdirectory
- **File**: `factory/workshops/__init__.py`, `assembly.py`, `foundry.py`, `studio.py` (new)
- **Change**: Create workshop modules (can be stubs initially)
- **Validation**:
  ```bash
  python -c "from factory.workshops import assembly, foundry, studio; print('OK')"
  ```

#### Task 5.3: Move orchestrator logic to factory
- **File**: `factory/orchestrator.py`
- **Change**: Copy and adapt factory/orchestrator.py to factory/orchestrator.py
- **Validation**:
  ```bash
  python -c "from factory.orchestrator import FactoryOrchestrator; print('OK')"
  ```

#### Task 5.4: Create backwards compatibility shim
- **File**: `factory/__init__.py`
- **Change**: Add deprecation warning, re-export from factory
- **Validation**:
  ```bash
  python -c "from factory import orchestrator" 2>&1 | grep -i deprecat
  ```

#### Task 5.5: Update PROTOCOL.md for Factory
- **File**: `factory/PROTOCOL.md` (new)
- **Change**: Document Factory building (evolved from Factory)
- **Validation**:
  ```bash
  test -f factory/PROTOCOL.md && grep -q "Factory" factory/PROTOCOL.md && echo "OK"
  ```

### Sprint 5 Complete When:
- [ ] `from factory import orchestrator` works
- [ ] `from factory import orchestrator` works with deprecation warning
- [ ] Factory directory has complete structure
- [ ] Factory PROTOCOL.md exists

---

### SPRINT 6: Factory → Factory Rename (Phase 2)
**Goal:** All imports updated to use factory, factory shim still available.
**Demo:** `grep -r "from factory" . | wc -l` returns 0 (excluding shim).

#### Task 6.1: Update core.py imports
- **File**: `core.py`
- **Change**: Change `from factory` to `from factory`
- **Validation**:
  ```bash
  grep -q "from factory" core.py && echo "OK"
  ```

#### Task 6.2: Update controltower imports
- **Files**: `controltower/coordinator.py`, `controltower/router.py`, `controltower/planner.py`
- **Change**: Update all factory imports to factory
- **Validation**:
  ```bash
  grep -r "from factory" controltower/ | grep -v test | wc -l  # Should be 0
  ```

#### Task 6.3: Update postal routes
- **File**: `postal/routes.py`
- **Change**: Add "factory" to VALID_ROUTES, keep "factory" as alias
- **Validation**:
  ```bash
  python -c "from postal.routes import VALID_ROUTES; assert 'factory' in VALID_ROUTES; print('OK')"
  ```

#### Task 6.4: Update infrastructure imports
- **Files**: `infrastructure/dispatch.py`, `infrastructure/briefing.py`
- **Change**: Update factory imports to factory
- **Validation**:
  ```bash
  grep -r "from factory" infrastructure/ | wc -l  # Should be 0
  ```

#### Task 6.5: Update remaining building imports
- **Files**: `lab/`, `library/`, `repairshop/`, `testtrack/`, `memory/`, `museum/`
- **Change**: Update any factory imports to factory
- **Validation**:
  ```bash
  for dir in lab library repairshop testtrack memory museum; do
    count=$(grep -r "from factory" $dir/ 2>/dev/null | wc -l)
    echo "$dir: $count factory imports"
  done
  ```

#### Task 6.6: Update test files
- **Files**: All test files referencing factory
- **Change**: Update imports to factory
- **Validation**:
  ```bash
  pytest --collect-only 2>&1 | grep -i error | wc -l  # Should be 0
  ```

#### Task 6.7: Update config files
- **Files**: Any JSON/YAML config referencing "factory"
- **Change**: Update to "factory" (or add alias)
- **Validation**:
  ```bash
  grep -r '"factory"' . --include="*.json" | grep -v node_modules | wc -l  # Check each
  ```

### Sprint 6 Complete When:
- [ ] `grep -r "from factory" . --include="*.py" | grep -v factory/__init__.py | wc -l` returns 0
- [ ] All tests pass with factory imports
- [ ] Postal routes include "factory"
- [ ] Config files updated

---

### SPRINT 7: Street Sweeper Foundation
**Goal:** Street Sweeper can run quick and standard sweeps.
**Demo:** `python -m streetsweeper sweep quick` outputs health report.

#### Task 7.1: Create streetsweeper directory
- **File**: `streetsweeper/__init__.py`, `streetsweeper/sweeper.py` (new)
- **Change**: Create basic Street Sweeper structure
- **Validation**:
  ```bash
  python -c "from streetsweeper import Sweeper; print('OK')"
  ```

#### Task 7.2: Implement building health checks
- **File**: `streetsweeper/checks/buildings.py` (new)
- **Change**: Check all buildings are importable
- **Validation**:
  ```bash
  python -c "
  from streetsweeper.checks.buildings import check_all_buildings
  results = check_all_buildings()
  print(f'{len(results)} buildings checked')
  "
  ```

#### Task 7.3: Implement state file checks
- **File**: `streetsweeper/checks/state.py` (new)
- **Change**: Verify JSON state files are valid
- **Validation**:
  ```bash
  python -c "
  from streetsweeper.checks.state import check_state_files
  results = check_state_files()
  for r in results: print(f'{r.file}: {r.status}')
  "
  ```

#### Task 7.4: Implement Governor budget check
- **File**: `streetsweeper/checks/budget.py` (new)
- **Change**: Check budget level and alert if critical
- **Validation**:
  ```bash
  python -c "
  from streetsweeper.checks.budget import check_budget
  result = check_budget()
  print(f'Budget: {result.remaining_percent}%')
  "
  ```

#### Task 7.5: Implement orphan detection check
- **File**: `streetsweeper/checks/orphans.py` (new)
- **Change**: Find orphaned work in Registry
- **Validation**:
  ```bash
  python -c "
  from streetsweeper.checks.orphans import check_orphaned_work
  orphans = check_orphaned_work()
  print(f'Found {len(orphans)} orphaned items')
  "
  ```

#### Task 7.6: Create sweep runner
- **File**: `streetsweeper/runner.py` (new)
- **Change**: Orchestrate checks based on sweep level (quick/standard/deep/forensic)
- **Validation**:
  ```bash
  python -c "
  from streetsweeper.runner import run_sweep
  report = run_sweep('quick')
  print(report.summary())
  "
  ```

#### Task 7.7: Create Street Sweeper CLI
- **File**: `streetsweeper/__main__.py` (new)
- **Change**: CLI with `sweep quick|standard|deep|forensic` commands
- **Validation**:
  ```bash
  python -m streetsweeper sweep quick
  python -m streetsweeper --help
  ```

#### Task 7.8: Street Sweeper unit tests
- **File**: `streetsweeper/tests/test_checks.py` (new)
- **Change**: Test each check module
- **Validation**:
  ```bash
  pytest streetsweeper/tests/ -v
  ```

### Sprint 7 Complete When:
- [ ] `python -m streetsweeper sweep quick` runs successfully
- [ ] Quick sweep checks: buildings, state, budget, orphans
- [ ] `pytest streetsweeper/tests/` passes
- [ ] Sweep report shows pass/fail for each check

---

### SPRINT 8: Street Sweeper Deep Analysis
**Goal:** Street Sweeper can run deep sweeps with Sonnet analysis.
**Demo:** `python -m streetsweeper sweep deep` runs integration tests and provides analysis.

#### Task 8.1: Implement integration smoke tests
- **File**: `streetsweeper/checks/integration.py` (new)
- **Change**: Lightweight tests across building boundaries
- **Validation**:
  ```bash
  python -c "
  from streetsweeper.checks.integration import run_smoke_tests
  results = run_smoke_tests()
  print(f'{len([r for r in results if r.passed])}/{len(results)} passed')
  "
  ```

#### Task 8.2: Implement Postal route validation
- **File**: `streetsweeper/checks/postal.py` (new)
- **Change**: Verify all Postal routes are valid and reachable
- **Validation**:
  ```bash
  python -c "
  from streetsweeper.checks.postal import check_postal_routes
  results = check_postal_routes()
  for r in results: print(f'{r.route}: {r.status}')
  "
  ```

#### Task 8.3: Implement drift detection
- **File**: `streetsweeper/checks/drift.py` (new)
- **Change**: Compare running state vs persisted state
- **Validation**:
  ```bash
  python -c "
  from streetsweeper.checks.drift import detect_drift
  drifts = detect_drift()
  print(f'Found {len(drifts)} drift issues')
  "
  ```

#### Task 8.4: Add Sonnet integration for analysis
- **File**: `streetsweeper/analysis.py` (new)
- **Change**: Send issues to Sonnet for analysis and fix suggestions
- **Validation**:
  ```bash
  # Mock test - actual Sonnet call requires API
  python -c "
  from streetsweeper.analysis import analyze_issues
  # analyze_issues should format issues for Sonnet
  "
  ```

#### Task 8.5: Update runner for deep sweep
- **File**: `streetsweeper/runner.py`
- **Change**: Add deep sweep level with integration tests + Sonnet analysis
- **Validation**:
  ```bash
  python -m streetsweeper sweep deep --dry-run
  ```

#### Task 8.6: Add sweep scheduling
- **File**: `streetsweeper/scheduler.py` (new)
- **Change**: Schedule sweeps at appropriate intervals
- **Validation**:
  ```bash
  python -c "
  from streetsweeper.scheduler import get_schedule
  schedule = get_schedule()
  print(schedule)
  "
  ```

### Sprint 8 Complete When:
- [ ] `python -m streetsweeper sweep deep` runs integration tests
- [ ] Deep sweep includes drift detection
- [ ] Sonnet analysis integration ready (can be mocked in tests)
- [ ] Scheduler knows sweep intervals

---

### SPRINT 9: Street Sweeper Auto-Repair
**Goal:** Street Sweeper can auto-fix certain issues with Opus review.
**Demo:** Introduce a fixable issue, Street Sweeper detects and repairs it.

#### Task 9.1: Implement auto-repair for corrupted JSON
- **File**: `streetsweeper/repairs/json_repair.py` (new)
- **Change**: Restore from backup or reset to default
- **Validation**:
  ```bash
  # Corrupt a JSON file, run repair, verify fixed
  python -c "
  from streetsweeper.repairs.json_repair import repair_json
  # Test with corrupted file
  "
  ```

#### Task 9.2: Implement stale handoff cleanup
- **File**: `streetsweeper/repairs/handoff_cleanup.py` (new)
- **Change**: Clear Postal handoffs older than 24h
- **Validation**:
  ```bash
  python -c "
  from streetsweeper.repairs.handoff_cleanup import cleanup_stale_handoffs
  cleaned = cleanup_stale_handoffs()
  print(f'Cleaned {cleaned} handoffs')
  "
  ```

#### Task 9.3: Implement Sonnet fix generation
- **File**: `streetsweeper/repairs/sonnet_fix.py` (new)
- **Change**: Send issue to Sonnet, get fix suggestion
- **Validation**:
  ```bash
  # Mock test
  python -c "from streetsweeper.repairs.sonnet_fix import generate_fix; print('OK')"
  ```

#### Task 9.4: Implement Opus review gate
- **File**: `streetsweeper/repairs/opus_review.py` (new)
- **Change**: All Sonnet fixes must pass Opus review before applying
- **Validation**:
  ```bash
  python -c "from streetsweeper.repairs.opus_review import review_fix; print('OK')"
  ```

#### Task 9.5: Implement repair orchestrator
- **File**: `streetsweeper/repairs/orchestrator.py` (new)
- **Change**: Decide which repair strategy to use, apply with Opus review
- **Validation**:
  ```bash
  python -c "
  from streetsweeper.repairs.orchestrator import RepairOrchestrator
  r = RepairOrchestrator()
  print(r.get_repair_strategies())
  "
  ```

#### Task 9.6: Add cost controls for repairs
- **File**: `streetsweeper/repairs/budget.py` (new)
- **Change**: Enforce daily budget and per-fix limits for auto-repairs
- **Validation**:
  ```bash
  python -c "
  from streetsweeper.repairs.budget import RepairBudget
  b = RepairBudget()
  print(f'Daily limit: ${b.daily_limit}, Per-fix: ${b.per_fix_limit}')
  "
  ```

#### Task 9.7: Add repair notification via Postal
- **File**: `streetsweeper/notifications.py` (new)
- **Change**: Notify human of repairs applied
- **Validation**:
  ```bash
  python -c "
  from streetsweeper.notifications import notify_repair
  # notify_repair should queue message to Postal
  "
  ```

### Sprint 9 Complete When:
- [ ] Auto-repair works for JSON corruption
- [ ] Auto-repair works for stale handoffs
- [ ] Sonnet generates fixes, Opus reviews before applying
- [ ] Cost controls prevent runaway spending
- [ ] Human notified of all repairs

---

### SPRINT 10: R&D Unification
**Goal:** Library and Lab merged into R&D building.
**Demo:** `from rnd import research, discover` both work.

#### Task 10.1: Create R&D directory structure
- **File**: `rnd/__init__.py`, `rnd/research.py`, `rnd/discovery.py` (new)
- **Change**: Create R&D building combining Library and Lab functionality
- **Validation**:
  ```bash
  python -c "from rnd import research, discovery; print('OK')"
  ```

#### Task 10.2: Move Library functionality to R&D
- **File**: `rnd/research.py`
- **Change**: Adapt library/library.py to rnd/research.py
- **Validation**:
  ```bash
  python -c "from rnd.research import Research; r = Research(); print('OK')"
  ```

#### Task 10.3: Move Lab functionality to R&D
- **File**: `rnd/discovery.py`
- **Change**: Adapt lab/lab.py to rnd/discovery.py
- **Validation**:
  ```bash
  python -c "from rnd.discovery import Discovery; d = Discovery(); print('OK')"
  ```

#### Task 10.4: Create research → discovery flow
- **File**: `rnd/pipeline.py` (new)
- **Change**: Unified pipeline where research findings flow directly to discovery
- **Validation**:
  ```bash
  python -c "
  from rnd.pipeline import RnDPipeline
  p = RnDPipeline()
  # research → discovery should be seamless
  "
  ```

#### Task 10.5: Create backwards compatibility shims
- **Files**: `library/__init__.py`, `lab/__init__.py`
- **Change**: Add deprecation warnings, re-export from rnd
- **Validation**:
  ```bash
  python -c "from library import library" 2>&1 | grep -i deprecat
  python -c "from lab import lab" 2>&1 | grep -i deprecat
  ```

#### Task 10.6: R&D PROTOCOL.md
- **File**: `rnd/PROTOCOL.md` (new)
- **Change**: Document R&D building
- **Validation**:
  ```bash
  test -f rnd/PROTOCOL.md && echo "OK"
  ```

### Sprint 10 Complete When:
- [ ] `from rnd import research, discovery` works
- [ ] Library and Lab shims work with deprecation warnings
- [ ] R&D pipeline connects research → discovery
- [ ] R&D PROTOCOL.md exists

---

### SPRINT 11: Model Router Implementation
**Goal:** Academy routes to correct model based on capability tiers (not hardcoded model names).
**Demo:** Submit tasks of different types, see correct tier resolution to current model.

#### Task 11.1: Create model tiers config
- **File**: `academy/config/model_tiers.yaml` (new)
- **Change**: Define capability tiers (fast/balanced/powerful/embedding) with current and fallback models
- **Validation**:
  ```bash
  python -c "
  import yaml
  with open('academy/config/model_tiers.yaml') as f:
      config = yaml.safe_load(f)
  print(config['tiers'].keys())  # Should show: fast, balanced, powerful, embedding
  "
  ```

#### Task 11.2: Create component routing config
- **File**: `academy/config/component_routing.yaml` (new)
- **Change**: Map components to tiers (not specific models)
- **Validation**:
  ```bash
  python -c "
  import yaml
  with open('academy/config/component_routing.yaml') as f:
      config = yaml.safe_load(f)
  print(config['routing']['factory'])  # Should show tier mappings
  "
  ```

#### Task 11.3: Create model resolution module
- **File**: `academy/models.py` (new)
- **Change**: `get_model(tier)` resolves tier to current model with fallback
- **Validation**:
  ```bash
  python -c "
  from academy.models import get_model
  print(get_model('fast'))      # Should return current fast-tier model
  print(get_model('powerful'))  # Should return current powerful-tier model
  "
  ```

#### Task 11.4: Create component routing module
- **File**: `academy/routing.py` (new)
- **Change**: `route_task(component, task_type)` returns appropriate tier, then model
- **Validation**:
  ```bash
  python -c "
  from academy.routing import route_task
  model = route_task('factory', 'worker')      # Should return fast-tier model
  model = route_task('factory', 'critical')    # Should return powerful-tier model
  print('Routing works')
  "
  ```

#### Task 11.5: Implement tier-based escalation
- **File**: `academy/escalation.py` (new)
- **Change**: Implement fast → balanced → powerful escalation
- **Validation**:
  ```bash
  python -c "
  from academy.escalation import Escalator
  e = Escalator()
  print(e.get_next_tier('fast'))      # Should be balanced
  print(e.get_next_tier('balanced'))  # Should be powerful
  print(e.get_next_tier('powerful'))  # Should be None (top tier)
  "
  ```

#### Task 11.6: Add quality check gate
- **File**: `academy/quality.py` (new)
- **Change**: Check output quality, trigger tier escalation if below threshold
- **Validation**:
  ```bash
  python -c "
  from academy.quality import QualityChecker
  q = QualityChecker()
  result = q.check('some output', threshold=0.8)
  print(f'Passed: {result.passed}, Escalate: {result.should_escalate}')
  "
  ```

#### Task 11.7: Implement powerful-tier review for human-facing
- **File**: `academy/human_review.py` (new)
- **Change**: All human-facing output goes through POWERFUL tier review
- **Validation**:
  ```bash
  python -c "
  from academy.human_review import review_for_human
  from academy.models import get_model
  # review_for_human should always use powerful tier
  "
  ```

#### Task 11.8: Add model availability checking
- **File**: `academy/availability.py` (new)
- **Change**: Check if model is available, trigger fallback if not
- **Validation**:
  ```bash
  python -c "
  from academy.availability import is_model_available
  print(is_model_available('claude-opus-4-20250514'))
  "
  ```

#### Task 11.9: Absorb Port routing into Academy
- **File**: `academy/routing.py`
- **Change**: Move Port's model routing logic into Academy (using tiers)
- **Validation**:
  ```bash
  python -c "from academy.routing import route_task; print('OK')"
  ```

#### Task 11.10: Create Port backwards compatibility shim
- **File**: `port/__init__.py`
- **Change**: Deprecation warning, re-export from Academy
- **Validation**:
  ```bash
  python -c "from port import router" 2>&1 | grep -i deprecat
  ```

#### Task 11.11: Model config CLI
- **File**: `academy/__main__.py` or `academy/cli.py` (new)
- **Change**: CLI to view/update model tiers
- **Validation**:
  ```bash
  python -m academy models list
  python -m academy models set fast current "claude-3-5-haiku-20241022"
  ```

### Sprint 11 Complete When:
- [ ] Model tiers config exists (fast/balanced/powerful/embedding)
- [ ] Component routing config maps components to tiers
- [ ] `get_model(tier)` resolves tier to current model
- [ ] Escalation follows fast → balanced → powerful
- [ ] Human-facing output always goes through POWERFUL tier
- [ ] CLI can view and update model assignments
- [ ] Port routing absorbed into Academy

---

### SPRINT 12: Feedback Loop Closure
**Goal:** Control Tower tracks outcomes and improves routing decisions.
**Demo:** After N tasks, show routing accuracy improvements.

#### Task 12.1: Create outcome tracking
- **File**: `controltower/feedback.py` (new)
- **Change**: Track task outcomes (success/failure, model used, cost)
- **Validation**:
  ```bash
  python -c "
  from controltower.feedback import Feedback
  f = Feedback()
  f.record_outcome('task-1', 'success', 'haiku', 0.01)
  print(f.get_stats())
  "
  ```

#### Task 12.2: Implement success rate by model
- **File**: `controltower/feedback.py`
- **Change**: Calculate success rate per model, per task type
- **Validation**:
  ```bash
  python -c "
  from controltower.feedback import Feedback
  f = Feedback()
  # Add test data
  rates = f.get_success_rates()
  print(rates)
  "
  ```

#### Task 12.3: Implement routing rule adjustment
- **File**: `controltower/feedback.py`
- **Change**: If model consistently fails for task type, adjust default
- **Validation**:
  ```bash
  python -c "
  from controltower.feedback import Feedback
  f = Feedback()
  adjustments = f.get_recommended_adjustments()
  print(adjustments)
  "
  ```

#### Task 12.4: Wire feedback to Academy routing
- **File**: `academy/routing.py`
- **Change**: Consult feedback data when routing
- **Validation**:
  ```bash
  python -c "
  from academy.routing import route_to_model
  # Routing should consider historical success rates
  "
  ```

#### Task 12.5: Export feedback from Control Tower
- **File**: `controltower/__init__.py`
- **Change**: Add `from .feedback import Feedback, get_feedback`
- **Validation**:
  ```bash
  python -c "from controltower import Feedback; print('OK')"
  ```

### Sprint 12 Complete When:
- [ ] Outcomes tracked per task
- [ ] Success rates calculated per model/task type
- [ ] Routing consults historical data
- [ ] Feedback integrated with Academy routing

---

### SPRINT 13: Trust Ladder Integration
**Goal:** Trust levels automatically adjust based on outcomes.
**Demo:** Show agent trust level changing based on success/failure patterns.

#### Task 13.1: Move trust tracking to Control Tower
- **File**: `controltower/trust.py` (new)
- **Change**: Centralize trust level management (was in Factory)
- **Validation**:
  ```bash
  python -c "
  from controltower.trust import TrustManager
  t = TrustManager()
  print(t.get_level('factory'))  # Should return L0-L3
  "
  ```

#### Task 13.2: Implement automatic trust adjustment
- **File**: `controltower/trust.py`
- **Change**: Based on outcome patterns, adjust trust level
- **Validation**:
  ```bash
  python -c "
  from controltower.trust import TrustManager
  t = TrustManager()
  # Simulate success streak
  for _ in range(10):
      t.record_outcome('agent-1', 'success')
  print(f'New level: {t.get_level(\"agent-1\")}')
  "
  ```

#### Task 13.3: Implement review requirements by trust level
- **File**: `controltower/trust.py`
- **Change**: L0 = review everything, L3 = exceptions only
- **Validation**:
  ```bash
  python -c "
  from controltower.trust import TrustManager
  t = TrustManager()
  reqs = t.get_review_requirements('L0')
  print(f'L0 requires review: {reqs}')
  "
  ```

#### Task 13.4: Wire trust to Factory execution
- **File**: `factory/orchestrator.py`
- **Change**: Check trust level before deciding on review requirements
- **Validation**:
  ```bash
  python -c "
  # Trust level should affect whether output needs Opus review
  "
  ```

#### Task 13.5: Add trust dashboard to CLI
- **File**: `controltower/trust.py`
- **Change**: Add CLI command to view trust levels
- **Validation**:
  ```bash
  python -m controltower trust status
  ```

### Sprint 13 Complete When:
- [ ] Trust levels tracked per agent
- [ ] Trust automatically adjusts based on outcomes
- [ ] Review requirements vary by trust level
- [ ] Trust status viewable via CLI

---

### SPRINT 14: Cleanup and Documentation
**Goal:** Remove deprecated code, update all documentation.
**Demo:** Clean codebase, all PROTOCOL.md files accurate, CLAUDE.md updated.

#### Task 14.1: Remove factory directory (keep only shim)
- **File**: `factory/` directory
- **Change**: Remove all files except `__init__.py` shim
- **Validation**:
  ```bash
  ls factory/  # Should only show __init__.py
  python -c "from factory import orchestrator" 2>&1 | grep -i deprecat
  ```

#### Task 14.2: Remove library directory (keep only shim)
- **File**: `library/` directory
- **Change**: Remove all files except `__init__.py` shim
- **Validation**:
  ```bash
  ls library/  # Should only show __init__.py
  ```

#### Task 14.3: Remove lab directory (keep only shim)
- **File**: `lab/` directory
- **Change**: Remove all files except `__init__.py` shim
- **Validation**:
  ```bash
  ls lab/  # Should only show __init__.py
  ```

#### Task 14.4: Remove port directory (keep only shim)
- **File**: `port/` directory
- **Change**: Remove all files except `__init__.py` shim
- **Validation**:
  ```bash
  ls port/  # Should only show __init__.py
  ```

#### Task 14.5: Update all PROTOCOL.md files
- **Files**: All building PROTOCOL.md files
- **Change**: Ensure accuracy with new architecture
- **Validation**:
  ```bash
  for f in */PROTOCOL.md; do echo "=== $f ==="; head -5 "$f"; done
  ```

#### Task 14.6: Update CLAUDE.md
- **File**: `CLAUDE.md`
- **Change**: Reflect new architecture (annexes, buildings, model strategy)
- **Validation**:
  ```bash
  grep -q "Factory" CLAUDE.md && grep -q "R&D" CLAUDE.md && echo "OK"
  ```

#### Task 14.7: Update ARCHITECTURE_PLAN.md status
- **File**: `ARCHITECTURE_PLAN.md`
- **Change**: Change status from "PLANNING ONLY" to "IMPLEMENTED"
- **Validation**:
  ```bash
  grep -q "IMPLEMENTED" ARCHITECTURE_PLAN.md && echo "OK"
  ```

#### Task 14.8: Final integration test
- **File**: `tests/test_v3_integration.py` (new)
- **Change**: Comprehensive test of v3 architecture
- **Validation**:
  ```bash
  pytest tests/test_v3_integration.py -v
  ```

### Sprint 14 Complete When:
- [ ] All deprecated directories contain only shims
- [ ] All PROTOCOL.md files accurate
- [ ] CLAUDE.md updated
- [ ] Full integration test passes
- [ ] No import errors across codebase

---

## Sprint Summary

| Sprint | Goal | Key Deliverable |
|--------|------|-----------------|
| 1 | Governor Integration Foundation | Governor in Control Tower, CLI working |
| 2 | Work Registry | Conflict detection prevents parallel waste |
| 3 | Wire Factory/Factory to Governor | Cost tracking on main execution path |
| 4 | Wire Remaining Buildings | All token-burning buildings tracked |
| 5 | Factory → Factory (Phase 1) | Factory structure, Factory shim |
| 6 | Factory → Factory (Phase 2) | All imports updated |
| 7 | Street Sweeper Foundation | Quick/Standard sweeps working |
| 8 | Street Sweeper Deep Analysis | Balanced-tier integration for analysis |
| 9 | Street Sweeper Auto-Repair | Powerful-tier reviewed auto-fixes |
| 10 | R&D Unification | Library + Lab merged |
| 11 | Model Router | Tier-based routing (fast/balanced/powerful) |
| 12 | Feedback Loop Closure | Outcomes improve routing |
| 13 | Trust Ladder Integration | Automatic trust adjustment |
| 14 | Cleanup and Documentation | Remove deprecated, update docs |

**Total:** 14 sprints, ~95 atomic tasks

### Model Update Process

When new models are released:

1. **Update `academy/config/model_tiers.yaml`** - Change `current` field, move old to `fallback`
2. **Run tier tests** - Verify quality thresholds still work
3. **Monitor** - Watch for regressions in feedback data
4. **No code changes required** - Pure config update

---

### SPRINT 15: Personality Spec Schema & Parser
**Goal:** Define the personality spec format and parse it from CHARTER.md files.
**Demo:** Load enhanced Factory CHARTER.md, see structured PersonalitySpec object.

#### Task 15.1: Create PersonalitySpec dataclasses
- **File**: `core/schemas/personality_spec.py` (new)
- **Change**: Define `PersonalitySpec`, `Behavior`, `Pattern`, `Standard` dataclasses
- **Validation**:
  ```bash
  python -c "from core.schemas.personality_spec import PersonalitySpec; print('OK')"
  ```

#### Task 15.2: Create enhanced charter parser
- **File**: `immigration/charter_v2.py` (new)
- **Change**: Parse `<behavior>`, `<pattern>`, `<standard>` XML-like sections from CHARTER.md
- **Validation**:
  ```bash
  python -c "
  from immigration.charter_v2 import parse_enhanced_charter
  spec = parse_enhanced_charter('factory/CHARTER.md')
  print(f'Behaviors: {len(spec.behaviors)}')
  "
  ```

#### Task 15.3: Document personality spec format
- **File**: `docs/PERSONALITY_SPEC_FORMAT.md` (new)
- **Change**: Full specification with examples
- **Validation**:
  ```bash
  test -f docs/PERSONALITY_SPEC_FORMAT.md && grep -q "behavior" docs/PERSONALITY_SPEC_FORMAT.md
  ```

#### Task 15.4: Create base patterns library
- **File**: `core/patterns/base.md` (new)
- **Change**: Universal patterns all agents inherit (test-first, checkpoint-before-risk, etc.)
- **Validation**:
  ```bash
  grep -q "test_first" core/patterns/base.md
  ```

#### Task 15.5: Add priority level enforcement logic
- **File**: `core/enforcement.py` (new)
- **Change**: Implement adaptive blocking (critical → warning → safe practice)
- **Validation**:
  ```bash
  python -c "
  from core.enforcement import Enforcer
  e = Enforcer()
  result = e.check_behavior('critical_behavior', violated=True)
  print(f'Blocked: {result.blocked}')
  "
  ```

### Sprint 15 Complete When:
- [ ] `PersonalitySpec` dataclass exists with all fields
- [ ] Parser extracts behaviors, patterns, standards from CHARTER.md
- [ ] Base patterns library exists
- [ ] Enforcement logic handles priority levels

---

### SPRINT 16: Role Archetype Library
**Goal:** Create personality specs for business function experts.
**Demo:** Load "senior-engineer" role, see full personality spec.

#### Task 16.1: Create Senior Engineer spec (reference implementation)
- **File**: `personalities/roles/senior-engineer.md` (new)
- **Change**: Full personality spec based on provided example
- **Validation**:
  ```bash
  python -c "
  from immigration.charter_v2 import parse_enhanced_charter
  spec = parse_enhanced_charter('personalities/roles/senior-engineer.md')
  print(f'Behaviors: {len(spec.behaviors)}, Patterns: {len(spec.patterns)}')
  "
  ```

#### Task 16.2: Create Marketing spec
- **File**: `personalities/roles/marketing.md` (new)
- **Change**: Audience-aware, metrics-driven personality
- **Validation**: Parser loads successfully

#### Task 16.3: Create Sales spec
- **File**: `personalities/roles/sales.md` (new)
- **Change**: Relationship-focused, objection-handling personality
- **Validation**: Parser loads successfully

#### Task 16.4: Create Frontend/Design spec
- **File**: `personalities/roles/frontend-design.md` (new)
- **Change**: UX-focused, accessibility-aware personality
- **Validation**: Parser loads successfully

#### Task 16.5: Create Researcher spec
- **File**: `personalities/roles/researcher.md` (new)
- **Change**: Thorough, citation-heavy, uncertainty-surfacing personality
- **Validation**: Parser loads successfully

#### Task 16.6: Create Product spec
- **File**: `personalities/roles/product.md` (new)
- **Change**: Prioritization, user-story framing personality
- **Validation**: Parser loads successfully

#### Task 16.7: Create Finance spec
- **File**: `personalities/roles/finance.md` (new)
- **Change**: Numbers-driven, risk-aware personality
- **Validation**: Parser loads successfully

#### Task 16.8: Create role loader
- **File**: `personalities/loader.py` (new)
- **Change**: Load roles by name, list available roles
- **Validation**:
  ```bash
  python -c "
  from personalities.loader import load_role, list_roles
  print(list_roles())
  spec = load_role('senior-engineer')
  print(spec.role)
  "
  ```

### Sprint 16 Complete When:
- [ ] 7 role specs exist (senior-engineer, marketing, sales, frontend-design, researcher, product, finance)
- [ ] All specs parse successfully
- [ ] Role loader can list and load any role

---

### SPRINT 17: Annex Representative Specs
**Goal:** Enhance existing building CHARTERs with full personality specs.
**Demo:** Load Factory CHARTER.md, see deep personality (not just responsibilities).

#### Task 17.1: Enhance Control Tower CHARTER
- **File**: `controltower/CHARTER.md`
- **Change**: Add full personality spec (behaviors, patterns, voice, growth)
- **Validation**: Parser extracts PersonalitySpec with >3 behaviors

#### Task 17.2: Enhance Factory CHARTER
- **File**: `factory/CHARTER.md`
- **Change**: Add full personality spec
- **Validation**: Parser extracts PersonalitySpec

#### Task 17.3: Enhance Immigration CHARTER (or create)
- **File**: `immigration/CHARTER.md` (new or enhance)
- **Change**: Agent capabilities expert personality
- **Validation**: Parser extracts PersonalitySpec

#### Task 17.4: Enhance Test Track CHARTER (or create)
- **File**: `testtrack/CHARTER.md` (new or enhance)
- **Change**: QA engineer personality
- **Validation**: Parser extracts PersonalitySpec

#### Task 17.5: Enhance Memory CHARTER (or create)
- **File**: `memory/CHARTER.md` (new or enhance)
- **Change**: Archivist personality
- **Validation**: Parser extracts PersonalitySpec

#### Task 17.6: Update charter loader to use v2 parser
- **File**: `immigration/charter.py`
- **Change**: Use enhanced parser, fall back to basic for old format
- **Validation**:
  ```bash
  python -c "
  from immigration.charter import load_charter
  charter = load_charter('factory')
  print(f'Has personality: {hasattr(charter, \"personality\")}')
  "
  ```

### Sprint 17 Complete When:
- [ ] 5 annex representatives have full personality specs
- [ ] Charter loader handles both old and new format
- [ ] Factory agents receive full personality in system prompt

---

### SPRINT 18: Board of Directors Protocol
**Goal:** Control Tower can convene a board for collaborative planning.
**Demo:** Submit task, see board members contribute domain expertise.

#### Task 18.1: Define board composition rules
- **File**: `controltower/board_rules.yaml` (new)
- **Change**: Map task types to required roles + annexes
- **Validation**:
  ```bash
  python -c "
  import yaml
  with open('controltower/board_rules.yaml') as f:
      rules = yaml.safe_load(f)
  print(rules['task_types']['landing_page'])
  "
  ```

#### Task 18.2: Create Board class
- **File**: `controltower/board.py` (new)
- **Change**: Convene, consult, synthesize board input
- **Validation**:
  ```bash
  python -c "
  from controltower.board import Board
  b = Board()
  members = b.convene_for_task('landing_page')
  print(f'Convened: {[m.role for m in members]}')
  "
  ```

#### Task 18.3: Define contribution format
- **File**: `controltower/board.py`
- **Change**: Structured format for each board member's input
- **Validation**:
  ```bash
  python -c "
  from controltower.board import ContributionFormat
  print(ContributionFormat.template())
  "
  ```

#### Task 18.4: Implement plan synthesis
- **File**: `controltower/board.py`
- **Change**: Combine board contributions into unified plan
- **Validation**:
  ```bash
  python -c "
  from controltower.board import Board
  b = Board()
  plan = b.synthesize_plan([...contributions...])
  print(plan.summary())
  "
  ```

#### Task 18.5: Add dependency validation
- **File**: `controltower/board.py`
- **Change**: Mayor validates feasibility (credits, APIs, dependencies)
- **Validation**:
  ```bash
  python -c "
  from controltower.board import Board
  b = Board()
  validation = b.validate_plan(plan)
  print(f'Feasible: {validation.feasible}')
  "
  ```

#### Task 18.6: Wire board to planner
- **File**: `controltower/planner.py`
- **Change**: Complex tasks trigger board convening before planning
- **Validation**:
  ```bash
  python -c "
  from controltower.planner import Planner
  p = Planner()
  # Complex task should convene board
  "
  ```

### Sprint 18 Complete When:
- [ ] Board composition rules exist
- [ ] Board can convene appropriate members for task type
- [ ] Contributions follow structured format
- [ ] Plan synthesis combines board input
- [ ] Mayor validates feasibility

---

### SPRINT 19: Training Ground
**Goal:** Agents can propose personality improvements, humans approve.
**Demo:** Agent proposes new pattern, lands in training/proposals/, gets approved.

#### Task 19.1: Create training directory structure
- **File**: `training/` directory (new)
- **Change**: Create proposals/, graduated/, rejected/ subdirs
- **Validation**:
  ```bash
  test -d training/proposals && test -d training/graduated && test -d training/rejected
  ```

#### Task 19.2: Create proposal format
- **File**: `training/PROPOSAL_FORMAT.md` (new)
- **Change**: Template for personality change proposals
- **Validation**:
  ```bash
  grep -q "Evidence" training/PROPOSAL_FORMAT.md
  ```

#### Task 19.3: Create proposal submission logic
- **File**: `training/submit.py` (new)
- **Change**: Agent submits proposal, lands in proposals/
- **Validation**:
  ```bash
  python -c "
  from training.submit import submit_proposal
  result = submit_proposal('factory', 'Add retry pattern', evidence=[...])
  print(f'Submitted: {result.path}')
  "
  ```

#### Task 19.4: Integrate with charter evolution
- **File**: `controltower/charter_evolution.py`
- **Change**: Auto-detected patterns become proposals
- **Validation**: Pattern detection creates proposal file

#### Task 19.5: Add override tracking for adaptive blocking
- **File**: `core/enforcement.py`
- **Change**: Track human overrides, demote after 3x
- **Validation**:
  ```bash
  python -c "
  from core.enforcement import Enforcer
  e = Enforcer()
  e.record_override('behavior_x')
  e.record_override('behavior_x')
  e.record_override('behavior_x')
  print(f'Priority: {e.get_priority(\"behavior_x\")}')  # Should be 'warning'
  "
  ```

#### Task 19.6: Add approval workflow
- **File**: `training/approve.py` (new)
- **Change**: Move approved proposals to graduated/, apply to CHARTER
- **Validation**:
  ```bash
  python -c "
  from training.approve import approve_proposal
  result = approve_proposal('training/proposals/factory_2026-02-03_retry.md')
  print(f'Graduated: {result.graduated_path}')
  "
  ```

### Sprint 19 Complete When:
- [ ] Training directory structure exists
- [ ] Agents can submit proposals
- [ ] Override tracking demotes critical → warning → safe
- [ ] Approved proposals graduate and apply

---

### SPRINT 20: Droid Integration
**Goal:** Personality specs work for standalone droids outside Paradise City.
**Demo:** Droid loads role spec, operates without PC infrastructure.

#### Task 20.1: Package personalities as standalone
- **File**: `personalities/standalone.py` (new)
- **Change**: Load personalities without PC dependencies
- **Validation**:
  ```bash
  python -c "
  from personalities.standalone import load_for_droid
  spec = load_for_droid('senior-engineer')
  print(spec.to_system_prompt())
  "
  ```

#### Task 20.2: Create droid CHARTER template
- **File**: `personalities/droid_template.md` (new)
- **Change**: Template for droid-specific configs
- **Validation**: Template exists with all required sections

#### Task 20.3: Document droid loading
- **File**: `docs/DROID_INTEGRATION.md` (new)
- **Change**: How droids load and apply personality specs
- **Validation**: Docs exist

#### Task 20.4: Test standalone role loading
- **Validation**:
  ```bash
  python -c "
  from personalities.standalone import load_for_droid
  spec = load_for_droid('researcher')
  assert len(spec.behaviors) > 0
  print('Standalone loading works')
  "
  ```

#### Task 20.5: Test droid reporting to PC board
- **Validation**:
  ```bash
  python -c "
  from personalities.standalone import DroidBoardClient
  client = DroidBoardClient('http://pc-server:8000')
  contribution = client.contribute('task-123', {...})
  print('Remote board participation works')
  "
  ```

### Sprint 20 Complete When:
- [ ] Personalities load without PC dependencies
- [ ] Droid template exists
- [ ] Documentation complete
- [ ] Standalone tests pass
- [ ] Remote board participation possible

---

## Swarm Execution Strategy (Sprints 15-20)

### Parallel Work Streams (Git Worktrees)

```
main (Sprints 1-14 complete)
    ├── stream-a/personality-schema  ← Sprint 15 (core/schemas/, immigration/charter_v2.py)
    ├── stream-b/role-library        ← Sprint 16 (personalities/roles/)
    ├── stream-c/annex-charters      ← Sprint 17 (*/CHARTER.md files)
    └── stream-d/docs                ← Docs only (docs/)
```

### Wave Analysis

**Wave 1 (Parallel - No Dependencies)**

| Task | File Lock | Agent Type |
|------|-----------|------------|
| 15.1 PersonalitySpec dataclass | `core/schemas/personality_spec.py` | senior-engineer |
| 15.4 Base patterns library | `core/patterns/base.md` | researcher |
| 16.1 Senior Engineer spec | `personalities/roles/senior-engineer.md` | senior-engineer |
| 16.2 Marketing spec | `personalities/roles/marketing.md` | marketing |
| 16.3 Sales spec | `personalities/roles/sales.md` | sales |
| 16.4 Frontend/Design spec | `personalities/roles/frontend-design.md` | frontend-design |
| 16.5 Researcher spec | `personalities/roles/researcher.md` | researcher |
| 16.6 Product spec | `personalities/roles/product.md` | product |
| 16.7 Finance spec | `personalities/roles/finance.md` | finance |

**Wave 2 (Depends on Wave 1: schema exists)**

| Task | File Lock | Depends On |
|------|-----------|------------|
| 15.2 Enhanced charter parser | `immigration/charter_v2.py` | 15.1 |
| 15.3 Spec format docs | `docs/PERSONALITY_SPEC_FORMAT.md` | 15.1 |
| 15.5 Enforcement logic | `core/enforcement.py` | 15.1 |
| 16.8 Role loader | `personalities/loader.py` | 16.1-16.7 |

**Wave 3 (Depends on Wave 2: parser exists)**

| Task | File Lock | Depends On |
|------|-----------|------------|
| 17.1 Control Tower CHARTER | `controltower/CHARTER.md` | 15.2 |
| 17.2 Factory CHARTER | `factory/CHARTER.md` | 15.2 |
| 17.3 Immigration CHARTER | `immigration/CHARTER.md` | 15.2 |
| 17.4 Test Track CHARTER | `testtrack/CHARTER.md` | 15.2 |
| 17.5 Memory CHARTER | `memory/CHARTER.md` | 15.2 |

**Wave 4 (Depends on Wave 3: charters enhanced)**

| Task | File Lock | Depends On |
|------|-----------|------------|
| 17.6 Update charter loader | `immigration/charter.py` | 17.1-17.5 |
| 18.1 Board composition rules | `controltower/board_rules.yaml` | 16.8, 17.1-17.5 |
| 18.2-18.6 Board implementation | `controltower/board.py` | 18.1 |

**Wave 5 (Depends on Wave 4: board exists)**

| Task | File Lock | Depends On |
|------|-----------|------------|
| 19.1-19.6 Training Ground | `training/` | 15.5, 18.* |
| 20.1-20.5 Droid Integration | `personalities/standalone.py` | 16.8 |

### Dependency Graph

```
Wave 1 (9 tasks parallel):
  15.1 ──┬──→ 15.2 ──→ 17.1-17.5 ──→ 17.6 ──→ 18.* ──→ 19.*
  15.4 ──┤          (5 parallel)      │
  16.1 ──┼──→ 16.8 ────────────────────┴──→ 18.1
  16.2 ──┤                                      │
  16.3 ──┤                                      ↓
  16.4 ──┤                               20.1-20.5
  16.5 ──┤
  16.6 ──┤
  16.7 ──┘
```

### Git Worktree Commands

```bash
# From paradise-city directory (after Sprint 14 complete)
git checkout -b personality-specs/main

# Create parallel worktrees
git worktree add ~/DEV/paradise-city-schema personality-specs/schema
git worktree add ~/DEV/paradise-city-roles personality-specs/roles
git worktree add ~/DEV/paradise-city-charters personality-specs/charters
git worktree add ~/DEV/paradise-city-board personality-specs/board

# Assign to agents:
# - schema worktree: Tasks 15.1, 15.2, 15.3, 15.5
# - roles worktree: Tasks 16.1-16.8
# - charters worktree: Tasks 17.1-17.6
# - board worktree: Tasks 18.1-18.6, 19.*, 20.*

# Merge order (respects dependencies):
git checkout personality-specs/main
git merge personality-specs/schema --no-ff -m "feat: personality spec schema"
git merge personality-specs/roles --no-ff -m "feat: role archetype library"
git merge personality-specs/charters --no-ff -m "feat: enhanced building charters"
git merge personality-specs/board --no-ff -m "feat: board of directors protocol"

# Cleanup
git worktree remove ~/DEV/paradise-city-schema
git worktree remove ~/DEV/paradise-city-roles
git worktree remove ~/DEV/paradise-city-charters
git worktree remove ~/DEV/paradise-city-board
```

---

## Sprint Summary (All 20 Sprints)

| Sprint | Goal | Key Deliverable |
|--------|------|-----------------|
| 1 | Governor Integration Foundation | Governor in Control Tower, CLI working |
| 2 | Work Registry | Conflict detection prevents parallel waste |
| 3 | Wire Factory to Governor | Cost tracking on main execution path |
| 4 | Wire Remaining Buildings | All token-burning buildings tracked |
| 5 | Factory Rename (Phase 1) | Factory structure, shim |
| 6 | Factory Rename (Phase 2) | All imports updated |
| 7 | Street Sweeper Foundation | Quick/Standard sweeps working |
| 8 | Street Sweeper Deep Analysis | Balanced-tier integration for analysis |
| 9 | Street Sweeper Auto-Repair | Powerful-tier reviewed auto-fixes |
| 10 | R&D Unification | Library + Lab merged |
| 11 | Model Router | Tier-based routing (fast/balanced/powerful) |
| 12 | Feedback Loop Closure | Outcomes improve routing |
| 13 | Trust Ladder Integration | Automatic trust adjustment |
| 14 | Cleanup and Documentation | Remove deprecated, update docs |
| **15** | **Personality Spec Schema** | **PersonalitySpec dataclass, parser** |
| **16** | **Role Archetype Library** | **7 role specs (engineer, marketing, etc.)** |
| **17** | **Annex Representative Specs** | **5 building CHARTERs enhanced** |
| **18** | **Board of Directors Protocol** | **Collaborative planning workflow** |
| **19** | **Training Ground** | **Agent self-improvement proposals** |
| **20** | **Droid Integration** | **Standalone personality loading** |

**Total:** 20 sprints, ~131 atomic tasks
**Sprints 15-20:** 36 tasks across 5 waves, ~60% faster with swarm execution

---

**Next:** User review and feedback before any implementation.
