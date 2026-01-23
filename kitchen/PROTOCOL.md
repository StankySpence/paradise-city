# Kitchen Protocol

The Restaurant Model for Claude Orchestration.

## Concept

Every project is a **restaurant**. Every Claude session is a **service** (shift). Every agent is a **cook** working a **station**.

## Terminology

| Old Term | Kitchen Term | Description |
|----------|--------------|-------------|
| session | service | A work shift, handling tickets |
| agent | cook | A worker at a station |
| agent type | station | Where a cook works (grill, saucier, etc.) |
| event | ticket | An order, callback, or update |
| learning | recipe | Knowledge captured for the recipe book |
| reflection | special | Synthesized insight (daily special) |
| project | restaurant | The codebase being worked on |
| tech stack | cuisine | The project's technology flavor |
| model | heat level | Intensity (haiku=low, sonnet=medium, opus=high) |

## Stations

| Station | Role | Maps To | Heat |
|---------|------|---------|------|
| **Head Chef** | Orchestration, final decisions | plan-agent (opus) | High |
| **Sous Chef** | Planning, prep | plan-agent | High |
| **Grill** | Main implementation | general-purpose | Medium |
| **Saucier** | Research, integration | research-agent | Medium |
| **Garde Manger** | Cold prep, exploration | Explore | Low |
| **Dishwasher** | Testing, cleanup | general-purpose | Low |
| **Expeditor** | Quality control at The Pass | review-agent | High |

## The Pass

The Pass is the counter between kitchen and dining room. It has two modes:

### INTAKE (Expo)
- Reads incoming tickets (user prompts)
- Enriches context with project detection
- Asks clarifying questions when orders are unclear
- Routes to appropriate stations

### OUTPUT (Expeditor)
- Checks finished dishes before serving
- Quality control on session outcomes
- Suggests improvements
- Can send back for refire

## Planning Loop

The Sous Chef follows a planning process:

1. **Minimum 3 iterations** before execution
2. **Maximum 5 iterations** to prevent over-planning
3. Head Chef review required before firing (executing)

```
Ticket → Sous Chef → Draft Plan → Head Chef Review
                          ↑              ↓
                          └── Iterate ←──┘
                                         ↓
                               Approved → Fire (Execute)
```

## Cuisines

| Cuisine | Tech Stack | Characteristics |
|---------|------------|-----------------|
| Asian Fusion | Next.js | Modern, full-stack |
| Italian | Python/FastAPI | Backend-focused, hearty |
| French | Rust | Precise, efficient |
| American | Node/Express | Versatile |
| Mexican | React | Component-focused |
| Korean | Vue | Progressive |
| Fusion | Monorepo | Multi-cuisine |

## Database Schema

Kitchen tables with backward-compatible views:

- `services` (was `sessions`)
- `cooks` (was `agents`)
- `tickets` (was `events`)
- `equipment_usage` (was `mcp_usage`)
- `recipes` (was `learnings`)
- `specials` (was `reflections`)

## Files

```
~/.autonomous/kitchen/
├── PROTOCOL.md          # This file
├── planning_loop.py     # 3-5 iteration planning
├── head_chef.py         # Review and coordination
├── restaurant_detector.py # Project/cuisine detection
└── stations/
    ├── grill.yaml       # Implementation config
    ├── saucier.yaml     # Research config
    ├── sous_chef.yaml   # Planning config
    ├── garde_manger.yaml # Exploration config
    ├── dishwasher.yaml  # Testing config
    ├── expeditor.yaml   # QA config
    └── head_chef.yaml   # Orchestration config

~/.autonomous/db/
├── orchestrator.db      # SQLite database
├── kitchen-schema.sql   # New schema
└── kitchen.py           # Python interface

~/.claude/hooks/
├── the-pass.ts          # INTAKE/OUTPUT hook
├── the-pass.sh          # Shell wrapper
└── ticket-router.sh     # Complex order routing
```

## Usage

### Starting a Service
```python
from kitchen import start_service, hire_cook

service_id = start_service("/path/to/project", "Asian Fusion")
cook_id = hire_cook(service_id, "grill", "line_cook", heat_level="medium")
```

### Planning
```python
from planning_loop import create_plan
from head_chef import get_head_chef

plan = create_plan("Add dark mode", "my-app", "nextjs")
plan.goal = "Implement dark mode toggle"
plan.phases = [{"name": "Setup", "description": "..."}]
plan.add_iteration(["Initial draft"])

chef = get_head_chef()
review = chef.review_plan(plan)
```

### Detection
```python
from restaurant_detector import detect_restaurant

restaurant = detect_restaurant("/path/to/project")
print(f"Cuisine: {restaurant.cuisine}")
print(f"Stations: {restaurant.stations_available}")
```

## Principles

1. **Quality over speed** - Every dish inspected at the pass
2. **Clear communication** - Tickets called loud and clear
3. **Minimum 3 iterations** - No half-baked plans
4. **Station ownership** - Each cook owns their output
5. **Continuous improvement** - Recipes become specials

---

*"Yes Chef!" - The Kitchen Protocol*
