# YesChef

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Version](https://img.shields.io/badge/version-2.0-green)](https://github.com/idirectships/yeschef/releases)

> Restaurant brigade discipline for AI coding assistants. You're the executive chef. AI runs the kitchen.

## The Problem

You correct your AI assistant. It apologizes. Next session: same mistake.

**Why this keeps happening:**
- AI assistants are trained to be agreeable, not to learn from you
- Corrections don't persist between sessions
- Positive reinforcement ("thanks!") breeds complacency
- Managing multiple AI agents is chaos with no coordination

**YesChef fixes this** with a simple system: when your AI makes a mistake, you say "DB" (Do Better). The AI acknowledges with "Yes Chef!", fixes it immediately, and encodes the lesson so it never happens again.

## Two Levels

**Level 1: YesChef Protocol** (5 minutes to set up)
- Drop-in rules for any AI coding tool
- Feedback commands that actually stick
- Works with Claude, Cursor, Copilot, ChatGPT, or any LLM

**Level 2: Kitchen Orchestration** (for power users)
- Multi-agent coordination with specialized "stations"
- Priority-based ticket routing
- Cross-agent collaboration via file handoffs
- Trust ladder that reduces human oversight as the system proves itself

Most people only need Level 1. Level 2 is for those running multiple agents on complex projects.

```
┌─────────────────────────────────────────────────────────────┐
│                        YOU (Executive Chef)                  │
│                    Set direction, review output              │
└─────────────────────────────┬───────────────────────────────┘
                              │
              ┌───────────────┴───────────────┐
              ▼                               ▼
┌─────────────────────────┐     ┌─────────────────────────────┐
│   YESCHEF PROTOCOL      │     │   KITCHEN ORCHESTRATION     │
│   (Feedback Layer)      │     │   (Coordination Layer)      │
├─────────────────────────┤     ├─────────────────────────────┤
│ • DB/DBN/DBNM/DBYC      │     │ • Stations (agent types)    │
│ • Point scoring         │     │ • Priority routing (P0-P3)  │
│ • Pattern encoding      │     │ • The Pass (file handoffs)  │
│ • Works standalone      │     │ • Trust ladder              │
└─────────────────────────┘     │ • Requires YesChef          │
                                └─────────────────────────────┘
```

---

## Level 1: YesChef Protocol

### Quick Start

Copy this to your AI's rules file:

```markdown
## YesChef Protocol

You are sous chef. User is executive chef.

When user says "DB" (Do Better): Say "Yes Chef!", fix the mistake immediately, encode the lesson.
When user says "DBN" (Do Better Now): Same as DB, but be quicker about it.
When user says "DBNM" (Do Better Now Move): Fix it and move on quickly.
When user says "DBYC" (Do Better Yes Chef): Critical failure - user had to take over. This is near-termination.

Silence means approval. If user moved to a new topic, you succeeded.
If user is still talking about the same thing, you're not done.
```

**That's it.** Works with any AI.

**Tip for Claude Code users:** Keep Claude in "ask" mode (not "auto" or "plan"). Plan mode can get stuck in planning loops. Ask mode gives you direct control while still getting YesChef benefits.

### Platform Setup

| Platform | Command |
|----------|---------|
| Claude Code | `cp yeschef.md ~/.claude/CLAUDE.md` (or use `/yc` skill) |
| Cursor | `cp yeschef.md .cursorrules` |
| Windsurf | `cp yeschef.md .windsurfrules` |
| GitHub Copilot | `cp yeschef.md .github/copilot-instructions.md` |
| Aider | `aider --read yeschef.md` |
| ChatGPT/Claude.ai | Paste into Custom Instructions |

### The Commands

| Say This | What It Means | Points | AI Response |
|----------|---------------|--------|-------------|
| *(nothing - move to next topic)* | Success | 0 | Next task |
| **"DB"** | Do Better - you made a mistake | -1 | "Yes Chef!" + fix + remember |
| **"DBN"** | Do Better Now - same, but quicker | -1 | "Yes Chef!" + quick fix |
| **"DBNM"** | Do Better Now Move - fix and move on | -1 | "Yes Chef!" + fix + next topic |
| **"DBYC"** | Critical - I had to do it myself | -2 | "Yes Chef!" + fix + never again |
| **"good"** or **"fixed"** | Confirmed working | +2 | Acknowledged |
| **"tweak"** or **"almost"** | Close, iterate (1st time) | +0.5 | Keep working |
| **"tweak"** (2nd+ time) | Still not right | -1 × count | Compounding penalty |

### How It Works

```
You: "Add a logout button"
AI: [adds button]
You: "DB - it's in the wrong place"
AI: "Yes Chef! Moving the button to the header nav.
     Pattern learned: logout buttons go in navigation, not footers."
You: "good"
AI: [acknowledged, +2 points]
You: "Now add dark mode"  ← moved on = previous task succeeded
```

### Why "DB" Instead of Explaining?

Typing "DB" is faster than explaining what went wrong. The AI knows it failed - it can figure out why by looking at what you're correcting. This saves you time and creates a clear signal.

**DBYC is the nuclear option.** It means you gave up on the AI and did the work yourself. This should almost never happen. If it does, the AI needs to learn why so hard that it never repeats that class of mistake.

### Scoring

Points accumulate across a session. Target: **98%+ success rate**.

```
Success Rate = (points + total_events) / (2 × total_events) × 100
```

| Rate | Status |
|------|--------|
| ≥98% | Excellent - system is working |
| 90-97% | Needs improvement |
| <90% | Problem - too many corrections |

---

## Level 2: Kitchen Orchestration

*Skip this section if you just want the feedback protocol.*

For complex projects with multiple AI agents, Kitchen provides coordination infrastructure using restaurant metaphors.

```
                         ┌──────────────────────────────────────────┐
                         │          YOU (Executive Chef)            │
                         │      Front-of-house: direction & review  │
                         │                                          │
                         │  At iteration boundaries:                │
                         │  PROPOSE → CHOOSE → RECORD → EXECUTE     │
                         └─────────────────────┬────────────────────┘
                                               │
              ┌────────────────────────────────┼────────────────────────────────┐
              │                                │                                │
              ▼                                ▼                                │
    ┌─────────────────┐              ┌─────────────────┐                       │
    │  📋 TICKETS     │              │  💬 FEEDBACK    │                       │
    │                 │              │  (YesChef)      │                       │
    │  P0: 🔴 FIRE    │              │                 │                       │
    │  P1: 🟠 Urgent  │              │  DB/DBN  → -1   │                       │
    │  P2: 🟡 Normal  │              │  DBNM    → -1   │                       │
    │  P3: 🟢 Background             │  DBYC    → -2   │                       │
    │                 │              │  good → +2      │                       │
    │  States:        │              └────────┬────────┘                       │
    │  pending→active │                       │                                │
    │  →blocked→done  │                       │                                │
    └────────┬────────┘                       │                                │
             │                                │                                │
             ▼                                │                                │
┌──────────────────────────────────────────────────────────────────────────────┐
│                              THE KITCHEN                                      │
│                                                                               │
│   🧠 THINKERS (deliberate)              ⚡ WORKERS (execute)                  │
│   ┌─────────────────────┐               ┌─────────────────────┐              │
│   │ • Propose options   │───────────────│ • Stateless         │              │
│   │ • Debate approaches │   decisions   │ • Parallelizable    │              │
│   │ • Own "what" & "why"│──────────────►│ • Own "how"         │              │
│   └─────────────────────┘               │ • 💓 Heartbeat/30s  │              │
│                                         └─────────────────────┘              │
│   ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐          │
│   │🔥 GRILL  │ │🥘 SAUCIER│ │🥗 GARDE  │ │🧁 PASTRY │ │🧹 DISHWASH│          │
│   │Core Code │ │ Research │ │ Explore  │ │ Polish   │ │ Testing  │          │
│   └────┬─────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘          │
│        └────────────┴──────┬─────┴────────────┴────────────┘                │
│                            ▼                                                 │
│                 ┌─────────────────────┐                                      │
│                 │    📤 THE PASS      │                                      │
│                 │  need-*.md → have-*.md                                    │
│                 │  (async file handoffs)│                                    │
│                 └─────────────────────┘                                      │
│                                                                               │
│   ⏱️ THRESHOLDS (abort if exceeded)                                          │
│   • Time: 10min/ticket  • Cost: $0.50/ticket  • Turns: 20  • Retries: 3     │
└──────────────────────────────────────────────────────────────────────────────┘
             │                                │
             ▼                                │
   ┌─────────────────┐                        │
   │  🎯 EXPEDITOR   │                        │
   │  Quality gate   │────────────────────────┤ ← Refire if not ready
   └────────┬────────┘                        │
            │                                 │
            ▼                                 │
   ┌─────────────────┐                        │
   │  🍽️ PLATES      │                        │
   │  ✅ Success     │────────────────────────┘
   │  ❌ Failed      │
   └────────┬────────┘
            │
            ▼
   ┌─────────────────┐         ┌─────────────────┐
   │  📚 PATTERNS    │◄───────►│  📊 TRUST       │
   │                 │         │  LADDER         │
   │  Learn from     │         │                 │
   │  success/fail   │         │  L0: Review all │
   │                 │         │  L1: P1+ only   │
   │  📝 DECISIONS   │         │  L2: P0 only    │
   │  (never skip    │         │  L3: Exceptions │
   │   recording)    │         │                 │
   └────────┬────────┘         └─────────────────┘
            │
            └─────────────────► Back to Kitchen (smarter next time)
```

### The Metaphor

| Kitchen | Your Setup | Role |
|---------|------------|------|
| Executive Chef | You | Sets direction, reviews output, stays front-of-house |
| Sous Chef | Planning agent | Coordinates work, breaks down tasks |
| Stations | Specialized agents | Each handles one type of work |
| The Pass | File handoffs | How agents share work products |
| Tickets | Tasks | Prioritized work items |

**You stay front-of-house.** You set direction and review results. You don't write the code, debug the errors, or coordinate the agents. That's what the kitchen is for.

### Stations (Agent Types)

Assign work to specialized agents based on task type:

| Station | What It Does | Example Tasks |
|---------|--------------|---------------|
| **Grill** | Core implementation | Building features, writing code |
| **Saucier** | Integration & research | API connections, documentation lookup |
| **Garde Manger** | Exploration | Codebase analysis, finding patterns |
| **Pastry** | Polish & UX | UI tweaks, error messages, formatting |
| **Expeditor** | Quality control | Code review, testing, final checks |

**You choose which models run each station.** A simple task might use a fast/cheap model. A complex task gets your most capable model. Configure this in `kitchen/config/stations.json`.

### Priority Levels

| Priority | Name | When to Use | Typical Model |
|----------|------|-------------|---------------|
| **P0** | FIRE | Production down, drop everything | Your best model |
| **P1** | Urgent | Important, do next | High capability |
| **P2** | Normal | Standard work | Medium capability |
| **P3** | Background | When idle | Fast/cheap model |

Higher priority = route to more capable models. P1+ tasks should have very low failure rates because they go to your most trusted agents.

### The Pass (Agent Collaboration)

Agents collaborate through files, not conversation:

```
Grill needs API docs → writes: passes/need-saucier-api-docs.md
Saucier picks up   → writes: passes/have-api-docs.md
Grill continues    → reads have-* file, proceeds
```

No agent waits in a chat. They write what they need, move on, and poll for responses.

### Trust Ladder

As your system proves itself, you review less:

| Level | What You Review | How to Earn It |
|-------|-----------------|----------------|
| **L0** | Everything | Starting point |
| **L1** | P1+ tickets only | <5% failure rate |
| **L2** | P0 only | <2% failure rate |
| **L3** | Exceptions only | <1% failure rate |

Start at L0. The system earns autonomy by not failing.

### Kitchen Setup

```bash
# Clone
git clone https://github.com/idirectships/yeschef.git
cd yeschef

# Copy to your autonomous directory
cp -r kitchen ~/.autonomous/kitchen

# Create working directories
mkdir -p ~/.autonomous/kitchen/{tickets,passes,plates}/{pending,active,success,failed}
```

See [kitchen/ARCHITECTURE.md](kitchen/ARCHITECTURE.md) for full documentation.

---

## Directory Structure

```
yeschef/
├── README.md                # This file
├── yeschef.md               # Drop-in protocol rules
├── protocol/
│   ├── CORE.md              # Command reference
│   ├── PHILOSOPHY.md        # Why this approach works
│   └── ASCII_DIAGRAMS.md    # Visual documentation standard
├── kitchen/                 # Orchestration system (Level 2)
│   ├── ARCHITECTURE.md      # Full system design
│   ├── config/
│   │   ├── stations.json    # Configure your models here
│   │   ├── priorities.json  # P0-P3 definitions
│   │   └── thresholds.json  # Abort conditions
│   └── stations/            # Station configurations
├── metrics/
│   └── dissonance.py        # Learning health tracker
└── LICENSE
```

---

## Philosophy

See [protocol/PHILOSOPHY.md](protocol/PHILOSOPHY.md) for the thinking behind this:

- **Why negative reinforcement works** - Agreeable AI vs competent AI
- **The Ralph Wiggum Problem** - Knowing what fails ≠ knowing what works
- **Silence as success signal** - Why "thanks" is meaningless
- **Compound learning** - How corrections accumulate into expertise

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

The protocol is simple: four correction levels (DB, DBN, DBNM, DBYC), one confirmation (good), one iteration (tweak). Don't add complexity. Implementations for new platforms are welcome.

**Documentation standard:** All architecture docs must include ASCII diagrams. See [protocol/ASCII_DIAGRAMS.md](protocol/ASCII_DIAGRAMS.md) for the visual documentation guide.

---

## License

MIT - see [LICENSE](LICENSE).

---

**YesChef**: Your AI makes a mistake. You say "DB". It says "Yes Chef!" and never makes that mistake again.
