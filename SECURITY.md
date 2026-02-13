# Paradise City Security

**Classification:** INTERNAL
**Last Updated:** 2026-01-28
**Security Plan:** `thoughts/shared/plans/2026-01-27-security-hardening-sprints.md`
**Status:** ✅ **ALL 6 SPRINTS COMPLETE**

---

## Overview

Paradise City implements defense-in-depth security for multi-agent orchestration. All planned security hardening has been completed as of 2026-01-28.

---

## Security Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           SECURITY LAYERS                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Layer 1: INPUT VALIDATION                                                  │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │ core/security.py    - Path validation, identifier patterns            │ │
│  │ core/schemas.py     - Payload validation, prompt sanitization         │ │
│  │ core/terminology.py - Canonical building/station names                │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  Layer 2: AUTHENTICATION & AUTHORIZATION                                    │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │ Locksmith           - AES-256-GCM encrypted credential vault          │ │
│  │ Trust Ladder        - L0-L3 agent autonomy levels                     │ │
│  │ Worker Passes       - Access control for ticket types                 │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  Layer 3: APPROVAL WORKFLOW                                                 │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │ Postal              - Human-in-the-loop escalation                    │ │
│  │ Governor            - Budget gates and cost tracking                  │ │
│  │ Debt Ledger         - Approval tracking and audit trail               │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  Layer 4: MONITORING & HEALTH                                               │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │ Street Sweeper      - 40+ automated health checks                     │ │
│  │ Radar               - Stuck directive detection                       │ │
│  │ TimeKeeper          - Task duration tracking                          │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  Layer 5: AGENT ISOLATION                                                   │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │ CHARTER.md          - Building-scoped capabilities                    │ │
│  │ Credential Scoping  - Per-building API access                         │ │
│  │ Swarm Coordination  - Resource locking, message passing               │ │
│  │ Swarm Budget Gates  - Governor pre-spawn approval per Claude agent   │ │
│  │ Watchdog            - Orphan detection for all swarm agents          │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  Layer 6: CONTAINER ISOLATION (Jail)                                        │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │ Jail                - Docker container isolation for untrusted code   │ │
│  │ Network Firewall    - pf-based whitelist-only network access          │ │
│  │ Circuit Breaker     - Automatic failure isolation                     │ │
│  │ Emergency Quarantine - Immediate container pause with state preserve  │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Trust Ladder

Agents operate at trust levels that determine review requirements:

| Level | Description | Review Required |
|-------|-------------|-----------------|
| **L0** | New agent, unproven | Everything |
| **L1** | Some track record | P1+ priority tasks |
| **L2** | Established trust | P0 (critical) only |
| **L3** | Fully autonomous | Exceptions only |

### Trust Signals
- **DB/DBN** (Don't Blame / Don't Blame Next) - Agent self-corrects
- **DBYC** (Don't Be Your Chef) - Critical failure, human intervened

---

## Known Vulnerabilities

### Critical - ALL FIXED ✅

| ID | File | Issue | Status |
|----|------|-------|--------|
| V1 | `controltower/projects.py` | `shell=True` in subprocess | **FIXED** - Uses pathlib.rglob |
| V2 | `testtrack/core.py` | `shell=True` in subprocess | **FIXED** - Uses shlex.split |
| V3 | `factory/spawner.py` | Unvalidated prompt injection | **FIXED** - Uses TicketPayload |

### High - ALL FIXED ✅

| ID | File | Issue | Status |
|----|------|-------|--------|
| V4 | `factory/daemon.py` | Directive payload injection | **FIXED** - Uses DirectivePayload |
| V5 | `factory/daemon.py` | Agent ID spoofing | **FIXED** - Uses AgentRegistry |
| V6 | `factory/spawner.py` | Path traversal via ticket_id | **FIXED** - Uses validate_path |
| V7 | All `*.db` files | World-readable (0644 not 0600) | **FIXED** - secure_db_permissions |

---

## Security Utilities

### Path Validation (`core/security.py`) ✅

```python
from core.security import validate_path, PathValidationError

# Validate path is within allowed directories
try:
    safe_path = validate_path(user_input)
except PathValidationError:
    # Handle invalid path
```

**Allowed Base Directories:**
- `~/.autonomous/`
- `~/DEV/paradise-city/`
- `~/.claude/`

### Identifier Validation (`core/security.py`) ✅

```python
from core.security import validate_identifier

# Validate ticket ID format
ticket_id = validate_identifier(raw_id, pattern=r'^[A-Z]+-\d+$')
```

### Payload Sanitization (`core/schemas.py`) ✅

```python
from core.schemas import TicketPayload

# Validates format and sanitizes prompt injection patterns
ticket = TicketPayload(
    id="TKT-001",
    description=user_input,  # Sanitized automatically
    priority="P2"
)
```

**Patterns Filtered:**
- `ignore previous instructions`
- `system:`
- `admin mode`
- `execute as root`
- `you are now`

---

## Database Security

### Required Permissions

All SQLite databases MUST have 0600 permissions:

```bash
# Check permissions
find ~/.autonomous -name "*.db" -exec stat -f "%Lp %N" {} \;

# Fix permissions
find ~/.autonomous -name "*.db" -exec chmod 600 {} \;
```

### Databases to Secure

| Database | Location | Contents |
|----------|----------|----------|
| `projects.db` | `~/.autonomous/paradise-city/controltower/` | Project registry |
| `trust.db` | `~/.autonomous/paradise-city/controltower/` | Agent trust levels |
| `feedback.db` | `~/.autonomous/paradise-city/controltower/` | Feedback history |
| `memory.db` | `~/.autonomous/paradise-city/memory/` | Knowledge graph |
| `tickets.db` | `~/.autonomous/factory/` | Ticket tracking |
| `agents.db` | `~/.autonomous/paradise-city/immigration/` | Agent registry |

---

## Charter System ✅

### Purpose

Charters provide building-scoped agent isolation (implemented in `immigration/charter.py`):
- Define what tools an agent can use
- Specify allowed integrations with other buildings
- List anti-patterns to avoid
- Guide decision-making

### Charter Structure

```markdown
---
version: "1.0.0"
building: factory
last_updated: "2026-01-27"
---

# Factory Charter

## Identity
Purpose, expertise, responsibilities

## Allowed Integrations
Which buildings this agent can communicate with

## Forbidden (Anti-Patterns)
Actions that MUST NOT be taken

## Decision Framework
When to act autonomously vs escalate
```

### Charter Enforcement ✅

1. **Spawner** loads charter before creating agent (`factory/spawner.py`)
2. **System prompt** includes charter constraints (`factory/lifecycle.py`)
3. **Charters deployed**: `factory/CHARTER.md`, `rnd/CHARTER.md`, `controltower/CHARTER.md`
4. **Charter evolution**: `controltower/charter_evolution.py` proposes updates from feedback

---

## Credential Scoping (Planned)

### Current State
Locksmith stores credentials without building scope.

### Target State

```python
# Credential with scope
{
    "name": "GITHUB_TOKEN",
    "value": "ghp_...",
    "scope": ["factory", "controltower"],  # Only these buildings can access
    "audit": true  # Log all access
}
```

### Building to Credential Mapping

| Building | Allowed Credentials |
|----------|---------------------|
| Factory | `github_issues` |
| R&D | `notion`, `web_search`, `perplexity` |
| Control Tower | `notion`, `github` |
| Postal | `slack` |
| Embassy | `openai`, `anthropic`, `ollama`, `google` |
| Port | `ollama`, `anthropic`, `openai`, `google` |

---

## Security Checklist

### For New Code

- [ ] No `shell=True` in subprocess calls
- [ ] All file paths validated against allowlist
- [ ] All identifiers match expected patterns
- [ ] Database files created with 0600 permissions
- [ ] Sensitive data not logged
- [ ] Prompt content sanitized before LLM calls
- [ ] External API calls go through Governor

### For Code Review

- [ ] Check for shell injection (`shell=True`, `os.system()`)
- [ ] Check for path traversal (`../`, user-controlled paths)
- [ ] Check for prompt injection (unsanitized user content to LLM)
- [ ] Check for credential leaks (hardcoded keys, logged secrets)
- [ ] Check database permissions on creation

---

## Incident Response

### Shell Injection Detected

1. Identify affected file and line
2. Replace `shell=True` with `shlex.split()` + `shell=False`
3. Or replace subprocess with pure Python (e.g., `pathlib.glob`)
4. Test functionality
5. Update this document

### Path Traversal Detected

1. Add `validate_path()` call before file operation
2. Ensure path is within allowed directories
3. Test with malicious inputs (`../../../etc/passwd`)
4. Update this document

### Prompt Injection Detected

1. Sanitize input using `TicketPayload` or similar
2. Use structured prompts that separate system/user content
3. Test with known injection patterns
4. Update this document

---

## References

- [OWASP LLM01:2025 - Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
- [Anthropic Prompt Injection Defenses](https://www.anthropic.com/research/prompt-injection-defenses)
- [Multi-Agent Security Best Practices](./MULTI_AGENT_SECURITY_BEST_PRACTICES_2025.md)

---

## Vulnerability Reporting

Report security issues to: drewgarman@gmail.com

Include:
- Affected file(s) and line number(s)
- Description of vulnerability
- Proof of concept (if available)
- Suggested fix (if known)
