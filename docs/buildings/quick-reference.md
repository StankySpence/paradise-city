# 🏙️ Paradise City Quick Reference Card

One-page reference for Paradise City's 9 core buildings.

---

## Building Overview

| Building | Icon | Purpose | Key Files |
|----------|------|---------|-----------|
| **Factory** | 🏭 | Task execution, tickets, builds | `orchestrator.py`, `daemon.py` |
| **Library** | 📚 | Research, documentation | `research.py` |
| **Museum** | 🏛️ | Maps, visualizations | `curator.py`, `guide.py` |
| **Test Track** | 🏎️ | Testing, validation | `core.py`, `shadow.py` |
| **Repair Shop** | 🔧 | Debugging, fixes | `core.py` |
| **Immigration** | 🛂 | Agent spawning, swarms | `swarm_engine.py`, `assembly.py` |
| **Control Tower** | 🗼 | Planning, governance | `directives.py`, `planner.py` |
| **Port** | ⚓ | LLM API, routing | `client.py` |
| **Notifications** | 📢 | Alerts, messaging | `center.py` |

---

## Quick Commands

### Control Tower
```bash
python controltower/directives.py issue "Implement feature X"
python controltower/projects.py scan
python controltower/router.py "task description"
python controltower/radar.py scan
```

### Factory
```bash
python factory/orchestrator.py status
./scripts/run-daemon.sh --test-mode
python factory/heat.py current
```

### Immigration
```bash
python -m immigration.swarm_engine list
python -m immigration.swarm_engine run audit
python -m immigration.agent_registry status
```

### Test Track
```bash
python -m testtrack.core queue --type unit
python -m testtrack.core status
python -m testtrack.shadow compare main feature-branch
```

### Repair Shop
```bash
python -m repairshop.core queue
python -m repairshop.core diagnose CASE-001
python -m repairshop.core metrics
```

### Port
```bash
python -m port.client "What is Python?"
python -m port.client status
```

### Library
```bash
python -m library.research "query"
python -m library.research "query" --backend brave
```

### Museum
```bash
python museum/guide.py city-map
python museum/guide.py locate "file.py"
```

### Notifications
```bash
python -m notifications.cli status
python -m notifications.cli send "Title" "Message"
python -m notifications.cli history
```

---

## Common Workflows

### 1. Create and Execute Work
```
Control Tower → Factory → Test Track
     │              │           │
     │ Directive    │ Ticket    │ Results
     └──────────────┴───────────┘
                    │
              (if fail)
                    ▼
              Repair Shop
```

### 2. Run a Swarm
```bash
python -m immigration.swarm_engine run audit \
    --task "Review security" --files "auth.py"
```

### 3. Debug a Failure
```bash
# Check status
python factory/orchestrator.py status | grep FAILED

# Diagnose
python -m repairshop.core diagnose TICKET-001

# Fix
python -m repairshop.core fix TICKET-001

# Re-test
python -m testtrack.core run tests/test_auth.py
```

---

## Data Paths

```
~/.autonomous/
├── factory/                  # Tickets, workers, health
│   ├── tickets/
│   ├── health/
│   └── passes/
├── paradise-city/
│   ├── controltower/         # Directives, plans
│   ├── testtrack/            # Test results
│   ├── repairshop/           # Debug cases
│   ├── immigration/          # Agent registry
│   └── postal/               # Messages
└── memory/                   # Knowledge base

~/.paradise-city/
├── notifications/            # Alert history
├── library/                  # Research cache
└── museum/                   # Maps and diagrams
```

---

## Key Configuration Files

| File | Purpose |
|------|---------|
| `factory/config/thresholds.json` | Time/cost limits |
| `controltower/config/routing_rules.json` | Work routing |
| `immigration/catalog/skill_tree.json` | Agent skills |
| `museum/archives/` | Maps and diagrams |

---

## Severity Levels

| Level | Use Case | Response |
|-------|----------|----------|
| **P0** | Fire/Critical | Immediate |
| **P1** | Urgent | Within hour |
| **P2** | Normal | Same day |
| **P3** | Background | When possible |

---

## Grid Events Quick Reference

| Event | Meaning |
|-------|---------|
| `*.ticket.created` | New work item |
| `*.ticket.completed` | Work finished |
| `*.ticket.failed` | Work failed |
| `*.escalation` | Threshold violation |
| `*.directive.issued` | New directive |
| `directive.completed` | Directive done |

---

## Troubleshooting

| Problem | Check | Fix |
|---------|-------|-----|
| Workers not spawning | Governor budget | Check `governor status` |
| Tests not running | Test Track queue | Check `testtrack status` |
| Alerts not sending | Telegram token | Verify env vars |
| High heat | Factory load | Increase WIP limits |
| Stale tickets | Radar | Run `radar scan` |

---

## Trust Ladder

| Level | Meaning | Review |
|-------|---------|--------|
| **L0** | New agent | Everything |
| **L1** | Learning | P1+ only |
| **L2** | Trusted | P0 only |
| **L3** | Expert | Exceptions only |

---

## Port Tiers

| Tier | Model | Cost | Use |
|------|-------|------|-----|
| **fast** | llama3.2:3b | Free | Quick tasks |
| **balanced** | llama3.1:8b | Free | Standard work |
| **powerful** | nemotron-3-nano | Free | Complex reasoning |

---

## Swarm Profiles

| Profile | Agents | Use Case |
|---------|--------|----------|
| **audit** | 4 | Security/code review |
| **audit_native** | 2 | Deep file analysis |
| **security_hardening** | 4 | Security fixes |
| **decision** | 4 | Multi-perspective decisions |
| **ideation** | 4 | Brainstorming |

---

## Station WIP Limits

| Station | Limit | Type |
|---------|-------|------|
| Builder | 3 | Implementation |
| Researcher | 2 | Investigation |
| Verifier | 5 | Testing |
| Integrator | 1 | Merge/Deploy |

---

## Environment Variables

| Variable | Purpose |
|----------|---------|
| `TELEGRAM_BOT_TOKEN` | Telegram alerts |
| `TELEGRAM_CHAT_ID` | Telegram chat |
| `BRAVE_API_KEY` | Web search |
| `OLLAMA_HOST` | Local LLM |
| `ANTHROPIC_API_KEY` | Claude API |

---

## One-Liners

```bash
# Check entire system health
python -m streetsweeper sweep quick

# View all active tickets
python factory/orchestrator.py status | grep ACTIVE

# See recent failures
python -m notifications.cli history --limit 20 | grep ERROR

# Find stuck work
python controltower/radar.py scan

# Clean stale state
./scripts/clean-state.sh

# Run integration test
python integration_test.py
```

---

## Getting Help

| Resource | Location |
|----------|----------|
| Building docs | `docs/buildings/*.md` |
| Protocols | `{building}/PROTOCOL.md` |
| Security | `SECURITY.md` |
| Architecture | `ARCHITECTURE_PLAN.md` |
| CLAUDE.md | Root project guide |

---

## Architecture at a Glance

```
┌─────────────────────────────────────────────────────┐
│                    Control Tower                    │
│                 (Planning & Governance)             │
└───────────────────────┬─────────────────────────────┘
                        │
        ┌───────────────┼───────────────┐
        ▼               ▼               ▼
┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│   Factory    │ │ Immigration  │ │   Library    │
│  (Execute)   │ │   (Agents)   │ │  (Research)  │
└──────┬───────┘ └──────────────┘ └──────────────┘
       │
       ▼
┌──────────────┐ ┌──────────────┐
│  Test Track  │ │ Repair Shop  │
│  (Validate)  │ │   (Debug)    │
└──────────────┘ └──────────────┘
       │
       ▼
┌─────────────────────────────────────────────────────┐
│  Commons: Museum, Memory, Notifications, Postal     │
└─────────────────────────────────────────────────────┘
```

---

*Last Updated: 2026-02-16*
*Paradise City v3 Documentation*
