# Changelog

All notable changes to Paradise City will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [3.0.0] - 2026-02-03

### Added

- **Port Annex**: New annex for LLM interface containing:
  - Port (LLM transport layer)
  - Customs (tier routing, policy)
  - Immigration (agent assembly, swarm engine, charters)
  - Embassy (provider adapters)
- **Personality Spec System**: Framework for agent personalities (Sprints 15-20)
  - Role archetypes library (Senior Engineer, Marketing, Sales, etc.)
  - Enhanced charter format with behaviors, patterns, standards
  - Board of Directors protocol for collaborative planning
  - Training ground for agent self-improvement
- **Swarm execution profiles**: Wave-based parallel task execution
  - `immigration/swarm_profiles/personality-specs.json`
  - `immigration/swarm_profiles/v3-refactor.json`
  - `immigration/swarm_profiles/security_hardening.json`
- **CONTRIBUTING.md**: Contribution guidelines

### Changed

- **Architecture refactor**: Reorganized from 4 annexes to 5 annexes
  - Moved Academy functionality to Port Annex (Customs, Immigration, Embassy)
  - Command Annex now contains only Control Tower
- **README.md**: Complete rewrite for V3 architecture
- **All building references**: Updated from Academy to appropriate Port Annex buildings
- **Postal routes**: Updated for V3 architecture
- **Bootstrap sequence**: Now initializes Immigration instead of Academy
- **Test suite**: Updated building tests to use Immigration/Customs

### Removed

- **Academy building**: Deprecated and replaced by Port Annex buildings
  - Functionality split between Customs (routing), Immigration (assembly), Embassy (adapters)
- **Academy cartographer**: Removed orphaned code
- **Library/Lab**: Consolidated into R&D

### Fixed

- Museum guide crash from orphaned Academy cartographer reference
- Bootstrap sequence creating Academy directories
- Slack bot configuration for non-existent Academy

### Security

- All 6 security hardening sprints complete
- Charter system for building-scoped agent isolation

## [2.0.0] - 2026-01-28

### Added

- Security hardening sprints (1-6)
- Charter system for agent isolation
- Trust ladder (L0-L3)
- Feedback loop integration
- Street Sweeper health monitoring

### Changed

- Renamed Kitchen to Factory
- Migrated terminology from cooking to factory

## [1.0.0] - 2026-01-15

### Added

- Initial Paradise City architecture
- Control Tower for command and control
- Factory (Kitchen) for task execution
- Test Track for testing
- Repair Shop for debugging
- Memory for knowledge persistence
- Museum for documentation
- Postal for messaging
