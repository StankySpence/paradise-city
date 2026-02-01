# Museum Protocol

**Building:** Museum
**Purpose:** Central repository for architecture diagrams, maps, and visual documentation across Paradise City.
**Status:** Active
**Last Updated:** 2026-01-23
**Completion:** 100%

**Metaphor:** The Museum preserves and displays the city's blueprints, maps, and architectural records. Every building has a Cartographer who creates maps that get archived here.

---

## Core Concepts

### Maps vs Diagrams vs Architecture

| Type | What | Created By | Stored In |
|------|------|------------|-----------|
| **Map** | Visual representation of a building/project structure | Cartographer | `maps/` |
| **Diagram** | Flowcharts, sequences, data flows | Cartographer | `diagrams/` |
| **Architecture** | High-level system design, decisions | Control Tower + Museum | `architecture/` |

### The Cartographer Pattern

Every building has a `cartographer.py` that:
1. Scans its own structure (files, modules, workflows)
2. Generates ASCII maps using art-museum library
3. Sends maps to the Museum via Postal

```
Building              Museum
┌─────────────┐       ┌─────────────┐
│ cartographer│──────►│ curator     │
│   .py       │ map   │   .py       │
└─────────────┘       └─────────────┘
                            │
                            ▼
                      ┌─────────────┐
                      │ archives/   │
                      │  - maps/    │
                      │  - diagrams/│
                      │  - arch/    │
                      └─────────────┘
```

---

## Museum Staff

### Curator (`curator.py`)
- Receives maps from building Cartographers
- Catalogs and indexes all visual assets
- Maintains the master city map
- Syncs to Notion (optional)

### Archivist (`archivist.py`)
- Stores maps with versioning
- Tracks map history (what changed when)
- Provides map retrieval API

### Guide (`guide.py`)
- Generates city-wide views
- Creates navigation aids
- Answers "where is X?" queries

---

## Map Types

### 1. Building Map
Shows internal structure of a single building.

```
┌─────────────────── Factory ───────────────────┐
│                                               │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐       │
│  │ Grill   │  │ Saucier │  │ Pastry  │       │
│  │ Station │  │ Station │  │ Station │       │
│  └────┬────┘  └────┬────┘  └────┬────┘       │
│       │            │            │             │
│       └────────────┼────────────┘             │
│                    ▼                          │
│              ┌──────────┐                     │
│              │ The Pass │                     │
│              └──────────┘                     │
│                                               │
└───────────────────────────────────────────────┘
```

### 2. City Map
Shows all buildings and their connections.

```
                    ┌───────────────┐
                    │ Control Tower │
                    └───────┬───────┘
                          │
        ┌─────────────────┼─────────────────┐
        │                 │                 │
        ▼                 ▼                 ▼
  ┌──────────┐     ┌──────────┐     ┌──────────┐
  │ Factory  │◄───►│  Postal  │◄───►│ Academy  │
  └────┬─────┘     └──────────┘     └──────────┘
       │
       ▼
  ┌──────────┐     ┌──────────┐
  │TestTrack │◄───►│RepairShop│
  └──────────┘     └──────────┘
```

### 3. Flow Diagram
Shows ticket/work flow through buildings.

```
Ticket TKT-001 Flow:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  Factory          Test Track       Repair Shop
  ┌──────┐         ┌──────┐         ┌──────┐
  │ IMPL │────────►│ TEST │────────►│ FIX  │
  └──────┘         └──────┘         └──────┘
     │                │                 │
     │                ▼                 │
     │            ┌──────┐              │
     │            │ PASS │◄─────────────┘
     │            └──────┘
     │                │
     ▼                ▼
  ┌────────────────────────────────────────┐
  │              COMPLETE                   │
  └────────────────────────────────────────┘
```

### 4. Dependency Map
Shows module/file dependencies.

```
orchestrator.py
├── planning_loop.py
│   └── patterns.py
├── heartbeat.py
├── passes.py
│   └── escalation.py
└── dashboard.py
    └── art-museum (external)
```

---

## Directory Structure

```
museum/
├── PROTOCOL.md          # This file
├── curator.py           # Receives and catalogs maps
├── archivist.py         # Storage and versioning
├── guide.py             # City-wide navigation
├── renderer.py          # Uses art-museum library
├── notion_sync.py       # Optional Notion integration
├── archives/
│   ├── maps/            # Building maps
│   │   ├── factory/
│   │   ├── postal/
│   │   └── ...
│   ├── diagrams/        # Flow diagrams
│   └── architecture/    # System design docs
└── templates/
    ├── building.txt     # Building map template
    ├── city.txt         # City map template
    └── flow.txt         # Flow diagram template
```

---

## Cartographer Interface

Every building's `cartographer.py` must implement:

```python
class Cartographer:
    def scan(self) -> BuildingStructure:
        """Analyze building's current state"""

    def map(self) -> str:
        """Generate ASCII map of building"""

    def diagram(self, flow_type: str) -> str:
        """Generate specific diagram type"""

    def send_to_museum(self, artifact: str, type: str):
        """Send via Postal to Museum"""
```

---

## Notion Sync (Optional)

Museum can sync to Notion for human-friendly viewing:

| Museum Archive | Notion Location |
|----------------|-----------------|
| `maps/factory` | Paradise City / Factory / Architecture |
| `diagrams/flow-*` | Paradise City / Flows |
| `architecture/` | Paradise City / Architecture |

Sync is one-way: Museum → Notion (Museum is source of truth).

---

## Integration Points

| Building | Sends To Museum | Receives From Museum |
|----------|-----------------|----------------------|
| Factory | Station maps, ticket flows | - |
| Postal | Route maps | - |
| Test Track | Test coverage maps | - |
| Academy | Skill tree diagrams | - |
| Control Tower | Decision trees | City map for planning |
| Infrastructure | Dispatch board | - |
| All Buildings | Via Cartographer | Map templates |

---

## Commands

```bash
# Curator
python curator.py receive --from factory --type map
python curator.py catalog --list
python curator.py search "ticket flow"

# Archivist
python archivist.py store --file factory-map.txt --version
python archivist.py history --building factory
python archivist.py retrieve --building factory --version latest

# Guide
python guide.py city-map
python guide.py locate "orchestrator.py"
python guide.py path --from factory --to repairshop

# Notion sync
python notion_sync.py push --all
python notion_sync.py push --building factory
```

---

## Sprint Plan

### Sprint M.1: Core Curator
| Task | File | Change |
|------|------|--------|
| M.1.1 | `curator.py` | Create Curator with receive/catalog/search |
| M.1.2 | `archivist.py` | Create Archivist with store/retrieve/history |
| M.1.3 | `renderer.py` | Integrate art-museum library |
| M.1.4 | `archives/` | Create directory structure |

### Sprint M.2: Cartographer Pattern
| Task | File | Change |
|------|------|--------|
| M.2.1 | `cartographer_base.py` | Base class for building cartographers |
| M.2.2 | `factory/cartographer.py` | First implementation (Factory) |
| M.2.3 | `postal/routes.py` | Add Museum routes |
| M.2.4 | `templates/` | Map templates |

### Sprint M.3: City Guide
| Task | File | Change |
|------|------|--------|
| M.3.1 | `guide.py` | Create Guide with city-map/locate/path |
| M.3.2 | `guide.py` | Generate master city map |
| M.3.3 | `notion_sync.py` | Optional Notion push |

---

## Dependencies

- **art-museum**: ASCII rendering library (local: `~/DEV/art-museum`)
- **Postal**: For receiving maps from buildings
- **Notion MCP**: For optional sync (uses existing `~/.mcp.json` config)

---

## Capabilities

- **Cartographer system:** Base class and 7 building-specific cartographers (Postal, TestTrack, RepairShop, Library, Lab, Academy, Port)
- **Museum Guide:** City-wide maps, component location, building pathfinding via `guide.py`
- **Curator:** Receives and catalogs map artifacts via `curator.py`
- **Archivist:** Storage and versioning via `archivist.py`
- **Notion sync:** Optional one-way sync to Notion for human viewing

## Integration Points

- **From All Buildings:** Maps and diagrams via Cartographer pattern
- **To All Buildings:** Map templates and city-wide navigation
- **Via Postal:** Receives map artifacts from building cartographers
- **Art Studio:** Uses Art Studio for beautiful Mermaid diagrams (`city-map --format mermaid`)

## Known Issues

- None

---

## Expert Patterns

### C4 Model
Four levels of architecture documentation:
```
C1: System Context (how system fits in the world)
        │
        ▼
C2: Container (major deployable units)
        │
        ▼
C3: Component (internal structure)
        │
        ▼
C4: Code (implementation details)
```

### Living Documentation
Documentation that stays in sync:
1. **Generated from code:** Cartographers scan actual structure
2. **Versioned:** Maps stored with timestamps
3. **Tested:** Stale detection via freshness checks
4. **Linked:** Cross-references between documents

### Information Architecture
```
Architecture Levels:
├── Strategic (why we built it)
│   └── ADRs, decision records
├── Tactical (how it works)
│   └── Building maps, flow diagrams
└── Operational (how to use it)
    └── Runbooks, commands
```

### Documentation as Code
- Maps are generated, not hand-drawn
- Templates enforce consistency
- CI can validate documentation freshness
- Version control tracks changes

---

## Decision Trees

### Map Type Selection
```
Documentation request
    │
    ├─ "How does X work internally?" ──► Building Map (C3)
    │
    ├─ "How do buildings connect?" ────► City Map (C2)
    │
    ├─ "What happens when...?" ────────► Flow Diagram
    │
    ├─ "What depends on what?" ────────► Dependency Map
    │
    └─ "Why did we choose X?" ─────────► Architecture Decision Record
```

### Freshness Check
```
Map requested
    │
    ├─ Last updated < 24h? ────► Serve from cache
    │
    ├─ Building changed? ──────► Regenerate from Cartographer
    │
    ├─ Template changed? ──────► Regenerate all maps
    │
    └─ Force refresh flag? ────► Regenerate regardless
```

---

## Anti-Patterns

| Anti-Pattern | Why It's Bad | Fix |
|--------------|--------------|-----|
| **Stale maps** | Mislead developers | Auto-regenerate on change |
| **Over-documentation** | Maintenance burden | Document decisions, not details |
| **Orphan diagrams** | No context, unclear purpose | Link to source, explain why |
| **Hand-drawn maps** | Don't update with code | Generate from Cartographers |

---

## Observability

### Metrics to Track
- **Map freshness:** Age of most recent update
- **Coverage:** % of buildings with maps
- **Query frequency:** Which maps are accessed most
- **Sync status:** Notion sync health

### Freshness Thresholds
| Age | Status |
|-----|--------|
| < 24h | Fresh |
| 1-7 days | Stale warning |
| > 7 days | Regenerate required |

### Quality Indicators
- All buildings have maps: Coverage = 100%
- Maps regenerated after code changes: Freshness < 24h
- Notion sync successful: Last sync < 1h

---

## Recovery Playbooks

### Cartographer Failure
1. Identify which building's Cartographer failed
2. Check building is importable
3. Run Cartographer manually with verbose output
4. Use last known good map until fixed

### Notion Sync Broken
1. Check Notion API credentials
2. Verify Notion page IDs are valid
3. Test with single building sync
4. Full sync after connection restored

### Map Corruption
1. Identify corrupted map file
2. Check for backup in archives/
3. Regenerate from Cartographer
4. If Cartographer also broken, restore from git

### Template Drift
1. Detect inconsistent maps
2. Update template to match desired format
3. Regenerate all maps from template
4. Verify via visual diff

---

## Future Enhancements

- Enhanced ASCII rendering with art-museum library
- Interactive map viewer
- Map diff visualization
