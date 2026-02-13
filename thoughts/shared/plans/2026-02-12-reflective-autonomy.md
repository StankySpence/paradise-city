# Path F: Reflective Autonomy — Implementation Plan

**Created:** 2026-02-12
**Branch:** feat/reflection-agent
**Estimated Effort:** ~1 week (3 phases)
**Status:** READY FOR IMPLEMENTATION

---

## Overview

Synthesized optimal path from 5-option weighted analysis. Combines:
- **Proposal infrastructure** (from Path A) — agents can propose work upward
- **Radar auto-recovery** (from Path B) — trust-gated remediation
- **Reflection agent** (from Path E) — first customer of proposals
- **Policy consolidation** (from Path C) — lightweight JSON config
- **PC-native pragmatism** (from Path D) — skip reaction matrix, skip SQLite policy table

**Explicitly skipped:** Reaction matrix (NTM 80-mode covers it), argumentation/voting (future), recursive self-improvement loops.

---

## Phase 1: Proposal Infrastructure (2 days)

### 1.1 Proposals Table — `controltower/proposals.py`

**New file.** Follows same pattern as `controltower/directives.py`.

```sql
CREATE TABLE IF NOT EXISTS proposals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proposal_id TEXT UNIQUE NOT NULL,
    agent_id TEXT NOT NULL,
    source_building TEXT NOT NULL,
    type TEXT NOT NULL,           -- IMPROVEMENT|FIX|RESEARCH|OPTIMIZATION|ARCHITECTURE
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    implementation_plan TEXT,     -- JSON: phases, files, estimated effort
    priority TEXT DEFAULT 'P2',
    status TEXT NOT NULL DEFAULT 'submitted',  -- SUBMITTED|REVIEWING|APPROVED|REJECTED|IMPLEMENTING|COMPLETED
    trust_level_at_submission INTEGER,
    review_notes TEXT,            -- JSON array of reviewer comments
    reviewed_by TEXT,             -- 'auto' | 'human' | agent_id
    directive_id TEXT,            -- Links to directive if approved
    submitted_at TEXT NOT NULL,
    reviewed_at TEXT,
    completed_at TEXT
);
```

**Indexes:** proposal_id (UNIQUE), status, priority, source_building, agent_id, (status, priority)

**Methods:**
- `submit(agent_id, source_building, type, title, description, plan)` → proposal_id
- `review(proposal_id, decision, notes, reviewer)` → bool
- `approve(proposal_id)` → creates directive via DirectiveIssuer
- `reject(proposal_id, reason)` → updates status
- `pending()` → list of SUBMITTED proposals
- `by_agent(agent_id)` → agent's proposal history
- `stats()` → approval rates, avg time to review

**Auto-approve rules** (checked in `review()`):
- Trust L3 agents: auto-approve P2/P3 proposals
- Trust L2 agents: auto-approve P3 only
- Trust L0/L1: always require human review
- P0/P1: always require human review regardless of trust

### 1.2 Grid Events — `controltower/grid_catalog.py` additions

Add to `ALL_TOPICS`:

```python
"proposal.submitted": [
    _Field("proposal_id", "str", required=True),
    _Field("agent_id", "str", required=True),
    _Field("source_building", "str", required=True),
    _Field("type", "str", required=True),
    _Field("title", "str", required=True),
    _Field("priority", "str", required=True),
],
"proposal.approved": [
    _Field("proposal_id", "str", required=True),
    _Field("directive_id", "str", required=True),
    _Field("reviewed_by", "str", required=True),
],
"proposal.rejected": [
    _Field("proposal_id", "str", required=True),
    _Field("reason", "str", required=True),
    _Field("reviewed_by", "str", required=True),
],
```

Add to `SUBSCRIBER_MAP`:

```python
"proposal.submitted": ["controltower", "postal"],
"proposal.approved": ["factory", "controltower", "memory"],
"proposal.rejected": ["controltower", "memory"],
```

### 1.3 Policy Configuration — `controltower/config/policy.json`

**New file.** Consolidates scattered constants into one runtime-readable config.

```json
{
    "proposals": {
        "auto_approve_rules": {
            "L3": ["P2", "P3"],
            "L2": ["P3"],
            "L1": [],
            "L0": []
        },
        "always_human_review": ["P0", "P1"],
        "max_pending_per_agent": 5,
        "review_timeout_hours": 24,
        "auto_reject_on_timeout": false
    },
    "radar": {
        "scan_interval_seconds": 60,
        "directive_stale_minutes": 10,
        "ticket_stale_hours": 2,
        "heartbeat_stale_minutes": 5,
        "max_auto_retries": 2,
        "remediation_trust_gate": {
            "reissue_directive": "L1",
            "restart_ticket": "L2",
            "auto_archive": "L0"
        }
    },
    "reflection": {
        "max_proposals_per_run": 5,
        "min_confidence_to_propose": 0.7,
        "cooldown_hours": 4
    }
}
```

### 1.4 Control Tower Proposal Reviewer — `controltower/proposal_reviewer.py`

**New file.** Subscribes to `proposal.submitted`, applies policy, routes decision.

```python
class ProposalReviewer:
    """Reviews agent proposals against policy and trust levels."""

    def __init__(self, proposals_db, trust_mgr, policy, grid):
        ...

    async def on_proposal_submitted(self, event: GridEvent):
        """Grid handler for proposal.submitted events."""
        # 1. Load proposal from DB
        # 2. Get agent trust level
        # 3. Check auto-approve rules from policy
        # 4. If auto-approve: approve + create directive + publish
        # 5. If needs review: escalate to Postal for human review
        # 6. Publish decision event

    def _can_auto_approve(self, trust_level: int, priority: str) -> bool:
        """Check policy for auto-approval eligibility."""
        ...
```

### 1.5 CLI — `controltower/proposals.py` CLI section

```bash
python -m controltower.proposals list          # Show pending proposals
python -m controltower.proposals review <id>   # Review a proposal
python -m controltower.proposals approve <id>  # Approve manually
python -m controltower.proposals reject <id> --reason "..."
python -m controltower.proposals stats         # Approval rates
```

---

## Phase 2: Radar Auto-Recovery (1 day)

### 2.1 Remove Placeholder Guards — `controltower/radar.py`

**Lines 346-360:** Replace placeholder logging with actual remediation.

**Stale Directive Remediation (line ~350):**
```python
for directive_id in result.stale_directives:
    try:
        trust_level = self.trust_mgr.get_level(target_building)
        min_trust = TrustLevel(self.policy["radar"]["remediation_trust_gate"]["reissue_directive"])

        if trust_level >= min_trust:
            retries = self._get_retry_count(directive_id)
            if retries < self.policy["radar"]["max_auto_retries"]:
                # Re-issue with priority bump
                new_id = self.directive_issuer.reissue(directive_id, priority_bump=True)
                self._record_retry(directive_id, retries + 1)
                result.actions_taken.append(f"RE-ISSUED: {directive_id} → {new_id}")
                self.grid.publish_sync("radar.remediation.executed", {
                    "type": "reissue_directive",
                    "original_id": directive_id,
                    "new_id": new_id,
                    "retry_count": retries + 1,
                }, "radar")
            else:
                # Max retries exceeded — escalate to human
                self._escalate_to_postal(directive_id, "max_retries_exceeded")
                result.actions_taken.append(f"ESCALATED: {directive_id} (max retries)")
        else:
            result.actions_taken.append(f"ALERT: {directive_id} (trust too low for auto-remediation)")
    except Exception as e:
        self.logger.error(f"Error remediating directive {directive_id}: {e}")
```

**Stale Ticket Remediation (line ~358):**
```python
for ticket_id in result.stale_tickets:
    try:
        trust_level = self.trust_mgr.get_level(ticket_building)
        min_trust = TrustLevel(self.policy["radar"]["remediation_trust_gate"]["restart_ticket"])

        if trust_level >= min_trust:
            retries = self._get_retry_count(ticket_id)
            if retries < self.policy["radar"]["max_auto_retries"]:
                self.orchestrator.restart_ticket(ticket_id)
                self._record_retry(ticket_id, retries + 1)
                result.actions_taken.append(f"RESTARTED: {ticket_id}")
                self.grid.publish_sync("radar.remediation.executed", {
                    "type": "restart_ticket",
                    "ticket_id": ticket_id,
                    "retry_count": retries + 1,
                }, "radar")
            else:
                self._escalate_to_postal(ticket_id, "max_retries_exceeded")
                result.actions_taken.append(f"ESCALATED: {ticket_id} (max retries)")
        else:
            result.actions_taken.append(f"ALERT: {ticket_id} (trust too low)")
    except Exception as e:
        self.logger.error(f"Error remediating ticket {ticket_id}: {e}")
```

### 2.2 New Grid Event — `controltower/grid_catalog.py`

```python
"radar.remediation.executed": [
    _Field("type", "str", required=True),        # reissue_directive | restart_ticket
    _Field("original_id", "str", required=False),
    _Field("new_id", "str", required=False),
    _Field("ticket_id", "str", required=False),
    _Field("retry_count", "int", required=True),
],
```

Subscribers: `["controltower", "memory", "postal"]`

### 2.3 Helper Methods — `controltower/radar.py`

```python
def _get_retry_count(self, entity_id: str) -> int:
    """Get number of auto-retries for an entity from retry tracker."""

def _record_retry(self, entity_id: str, count: int):
    """Record retry attempt for an entity."""

def _escalate_to_postal(self, entity_id: str, reason: str):
    """Send escalation to Postal for human review."""

def _load_policy(self) -> dict:
    """Load radar policy from controltower/config/policy.json."""
```

### 2.4 DirectiveIssuer Addition — `controltower/directives.py`

```python
def reissue(self, directive_id: str, priority_bump: bool = False) -> str:
    """Re-issue a stale directive with optional priority bump.
    Archives original, creates new directive with same description.
    Returns new directive_id.
    """
```

---

## Phase 3: Reflection Agent (2 days)

### 3.1 Swarm Profile — `immigration/swarm_profiles/reflection.json`

```json
{
    "name": "reflection",
    "description": "Analyze Paradise City architecture and propose improvements",
    "provider": "claude-native",
    "budget_limit_dollars": 2.0,
    "agents": [
        {
            "id": "arch-reviewer",
            "role": "Architecture Reviewer",
            "system_prompt": "You are an architecture reviewer for Paradise City. Analyze the codebase structure, identify gaps, dead code, missing integrations, and architectural inconsistencies. Compare against the project's ARCHITECTURE_PLAN.md and CLAUDE.md. Output structured proposals with implementation plans.",
            "ntm_mode": 51,
            "focus": ["architecture", "integration", "consistency"],
            "files_to_read": [
                "CLAUDE.md",
                "ARCHITECTURE_PLAN.md",
                "SUBWAY_MAP.html",
                "INTEGRATION_GUIDE.md"
            ]
        },
        {
            "id": "health-reviewer",
            "role": "Health & Metrics Reviewer",
            "system_prompt": "You are a health and metrics reviewer for Paradise City. Analyze feedback stats, trust levels, recent scan results, and operational health. Identify recurring failures, underperforming agents, and operational bottlenecks. Output structured proposals for fixes and optimizations.",
            "ntm_mode": 52,
            "focus": ["health", "metrics", "feedback", "trust"],
            "data_sources": [
                "controltower/feedback.db",
                "controltower/trust.db",
                "controltower/metrics.db"
            ]
        },
        {
            "id": "code-reviewer",
            "role": "Code Quality Reviewer",
            "system_prompt": "You are a code quality reviewer for Paradise City. Scan for placeholder code (TODOs, 'Would do X' comments), unused imports, dead code paths, missing error handling, and incomplete implementations. Output structured proposals with exact file:line references.",
            "ntm_mode": 53,
            "focus": ["code_quality", "completeness", "dead_code"],
            "scan_patterns": [
                "TODO",
                "FIXME",
                "HACK",
                "Would ",
                "placeholder",
                "not implemented"
            ]
        }
    ],
    "synthesis": {
        "method": "merge_proposals",
        "max_proposals": 5,
        "min_confidence": 0.7,
        "deduplicate": true,
        "prioritize_by": ["impact", "effort_inverse"]
    }
}
```

### 3.2 Reflection Runner — `controltower/reflection.py`

**New file.** Orchestrates reflection runs and submits proposals.

```python
class ReflectionRunner:
    """Runs reflection analysis and submits proposals to Control Tower."""

    def __init__(self, proposals_db, grid, swarm_engine):
        self.proposals = proposals_db
        self.grid = grid
        self.swarm = swarm_engine
        self.policy = self._load_policy()

    async def run(self, scope: str = "full") -> list[str]:
        """Execute reflection and return list of proposal_ids.

        Scopes:
        - full: architecture + health + code quality
        - architecture: structure and integration only
        - health: metrics and operational only
        - code: code quality and completeness only
        """
        # 1. Check cooldown (policy.reflection.cooldown_hours)
        # 2. Run swarm profile 'reflection' (or subset based on scope)
        # 3. Parse agent outputs into structured proposals
        # 4. Deduplicate against existing pending proposals
        # 5. Submit each proposal via proposals_db.submit()
        # 6. Grid publish: proposal.submitted for each
        # 7. Return list of proposal_ids

    def _parse_agent_output(self, output: str) -> list[dict]:
        """Parse agent output into structured proposal dicts."""

    def _deduplicate(self, proposals: list[dict]) -> list[dict]:
        """Remove proposals that duplicate existing pending proposals."""
```

### 3.3 Reflection Charter — `controltower/CHARTER.md` update

Add to Responsibilities section:
```
- Run Reflection analysis (architecture, health, code quality review)
- Submit improvement proposals through proposal system
```

### 3.4 CLI — `controltower/reflection.py` CLI

```bash
python -m controltower.reflection run              # Full reflection
python -m controltower.reflection run --scope arch  # Architecture only
python -m controltower.reflection run --scope health # Health only
python -m controltower.reflection run --scope code  # Code quality only
python -m controltower.reflection status            # Last run info
```

---

## File Change Summary

| Action | File | Phase |
|--------|------|-------|
| **CREATE** | `controltower/proposals.py` | 1 |
| **CREATE** | `controltower/proposal_reviewer.py` | 1 |
| **CREATE** | `controltower/config/policy.json` | 1 |
| **MODIFY** | `controltower/grid_catalog.py` | 1+2 |
| **MODIFY** | `controltower/radar.py` | 2 |
| **MODIFY** | `controltower/directives.py` | 2 |
| **CREATE** | `immigration/swarm_profiles/reflection.json` | 3 |
| **CREATE** | `controltower/reflection.py` | 3 |
| **MODIFY** | `controltower/CHARTER.md` | 3 |

**Total: 5 new files, 4 modified files**

---

## Testing Strategy

| Phase | Test |
|-------|------|
| 1 | `python -m controltower.proposals stats` — DB creates, no errors |
| 1 | Submit test proposal via CLI, verify auto-approve for L3 |
| 1 | Submit P0 proposal, verify it requires human review |
| 2 | `python controltower/radar.py scan` — verify remediation executes |
| 2 | Verify max 2 retries then escalation |
| 3 | `python -m controltower.reflection run --scope code` — find placeholder code |
| 3 | Verify proposals appear in `python -m controltower.proposals list` |
| E2E | Reflection finds gap → submits proposal → auto-approved → directive created |

---

## Success Criteria

After implementation:
1. Agents can submit proposals via `proposals.submit()`
2. Trust-gated auto-approval works per policy.json rules
3. Radar auto-recovers stale work (trust-gated, max 2 retries)
4. Reflection agent runs and produces actionable proposals
5. End-to-end: reflection → proposal → approval → directive flow works
