# Immigration Building Protocol

**Last Updated:** 2026-01-27

## Status

| Field | Value |
|-------|-------|
| **Operational State** | Active |
| **Completion** | 100% |
| **Last Updated** | 2026-02-13 |
| **Known Issues** | None |

## Purpose

Immigration manages the agent workforce of Paradise City. It handles agent assembly, skill management, swarm coordination, and **building-scoped agent isolation via charters**.

## Responsibilities

### Agent Assembly
- Configure agents with appropriate system prompts
- Assign tools and capabilities based on building charter
- Set context limits and constraints
- Initialize agent state with briefing + memory context

### Charter Management (Planned)
- Load building charters (`CHARTER.md`) for agent context
- Enforce tool restrictions per building
- Scope credential access to allowed APIs
- Inject charter into spawned agent system prompts

### Skill Tree Management
- Maintain skill definitions and requirements
- Match skills to tasks
- Track skill proficiency per agent
- Discover and register new capabilities

### Swarm Engine
- Coordinate parallel agent execution
- Manage swarm profiles (audit, research, security_hardening, charter_implementation)
- Handle inter-agent communication within swarms
- Aggregate swarm results
- Enforce file locks to prevent conflicts

### Agent Registry
- Track active agents and their status
- Manage agent lifecycle (spawn, pause, terminate)
- Maintain agent identity and credentials (persistent across sessions)
- Handle agent health monitoring
- Track success rate and specializations per agent

### Swarm Coordinator (Planned)
- Resource locking (prevent file conflicts between agents)
- Message passing between agents
- Dependency tracking for sequential tasks

## Interfaces

### Inbound
- Routing decisions from Customs
- Task assignments from Factory
- Skill updates from Control Tower

### Outbound
- Assembled agents to Factory
- Swarm status to Control Tower
- Capability reports to Customs

## Data Paths

- Skill definitions: `immigration/config/skills.yaml`
- Agent registry: `~/.autonomous/paradise-city/immigration/agents.db`
- Swarm profiles: `immigration/config/swarms.yaml`
- Charters: `immigration/charters/`

## Integration Points

| Building | Integration |
|----------|-------------|
| Customs | Receives routing decisions, provides capability info |
| Factory | Provides assembled agents for task execution |
| Control Tower | Receives directives, reports swarm status |
| Academy | Inherits reasoning modes and tier routing |

## CLI

```bash
python -m immigration.assembly assemble <profile>  # Assemble agent
python -m immigration.skills list                  # List available skills
python -m immigration.swarm_engine list            # List swarm profiles
python -m immigration.swarm_engine run <profile>   # Execute swarm
python -m immigration.registry status              # Show agent status
```

## Swarm Profiles

| Profile | Purpose | Agents |
|---------|---------|--------|
| `audit.json` | Critical analysis | 4 (adversarial, diagnostic, systems, debiasing) |
| `audit_native.json` | Deep audit with Claude Code native agents | 2 (code-auditor, architecture-reviewer) |
| `security_hardening.json` | Security fixes in parallel | 4 (security_utilities, shell_fix, testtrack_fix, docs) |
| `charter_implementation.json` | Create CHARTER.md files | 4 (loader, factory, rnd, controltower) |
| `decision.json` | Multi-perspective decisions | 4 |
| `risk.json` | Risk assessment | 4 |

---

## Swarm Providers

| Provider | Backend | Cost Tracking | Use Case |
|----------|---------|---------------|----------|
| `ollama` | OllamaAdapter (local) | Free | Quick local analysis |
| `claude` | Port API (Anthropic SDK) | Governor-tracked | Cloud analysis, budget-gated |
| `claude-native` | Claude Code CLI subprocess | Estimated from pricing table | Full agent capability with file access |
| `gemini` | Antigrav adapter (placeholder) | TBD | Cross-provider synthesis |

### Integration Points (per spawn)

**Pre-spawn:**
1. `Governor.request_spawn()` — Budget gate
2. `Watchdog.register_spawn()` — Orphan detection

**Post-spawn:**
3. `Governor.record_spend()` — Cost tracking
4. `Governor.record_token_usage()` — Token tracking
5. `Watchdog.record_completion()` — Clear orphan alert
6. `TimeKeeper.record_completion()` — Duration learning
7. `Customs.store_routing_outcome()` — Routing memory

**Lifecycle (via `run_swarm_with_lifecycle()`):**
8. `agent_registry.record_completion()` — Agent stats
9. `feedback.record_outcome()` — Model/tier success rates
10. `grid.publish_sync()` — Trust updates
11. `memory.add()` — Pattern/pitfall storage
12. `memory.review()` — FSRS-6 reinforcement
13. `_capture_trajectory()` — Execution narrative
14. `shift_change.create_handoff()` — Shift handoff

---

## Charter System

### Overview

Each building has a `CHARTER.md` file that defines:
- **Identity**: Purpose, expertise, responsibilities
- **Allowed Integrations**: Which buildings the agent can communicate with
- **Allowed Tools**: Restricted tool set per building
- **Anti-Patterns**: Actions the agent must NOT take
- **Decision Framework**: When to act vs escalate

### Charter Loading Flow

```
Spawn Request (building: "factory")
        │
        ▼
┌───────────────────────────┐
│ 1. Load CHARTER.md        │
│    Parse YAML frontmatter │
│    Extract constraints    │
└───────────────────────────┘
        │
        ▼
┌───────────────────────────┐
│ 2. Filter Tools           │
│    Only expose allowed    │
│    tools for this building│
└───────────────────────────┘
        │
        ▼
┌───────────────────────────┐
│ 3. Scope Credentials      │
│    Only APIs this         │
│    building can access    │
└───────────────────────────┘
        │
        ▼
    Agent Spawned with Charter
```

### Building → Tools Mapping

| Building | Allowed Tools |
|----------|---------------|
| factory | orchestrator, daemon, passes, heat, escalation, spawner |
| rnd | research, experiments, notes, synthesis, discovery |
| controltower | directives, planner, feedback, trust, governor, radar |
| testtrack | test_runner, verification |
| postal | escalation, slack, notifications |
| locksmith | vault, credentials |
| memory | retrieval, ingestion, decay, prospective |

### Building → Credentials Mapping

| Building | Allowed APIs |
|----------|--------------|
| factory | github_issues |
| rnd | notion, web_search, perplexity |
| controltower | notion, github |
| postal | slack |
| embassy | openai, anthropic, ollama, google |

---

## Files

| File | Purpose |
|------|---------|
| `assembly.py` | Agent configuration and assembly |
| `skill_tree.py` | Skill definitions and matching |
| `swarm_engine.py` | Parallel agent coordination |
| `swarm_profiles/*.json` | Swarm configuration profiles |
| `charter.py` | Charter loader (planned) |
| `agent_registry.py` | Persistent agent identity (planned) |
| `swarm_coordinator.py` | Resource locking and messaging (planned) |

---

## Security Considerations

- Agent registry database must have 0600 permissions
- Charter loading validates file paths
- Tool restrictions enforced at spawn time
- Credential access logged for audit
