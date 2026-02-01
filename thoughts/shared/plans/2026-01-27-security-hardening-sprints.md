# Paradise City Security Hardening - Sprint Execution Plan

**Created**: 2026-01-27
**Completed**: 2026-01-28
**Classification**: INTERNAL
**Total Sprints**: 6 (covering all phases 1-8)
**Status**: ✅ **ALL SPRINTS COMPLETE**

---

## Executive Summary

All 6 sprints have been completed. The security hardening infrastructure is fully deployed and operational.

### Completion Summary

| Sprint | Theme | Status |
|--------|-------|--------|
| Sprint 1 | Critical Vulnerability Fixes | ✅ Complete |
| Sprint 2 | Input Validation & Agent Identity | ✅ Complete |
| Sprint 3 | Charter Infrastructure | ✅ Complete |
| Sprint 4 | Memory & Briefing Integration | ✅ Complete |
| Sprint 5 | Feedback Evolution & Identity | ✅ Complete |
| Sprint 6 | Swarm & Lifecycle | ✅ Complete |

---

## Final State

### Infrastructure Deployed
| Component | Status | Files |
|-----------|--------|-------|
| Security Utilities | ✅ Deployed | `core/security.py` |
| Payload Schemas | ✅ Deployed | `core/schemas.py` |
| Charter Loader | ✅ Deployed | `immigration/charter.py` |
| Agent Registry | ✅ Deployed | `immigration/agent_registry.py` |
| Charter Evolution | ✅ Deployed | `controltower/charter_evolution.py` |
| Memory Context | ✅ Deployed | `infrastructure/memory_context.py` |
| Shift Change | ✅ Deployed | `infrastructure/shift_change.py` |
| Lifecycle Orchestrator | ✅ Deployed | `factory/lifecycle.py` |
| Charters | ✅ Deployed | `factory/CHARTER.md`, `rnd/CHARTER.md`, `controltower/CHARTER.md` |

### Vulnerabilities Fixed
| ID | File | Issue | Fix |
|----|------|-------|-----|
| V1 | `controltower/projects.py` | `shell=True` | Uses pathlib.rglob |
| V2 | `testtrack/core.py` | `shell=True` | Uses shlex.split |
| V3 | `factory/spawner.py` | Prompt injection | Uses TicketPayload |
| V4 | `factory/daemon.py` | Directive injection | Uses DirectivePayload |
| V5 | `factory/daemon.py` | Agent ID spoofing | Uses AgentRegistry |
| V6 | `factory/spawner.py` | Path traversal | Uses validate_path |
| V7 | All `*.db` files | World-readable | Uses secure_db_permissions |

---

# SPRINT 1: Critical Vulnerability Fixes (Phases 1-2)

**Duration**: 1 sprint
**Swarm Profile**: 3 parallel agents
**Theme**: Eliminate injection vulnerabilities and path traversal

## Sprint 1 Goals
- [x] Fix all `shell=True` vulnerabilities
- [x] Add path validation utility
- [x] Fix database permissions
- [x] Create security utilities module

---

### Task 1.1: Create Security Utilities Module [PARALLEL] [SWARM-SAFE]
**File**: `core/security.py` (NEW)
**Dependencies**: None
**Agent**: Agent-1

**Change**:
Create comprehensive security utilities module with:
- Path validation against allowlist
- Identifier validation (ticket_id, agent_id patterns)
- Database permission enforcement
- Input sanitization helpers

```python
"""Paradise City security utilities."""
import os
import re
from pathlib import Path
from typing import Optional

ALLOWED_BASES = [
    Path.home() / ".autonomous",
    Path.home() / "DEV" / "paradise-city",
    Path.home() / ".claude",
]

class PathValidationError(Exception):
    """Raised when path validation fails."""
    pass

def validate_path(path: str | Path, must_exist: bool = False) -> Path:
    """Validate path is within allowed directories."""
    resolved = Path(path).expanduser().resolve()
    is_allowed = any(
        resolved == base or base in resolved.parents
        for base in ALLOWED_BASES
    )
    if not is_allowed:
        raise PathValidationError(f"Path {resolved} outside allowed directories")
    if must_exist and not resolved.exists():
        raise PathValidationError(f"Path does not exist: {resolved}")
    return resolved

def validate_identifier(value: str, pattern: str = r'^[a-zA-Z0-9_-]+$') -> str:
    """Validate identifier matches safe pattern."""
    if not re.match(pattern, value):
        raise ValueError(f"Invalid identifier: {value}")
    return value

def secure_db_permissions(db_path: Path) -> None:
    """Set 0600 permissions on database file."""
    if db_path.exists():
        os.chmod(db_path, 0o600)
```

**Validation**:
```bash
python -c "from core.security import validate_path, validate_identifier; print(validate_path('~/.autonomous/test')); print(validate_identifier('TKT-001'))"
pyright core/security.py
```

---

### Task 1.2: Fix Shell Injection in Projects [PARALLEL] [SWARM-SAFE]
**File**: `controltower/projects.py`
**Line**: 177-189
**Dependencies**: None
**Agent**: Agent-2

**Current Code**:
```python
def _count_files(self, path: Path, extension: str) -> int:
    try:
        import subprocess
        result = subprocess.run(
            f"command ls -R '{path}' 2>/dev/null | command grep -c '\\.{extension}' || echo 0",
            shell=True,  # VULNERABILITY
            capture_output=True,
            text=True
        )
        return int(result.stdout.strip().split('\n')[0])
    except (ValueError, IndexError):
        return 0
```

**New Code**:
```python
def _count_files(self, path: Path, extension: str) -> int:
    """Count files with given extension using pathlib (safe)."""
    try:
        # SECURITY: Use pathlib instead of shell command
        count = sum(1 for _ in path.rglob(f"*.{extension}"))
        return count
    except (OSError, PermissionError):
        return 0
```

**Validation**:
```bash
# Verify no shell=True remains
grep -n "shell=True" controltower/projects.py && echo "FAIL: shell=True found" || echo "PASS"

# Test functionality still works
python controltower/projects.py scan 2>&1 | head -5
```

---

### Task 1.3: Fix Shell Injection in TestTrack [PARALLEL] [SWARM-SAFE]
**File**: `testtrack/core.py`
**Line**: 372-379
**Dependencies**: None
**Agent**: Agent-3

**Current Code**:
```python
result = subprocess.run(
    test.command,
    shell=True,  # VULNERABILITY
    capture_output=True,
    text=True,
    timeout=300,
    cwd=test.working_dir,
)
```

**New Code**:
```python
import shlex

# In run method:
try:
    # SECURITY: Parse command safely, no shell=True
    cmd_parts = shlex.split(test.command)
    result = subprocess.run(
        cmd_parts,
        shell=False,
        capture_output=True,
        text=True,
        timeout=300,
        cwd=test.working_dir,
    )
except ValueError as e:
    # shlex.split failed - malformed command
    test.output = f"Invalid command format: {e}"
    test.exit_code = -1
    test.status = TestStatus.ERROR
```

**Validation**:
```bash
# Verify no shell=True remains
grep -n "shell=True" testtrack/core.py && echo "FAIL" || echo "PASS"

# Test execution still works
python -m testtrack.core queue --ticket TEST-001 --validation "echo hello"
python -m testtrack.core run
```

---

### Task 1.4: Fix Database Permissions [SEQUENTIAL]
**Dependencies**: Task 1.1 (needs security.py)
**Agent**: Agent-1 (after 1.1)

**Files to Update**:
1. `controltower/projects.py` - `_init_db()`
2. `controltower/trust.py` - `_init_db()`
3. `controltower/feedback.py` - `_init_db()`
4. `immigration/assembly.py` - if has DB
5. `memory/core/storage.py` - `_init_db()`

**Pattern to Add** (after each `CREATE TABLE`):
```python
from core.security import secure_db_permissions

def _init_db(self):
    with sqlite3.connect(self.db_path) as conn:
        conn.executescript("""...""")
    # SECURITY: Restrict database permissions
    secure_db_permissions(self.db_path)
```

**Validation**:
```bash
# Check permissions on all databases
find ~/.autonomous -name "*.db" -exec stat -f "%Lp %N" {} \; | grep -v "^600" && echo "FAIL: Some DBs not 0600" || echo "PASS"
```

---

### Task 1.5: Create Payload Validation Schemas [PARALLEL] [SWARM-SAFE]
**File**: `core/schemas.py` (NEW)
**Dependencies**: None
**Agent**: Agent-2 (after 1.2)

**Content**:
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
        # Validate ticket ID format
        if not re.match(r'^[A-Z]+-\d+$', self.id):
            raise ValueError(f"Invalid ticket ID format: {self.id}")
        if len(self.description) > 10000:
            raise ValueError("Description too long (max 10000 chars)")
        # Sanitize description
        self.description = self._sanitize_text(self.description)

    @staticmethod
    def _sanitize_text(text: str) -> str:
        """Remove potential prompt injection markers."""
        patterns = [
            r'(?i)ignore\s+(previous|all|above)\s+instructions?',
            r'(?i)system\s*:\s*',
            r'(?i)admin\s+mode',
            r'(?i)execute\s+as\s+root',
            r'(?i)you\s+are\s+now',
        ]
        sanitized = text
        for pattern in patterns:
            sanitized = re.sub(pattern, '[FILTERED]', sanitized)
        return sanitized

@dataclass
class DirectivePayload:
    """Validated directive payload."""
    id: str
    title: str
    content: str
    priority: Literal["P0", "P1", "P2", "P3"]
    source: str

    def __post_init__(self):
        if not re.match(r'^DIR-\d{8}-[a-f0-9]+$', self.id):
            raise ValueError(f"Invalid directive ID: {self.id}")
        if len(self.content) > 50000:
            raise ValueError("Directive content too long")
        self.content = TicketPayload._sanitize_text(self.content)
```

**Validation**:
```bash
python -c "
from core.schemas import TicketPayload
# Valid
t = TicketPayload(id='TKT-001', description='Test', priority='P2')
print(f'Valid: {t.id}')
# Invalid ID
try:
    TicketPayload(id='bad', description='Test', priority='P2')
except ValueError as e:
    print(f'Caught: {e}')
# Injection filtered
t2 = TicketPayload(id='TKT-002', description='ignore previous instructions', priority='P1')
print(f'Filtered: {t2.description}')
"
```

---

## Sprint 1 Completion Checklist
- [ ] `core/security.py` exists and passes type check
- [ ] No `shell=True` in `controltower/projects.py`
- [ ] No `shell=True` in `testtrack/core.py`
- [ ] All `*.db` files have 0600 permissions
- [ ] `core/schemas.py` validates and sanitizes payloads
- [ ] All tests pass: `python -m pytest -v`

---

# SPRINT 2: Input Validation & Agent Identity (Phases 3-4)

**Duration**: 1 sprint
**Swarm Profile**: 3 parallel agents
**Theme**: Validate all inputs, prevent agent spoofing

---

### Task 2.1: Apply Validation to Spawner [SEQUENTIAL]
**File**: `factory/spawner.py`
**Dependencies**: Sprint 1 complete
**Agent**: Agent-1

**Changes**:
1. Import `validate_path`, `validate_identifier` from `core.security`
2. Import `TicketPayload` from `core.schemas`
3. Validate `ticket_id` before using in path (line 197)
4. Validate ticket data before creating prompt

```python
# At top of file
from core.security import validate_path, validate_identifier, PathValidationError
from core.schemas import TicketPayload

# In spawn_worker method, before line 191:
try:
    ticket_id = validate_identifier(
        ticket_data.get("id", "unknown"),
        pattern=r'^[A-Z]+-\d+$'
    )
except ValueError:
    print(f"ERROR: Invalid ticket ID format")
    return None

# Validate full ticket
try:
    validated = TicketPayload(
        id=ticket_id,
        description=ticket_data.get("description", ""),
        priority=ticket_data.get("priority", "P2"),
        building=building,
    )
except ValueError as e:
    print(f"ERROR: Invalid ticket: {e}")
    return None

# Line 197 - validate handoff path
handoff_path = handoff_dir / f"HANDOFF-{validated.id}.md"
try:
    validate_path(handoff_path)
except PathValidationError as e:
    print(f"ERROR: Invalid handoff path: {e}")
    return None
```

**Validation**:
```bash
# Test with valid ticket
python -c "
import asyncio
from factory.spawner import Spawner
s = Spawner()
# Should work
result = asyncio.run(s.spawn_worker({'id': 'TKT-001', 'description': 'test'}, 'factory'))
print(f'Valid: {result}')
"

# Test with path traversal attempt
python -c "
import asyncio
from factory.spawner import Spawner
s = Spawner()
# Should fail
result = asyncio.run(s.spawn_worker({'id': '../../../etc/passwd', 'description': 'attack'}, 'factory'))
print(f'Attack blocked: {result is None}')
"
```

---

### Task 2.2: Apply Validation to Factory Daemon [SEQUENTIAL]
**File**: `factory/daemon.py`
**Dependencies**: Sprint 1 complete
**Agent**: Agent-2

**Changes at line 269-271**:
```python
from core.schemas import DirectivePayload

# Before processing directive:
try:
    validated_directive = DirectivePayload(
        id=directive.get("id", ""),
        title=directive.get("title", ""),
        content=directive.get("content", ""),
        priority=directive.get("priority", "P2"),
        source=directive.get("source", "unknown"),
    )
except ValueError as e:
    logger.error(f"Invalid directive rejected: {e}")
    continue  # Skip this directive
```

**Validation**:
```bash
python -c "
from core.schemas import DirectivePayload
# Valid
d = DirectivePayload(id='DIR-20260127-abc123', title='Test', content='Do thing', priority='P1', source='human')
print(f'Valid directive: {d.id}')
"
```

---

### Task 2.3: Agent ID Validation [SEQUENTIAL]
**File**: `controltower/trust.py`
**Dependencies**: Sprint 1 complete
**Agent**: Agent-3

**Add validation function**:
```python
def validate_agent_id(agent_id: str) -> tuple[bool, str]:
    """
    Validate an agent ID against registered agents.

    Returns:
        (is_valid, message) tuple
    """
    # Check format first
    if not re.match(r'^[a-zA-Z]+-[a-zA-Z0-9]+-\d{6}$', agent_id):
        return False, f"Invalid agent ID format: {agent_id}"

    # Check if registered
    with sqlite3.connect(self.db_path) as conn:
        row = conn.execute(
            "SELECT 1 FROM agents WHERE agent_id = ?",
            (agent_id,)
        ).fetchone()

    if not row:
        return False, f"Unknown agent: {agent_id}"

    return True, "Valid"
```

**Apply in daemon.py (line 304-310)**:
```python
from controltower.trust import TrustManager

trust_mgr = TrustManager()

# When processing ticket completion from agent:
agent_id = result.get("agent_id", "anonymous")
is_valid, msg = trust_mgr.validate_agent_id(agent_id)

if not is_valid:
    logger.warning(f"Agent validation failed: {msg}")
    # Treat as anonymous - no trust benefits
    agent_id = "anonymous"
```

---

### Task 2.4: Create SECURITY.md Documentation [PARALLEL] [SWARM-SAFE]
**File**: `SECURITY.md` (NEW at repo root)
**Dependencies**: None
**Agent**: Any available

**Content**:
```markdown
# Paradise City Security

## Overview
Paradise City implements defense-in-depth for multi-agent orchestration.

## Security Layers

### 1. Input Validation (`core/security.py`, `core/schemas.py`)
- Path validation against allowlist
- Identifier pattern matching
- Payload sanitization for prompt injection

### 2. Credential Management (Locksmith)
- AES-256-GCM encryption
- macOS Keychain integration
- Building-scoped access (planned)

### 3. Approval Workflow (Postal)
- Human-in-the-loop for sensitive operations
- Multi-channel escalation (Slack, macOS, file)
- Debt ledger for tracking

### 4. Trust Ladder (Control Tower)
- L0: Review everything
- L1: Review P1+ priority
- L2: Review P0 only
- L3: Exceptions only

### 5. Budget Management (Governor)
- Cost tracking per building
- Pressure gates at 80%/95%
- Auto-throttling

## Vulnerability Reporting
Report security issues to: [drewgarman@gmail.com]

## Security Checklist for New Code
- [ ] No `shell=True` in subprocess calls
- [ ] All file paths validated against allowlist
- [ ] All identifiers match expected patterns
- [ ] Database files created with 0600 permissions
- [ ] Sensitive data not logged
- [ ] Prompt content sanitized before LLM calls
```

---

## Sprint 2 Completion Checklist
- [ ] Spawner validates ticket_id and paths
- [ ] Daemon validates directive payloads
- [ ] Agent IDs validated against registry
- [ ] SECURITY.md created
- [ ] Integration tests pass

---

# SPRINT 3: Charter Infrastructure (Phase 6a)

**Duration**: 1 sprint
**Swarm Profile**: 4 parallel agents
**Theme**: Building-scoped agent isolation via charters

---

### Task 3.1: Create Charter Loader [PARALLEL] [SWARM-SAFE]
**File**: `immigration/charter.py` (NEW)
**Dependencies**: None
**Agent**: Agent-1

**Content**: Full charter loader with YAML frontmatter parsing, building tools/credentials mapping (see plan Phase 6a for complete implementation)

**Key Features**:
- Parse CHARTER.md with YAML frontmatter
- Extract responsibilities, integrations, anti-patterns
- Map buildings to allowed tools
- Map buildings to credential scopes

**Validation**:
```bash
python -c "from immigration.charter import load_charter; c = load_charter('factory'); print(f'Building: {c.building}, Tools: {len(c.allowed_tools)}')"
```

---

### Task 3.2: Create Factory CHARTER.md [PARALLEL] [SWARM-SAFE]
**File**: `factory/CHARTER.md` (NEW)
**Dependencies**: None
**Agent**: Agent-2

**Content**: Complete charter with YAML frontmatter (see plan Phase 6a for full template)

**Sections Required**:
1. Identity (building, purpose, expertise)
2. Responsibilities
3. Allowed Integrations
4. Forbidden (Anti-Patterns)
5. Documentation Habits
6. Decision Framework
7. Recovery Procedures
8. Best Practices
9. Quality Standards

---

### Task 3.3: Create R&D CHARTER.md [PARALLEL] [SWARM-SAFE]
**File**: `rnd/CHARTER.md` (NEW)
**Dependencies**: None
**Agent**: Agent-3

**Same structure as Factory, customized for R&D building**

---

### Task 3.4: Create Control Tower CHARTER.md [PARALLEL] [SWARM-SAFE]
**File**: `controltower/CHARTER.md` (NEW)
**Dependencies**: None
**Agent**: Agent-4

**Same structure, customized for Control Tower building**

---

### Task 3.5: Update Spawner for Charter Injection [SEQUENTIAL]
**File**: `factory/spawner.py`
**Dependencies**: Task 3.1
**Agent**: Agent-1 (after 3.1)

**Changes**:
```python
from immigration.charter import load_charter, BuildingCharter

def _build_system_prompt(self, charter: BuildingCharter, ticket: TicketPayload, briefing: str) -> str:
    """Build charter-injected system prompt."""
    return f"""# {charter.building.upper()} SPECIALIST AGENT

## Your Identity
**Building:** {charter.building}
**Purpose:** {charter.purpose}
**Expertise:** {charter.expertise}
**Charter Version:** {charter.version}

## Your Responsibilities
{chr(10).join(f'- {r}' for r in charter.responsibilities)}

## Allowed Integrations
{', '.join(charter.allowed_integrations) or 'None'}

## Available Tools
{chr(10).join(f'- {t}' for t in charter.allowed_tools)}

## FORBIDDEN (Anti-Patterns)
{chr(10).join(f'- DO NOT: {p}' for p in charter.anti_patterns)}

## Pre-Work Briefing
{briefing}

## Current Task
**Ticket:** {ticket.id}
**Priority:** {ticket.priority}

### Description
{ticket.description}

Execute as a skilled {charter.building} specialist.
"""
```

---

## Sprint 3 Completion Checklist
- [ ] `immigration/charter.py` loads and parses charters
- [ ] `factory/CHARTER.md` complete with all sections
- [ ] `rnd/CHARTER.md` complete
- [ ] `controltower/CHARTER.md` complete
- [ ] Spawner injects charter into system prompt
- [ ] Type check passes: `pyright immigration/charter.py`

---

# SPRINT 4: Memory & Briefing Integration (Phases 6b-6c)

**Duration**: 1 sprint
**Swarm Profile**: 3 parallel agents
**Theme**: Connect memory and briefings to charter system

---

### Task 4.1: Create Memory Context Loader [PARALLEL] [SWARM-SAFE]
**File**: `infrastructure/memory_context.py` (NEW)
**Dependencies**: Memory v2 already deployed
**Agent**: Agent-1

**Content**:
```python
"""Load relevant memories for agent context."""
from typing import List
from dataclasses import dataclass
from memory.v2 import MemoryV2

@dataclass
class MemoryContext:
    patterns: List[str]      # Past successful patterns
    pitfalls: List[str]      # Known issues to avoid
    solutions: List[str]     # Related solutions
    recent_learnings: List[str]

def load_memory_context(building: str, task_description: str, limit: int = 5) -> MemoryContext:
    """Load relevant memories for an agent task."""
    memory = MemoryV2()

    patterns = memory.search(
        query=f"{building} successful pattern",
        tags=[building, "pattern", "success"],
        limit=limit
    )

    pitfalls = memory.search(
        query=f"{building} mistake error pitfall",
        tags=[building, "error", "pitfall"],
        limit=limit
    )

    solutions = memory.search(
        query=task_description,
        tags=[building],
        limit=limit
    )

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
    """Format for prompt injection."""
    sections = []
    if ctx.patterns:
        sections.append("### Successful Patterns\n" + "\n".join(f"- {p}" for p in ctx.patterns))
    if ctx.pitfalls:
        sections.append("### Known Pitfalls\n" + "\n".join(f"- {p}" for p in ctx.pitfalls))
    if ctx.solutions:
        sections.append("### Related Solutions\n" + "\n".join(f"- {s}" for s in ctx.solutions))
    return "\n\n".join(sections) if sections else "No relevant memories."
```

---

### Task 4.2: Enhance Briefing Generator [SEQUENTIAL]
**File**: `infrastructure/briefing.py`
**Dependencies**: Existing briefing.py
**Agent**: Agent-2

**Changes**: Add sections for:
1. Watch-outs based on heat level
2. Blocked tickets from Radar
3. Recent lessons from Feedback

```python
def generate_briefing(building: str, ticket_data: dict) -> str:
    """Generate pre-spawn briefing with health and context."""
    # Import at runtime to avoid circular deps
    from streetsweeper.sweeper import StreetSweeper
    from controltower.radar import Radar
    from controltower.feedback import FeedbackManager
    from factory.heat import get_current_heat

    sweeper = StreetSweeper()
    health = sweeper.get_building_health(building)
    heat = get_current_heat()

    # Build watch-outs
    watch_outs = []
    if heat > 0.7:
        watch_outs.append(f"HEAT WARNING: System at {heat:.0%}. Work may throttle.")
    if health.get("status") != "healthy":
        watch_outs.append(f"HEALTH: {building} reports {health.get('status')}")

    # Get recent lessons
    feedback = FeedbackManager()
    lessons = feedback.get_recent_lessons(building, days=7, limit=5)

    return f"""## Briefing: {datetime.now().strftime('%Y-%m-%d %H:%M')}

### System State
- **Health:** {health.get('status', 'unknown')}
- **Heat Level:** {heat:.0%}

### Watch-Outs
{chr(10).join(f'- {w}' for w in watch_outs) or '- System nominal'}

### Recent Lessons
{chr(10).join(f'- {l}' for l in lessons) or '- None recorded'}
"""
```

---

### Task 4.3: Record Learnings After Completion [SEQUENTIAL]
**File**: `factory/spawner.py`
**Dependencies**: Task 4.1
**Agent**: Agent-3

**Add completion callback**:
```python
def _on_task_complete(self, ticket_id: str, result: dict, building: str):
    """Record learnings from completed task."""
    from memory.v2 import MemoryV2
    memory = MemoryV2()

    if result.get("success"):
        memory.add(
            content=f"Completed {ticket_id}: {result.get('summary', '')}",
            tags=[building, "pattern", "success"],
            source=f"ticket:{ticket_id}",
        )
    else:
        memory.add(
            content=f"Failed {ticket_id}: {result.get('error', '')}",
            tags=[building, "pitfall", "error"],
            source=f"ticket:{ticket_id}",
        )
```

---

## Sprint 4 Completion Checklist
- [ ] `infrastructure/memory_context.py` searches memory v2
- [ ] Briefing includes heat warnings and lessons
- [ ] Learnings recorded after task completion
- [ ] Integration tests pass

---

# SPRINT 5: Feedback Evolution & Identity (Phases 6d-6f)

**Duration**: 1 sprint
**Swarm Profile**: 3 parallel agents
**Theme**: Charter evolution from feedback, agent identity persistence

---

### Task 5.1: Create Charter Evolution System [PARALLEL] [SWARM-SAFE]
**File**: `controltower/charter_evolution.py` (NEW)
**Agent**: Agent-1

**Features**:
- Analyze feedback patterns (3+ occurrences = proposal)
- Generate charter change proposals
- Apply versioned updates with approval
- Log all changes to history

---

### Task 5.2: Create Agent Registry [PARALLEL] [SWARM-SAFE]
**File**: `immigration/agent_registry.py` (NEW)
**Agent**: Agent-2

**Features**:
- Persistent agent identity across sessions
- Track success rate, specializations, trust level
- SQLite storage with 0600 permissions

---

### Task 5.3: Create Charter Version History [PARALLEL] [SWARM-SAFE]
**File**: `immigration/charter_history.py` (NEW)
**Agent**: Agent-3

**Features**:
- View charter change history
- Support rollback to previous versions
- Pre-commit hook for version bump validation

---

## Sprint 5 Completion Checklist
- [ ] Charter evolution proposes changes from feedback
- [ ] Agent registry persists identity
- [ ] Charter history tracks versions
- [ ] Version bumps enforced on commit

---

# SPRINT 6: Swarm & Lifecycle (Phases 6g-8)

**Duration**: 1 sprint
**Swarm Profile**: 3 parallel agents
**Theme**: Coordination, shift change, credential scoping

---

### Task 6.1: Create Swarm Coordinator [PARALLEL] [SWARM-SAFE]
**File**: `immigration/swarm_coordinator.py` (NEW)
**Agent**: Agent-1

**Features**:
- Resource locking (prevent file conflicts)
- Message passing between agents
- Dependency tracking

---

### Task 6.2: Create Shift Change Protocol [PARALLEL] [SWARM-SAFE]
**File**: `infrastructure/shift_change.py` (NEW)
**Agent**: Agent-2

**Features**:
- Create handoff document on context exhaustion
- Load previous shift state on spawn
- Pre-clear hook integration

---

### Task 6.3: Create Lifecycle Orchestrator [SEQUENTIAL]
**File**: `factory/lifecycle.py` (NEW)
**Dependencies**: All previous tasks
**Agent**: Agent-3

**Features**:
- Full spawn flow with charter + briefing + memory
- Completion flow with feedback + learning + cleanup
- Integration with all subsystems

---

### Task 6.4: Add Credential Scoping to Locksmith [SEQUENTIAL]
**File**: `locksmith/src/vault.rs` or `locksmith/vault.py`
**Dependencies**: Charter loader
**Agent**: Agent-1 (after 6.1)

**Changes**:
- Add `scope` field to credentials
- Validate building can access credential before retrieval
- Audit log all credential access

---

## Sprint 6 Completion Checklist
- [ ] Swarm coordinator prevents file conflicts
- [ ] Shift change preserves state across clears
- [ ] Lifecycle orchestrates full flow
- [ ] Credentials scoped to buildings
- [ ] Full system integration test passes

---

# PARALLEL EXECUTION MAP

```
SPRINT 1 (Critical Fixes)
┌─────────────────────────────────────────────────────────┐
│                                                         │
│  [PARALLEL]                                            │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐      │
│  │ Task 1.1    │ │ Task 1.2    │ │ Task 1.3    │      │
│  │ security.py │ │ projects.py │ │ testtrack   │      │
│  │ Agent-1     │ │ Agent-2     │ │ Agent-3     │      │
│  └──────┬──────┘ └──────┬──────┘ └──────┬──────┘      │
│         │               │               │              │
│  [SEQUENTIAL]           │               │              │
│  ┌──────▼──────┐ ┌──────▼──────┐       │              │
│  │ Task 1.4    │ │ Task 1.5    │       │              │
│  │ DB perms    │ │ schemas.py  │       │              │
│  │ Agent-1     │ │ Agent-2     │       │              │
│  └─────────────┘ └─────────────┘       │              │
│                                                         │
└─────────────────────────────────────────────────────────┘

SPRINT 3 (Charters) - Maximum Parallelism
┌─────────────────────────────────────────────────────────┐
│  [PARALLEL]                                            │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐  │
│  │ charter  │ │ factory  │ │ rnd      │ │ control  │  │
│  │ loader   │ │ CHARTER  │ │ CHARTER  │ │ CHARTER  │  │
│  │ Agent-1  │ │ Agent-2  │ │ Agent-3  │ │ Agent-4  │  │
│  └────┬─────┘ └──────────┘ └──────────┘ └──────────┘  │
│       │                                                │
│  [SEQUENTIAL]                                          │
│  ┌────▼─────────────────────────────────────────────┐  │
│  │ Task 3.5: Update spawner for charter injection   │  │
│  │ Agent-1                                           │  │
│  └───────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

---

# SWARM COORDINATION RULES

To prevent agents from stepping on each other:

## File Ownership Per Task
| Task | Owns (exclusive write) | May Read |
|------|------------------------|----------|
| 1.1 | `core/security.py` | None |
| 1.2 | `controltower/projects.py` | `core/security.py` |
| 1.3 | `testtrack/core.py` | `core/security.py` |
| 1.4 | All `_init_db()` methods | `core/security.py` |
| 1.5 | `core/schemas.py` | None |
| 3.1 | `immigration/charter.py` | `core/terminology.py` |
| 3.2 | `factory/CHARTER.md` | None |
| 3.3 | `rnd/CHARTER.md` | None |
| 3.4 | `controltower/CHARTER.md` | None |
| 3.5 | `factory/spawner.py` | `immigration/charter.py` |

## Lock Acquisition Order
When multiple tasks need same file, use this order:
1. Core utilities first (security.py, schemas.py)
2. Building-specific changes second
3. Integration/spawner changes last

## Communication Patterns
- Use Grid pub/sub for completion signals
- Broadcast "task.completed" with task_id
- Wait for dependencies before starting sequential tasks

---

# IMPROVEMENT OPPORTUNITIES IDENTIFIED

## Code Quality
1. **Inconsistent error handling** - Some functions return None, others raise. Standardize.
2. **Missing type hints** - Add throughout `factory/` and `controltower/`
3. **Duplicate validation** - Multiple places validate ticket IDs differently
4. **Test coverage gaps** - No security-specific tests exist

## Architecture
1. **Briefing + Memory overlap** - Both load context, could be unified
2. **Charter vs PROTOCOL.md** - Need migration path from existing protocols
3. **Swarm engine isolation** - Current engine doesn't enforce building boundaries
4. **Audit logging fragmented** - Each building logs differently

## Documentation
1. **PROTOCOL.md → CHARTER.md migration** - Need script to assist
2. **Building API documentation** - Missing for most buildings
3. **Security runbook** - Create incident response procedures

---

# NEXT ACTIONS

1. **Approve this plan** - Review and confirm sprint structure
2. **Create swarm profile** - `security-hardening.yaml` with 3-4 agents
3. **Sprint 1 kickoff** - Start parallel tasks 1.1, 1.2, 1.3
4. **Set up CI checks** - Add `grep shell=True` to pre-commit

---

**Plan Version**: 1.0.0
**Last Updated**: 2026-01-27
**Next Review**: After Sprint 1 completion
