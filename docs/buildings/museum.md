# 🏛️ Museum Building

## Overview

| Attribute | Value |
|-----------|-------|
| **Purpose** | Documentation, architecture maps, visualizations, knowledge artifacts |
| **Metaphor** | A museum preserving blueprints, maps, and architectural records |
| **Status** | Active |
| **Annex** | Commons Annex (Shared Services) |

The Museum is the central repository for architecture diagrams, maps, and visual documentation across Paradise City. Every building has a **Cartographer** who creates maps that get archived here.

---

## Purpose & Responsibilities

### Core Functions

1. **Map Preservation**
   - Receive maps from building Cartographers
   - Catalog and index all visual assets
   - Maintain versioning and history

2. **City-Wide Navigation**
   - Generate master city maps
   - Answer "where is X?" queries
   - Provide building-to-building pathfinding

3. **Architecture Documentation**
   - Store C4 model diagrams (Context, Container, Component, Code)
   - Maintain architecture decision records (ADRs)
   - Track system evolution over time

4. **Visualization Generation**
   - ASCII art diagrams
   - Mermaid flowcharts
   - Dependency graphs

---

## API / Interface

### Python API

```python
from museum.curator import Curator
from museum.guide import Guide, GuideQuery
from museum.archivist import Archivist

# Curator - receive and catalog maps
curator = Curator()
curator.receive_artifact(
    from_building="factory",
    artifact_type="map",
    content=map_content,
    metadata={"version": "1.0", "format": "ascii"},
)

# Guide - city navigation
guide = Guide()
city_map = guide.generate_city_map(format="mermaid")
location = guide.locate("orchestrator.py")
path = guide.find_path(from_building="factory", to_building="repairshop")

# Archivist - storage and versioning
archivist = Archivist()
archivist.store(
    building="factory",
    artifact=map_content,
    version="1.2.0",
)
history = archivist.get_history(building="factory")
```

### CLI Interface

```bash
# Curator
python museum/curator.py receive --from factory --type map
python museum/curator.py catalog --list
python museum/curator.py search "ticket flow"

# Guide
python museum/guide.py city-map
python museum/guide.py city-map --format mermaid
python museum/guide.py locate "orchestrator.py"
python museum/guide.py path --from factory --to repairshop

# Archivist
python museum/archivist.py store --file factory-map.txt --building factory
python museum/archivist.py history --building factory
python museum/archivist.py retrieve --building factory --version latest

# Notion sync (optional)
python museum/notion_sync.py push --all
python museum/notion_sync.py push --building factory
```

### Cartographer Base Class

```python
from museum.cartographer_base import Cartographer, BuildingStructure

class FactoryCartographer(Cartographer):
    def scan(self) -> BuildingStructure:
        """Analyze building's current structure"""
        return BuildingStructure(
            modules=["orchestrator", "daemon", "lifecycle"],
            workflows=["ticket_lifecycle", "escalation"],
            dependencies={"controltower": ["directives"]},
        )
    
    def map(self) -> str:
        """Generate ASCII map of building"""
        return """
        ┌─────────────────── Factory ───────────────────┐
        │  ┌─────────┐  ┌─────────┐  ┌─────────┐       │
        │  │ Builder │  │Research │  │Verifier │       │
        │  │ Station │  │ Station │  │ Station │       │
        │  └────┬────┘  └────┬────┘  └────┬────┘       │
        │       └────────────┼────────────┘             │
        │                    ▼                          │
        │              ┌──────────┐                     │
        │              │ The Pass │                     │
        │              └──────────┘                     │
        └───────────────────────────────────────────────┘
        """
    
    def send_to_museum(self):
        """Send map to Museum via Postal"""
        map_content = self.map()
        # Send via postal
```

---

## Integration Points

### Receives From

| Building | Data | Purpose |
|----------|------|---------|
| **All Buildings** | Maps via Cartographers | Visual documentation |
| **Factory** | Ticket flow diagrams | Process visualization |
| **Control Tower** | Decision trees | Architecture records |
| **Postal** | Artifact messages | Map delivery |

### Sends To

| Building | Data | Purpose |
|----------|------|---------|
| **All Buildings** | Map templates | Consistent documentation |
| **Control Tower** | City maps | Planning and coordination |
| **Notion** (optional) | Synced docs | Human-friendly viewing |

### Data Flow

```
Building              Museum
┌─────────────┐       ┌─────────────┐
│ Cartographer│──────►│   Curator   │
│   .py       │ map   │    .py      │
└─────────────┘       └──────┬──────┘
                             │
                             ▼
                       ┌─────────────┐
                       │  Archivist  │
                       │   archives/ │
                       │   - maps/   │
                       │  - diagrams/│
                       └─────────────┘
```

---

## Example Usage

### Creating a Cartographer

```python
# museum/cartographers/factory_cartographer.py
from museum.cartographer_base import Cartographer, BuildingStructure

class FactoryCartographer(Cartographer):
    BUILDING_NAME = "factory"
    
    def scan(self) -> BuildingStructure:
        """Scan Factory structure"""
        return BuildingStructure(
            name="factory",
            modules=[
                "orchestrator.py - Ticket management",
                "daemon.py - Background processing",
                "lifecycle.py - Agent lifecycle",
                "escalation.py - Failure handling",
            ],
            stations=["builder", "researcher", "verifier", "integrator"],
            workflows=[
                "PENDING → ROUTED → ACTIVE → COMPLETE",
            ],
        )
    
    def map(self) -> str:
        """Generate building map"""
        structure = self.scan()
        lines = [f"┌─────────────────── {structure.name.upper()} ───────────────────┐"]
        lines.append("│                                               │")
        
        # Add stations
        for station in structure.stations:
            lines.append(f"│  ┌────────────── {station.upper():12} ──────────────┐  │")
        
        lines.append("│                                               │")
        lines.append("└───────────────────────────────────────────────┘")
        return "\n".join(lines)

# Register and send
cartographer = FactoryCartographer()
cartographer.send_to_museum()
```

### Using the Guide

```python
from museum.guide import Guide

guide = Guide()

# Generate city map
print(guide.city_map())

# Output:
#                     ┌───────────────┐
#                     │ Control Tower │
#                     └───────┬───────┘
#                           │
#         ┌─────────────────┼─────────────────┐
#         │                 │                 │
#         ▼                 ▼                 ▼
#   ┌──────────┐     ┌──────────┐     ┌──────────┐
#   │ Factory  │◄───►│  Postal  │◄───►│   R&D    │
#   └────┬─────┘     └──────────┘     └────┬─────┘
#        │                                  │
#        ▼                                  ▼
#   ┌──────────┐     ┌──────────┐     ┌──────────┐
#   │TestTrack │◄───►│RepairShop│     │ Library  │
#   └──────────┘     └──────────┘     └──────────┘

# Find component location
location = guide.locate("orchestrator.py")
print(f"Found in: {location.building}, module: {location.module}")

# Find path between buildings
path = guide.find_path("factory", "repairshop")
print(f"Path: {' -> '.join(path)}")
# Output: Path: factory -> testtrack -> repairshop
```

### Mermaid Diagram Generation

```python
from museum.guide import Guide

guide = Guide()

# Generate Mermaid flowchart
mermaid = guide.city_map(format="mermaid")
print(mermaid)

# Output:
# ```mermaid
# graph TD
#     CT[Control Tower]
#     F[Factory]
#     TT[Test Track]
#     RS[Repair Shop]
#     P[Postal]
#     
#     CT --> F
#     CT --> P
#     F --> TT
#     TT --> RS
#     RS --> F
# ```
```

---

## Configuration

### Directory Structure

```
museum/
├── PROTOCOL.md          # Building protocol
├── curator.py           # Receives and catalogs maps
├── archivist.py         # Storage and versioning
├── guide.py             # City-wide navigation
├── cartographer_base.py # Base class for cartographers
├── cartographers/       # Building-specific cartographers
│   ├── factory_cartographer.py
│   ├── postal_cartographer.py
│   ├── testtrack_cartographer.py
│   └── ...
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

### Map Types

| Type | Description | Use Case |
|------|-------------|----------|
| **Building Map** | Internal structure of one building | Understanding components |
| **City Map** | All buildings and connections | System overview |
| **Flow Diagram** | Ticket/work flow through buildings | Process understanding |
| **Dependency Map** | Module/file dependencies | Refactoring planning |
| **ADR** | Architecture Decision Record | Design rationale |

---

## Map Freshness

| Age | Status | Action |
|-----|--------|--------|
| < 24h | Fresh | Serve from cache |
| 1-7 days | Stale warning | Regenerate if requested |
| > 7 days | Regenerate required | Auto-regenerate |

```python
# Check map freshness
freshness = guide.check_freshness(building="factory")
if freshness.days_old > 7:
    guide.regenerate_map("factory")
```

---

## Anti-Patterns

| Anti-Pattern | Why Bad | Fix |
|--------------|---------|-----|
| **Stale Maps** | Mislead developers | Auto-regenerate on change |
| **Over-Documentation** | Maintenance burden | Document decisions, not details |
| **Orphan Diagrams** | No context | Link to source, explain why |
| **Hand-Drawn Maps** | Don't update with code | Generate from Cartographers |
| **Deep Nesting** | Hard to read | Max 3 levels in diagrams |

---

## C4 Model

The Museum supports the C4 Model for architecture documentation:

```
C1: System Context
   ├─ How the system fits in the world
   └─ External dependencies

C2: Container (Buildings)
   ├─ Major deployable units
   └─ Inter-building communication

C3: Component (Modules)
   ├─ Internal structure of buildings
   └─ Module dependencies

C4: Code
   ├─ Implementation details
   └─ Class/function diagrams
```

---

## Decision Trees

### Map Type Selection
```
Documentation Request
       │
       ├─ "How does X work internally?" → Building Map (C3)
       │
       ├─ "How do buildings connect?" → City Map (C2)
       │
       ├─ "What happens when...?" → Flow Diagram
       │
       ├─ "What depends on what?" → Dependency Map
       │
       └─ "Why did we choose X?" → Architecture Decision Record
```

---

## Related Documentation

- [Factory](./factory.md) - Creates maps via Cartographer
- [Control Tower](./controltower.md) - Uses city maps for planning
- [Library](./library.md) - Researches documentation topics
- [All Buildings](./README.md) - Each has a Cartographer
