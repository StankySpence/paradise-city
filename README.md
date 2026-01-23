# Paradise City

Multi-agent collaborative infrastructure for autonomous AI development.

## Quick Start

```bash
# Install full city
pip install paradise-city[full]

# Or install individual buildings
pip install paradise-city[kitchen]
pip install paradise-city[cityhall]
```

## Overview

Paradise City is a modular framework where specialized "buildings" handle different aspects of software development. Each building can be used independently or as part of the full city.

## Buildings

| Building | Purpose | Status | Standalone? |
|----------|---------|--------|-------------|
| **Kitchen** | Task orchestration, ticket lifecycle | Active | Yes |
| **Postal** | Cross-building message routing | Active | Yes |
| **Infrastructure** | Dispatch boards, agent briefings | Active | Yes |
| **Test Track** | Automated test execution | Active | Yes |
| **Repair Shop** | Debugging workflows | Active | Yes |
| **Academy** | Reasoning modes, agent assembly | Active | Yes |
| **City Hall** | Strategic decisions, swarm coordination | Active | Yes |
| **Port** | Multi-model routing (Ollama/Gemini/Claude) | Active | Yes |
| **Library** | Research workflows | Active | Yes |
| **Lab** | Experiments, improvement discovery | Active | Yes |
| **Museum** | Documentation, artifact preservation | Active | Yes |
| **Locksmith** | Credential vault (Rust) | Active | Yes |

## Architecture

```
paradise-city/
├── kitchen/           # Implementation protocols
├── locksmith/         # Secure credential management (Rust)
├── library/           # Research protocols
├── lab/               # Experiment protocols
├── cityhall/          # Oversight & swarm protocols
├── repairshop/        # Debug protocols
├── testtrack/         # Testing protocols
├── academy/           # Agent training & modes
├── port/              # Multi-agent bridges
├── postal/            # Handoff protocols
└── infrastructure/    # Shared services
```

## Multi-Agent Support

Paradise City supports collaboration between:

- **Claude** - Primary implementation agent
- **Gemini (Antigrav)** - Parallel research & validation
- **Kiro** - Spec-driven development
- **Ollama** - Local model routing (cost optimization)

Each external agent has an "embassy" in the Port building for protocol translation.

## Runtime vs Protocol

| Location | Purpose |
|----------|---------|
| `~/DEV/paradise-city/` | Protocol definitions (this repo) |
| `~/.autonomous/paradise-city/` | Runtime data, state, handoffs |

## Kitchen Protocol

The Kitchen is the most mature building, featuring:

- **YesChef** feedback system (DB/DBN/DBYC signals)
- Sprint-based implementation
- Sub-agent review gates
- Trust ladder (L0-L3)

See [kitchen/CORE.md](kitchen/CORE.md) for the full protocol.

## Getting Started

1. Clone this repo to `~/DEV/paradise-city/`
2. Ensure runtime directory exists: `~/.autonomous/paradise-city/`
3. Start with the Kitchen protocol for implementation tasks
4. Use Postal routes for cross-building handoffs

## Locksmith

The craftsman who forges and manages all keys for Paradise City:

- Encrypted vault with macOS Keychain integration
- CLI: `ks get`, `ks set`, `ks list`, `ks health`
- Claude Code integration via `apiKeyHelper`
- Agent authentication and approval flows

See [locksmith/PROTOCOL.md](locksmith/PROTOCOL.md) for details.

## Related Projects

- **Kitchen Protocol** - Origin of the building concept

## Self-Improvement

Paradise City can improve itself:

```bash
# Issue a directive
python cityhall/directives.py issue "add verbose mode to dispatch"

# Flow: City Hall → Kitchen → Test Track → Complete
```

## Building Your Own City

Each building is designed to work independently. You can:

1. **Use one building**: Install just what you need
2. **Mix buildings**: Combine buildings from different forks
3. **Fork a building**: Customize for your use case
4. **Create new buildings**: Follow the protocol pattern

## Status

Paradise City is 100% implemented across all 12 buildings (~20,000 lines of Python + Rust).
