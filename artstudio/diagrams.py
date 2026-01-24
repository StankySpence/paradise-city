"""
Art Studio — Predefined beautiful diagrams.

Mermaid and ASCII generators for Paradise City architecture, flows, and routing.
"""

from typing import Literal

# ---------------------------------------------------------------------------
# City map — all 12 buildings and connections
# ---------------------------------------------------------------------------


def city_map_mermaid() -> str:
    """Mermaid flowchart: Paradise City buildings and flow."""
    return """flowchart TB
    subgraph STRATEGIC["🗼 Strategic"]
        CT["Control Tower<br/>Directives · Plan · Route"]
        AC["🎓 Academy<br/>80 Modes · Assembly"]
        INF["🏗️ Infrastructure<br/>Dispatch · Briefing · Learning"]
    end

    subgraph EXEC["🍳 Execution"]
        K["Kitchen<br/>Orchestrate · Execute"]
        TT["🧪 Test Track<br/>Validate"]
        RS["🔧 Repair Shop<br/>Diagnose · Fix"]
    end

    subgraph COMMS["📮 Comms & Knowledge"]
        PO["Postal<br/>Route · Track"]
        PT["⚓ Port<br/>Ollama · Gemini · Claude"]
        LIB["📚 Library<br/>Research · Synthesis"]
        LAB["🔬 Lab<br/>Discover · Experiment"]
        MU["🏛️ Museum<br/>Maps · Artifacts"]
    end

    subgraph CREDS["🔐 Credentials"]
        LS["Locksmith<br/>Vault · Rust"]
    end

    CT -->|"directive · plan"| K
    K -->|"execute"| TT
    TT -->|"pass"| DONE["✅ Complete"]
    TT -->|"fail"| RS
    RS -->|"fix"| TT

    K <-.->|"handoffs"| PO
    TT <-.-> PO
    RS <-.-> PO
    CT <-.-> PO
    AC -->|"mode · model"| PT
    LIB -->|"synthesis"| PT
    MU <-.->|"maps"| PO

    INF -.->|"briefing"| K
    INF -.->|"status"| CT
    LS -.->|"credentials"| PT

    classDef strategic fill:#e3f2fd,stroke:#1565c0
    classDef execution fill:#fff3e0,stroke:#ef6c00
    classDef comms fill:#e8f5e9,stroke:#2e7d32
    classDef creds fill:#fce4ec,stroke:#c2185b
    class CT,AC,INF strategic
    class K,TT,RS execution
    class PO,PT,LIB,LAB,MU comms
    class LS creds
"""


def city_map_ascii() -> str:
    """Enhanced ASCII: Paradise City building layout."""
    return r"""
                    ┌─────────────────────────────────────────┐
                    │            🏙️ PARADISE CITY             │
                    └─────────────────────────────────────────┘

    ┌──────────────────┐     ┌──────────────────┐     ┌──────────────────┐
    │  🗼 Control Tower │     │   🎓 Academy     │     │ 🏗️ Infrastructure│
    │  Direct · Plan   │     │  80 Modes        │     │ Dispatch·Learning│
    └────────┬─────────┘     └────────┬─────────┘     └────────┬─────────┘
             │                        │                        │
             └────────────────────────┼────────────────────────┘
                                      │
             ┌────────────────────────┼────────────────────────┐
             │                        ▼                        │
    ┌────────┴────────┐     ┌─────────────────┐     ┌─────────┴────────┐
    │  🍳 Kitchen     │────▶│  🧪 Test Track  │────▶│  ✅ Complete     │
    │  Execute        │     │  Validate       │     │                  │
    └────────┬────────┘     └────────┬────────┘     └──────────────────┘
             │                       │ fail
             │                       ▼
             │              ┌─────────────────┐
             └─────────────▶│  🔧 Repair Shop │
                            │  Fix · Retest   │
                            └─────────────────┘

    ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
    │  📮 Postal   │   │  ⚓ Port      │   │  📚 Library  │
    │  Route·Track │   │  Multi-Model │   │  Research    │
    └──────────────┘   └──────────────┘   └──────────────┘
    ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
    │  🔬 Lab      │   │  🏛️ Museum   │   │  🔐 Locksmith│
    │  Discover    │   │  Maps·Guide  │   │  Vault       │
    └──────────────┘   └──────────────┘   └──────────────┘
"""


# ---------------------------------------------------------------------------
# Self-improvement flow
# ---------------------------------------------------------------------------


def self_improvement_mermaid() -> str:
    """Mermaid flowchart: directive → execute → verify → complete (or fix)."""
    return """flowchart LR
    subgraph FLOW["Self-Improvement Flow"]
        A["📋 Issue<br/>Directive"] --> B["📐 Plan &<br/>Route"]
        B --> C["🍳 Kitchen<br/>Execute"]
        C --> D["🧪 Test Track<br/>Verify"]
        D -->|"pass"| E["✅ Complete"]
        D -->|"fail"| F["🔧 Repair Shop<br/>Fix"]
        F --> D
    end

    style A fill:#e3f2fd
    style B fill:#e3f2fd
    style C fill:#fff3e0
    style D fill:#e8f5e9
    style E fill:#c8e6c9
    style F fill:#ffecb3
"""


def self_improvement_ascii() -> str:
    """ASCII: self-improvement flow."""
    return r"""
    Control Tower              Kitchen                Test Track            Complete
    ┌─────────────┐           ┌─────────────┐        ┌─────────────┐       ┌─────────┐
    │ directive   │── plan ──▶│ execute     │── run ─▶│ verify      │─ pass ▶│  ✅     │
    │ plan · route│           │             │        │             │       └─────────┘
    └─────────────┘           └─────────────┘        └──────┬──────┘
                                                            │ fail
                                                            ▼
                                                     ┌─────────────┐
                                                     │ Repair Shop │
                                                     │ fix · retest│
                                                     └──────┬──────┘
                                                            │
                                                            └──────────────▶ Test Track
"""


# ---------------------------------------------------------------------------
# Port (model routing)
# ---------------------------------------------------------------------------


def port_routing_mermaid() -> str:
    """Mermaid: Port router and providers."""
    return """flowchart TB
    subgraph ROUTER["⚓ Port Router"]
        R["Route by task · sensitivity · cost"]
    end

    subgraph LOCAL["🦙 Local"]
        O["Ollama<br/>FREE · Private"]
    end

    subgraph CLOUD["☁️ Cloud"]
        G["Gemini<br/>Fast · Parallel"]
        C["Claude<br/>Reasoning"]
    end

    R -->|"INTERNAL prefer"| O
    R -->|"PUBLIC · cost"| G
    R -->|"complex"| C
    R -->|"CONFIDENTIAL"| O

    S["Sensitivity: PUBLIC → INTERNAL → CONFIDENTIAL → RESTRICTED"] -.-> R
"""


# ---------------------------------------------------------------------------
# Building connections (integration matrix)
# ---------------------------------------------------------------------------


def building_connections_mermaid() -> str:
    """Mermaid: key building-to-building handoffs."""
    return """flowchart LR
    CT["Control Tower"] --> K["Kitchen"]
    LIB["Library"] --> K
    LAB["Lab"] --> K
    K --> TT["Test Track"]
    K --> RS["Repair Shop"]
    TT -->|"pass"| K2["Kitchen"]
    RS --> TT

    PO["📮 Postal"] -.->|"handoffs"| K
    PO -.-> TT
    PO -.-> RS
"""


Format = Literal["mermaid", "ascii"]
