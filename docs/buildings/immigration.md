# 🛂 Immigration Building

## Overview

| Attribute | Value |
|-----------|-------|
| **Purpose** | Agent spawning, swarms, staffing, skill management |
| **Metaphor** | Immigration office managing workforce entry and specialization |
| **Status** | Active |
| **Annex** | Port Annex (AI Interface) |

Immigration manages the agent workforce of Paradise City. It handles agent assembly, skill management, swarm coordination, and building-scoped agent isolation via charters.

---

## Purpose & Responsibilities

### Core Functions

1. **Agent Assembly**
   - Configure agents with appropriate system prompts
   - Assign tools based on building charter
   - Set context limits and constraints
   - Initialize with briefing + memory context

2. **Skill Tree Management**
   - Maintain skill definitions and requirements
   - Match skills to tasks
   - Track skill proficiency per agent
   - Discover and register new capabilities

3. **Swarm Engine**
   - Coordinate parallel agent execution
   - Manage swarm profiles (audit, research, security_hardening)
   - Handle inter-agent communication
   - Aggregate swarm results
   - Enforce file locks to prevent conflicts

4. **Agent Registry**
   - Track active agents and their status
   - Manage agent lifecycle (spawn, pause, terminate)
   - Maintain agent identity and credentials
   - Handle agent health monitoring

5. **Charter System**
   - Load building charters (`CHARTER.md`) for agent context
   - Enforce tool restrictions per building
   - Scope credential access to allowed APIs
   - Inject charter into spawned agent system prompts

---

## API / Interface

### Python API

```python
from immigration.spawn_interface import request_spawn, SpawnRequest
from immigration.assembly import AgentAssembler, AgentConfig
from immigration.swarm_engine import SwarmEngine, SwarmProfile
from immigration.skill_tree import SkillTree, Skill
from immigration.agent_registry import AgentRegistry

# Request agent spawn
result = await request_spawn(SpawnRequest(
    ticket_id="TKT-001",
    building="factory",
    station="builder",
    skill_requirements=["python", "api_design"],
    estimated_cost=0.15,
))

if result.approved:
    print(f"Agent spawned: {result.agent_id}")
else:
    print(f"Spawn denied: {result.reason}")

# Assemble custom agent
assembler = AgentAssembler()
config = AgentConfig(
    name="security-auditor",
    building="controltower",
    skills=["security", "code_review"],
    tools=["file_read", "shell"],
    charter_context=True,
)
agent = assembler.assemble(config)

# Run swarm
engine = SwarmEngine()
result = await engine.run_swarm(
    profile="audit",
    task="Review authentication module",
    files=["auth.py", "oauth.py"],
)

# Check agent registry
registry = AgentRegistry()
agents = registry.list_active()
print(f"Active agents: {len(agents)}")
```

### CLI Interface

```bash
# Agent assembly
python -m immigration.assembly assemble <profile>
python -m immigration.assembly list-profiles

# Skill tree
python -m immigration.skill_tree list
python -m immigration.skill_tree match "python web api"
python -m immigration.skill_tree add-skill "rust" --category systems

# Swarm engine
python -m immigration.swarm_engine list
python -m immigration.swarm_engine info audit
python -m immigration.swarm_engine run audit
python -m immigration.swarm_engine run audit --lifecycle  # Full lifecycle

# Agent registry
python -m immigration.agent_registry status
python -m immigration.agent_registry get agent-001
python -m immigration.agent_registry stats
```

### Swarm Profiles

```python
# Built-in swarm profiles
profiles = {
    "audit": {
        "agents": 4,
        "modes": [79, 41, 43, 80],  # Adversarial, diagnostic, systems, debiasing
        "providers": ["ollama"],
    },
    "audit_native": {
        "agents": 2,
        "modes": [79, 43],
        "providers": ["claude-native", "claude"],
    },
    "security_hardening": {
        "agents": 4,
        "focus": "security fixes",
        "file_locks": True,
    },
    "ideation": {
        "agents": 4,
        "modes": [14, 13, 17, 59],  # Creative modes
    },
    "decision": {
        "agents": 4,
        "modes": [45, 11, 49, 46],  # Decision-making modes
    },
}
```

---

## Integration Points

### Receives From

| Building | Data | Purpose |
|----------|------|---------|
| **Control Tower** | Directives | Spawn requests |
| **Factory** | Ticket spawn requests | Worker provisioning |
| **Customs** | Tier routing | Model selection |
| **Governor** | Budget approval | Cost gating |

### Sends To

| Building | Data | Purpose |
|----------|------|---------|
| **Factory** | Assembled agents | Workers for execution |
| **Control Tower** | Swarm status | Coordination updates |
| **TimeKeeper** | Duration data | Task estimation |
| **Trust** | Agent outcomes | Trust ladder updates |
| **Memory** | Patterns/pitfalls | Learning storage |

### Lifecycle Integration

When `run_swarm_with_lifecycle()` is called, Immigration triggers:

```
Pre-spawn:
  1. Governor.request_spawn() — Budget gate
  2. Watchdog.register_spawn() — Orphan detection

Post-spawn (per agent):
  3. Governor.record_spend() — Cost tracking
  4. Governor.record_token_usage() — Token tracking
  5. Watchdog.record_completion() — Clear orphan alert
  6. TimeKeeper.record_completion() — Duration learning
  7. Customs.store_routing_outcome() — Routing memory

Lifecycle:
  8. agent_registry.record_completion() — Agent stats
  9. feedback.record_outcome() — Model/tier success rates
  10. grid.publish_sync() — Trust updates
  11. memory.add() — Pattern/pitfall storage
  12. memory.review() — FSRS-6 reinforcement
  13. _capture_trajectory() — Execution narrative
  14. shift_change.create_handoff() — Shift handoff
```

---

## Example Usage

### Basic Agent Spawn

```python
from immigration.spawn_interface import request_spawn, SpawnRequest

# Request an agent for a ticket
result = await request_spawn(SpawnRequest(
    ticket_id="TKT-001",
    building="factory",
    station="builder",
    skill_requirements=["python", "fastapi"],
    estimated_cost=0.15,
    context={
        "goal": "Implement OAuth2 endpoint",
        "files": ["auth.py"],
    },
))

if result.approved:
    agent = result.agent
    print(f"Agent {agent.id} ready")
    print(f"Skills: {agent.skills}")
    print(f"Tools: {agent.allowed_tools}")
else:
    print(f"Denied: {result.reason}")
    # Reason could be: budget_exceeded, no_matching_skills, etc.
```

### Running a Swarm

```python
from immigration.swarm_engine import SwarmEngine, SwarmConfig

engine = SwarmEngine()

# Configure swarm
config = SwarmConfig(
    profile="audit",
    task="Review authentication module for security issues",
    files=["auth.py", "oauth.py", "models.py"],
    timeout_minutes=30,
)

# Run with full lifecycle integration
result = await engine.run_swarm_with_lifecycle(config)

print(f"Swarm completed: {result.success}")
print(f"Agents: {result.agent_count}")
print(f"Duration: {result.duration_ms}ms")

# Aggregate findings
for finding in result.findings:
    print(f"  - [{finding.severity}] {finding.description}")
    print(f"    Location: {finding.file}:{finding.line}")
```

### Custom Swarm Profile

```python
from immigration.swarm_engine import SwarmProfile

# Define custom profile
profile = SwarmProfile(
    name="api_review",
    agents=[
        {"mode": 43, "role": "architecture_reviewer"},
        {"mode": 41, "role": "edge_case_finder"},
        {"mode": 49, "role": "robustness_checker"},
    ],
    synthesis_mode=71,  # Information synthesis
    file_locks=True,
)

# Save profile
engine = SwarmEngine()
engine.save_profile(profile)

# Run custom swarm
result = await engine.run_swarm(profile="api_review", task="Review API design")
```

### Skill Tree Usage

```python
from immigration.skill_tree import SkillTree, Skill

tree = SkillTree()

# Add new skill
tree.add_skill(Skill(
    name="rust",
    category="systems",
    prerequisites=["c", "memory_management"],
    tools=["cargo", "rust_analyzer"],
))

# Match skills to task
matches = tree.match_skills("build high-performance API")
for skill in matches:
    print(f"{skill.name}: {skill.confidence}% match")

# Get skill path (learning order)
path = tree.get_learning_path("kubernetes", from_skills=["docker", "linux"])
print(f"Learn: {' -> '.join(path)}")
```

---

## Configuration

### Directory Structure

```
immigration/
├── PROTOCOL.md              # Building protocol
├── assembly.py              # Agent configuration
├── skill_tree.py            # Skill definitions
├── swarm_engine.py          # Parallel execution
├── swarm_coordinator.py     # Resource locking
├── agent_registry.py        # Agent tracking
├── spawn_interface.py       # Canonical spawn API
├── synthesis.py             # Swarm result aggregation
├── watchdog.py              # Orphan detection
├── catalog/
│   ├── modes.json           # Reasoning modes catalog
│   └── skill_tree.json      # Skill definitions
├── swarm_profiles/
│   ├── audit.json
│   ├── audit_native.json
│   ├── security_hardening.json
│   ├── charter_implementation.json
│   ├── decision.json
│   ├── risk.json
│   └── ...
└── preambles/               # Reasoning mode preambles
    ├── 01_logical_decomposition.md
    ├── 02_root_cause_analysis.md
    └── ... (80 modes)
```

### Swarm Providers

| Provider | Backend | Cost | Use Case |
|----------|---------|------|----------|
| `ollama` | OllamaAdapter (local) | Free | Quick local analysis |
| `claude` | Port API | Governor-tracked | Cloud analysis |
| `claude-native` | Claude Code CLI | Estimated | Full agent capability |
| `gemini` | Antigrav adapter | TBD | Cross-provider synthesis |

### Building → Tools Mapping

| Building | Allowed Tools |
|----------|---------------|
| factory | orchestrator, daemon, passes, heat, escalation, spawner |
| rnd | research, experiments, notes, synthesis, discovery |
| controltower | directives, planner, feedback, trust, governor, radar |
| testtrack | test_runner, verification |
| postal | escalation, slack, notifications |

---

## Metrics

### Key Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| **Spawn Success Rate** | % of spawn requests approved | > 90% |
| **Swarm Completion Rate** | % of swarms completing successfully | > 95% |
| **Skill Match Accuracy** | % of correct skill-to-task matching | > 85% |
| **Agent Utilization** | % of time agents are working | > 70% |
| **Orphan Rate** | % of spawned agents not completing | < 2% |

### Health Commands

```bash
# Agent status
python -m immigration.agent_registry status

# Swarm history
python -m immigration.swarm_engine history

# Skill coverage
python -m immigration.skill_tree coverage

# Orphan check
python -m immigration.watchdog check
```

---

## Anti-Patterns

| Anti-Pattern | Why Bad | Fix |
|--------------|---------|-----|
| **Swarm Everything** | Expensive, slow | Reserve for complex analysis |
| **Ignore Skill Gaps** | Poor task matching | Maintain skill tree |
| **Orphaned Agents** | Resource leaks | Use watchdog |
| **No File Locking** | Conflicts, corruption | Enable locks in swarms |
| **Tool Over-Provisioning** | Security risk | Charter-based restrictions |

---

## Decision Trees

### Spawn Approval
```
Spawn Request
       │
       ▼
┌─────────────────────┐
│ Budget available?   │
└──────────┬──────────┘
   Yes     │      No
    ↓      │       ↓
Continue   │  Request denied
    │      │  (budget_exceeded)
    ▼      │
┌─────────────────────┐
│ Skills match?       │
└──────────┬──────────┘
   Yes     │      No
    ↓      │       ↓
Continue   │  Request denied
    │      │  (no_matching_skills)
    ▼      │
┌─────────────────────┐
│ Charter allows?     │
└──────────┬──────────┘
   Yes     │      No
    ↓      │       ↓
APPROVED   │  Request denied
           │  (charter_violation)
```

### Swarm Provider Selection
```
Swarm Task
       │
       ▼
┌─────────────────────┐
│ Needs file access?  │
└──────────┬──────────┘
   Yes     │      No
    ↓      │       ↓
claude-native        │
or ollama            │
    │                ▼
    │       ┌─────────────────┐
    │       │ Sensitivity?    │
    │       └────────┬────────┘
    │      Internal  │  Public
    │         ↓      │    ↓
    │      ollama    │  claude
    │                │
    └────────────────┘
```

---

## Related Documentation

- [Factory](./factory.md) - Receives spawned agents
- [Control Tower](./controltower.md) - Sends spawn directives
- [Customs](./customs.md) - Tier routing
- [Port](./port.md) - LLM API access
