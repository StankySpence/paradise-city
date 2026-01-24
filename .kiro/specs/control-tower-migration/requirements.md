# Control Tower Migration - Requirements

**Feature:** Rename City Hall → Control Tower and consolidate orchestration  
**Status:** Draft  
**Created:** 2026-01-23  
**Priority:** P0 (Critical architectural refactor)

---

## Overview

Rename the `cityhall/` building to `controltower/` and consolidate all strategic and tactical orchestration into one unified command center. Move strategic logic from Kitchen to Control Tower, making Kitchen a pure execution building.

**Goal:** Create a clear separation between command (Control Tower) and execution (Kitchen) with better metaphor and simpler architecture.

---

## User Stories

### US-1: As a developer, I want a clear command center
**As a** Paradise City developer  
**I want** one unified command center called Control Tower  
**So that** I know where all strategic and tactical decisions are made

**Acceptance Criteria:**
- AC-1.1: `controltower/` directory exists with all City Hall functionality
- AC-1.2: `cityhall/` directory no longer exists
- AC-1.3: All imports reference `controltower` not `cityhall`
- AC-1.4: Documentation clearly describes Control Tower as the command center

### US-2: As a developer, I want Kitchen to focus on execution
**As a** Paradise City developer  
**I want** Kitchen to only handle tactical execution  
**So that** strategic decisions are made in Control Tower, not Kitchen

**Acceptance Criteria:**
- AC-2.1: Kitchen no longer has planning loop (moved to Control Tower)
- AC-2.2: Kitchen no longer has routing logic (moved to Control Tower)
- AC-2.3: Kitchen no longer has escalation policy (moved to Control Tower)
- AC-2.4: Kitchen receives execution plans from Control Tower
- AC-2.5: Kitchen reports status back to Control Tower

### US-3: As a developer, I want Control Tower to orchestrate work
**As a** Paradise City developer  
**I want** Control Tower to handle planning, routing, and coordination  
**So that** all orchestration happens in one place

**Acceptance Criteria:**
- AC-3.1: Control Tower has planner module (3-5 iteration planning)
- AC-3.2: Control Tower has coordinator module (plan review)
- AC-3.3: Control Tower has router module (work routing)
- AC-3.4: Control Tower has escalation module (policy enforcement)
- AC-3.5: Control Tower generates execution plans for Kitchen

### US-4: As a developer, I want seamless migration
**As a** Paradise City developer  
**I want** the migration to be automated and safe  
**So that** I don't lose data or break existing functionality

**Acceptance Criteria:**
- AC-4.1: Migration script creates backup before changes
- AC-4.2: Migration script updates all imports automatically
- AC-4.3: Migration script migrates data directories
- AC-4.4: Migration script verifies success
- AC-4.5: Rollback plan exists if issues arise

### US-5: As a developer, I want updated documentation
**As a** Paradise City developer  
**I want** all documentation to reflect Control Tower  
**So that** I understand the new architecture

**Acceptance Criteria:**
- AC-5.1: CLAUDE.md updated with Control Tower
- AC-5.2: README.md updated with Control Tower
- AC-5.3: Control Tower PROTOCOL.md is complete
- AC-5.4: Kitchen PROTOCOL.md reflects execution-only role
- AC-5.5: Architecture diagrams show Control Tower

### US-6: As a developer, I want all tests to pass
**As a** Paradise City developer  
**I want** all tests updated and passing  
**So that** I know the migration was successful

**Acceptance Criteria:**
- AC-6.1: integration_test.py updated and passing
- AC-6.2: self_improve_test.py updated and passing
- AC-6.3: New Control Tower tests created
- AC-6.4: Kitchen tests updated for new interface
- AC-6.5: No broken imports or references

---

## Non-Functional Requirements

### NFR-1: Performance
- Migration script completes in < 5 minutes
- No performance degradation in Control Tower vs City Hall
- Kitchen execution speed maintained or improved

### NFR-2: Reliability
- Zero data loss during migration
- Backward compatibility during transition period
- Rollback capability if issues arise

### NFR-3: Maintainability
- Clear separation of concerns (strategic vs tactical)
- Well-documented code and architecture
- Consistent naming conventions

### NFR-4: Scalability
- Control Tower can handle multiple concurrent directives
- Kitchen can handle multiple concurrent tickets
- System can scale to more buildings in future

---

## Constraints

### Technical Constraints
- Must maintain Python 3.10+ compatibility
- Must use existing Postal routing system
- Must preserve all existing data (decisions, directives, projects)
- Must maintain SQLite database compatibility

### Business Constraints
- Cannot break existing workflows during migration
- Must complete migration in 3 weeks
- Must maintain all existing functionality

### Operational Constraints
- Migration must be reversible
- Must create backups before changes
- Must verify success before declaring complete

---

## Dependencies

### Internal Dependencies
- Postal service for message routing
- Kitchen for execution
- Test Track for verification
- Repair Shop for debugging

### External Dependencies
- None (all Python standard library)

### Data Dependencies
- Existing City Hall databases (decisions.db, directives.db, projects.db)
- Existing City Hall data directories
- Existing Kitchen tickets and passes

---

## Success Metrics

### Migration Success
- ✅ All files renamed successfully
- ✅ All imports updated
- ✅ All tests passing
- ✅ No data loss
- ✅ Documentation complete

### Architectural Success
- ✅ Clear separation: Control Tower (command) vs Kitchen (execution)
- ✅ Kitchen simplified (fewer responsibilities)
- ✅ Control Tower unified (strategic + tactical)
- ✅ Better metaphor ("Control Tower" vs "City Hall")

### Operational Success
- ✅ Self-improvement flow works end-to-end
- ✅ Directive flow works: Control Tower → Kitchen
- ✅ Escalation flow works: Kitchen → Control Tower
- ✅ Status reporting works: Kitchen → Control Tower

---

## Out of Scope

### Not Included in This Migration
- ❌ Changing Kitchen's internal execution logic
- ❌ Modifying other buildings (Test Track, Repair Shop, etc.)
- ❌ Adding new features to Control Tower
- ❌ Performance optimizations
- ❌ UI/dashboard changes

### Future Enhancements
- 🔮 Multi-building parallel execution
- 🔮 Advanced resource prediction
- 🔮 Machine learning for routing
- 🔮 Multiple Control Towers (regional)

---

## Risks and Mitigations

### Risk 1: Data Loss During Migration
**Probability:** Low  
**Impact:** Critical  
**Mitigation:** 
- Create backups before migration
- Test migration on copy first
- Verify data integrity after migration

### Risk 2: Broken Imports
**Probability:** Medium  
**Impact:** High  
**Mitigation:**
- Automated import updates via script
- Comprehensive verification checks
- Manual review of critical files

### Risk 3: Integration Issues
**Probability:** Medium  
**Impact:** High  
**Mitigation:**
- Phased migration approach
- Backward compatibility during transition
- Comprehensive integration tests

### Risk 4: Performance Degradation
**Probability:** Low  
**Impact:** Medium  
**Mitigation:**
- Performance testing before/after
- Monitoring during rollout
- Rollback plan if issues arise

---

## Assumptions

1. All existing City Hall functionality will be preserved
2. Kitchen can be modified to receive execution plans
3. Postal routing can be updated to use Control Tower
4. No other buildings depend on City Hall's internal structure
5. Migration can be done in development environment first

---

## Open Questions

1. ❓ Should we maintain backward compatibility paths indefinitely or remove after migration?
2. ❓ Should Control Tower also coordinate Test Track and Repair Shop directly?
3. ❓ How long should we keep the cityhall.backup directory?
4. ❓ Should we version the Control Tower protocol separately?
5. ❓ Do we need a feature flag for gradual rollout?

---

## Approval

**Stakeholders:**
- [ ] Architecture Team - Review architectural changes
- [ ] Development Team - Review implementation plan
- [ ] Operations Team - Review migration process
- [ ] Documentation Team - Review documentation updates

**Sign-off Required:**
- [ ] Technical Lead
- [ ] Product Owner
- [ ] QA Lead

---

**Status:** Ready for Design Phase  
**Next Step:** Create design.md with detailed architecture and implementation approach
