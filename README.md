# Paradise City

Multi-agent collaborative infrastructure for autonomous AI development.

## Overview

Paradise City is a modular framework where specialized "buildings" handle different aspects of software development. Each building has its own protocol, and agents collaborate through a postal system for cross-building handoffs.

## Buildings

| Building | Purpose | Status |
|----------|---------|--------|
| **Kitchen** | Implementation & coding | Active |
| **Locksmith** | Secure credential management | Active |
| **Library** | Research & learning | Draft |
| **Lab** | Experiments & prototypes | Draft |
| **City Hall** | Strategy, oversight, swarms | Draft |
| **Repair Shop** | Debug & code review | Draft |
| **Test Track** | Testing & benchmarks | Draft |
| **Academy** | Agent training, 80 reasoning modes | Draft |
| **Port** | Multi-agent bridges (Antigrav, Kiro, Ollama) | Draft |
| **Postal** | Cross-building handoffs | Draft |
| **Infrastructure** | Shared services | Draft |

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

- **Tesseract** (`~/.tesseract/`) - Knowledge management (separate project)
- **Kitchen Protocol** - Origin of the building concept

## Status

Paradise City is under active development. The Kitchen protocol is production-ready; other buildings are in draft state awaiting full protocol definition.
