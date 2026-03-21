# Paradise City — Agents and Buildings

This document describes the available buildings (modules) and agent capabilities in Paradise City.

---

## Buildings by Annex

### Command Annex

| Building | Package | Description |
|---|---|---|
| **Control Tower** | `controltower` | Central command. Issues directives, runs the Planner, manages the Governor (budget), Grid (pub/sub), Radar (monitoring daemon), and TimeKeeper. Entry point for all strategic work. |

### Port Annex (AI Interface)

| Building | Package | Description |
|---|---|---|
| **Port** | `port` | Unified LLM client. Ollama-first with cloud fallbacks. Tracks latency, tokens, and cost per call. All inference calls in the framework go through Port. |
| **Customs** | `customs` | Request policy, tier routing, and validation. Classifies tasks as `fast` / `balanced` / `powerful` and resolves the correct model. Enforces rate limits, content policy, and budget checks before reaching Embassy. |
| **Immigration** | `immigration` | Agent assembly, Skill Tree (41 reasoning modes), and Swarm Engine. Owns agent spawning — Factory requests spawns through `immigration.spawn_interface`, not directly. |
| **Embassy** | `embassy` | Provider adapters conforming to `EmbassyAdapter` ABC. Adapters: Ollama, Claude (Anthropic), Gemini (Google), Cerebras, Grok, MLX (local), Antigrav (experimental), Kiro (experimental). |

### Factory Annex (Execution)

| Building | Package | Description |
|---|---|---|
| **Factory** | `factory` | Task orchestration. Manages ticket lifecycle (pending → active → completed/failed), priority queues, threshold enforcement (time/cost/turns), heartbeat monitoring, and deadlock detection. |
| **R&D** | `rnd` | Unified research and discovery. Absorbs the former Library and Lab buildings. Research findings feed directly into implementation without a context-loss handoff. |
| **Library** | `library` | Research query interface (standalone). Used for targeted literature-style retrieval separate from R&D discovery loops. |

### QA Annex (Quality)

| Building | Package | Description |
|---|---|---|
| **Test Track** | `testtrack` | Automated test execution. Runs test suites, collects results, and routes failures to Repair Shop. |
| **Repair Shop** | `repairshop` | Debugging workflows. Receives failed tickets from Test Track, runs root-cause analysis, and dispatches fixes back to Factory. |

### Commons Annex (Shared Services)

| Building | Package | Description |
|---|---|---|
| **Memory** | `memory` | v2: FSRS-6 spaced-repetition decay, smart ingestion, hybrid retrieval (vector + keyword), and prospective memory (intentions with due dates). Cross-session knowledge persistence. |
| **Museum** | `museum` | Documentation, maps, and artifacts. The Guide (`guide.py`) and Curator (`curator.py`) generate and maintain living documentation of the city's state. |
| **Locksmith** | `locksmith` | AES-256-GCM credential vault implemented in Rust with macOS Keychain integration. Phase 1 complete; Phase 2 (intelligence layer) planned. |
| **Postal** | `postal` | Human-in-the-loop output routing. Sends Slack alerts and approval requests; per-building Slack bots; Grid Bridge for routing machine events to humans. |
| **Infrastructure** | `infrastructure` | Agent briefings, dispatch board, memory context injection, and shift-change handoffs. Each agent spawn includes a briefing assembled by Infrastructure. |
| **Street Sweeper** | `streetsweeper` | System health monitoring. Runs 40+ automated checks (file system, database integrity, building connectivity, process health) with built-in remediation support. |
| **Notifications** | `notifications` | Notification Center for cross-building alert delivery. |
| **Jail** | `jail` | Container isolation for untrusted workloads. Circuit breaker pattern for external calls. |
| **GUS Runtime** | `gus` | Operational runtime for autonomous execution. Manages session state, active directives, working memory, and atomic checkpoints to disk. |

---

## Swarm Profiles

Swarms are coordinated multi-agent executions using named profiles in `immigration/swarm_profiles/`.

| Profile | Purpose | Agents |
|---|---|---|
| `audit` | Critical code/architecture analysis | Multiple analyst perspectives |
| `audit_native` | Deep audit using Claude Code native agents | Native subprocess agents |
| `security_hardening` | Security gap detection and fixing (with file locks) | Security specialists |
| `charter_implementation` | Create CHARTER.md files for buildings in parallel | Charter writers |
| `decision` | Multi-perspective decision making | Diverse viewpoints |
| `ideation` | Creative brainstorming | Creative agents |
| `risk` | Risk assessment | Risk analysts |

```bash
python -m immigration.swarm_engine list           # List profiles
python -m immigration.swarm_engine run audit      # Run audit swarm
python -m immigration.swarm_engine run security_hardening --lifecycle
```

---

## Skill Tree — Reasoning Modes

Immigration's Skill Tree maps task types to one of 41 reasoning modes across 5 tiers:

| Tier | Examples |
|---|---|
| **Analytical** | deep_analysis, code_review, security_audit, performance_profiling |
| **Generative** | code_generation, creative_writing, architecture_design |
| **Evaluative** | risk_assessment, quality_check, test_generation |
| **Exploratory** | research, discovery, hypothesis_generation |
| **Operational** | debugging, refactoring, documentation |

The Customs building uses the Skill Tree to route tasks to the appropriate mode before handing off to Embassy.

---

## Embassy Adapters

All adapters conform to `EmbassyAdapter` (`embassy/base.py`) — implement `query()`, `stream()`, `health_check()`, and `capabilities()`.

| Adapter | Provider | Status | Notes |
|---|---|---|---|
| `OllamaAdapter` | Local Ollama | Production | Default; free; privacy-safe |
| `ClaudeAdapter` | Anthropic | Production | Best reasoning; Governor-tracked |
| `GeminiAdapter` | Google | Production | Fast; cost-effective |
| `CerebrasAdapter` | Cerebras | Production | Low-latency cloud |
| `GrokAdapter` | xAI | Production | GPT-alternative |
| `MLXAdapter` | Local MLX | Production | Apple Silicon optimized |
| `AntigravAdapter` | Antigrav | Experimental | Air-gapped local deployment |
| `KiroAdapter` | Kiro | Experimental | Kiro agent platform |

---

## Agent Lifecycle

Every agent spawn follows this flow:

```
request_spawn(SpawnRequest)
  → Immigration validates charter
    → Infrastructure assembles briefing + memory context + shift context
      → Agent executes with full context
        → lifecycle.record_completion()
          → feedback.record_outcome()     → feedback.db
          → Grid: factory.ticket.completed
          → trust.record_outcome()        → trust.db
          → memory.add(learnings)
```

Spawn always goes through `immigration.spawn_interface` — never call `factory/spawner.py` directly.
