# Agent Isolation Whitelist/Blocklist Update Plan

**Date:** 2026-02-03
**Status:** Planning
**Source Research:** [Paradise City: Agent Framework Analysis](https://docs.google.com/document/d/1mo3Dx8JJSfiI9Fuh-G5UVMxvLlWVCmbNKSWocmJIy_k/edit)

---

## Executive Summary

This plan addresses inadequate network whitelists and blocklists in the Paradise City jail isolation system. The current policies are too narrow for practical 24/7 agent operation and contain contradictions (e.g., blocking GitHub while agents need it for development tasks).

### Key Research Findings from Framework Analysis

1. **OWASP Top 10 for LLM Applications (2025) Compliance**
   - LLM01 (Prompt Injection): Router agent sanitizes inputs before worker agents
   - LLM06 (Excessive Agency): Principle of Least Privilege with scoped tokens
   - LLM03 (Supply Chain): SBOM approach for AI models

2. **Defense-in-Depth Architecture**
   - Tiered sandboxing: gVisor (default) → Firecracker (high-risk) → Kata (complex workloads)
   - Locksmith Pattern: Short-lived JIT tokens, agents possess "identities" not permanent keys

3. **FinOps Controls**
   - Token Budgeting per task
   - Circuit Breakers for API call anomalies (500% spike triggers freeze)
   - Caching via semantic hashing

---

## Current State Analysis

### Existing Whitelists (PROBLEMATIC)

**OPENCLAW_WHITELIST** (jail/network/whitelist.py:70-77):
```python
WhitelistEntry(host="slack.com", port=443)
WhitelistEntry(host="*.slack.com", port=443)
WhitelistEntry(host="api.anthropic.com", port=443)
WhitelistEntry(host="localhost", port=11434)  # Ollama
WhitelistEntry(host="127.0.0.1", port=11434)
WhitelistEntry(host="localhost", port=8100)
```

**Problems:**
- Missing critical development endpoints (GitHub API, npm, PyPI)
- Missing AI services (OpenAI, Google, Gemini)
- Missing productivity tools (Notion, Linear)
- Missing observability (LangSmith, Langfuse, Helicone, Datadog)

**RESEARCH_WHITELIST** (jail/network/whitelist.py:80-89):
```python
# Same as OPENCLAW plus:
WhitelistEntry(host="api.perplexity.ai", port=443)
WhitelistEntry(host="api.firecrawl.dev", port=443)
WhitelistEntry(host="r.jina.ai", port=443)
```

**Problems:**
- Still too narrow for research agent workflows
- Missing web scraping targets, documentation sites

### Existing Blocklists (CONTRADICTORY)

**BUILTIN_BLOCKED["openclaw"]** (jail/network/whitelist.py:101-110):
```python
"100.0.0.0/8",      # Internal networks - OK
"clawhub.ai",       # Competitor - OK
"github.com",       # WRONG - agents need GitHub
"gitlab.com",       # May be needed
"bitbucket.org",    # May be needed
"signal.org",       # Messaging - OK to block
"whatsapp.com",     # Messaging - OK to block
"telegram.org",     # Messaging - OK to block
```

**Critical Issue:** Blocking `github.com` prevents:
- Fetching dependencies via raw.githubusercontent.com
- GitHub API calls for PR/issue management
- Clone operations for code review

---

## Sprint Plan

### Sprint 1: Define New Policy Tiers
**Goal:** Create policy hierarchy matching actual agent use cases

#### Task 1.1: Define MINIMAL Policy
- **File:** `jail/network/whitelist.py`
- **Change:** Add `MINIMAL_WHITELIST` for sandboxed code execution
- **Validation:**
  ```bash
  python -c "from jail.network.whitelist import MINIMAL_WHITELIST; print(len(MINIMAL_WHITELIST))"
  ```

**Content:**
```python
MINIMAL_WHITELIST: list[WhitelistEntry] = [
    # Local only - for sandboxed code execution
    WhitelistEntry(host="localhost", port=11434, description="Ollama API"),
    WhitelistEntry(host="127.0.0.1", port=11434, description="Ollama API"),
]
```

#### Task 1.2: Update OPENCLAW Policy (AI Agent Operations)
- **File:** `jail/network/whitelist.py`
- **Change:** Expand to include all necessary AI and productivity services

**New OPENCLAW_WHITELIST:**
```python
OPENCLAW_WHITELIST: list[WhitelistEntry] = [
    # --- Local Services ---
    WhitelistEntry(host="localhost", port=11434, description="Ollama API"),
    WhitelistEntry(host="127.0.0.1", port=11434, description="Ollama API"),
    WhitelistEntry(host="localhost", port=8100, description="Local MCP services"),
    WhitelistEntry(host="localhost", port=5432, description="Local PostgreSQL"),
    WhitelistEntry(host="localhost", port=6379, description="Local Redis"),

    # --- AI Providers ---
    WhitelistEntry(host="api.anthropic.com", port=443, description="Anthropic/Claude API"),
    WhitelistEntry(host="api.openai.com", port=443, description="OpenAI API"),
    WhitelistEntry(host="generativelanguage.googleapis.com", port=443, description="Google Gemini API"),
    WhitelistEntry(host="api.groq.com", port=443, description="Groq API"),
    WhitelistEntry(host="api.together.xyz", port=443, description="Together AI API"),
    WhitelistEntry(host="api.fireworks.ai", port=443, description="Fireworks AI API"),

    # --- Communication ---
    WhitelistEntry(host="slack.com", port=443, description="Slack main"),
    WhitelistEntry(host="*.slack.com", port=443, description="Slack subdomains"),
    WhitelistEntry(host="hooks.slack.com", port=443, description="Slack webhooks"),

    # --- Productivity Tools ---
    WhitelistEntry(host="api.notion.com", port=443, description="Notion API"),
    WhitelistEntry(host="api.linear.app", port=443, description="Linear API"),

    # --- Observability (per FinOps research) ---
    WhitelistEntry(host="api.smith.langchain.com", port=443, description="LangSmith"),
    WhitelistEntry(host="*.langfuse.com", port=443, description="Langfuse"),
    WhitelistEntry(host="api.helicone.ai", port=443, description="Helicone"),
    WhitelistEntry(host="*.datadoghq.com", port=443, description="Datadog"),
    WhitelistEntry(host="api.braintrust.dev", port=443, description="Braintrust"),

    # --- Version Control (READ-ONLY recommended) ---
    WhitelistEntry(host="api.github.com", port=443, description="GitHub API"),
    WhitelistEntry(host="raw.githubusercontent.com", port=443, description="GitHub raw content"),
]
```

#### Task 1.3: Update RESEARCH Policy (Extended Access)
- **File:** `jail/network/whitelist.py`
- **Change:** Add research and web access endpoints

**New RESEARCH_WHITELIST:**
```python
RESEARCH_WHITELIST: list[WhitelistEntry] = [
    # --- Include all OPENCLAW entries ---
    *OPENCLAW_WHITELIST,

    # --- Research APIs ---
    WhitelistEntry(host="api.perplexity.ai", port=443, description="Perplexity API"),
    WhitelistEntry(host="api.firecrawl.dev", port=443, description="Firecrawl API"),
    WhitelistEntry(host="r.jina.ai", port=443, description="Jina Reader API"),
    WhitelistEntry(host="api.tavily.com", port=443, description="Tavily Search API"),
    WhitelistEntry(host="api.exa.ai", port=443, description="Exa Search API"),
    WhitelistEntry(host="api.serper.dev", port=443, description="Serper Google Search"),

    # --- Documentation Sites ---
    WhitelistEntry(host="docs.python.org", port=443, description="Python docs"),
    WhitelistEntry(host="docs.anthropic.com", port=443, description="Anthropic docs"),
    WhitelistEntry(host="platform.openai.com", port=443, description="OpenAI docs"),
    WhitelistEntry(host="developer.mozilla.org", port=443, description="MDN Web Docs"),

    # --- Package Registries (READ-ONLY) ---
    WhitelistEntry(host="pypi.org", port=443, description="PyPI"),
    WhitelistEntry(host="registry.npmjs.org", port=443, description="npm registry"),
    WhitelistEntry(host="crates.io", port=443, description="Rust crates"),
]
```

#### Task 1.4: Create DEVELOPMENT Policy (Full Dev Access)
- **File:** `jail/network/whitelist.py`
- **Change:** Add comprehensive development whitelist

**New DEVELOPMENT_WHITELIST:**
```python
DEVELOPMENT_WHITELIST: list[WhitelistEntry] = [
    # --- Include all RESEARCH entries ---
    *RESEARCH_WHITELIST,

    # --- Full GitHub Access ---
    WhitelistEntry(host="github.com", port=443, description="GitHub main"),
    WhitelistEntry(host="*.github.com", port=443, description="GitHub subdomains"),
    WhitelistEntry(host="github.githubassets.com", port=443, description="GitHub assets"),
    WhitelistEntry(host="objects.githubusercontent.com", port=443, description="GitHub objects"),

    # --- GitLab (if needed) ---
    WhitelistEntry(host="gitlab.com", port=443, description="GitLab main"),
    WhitelistEntry(host="*.gitlab.com", port=443, description="GitLab subdomains"),

    # --- Package Installation ---
    WhitelistEntry(host="files.pythonhosted.org", port=443, description="PyPI files"),
    WhitelistEntry(host="*.npmjs.com", port=443, description="npm CDN"),

    # --- Cloud Services ---
    WhitelistEntry(host="*.railway.app", port=443, description="Railway deployment"),
    WhitelistEntry(host="*.netlify.app", port=443, description="Netlify deployment"),
    WhitelistEntry(host="*.vercel.app", port=443, description="Vercel deployment"),
]
```

---

### Sprint 2: Update Blocklists
**Goal:** Fix contradictions and align with policy tiers

#### Task 2.1: Update OPENCLAW Blocklist
- **File:** `jail/network/whitelist.py`
- **Change:** Remove GitHub from blocklist, keep messaging platforms blocked

**New BUILTIN_BLOCKED["openclaw"]:**
```python
"openclaw": [
    # --- Private Networks ---
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "100.64.0.0/10",  # CGNAT

    # --- Competitors ---
    "clawhub.ai",

    # --- Messaging (exfiltration risk) ---
    "signal.org",
    "*.signal.org",
    "whatsapp.com",
    "*.whatsapp.com",
    "telegram.org",
    "*.telegram.org",
    "discord.com",
    "*.discord.com",

    # --- Social Media (distraction/exfiltration) ---
    "twitter.com",
    "x.com",
    "facebook.com",
    "instagram.com",
    "tiktok.com",

    # --- Email (use approved channels only) ---
    "mail.google.com",
    "outlook.com",
],
```

#### Task 2.2: Update RESEARCH Blocklist
- **File:** `jail/network/whitelist.py`
- **Change:** More permissive but still block messaging

```python
"research": [
    # --- Private Networks ---
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "100.64.0.0/10",

    # --- Messaging (exfiltration risk) ---
    "signal.org",
    "whatsapp.com",
    "telegram.org",

    # --- Competitors ---
    "clawhub.ai",
],
```

#### Task 2.3: Update DEVELOPMENT Blocklist
- **File:** `jail/network/whitelist.py`
- **Change:** Minimal blocking, trust the developer policy

```python
"development": [
    # --- Private Networks ---
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "100.64.0.0/10",

    # --- Messaging only ---
    "signal.org",
    "telegram.org",
],
```

---

### Sprint 3: Update Security Policies
**Goal:** Align container policies with new network tiers

#### Task 3.1: Add MINIMAL_POLICY
- **File:** `jail/containers/policies.py`
- **Change:** Add policy for sandboxed code execution

```python
MINIMAL_POLICY = SecurityPolicy(
    name="minimal",
    description="Maximum restriction - localhost only, for sandboxed code execution",
    cap_drop=["ALL"],
    cap_add=[],
    no_new_privileges=True,
    read_only_rootfs=True,
    user="65534:65534",
    network_policy="minimal",
    resource_limits=ResourceLimits(
        memory="512M",
        memory_swap="512M",
        cpus=0.25,
        cpu_shares=256,
        pids_limit=20,
        disk_quota="1G",
    ),
    allowed_mounts=[],
    env_whitelist=["PATH", "HOME"],
)
```

#### Task 3.2: Update OPENCLAW_POLICY
- **File:** `jail/containers/policies.py`
- **Change:** Expand env_whitelist for new services

```python
OPENCLAW_POLICY = SecurityPolicy(
    name="openclaw",
    description="AI agent operations - Slack, AI providers, productivity tools",
    cap_drop=["ALL"],
    cap_add=["NET_BIND_SERVICE"],
    no_new_privileges=True,
    read_only_rootfs=True,
    user="65534:65534",
    network_policy="openclaw",
    resource_limits=ResourceLimits(
        memory="4G",
        memory_swap="4G",
        cpus=2.0,
        cpu_shares=1024,
        pids_limit=100,
        disk_quota="10G",
    ),
    allowed_mounts=["/tmp/jail-work"],
    env_whitelist=[
        "PATH", "HOME", "LANG",
        # AI Providers
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "GOOGLE_API_KEY",
        "GROQ_API_KEY",
        # Communication
        "SLACK_TOKEN",
        "SLACK_BOT_TOKEN",
        # Productivity
        "NOTION_TOKEN",
        "LINEAR_API_KEY",
        # Observability
        "LANGCHAIN_API_KEY",
        "LANGFUSE_SECRET_KEY",
        "HELICONE_API_KEY",
        "BRAINTRUST_API_KEY",
        # Local
        "OLLAMA_HOST",
    ],
)
```

#### Task 3.3: Update RESEARCH_POLICY
- **File:** `jail/containers/policies.py`
- **Change:** Add research API keys

```python
RESEARCH_POLICY = SecurityPolicy(
    name="research",
    description="Extended network for research - includes search and scraping APIs",
    cap_drop=["ALL"],
    cap_add=["NET_BIND_SERVICE"],
    no_new_privileges=True,
    read_only_rootfs=True,
    user="65534:65534",
    network_policy="research",
    resource_limits=ResourceLimits(
        memory="8G",
        memory_swap="8G",
        cpus=4.0,
        cpu_shares=2048,
        pids_limit=200,
        disk_quota="20G",
    ),
    allowed_mounts=["/tmp/jail-work", "/tmp/jail-cache"],
    env_whitelist=[
        # Include all OPENCLAW vars
        "PATH", "HOME", "LANG",
        "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GOOGLE_API_KEY",
        "SLACK_TOKEN", "OLLAMA_HOST",
        "NOTION_TOKEN", "LINEAR_API_KEY",
        "LANGCHAIN_API_KEY", "BRAINTRUST_API_KEY",
        # Research-specific
        "PERPLEXITY_API_KEY",
        "FIRECRAWL_API_KEY",
        "TAVILY_API_KEY",
        "EXA_API_KEY",
        "SERPER_API_KEY",
    ],
)
```

#### Task 3.4: Add DEVELOPMENT_POLICY
- **File:** `jail/containers/policies.py`
- **Change:** Add policy for development tasks

```python
DEVELOPMENT_POLICY = SecurityPolicy(
    name="development",
    description="Full development access - GitHub, package registries, cloud deployments",
    cap_drop=["ALL"],
    cap_add=["NET_BIND_SERVICE", "SYS_PTRACE"],  # SYS_PTRACE for debugging
    no_new_privileges=True,
    read_only_rootfs=False,  # May need to write for builds
    user="65534:65534",
    network_policy="development",
    resource_limits=ResourceLimits(
        memory="16G",
        memory_swap="16G",
        cpus=8.0,
        cpu_shares=4096,
        pids_limit=500,
        disk_quota="50G",
    ),
    allowed_mounts=["/tmp/jail-work", "/tmp/jail-cache", "/tmp/jail-build"],
    env_whitelist=[
        # Include all RESEARCH vars plus
        "PATH", "HOME", "LANG", "TERM",
        "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GOOGLE_API_KEY",
        "SLACK_TOKEN", "OLLAMA_HOST",
        "NOTION_TOKEN", "LINEAR_API_KEY",
        "PERPLEXITY_API_KEY", "FIRECRAWL_API_KEY",
        # Development-specific
        "GITHUB_TOKEN",
        "NPM_TOKEN",
        "RAILWAY_TOKEN",
        "NETLIFY_AUTH_TOKEN",
        "VERCEL_TOKEN",
    ],
)
```

---

### Sprint 4: Update Documentation
**Goal:** Document new policies and research findings

#### Task 4.1: Update jail/PROTOCOL.md
- **File:** `jail/PROTOCOL.md`
- **Change:** Add policy tier documentation

#### Task 4.2: Update SECURITY.md
- **File:** `SECURITY.md`
- **Change:** Add network isolation details from research

#### Task 4.3: Update CLAUDE.md
- **File:** `CLAUDE.md`
- **Change:** Add policy selection guidance

---

### Sprint 5: Testing and Validation
**Goal:** Verify all policies work correctly

#### Task 5.1: Unit Tests for Whitelists
- **File:** `tests/test_whitelist.py`
- **Validation:**
  ```bash
  pytest tests/test_whitelist.py -v
  ```

#### Task 5.2: Integration Test for Policy Application
- **File:** `tests/test_jail_integration.py`
- **Validation:**
  ```bash
  pytest tests/test_jail_integration.py -v
  ```

#### Task 5.3: Manual Verification
- **Validation:**
  ```bash
  # Test OPENCLAW policy
  python -m jail.network.whitelist is_allowed api.anthropic.com:443 openclaw
  # Should return True

  python -m jail.network.whitelist is_allowed github.com:443 openclaw
  # Should return False (not in openclaw, need development)

  python -m jail.network.whitelist is_allowed github.com:443 development
  # Should return True
  ```

---

## Policy Selection Matrix

| Use Case | Policy | Network Access | Resource Limits |
|----------|--------|----------------|-----------------|
| Sandboxed code execution | `minimal` | Localhost only | 512MB / 0.25 CPU |
| AI agent operations | `openclaw` | AI + Slack + Productivity | 4GB / 2 CPU |
| Research tasks | `research` | + Search APIs + Docs | 8GB / 4 CPU |
| Development work | `development` | + GitHub + Registries | 16GB / 8 CPU |

---

## Blocklist Philosophy

Based on research from the Framework Analysis:

1. **Always Block:**
   - Private networks (10.x, 172.16.x, 192.168.x)
   - Messaging platforms (exfiltration vectors)
   - Competitors

2. **Block by Default, Allow in Higher Tiers:**
   - GitHub (openclaw=no, development=yes)
   - Social media (all tiers=no)
   - Email services (all tiers=no, use Slack/Notion)

3. **Never Block:**
   - AI provider APIs
   - Observability platforms
   - Package registries (in appropriate tiers)

---

## Rollback Plan

If issues are discovered:
1. Revert whitelist.py to previous version
2. Revert policies.py to previous version
3. Run `scripts/clean-state.sh` to clear cached firewall rules
4. Restart any jailed containers

---

## Success Criteria

- [ ] All 4 policy tiers implemented (minimal, openclaw, research, development)
- [ ] GitHub no longer blocked in openclaw tier
- [ ] Observability endpoints added (LangSmith, Langfuse, Helicone, Datadog)
- [ ] AI provider endpoints comprehensive (Anthropic, OpenAI, Google, Groq, Together, Fireworks)
- [ ] Documentation updated with research findings
- [ ] All tests passing
