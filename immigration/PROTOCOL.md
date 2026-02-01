# Immigration Building Protocol

**Last Updated:** 2026-01-27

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
| `security_hardening.json` | Security fixes in parallel | 4 (security_utilities, shell_fix, testtrack_fix, docs) |
| `charter_implementation.json` | Create CHARTER.md files | 4 (loader, factory, rnd, controltower) |
| `decision.json` | Multi-perspective decisions | 4 |
| `risk.json` | Risk assessment | 4 |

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
