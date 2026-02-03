# Jail Protocol

**Building:** Jail
**Purpose:** Isolation services for untrusted workloads
**Status:** Active
**Last Updated:** 2026-02-03
**Completion:** 100%

---

## The Metaphor

The Jail is Paradise City's security perimeter. It provides isolation for untrusted code execution, network quarantine for external services, and failure isolation through circuit breakers. When a workload cannot be trusted, it runs in the Jail.

## Functions

### 1. Network Isolation
Containerized workloads run with restricted network access:
```
QUARANTINE: Default deny, explicit whitelist
OPENCLAW: Slack + Anthropic + Ollama only
DEFAULT: Full lockdown
```

### 2. Code Sandboxing
Docker containers with security hardening:
- Dropped capabilities (all non-essential)
- No new privileges
- Read-only root filesystem
- Resource limits (CPU, memory, disk)

### 3. Failure Isolation
Circuit breakers prevent cascading failures:
```
CLOSED → (failure threshold) → OPEN → (recovery timeout) → HALF_OPEN → (success) → CLOSED
```

### 4. Resource Limiting
Enforce hard limits on container resources:
- Memory caps
- CPU quotas
- Disk space limits
- Network bandwidth (via pf firewall)

## Files

| File | Purpose |
|------|---------|
| `containers/manager.py` | Container lifecycle management |
| `containers/policies.py` | Security policy definitions |
| `network/firewall.py` | macOS pf firewall rule management |
| `network/whitelist.py` | Endpoint whitelist definitions |
| `circuit_breaker/breaker.py` | Generic circuit breaker implementation |
| `config/openclaw.yaml` | OpenClaw network policy |
| `config/default.yaml` | Default restrictive policy |

## Integration

- **From Control Tower:** Receive isolation directives
- **To Factory:** Provide isolated execution environments
- **To Postal:** Escalate security incidents
- **From Governor:** Budget approval for container resources

## CLI

```bash
python -m jail.containers.manager incarcerate --policy openclaw --name test-agent
python -m jail.containers.manager release --name test-agent
python -m jail.containers.manager status --name test-agent
python -m jail.containers.manager quarantine --name test-agent --reason "suspicious activity"
```

---

## Container Lifecycle

```
INCARCERATE → RUNNING → (normal exit) → RELEASED
                 ↓
           (failure)
                 ↓
         QUARANTINED → (review) → RELEASED | DESTROYED
```

## Security Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                        Spawn Request                            │
└────────────────────────────────┬────────────────────────────────┘
                                 ↓
                    ┌─────────────────────────┐
                    │ 1. Validate policy name │──→ Reject if invalid
                    └─────────────────────────┘
                                 ↓
                    ┌─────────────────────────┐
                    │ 2. Load security policy │──→ Cap drop, no-new-privs
                    └─────────────────────────┘
                                 ↓
                    ┌─────────────────────────┐
                    │ 3. Apply network rules  │──→ pf firewall whitelist
                    └─────────────────────────┘
                                 ↓
                    ┌─────────────────────────┐
                    │ 4. Set resource limits  │──→ CPU, memory, disk
                    └─────────────────────────┘
                                 ↓
                    ┌─────────────────────────┐
                    │ 5. Start container      │──→ Docker with hardening
                    └─────────────────────────┘
                                 ↓
                         Container Running
```

---

## Circuit Breaker States

| State | Description | Behavior |
|-------|-------------|----------|
| CLOSED | Normal operation | Requests pass through, failures counted |
| OPEN | Circuit tripped | Requests fail fast, no execution |
| HALF_OPEN | Testing recovery | Limited requests, success closes circuit |

### Thresholds

| Metric | Default | Description |
|--------|---------|-------------|
| Failure Threshold | 3 | Failures before circuit opens |
| Success Threshold | 2 | Successes in half-open to close |
| Timeout | 60s | Time in open state before half-open |

---

## Network Policies

Paradise City uses tiered network policies aligned with OWASP Top 10 for LLM Applications (2025):

### Policy Tiers (Least to Most Permissive)

| Policy | Use Case | Network Access | Resources |
|--------|----------|----------------|-----------|
| **minimal** | Sandboxed code execution | Localhost only | 512MB / 0.25 CPU |
| **default** | Basic local services | Localhost + local ports | 1GB / 0.5 CPU |
| **openclaw** | AI agent operations | + AI providers, Slack, productivity | 4GB / 2 CPU |
| **research** | Research tasks | + Search APIs, docs, registries | 8GB / 4 CPU |
| **development** | Full dev access | + GitHub, package install, deploy | 16GB / 8 CPU |

### Minimal Policy
Maximum restriction for sandboxed code execution:
- Localhost only (Ollama API)
- No external network access
- For pure computation workloads

### Default Policy
Basic restriction with local services:
- Localhost (Ollama, MCP services)
- No external network access

### OpenClaw Policy
AI agent operations with controlled external access:
- **AI Providers:** Anthropic, OpenAI, Google Gemini, Groq, Together, Fireworks
- **Communication:** Slack (main, subdomains, webhooks)
- **Productivity:** Notion API, Linear API
- **Observability:** LangSmith, Langfuse, Helicone, Datadog, Braintrust
- **Version Control:** GitHub API only (not github.com)
- **Local:** Ollama, PostgreSQL, Redis

### Research Policy
Extended access for research tasks (includes all OpenClaw):
- **Research APIs:** Perplexity, Firecrawl, Jina, Tavily, Exa, Serper
- **Documentation:** Python docs, Anthropic docs, MDN
- **Package Registries:** PyPI, npm registry, crates.io (read-only)

### Development Policy
Full development access (includes all Research):
- **Full GitHub:** github.com, *.github.com, assets, objects
- **GitLab:** gitlab.com, *.gitlab.com
- **Package Install:** PyPI files, npm CDN
- **Cloud Deploy:** Railway, Netlify, Vercel

### Blocklist Philosophy
Based on defense-in-depth principles:

1. **Always Blocked:**
   - Private networks (10.x, 172.x, 192.168.x) - prevent lateral movement
   - Messaging platforms (Signal, WhatsApp, Telegram, Discord) - exfiltration vectors
   - Competitors (clawhub.ai)

2. **Tiered Access:**
   - Full GitHub access only in `development` tier
   - Social media blocked in all tiers
   - Email services blocked (use Slack/Notion for communication)

---

## Anti-Patterns

| Anti-Pattern | Why Bad | Fix |
|--------------|---------|-----|
| **Running without policy** | No isolation, full network | Always specify policy |
| **Ignoring circuit state** | Cascading failures | Check breaker before execution |
| **Hardcoded IPs** | Brittle, security risk | Use DNS names in whitelist |
| **Skipping resource limits** | Resource exhaustion | Always set memory/CPU caps |

---

## Recovery Playbooks

### Container Stuck
1. Check container status: `docker ps -a | grep jail-`
2. Force stop if needed: `docker stop -t 0 <container_id>`
3. Clean up state files in `~/.autonomous/paradise-city/jail/`
4. Re-incarcerate with fresh state

### Circuit Breaker Stuck Open
1. Check failure log in `~/.autonomous/paradise-city/jail/breakers/`
2. If underlying issue fixed, reset breaker via CLI
3. Monitor half-open state for recovery

### Network Policy Not Applied
1. Verify pf is enabled: `sudo pfctl -s info`
2. Check anchor exists: `sudo pfctl -a jail -s rules`
3. Reapply policy via `firewall.py apply`

---

## Observability

### Key Metrics
- **Incarceration Rate:** Containers started/hour
- **Quarantine Rate:** Emergency isolations/day
- **Circuit Trip Rate:** Breaker opens/hour
- **Resource Utilization:** Container CPU/memory usage

### Health Signals
```bash
# Check container count
docker ps | grep jail- | wc -l

# Check circuit breaker states
python -m jail.circuit_breaker.breaker status

# Check active network policies
sudo pfctl -a jail -s rules
```

---

## Expert Patterns

### Defense in Depth
Layer security controls:
1. Network isolation (pf firewall)
2. Container hardening (capabilities, privileges)
3. Resource limits (cgroups)
4. Monitoring (alerting via Postal)

### Fail Secure
When in doubt, fail closed:
- Unknown policy → use default (most restrictive)
- Network error → deny access
- Resource exhaustion → terminate container

### Circuit Breaker Composition
Chain breakers for complex workflows:
```python
outer_breaker = CircuitBreaker("workflow")
inner_breaker = CircuitBreaker("api_call")

with outer_breaker:
    with inner_breaker:
        # Protected operation
```
