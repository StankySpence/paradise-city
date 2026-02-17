# Paradise City Security Architecture

**Version:** 1.0.0  
**Last Updated:** 2026-02-16  
**Classification:** INTERNAL  
**Status:** ✅ All Hardening Sprints Complete

---

## Security Model

Paradise City implements **defense-in-depth** security for multi-agent orchestration. Security is not a single layer but multiple overlapping controls.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           SECURITY LAYERS                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Layer 6: CONTAINER ISOLATION (Jail)                                        │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │ Docker containers, network firewall, circuit breaker                 │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  Layer 5: AGENT ISOLATION                                                   │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │ Charter System, credential scoping, swarm budget gates               │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  Layer 4: MONITORING & HEALTH                                               │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │ Street Sweeper, Radar, TimeKeeper, audit logging                     │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  Layer 3: APPROVAL WORKFLOW                                                 │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │ Postal escalation, Governor gates, debt ledger                       │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  Layer 2: AUTHENTICATION & AUTHORIZATION                                    │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │ Locksmith vault, Trust Ladder, worker passes                         │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  Layer 1: INPUT VALIDATION                                                  │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │ Path validation, identifier patterns, payload sanitization           │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Layer 1: Input Validation

### Path Validation (`core/security.py`)

All file paths must be validated against allowed base directories:

```python
from core.security import validate_path, PathValidationError

ALLOWED_BASES = [
    Path.home() / ".autonomous",
    Path.home() / "DEV" / "paradise-city",
    Path.home() / ".claude",
]

try:
    safe_path = validate_path(user_input)
except PathValidationError:
    # Handle invalid path - reject request
```

**Blocks:** Path traversal (`../../../etc/passwd`), directory escape

### Identifier Validation (`core/security.py`)

All identifiers must match expected patterns:

```python
from core.security import validate_identifier

# Ticket IDs: TKT-123
ticket_id = validate_identifier(raw_id, pattern=r'^[A-Z]+-\d+$')

# Building names: lowercase with underscores
building = validate_identifier(name, pattern=r'^[a-z][a-z0-9_]*$')
```

**Blocks:** Injection attacks via malformed IDs

### Payload Sanitization (`core/schemas.py`)

Prompt injection patterns are filtered:

```python
from core.schemas import TicketPayload

# Sanitizes automatically
sanitized = TicketPayload(description=user_input)
```

**Blocked Patterns:**
- `ignore previous instructions`
- `system:`
- `admin mode`
- `execute as root`
- `you are now`

---

## Layer 2: Authentication & Authorization

### Locksmith Vault (`locksmith/`)

AES-256-GCM encrypted credential storage.

```
┌─────────────────────────────────────────────────────┐
│                  LOCKSMITH ARCHITECTURE             │
├─────────────────────────────────────────────────────┤
│                                                     │
│  Master Key ───────► macOS Keychain                 │
│       │                                             │
│       ▼                                             │
│  ┌─────────────┐                                    │
│  │   Vault     │◄─── Credentials (AES-256-GCM)     │
│  │  (SQLite)   │                                    │
│  └──────┬──────┘                                    │
│         │                                           │
│         ▼                                           │
│  ┌─────────────┐                                    │
│  │  Audit Log  │───► All access logged              │
│  └─────────────┘                                    │
│                                                     │
└─────────────────────────────────────────────────────┘
```

**Security Properties:**
- Master key never stored in code
- Per-credential encryption
- Access audit trail
- Planned: scope-based access control

### Trust Ladder (`controltower/trust.py`)

Agents operate at trust levels determining review requirements:

| Level | Description | Review Required | Promotion Criteria |
|-------|-------------|-----------------|-------------------|
| **L0** | New agent | Everything | 10 successful tasks |
| **L1** | Some track record | P1+ priority | 25 successful tasks |
| **L2** | Established trust | P0 only | 50 successful tasks |
| **L3** | Fully autonomous | Exceptions only | Manual review |

**Trust Signals:**
- `DB/DBN` (Don't Blame / Don't Blame Next) - Self-correction success
- `DBYC` (Don't Be Your Chef) - Critical failure, human intervened

**Code:**
```python
from controltower import get_trust_manager

trust = get_trust_manager()
level = trust.get_level(agent_id)
if level == TrustLevel.L0:
    require_review(output)
```

### Worker Passes (`factory/passes.py`)

Access control for ticket types:

```python
from factory.passes import PassManager, WorkerPass

# L0 agents get supervised pass
# L3 agents get autonomous pass
pass_type = WorkerPass.for_trust_level(trust_level)
```

---

## Layer 3: Approval Workflow

### Postal Escalation (`postal/escalation.py`)

Human-in-the-loop for sensitive operations:

```
┌─────────────────────────────────────────────────────┐
│              APPROVAL WORKFLOW                       │
├─────────────────────────────────────────────────────┤
│                                                     │
│  Sensitive Operation                                │
│        │                                            │
│        ▼                                            │
│  ┌─────────────┐                                    │
│  │ Risk Check  │───► Low risk? Auto-approve         │
│  └──────┬──────┘                                    │
│         │ High risk                                  │
│         ▼                                           │
│  ┌─────────────┐                                    │
│  │ Create Req  │                                    │
│  └──────┬──────┘                                    │
│         │                                           │
│         ▼                                           │
│  ┌─────────────┐                                    │
│  │ Slack Alert │───► Human reviews                  │
│  └──────┬──────┘                                    │
│         │                                           │
│    ┌────┴────┐                                      │
│    ▼         ▼                                      │
│ Approve   Reject                                    │
│    │         │                                      │
│    ▼         ▼                                      │
│ Execute   Block                                     │
│                                                     │
└─────────────────────────────────────────────────────┘
```

### Governor Gates (`controltower/governor/`)

Budget-based circuit breaker:

```python
from controltower.governor import get_governor, PressureLevel

governor = get_governor(total_budget=25.0)
approved, msg = governor.request_spawn("factory", cost=0.10)

# Pressure levels
# NORMAL  (<50% used)  → All gates open
# ELEVATED (50-75%)   → Review large requests
# HIGH     (75-90%)   → Ollama-first policy
# CRITICAL (>90%)     → Emergency mode, human only
```

### Debt Ledger (`DEBUG_LEDGER.md`)

Approval tracking for audit:

| ID | Request | Decision | Approver | Timestamp |
|----|---------|----------|----------|-----------|
| DL-001 | Factory spawn $5 | Approved | drewgarman@gmail.com | 2026-02-16 |

---

## Layer 4: Monitoring & Health

### Street Sweeper (`streetsweeper/`)

40+ automated health checks:

| Check | Purpose | Severity |
|-------|---------|----------|
| Building importable | Can Python import building? | Critical |
| Governor reachable | Budget tracking functional | Critical |
| Database integrity | SQLite PRAGMA check | High |
| File permissions | 0600 on DB files | High |
| Stale handoffs | Postal delivery health | Medium |

**Auto-Repair:**
```python
# streetsweeper/remediation.py
def fix_corrupted_json(path):
    """Restore from backup."""
    backup = find_latest_backup(path)
    shutil.copy(backup, path)
```

### Radar (`controltower/radar.py`)

Continuous monitoring daemon:

```
Scan every 60s:
├── Stuck directives (>1 hour)
├── Stale tickets (>30 min)
├── Orphaned work (no updates)
└── Budget anomalies
```

### TimeKeeper (`controltower/timekeeper.py`)

Task duration tracking:

```python
from controltower.timekeeper import get_timekeeper

timekeeper = get_timekeeper()
timekeeper.start_task(task_id)
# ... work ...
duration = timekeeper.end_task(task_id)
# Alert if duration > expected
```

### Audit Logging

All security events logged:

```python
# locksmith/audit.py
AuditEntry(
    timestamp=datetime.utcnow(),
    credential="GITHUB_TOKEN",
    action="read",
    building="factory",
    agent_id="agent-123",
    success=True
)
```

---

## Layer 5: Agent Isolation

### Charter System (`immigration/charter.py`)

Building-scoped capabilities via CHARTER.md files:

```markdown
---
version: "1.0.0"
building: factory
---

# Factory Charter

## Identity
Purpose: Task execution and orchestration

## Allowed Integrations
- controltower (governor, registry)
- immigration (spawning)
- testtrack (verification)

## Forbidden (Anti-Patterns)
- NEVER commit to main without review
- NEVER delete data without backup
- NEVER ignore test failures

## Decision Framework
- Budget < $1: Autonomous
- Budget > $1: Request approval
```

**Enforcement:**
1. Spawner loads charter before creating agent
2. System prompt includes charter constraints
3. Charter evolution via feedback

### Swarm Budget Gates

Pre-spawn approval per Claude agent:

```python
# Before swarm launch
governor = get_governor()
for agent in swarm:
    approved, _ = governor.request_spawn(
        building="immigration",
        cost=agent.estimated_cost
    )
    if not approved:
        skip_or_defer(agent)
```

### Credential Scoping (Planned)

Per-building credential access:

```python
# Planned feature
{
    "name": "GITHUB_TOKEN",
    "value": "ghp_...",
    "scope": ["factory", "controltower"],
    "audit": true
}
```

### Watchdog (`immigration/watchdog.py`)

Orphan detection for swarm agents:

```python
# Every 5 minutes
orphans = watchdog.find_orphans(timeout=300)
for orphan in orphans:
    watchdog.terminate(orphan.pid)
    governor.record_waste(orphan.cost)
```

---

## Layer 6: Container Isolation

### Jail Architecture (`jail/`)

```
┌─────────────────────────────────────────────────────────────────┐
│                     HOST SYSTEM (macOS)                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  PARADISE CITY PROCESS                                  │   │
│  │  - Python runtime                                       │   │
│  │  - All buildings                                        │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│                              ▼                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  DOCKER DAEMON                                          │   │
│  │  - Network: jail-network (isolated)                     │   │
│  │  - Resources: 4GB RAM, 2 CPU                            │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│                              ▼                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  OPENCLAW-MAYOR CONTAINER                               │   │
│  │  - Non-root user (mayor)                                │   │
│  │  - No host filesystem access                            │   │
│  │  - Limited network (whitelist)                          │   │
│  │  - Cerebras API only                                    │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### Container Configuration

```yaml
# docker-compose.yml
services:
  openclaw-mayor:
    image: openclaw-mayor:latest
    mem_limit: 4g
    cpus: 2
    user: "1000:1000"  # Non-root
    read_only: true     # Read-only root fs
    volumes:
      - mayor-data:/app/data  # Only writable volume
    networks:
      - jail-network
    environment:
      - OLLAMA_HOST=http://host.docker.internal:11434
```

### Network Firewall

Host-level pf rules (whitelist-only):

```
# /etc/pf.conf
block all
pass inet proto tcp from 172.18.0.0/16 to any port {443, 11434}
```

### Circuit Breaker

Automatic failure isolation:

```python
# After 3 consecutive failures
circuit_state = OPEN

# New requests fail fast
def call_external():
    if circuit_state == OPEN:
        raise CircuitOpenError()
    # ... normal call ...

# After timeout, try HALF-OPEN
time.sleep(circuit_timeout)
circuit_state = HALF_OPEN
```

---

## API Key Management

### Storage

| Key Type | Location | Access |
|----------|----------|--------|
| Master Key | macOS Keychain | System only |
| API Keys | Locksmith vault | Building-scoped |
| GitHub Token | Locksmith vault | Factory only |
| Slack Tokens | Locksmith vault | Postal only |

### Rotation

```bash
# 1. Add new key to Locksmith
python -m locksmith add GITHUB_TOKEN_NEW --value="ghp_new"

# 2. Update building to use new key
# (Building config change)

# 3. Verify functionality
python integration_test.py

# 4. Remove old key
python -m locksmith remove GITHUB_TOKEN_OLD
```

### Environment Variables

For Docker containers only:

```yaml
environment:
  - CEREBRAS_API_KEY=${CEREBRAS_API_KEY}  # Injected at runtime
  - GITHUB_TOKEN=${GITHUB_TOKEN_READONLY} # Limited permissions
```

**No keys in:**
- Source code
- Git history
- Docker images
- Logs

---

## Secret Storage (.secrets/)

### Directory Structure

```
~/.secrets/
├── paradise-city/
│   ├── vault.db          # Encrypted credentials
│   ├── vault.db.key      # Master key reference
│   └── audit.log         # Access log
└── .gitignore            # Never commit
```

### File Permissions

| File | Permission | Owner |
|------|------------|-------|
| `vault.db` | 0600 | User |
| `audit.log` | 0600 | User |
| `*.key` | 0400 | User |

### Backup

```bash
# Encrypted backup to cloud
locksmith backup --encrypt --destination=s3://paradise-backup/
```

---

## SSH Key Handling

### Key Location

```
~/.ssh/
├── id_ed25519              # Primary key
├── id_ed25519.pub          # Public key
├── id_ed25519_paradise     # Paradise-specific key
└── config                  # Host configurations
```

### Usage Patterns

```python
# Factory uses SSH for Git operations
from locksmith import get_ssh_key

key = get_ssh_key("paradise")
git.clone(url, key=key)
```

### Agent Restrictions

- Agents cannot read `~/.ssh/`
- SSH operations go through approved wrapper
- Keys never logged or exposed

---

## Security Checklist

### For New Code

- [ ] No `shell=True` in subprocess
- [ ] All paths validated with `validate_path()`
- [ ] All identifiers validated with `validate_identifier()`
- [ ] Database files created with 0600 permissions
- [ ] Sensitive data not logged
- [ ] Prompts sanitized before LLM calls
- [ ] External APIs go through Governor

### For Code Review

- [ ] Check for shell injection vectors
- [ ] Check for path traversal (`../`)
- [ ] Check for prompt injection
- [ ] Check for credential leaks
- [ ] Verify database permissions
- [ ] Verify audit logging

### For Deployment

- [ ] Locksmith vault initialized
- [ ] Database permissions 0600
- [ ] Log rotation configured
- [ ] Backup strategy in place
- [ ] Monitoring alerts active

---

## Incident Response

### Shell Injection Detected

1. **Immediate:** Stop affected process
2. **Identify:** Find affected file and line
3. **Fix:** Replace `shell=True` with `shlex.split()`
4. **Test:** Verify functionality
5. **Document:** Update security log

### Path Traversal Detected

1. **Immediate:** Block request
2. **Add:** `validate_path()` call before file operation
3. **Test:** Verify malicious input rejected
4. **Scan:** Check for similar patterns

### Credential Leak Detected

1. **Immediate:** Revoke leaked credential
2. **Rotate:** Generate new key
3. **Update:** Deploy new key
4. **Audit:** Review access logs
5. **Prevent:** Add pre-commit hook

---

## Compliance

### OWASP LLM Top 10

| Risk | Mitigation | Status |
|------|------------|--------|
| LLM01: Prompt Injection | Payload sanitization | ✅ |
| LLM02: Insecure Output | Output validation | ✅ |
| LLM03: Training Data Poisoning | Controlled training | N/A |
| LLM04: DoS | Governor rate limiting | ✅ |
| LLM05: Supply Chain | Dependency pinning | ✅ |
| LLM06: Sensitive Data | Locksmith encryption | ✅ |
| LLM07: Permission Issues | Trust ladder | ✅ |
| LLM08: Excessive Agency | Charter system | ✅ |
| LLM09: Overreliance | Human-in-the-loop | ✅ |
| LLM10: Model Theft | No model hosting | N/A |

### References

- [OWASP LLM Top 10](https://genai.owasp.org/llmrisk/)
- [Anthropic Prompt Injection](https://www.anthropic.com/research/prompt-injection-defenses)

---

## Related Documents

- [OVERVIEW.md](./OVERVIEW.md) - System architecture
- [BUILDINGS.md](./BUILDINGS.md) - Building details
- `SECURITY.md` (root) - High-level security policy
- `*/PROTOCOL.md` - Building-specific security notes
