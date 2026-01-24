# Paradise City v3 Architecture Plan

**Status:** PLANNING ONLY - DO NOT IMPLEMENT
**Date:** 2026-01-24

---

## Design Principles

1. **Generation ≠ Iteration** - Building things vs refining things are separate concerns
2. **Grid ≠ Postal** - Machine-to-machine (fast) vs human-facing (async) are distinct
3. **Research → Development** - R&D must stay unified to prevent context loss
4. **Simplify by Grouping** - 4 annexes containing related buildings

---

## The 4 Annexes

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           PARADISE CITY v3                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐             │
│  │  COMMAND ANNEX  │  │  FACTORY ANNEX  │  │   QA ANNEX      │             │
│  │  (Strategy)     │  │  (Generation)   │  │   (Iteration)   │             │
│  ├─────────────────┤  ├─────────────────┤  ├─────────────────┤             │
│  │ Control Tower   │  │ Factory         │  │ Test Track      │             │
│  │   └─ Grid       │  │   ├─ Assembly   │  │   └─ Validators │             │
│  │   └─ Governor   │  │   ├─ Foundry    │  │ Repair Shop     │             │
│  │   └─ Board      │  │   └─ Studio     │  │   └─ Debuggers  │             │
│  │ Academy         │  │ R&D             │  │                 │             │
│  │   └─ Modes      │  │   ├─ Library    │  │                 │             │
│  │   └─ Routing    │  │   └─ Lab        │  │                 │             │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘             │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────┐           │
│  │                    COMMONS ANNEX (Shared Services)          │           │
│  ├─────────────────────────────────────────────────────────────┤           │
│  │ Memory (Cognee)  │  Museum (Docs)  │  Locksmith (Secrets)   │           │
│  │ Postal (Output)  │  Infrastructure (Dispatch)               │           │
│  └─────────────────────────────────────────────────────────────┘           │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Annex Details

### 1. COMMAND ANNEX (Strategy & Direction)
**Purpose:** Where decisions are made, resources allocated, work routed

| Building | Role | Contains |
|----------|------|----------|
| **Control Tower** | Central command | Grid (pub/sub), Governor (budget), Board (complexity) |
| **Academy** | Agent assembly | Modes, Routing, Embassies (from Port) |

**Key insight:** Governor and Board live inside Control Tower, not standalone. They're functions of command, not separate buildings.

### 2. FACTORY ANNEX (Generation)
**Purpose:** Where things get built - code, content, artifacts

| Building | Role | Contains |
|----------|------|----------|
| **Factory** | Task execution | Assembly (orchestrator), Foundry (specialized workshops), Studio (creative) |
| **R&D** | Research + Development | Library (research), Lab (experiments → code) |

**Workshops inside Factory:**
- **Assembly Line** - Standard task execution (was Kitchen)
- **Foundry** - Heavy lifting, complex builds
- **Studio** - Creative work, design (absorbs Art Studio)

**R&D unification:** Library findings flow directly to Lab. No handoff, no context loss.

### 3. QA ANNEX (Iteration & Refinement)
**Purpose:** Where things get tested, debugged, improved

| Building | Role | Contains |
|----------|------|----------|
| **Test Track** | Validation | Validators, test runners, coverage |
| **Repair Shop** | Debugging | Debuggers, fix workflows, learning extraction |

**The Loop:**
```
Factory → Test Track → [pass] → Complete
              ↓
           [fail]
              ↓
         Repair Shop → Factory (re-gen)
```

Test Track and Repair Shop stay separate but work as a pair. Iteration is their shared purpose.

### 4. COMMONS ANNEX (Shared Services)
**Purpose:** Cross-cutting infrastructure all annexes need

| Building | Role |
|----------|------|
| **Memory** | Cross-session knowledge (Cognee) |
| **Museum** | Documentation, maps, artifacts |
| **Locksmith** | Credentials, secrets |
| **Postal** | Human-facing output (reports, approvals, notifications) |
| **Infrastructure** | Dispatch board, briefings, outcomes |

---

## Communication Architecture

### Grid (Inside Control Tower)
- **Type:** Fast pub/sub
- **Purpose:** Machine-to-machine, internal routing
- **Channels:** Topics per annex, priority queues
- **Speed:** Synchronous where possible

### Postal (Commons)
- **Type:** Async message delivery
- **Purpose:** Human-in-the-loop, reports, approvals
- **Format:** Structured notifications, not raw data
- **Destination:** User, logs, external systems

```
┌──────────────────────────────────────────────────────┐
│                      GRID                            │
│  ┌──────┐    ┌──────┐    ┌──────┐    ┌──────┐       │
│  │Cmd   │←──→│Factory│←──→│ QA   │←──→│Commons│      │
│  │Annex │    │Annex │    │Annex │    │Annex │       │
│  └──────┘    └──────┘    └──────┘    └──────┘       │
│       ↑                                              │
│       └─── Control Tower manages routing ───────────│
└──────────────────────────────────────────────────────┘
                          │
                          ↓
┌──────────────────────────────────────────────────────┐
│                     POSTAL                           │
│  Async → Human-facing → Reports → Approvals          │
└──────────────────────────────────────────────────────┘
```

---

## Data Flow (The "Sewer System")

### Inbound Pipeline
```
External → Control Tower (classify, route) → Appropriate Annex
```

### Internal Pipeline
```
Command → Factory (generate) → QA (validate) → [iterate or complete]
```

### Outbound Pipeline
```
Any Annex → Postal → Human/External
```

### Cleanup/Learning
```
Completed Tasks → Memory (learnings)
Failed Tasks → Repair Shop (extract lessons) → Memory
```

---

## Migration Path

### Phase 1: Structural
- [ ] Kitchen → Factory (rename, add workshop concept)
- [ ] Library + Lab → R&D (merge into single building)
- [ ] Move Governor inside Control Tower (not standalone)
- [ ] Move Grid inside Control Tower
- [ ] Art Studio → Factory/Studio workshop

### Phase 2: Communication
- [ ] Implement Grid pub/sub in Control Tower
- [ ] Refactor Postal for human-only output
- [ ] Wire annexes to Grid

### Phase 3: Cleanup
- [ ] Remove Port (absorbed into Academy)
- [ ] Update all PROTOCOL.md files
- [ ] Update CLAUDE.md
- [ ] Test integration flows

---

## Missing Capabilities (Gap Analysis)

### 1. SELF-SKILL CREATION (Critical Gap)

The city can discover improvements (Lab) but cannot **create new capabilities** from those learnings.

**Current state:**
- Lab discovers improvements → creates Beads (issue tracking)
- Repair Shop fixes bugs → learnings go to Memory
- No mechanism to generate new skills/modes from patterns

**Needed: Forge (inside R&D)**

```
Pattern Detection → Skill Proposal → Validation → Registration
     (Lab)            (Forge)        (QA)        (Academy)
```

**Forge responsibilities:**
1. **Pattern extraction** - Find recurring solutions across sessions
2. **Skill templating** - Generate SKILL.md from patterns
3. **Mode creation** - Create new reasoning modes from successful approaches
4. **Preamble generation** - Generate agent preambles from effective prompts
5. **Swarm profile creation** - Auto-create SWARM_PROFILES from mode combinations that work

**Flow:**
```
Memory (patterns) → Forge (synthesize) → QA (validate) → Academy (register)
                         ↑                    ↓
                    Lab (discoveries)    [if fails, iterate]
```

### 2. CROSS-SESSION PATTERN RECOGNITION

**Current state:**
- Memory stores facts (Cognee)
- No automatic pattern detection
- Manual learning extraction (Kitchen Protocol DB/DBN)

**Needed: Pattern Recognizer (inside Memory or Forge)**
- Scans completed sessions
- Identifies recurring solutions
- Extracts reusable patterns
- Feeds Forge for skill creation

### 3. FEEDBACK LOOP CLOSURE

**Current state:**
- Tasks complete → outcome logged
- No structured feedback to improve routing decisions

**Needed: Feedback Integrator (inside Control Tower)**
```
Outcome Data → Analyze Success/Failure → Update Routing Rules
                                              ↓
                                    Adjust Complexity Assessment
                                              ↓
                                    Refine Model Selection
```

### 4. AUTONOMOUS IMPROVEMENT PIPELINE

**Full self-improvement loop (missing pieces in bold):**

```
1. Lab: Discover improvement opportunities
2. **Forge: Propose capability (skill/mode/preamble)**
3. Factory: Generate implementation
4. QA: Validate it works
5. **Registry: Add to Academy catalog**
6. Memory: Record the learning
7. **Feedback: Measure if it improved outcomes**
```

### 5. TRUST LADDER INTEGRATION

**Current state:**
- Kitchen Protocol defines L0-L3 trust
- No automated trust level adjustment
- Manual promotion/demotion

**Needed: Trust Manager (inside Control Tower)**
- Tracks task outcomes by agent type
- Automatically adjusts review requirements
- Escalates on failure patterns
- Relaxes on success streaks

---

## Expanded Architecture with Missing Pieces

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           PARADISE CITY v3                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐             │
│  │  COMMAND ANNEX  │  │  FACTORY ANNEX  │  │   QA ANNEX      │             │
│  │  (Strategy)     │  │  (Generation)   │  │   (Iteration)   │             │
│  ├─────────────────┤  ├─────────────────┤  ├─────────────────┤             │
│  │ Control Tower   │  │ Factory         │  │ Test Track      │             │
│  │   ├─ Grid       │  │   ├─ Assembly   │  │   └─ Validators │             │
│  │   ├─ Governor   │  │   ├─ Foundry    │  │ Repair Shop     │             │
│  │   ├─ Board      │  │   └─ Studio     │  │   └─ Debuggers  │             │
│  │   ├─ Feedback*  │  │ R&D             │  │                 │             │
│  │   └─ Trust*     │  │   ├─ Library    │  │                 │             │
│  │ Academy         │  │   ├─ Lab        │  │                 │             │
│  │   ├─ Modes      │  │   └─ Forge*     │  │                 │             │
│  │   ├─ Routing    │  │                 │  │                 │             │
│  │   └─ Registry*  │  │                 │  │                 │             │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘             │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────┐           │
│  │                    COMMONS ANNEX (Shared Services)          │           │
│  ├─────────────────────────────────────────────────────────────┤           │
│  │ Memory (Cognee)       │  Museum (Docs)   │  Locksmith       │           │
│  │   └─ Pattern Rec*     │                  │                  │           │
│  │ Postal (Output)       │  Infrastructure  │                  │           │
│  └─────────────────────────────────────────────────────────────┘           │
│                                                                             │
│  * = New/Missing component                                                 │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Self-Skill Creation Flow (Detailed)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     SELF-SKILL CREATION PIPELINE                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────┐     ┌─────────────┐     ┌─────────────┐                   │
│  │   DETECT    │────→│  PROPOSE    │────→│  VALIDATE   │                   │
│  │ (Lab/Memory)│     │   (Forge)   │     │    (QA)     │                   │
│  └─────────────┘     └─────────────┘     └─────────────┘                   │
│        ↑                    │                   │                          │
│        │                    ↓                   ↓                          │
│        │            ┌─────────────┐     ┌─────────────┐                   │
│        └────────────│   REFINE    │←────│  REGISTER   │                   │
│          (feedback) │  (iterate)  │     │  (Academy)  │                   │
│                     └─────────────┘     └─────────────┘                   │
│                                                                             │
│  OUTPUTS:                                                                   │
│  ├─ New SKILL.md files → ~/.claude/skills/                                 │
│  ├─ New ReasoningMode entries → academy/catalog/modes.json                 │
│  ├─ New preambles → academy/preambles/                                     │
│  ├─ New SWARM_PROFILES → academy/assembly.py                               │
│  └─ New rules → ~/.claude/rules/                                           │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Open Questions

1. **Infrastructure building** - Does it stay in Commons or get absorbed elsewhere?
2. **Board of Directors** - Inside Control Tower or separate assessment layer?
3. **Core module** - Keep as facade or distribute to annexes?
4. **Forge location** - Inside R&D (Factory Annex) or part of Academy (Command)?
5. **Pattern recognition** - Inside Memory or separate component?
6. **Skill validation** - Does QA validate skills, or is that Academy's job?

---

## What This Plan Does NOT Do

- Over-simplify (learned from feedback)
- Collapse Generation into Iteration
- Merge Test Track and Repair Shop
- Ignore the Grid/Postal distinction
- Implement anything (this is PLAN ONLY)

---

**Next:** User review and feedback before any implementation.
