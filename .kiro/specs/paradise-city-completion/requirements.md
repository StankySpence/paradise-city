# Paradise City Completion - Requirements

**Feature:** Complete all outstanding Paradise City building implementations
**Type:** Multi-building system completion
**Priority:** P0-P3 (Mixed)
**Estimated Effort:** Large (20-30 hours)

---

## Overview

Complete the remaining unfinished components across all Paradise City buildings to achieve a fully operational autonomous agent city. This includes implementing placeholder functionality, completing truncated files, adding missing integrations, and promoting buildings from Draft to Active status.

---

## User Stories

### Epic 1: Infrastructure Building (P0 - Critical)

**US-1.1: Briefing Room Implementation**
As a Paradise City agent, I need a briefing room that assembles context packets before I start work, so I have all necessary information to execute effectively.

**Acceptance Criteria:**
- Briefing room can assemble context from multiple sources
- Context includes building-specific information, task context, and standards
- Briefings are token-limited and prioritized by relevance
- Integration with Academy agent assembly works correctly

**US-1.2: Dispatch Board**
As a city administrator, I need a dispatch board showing all active work city-wide, so I can monitor system health and workload distribution.

**Acceptance Criteria:**
- Dispatch board aggregates work from all buildings
- Real-time status updates from Kitchen, Lab, Library, Repair Shop, Test Track
- Visual representation of work distribution
- Query interface for filtering and searching work items

**US-1.3: Standards Office**
As a Paradise City developer, I need documented standards for code, documentation, and communication, so all buildings maintain consistency.

**Acceptance Criteria:**
- Code standards document created (code.md)
- Documentation standards document created (docs.md)
- Communication standards document created (comms.md)
- Standards are referenced by other buildings

**US-1.4: Learning Loop**
As the Paradise City system, I need to record outcomes and improve over time, so the city becomes more effective with experience.

**Acceptance Criteria:**
- Success outcomes are captured with context
- Failure outcomes are captured with root cause
- Learning patterns are identified and surfaced
- Recommendations are generated from historical data

---

### Epic 2: Complete Truncated Implementations (P0 - Critical)

**US-2.1: Complete Lab Improvement Discovery**
As a developer, I need the Lab to discover all improvement opportunities in my projects, so I can prioritize technical debt and enhancements.

**Acceptance Criteria:**
- Read remaining 490 lines of lab.py (lines 827-1316)
- All improvement scanners implemented (DX issues, missing docs, etc.)
- Discovery CLI commands work end-to-end
- Integration with Control Tower projects works

**US-2.2: Complete Repair Shop Metrics**
As a system administrator, I need complete metrics from Repair Shop, so I can track diagnostic effectiveness and resolution rates.

**Acceptance Criteria:**
- Read remaining 177 lines of repairshop.py (lines 782-958)
- Metrics calculation completed
- Pattern effectiveness tracking works
- CLI metrics command returns complete data

---

### Epic 3: Academy Expansion (P1 - High Priority)

**US-3.1: Complete 80-Mode Catalog**
As an agent builder, I need all 80 reasoning modes defined, so I can assemble agents with the optimal cognitive approach for any task.

**Acceptance Criteria:**
- All 80 modes from NTM taxonomy defined in modes.json
- Each mode has: id, name, cluster, tier, keywords, preamble
- Mode selection algorithm uses full catalog
- Swarm profiles reference correct modes

**US-3.2: Generate Mode Preambles**
As an agent, I need clear preambles for each reasoning mode, so I understand how to apply that mode's thinking patterns.

**Acceptance Criteria:**
- Preamble templates created for all 80 modes
- Preambles stored in academy/preambles/ directory
- Preambles loaded dynamically by AgentBuilder
- Each preamble includes mode objectives and thinking patterns

**US-3.3: Validate Academy Integration**
As Control Tower, I need Academy integration tested, so I can reliably spawn agents and swarms.

**Acceptance Criteria:**
- Agent assembly tested with all agent types
- Swarm profiles tested with all 6 profiles
- Briefing integration with Infrastructure validated
- CLI commands work end-to-end

---

### Epic 4: Port Provider Implementation (P1 - High Priority)

**US-4.1: Implement Gemini Execution**
As Port Router, I need to execute tasks via Gemini, so I can route low-cost tasks to Google's models.

**Acceptance Criteria:**
- Gemini API integration implemented
- Model selection (gemini-flash, gemini-pro) works
- Cost tracking integrated
- Error handling for API failures

**US-4.2: Implement Claude Execution**
As Port Router, I need to execute tasks via Claude API, so I can route complex reasoning tasks appropriately.

**Acceptance Criteria:**
- Claude API integration implemented
- Model selection (haiku, sonnet, opus) works
- Cost tracking integrated
- Streaming support implemented

**US-4.3: Complete Embassy Pattern**
As Port District, I need all embassy adapters implemented, so external AI providers are properly abstracted.

**Acceptance Criteria:**
- Antigrav embassy adapter created
- Kiro embassy adapter created
- Embassy configuration system works
- Health checks for all embassies

---

### Epic 5: Museum Cartographer System (P2 - Medium Priority)

**US-5.1: Implement Cartographer Base Class**
As a building developer, I need a base cartographer class, so I can easily create maps for my building.

**Acceptance Criteria:**
- CartographerBase class created with standard interface
- scan(), map(), diagram(), send_to_museum() methods defined
- Integration with Postal service works
- Documentation for building developers

**US-5.2: Create Building Cartographers**
As Museum, I need cartographers for all buildings, so I can maintain complete architectural documentation.

**Acceptance Criteria:**
- Cartographers created for: Postal, Test Track, Repair Shop, Library, Lab, Academy, Port
- Each cartographer generates building-specific maps
- Maps sent to Museum via Postal
- Kitchen cartographer Postal integration completed (remove TODO)

**US-5.3: Implement Museum Guide**
As a developer, I need a Museum guide to navigate the city, so I can find components and understand architecture.

**Acceptance Criteria:**
- Guide module created (guide.py)
- city-map command generates full city view
- locate command finds components
- path command shows routes between buildings

---

### Epic 6: Library Research Integration (P2 - Medium Priority)

**US-6.1: Implement Research Skill Integration**
As Library, I need to invoke external research tools, so I can automatically gather information from the web.

**Acceptance Criteria:**
- MCP integration for Perplexity/Nia/Firecrawl
- Research results parsed into note format
- Auto-add notes to research projects
- Fallback to manual research if tools unavailable

**US-6.2: Enhance Synthesis Generation**
As a researcher, I need intelligent synthesis of research notes, so I get actionable insights not just concatenation.

**Acceptance Criteria:**
- LLM-based synthesis generation implemented
- Synthesis identifies key themes and patterns
- Actionable recommendations included
- Fallback to simple concatenation if LLM unavailable

---

### Epic 7: Locksmith Phases 2-6 (P2 - Medium Priority)

**US-7.1: Phase 2 - Intelligence Layer**
As Locksmith, I need to detect credential usage patterns, so I can alert on anomalies and optimize access.

**Acceptance Criteria:**
- Usage pattern detection implemented
- Anomaly detection for unusual access
- Health checks for credential validity
- Rotation recommendations based on age

**US-7.2: Phase 3 - HUD Integration**
As a developer, I need visual credential status, so I can quickly see credential health in my IDE.

**Acceptance Criteria:**
- Status bar integration for credential health
- Quick access to credential operations
- Visual indicators for expiring credentials
- Integration with Claude Code UI

**US-7.3: Phase 4 - Approval Flows**
As a security administrator, I need tiered security with approval flows, so sensitive operations require proper authorization.

**Acceptance Criteria:**
- Security tiers implemented (Bronze, Silver, Gold, Platinum)
- Biometric authentication for Silver+
- 2FA for Gold+ operations
- Hardware key support for Platinum

**US-7.4: Phase 5 - Multi-Device Sync**
As a developer, I need credentials synced across devices, so I can work seamlessly on multiple machines.

**Acceptance Criteria:**
- Secure sync protocol implemented
- End-to-end encryption for sync
- Conflict resolution for concurrent changes
- Device trust management

**US-7.5: Phase 6 - Ecosystem Integration**
As Paradise City, I need Locksmith integrated with all buildings, so credential management is centralized and secure.

**Acceptance Criteria:**
- All buildings use Locksmith for credentials
- Agent authentication via Locksmith
- Audit trail for all credential access
- Integration with Control Tower monitoring

---

### Epic 8: Status Updates and Documentation (P3 - Low Priority)

**US-8.1: Update Building Statuses**
As a city administrator, I need accurate building statuses, so I know which buildings are production-ready.

**Acceptance Criteria:**
- Postal PROTOCOL.md updated to "Active"
- Test Track PROTOCOL.md updated to "Active"
- Academy PROTOCOL.md updated to "Active" (after completion)
- Lab PROTOCOL.md updated to "Active" (after completion)
- Library PROTOCOL.md updated to "Active" (after completion)
- Museum PROTOCOL.md updated to "Active" (after completion)
- Port PROTOCOL.md updated to "Active" (after completion)
- Repair Shop PROTOCOL.md updated to "Active" (after completion)

**US-8.2: Complete Integration Documentation**
As a new developer, I need complete integration documentation, so I can understand how buildings communicate.

**Acceptance Criteria:**
- Integration patterns documented
- Postal routes fully documented
- Message schemas defined
- Example workflows provided

**US-8.3: Add Museum Notion Sync (Optional)**
As a team, I need Museum maps synced to Notion, so non-technical stakeholders can view architecture.

**Acceptance Criteria:**
- Notion MCP integration implemented
- One-way sync Museum → Notion
- Sync command works for all artifact types
- Sync is optional and configurable

---

## Non-Functional Requirements

### NFR-1: Backward Compatibility
All changes must maintain backward compatibility with existing Control Tower and Kitchen implementations.

### NFR-2: Testing Coverage
Each completed component must have:
- Unit tests for core functionality
- Integration tests for cross-building communication
- CLI command validation

### NFR-3: Documentation Quality
All new components must include:
- Inline code documentation
- CLI usage examples
- Integration guides
- Protocol updates

### NFR-4: Performance
- Briefing assembly: < 500ms
- Dispatch board queries: < 1s
- Cartographer map generation: < 2s
- Research skill integration: < 10s per query

### NFR-5: Error Handling
All integrations must:
- Gracefully handle missing dependencies
- Provide clear error messages
- Fall back to degraded functionality when possible
- Log errors for debugging

---

## Dependencies

### External Dependencies
- Existing Control Tower and Kitchen implementations
- Postal service for cross-building communication
- MCP servers for research integration (optional)
- Notion API for Museum sync (optional)

### Internal Dependencies
- Infrastructure must be completed before other buildings can fully integrate
- Academy completion needed for Control Tower swarm improvements
- Locksmith phases build sequentially (2→3→4→5→6)

---

## Success Metrics

### Completion Metrics
- All 12 buildings have status "Active"
- Zero TODO/FIXME comments in core functionality
- All truncated files completed
- All NotImplementedError placeholders resolved

### Quality Metrics
- Test coverage > 80% for new code
- All CLI commands have help text and examples
- All buildings have complete PROTOCOL.md files
- Integration tests pass for all building pairs

### Performance Metrics
- Briefing assembly < 500ms
- Dispatch board < 1s response time
- No memory leaks in long-running processes
- Graceful degradation when services unavailable

---

## Out of Scope

- UI/frontend development (CLI only)
- Cloud deployment configuration
- Multi-tenant support
- Real-time collaboration features
- Mobile app development
- Third-party plugin system

---

## Risks and Mitigations

### Risk 1: Scope Creep
**Mitigation:** Strict adherence to acceptance criteria, defer enhancements to future specs

### Risk 2: Integration Complexity
**Mitigation:** Complete Infrastructure first, test integrations incrementally

### Risk 3: External API Dependencies
**Mitigation:** Implement graceful fallbacks, make external integrations optional

### Risk 4: Time Estimation
**Mitigation:** Break into smaller sprints, prioritize P0/P1 items first

### Risk 5: Backward Compatibility
**Mitigation:** Comprehensive integration testing, maintain existing interfaces

---

## Acceptance Criteria Summary

This spec is complete when:

1. ✅ All P0 tasks completed (Infrastructure, truncated files)
2. ✅ All P1 tasks completed (Academy, Port)
3. ✅ All P2 tasks completed (Museum, Library, Locksmith phases 2-3)
4. ✅ All building statuses updated to "Active"
5. ✅ Integration tests pass for all building pairs
6. ✅ Documentation complete for all new components
7. ✅ Zero critical TODOs or NotImplementedErrors remain
8. ✅ Performance metrics met for all components

---

**Next Steps:** Create design.md with technical architecture and implementation approach.
