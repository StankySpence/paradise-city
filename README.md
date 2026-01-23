<p align="center">
  <img src="https://img.shields.io/badge/buildings-12-blue?style=for-the-badge" alt="12 Buildings"/>
  <img src="https://img.shields.io/badge/lines-20k+-green?style=for-the-badge" alt="20k+ Lines"/>
  <img src="https://img.shields.io/badge/python-3.10+-yellow?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+"/>
  <img src="https://img.shields.io/badge/rust-locksmith-orange?style=for-the-badge&logo=rust&logoColor=white" alt="Rust"/>
  <img src="https://img.shields.io/badge/self--improving-yes-purple?style=for-the-badge" alt="Self-Improving"/>
</p>

<h1 align="center">
  🏙️ Paradise City
</h1>

<p align="center">
  <strong>Multi-agent collaborative infrastructure for autonomous AI development</strong>
</p>

<p align="center">
  <em>A city where AI agents live and work together</em>
</p>

---

## 🚀 Quick Start

```bash
# Install full city
pip install paradise-city[full]

# Or install individual buildings
pip install paradise-city[kitchen]
pip install paradise-city[cityhall]
```

---

## 🏛️ The City

```
                              ┌─────────────────────────────────────────────────────────────┐
                              │                    🏙️  PARADISE CITY                        │
                              └─────────────────────────────────────────────────────────────┘

    ┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
    │   🍳 KITCHEN  │────▶│  🧪 TEST     │────▶│  🔧 REPAIR   │────▶│  ✅ COMPLETE │
    │              │     │    TRACK     │     │    SHOP      │     │              │
    │ Orchestrate  │     │ Validate     │     │ Debug & Fix  │     │ Ship It!     │
    └──────────────┘     └──────────────┘     └──────────────┘     └──────────────┘
           │                                                              │
           │                    ┌──────────────┐                         │
           │                    │  📮 POSTAL   │                         │
           └───────────────────▶│              │◀────────────────────────┘
                                │ Route msgs   │
                                └──────────────┘
                                       │
        ┌──────────────────────────────┼──────────────────────────────┐
        │                              │                              │
        ▼                              ▼                              ▼
┌──────────────┐              ┌──────────────┐              ┌──────────────┐
│  🏛️ CITY HALL │              │  🎓 ACADEMY  │              │  ⚓ PORT     │
│              │              │              │              │              │
│ Directives   │              │ 80 Reasoning │              │ Multi-Model  │
│ Decisions    │              │ Modes        │              │ Routing      │
│ Swarms       │              │ Agent Build  │              │ Ollama/Cloud │
└──────────────┘              └──────────────┘              └──────────────┘

        ┌──────────────────────────────┼──────────────────────────────┐
        │                              │                              │
        ▼                              ▼                              ▼
┌──────────────┐              ┌──────────────┐              ┌──────────────┐
│  📚 LIBRARY  │              │  🔬 LAB      │              │  🏛️ MUSEUM   │
│              │              │              │              │              │
│ Research     │              │ Experiments  │              │ Docs & Maps  │
│ Workflows    │              │ Discovery    │              │ Artifacts    │
└──────────────┘              └──────────────┘              └──────────────┘

                              ┌──────────────┐              ┌──────────────┐
                              │  🏗️ INFRA    │              │  🔐 LOCKSMITH│
                              │              │              │              │
                              │ Dispatch     │              │ Credentials  │
                              │ Briefings    │              │ Vault (Rust) │
                              └──────────────┘              └──────────────┘
```

---

## 🏢 Buildings

| Building | Icon | Purpose | Key Features |
|----------|------|---------|--------------|
| **Kitchen** | 🍳 | Task orchestration | Tickets, passes, heat management, trust ladder |
| **Postal** | 📮 | Message routing | Cross-building handoffs, status tracking |
| **Test Track** | 🧪 | Test execution | Queue, run, analyze, report |
| **Repair Shop** | 🔧 | Debug workflows | Diagnostic modes, fix generation |
| **Academy** | 🎓 | Agent assembly | 80 reasoning modes, skill tree |
| **City Hall** | 🏛️ | Strategic control | Directives, decisions, swarm coordination |
| **Port** | ⚓ | Model routing | Ollama (free) → Gemini → Claude |
| **Library** | 📚 | Research | Question → Research → Notes → Synthesis |
| **Lab** | 🔬 | Experiments | Sketch → Experiment → Iterate → Artifact |
| **Museum** | 🏛️ | Documentation | Maps, guides, artifact preservation |
| **Infrastructure** | 🏗️ | City services | Dispatch board, agent briefings |
| **Locksmith** | 🔐 | Credentials | Encrypted vault, macOS Keychain (Rust) |

---

## 🔄 Self-Improvement Loop

Paradise City can autonomously improve itself:

```
  ┌─────────────┐         ┌─────────────┐         ┌─────────────┐         ┌─────────────┐
  │             │         │             │         │             │         │             │
  │  CITY HALL  │────────▶│   KITCHEN   │────────▶│  TEST TRACK │────────▶│   COMPLETE  │
  │             │         │             │         │             │         │             │
  │  Issue      │         │  Implement  │         │  Validate   │         │  Record     │
  │  Directive  │         │  Changes    │         │  Tests Pass │         │  Decision   │
  │             │         │             │         │             │         │             │
  └─────────────┘         └─────────────┘         └─────────────┘         └─────────────┘
                                                         │
                                                         ▼ (if fails)
                                                  ┌─────────────┐
                                                  │ REPAIR SHOP │
                                                  │  Fix & Loop │
                                                  └─────────────┘
```

```bash
# Issue a self-improvement directive
python cityhall/directives.py issue "add verbose mode to dispatch"

# Watch the city work
python infrastructure/dispatch.py status --verbose
```

---

## ⚓ Model Routing (Port)

Smart routing to minimize cost while maximizing capability:

```
                    ┌─────────────────────────────────────────┐
                    │              ⚓ PORT ROUTER              │
                    └─────────────────────────────────────────┘
                                        │
                    ┌───────────────────┼───────────────────┐
                    │                   │                   │
                    ▼                   ▼                   ▼
            ┌───────────┐       ┌───────────┐       ┌───────────┐
            │  OLLAMA   │       │  GEMINI   │       │  CLAUDE   │
            │   🦙      │       │   ✨      │       │   🧠      │
            │           │       │           │       │           │
            │  FREE     │       │  $0.0001  │       │  $0.003   │
            │  LOCAL    │       │  FAST     │       │  BEST     │
            │  PRIVATE  │       │  PARALLEL │       │  REASONING│
            └───────────┘       └───────────┘       └───────────┘
                 ▲                                        ▲
                 │                                        │
           ┌─────┴─────┐                           ┌─────┴─────┐
           │ Simple    │                           │ Complex   │
           │ Tasks     │                           │ Tasks     │
           └───────────┘                           └───────────┘

    Sensitivity: PUBLIC ────────▶ INTERNAL ────────▶ CONFIDENTIAL
                 (any)            (prefer local)      (local only)
```

---

## 🎓 Academy Skill Tree

Reasoning modes unlock progressively:

```
    TIER 1 (Basic)      TIER 2 (Intermediate)     TIER 3 (Advanced)      TIER 4 (Expert)
    ──────────────      ────────────────────      ─────────────────      ───────────────

    DIAGNOSTIC:
    ┌────────┐          ┌────────┐                ┌────────┐             ┌────────┐
    │ Mode 13│─────────▶│ Mode 37│───────────────▶│ Mode 41│────────────▶│ Mode 79│
    └────────┘          └────────┘                └────────┘             └────────┘

    CRITICAL:
    ┌────────┐          ┌────────┐                ┌────────┐
    │ Mode 35│─────────▶│ Mode 49│───────────────▶│ Mode 80│────────────▶ (unlocks combo)
    └────────┘          └────────┘                └────────┘

    GENERATIVE:
    ┌────────┐          ┌────────┐                ┌────────┐             ┌────────┐
    │ Mode 14│─────────▶│ Mode 15│───────────────▶│ Mode 17│────────────▶│ Mode 9 │
    └────────┘          └────────┘                └────────┘             └────────┘
```

---

## 💻 Usage

### Individual Buildings

```python
# Use Kitchen for task orchestration
from paradise_city.kitchen import Kitchen, Ticket

kitchen = Kitchen()
ticket = kitchen.create_ticket("implement feature X")
kitchen.route(ticket)
```

```python
# Use Lab for improvement discovery
from paradise_city.lab import Lab

lab = Lab()
improvements = lab.discover(project="my-project")
# Found: 42 TODOs, 3 security issues, 12 missing tests
```

```python
# Use Port for smart model routing
from paradise_city.port import ModelRouter

router = ModelRouter(prefer_local=True)
provider, model = router.route(
    task="analyze complex code",
    sensitivity="internal"
)
# Returns: (OLLAMA, "nemotron-3-nano") - free & private!
```

### CLI Commands

```bash
# City-wide dispatch board
paradise dispatch status
paradise dispatch status --verbose

# Project management
paradise projects list
paradise projects scan
paradise projects work

# Lab discovery
paradise lab discover
paradise lab discover --project poolz
paradise lab summary

# Kitchen daemon
paradise kitchen --test-mode
```

---

## 📁 Project Structure

```
paradise-city/
├── 🍳 kitchen/           # Task orchestration
│   ├── orchestrator.py   # Ticket lifecycle
│   ├── daemon.py         # Continuous processing
│   ├── passes.py         # Cross-station handoffs
│   ├── heat.py           # Model heat management
│   └── trust.py          # Trust ladder (L0-L3)
│
├── 📮 postal/            # Message routing
├── 🏗️ infrastructure/    # Dispatch & briefings
├── 🧪 testtrack/         # Test execution
├── 🔧 repairshop/        # Debug workflows
├── 🎓 academy/           # Reasoning modes
├── 🏛️ cityhall/          # Strategic control
├── ⚓ port/              # Multi-model routing
├── 📚 library/           # Research workflows
├── 🔬 lab/               # Experiments
├── 🏛️ museum/            # Documentation
└── 🔐 locksmith/         # Credentials (Rust)
```

---

## 🔧 Building Your Own City

Each building is **independently installable**:

```bash
# Install only what you need
pip install paradise-city[kitchen]      # Just orchestration
pip install paradise-city[lab]          # Just experiments
pip install paradise-city[port]         # Just model routing
pip install paradise-city[full]         # Everything
```

### Create a Custom Building

```python
# my_building/__init__.py
"""
My Custom Building - Does something cool
"""
from .core import MyBuilding

__version__ = "0.1.0"
__all__ = ["MyBuilding"]
```

Follow the pattern:
```
my_building/
├── __init__.py      # Public API
├── PROTOCOL.md      # Building specification
├── core.py          # Main implementation
└── config/          # Building configuration
```

---

## 📊 Stats

```
┌────────────────────────────────────────────────────────────┐
│                    📊 PARADISE CITY STATS                  │
├────────────────────────────────────────────────────────────┤
│  Buildings:        12                                      │
│  Lines of Code:    ~20,000 (Python) + Rust                │
│  Reasoning Modes:  80                                      │
│  Swarm Profiles:   6 (AUDIT, IDEATION, DECISION, etc.)   │
│  Model Providers:  3 (Ollama, Gemini, Claude)             │
│  Status:           100% Implemented                        │
│  Self-Improving:   Yes ✓                                  │
└────────────────────────────────────────────────────────────┘
```

---

## 📜 License

MIT

---

<p align="center">
  <strong>🏙️ Welcome to Paradise City 🏙️</strong>
  <br/>
  <em>Where the grass is green and the agents are pretty</em>
</p>
