# ASCII Architecture Diagrams

**Rule:** Every architecture document MUST include ASCII visual diagrams.

## Why This Matters

- **Instant comprehension**: A diagram shows relationships that take paragraphs to explain
- **Universal rendering**: ASCII works in terminals, editors, GitHub, email, anywhere
- **Forces clarity**: If you can't draw it, you don't understand it
- **Diffs well**: Text-based diagrams show meaningful changes in version control

## Required Elements

Every architecture diagram MUST show:

1. **Components** - Named boxes for each system part
2. **Relationships** - Lines/arrows showing connections
3. **Flow direction** - Arrows indicating data/control flow
4. **Feedback loops** - Cycles back to earlier stages
5. **States** - Key states and transitions

## Diagram Template

```
┌─────────────────────────────────────────────────────────────┐
│                     SYSTEM NAME                              │
│                   Brief description                          │
└─────────────────────────┬───────────────────────────────────┘
                          │
          ┌───────────────┴───────────────┐
          ▼                               ▼
┌─────────────────────┐     ┌─────────────────────────────┐
│   COMPONENT A       │     │   COMPONENT B               │
│   Description       │     │   Description               │
├─────────────────────┤     ├─────────────────────────────┤
│ • Feature 1         │     │ • Feature 1                 │
│ • Feature 2         │     │ • Feature 2                 │
└─────────────────────┘     └─────────────────────────────┘
          │                               │
          └───────────────┬───────────────┘
                          ▼
              ┌─────────────────────┐
              │   OUTPUT/RESULT     │
              └─────────────────────┘
                          │
                          └──────────────► Back to Component A (feedback)
```

## Box Drawing Characters

Use these for clean, consistent diagrams:

```
Corners:  ┌ ┐ └ ┘
Lines:    ─ │
Joins:    ├ ┤ ┬ ┴ ┼
Arrows:   → ← ↑ ↓ ▶ ◀ ▲ ▼
Bullets:  • ◦ ■ □
Status:   ✅ ❌ ⚠️ 🔴 🟡 🟢
```

## Flow Indicators

```
Sequential:     A ─────► B ─────► C

Branching:      A ───┬───► B
                     └───► C

Merging:        A ───┐
                     ├───► C
                B ───┘

Feedback:       A ─────► B ─────► C
                ▲                 │
                └─────────────────┘

Bidirectional:  A ◄────► B
```

## Labeling Connections

```
           decision
    A ─────────────────► B
              │
              │ error
              ▼
              C
```

## Subgraph Nesting

```
┌──────────────────────────────────────────┐
│  OUTER SYSTEM                            │
│  ┌─────────────┐     ┌─────────────┐    │
│  │  Inner A    │ ──► │  Inner B    │    │
│  └─────────────┘     └─────────────┘    │
└──────────────────────────────────────────┘
```

## Examples

### Simple Flow
```
User Request → Router → Handler → Response
                 │
                 └──► Logger
```

### State Machine
```
┌─────────┐   start   ┌─────────┐   complete   ┌─────────┐
│ PENDING │ ────────► │ ACTIVE  │ ──────────► │  DONE   │
└─────────┘           └─────────┘             └─────────┘
                           │
                           │ blocked
                           ▼
                      ┌─────────┐
                      │ BLOCKED │
                      └─────────┘
```

### Multi-layer Architecture
```
┌─────────────────────────────────────────┐
│              PRESENTATION               │
├─────────────────────────────────────────┤
│              APPLICATION                │
├─────────────────────────────────────────┤
│                DOMAIN                   │
├─────────────────────────────────────────┤
│             INFRASTRUCTURE              │
└─────────────────────────────────────────┘
```

## Anti-patterns

**DON'T:**
- Use only text descriptions without visuals
- Create diagrams that span 100+ columns (hard to read)
- Skip feedback loops (they're often the most important part)
- Use inconsistent arrow styles in the same diagram

**DO:**
- Keep width under 80 columns when possible
- Show the happy path AND error/feedback paths
- Use consistent spacing and alignment
- Add a legend if using non-obvious symbols

## Enforcement

When reviewing architecture documentation:

1. **No diagram?** → Request one before approving
2. **Missing components?** → Ask what's not shown
3. **No feedback loops?** → Ask "what happens when X fails?"
4. **Too complex?** → Split into multiple focused diagrams

---

*"If you can't draw it, you can't build it."*
