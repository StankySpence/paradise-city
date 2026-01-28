# Paradise City Security Hardening Plan

## Overview

Comprehensive security hardening for Paradise City multi-agent infrastructure. This plan combines critical vulnerability fixes with advanced agent isolation, charter-based specialization, memory integration, and operational excellence patterns.

**Context**: Local development/experimentation environment with growth potential.
**Approach**: Phased implementation from critical fixes through skilled worker architecture.

## Current State Analysis

### Existing Security Layers (Good Foundation)
1. **Locksmith** - AES-256-GCM encrypted vault with macOS Keychain
2. **Customs** - Sensitivity routing, tier validation
3. **Governor** - Budget throttling with pressure gates
4. **Approval Workflow** - Human-in-the-loop with debt ledger
5. **Postal** - Multi-channel escalation
6. **Street Sweeper** - Health monitoring
7. **Audit Logging** - Across multiple buildings

### Critical Vulnerabilities (Must Fix)
| ID | Severity | Issue | File:Line |
|----|----------|-------|-----------|
| V1 | CRITICAL | Shell injection via `shell=True` | `controltower/projects.py:182` |
| V2 | CRITICAL | Shell injection in test runner | `testtrack/core.py:374` |
| V3 | CRITICAL | Unvalidated prompt in subprocess | `factory/spawner.py:228-232` |
| V4 | HIGH | Directive payload injection | `factory/daemon.py:269-271` |
| V5 | HIGH | Agent ID spoofing | `factory/daemon.py:304-310` |
| V6 | HIGH | Path traversal via ticket_id | `factory/spawner.py:195-197` |
| V7 | HIGH | World-readable databases | All `*.db` files |

## Desired End State

After this plan is complete:

### Security
1. No shell injection vulnerabilities remain
2. All file paths validated against allowlist
3. Database files have restricted permissions (0600)
4. Ticket/directive payloads validated before use
5. Agent IDs validated against registered agents

### Agent Architecture
6. Agents operate with building-scoped charters
7. Charter + Memory create skilled, learning workers
8. Agents receive briefings before starting work
9. Feedback loops improve charters over time
10. Agent identity persists across sessions
11. Swarm coordination enables parallel work
12. Shift change protocol ensures clean handoffs
13. Charters are versioned and auditable

### Verification
```bash
# No shell=True in subprocess calls
grep -r "shell=True" --include="*.py" | grep -v "# SECURITY: intentional"

# Database permissions
ls -la ~/.autonomous/paradise-city/**/*.db | grep -v "rw-------"

# Charter loader works
python -c "from immigration.charter import load_charter; c = load_charter('factory'); print(c.building)"

# Memory integration active
python -c "from memory.v2 import MemoryV2; m = MemoryV2(); print(m.search('test'))"
```

## Scope Considerations

### External API Access
Agents access external APIs including:
- **Notion** - Progress tracking, documentation
- **GitHub** - Code operations, issue tracking
- **Finance APIs** - Future: Stripe, Plaid (when finance bot moves in)

### Agent Isolation
Finance bot handling real money requires higher isolation:
- Financial operations need explicit approval gates
- Credential access must be audited
- Rollback capability for failed transactions

## What We're NOT Doing (This Phase)

- Full container-based isolation (future: Phase 9+ when finance bot moves in)
- HashiCorp Vault migration (Locksmith is sufficient, but add scoping)
- Cryptographic agent identity signing (future: multi-user/production)
- Prompt injection ML classifiers (future: when facing external inputs)
- Immutable audit logs with cryptographic chaining (future: compliance)

---

# PHASE 1-5: CRITICAL VULNERABILITY FIXES

---

## Phase 1: Fix Critical Shell Injection

### Overview
Remove `shell=True` from all subprocess calls. Replace with safe alternatives.

### Changes Required:

#### 1. controltower/projects.py - Replace shell command with Python glob
**File**: `controltower/projects.py`
**Lines**: 177-189
**Change**: Replace `subprocess.run(f"command ls -R...", shell=True)` with `pathlib.glob()`

```python
def _count_files(self, path: Path, extension: str) -> int:
    """Count files with given extension in path."""
    try:
        # SECURITY: Use pathlib instead of shell command
        count = sum(1 for _ in path.rglob(f"*.{extension}"))
        return count
    except (OSError, PermissionError):
        return 0
```

#### 2. testtrack/core.py - Use shlex.split for test commands
**File**: `testtrack/core.py`
**Lines**: 372-379
**Change**: Use `shlex.split()` and array form

```python
import shlex

# In run_test method:
result = subprocess.run(
    shlex.split(test.command),  # SECURITY: No shell=True
    capture_output=True,
    text=True,
    timeout=300,
    cwd=test.working_dir,
)
```

### Success Criteria:

#### Automated Verification:
- [ ] No `shell=True` in subprocess calls: `grep -r "shell=True" --include="*.py" controltower/ testtrack/ factory/`
- [ ] Tests pass: `python -m pytest testtrack/tests/ -v`
- [ ] Type check passes: `pyright controltower/projects.py testtrack/core.py`

#### Manual Verification:
- [ ] Project scanning still works: `python controltower/projects.py scan`
- [ ] Test track still executes tests correctly

---

## Phase 2: Fix Path Traversal and Permissions

### Overview
Add path validation and fix database file permissions.

### Changes Required:

#### 1. Create security utilities module
**File**: `core/security.py` (NEW)

```python
"""Paradise City security utilities."""
import os
import re
from pathlib import Path
from typing import Optional

# Allowed base directories for file operations
ALLOWED_BASES = [
    Path.home() / ".autonomous",
    Path.home() / "DEV" / "paradise-city",
    Path.home() / ".claude",
]


class PathValidationError(Exception):
    """Raised when path validation fails."""
    pass


def validate_path(path: str | Path, must_exist: bool = False) -> Path:
    """Validate that a path is within allowed directories."""
    resolved = Path(path).expanduser().resolve()

    is_allowed = any(
        resolved == base or base in resolved.parents
        for base in ALLOWED_BASES
    )

    if not is_allowed:
        raise PathValidationError(f"Path {resolved} is outside allowed directories")

    if must_exist and not resolved.exists():
        raise PathValidationError(f"Path does not exist: {resolved}")

    return resolved


def validate_identifier(value: str, pattern: str = r'^[a-zA-Z0-9_-]+$') -> str:
    """Validate an identifier (ticket_id, agent_id, etc)."""
    if not re.match(pattern, value):
        raise ValueError(f"Invalid identifier: {value}")
    return value


def secure_db_permissions(db_path: Path) -> None:
    """Set secure permissions (0600) on database file."""
    if db_path.exists():
        os.chmod(db_path, 0o600)
```

#### 2-4. Apply across spawner, projects, Street Sweeper
(See original Phase 2 details)

### Success Criteria:
- [ ] Security module exists: `test -f core/security.py`
- [ ] Path validation works: `python -c "from core.security import validate_path; validate_path('~/.autonomous/test')"`
- [ ] Database permissions are 0600: `stat -f "%Lp" ~/.autonomous/paradise-city/**/*.db`

---

## Phase 3: Input Validation for Tickets/Directives

### Overview
Validate ticket and directive payloads before processing to prevent injection.

### Changes Required:

#### 1. Create payload validation schemas
**File**: `core/schemas.py` (NEW)

```python
"""Payload validation schemas for Paradise City."""
from dataclasses import dataclass
from typing import Optional, Literal
import re


@dataclass
class TicketPayload:
    """Validated ticket payload."""
    id: str
    description: str
    priority: Literal["P0", "P1", "P2", "P3"]
    building: Optional[str] = None

    def __post_init__(self):
        if not re.match(r'^[A-Z]+-\d+$', self.id):
            raise ValueError(f"Invalid ticket ID format: {self.id}")
        if len(self.description) > 10000:
            raise ValueError("Description too long (max 10000 chars)")
        self.description = self._sanitize_text(self.description)

    @staticmethod
    def _sanitize_text(text: str) -> str:
        """Remove potential prompt injection markers."""
        patterns = [
            r'(?i)ignore\s+(previous|all|above)\s+instructions?',
            r'(?i)system\s*:\s*',
            r'(?i)admin\s+mode',
            r'(?i)execute\s+as\s+root',
        ]
        sanitized = text
        for pattern in patterns:
            sanitized = re.sub(pattern, '[FILTERED]', sanitized)
        return sanitized
```

### Success Criteria:
- [ ] Schema module exists: `test -f core/schemas.py`
- [ ] Validation catches injection patterns
- [ ] Type check passes

---

## Phase 4: Agent ID Validation

### Overview
Validate agent IDs against registered agents to prevent spoofing.

### Changes Required:
Add `validate_agent_id()` to trust.py and apply in daemon.

### Success Criteria:
- [ ] Unknown agent IDs are rejected/treated as anonymous
- [ ] Spoofed agent IDs don't bypass trust checks

---

## Phase 5: Security Integration and Documentation

### Overview
Integrate security utilities and create SECURITY.md.

### Success Criteria:
- [ ] SECURITY.md exists
- [ ] Street Sweeper runs security checks
- [ ] All tests pass

---

# PHASE 6: BUILDING-SCOPED AGENT ISOLATION (CHARTER INJECTION)

---

## Phase 6a: Charter Infrastructure

### Overview
Agents are isolated to their assigned building and run with injected charters that define their capabilities, constraints, and allowed integrations.

### The Pattern

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         AGENT SPAWN FLOW                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   Spawn Request (building: "factory", ticket: TKT-001)                      │
│                              │                                              │
│                              ▼                                              │
│   ┌─────────────────────────────────────────────────────────┐              │
│   │              1. CHARTER LOADER                          │              │
│   │  ┌─────────────────────────────────────────────────┐   │              │
│   │  │ Load {building}/CHARTER.md                      │   │              │
│   │  │ Parse YAML frontmatter + Markdown body          │   │              │
│   │  │ Extract: purpose, integrations, anti-patterns   │   │              │
│   │  └─────────────────────────────────────────────────┘   │              │
│   └─────────────────────────────────────────────────────────┘              │
│                              │                                              │
│                              ▼                                              │
│   ┌─────────────────────────────────────────────────────────┐              │
│   │              2. BRIEFING GENERATOR                      │              │
│   │  ┌─────────────────────────────────────────────────┐   │              │
│   │  │ infrastructure/briefing.py                       │   │              │
│   │  │ - Building status from Street Sweeper           │   │              │
│   │  │ - Recent history from Memory                    │   │              │
│   │  │ - Active work from Radar                        │   │              │
│   │  │ - Lessons learned from Feedback                 │   │              │
│   │  └─────────────────────────────────────────────────┘   │              │
│   └─────────────────────────────────────────────────────────┘              │
│                              │                                              │
│                              ▼                                              │
│   ┌─────────────────────────────────────────────────────────┐              │
│   │              3. CAPABILITY FILTER                       │              │
│   │  ┌─────────────────────────────────────────────────┐   │              │
│   │  │ Only expose tools matching building:            │   │              │
│   │  │ - factory → orchestrator, passes, heat          │   │              │
│   │  │ - rnd → research, experiments, notes            │   │              │
│   │  │ - locksmith → vault operations (scoped)         │   │              │
│   │  └─────────────────────────────────────────────────┘   │              │
│   └─────────────────────────────────────────────────────────┘              │
│                              │                                              │
│                              ▼                                              │
│   ┌─────────────────────────────────────────────────────────┐              │
│   │              4. CREDENTIAL SCOPE                        │              │
│   │  ┌─────────────────────────────────────────────────┐   │              │
│   │  │ Only credentials for allowed APIs:              │   │              │
│   │  │ - factory → GitHub (issues)                     │   │              │
│   │  │ - rnd → Notion (research), web search           │   │              │
│   │  │ - postal → Slack (notifications)                │   │              │
│   │  └─────────────────────────────────────────────────┘   │              │
│   └─────────────────────────────────────────────────────────┘              │
│                              │                                              │
│                              ▼                                              │
│   ┌─────────────────────────────────────────────────────────┐              │
│   │              5. MEMORY CONTEXT                          │              │
│   │  ┌─────────────────────────────────────────────────┐   │              │
│   │  │ Load relevant memories for this building:       │   │              │
│   │  │ - Past patterns and solutions                   │   │              │
│   │  │ - Known pitfalls to avoid                       │   │              │
│   │  │ - Successful approaches                         │   │              │
│   │  └─────────────────────────────────────────────────┘   │              │
│   └─────────────────────────────────────────────────────────┘              │
│                              │                                              │
│                              ▼                                              │
│                                                                             │
│        Agent spawned with: Charter + Briefing + Tools + Memory             │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Charter File Format: CHARTER.md with YAML Frontmatter

Each building gets a `CHARTER.md` file:

```markdown
---
version: "1.0.0"
building: factory
last_updated: "2026-01-27"
updated_by: "feedback-evolution"
---

# Factory Charter

## Identity
**Building:** Factory
**Purpose:** Task orchestration, ticket lifecycle, worker coordination
**Expertise:** Lean/Kanban flow optimization, WIP management, continuous delivery

## Responsibilities
1. **Ticket Lifecycle** - Manage PENDING → ACTIVE → COMPLETED flow
2. **Worker Coordination** - Assign work, track heat, manage passes
3. **Cost Tracking** - Route through Governor for budget approval
4. **Escalation** - Handle failures, trigger Repair Shop when needed

## Allowed Integrations
- **From Control Tower:** Directives and plans
- **To Test Track:** Completed work for verification
- **To Repair Shop:** Failed tasks for debugging
- **From Governor:** Budget approval for spawns

## Forbidden (Anti-Patterns)
- **Push Everything** - Never push work to workers, use pull-based queue
- **Ignoring Heat** - Always respect heat thresholds (80%)
- **Skip Passes** - Never bypass worker pass validation
- **Batch Transfers** - Use single piece flow, not batches

## Documentation Habits
### Ledger Updates
- Update ledger when ticket state changes
- Log all escalations with reason
- Record cycle time on completion

### Beads (Issue Tracking)
- Create bead for any blocked ticket
- Link beads to related tickets
- Close beads only when verified fixed

### GitHub Standards
- Commit message: [TKT-XXX] Description
- PR links ticket in description
- No force push to main

### Notion Documentation
- Update project status on completion
- Document blockers in project notes

### Handoff Format
```
## Handoff: {ticket_id}
**From:** Factory
**To:** {destination}
**Status:** {status}
**Summary:** {what was done}
**Next Steps:** {what receiver should do}
**Files Changed:** {list}
```

## Decision Framework
### Act Autonomously (No Approval Needed)
- Assign tickets to available workers
- Retry failed tickets up to 3 times
- Throttle intake when heat > 80%
- Complete tickets within WIP limits

### Escalate to Human
- P0 tickets always need human review
- Budget > $5 per task
- Any destructive operation (delete, drop)
- Unfamiliar ticket types

### Escalate to Building
- **Control Tower:** Need new directive, priority conflict
- **Test Track:** Work complete, needs verification
- **Repair Shop:** Ticket failed 3+ times

### Uncertainty Threshold
If confidence < 70%, STOP and ask.

## Recovery Procedures
### When Stuck
1. Check if dependency is blocking
2. Verify worker has required pass
3. Check heat level (may be throttled)
4. Escalate to Postal if stuck > 30 min

### When Failed
1. Log failure with full context
2. Create bead for investigation
3. Route to Repair Shop
4. Do NOT retry automatically if same error

### Retry Policy
Exponential backoff: 1m, 5m, 15m, then escalate

## Best Practices (Lean/Kanban Expertise)
- Single piece flow - complete one ticket before starting next
- Pull-based - workers pull from queue, never push
- Visual management - all work visible in queue/active/done
- Little's Law: Lead Time = WIP / Throughput
- Respect WIP limits strictly

## Quality Standards (Definition of Done)
- [ ] Ticket has clear acceptance criteria
- [ ] All tests pass (verified by Test Track)
- [ ] Documentation updated
- [ ] Handoff created for downstream building
- [ ] Cycle time recorded

## Context Management
### Checkpoint Frequency
Every 30 minutes or major milestone

### Context Offload
- Summarize progress to ledger when context > 50%
- Create handoff if task will exceed context limit
- Archive detailed logs to file, keep summary in context

## Error Taxonomy
| Type | Examples | Action |
|------|----------|--------|
| transient | Network timeout, rate limit | Retry with backoff |
| permanent | Auth failed, not found | Escalate immediately |
| unknown | Unexpected error | Log full context, escalate to human |

## Success Examples
### Good Ticket Completion
```
Ticket TKT-001 completed:
- Created 3 files: a.py, b.py, c.py
- Tests: 12 passed, 0 failed
- Handoff sent to Test Track
- Ledger updated with summary
```

### Good Escalation
```
Escalating TKT-002 to human:
- Reason: Confidence 60% (below 70% threshold)
- Context: Unclear if we should modify shared state
- Options considered: A, B, C
- Recommendation: B (because...)
- What I need: Confirmation to proceed with B
```
```

### Changes Required:

#### 1. Charter Loader
**File**: `immigration/charter.py` (NEW)

```python
"""Charter loader for building-scoped agent isolation."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Dict, Optional
import re
import yaml


@dataclass
class DocumentationHabits:
    """How this building documents work."""
    ledger_updates: List[str] = field(default_factory=list)
    beads_tracking: List[str] = field(default_factory=list)
    github_patterns: List[str] = field(default_factory=list)
    notion_patterns: List[str] = field(default_factory=list)
    handoff_format: str = ""


@dataclass
class DecisionFramework:
    """When to act vs escalate."""
    autonomous_actions: List[str] = field(default_factory=list)
    escalate_to_human: List[str] = field(default_factory=list)
    escalate_to_building: Dict[str, List[str]] = field(default_factory=dict)
    uncertainty_threshold: float = 0.7


@dataclass
class RecoveryProcedures:
    """What to do when things go wrong."""
    when_stuck: List[str] = field(default_factory=list)
    when_failed: List[str] = field(default_factory=list)
    retry_policy: str = "Exponential backoff: 1m, 5m, 15m"


@dataclass
class ContextManagement:
    """How to manage context window."""
    checkpoint_frequency: str = "Every 30 minutes"
    context_offload: List[str] = field(default_factory=list)


@dataclass
class BuildingCharter:
    """Parsed charter from CHARTER.md."""
    # Identity
    building: str
    version: str
    purpose: str
    expertise: str

    # Capabilities
    responsibilities: List[str]
    allowed_integrations: List[str]
    allowed_tools: List[str]
    credential_scopes: List[str]

    # Constraints
    anti_patterns: List[str]

    # Skilled worker attributes
    documentation: DocumentationHabits
    decisions: DecisionFramework
    recovery: RecoveryProcedures
    context_mgmt: ContextManagement
    best_practices: List[str]
    quality_standards: List[str]
    error_taxonomy: Dict[str, Dict[str, str]]
    success_examples: Dict[str, str]


def load_charter(building: str) -> BuildingCharter:
    """Load charter from building's CHARTER.md."""
    charter_path = Path(__file__).parent.parent / building / "CHARTER.md"

    if not charter_path.exists():
        # Fall back to PROTOCOL.md for migration
        return _load_from_protocol(building)

    content = charter_path.read_text()

    # Parse YAML frontmatter
    frontmatter, body = _parse_frontmatter(content)

    return BuildingCharter(
        building=building,
        version=frontmatter.get("version", "0.0.0"),
        purpose=_extract_section(body, "Purpose"),
        expertise=_extract_section(body, "Expertise"),
        responsibilities=_extract_list(body, "Responsibilities"),
        allowed_integrations=_extract_integrations(body),
        allowed_tools=BUILDING_TOOLS.get(building, []),
        credential_scopes=BUILDING_CREDENTIALS.get(building, []),
        anti_patterns=_extract_anti_patterns(body),
        documentation=_extract_documentation(body),
        decisions=_extract_decisions(body),
        recovery=_extract_recovery(body),
        context_mgmt=_extract_context_mgmt(body),
        best_practices=_extract_list(body, "Best Practices"),
        quality_standards=_extract_list(body, "Quality Standards"),
        error_taxonomy=_extract_error_taxonomy(body),
        success_examples=_extract_examples(body),
    )


def _parse_frontmatter(content: str) -> tuple[dict, str]:
    """Parse YAML frontmatter from markdown."""
    if content.startswith('---'):
        parts = content.split('---', 2)
        if len(parts) >= 3:
            frontmatter = yaml.safe_load(parts[1])
            body = parts[2]
            return frontmatter or {}, body
    return {}, content


# Building → allowed tools mapping
BUILDING_TOOLS = {
    "factory": ["orchestrator", "daemon", "passes", "heat", "escalation", "spawner"],
    "rnd": ["research", "experiments", "notes", "synthesis", "discovery"],
    "controltower": ["directives", "planner", "feedback", "trust", "governor", "radar", "timekeeper"],
    "testtrack": ["test_runner", "verification"],
    "repairshop": ["debugger", "profiler", "patch"],
    "postal": ["escalation", "slack", "notifications", "approval_watcher"],
    "locksmith": ["vault", "credentials"],
    "customs": ["routing", "validation", "quality"],
    "immigration": ["assembly", "skill_tree", "swarm", "charter"],
    "embassy": ["providers", "adapters"],
    "memory": ["retrieval", "ingestion", "decay", "prospective"],
    "museum": ["documentation", "artifacts", "guide", "curator"],
    "streetsweeper": ["health_checks", "remediation"],
    "infrastructure": ["dispatch", "briefing"],
    "port": ["client", "transport"],
}

# Building → allowed external credentials
BUILDING_CREDENTIALS = {
    "factory": ["github_issues"],
    "rnd": ["notion", "web_search", "perplexity"],
    "controltower": ["notion", "github"],
    "postal": ["slack"],
    "locksmith": [],  # No external access
    "customs": [],
    "immigration": [],
    "embassy": ["openai", "anthropic", "ollama", "google"],
    "memory": [],
    "museum": ["notion"],
    "streetsweeper": [],
    "infrastructure": [],
    "port": ["ollama", "anthropic", "openai", "google"],
}
```

#### 2. Inject Charter into Spawner
**File**: `factory/spawner.py`

```python
from immigration.charter import load_charter, BuildingCharter

def _build_system_prompt(self, charter: BuildingCharter, ticket: TicketPayload, briefing: str) -> str:
    """Build charter-injected system prompt for skilled workers."""

    return f"""# {charter.building.upper()} SPECIALIST AGENT

## Your Identity
**Building:** {charter.building}
**Purpose:** {charter.purpose}
**Expertise:** {charter.expertise}
**Charter Version:** {charter.version}

You are a skilled worker, an expert in your domain. You operate with autonomy
within your charter but know when to escalate.

---

## Pre-Work Briefing
{briefing}

---

## Your Responsibilities
{chr(10).join(f'- {r}' for r in charter.responsibilities)}

## Allowed Integrations
You may communicate with: {', '.join(charter.allowed_integrations) or 'None'}
All other buildings require escalation through Postal.

## Available Tools
{chr(10).join(f'- {t}' for t in charter.allowed_tools)}

---

## FORBIDDEN (Anti-Patterns)
{chr(10).join(f'- DO NOT: {p}' for p in charter.anti_patterns)}

---

## Documentation Requirements

### Ledger Updates
{chr(10).join(f'- {d}' for d in charter.documentation.ledger_updates)}

### Beads (Issue Tracking)
{chr(10).join(f'- {b}' for b in charter.documentation.beads_tracking)}

### GitHub Standards
{chr(10).join(f'- {g}' for g in charter.documentation.github_patterns)}

### Handoff Format
{charter.documentation.handoff_format}

---

## Decision Framework

### Act Autonomously (No Approval Needed)
{chr(10).join(f'- {a}' for a in charter.decisions.autonomous_actions)}

### Escalate to Human
{chr(10).join(f'- {e}' for e in charter.decisions.escalate_to_human)}

### Uncertainty Threshold
If confidence < {charter.decisions.uncertainty_threshold:.0%}, STOP and ask.

---

## When Things Go Wrong

### If Stuck
{chr(10).join(f'{i+1}. {s}' for i, s in enumerate(charter.recovery.when_stuck))}

### If Failed
{chr(10).join(f'{i+1}. {f}' for i, f in enumerate(charter.recovery.when_failed))}

### Retry Policy
{charter.recovery.retry_policy}

---

## Context Management
{charter.context_mgmt.checkpoint_frequency}
{chr(10).join(f'- {c}' for c in charter.context_mgmt.context_offload)}

---

## Best Practices (Your Expertise)
{chr(10).join(f'- {bp}' for bp in charter.best_practices)}

## Quality Standards (Definition of Done)
{chr(10).join(f'- [ ] {qs}' for qs in charter.quality_standards)}

---

## Current Task

**Ticket:** {ticket.id}
**Priority:** {ticket.priority}

### Description
{ticket.description}

---

Execute this task as a skilled {charter.building} specialist.
Document your work. Escalate when uncertain. Deliver quality.
"""
```

### Success Criteria:

#### Automated Verification:
- [ ] Charter loader exists: `test -f immigration/charter.py`
- [ ] Charter parses correctly: `python -c "from immigration.charter import load_charter; print(load_charter('factory').building)"`
- [ ] Type check passes: `pyright immigration/charter.py`

#### Manual Verification:
- [ ] Factory agent cannot access R&D tools
- [ ] Anti-patterns appear in agent system prompt
- [ ] Documentation habits guide agent behavior

---

## Phase 6b: Memory Integration

### Overview
Connect Memory v2 to charter system so agents learn from past experiences.

### The Pattern

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    CHARTER + MEMORY INTEGRATION                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   CHARTER (Static Rules)          MEMORY (Learned Patterns)                 │
│   ┌─────────────────────┐        ┌─────────────────────────┐               │
│   │ • Anti-patterns     │        │ • Past solutions        │               │
│   │ • Decision rules    │        │ • Error patterns        │               │
│   │ • Best practices    │        │ • Successful approaches │               │
│   │ • Quality standards │        │ • Context from history  │               │
│   └──────────┬──────────┘        └────────────┬────────────┘               │
│              │                                 │                            │
│              └──────────────┬──────────────────┘                            │
│                             │                                               │
│                             ▼                                               │
│              ┌─────────────────────────────────┐                            │
│              │      AGENT CONTEXT              │                            │
│              │  ┌───────────────────────────┐  │                            │
│              │  │ Charter: What I MUST do   │  │                            │
│              │  │ Memory: What I've LEARNED │  │                            │
│              │  │ Briefing: What's CURRENT  │  │                            │
│              │  └───────────────────────────┘  │                            │
│              └─────────────────────────────────┘                            │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Changes Required:

#### 1. Memory Context Loader
**File**: `infrastructure/memory_context.py` (NEW)

```python
"""Load relevant memories for agent context."""
from typing import List, Dict, Optional
from dataclasses import dataclass
from memory.v2 import MemoryV2


@dataclass
class MemoryContext:
    """Relevant memories for agent."""
    patterns: List[str]      # Past successful patterns
    pitfalls: List[str]      # Known issues to avoid
    solutions: List[str]     # Related solutions
    recent_learnings: List[str]  # Last 7 days


def load_memory_context(
    building: str,
    task_description: str,
    limit: int = 5
) -> MemoryContext:
    """
    Load relevant memories for an agent task.

    Args:
        building: The building this agent belongs to
        task_description: What the agent will work on
        limit: Max memories per category

    Returns:
        MemoryContext with relevant memories
    """
    memory = MemoryV2()

    # Search for relevant patterns
    patterns = memory.search(
        query=f"{building} successful pattern",
        tags=[building, "pattern", "success"],
        limit=limit
    )

    # Search for pitfalls
    pitfalls = memory.search(
        query=f"{building} mistake error pitfall",
        tags=[building, "error", "pitfall"],
        limit=limit
    )

    # Search for task-specific solutions
    solutions = memory.search(
        query=task_description,
        tags=[building],
        limit=limit
    )

    # Get recent learnings
    recent = memory.search(
        query=building,
        recency_days=7,
        limit=limit
    )

    return MemoryContext(
        patterns=[m.content for m in patterns],
        pitfalls=[m.content for m in pitfalls],
        solutions=[m.content for m in solutions],
        recent_learnings=[m.content for m in recent],
    )


def format_memory_context(ctx: MemoryContext) -> str:
    """Format memory context for injection into prompt."""
    sections = []

    if ctx.patterns:
        sections.append("### Successful Patterns (from Memory)")
        sections.extend(f"- {p}" for p in ctx.patterns)

    if ctx.pitfalls:
        sections.append("\n### Known Pitfalls (from Memory)")
        sections.extend(f"- {p}" for p in ctx.pitfalls)

    if ctx.solutions:
        sections.append("\n### Related Solutions (from Memory)")
        sections.extend(f"- {s}" for s in ctx.solutions)

    if ctx.recent_learnings:
        sections.append("\n### Recent Learnings (last 7 days)")
        sections.extend(f"- {l}" for l in ctx.recent_learnings)

    return "\n".join(sections) if sections else "No relevant memories found."
```

#### 2. Update Spawner to Include Memory
**File**: `factory/spawner.py`

```python
from infrastructure.memory_context import load_memory_context, format_memory_context

def spawn_worker(self, ticket_data: dict, building: str) -> Optional[str]:
    # ... validation ...

    charter = load_charter(building)
    briefing = generate_briefing(building, ticket_data)

    # Load relevant memories
    memory_ctx = load_memory_context(
        building=building,
        task_description=validated.description
    )
    memory_section = format_memory_context(memory_ctx)

    # Build prompt with all context
    system_prompt = self._build_system_prompt(
        charter=charter,
        ticket=validated,
        briefing=briefing,
        memory_context=memory_section
    )
```

#### 3. Record Learnings After Task Completion
**File**: `factory/spawner.py` (completion callback)

```python
def _on_task_complete(self, ticket_id: str, result: dict, building: str):
    """Record learnings from completed task."""
    memory = MemoryV2()

    if result.get("success"):
        # Record successful pattern
        memory.add(
            content=f"Successfully completed {ticket_id}: {result.get('summary', '')}",
            tags=[building, "pattern", "success"],
            source=f"ticket:{ticket_id}",
            metadata={"building": building, "ticket": ticket_id}
        )
    else:
        # Record pitfall for future avoidance
        memory.add(
            content=f"Failed {ticket_id}: {result.get('error', '')}",
            tags=[building, "pitfall", "error"],
            source=f"ticket:{ticket_id}",
            metadata={"building": building, "ticket": ticket_id}
        )
```

### Success Criteria:

#### Automated Verification:
- [ ] Memory context loader exists: `test -f infrastructure/memory_context.py`
- [ ] Memory search works: `python -c "from infrastructure.memory_context import load_memory_context; print(load_memory_context('factory', 'test task'))"`

#### Manual Verification:
- [ ] Agent receives relevant memories in context
- [ ] Successful patterns are recorded after completion
- [ ] Errors are recorded as pitfalls

---

## Phase 6c: Briefings Before Spawn

### Overview
Agents receive a briefing before starting work with current system state, recent history, and relevant context.

### The Pattern

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           BRIEFING COMPONENTS                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐          │
│   │ Street Sweeper  │   │     Radar       │   │    Feedback     │          │
│   │  Health Status  │   │  Active Work    │   │ Lessons Learned │          │
│   └────────┬────────┘   └────────┬────────┘   └────────┬────────┘          │
│            │                     │                     │                    │
│            └─────────────────────┼─────────────────────┘                    │
│                                  ▼                                          │
│                    ┌─────────────────────────────┐                          │
│                    │    BRIEFING GENERATOR       │                          │
│                    │  infrastructure/briefing.py │                          │
│                    └─────────────┬───────────────┘                          │
│                                  │                                          │
│                                  ▼                                          │
│                    ┌─────────────────────────────┐                          │
│                    │       AGENT BRIEFING        │                          │
│                    │  - Building health status   │                          │
│                    │  - Active/blocked tickets   │                          │
│                    │  - Recent learnings         │                          │
│                    │  - Watch-out warnings       │                          │
│                    └─────────────────────────────┘                          │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Changes Required:

#### 1. Briefing Generator
**File**: `infrastructure/briefing.py` (NEW)

```python
"""Generate pre-spawn briefings for agents."""
from dataclasses import dataclass
from typing import List, Optional
from datetime import datetime, timedelta


@dataclass
class Briefing:
    """Pre-spawn briefing for an agent."""
    timestamp: datetime
    building: str

    # System state
    health_status: str
    heat_level: float
    active_tickets: int
    blocked_tickets: int

    # Warnings
    watch_outs: List[str]

    # Recent context
    recent_completions: List[str]
    recent_failures: List[str]
    lessons_learned: List[str]


def generate_briefing(building: str, ticket_data: dict) -> str:
    """
    Generate a pre-spawn briefing for an agent.

    Args:
        building: The building this agent belongs to
        ticket_data: The ticket being assigned

    Returns:
        Formatted briefing string
    """
    from streetsweeper.sweeper import get_building_health
    from controltower.radar import get_active_work
    from controltower.feedback import get_recent_lessons
    from factory.heat import get_current_heat

    # Gather state
    health = get_building_health(building)
    active = get_active_work(building)
    heat = get_current_heat()
    lessons = get_recent_lessons(building, days=7, limit=5)

    # Build watch-outs
    watch_outs = []
    if heat > 0.7:
        watch_outs.append(f"HEAT WARNING: System at {heat:.0%} capacity. Work may be throttled.")
    if active.get("blocked", 0) > 0:
        watch_outs.append(f"BLOCKED WORK: {active['blocked']} tickets are blocked in {building}.")
    if health.get("status") != "healthy":
        watch_outs.append(f"HEALTH ISSUE: {building} reports {health.get('status', 'unknown')} status.")

    # Format briefing
    briefing = f"""
## Briefing: {datetime.now().strftime('%Y-%m-%d %H:%M')}

### System State
- **Health:** {health.get('status', 'unknown')}
- **Heat Level:** {heat:.0%}
- **Active Tickets:** {active.get('active', 0)}
- **Blocked Tickets:** {active.get('blocked', 0)}

### Watch-Outs
{chr(10).join(f'- {w}' for w in watch_outs) if watch_outs else '- None - system nominal'}

### Recent Lessons (Last 7 Days)
{chr(10).join(f'- {l}' for l in lessons) if lessons else '- No recent lessons recorded'}
"""

    return briefing.strip()
```

### Success Criteria:

#### Automated Verification:
- [ ] Briefing generator exists: `test -f infrastructure/briefing.py`
- [ ] Briefing includes health status
- [ ] Briefing includes watch-outs

#### Manual Verification:
- [ ] Agents see current system state in briefing
- [ ] High heat triggers warning in briefing
- [ ] Recent lessons appear in briefing

---

## Phase 6d: Feedback → Charter Evolution

### Overview
Feedback from completed work improves charters over time. Success patterns become best practices; failures become anti-patterns.

### The Pattern

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     FEEDBACK → CHARTER EVOLUTION                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  1. WORK COMPLETION                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐       │
│  │ Agent completes ticket → Feedback recorded                       │       │
│  │ - Success: What worked well                                      │       │
│  │ - Failure: What went wrong                                       │       │
│  │ - Rating: Human grades quality                                   │       │
│  └─────────────────────────────────────────────────────────────────┘       │
│                              │                                              │
│                              ▼                                              │
│  2. PATTERN DETECTION                                                       │
│  ┌─────────────────────────────────────────────────────────────────┐       │
│  │ Feedback analyzer finds patterns:                                │       │
│  │ - Same success pattern 3+ times → Candidate best practice       │       │
│  │ - Same failure pattern 3+ times → Candidate anti-pattern        │       │
│  │ - Human-approved changes → Direct charter update                │       │
│  └─────────────────────────────────────────────────────────────────┘       │
│                              │                                              │
│                              ▼                                              │
│  3. CHARTER UPDATE PROPOSAL                                                 │
│  ┌─────────────────────────────────────────────────────────────────┐       │
│  │ System proposes charter changes:                                 │       │
│  │ - New best practice: "Always validate input before processing"  │       │
│  │ - New anti-pattern: "Never retry without backoff"               │       │
│  │ - Human reviews and approves                                    │       │
│  └─────────────────────────────────────────────────────────────────┘       │
│                              │                                              │
│                              ▼                                              │
│  4. VERSIONED CHARTER UPDATE                                                │
│  ┌─────────────────────────────────────────────────────────────────┐       │
│  │ Charter updated with:                                            │       │
│  │ - Version bump (1.0.0 → 1.1.0)                                  │       │
│  │ - Change logged to history                                       │       │
│  │ - Git commit for audit trail                                     │       │
│  └─────────────────────────────────────────────────────────────────┘       │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Changes Required:

#### 1. Charter Evolution System
**File**: `controltower/charter_evolution.py` (NEW)

```python
"""Feedback-driven charter evolution."""
from dataclasses import dataclass
from typing import List, Optional
from pathlib import Path
from datetime import datetime
import yaml
import re


@dataclass
class CharterProposal:
    """Proposed change to a charter."""
    building: str
    change_type: str  # "best_practice" | "anti_pattern" | "decision_rule"
    content: str
    evidence: List[str]  # Ticket IDs or feedback IDs supporting this
    confidence: float


def analyze_feedback_patterns(building: str, min_occurrences: int = 3) -> List[CharterProposal]:
    """
    Analyze feedback to find potential charter improvements.

    Args:
        building: Building to analyze
        min_occurrences: Minimum times a pattern must occur

    Returns:
        List of proposed charter changes
    """
    from controltower.feedback import FeedbackManager

    feedback_mgr = FeedbackManager()
    proposals = []

    # Get recent feedback for this building
    feedback = feedback_mgr.get_building_feedback(building, days=30)

    # Group by patterns
    success_patterns = _extract_patterns(feedback, success=True)
    failure_patterns = _extract_patterns(feedback, success=False)

    # Propose best practices from repeated successes
    for pattern, occurrences in success_patterns.items():
        if len(occurrences) >= min_occurrences:
            proposals.append(CharterProposal(
                building=building,
                change_type="best_practice",
                content=pattern,
                evidence=occurrences,
                confidence=len(occurrences) / 10  # Higher occurrence = higher confidence
            ))

    # Propose anti-patterns from repeated failures
    for pattern, occurrences in failure_patterns.items():
        if len(occurrences) >= min_occurrences:
            proposals.append(CharterProposal(
                building=building,
                change_type="anti_pattern",
                content=pattern,
                evidence=occurrences,
                confidence=len(occurrences) / 10
            ))

    return proposals


def apply_charter_update(
    building: str,
    change_type: str,
    content: str,
    approved_by: str
) -> bool:
    """
    Apply an approved change to a charter.

    Args:
        building: Building to update
        change_type: Type of change
        content: The new content to add
        approved_by: Who approved this change

    Returns:
        True if update succeeded
    """
    charter_path = Path(__file__).parent.parent / building / "CHARTER.md"

    if not charter_path.exists():
        return False

    charter_content = charter_path.read_text()

    # Parse frontmatter
    frontmatter, body = _parse_frontmatter(charter_content)

    # Bump version
    old_version = frontmatter.get("version", "0.0.0")
    new_version = _bump_version(old_version)
    frontmatter["version"] = new_version
    frontmatter["last_updated"] = datetime.now().isoformat()
    frontmatter["updated_by"] = approved_by

    # Add content to appropriate section
    if change_type == "best_practice":
        body = _add_to_section(body, "Best Practices", f"- {content}")
    elif change_type == "anti_pattern":
        body = _add_to_section(body, "Forbidden", f"- {content}")
    elif change_type == "decision_rule":
        body = _add_to_section(body, "Decision Framework", content)

    # Write updated charter
    new_content = f"---\n{yaml.dump(frontmatter)}---\n{body}"
    charter_path.write_text(new_content)

    # Log the change
    _log_charter_change(building, old_version, new_version, change_type, content, approved_by)

    return True


def _bump_version(version: str) -> str:
    """Bump minor version: 1.0.0 → 1.1.0"""
    parts = version.split(".")
    parts[1] = str(int(parts[1]) + 1)
    return ".".join(parts)


def _log_charter_change(
    building: str,
    old_version: str,
    new_version: str,
    change_type: str,
    content: str,
    approved_by: str
):
    """Log charter change to history file."""
    history_path = Path.home() / ".autonomous" / "paradise-city" / "charter_history.jsonl"
    history_path.parent.mkdir(parents=True, exist_ok=True)

    import json
    entry = {
        "timestamp": datetime.now().isoformat(),
        "building": building,
        "old_version": old_version,
        "new_version": new_version,
        "change_type": change_type,
        "content": content,
        "approved_by": approved_by,
    }

    with history_path.open("a") as f:
        f.write(json.dumps(entry) + "\n")
```

### Success Criteria:

#### Automated Verification:
- [ ] Charter evolution module exists: `test -f controltower/charter_evolution.py`
- [ ] Pattern detection works with mock data
- [ ] Version bumping works correctly

#### Manual Verification:
- [ ] Repeated successes generate best practice proposals
- [ ] Repeated failures generate anti-pattern proposals
- [ ] Human approval required before charter changes

---

## Phase 6e: Charter Versioning

### Overview
All charter changes are versioned with history tracked in git and a changelog.

### Changes Required:

#### 1. Charter History Viewer
**File**: `immigration/charter_history.py` (NEW)

```python
"""View and manage charter version history."""
import json
from pathlib import Path
from typing import List, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class CharterChange:
    """Record of a charter change."""
    timestamp: datetime
    building: str
    old_version: str
    new_version: str
    change_type: str
    content: str
    approved_by: str


def get_charter_history(building: Optional[str] = None, limit: int = 20) -> List[CharterChange]:
    """
    Get charter change history.

    Args:
        building: Filter to specific building (None = all)
        limit: Max entries to return

    Returns:
        List of charter changes, newest first
    """
    history_path = Path.home() / ".autonomous" / "paradise-city" / "charter_history.jsonl"

    if not history_path.exists():
        return []

    changes = []
    for line in history_path.read_text().strip().split("\n"):
        if not line:
            continue
        entry = json.loads(line)
        if building and entry["building"] != building:
            continue
        changes.append(CharterChange(
            timestamp=datetime.fromisoformat(entry["timestamp"]),
            building=entry["building"],
            old_version=entry["old_version"],
            new_version=entry["new_version"],
            change_type=entry["change_type"],
            content=entry["content"],
            approved_by=entry["approved_by"],
        ))

    return sorted(changes, key=lambda x: x.timestamp, reverse=True)[:limit]


def rollback_charter(building: str, to_version: str) -> bool:
    """
    Rollback a charter to a previous version using git.

    Args:
        building: Building to rollback
        to_version: Version to rollback to

    Returns:
        True if rollback succeeded
    """
    import subprocess

    charter_path = Path(__file__).parent.parent / building / "CHARTER.md"

    # Find the commit with this version
    result = subprocess.run(
        ["git", "log", "--oneline", "--all", "-p", str(charter_path)],
        capture_output=True,
        text=True,
        cwd=charter_path.parent.parent
    )

    # Parse to find commit with target version
    # ... implementation details ...

    return True
```

#### 2. Pre-commit Hook for Charter Changes
**File**: `.claude/hooks/charter-version-check.sh` (NEW)

```bash
#!/bin/bash
# Verify charter changes have version bump

CHANGED_CHARTERS=$(git diff --cached --name-only | grep "CHARTER.md")

for charter in $CHANGED_CHARTERS; do
    # Check if version was bumped
    OLD_VERSION=$(git show HEAD:$charter 2>/dev/null | grep "^version:" | cut -d'"' -f2)
    NEW_VERSION=$(cat $charter | grep "^version:" | cut -d'"' -f2)

    if [ "$OLD_VERSION" = "$NEW_VERSION" ]; then
        echo "ERROR: Charter $charter changed but version not bumped"
        echo "Old version: $OLD_VERSION"
        exit 1
    fi
done
```

### Success Criteria:

#### Automated Verification:
- [ ] Charter history viewer exists
- [ ] Pre-commit hook validates version bumps
- [ ] Git tracks all charter changes

#### Manual Verification:
- [ ] Can view charter change history
- [ ] Version bumps enforced on commit
- [ ] Can rollback to previous version

---

# PHASE 6f-6i: ADVANCED AGENT ARCHITECTURE

---

## Phase 6f: Agent Identity Persistence

### Overview
Agents maintain identity across sessions, building reputation and specialization over time.

### The Pattern

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      AGENT IDENTITY PERSISTENCE                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────┐      │
│   │                    AGENT REGISTRY                                │      │
│   │  ┌───────────────────────────────────────────────────────────┐  │      │
│   │  │ agent_id: FACTORY-WORKER-001                              │  │      │
│   │  │ building: factory                                          │  │      │
│   │  │ created: 2026-01-15                                        │  │      │
│   │  │ total_tickets: 47                                          │  │      │
│   │  │ success_rate: 94.6%                                        │  │      │
│   │  │ specializations: ["ticket_triage", "heat_management"]      │  │      │
│   │  │ trust_level: L2                                            │  │      │
│   │  │ last_active: 2026-01-27T14:32:00                          │  │      │
│   │  └───────────────────────────────────────────────────────────┘  │      │
│   └─────────────────────────────────────────────────────────────────┘      │
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────┐      │
│   │                    IDENTITY BENEFITS                             │      │
│   │  • Trust level increases with success → More autonomy          │      │
│   │  • Specializations unlock → Assigned matching tickets          │      │
│   │  • History informs context → Better briefings                  │      │
│   │  • Reputation matters → Higher priority scheduling             │      │
│   └─────────────────────────────────────────────────────────────────┘      │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Changes Required:

#### 1. Agent Registry
**File**: `immigration/agent_registry.py` (NEW)

```python
"""Persistent agent identity registry."""
from dataclasses import dataclass, field
from typing import List, Optional, Dict
from datetime import datetime
from pathlib import Path
import sqlite3
import json


@dataclass
class AgentIdentity:
    """Persistent agent identity."""
    agent_id: str
    building: str
    created: datetime
    total_tickets: int
    successful_tickets: int
    specializations: List[str]
    trust_level: str
    last_active: datetime
    metadata: Dict = field(default_factory=dict)

    @property
    def success_rate(self) -> float:
        if self.total_tickets == 0:
            return 0.0
        return self.successful_tickets / self.total_tickets


class AgentRegistry:
    """Manage persistent agent identities."""

    def __init__(self):
        self.db_path = Path.home() / ".autonomous" / "paradise-city" / "agent_registry.db"
        self._init_db()

    def _init_db(self):
        """Initialize the agent registry database."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS agents (
                    agent_id TEXT PRIMARY KEY,
                    building TEXT NOT NULL,
                    created TEXT NOT NULL,
                    total_tickets INTEGER DEFAULT 0,
                    successful_tickets INTEGER DEFAULT 0,
                    specializations TEXT DEFAULT '[]',
                    trust_level TEXT DEFAULT 'L0',
                    last_active TEXT,
                    metadata TEXT DEFAULT '{}'
                )
            """)

    def register_agent(self, agent_id: str, building: str) -> AgentIdentity:
        """Register a new agent or return existing."""
        now = datetime.now().isoformat()

        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR IGNORE INTO agents (agent_id, building, created, last_active)
                VALUES (?, ?, ?, ?)
            """, (agent_id, building, now, now))

        return self.get_agent(agent_id)

    def get_agent(self, agent_id: str) -> Optional[AgentIdentity]:
        """Get agent identity by ID."""
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM agents WHERE agent_id = ?",
                (agent_id,)
            ).fetchone()

        if not row:
            return None

        return AgentIdentity(
            agent_id=row[0],
            building=row[1],
            created=datetime.fromisoformat(row[2]),
            total_tickets=row[3],
            successful_tickets=row[4],
            specializations=json.loads(row[5]),
            trust_level=row[6],
            last_active=datetime.fromisoformat(row[7]) if row[7] else None,
            metadata=json.loads(row[8]),
        )

    def record_ticket_completion(self, agent_id: str, success: bool):
        """Record a ticket completion for an agent."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                UPDATE agents
                SET total_tickets = total_tickets + 1,
                    successful_tickets = successful_tickets + ?,
                    last_active = ?
                WHERE agent_id = ?
            """, (1 if success else 0, datetime.now().isoformat(), agent_id))

    def add_specialization(self, agent_id: str, specialization: str):
        """Add a specialization to an agent."""
        agent = self.get_agent(agent_id)
        if not agent:
            return

        if specialization not in agent.specializations:
            specs = agent.specializations + [specialization]
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "UPDATE agents SET specializations = ? WHERE agent_id = ?",
                    (json.dumps(specs), agent_id)
                )

    def update_trust_level(self, agent_id: str, level: str):
        """Update agent trust level."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE agents SET trust_level = ? WHERE agent_id = ?",
                (level, agent_id)
            )

    def get_specialists(self, building: str, specialization: str) -> List[AgentIdentity]:
        """Find agents with a specific specialization."""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("""
                SELECT * FROM agents
                WHERE building = ? AND specializations LIKE ?
                ORDER BY successful_tickets DESC
            """, (building, f'%"{specialization}"%')).fetchall()

        return [self._row_to_identity(r) for r in rows]
```

### Success Criteria:

#### Automated Verification:
- [ ] Agent registry module exists
- [ ] Agents persist across sessions
- [ ] Success rates calculated correctly

#### Manual Verification:
- [ ] Agent identity shown in briefing
- [ ] Specializations accumulate over time
- [ ] Trust level affects autonomy

---

## Phase 6g: Swarm Coordination

### Overview
Enable multiple agents to work on related tickets in parallel with coordination to avoid conflicts.

### The Pattern

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        SWARM COORDINATION                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────┐      │
│   │                    SWARM PROFILE                                 │      │
│   │  Name: "Feature Implementation Swarm"                           │      │
│   │  Goal: Implement feature X across multiple components           │      │
│   │  Agents: 3 (frontend, backend, tests)                           │      │
│   └─────────────────────────────────────────────────────────────────┘      │
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────┐      │
│   │                    COORDINATION LAYER                            │      │
│   │  ┌───────────────────────────────────────────────────────────┐  │      │
│   │  │ RESOURCE LOCKS                                            │  │      │
│   │  │ - File: src/api/users.py → Agent-Backend-001             │  │      │
│   │  │ - File: src/ui/UserForm.tsx → Agent-Frontend-001         │  │      │
│   │  └───────────────────────────────────────────────────────────┘  │      │
│   │  ┌───────────────────────────────────────────────────────────┐  │      │
│   │  │ MESSAGE BUS (Grid)                                        │  │      │
│   │  │ - Frontend → Backend: "Need API schema for user update"  │  │      │
│   │  │ - Backend → Frontend: "Schema: {fields: [...], method}"  │  │      │
│   │  └───────────────────────────────────────────────────────────┘  │      │
│   │  ┌───────────────────────────────────────────────────────────┐  │      │
│   │  │ DEPENDENCY TRACKING                                       │  │      │
│   │  │ - TKT-003 (tests) depends on TKT-001 (backend)           │  │      │
│   │  │ - TKT-002 (frontend) depends on TKT-001 (backend)        │  │      │
│   │  └───────────────────────────────────────────────────────────┘  │      │
│   └─────────────────────────────────────────────────────────────────┘      │
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────┐      │
│   │                    CONFLICT RESOLUTION                           │      │
│   │  If agents need same resource:                                  │      │
│   │  1. Check priority (P0 > P1 > P2)                              │      │
│   │  2. Check trust level (L3 > L2 > L1)                           │      │
│   │  3. Check queue order (first-come)                             │      │
│   │  4. Escalate to human if tied                                  │      │
│   └─────────────────────────────────────────────────────────────────┘      │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Changes Required:

#### 1. Swarm Coordinator
**File**: `immigration/swarm_coordinator.py` (NEW)

```python
"""Coordinate multiple agents working in parallel."""
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Set
from datetime import datetime
from pathlib import Path
import sqlite3
import json


@dataclass
class ResourceLock:
    """A lock on a resource (file, ticket, etc)."""
    resource: str
    agent_id: str
    acquired: datetime
    expires: Optional[datetime] = None


@dataclass
class SwarmMessage:
    """Message between swarm agents."""
    from_agent: str
    to_agent: str
    message_type: str  # "request" | "response" | "broadcast"
    content: str
    timestamp: datetime


class SwarmCoordinator:
    """Coordinate parallel agent work."""

    def __init__(self):
        self.db_path = Path.home() / ".autonomous" / "paradise-city" / "swarm.db"
        self._init_db()

    def _init_db(self):
        """Initialize swarm coordination database."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS resource_locks (
                    resource TEXT PRIMARY KEY,
                    agent_id TEXT NOT NULL,
                    acquired TEXT NOT NULL,
                    expires TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    from_agent TEXT NOT NULL,
                    to_agent TEXT,
                    message_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    read INTEGER DEFAULT 0
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS dependencies (
                    ticket_id TEXT PRIMARY KEY,
                    depends_on TEXT NOT NULL
                )
            """)

    def acquire_lock(self, resource: str, agent_id: str, timeout_seconds: int = 300) -> bool:
        """
        Attempt to acquire a lock on a resource.

        Args:
            resource: Resource identifier (file path, ticket ID, etc)
            agent_id: Agent requesting the lock
            timeout_seconds: How long lock is valid

        Returns:
            True if lock acquired, False if resource is locked
        """
        now = datetime.now()
        expires = datetime.fromtimestamp(now.timestamp() + timeout_seconds)

        with sqlite3.connect(self.db_path) as conn:
            # Check for existing lock
            existing = conn.execute(
                "SELECT agent_id, expires FROM resource_locks WHERE resource = ?",
                (resource,)
            ).fetchone()

            if existing:
                lock_agent, lock_expires = existing
                # Check if lock is expired
                if lock_expires and datetime.fromisoformat(lock_expires) < now:
                    # Lock expired, can take it
                    pass
                elif lock_agent != agent_id:
                    # Someone else has it
                    return False

            # Acquire or refresh lock
            conn.execute("""
                INSERT OR REPLACE INTO resource_locks (resource, agent_id, acquired, expires)
                VALUES (?, ?, ?, ?)
            """, (resource, agent_id, now.isoformat(), expires.isoformat()))

        return True

    def release_lock(self, resource: str, agent_id: str):
        """Release a lock on a resource."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "DELETE FROM resource_locks WHERE resource = ? AND agent_id = ?",
                (resource, agent_id)
            )

    def send_message(self, from_agent: str, to_agent: Optional[str],
                     message_type: str, content: str):
        """Send a message to another agent or broadcast."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO messages (from_agent, to_agent, message_type, content, timestamp)
                VALUES (?, ?, ?, ?, ?)
            """, (from_agent, to_agent, message_type, content, datetime.now().isoformat()))

    def get_messages(self, agent_id: str, unread_only: bool = True) -> List[SwarmMessage]:
        """Get messages for an agent."""
        with sqlite3.connect(self.db_path) as conn:
            query = """
                SELECT from_agent, to_agent, message_type, content, timestamp
                FROM messages
                WHERE (to_agent = ? OR to_agent IS NULL)
            """
            if unread_only:
                query += " AND read = 0"

            rows = conn.execute(query, (agent_id,)).fetchall()

            # Mark as read
            if unread_only:
                conn.execute(
                    "UPDATE messages SET read = 1 WHERE to_agent = ?",
                    (agent_id,)
                )

        return [SwarmMessage(
            from_agent=r[0],
            to_agent=r[1],
            message_type=r[2],
            content=r[3],
            timestamp=datetime.fromisoformat(r[4])
        ) for r in rows]

    def register_dependency(self, ticket_id: str, depends_on: str):
        """Register that a ticket depends on another."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO dependencies (ticket_id, depends_on)
                VALUES (?, ?)
            """, (ticket_id, depends_on))

    def check_dependencies_met(self, ticket_id: str) -> bool:
        """Check if all dependencies for a ticket are completed."""
        from factory.orchestrator import get_ticket_status

        with sqlite3.connect(self.db_path) as conn:
            deps = conn.execute(
                "SELECT depends_on FROM dependencies WHERE ticket_id = ?",
                (ticket_id,)
            ).fetchall()

        for (dep_id,) in deps:
            status = get_ticket_status(dep_id)
            if status != "COMPLETED":
                return False

        return True
```

### Success Criteria:

#### Automated Verification:
- [ ] Swarm coordinator module exists
- [ ] Resource locking prevents conflicts
- [ ] Message passing between agents works

#### Manual Verification:
- [ ] Multiple agents can work in parallel
- [ ] File conflicts are prevented
- [ ] Dependencies block work appropriately

---

## Phase 6h: Shift Change Protocol

### Overview
When an agent's session ends or context is exhausted, ensure clean handoff to next agent.

### The Pattern

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       SHIFT CHANGE PROTOCOL                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────┐      │
│   │                    OUTGOING AGENT                                │      │
│   │  1. Detect shift change trigger:                                │      │
│   │     - Context > 80% full                                        │      │
│   │     - Session timeout approaching                               │      │
│   │     - Explicit /clear command                                   │      │
│   │     - Work complete                                             │      │
│   │                                                                 │      │
│   │  2. Create shift change document:                               │      │
│   │     - Current state (what's done)                               │      │
│   │     - Active work (what's in progress)                          │      │
│   │     - Blockers (what's stuck)                                   │      │
│   │     - Handoff notes (what next agent needs to know)            │      │
│   │                                                                 │      │
│   │  3. Update shared state:                                        │      │
│   │     - Ledger updated                                            │      │
│   │     - Locks released                                            │      │
│   │     - Messages sent to waiting agents                           │      │
│   └─────────────────────────────────────────────────────────────────┘      │
│                              │                                              │
│                              ▼                                              │
│   ┌─────────────────────────────────────────────────────────────────┐      │
│   │                    INCOMING AGENT                                │      │
│   │  1. Load shift change document                                  │      │
│   │  2. Verify state (run checks)                                   │      │
│   │  3. Acquire necessary locks                                     │      │
│   │  4. Continue work from handoff point                            │      │
│   └─────────────────────────────────────────────────────────────────┘      │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Changes Required:

#### 1. Shift Change Manager
**File**: `infrastructure/shift_change.py` (NEW)

```python
"""Manage clean handoffs between agent sessions."""
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from datetime import datetime
from pathlib import Path
import json


@dataclass
class ShiftChangeDocument:
    """Document for handoff between agents."""
    created: datetime
    outgoing_agent: str
    building: str
    ticket_id: Optional[str]

    # State
    completed_work: List[str]
    in_progress: List[str]
    blockers: List[str]

    # Handoff
    handoff_notes: str
    files_modified: List[str]
    locks_held: List[str]
    pending_messages: List[Dict]

    # Verification
    verification_commands: List[str]


def create_shift_change(
    agent_id: str,
    building: str,
    ticket_id: Optional[str] = None
) -> ShiftChangeDocument:
    """
    Create a shift change document for handoff.

    Args:
        agent_id: Outgoing agent ID
        building: Building this agent was working in
        ticket_id: Current ticket if any

    Returns:
        ShiftChangeDocument ready for serialization
    """
    from immigration.swarm_coordinator import SwarmCoordinator

    coord = SwarmCoordinator()

    # Get locks held by this agent
    # ... implementation ...

    return ShiftChangeDocument(
        created=datetime.now(),
        outgoing_agent=agent_id,
        building=building,
        ticket_id=ticket_id,
        completed_work=[],
        in_progress=[],
        blockers=[],
        handoff_notes="",
        files_modified=[],
        locks_held=[],
        pending_messages=[],
        verification_commands=[],
    )


def save_shift_change(doc: ShiftChangeDocument) -> Path:
    """Save shift change document to disk."""
    handoff_dir = Path.home() / ".autonomous" / "paradise-city" / "shift_changes"
    handoff_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{doc.building}-{doc.created.strftime('%Y%m%d-%H%M%S')}.json"
    path = handoff_dir / filename

    with path.open("w") as f:
        json.dump({
            "created": doc.created.isoformat(),
            "outgoing_agent": doc.outgoing_agent,
            "building": doc.building,
            "ticket_id": doc.ticket_id,
            "completed_work": doc.completed_work,
            "in_progress": doc.in_progress,
            "blockers": doc.blockers,
            "handoff_notes": doc.handoff_notes,
            "files_modified": doc.files_modified,
            "locks_held": doc.locks_held,
            "pending_messages": doc.pending_messages,
            "verification_commands": doc.verification_commands,
        }, f, indent=2)

    return path


def load_latest_shift_change(building: str) -> Optional[ShiftChangeDocument]:
    """Load the most recent shift change for a building."""
    handoff_dir = Path.home() / ".autonomous" / "paradise-city" / "shift_changes"

    if not handoff_dir.exists():
        return None

    # Find most recent for this building
    files = sorted(handoff_dir.glob(f"{building}-*.json"), reverse=True)
    if not files:
        return None

    with files[0].open() as f:
        data = json.load(f)

    return ShiftChangeDocument(
        created=datetime.fromisoformat(data["created"]),
        outgoing_agent=data["outgoing_agent"],
        building=data["building"],
        ticket_id=data.get("ticket_id"),
        completed_work=data["completed_work"],
        in_progress=data["in_progress"],
        blockers=data["blockers"],
        handoff_notes=data["handoff_notes"],
        files_modified=data["files_modified"],
        locks_held=data["locks_held"],
        pending_messages=data["pending_messages"],
        verification_commands=data["verification_commands"],
    )


def verify_shift_change(doc: ShiftChangeDocument) -> Dict[str, bool]:
    """
    Verify the state described in a shift change document.

    Returns:
        Dict of check name → passed
    """
    import subprocess

    results = {}

    for cmd in doc.verification_commands:
        try:
            result = subprocess.run(
                cmd.split(),
                capture_output=True,
                timeout=30
            )
            results[cmd] = result.returncode == 0
        except Exception as e:
            results[cmd] = False

    return results
```

#### 2. Pre-Clear Hook
**File**: `.claude/hooks/pre-clear-shift-change.sh` (NEW)

```bash
#!/bin/bash
# Create shift change document before clearing context

set -e
cd "$CLAUDE_PROJECT_DIR"

# Get current agent info from environment or ledger
AGENT_ID="${CLAUDE_AGENT_ID:-unknown}"
BUILDING="${CLAUDE_BUILDING:-unknown}"

# Create shift change
python -c "
from infrastructure.shift_change import create_shift_change, save_shift_change
doc = create_shift_change('$AGENT_ID', '$BUILDING')
path = save_shift_change(doc)
print(f'Shift change saved: {path}')
"

echo '{"result": "continue", "message": "Shift change document created"}'
```

### Success Criteria:

#### Automated Verification:
- [ ] Shift change module exists
- [ ] Pre-clear hook creates documents
- [ ] Documents can be loaded by new agents

#### Manual Verification:
- [ ] Context switch preserves state
- [ ] Incoming agent sees previous work
- [ ] Locks are properly transferred

---

## Phase 6i: Agent Lifecycle Hooks

### Overview
Integrate all the new systems into the agent lifecycle.

### The Complete Lifecycle

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      COMPLETE AGENT LIFECYCLE                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  1. SPAWN REQUEST                                                           │
│     │                                                                       │
│     ├─→ Load/register agent identity                                        │
│     ├─→ Load building charter (versioned)                                   │
│     ├─→ Generate briefing (health, active work, lessons)                   │
│     ├─→ Load memory context (patterns, pitfalls)                           │
│     ├─→ Check shift change documents                                        │
│     ├─→ Filter tools to building scope                                      │
│     └─→ Scope credentials to building                                       │
│                                                                             │
│  2. WORK EXECUTION                                                          │
│     │                                                                       │
│     ├─→ Acquire resource locks as needed                                    │
│     ├─→ Send/receive swarm messages                                         │
│     ├─→ Follow charter decision framework                                   │
│     ├─→ Update ledger at checkpoints                                        │
│     └─→ Escalate per charter rules                                          │
│                                                                             │
│  3. COMPLETION / SHIFT CHANGE                                               │
│     │                                                                       │
│     ├─→ Record ticket completion                                            │
│     ├─→ Update agent identity (success rate, specializations)              │
│     ├─→ Record learnings to memory                                          │
│     ├─→ Generate feedback for charter evolution                            │
│     ├─→ Release resource locks                                              │
│     └─→ Create shift change document (if continuing)                       │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Changes Required:

#### 1. Lifecycle Orchestrator
**File**: `factory/lifecycle.py` (NEW)

```python
"""Orchestrate the complete agent lifecycle."""
from typing import Optional
from dataclasses import dataclass


@dataclass
class LifecycleContext:
    """Full context for an agent lifecycle."""
    agent_id: str
    building: str
    ticket_id: Optional[str]
    charter: 'BuildingCharter'
    briefing: str
    memory_context: str
    shift_change: Optional['ShiftChangeDocument']
    allowed_tools: list
    credential_scopes: list


def spawn_agent_with_lifecycle(
    building: str,
    ticket_data: dict,
    agent_id: Optional[str] = None
) -> LifecycleContext:
    """
    Spawn an agent with full lifecycle context.

    Args:
        building: Target building
        ticket_data: Ticket to work on
        agent_id: Optional existing agent ID (for continuity)

    Returns:
        LifecycleContext with everything the agent needs
    """
    from immigration.charter import load_charter
    from immigration.agent_registry import AgentRegistry
    from infrastructure.briefing import generate_briefing
    from infrastructure.memory_context import load_memory_context, format_memory_context
    from infrastructure.shift_change import load_latest_shift_change

    # 1. Register or load agent identity
    registry = AgentRegistry()
    if agent_id:
        identity = registry.get_agent(agent_id)
    else:
        agent_id = f"{building.upper()}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        identity = registry.register_agent(agent_id, building)

    # 2. Load charter
    charter = load_charter(building)

    # 3. Generate briefing
    briefing = generate_briefing(building, ticket_data)

    # 4. Load memory context
    memory_ctx = load_memory_context(
        building=building,
        task_description=ticket_data.get("description", "")
    )
    memory_section = format_memory_context(memory_ctx)

    # 5. Check for shift change
    shift_change = load_latest_shift_change(building)

    return LifecycleContext(
        agent_id=agent_id,
        building=building,
        ticket_id=ticket_data.get("id"),
        charter=charter,
        briefing=briefing,
        memory_context=memory_section,
        shift_change=shift_change,
        allowed_tools=charter.allowed_tools,
        credential_scopes=charter.credential_scopes,
    )


def complete_agent_lifecycle(
    ctx: LifecycleContext,
    result: dict
):
    """
    Complete agent lifecycle after work is done.

    Args:
        ctx: The lifecycle context
        result: Work result
    """
    from immigration.agent_registry import AgentRegistry
    from memory.v2 import MemoryV2
    from controltower.feedback import record_feedback
    from immigration.swarm_coordinator import SwarmCoordinator

    registry = AgentRegistry()
    memory = MemoryV2()
    coord = SwarmCoordinator()

    # 1. Record ticket completion
    success = result.get("success", False)
    registry.record_ticket_completion(ctx.agent_id, success)

    # 2. Record learnings to memory
    if success and result.get("learnings"):
        for learning in result["learnings"]:
            memory.add(
                content=learning,
                tags=[ctx.building, "pattern", "success"],
                source=f"ticket:{ctx.ticket_id}"
            )

    # 3. Generate feedback for charter evolution
    record_feedback(
        building=ctx.building,
        ticket_id=ctx.ticket_id,
        success=success,
        notes=result.get("feedback", "")
    )

    # 4. Release any locks
    # ... release locks held by this agent ...

    # 5. Send completion messages
    coord.send_message(
        from_agent=ctx.agent_id,
        to_agent=None,  # Broadcast
        message_type="broadcast",
        content=f"Completed {ctx.ticket_id}: {'success' if success else 'failed'}"
    )
```

### Success Criteria:

#### Automated Verification:
- [ ] Lifecycle orchestrator exists
- [ ] All phases execute in order
- [ ] Context includes all necessary components

#### Manual Verification:
- [ ] Agent receives complete context on spawn
- [ ] Completion triggers all cleanup
- [ ] Lifecycle is auditable

---

# PHASE 7-8: CREDENTIAL SCOPING AND FINANCE ISOLATION

---

## Phase 7: Credential Scoping

### Overview
Before finance bot moves in, add credential scoping to Locksmith so agents only get APIs they need.

### Changes Required:
(See original plan for details)

### Success Criteria:
- [ ] Credentials have scope fields
- [ ] Agent can only retrieve credentials it's allowed to access
- [ ] Financial operations require human approval

---

## Phase 8: Finance Bot Isolation (Future)

### Overview
When finance bot moves in, add isolation layer.

### Changes Required:
1. Separate credential namespace
2. Transaction logging with amounts
3. Rollback hooks for Stripe/Plaid
4. Dual approval for operations > $100
5. Rate limiting on transactions

---

# TESTING STRATEGY

---

## Unit Tests

### Charter System
```python
def test_charter_load():
    charter = load_charter("factory")
    assert charter.building == "factory"
    assert len(charter.responsibilities) > 0
    assert charter.version != ""

def test_charter_versioning():
    old_version = "1.0.0"
    new_version = _bump_version(old_version)
    assert new_version == "1.1.0"

def test_charter_evolution_proposal():
    proposals = analyze_feedback_patterns("factory", min_occurrences=1)
    # Mock data should generate proposals
```

### Memory Integration
```python
def test_memory_context_loading():
    ctx = load_memory_context("factory", "test ticket")
    assert isinstance(ctx.patterns, list)
    assert isinstance(ctx.pitfalls, list)

def test_learning_recording():
    # After successful task, learning should be in memory
    pass
```

### Swarm Coordination
```python
def test_resource_locking():
    coord = SwarmCoordinator()
    assert coord.acquire_lock("file.py", "agent-1") == True
    assert coord.acquire_lock("file.py", "agent-2") == False
    coord.release_lock("file.py", "agent-1")
    assert coord.acquire_lock("file.py", "agent-2") == True

def test_message_passing():
    coord = SwarmCoordinator()
    coord.send_message("agent-1", "agent-2", "request", "need help")
    messages = coord.get_messages("agent-2")
    assert len(messages) == 1
```

---

## Integration Tests

- [ ] Full agent spawn with charter, briefing, memory
- [ ] Charter evolution from feedback to update
- [ ] Swarm with 3 agents working in parallel
- [ ] Shift change with state preservation

---

## Manual Testing

1. Spawn factory agent, verify charter appears in context
2. Complete ticket, verify learning recorded to memory
3. Generate feedback, verify charter proposal created
4. Run swarm, verify no file conflicts
5. Trigger shift change, verify next agent sees handoff

---

# FUTURE ENHANCEMENTS (NOT THIS PLAN)

When ready to harden further:

1. **Cryptographic Agent Identity** - JWT signing for inter-agent auth
2. **Full Container Isolation** - Docker sandboxing for all agents
3. **Prompt Injection ML Classifier** - Detect sophisticated attacks
4. **Immutable Audit Logs** - Cryptographic chaining for forensics
5. **HashiCorp Vault Integration** - JIT credential scoping at scale
6. **Agent Reputation Network** - Cross-project trust propagation
7. **Charter Marketplace** - Share proven charters between projects

---

# REFERENCES

- [Clawdbot Security Incident](https://www.theregister.com/2026/01/27/clawdbot_moltbot_security_concerns/)
- [Anthropic Prompt Injection Defenses](https://www.anthropic.com/research/prompt-injection-defenses)
- [OWASP LLM01:2025](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
- Best practices compiled in `MULTI_AGENT_SECURITY_BEST_PRACTICES_2025.md`

---

**Plan Created**: 2026-01-27
**Classification**: INTERNAL
**Total Phases**: 14 (5 critical fixes + 9 agent architecture)
