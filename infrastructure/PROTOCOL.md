# Infrastructure Protocol

**Building:** Infrastructure
**Purpose:** Shared Services
**Status:** Draft

---

## Components

### Briefing Room
Assembles context packets for agents before they start work.

```
~/.autonomous/paradise-city/infrastructure/briefing/
```

### Dispatch Board
City-wide visibility into active work.

```
~/.autonomous/paradise-city/infrastructure/dispatch/
```

### Standards Office
Code, documentation, and communication standards.

```
~/.autonomous/paradise-city/infrastructure/standards/
├── code.md
├── docs.md
└── comms.md
```

### Learning Loop
Records outcomes and improves over time.

```
~/.autonomous/paradise-city/infrastructure/learning/
├── successes/
└── failures/
```

### Escalation
Rules for when to escalate to the Mayor.

```
~/.autonomous/paradise-city/infrastructure/escalation/
└── rules.json
```

## Integration

All buildings use infrastructure services:
- Agents get briefings before work
- Status flows to dispatch board
- All work follows standards
- Outcomes are recorded for learning

---

**Status:** Placeholder - awaiting full protocol definition
