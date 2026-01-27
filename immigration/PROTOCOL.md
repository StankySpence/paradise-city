# Immigration Building Protocol

## Purpose

Immigration manages the agent workforce of Paradise City. It handles agent assembly, skill management, and swarm coordination to ensure the right agents with the right capabilities are available for incoming work.

## Responsibilities

### Agent Assembly
- Configure agents with appropriate system prompts
- Assign tools and capabilities
- Set context limits and constraints
- Initialize agent state

### Skill Tree Management
- Maintain skill definitions and requirements
- Match skills to tasks
- Track skill proficiency per agent
- Discover and register new capabilities

### Swarm Engine
- Coordinate parallel agent execution
- Manage swarm profiles (audit, research, implementation)
- Handle inter-agent communication within swarms
- Aggregate swarm results

### Agent Registry
- Track active agents and their status
- Manage agent lifecycle (spawn, pause, terminate)
- Maintain agent identity and credentials
- Handle agent health monitoring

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
python -m immigration.swarm run <profile>          # Execute swarm
python -m immigration.registry status              # Show agent status
```
