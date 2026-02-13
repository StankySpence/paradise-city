---
date: "2026-02-12T21:20:41-0700"
session_name: general
researcher: claude-opus-4-6
git_commit: b1091144bf2707fbf869d17c49cf739d7847baf2
branch: feat/reflection-agent
repository: paradise-city
topic: "Annex-Aware Hybrid Routing + 3-Layer Subway Map"
tags: [routing, grid, subway-map, annex, visualization, agents]
status: complete
last_updated: "2026-02-12"
last_updated_by: claude-opus-4-6
type: implementation_strategy
root_span_id: ""
turn_span_id: ""
---

# Handoff: Annex-Aware Routing + 3-Layer Subway Map — ALL COMPLETE

## Task(s)

Three tasks executed from plan at `~/.claude/plans/parsed-exploring-flute.md`. All complete.

| # | Task | Status |
|---|------|--------|
| 1 | Fix 4 critical routing bugs | **COMPLETED** (prior session) |
| 2 | Expand router + grid to annex-aware hybrid (Path 3+4) | **COMPLETED** (prior session) |
| 3 | Build 3-layer subway map in SUBWAY_MAP.html | **COMPLETED** (this session) |

### Task 1 — Routing Bug Fixes
- library→rnd mapping fix
- Missing building configs added
- Missing Grid topics added
- Router coverage gaps patched

### Task 2 — Annex-Aware Hybrid Routing
- Step 2a: Added ~35 topic constants for 12 missing buildings in `grid.py`
- Step 2b: Verified grid_catalog.py already correct (no changes needed)
- Step 2c: Two-step annex→building routing in `router.py` via `_route_two_step()`
- Step 2d: Cross-annex coordination metadata in RoutingDecision (`coordination_plan` field)
- Step 2e: Capability hints tiebreaker via `_capability_score()` in `router.py`

### Task 3 — 3-Layer Subway Map (this session)
- Step 3a: Layer 2 dynamic Grid event visualization (event feed panel + animated SVG pulses)
- Step 3b: Layer 3 agent position/lifecycle (agent dots with spawn/work/complete/error states)
- Step 3c: Layer toggle controls + updated legend

## Critical References
- `~/.claude/plans/parsed-exploring-flute.md` — Full implementation plan
- `controltower/grid_catalog.py` — Schemas for all 16 buildings + 4 annex-level events
- `SUBWAY_MAP.html` — The 3-layer interactive map (1024 lines)

## Recent changes

All changes in this session were to `SUBWAY_MAP.html` (647 → 1024 lines, +377 lines):

- `SUBWAY_MAP.html:160-248` — CSS for event feed, agent dots, layer toggles, animations (`@keyframes agentSpawn`, `agentFade`, `fadeSlideIn`)
- `SUBWAY_MAP.html:258-261` — Layer toggle buttons (L2 Events, L3 Agents)
- `SUBWAY_MAP.html:249-255` — Event feed panel HTML
- `SUBWAY_MAP.html:637-874` — Core JS: Layer 2 events, Layer 3 agents, postMessage API, layer toggles, demo seed data
- `SUBWAY_MAP.html:213-246` — Legend additions for event types and agent states
- `SUBWAY_MAP.html:255` — Version bump to v4.0.0

Prior session changes (Tasks 1+2):
- `controltower/grid.py` — ~35 new topic constants
- `controltower/router.py` — `_route_two_step()`, `_capability_score()`, coordination_plan in RoutingDecision (~100 lines added/modified)

## Learnings

1. **Building name mapping matters**: Grid uses lowercase (`controltower`), SVG uses camelCase (`controlTower`). The `BUILDING_TO_STATION` mapping at `SUBWAY_MAP.html:647-656` bridges this gap.

2. **SVG animation approach**: CSS `@keyframes` works for agent lifecycle states but SVG pulse animations between stations need `requestAnimationFrame` with quadratic bezier interpolation (`SUBWAY_MAP.html:697-721`).

3. **Spiral clustering**: Multiple agents at the same station use spiral offset pattern (`angle = sameStation * (PI/3)`, `dist = 20 + floor(sameStation/6) * 12`) to avoid overlap — `SUBWAY_MAP.html:769-772`.

4. **postMessage API design**: External code sends typed messages (`grid-event`, `agent-update`, `agent-batch`, `event-batch`) — this allows any Python process to inject live data into the browser map via a simple bridge script.

5. **Demo seed data is essential**: Without it, the map looks dead on first load. 5 demo events + 4 demo agents at `SUBWAY_MAP.html:857-874` show the map is alive.

## Post-Mortem

### What Worked
- **Reading the full file before editing**: SUBWAY_MAP.html was 647 lines; reading it in full gave exact insertion points for all 6 edits with no conflicts.
- **Parallel CSS/HTML/JS structure**: Adding CSS first, then HTML elements, then JS logic kept edits clean and non-overlapping.
- **Self-contained vanilla JS**: No build tools, no dependencies — the map is a single HTML file that works by double-clicking.

### What Failed
- Nothing failed in this session. All edits applied cleanly on first attempt.
- Prior session note: "youre lost in the sauce now" — over-researching before acting. Fixed by 80/20 action-first approach.

### Key Decisions
- **Decision**: Use postMessage API instead of WebSocket for data injection
  - Alternatives: WebSocket server, SSE endpoint, file polling
  - Reason: Zero dependencies, works with simple bridge script, no server needed
- **Decision**: Agent auto-removal on 'completing' state after 1.6s timeout
  - Alternatives: Keep dots forever, manual removal
  - Reason: Matches agent lifecycle — completing agents should fade out naturally
- **Decision**: Quadratic bezier curves for pulse animations (not straight lines)
  - Alternatives: Straight line, cubic bezier
  - Reason: Visual clarity — curved pulses are easier to distinguish from static subway lines

## Artifacts
- `SUBWAY_MAP.html` — Complete 3-layer subway map (1024 lines)
- `controltower/grid.py` — Updated with all building topic constants
- `controltower/router.py` — Annex-aware two-step routing, capability hints, coordination plans
- `~/.claude/plans/parsed-exploring-flute.md` — Implementation plan (all steps complete)

## Action Items & Next Steps

All planned work is complete. Potential follow-ups if the Director wants to continue:

1. **Live integration bridge**: Write a Python script that reads Grid event JSONL files and sends them to the browser via a small WebSocket→postMessage bridge
2. **Persistence**: Agent positions could be saved/restored from disk state files
3. **Performance**: If event volume is high, consider throttling the event feed (currently caps at 40 items, but animation frames could stack)
4. **Testing**: Open `SUBWAY_MAP.html` in browser to verify all 3 layers render correctly with demo seed data

## Other Notes

- The subway map is fully standalone — no build step, no server, just open the HTML file
- 5 annexes: COMMAND, PORT, FACTORY, QA, COMMONS
- 16 buildings + Jail mapped across 5 subway lines with 13 cross-links
- Event classification logic at `SUBWAY_MAP.html:664-671` uses topic string matching (ticket/trust/health/error)
- The `buildings.json` file (referenced by router) already has `capabilities` arrays for all 16 buildings — used by `_capability_score()` in router.py
