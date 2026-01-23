ould p# Kitchen Protocol v2

```
┌──────────────────────────────────────────────────────────┐
│                 🍳 KITCHEN PROTOCOL v2                   │
├──────────────────────────────────────────────────────────┤
│ INTAKE: Request → Router → P0/P1/P2/P3                   │
│                      ↓                                   │
├──────────────────────────────────────────────────────────┤
│ STATIONS: Expeditor │ Grill │ Saucier │ Garde │ Pastry   │
│                      ↓                                   │
│ THE PASS: need-*.md ──────────────────▶ have-*.md        │
│                      ↓                                   │
│ THINKERS ─────────────────────────▶ WORKERS              │
│ (propose A,B,C)                     (execute, 💓)        │
│         ↓                                ↓               │
├──────────────────────────────────────────────────────────┤
│ 👨‍🍳 HUMAN: Review → Choose → Discuss → Record (NEVER SKIP)│
│                                          ↓               │
├──────────────────────────────────────────────────────────┤
│ LEARNING: Decisions → Patterns → Audit → back to Thinkers│
├──────────────────────────────────────────────────────────┤
│ MONITOR: Dashboard │ Heartbeats │ Health Inspector       │
│ LIMITS:  Time:10m │ Cost:$0.50 │ Turns:20 │ Retries:3    │
├──────────────────────────────────────────────────────────┤
│ OUTPUT:  ✅ Success → pattern    ❌ Failed → learning     │
├──────────────────────────────────────────────────────────┤
│ TRUST:   L0:All │ L1:P1+ │ L2:P0 │ L3:Exceptions         │
│          ▶▶▶ Current: L0 - Human reviews all ◀◀◀        │
└──────────────────────────────────────────────────────────┘
```
