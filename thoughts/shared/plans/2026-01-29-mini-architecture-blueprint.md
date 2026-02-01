# M4 Mini Autonomous Agent Architecture Blueprint

**Created:** 2026-01-29
**Status:** DRAFT - Pending Review
**Architect:** Claude + Dru

---

## Executive Summary

This blueprint defines the architecture for running **ALL autonomous AI infrastructure** on the M4 Mini (24GB). The Mini becomes the dedicated agent platform running:

1. **Moltbot** - Cline-based agent service (separate Anthropic account for 24/7 ops)
2. **Paradise City** - Full orchestration brain (all 5 annexes)
3. **Finance Sentinel** - Financial monitoring with Grok reasoning

The **M4 Max laptop** keeps Claude Code for interactive work with your main Anthropic account.

**Key Terms:**
- **Claude Code** = Anthropic's CLI tool (laptop, your account)
- **Moltbot** = Cline/Clawdbot rebranded (Mini, separate account)

**Key Benefits:**
- Security isolation: Agents can't access laptop's browser sessions, credit cards, or sensitive data
- Token spend isolation: Separate Anthropic account for Mini agents won't drain your credits
- Clear blast radius: If agents go rogue, they're contained to Mini

---

## System Topology

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              CLOUD SERVICES                                  │
│                                                                             │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐        │
│  │     GitHub      │    │      Slack      │    │     Notion      │        │
│  │   (repos,       │    │   (messages,    │    │    (docs,       │        │
│  │    issues,      │    │    approvals,   │    │     tasks,      │        │
│  │    PRs)         │    │    alerts)      │    │     notes)      │        │
│  └────────┬────────┘    └────────┬────────┘    └────────┬────────┘        │
│           │                      │                      │                  │
└───────────┼──────────────────────┼──────────────────────┼──────────────────┘
            │                      │                      │
            ▼                      ▼                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                       M4 MAX LAPTOP (Interactive Work)                       │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         DRU'S WORKSPACE                              │   │
│  │                                                                      │   │
│  │  • Claude Code CLI (YOUR Anthropic account, interactive sessions)   │   │
│  │  • Browser, email, credit cards (SECURE - no 24/7 agents here)      │   │
│  │  • Slack client (sends commands to Mini agents via @mentions)       │   │
│  │  • Git client (push/pull code)                                       │   │
│  │  • VS Code / Cursor (local editing)                                  │   │
│  │                                                                      │   │
│  │  NO AUTONOMOUS 24/7 AGENTS RUN HERE                                  │   │
│  │  • NO Paradise City daemon                                           │   │
│  │  • NO Moltbot                                                        │   │
│  │  • NO Finance Sentinel                                               │   │
│  │                                                                      │   │
│  │  Security: Blast radius contained - 24/7 agents can't access this   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘

          │ NO DIRECT CONNECTION │
          ▼ (cloud services only) ▼

┌─────────────────────────────────────────────────────────────────────────────┐
│                  M4 MINI (Autonomous Agent Platform)                         │
│                       24GB RAM / 512GB SSD                                   │
│                    "The Isolated Agent Sandbox"                              │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                          MOLTBOT                                     │   │
│  │                  (Cline-based Agent Gateway)                         │   │
│  │                                                                      │   │
│  │  • Cline/Clawdbot service (rebranded as Moltbot)                     │   │
│  │  • SEPARATE Anthropic account (token spend isolation)                │   │
│  │  • Receives commands via: Slack Socket Mode                          │   │
│  │  • Routes to: Paradise City, Finance Sentinel                        │   │
│  │  • Uses: ~/.moltbot/ (skills, memory, config)                        │   │
│  │  • Uses: ~/DEV/ (cloned repos - git sync with laptop)                │   │
│  │                                                                      │   │
│  │  Security: Isolated from browser/cards - can only touch code repos   │   │
│  └───────────────────────────────────┬─────────────────────────────────┘   │
│                                      │                                      │
│                    ┌─────────────────┴─────────────┐                       │
│                    ▼                               ▼                       │
│  ┌────────────────────────────┐  ┌────────────────────────────┐           │
│  │      PARADISE CITY         │  │    FINANCE SENTINEL        │           │
│  │      (Brain/Orchestrator)  │  │    (Financial Monitor)     │           │
│  │                            │  │                            │           │
│  │  ┌──────────────────────┐  │  │  ┌──────────────────────┐  │           │
│  │  │    Control Tower     │  │  │  │    Weather Bot       │  │           │
│  │  │  • Planner           │  │  │  │  • NWS forecasts     │  │           │
│  │  │  • Governor          │  │  │  │  • Kalshi prices     │  │           │
│  │  │  • Trust Ladder      │  │  │  │  • Paper trading     │  │           │
│  │  │  • Grid (pub/sub)    │  │  │  └──────────────────────┘  │           │
│  │  └──────────────────────┘  │  │                            │           │
│  │                            │  │  ┌──────────────────────┐  │           │
│  │  ┌──────────────────────┐  │  │  │    Reddit Intel      │  │           │
│  │  │      Factory         │  │  │  │  • 7 subreddits      │  │           │
│  │  │  • Ticket lifecycle  │  │  │  │  • Fraud signals     │  │           │
│  │  │  • Agent spawning    │  │  │  │  • Market intel      │  │           │
│  │  │  • Immigration       │  │  │  └──────────────────────┘  │           │
│  │  └──────────────────────┘  │  │                            │           │
│  │                            │  │  ┌──────────────────────┐  │           │
│  │  ┌──────────────────────┐  │  │  │    Grok Reasoning    │  │           │
│  │  │       Postal         │  │  │  │  • xAI API           │  │           │
│  │  │  • Slack bots        │  │  │  │  • Real-time data    │  │           │
│  │  │  • Approvals         │  │  │  │  • 2M context        │  │           │
│  │  │  • Human-in-loop     │  │  │  └──────────────────────┘  │           │
│  │  └──────────────────────┘  │  │                            │           │
│  │                            │  │  LLM: Grok-4.1 (xAI)       │           │
│  │  LLM: Ollama (primary)     │  │  Cost: $0.20/$0.50 per 1M  │           │
│  │       Claude API (complex) │  │                            │           │
│  └────────────────────────────┘  └────────────────────────────┘           │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         LOCAL SERVICES                               │   │
│  │                                                                      │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐               │   │
│  │  │   Ollama     │  │ Anthropic    │  │   SQLite     │               │   │
│  │  │  (Primary)   │  │ (SEPARATE    │  │    DBs       │               │   │
│  │  │              │  │  ACCOUNT)    │  │              │               │   │
│  │  │ llama3.1:8b  │  │              │  │ • trust.db   │               │   │
│  │  │ nemotron-3   │  │ Moltbot uses │  │ • feedback.db│               │   │
│  │  │ codellama    │  │ this for     │  │ • metrics.db │               │   │
│  │  │              │  │ Claude API   │  │ • projects.db│               │   │
│  │  │ 20-40 tok/s  │  │              │  │              │               │   │
│  │  └──────────────┘  └──────────────┘  └──────────────┘               │   │
│  │                                                                      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Data Flow Diagrams

### Flow 1: Slack Message → Paradise City Execution

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│    Slack     │────▶│   Moltbot    │────▶│    Postal    │────▶│Control Tower │
│  @mention/DM │     │   Gateway    │     │    Inbox     │     │   Planner    │
└──────────────┘     └──────────────┘     └──────────────┘     └──────────────┘
                                                                       │
                     ┌──────────────┐     ┌──────────────┐            │
                     │    Slack     │◀────│    Postal    │◀───────────┘
                     │   Response   │     │   Outbox     │       (if needs
                     └──────────────┘     └──────────────┘        approval)
                                                │
                                                ▼
                     ┌──────────────┐     ┌──────────────┐
                     │   Factory    │────▶│    Agent     │
                     │   Ticket     │     │   Executes   │
                     └──────────────┘     └──────────────┘
```

### Flow 2: Finance Sentinel Alert → Slack Notification

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   Scheduled  │────▶│   Moltbot    │────▶│   Finance    │────▶│     Grok     │
│     Cron     │     │   Trigger    │     │   Sentinel   │     │   Analyze    │
└──────────────┘     └──────────────┘     └──────────────┘     └──────────────┘
                                                                       │
                     ┌──────────────┐     ┌──────────────┐            │
                     │    Slack     │◀────│    Postal    │◀───────────┘
                     │ #sys-alerts  │     │   Notify     │       (trading
                     └──────────────┘     └──────────────┘        signal)
```

### Flow 3: GitHub PR → Code Review → Approval

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│  GitHub PR   │────▶│   Moltbot    │────▶│   Paradise   │
│   Webhook    │     │   Receive    │     │    R&D       │
└──────────────┘     └──────────────┘     └──────────────┘
                                                 │
                                                 ▼
                     ┌──────────────┐     ┌──────────────┐
                     │    Slack     │◀────│   Postal     │
                     │  Approval    │     │   Request    │
                     │   Buttons    │     │              │
                     └──────────────┘     └──────────────┘
                           │
                           ▼ (Dru clicks Approve)
                     ┌──────────────┐     ┌──────────────┐
                     │   Socket     │────▶│   Factory    │
                     │   Listener   │     │   Execute    │
                     └──────────────┘     └──────────────┘
                                                │
                                                ▼
                     ┌──────────────┐     ┌──────────────┐
                     │   GitHub     │◀────│    Agent     │
                     │   Comment    │     │   Merges     │
                     └──────────────┘     └──────────────┘
```

---

## Component Specifications

### 1. Moltbot Gateway

**Purpose:** Cline-based agent receiving Slack messages and routing to internal systems.

**What is Moltbot?**
- Rebranded Cline/Clawdbot
- Uses Claude API (separate Anthropic account from your laptop)
- Listens to Slack via Socket Mode
- Routes commands to Paradise City or Finance Sentinel

**Skills to Create:**

```yaml
# ~/.moltbot/skills/paradise-relay/skill.yaml
name: paradise-relay
description: Routes messages to Paradise City Postal inbox
triggers:
  - "@paradise"
  - "!pc"
  - direct message containing "task:"
actions:
  - write to ~/.autonomous/paradise-city/postal/inbox/
  - invoke: python postal/receive.py
```

```yaml
# ~/.moltbot/skills/finance-sentinel/skill.yaml
name: finance-sentinel
description: Triggers Finance Sentinel operations
triggers:
  - "@finance"
  - "!fs"
  - scheduled: "0 6 * * *"  # Daily 6 AM
actions:
  - invoke: python -m monitors.weather_bot daily
  - invoke: python -m monitors.reddit_intel scan
```

```yaml
# ~/.moltbot/skills/status-check/skill.yaml
name: status-check
description: Reports system health
triggers:
  - "@status"
  - "!health"
actions:
  - invoke: python -m streetsweeper sweep quick
```

**Memory:** Moltbot has its own memory system (MEMORY.md + daily logs). Paradise City Memory v2 is separate - different purposes.

### 2. Paradise City (Brain)

**Changes Required:**

| Component | Current | Target |
|-----------|---------|--------|
| Port | Ollama only | MLX primary, Ollama fallback |
| Embassy | Claude/Gemini adapters | Add MLX adapter, Grok adapter |
| Postal | Outbox only | Add `receive.py` CLI endpoint |
| Control Tower | Local reasoning | Enhanced with Grok for complex decisions |

**New Files:**

```
paradise-city/
├── embassy/
│   ├── mlx/
│   │   └── adapter.py          # MLX adapter (230+ tok/s)
│   └── grok/
│       └── adapter.py          # xAI Grok adapter
├── postal/
│   └── receive.py              # CLI endpoint for Moltbot
├── port/
│   └── mlx_client.py           # MLX-specific client
└── config/
    └── mini.yaml               # Mini-specific configuration
```

### 3. Finance Sentinel

**Changes Required:**

| Component | Current | Target |
|-----------|---------|--------|
| LLM | Ollama (llama3.1:8b) | Grok-4.1 (xAI API) |
| Trigger | LaunchAgent cron | Moltbot skill trigger |
| Output | Slack #sys-errors | Slack via Postal |

**Why Grok for Finance:**
- Real-time data access (X/Twitter firehose)
- 2M context window for complex analysis
- Cost-effective: $0.20 input / $0.50 output per 1M tokens
- Financial sentiment from social signals

### 4. LLM Stack

**Philosophy:** Use the best model for each task. Local for speed/cost, cloud for capability.

**Ollama (Primary - Local):**
```bash
# Install Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Pull models
ollama pull llama3.2:3b      # Fast queries
ollama pull llama3.1:8b      # General reasoning
ollama pull nemotron-3-nano  # Complex planning (FREE)
ollama pull codellama:7b     # Code tasks
```

**Cloud APIs (When Needed):**
```bash
# ~/.secrets/MASTER_KEYS.env
export ANTHROPIC_API_KEY="sk-ant-..."  # Claude Code / complex tasks
export XAI_API_KEY="xai-..."           # Grok for Finance Sentinel
```

**Model Selection:**

| Task Type | Model | Provider | Cost |
|-----------|-------|----------|------|
| Fast queries | llama3.2:3b | Ollama | FREE |
| General reasoning | llama3.1:8b | Ollama | FREE |
| Complex planning | nemotron-3-nano | Ollama | FREE |
| Code tasks | codellama:7b | Ollama | FREE |
| Complex coding | Claude Sonnet | Anthropic | $$$ |
| Financial analysis | Grok-4.1 | xAI | $$ |

**Optional - MLX (Experimental):**
If you want to experiment with MLX for faster local inference later:
```bash
pip install mlx-lm
mlx_lm.convert --hf-path meta-llama/Llama-3.1-8B-Instruct -q
```
MLX can achieve 230+ tok/s vs Ollama's 20-40 tok/s, but it's less battle-tested.

---

## Memory Architecture

Paradise City has a sophisticated Memory v2 system. Moltbot has its own simpler memory. They stay separate.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          MEMORY ARCHITECTURE                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌────────────────────────────────┐  ┌────────────────────────────────────┐│
│  │     MOLTBOT MEMORY             │  │     PARADISE CITY MEMORY v2        ││
│  │     (Conversation Only)        │  │     (Long-term Learning)           ││
│  │                                │  │                                    ││
│  │  Purpose:                      │  │  Purpose:                          ││
│  │  • Recent chat context         │  │  • Patterns learned from work      ││
│  │  • User preferences            │  │  • Pitfalls to avoid               ││
│  │  • Session state               │  │  • Decisions with rationale        ││
│  │                                │  │  • Prospective memory (intentions) ││
│  │  Storage:                      │  │                                    ││
│  │  ~/.clawdbot/memory/           │  │  Storage:                          ││
│  │                                │  │  ~/.autonomous/paradise-city/      ││
│  │  Retention: 24h rolling        │  │  memory/                           ││
│  │  Cleared on restart            │  │                                    ││
│  │                                │  │  Retention: Permanent with FSRS-6  ││
│  │  NOT shared with PC            │  │  decay scheduling                  ││
│  └────────────────────────────────┘  └────────────────────────────────────┘│
│                                                                             │
│  MEMORY v2 COMPONENTS                                                       │
│  ────────────────────                                                       │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                                                                       │  │
│  │  ~/.autonomous/paradise-city/memory/                                  │  │
│  │  ├── memories.db          # SQLite: all memories + metadata           │  │
│  │  ├── embeddings/          # Vector embeddings for semantic search     │  │
│  │  ├── fsrs_state.json      # FSRS-6 spaced repetition state            │  │
│  │  └── intentions/          # Prospective memory (future tasks)         │  │
│  │                                                                       │  │
│  │  Memory Types:                                                        │  │
│  │  • fact       - Concrete information                                  │  │
│  │  • pattern    - Reusable approach that worked                         │  │
│  │  • pitfall    - Mistake to avoid                                      │  │
│  │  • decision   - Choice made with rationale                            │  │
│  │  • intention  - Future task (prospective memory)                      │  │
│  │                                                                       │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│  MEMORY FLOW                                                                │
│  ───────────                                                                │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                                                                       │  │
│  │  1. MESSAGE ARRIVES (Moltbot)                                         │  │
│  │     • Stored in Moltbot's conversation memory                         │  │
│  │     • NOT passed to Paradise City (clean separation)                  │  │
│  │                                                                       │  │
│  │  2. CONTROL TOWER PLANS                                               │  │
│  │     • Queries Memory v2: "similar past work?"                         │  │
│  │     • Retrieves relevant patterns/pitfalls via hybrid search          │  │
│  │     • Incorporates into execution plan                                │  │
│  │                                                                       │  │
│  │  3. AGENT SPAWNED (Factory via Immigration)                           │  │
│  │     • Receives: charter + briefing + memory context                   │  │
│  │     • Memory context = top-k relevant memories                        │  │
│  │                                                                       │  │
│  │  4. AGENT COMPLETES                                                   │  │
│  │     • New learnings extracted via lifecycle.record_completion()       │  │
│  │     • Patterns → memory.add(type="pattern")                           │  │
│  │     • Failures → memory.add(type="pitfall")                           │  │
│  │                                                                       │  │
│  │  5. FSRS-6 SCHEDULES REVIEW                                           │  │
│  │     • Memories decay over time                                        │  │
│  │     • Review reinforces (increases stability)                         │  │
│  │     • Forgotten memories naturally fade                               │  │
│  │                                                                       │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│  RETRIEVAL MODES                                                            │
│  ───────────────                                                            │
│                                                                             │
│  | Mode | Description | Use Case |                                          │
│  |------|-------------|----------|                                          │
│  | semantic | Vector similarity search | "Find similar past work" |         │
│  | keyword | BM25 text search | "Find mentions of Kalshi" |                 │
│  | hybrid | Combined semantic + keyword | Default for agent briefings |     │
│  | temporal | Recent memories first | "What did we learn yesterday?" |      │
│                                                                             │
│  CLI COMMANDS                                                               │
│  ────────────                                                               │
│                                                                             │
│  python -m memory.cli add "learning"      # Add memory                      │
│  python -m memory.cli search "query"      # Search memories                 │
│  python -m memory.cli due                 # Get memories due for review     │
│  python -m memory.cli review <id> -r 3    # Review memory (1-4 rating)      │
│  python -m memory.cli intend "task"       # Add intention (prospective)     │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Laptop Memory (Claude Code)

The laptop uses a **separate** memory system via `~/.claude/`:
- Rules (`~/.claude/rules/`) - Permanent heuristics
- Skills (`~/.claude/skills/`) - Executable workflows
- Learnings (`.claude/cache/learnings/`) - Session insights

These are **NOT synced** to Mini. Each machine has its own memory context.

### Memory Isolation Principle

```
┌──────────────────┐         ┌──────────────────┐
│   LAPTOP         │         │   MINI           │
│                  │         │                  │
│  ~/.claude/      │   NO    │  ~/.autonomous/  │
│  rules/          │◄──────▶│  paradise-city/  │
│  skills/         │  SYNC   │  memory/         │
│  learnings/      │         │                  │
└──────────────────┘         └──────────────────┘
```

Why separate:
- Laptop = human-directed work (Claude Code)
- Mini = autonomous agent work (Paradise City)
- Different contexts, different learnings
- No cross-contamination of patterns

---

## Communication Protocols

### Cloud Services Matrix

| Service | Laptop → Mini | Mini → Laptop | Bidirectional |
|---------|---------------|---------------|---------------|
| **GitHub** | Push code | Pull code | Issues, PRs, Actions |
| **Slack** | Send messages | Receive messages | Threads, reactions, approvals |
| **Notion** | View/edit pages | Update pages | Comments, mentions |

### Internal Protocols (Mini Only)

| Protocol | Purpose | Implementation |
|----------|---------|----------------|
| **Grid** | Machine-to-machine pub/sub | SQLite + file watchers |
| **Postal** | Human-in-loop output | Slack Bot + Socket Mode |
| **File IPC** | Moltbot → Paradise | `~/.autonomous/.../inbox/` |
| **CLI** | Direct invocation | `python postal/receive.py` |

---

## Security Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           SECURITY LAYERS                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │  LAYER 1: CREDENTIALS (Locksmith)                                     │ │
│  │                                                                       │ │
│  │  ~/.secrets/MASTER_KEYS.env  ←── Single source of truth               │ │
│  │      │                                                                │ │
│  │      ├── SLACK_BOT_TOKEN                                              │ │
│  │      ├── SLACK_APP_TOKEN                                              │ │
│  │      ├── NOTION_TOKEN                                                 │ │
│  │      ├── GITHUB_TOKEN                                                 │ │
│  │      ├── XAI_API_KEY (Grok)                                           │ │
│  │      └── KALSHI_API_KEY                                               │ │
│  │                                                                       │ │
│  │  Locksmith (Rust): AES-256-GCM vault + macOS Keychain integration     │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │  LAYER 2: TRUST (Control Tower)                                       │ │
│  │                                                                       │ │
│  │  L0 ──▶ Review everything (new agents)                                │ │
│  │  L1 ──▶ Review P1+ priority                                           │ │
│  │  L2 ──▶ Review P0 only                                                │ │
│  │  L3 ──▶ Exceptions only (trusted)                                     │ │
│  │                                                                       │ │
│  │  Trust stored in: ~/.autonomous/paradise-city/controltower/trust.db   │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │  LAYER 3: APPROVAL (Postal)                                           │ │
│  │                                                                       │ │
│  │  Sensitive operations require human approval via Slack buttons:       │ │
│  │  • Financial transactions                                             │ │
│  │  • Code deployments                                                   │ │
│  │  • Data deletions                                                     │ │
│  │  • External API calls (above threshold)                               │ │
│  │                                                                       │ │
│  │  Socket Mode listener: postal/socket_listener.py                      │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │  LAYER 4: ISOLATION                                                   │ │
│  │                                                                       │ │
│  │  Laptop ←──── NO DIRECT CONNECTION ────▶ Mini                         │ │
│  │                                                                       │ │
│  │  Communication ONLY through:                                          │ │
│  │  • GitHub (git push/pull, issues, PRs)                                │ │
│  │  • Slack (messages, threads, approvals)                               │ │
│  │  • Notion (pages, databases, comments)                                │ │
│  │                                                                       │ │
│  │  No SSH, no HTTP, no shared filesystem, no VPN                        │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │  LAYER 5: BUDGET (Governor)                                           │ │
│  │                                                                       │ │
│  │  API cost tracking per provider:                                      │ │
│  │  • Grok (xAI): $50/month limit                                        │ │
│  │  • Claude (if used): $100/month limit                                 │ │
│  │  • Anthropic (if used): Budget from ~/.claude/                        │ │
│  │                                                                       │ │
│  │  Auto-throttle when 80% budget consumed                               │ │
│  │  Auto-pause at 100%                                                   │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Deployment Plan

### Phase 1: Mini Base Setup (Day 1)

```bash
# 1. Clone repos
git clone https://github.com/idirectships/paradise-city.git ~/DEV/paradise-city
git clone https://github.com/idirectships/finance-sentinel.git ~/DEV/finance-sentinel

# 2. Install MLX
pip install mlx-lm

# 3. Download MLX models
mlx_lm.convert --hf-path meta-llama/Llama-3.1-8B-Instruct -q
mlx_lm.convert --hf-path nvidia/Llama-3.1-Nemotron-Nano-8B-v1 -q

# 4. Install Ollama (fallback)
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.1:8b

# 5. Copy credentials
scp ~/.secrets/MASTER_KEYS.env mini:~/.secrets/

# 6. Install Moltbot
npx moltbot doctor
```

### Phase 2: Paradise City Integration (Day 2-3)

```bash
# 1. Create MLX adapter
# (Code in embassy/mlx/adapter.py)

# 2. Create Postal receive endpoint
# (Code in postal/receive.py)

# 3. Update Port client for MLX
# (Code in port/mlx_client.py)

# 4. Test integration
python -m port.client execute --task "test mlx connection"
```

### Phase 3: Moltbot Skills (Day 4)

```bash
# 1. Create paradise-relay skill
mkdir -p ~/.clawdbot/skills/paradise-relay
# (skill.yaml + handler)

# 2. Create finance-sentinel skill
mkdir -p ~/.clawdbot/skills/finance-sentinel
# (skill.yaml + handler)

# 3. Test skills
moltbot skill test paradise-relay
moltbot skill test finance-sentinel
```

### Phase 4: Finance Sentinel + Grok (Day 5)

```bash
# 1. Add XAI_API_KEY to ~/.secrets/MASTER_KEYS.env

# 2. Create Grok adapter
# (Code in embassy/grok/adapter.py)

# 3. Update Finance Sentinel to use Grok
# (Update monitors/*.py)

# 4. Test Grok integration
python -m monitors.weather_bot scan --dry-run
```

### Phase 5: LaunchAgents (Day 6)

```bash
# 1. Install LaunchAgents for persistence
cp scripts/com.paradise-city.daemon.plist ~/Library/LaunchAgents/
cp scripts/com.finance-sentinel.*.plist ~/Library/LaunchAgents/

# 2. Load agents
launchctl load ~/Library/LaunchAgents/com.paradise-city.daemon.plist
launchctl load ~/Library/LaunchAgents/com.finance-sentinel.reddit-intel.plist
launchctl load ~/Library/LaunchAgents/com.finance-sentinel.weather-bot.plist

# 3. Verify
launchctl list | grep -E "(paradise|finance)"
```

### Phase 6: Monitoring & Alerts (Day 7)

```bash
# 1. Set up Street Sweeper for health monitoring
python -m streetsweeper sweep standard

# 2. Configure Slack alerts
# (Already in Postal - verify channels)

# 3. Create monitoring dashboard
# (Notion page with status embeds)
```

---

## Configuration Files

### `config/mini.yaml`

```yaml
# Paradise City Mini Configuration
environment: production
machine: m4-mini

llm:
  primary:
    provider: mlx
    model: llama3.1-8b-instruct-mlx
    fallback: ollama

  tiers:
    fast:
      provider: mlx
      model: llama3.2-3b-mlx
    balanced:
      provider: mlx
      model: llama3.1-8b-instruct-mlx
    powerful:
      provider: mlx
      model: nemotron-nano-mlx
    financial:
      provider: grok
      model: grok-4.1
      api_key_env: XAI_API_KEY

paths:
  runtime: ~/.autonomous/paradise-city/
  credentials: ~/.secrets/MASTER_KEYS.env
  logs: ~/.autonomous/paradise-city/logs/

integrations:
  slack:
    enabled: true
    socket_mode: true
    channels:
      alerts: "#sys-alerts"
      approvals: "#approvals"
      errors: "#sys-errors"

  notion:
    enabled: true
    workspace: "Dru's Workspace"

  github:
    enabled: true
    repos:
      - idirectships/paradise-city
      - idirectships/finance-sentinel

moltbot:
  skills:
    - paradise-relay
    - finance-sentinel
    - status-check
```

---

## Open Questions

1. **Moltbot version**: Current is 2026.1.10 - is this latest? Check for updates.
2. ~~Telegram bot~~: Removed - using Slack only.
3. **Grok API access**: Need to verify xAI API key availability.
4. **Mini network**: Will Mini be on same network as laptop? (Doesn't matter for architecture, just deployment)
5. **Backup strategy**: How should we backup Mini's runtime state?

---

## Success Criteria

- [ ] Moltbot receives Slack @mention → Paradise City creates ticket
- [ ] Finance Sentinel runs daily → Grok analyzes → Slack alert sent
- [ ] GitHub PR webhook → Paradise City reviews → Slack approval → merge
- [ ] All communication between machines goes through cloud services only
- [ ] MLX achieves 200+ tokens/sec for primary inference
- [ ] Grok API calls stay within $50/month budget
- [ ] Street Sweeper health checks pass 100%

---

## References

- Paradise City CLAUDE.md: Architecture details
- Finance Sentinel CLAUDE.md: Financial monitoring specs
- Moltbot docs: https://github.com/cline/cline (renamed from Clawdbot)
- MLX docs: https://github.com/ml-explore/mlx-examples
- Grok API: https://docs.x.ai/api

---

**Next Steps:**
1. Review this blueprint with Dru
2. Prioritize phases based on Mini arrival date
3. Begin implementation with Phase 1

