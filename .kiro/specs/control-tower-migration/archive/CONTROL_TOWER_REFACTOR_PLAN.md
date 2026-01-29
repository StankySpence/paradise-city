# Control Tower - Refactor Implementation Plan

**Date:** 2026-01-23  
**Status:** 🟡 READY FOR IMPLEMENTATION  
**Approach:** Option 2 - Split Kitchen into Control Tower (Strategic) + Kitchen (Tactical)

---

## Executive Summary

Extract strategic orchestration from Kitchen into a new **Control Tower** building. Control Tower will handle planning, routing, resource allocation, and escalation policy. Kitchen will focus purely on tactical execution.

**Metaphor:** Control Tower coordinates all air traffic (work), Kitchen executes the flight plans.

---

## Architecture Vision

```
BEFORE (Current):
User Request → Control Tower → Directive → Kitchen
                                         ↓
                                    Kitchen does:
                                    - Planning (3-5 iterations)
                                    - Routing decisions
                                    - Resource allocation
                                    - Escalation policy
                                    - Execution
                                    - Monitoring

AFTER (Target):
User Request → Control Tower → Directive → Control Tower
                                            ↓
                                       Control Tower:
                                       - Planning (3-5 iterations)
                                       - Routing decisions
                                       - Resource allocation
                                       - Escalation policy
                                       - Issues execution plans
                                            ↓
                                       Kitchen:
                                       - Receives execution plans
                                       - Manages tickets
                                       - Executes work
                                       - Reports status
                                       - Escalates issues → Control Tower
```

---

## Building Responsibilities

### Control Tower (NEW - Strategic Orchestration)

**Purpose:** Strategic coordination and planning for all Paradise City work

**Responsibilities:**
- 3-5 iteration planning loop
- Plan review and approval (Head Chef logic)
- Routing decisions (which building handles what)
- Resource allocation across buildings
- Escalation policy enforcement
- Abort/continue decisions
- Cross-building coordination
- Execution plan generation

**Key Files:**
- `controltower/planner.py` (from kitchen/planning_loop.py)
- `controltower/coordinator.py` (from kitchen/supervisor.py)
- `controltower/router.py` (routing logic from kitchen/orchestrator.py)
- `controltower/escalation.py` (from kitchen/escalation.py)
- `controltower/execution_plans.py` (NEW - generate detailed plans)
- `controltower/PROTOCOL.md` (NEW)

### Kitchen (SIMPLIFIED - Tactical Execution)

**Purpose:** Execute work according to plans from Control Tower

**Responsibilities:**
- Ticket lifecycle management
- Station coordination (internal only)
- Quality checks during execution
- Threshold monitoring
- Deadlock detection
- Status reporting to Control Tower
- Issue escalation to Control Tower

**Key Files:**
- `kitchen/orchestrator.py` (SIMPLIFIED - remove strategic methods)
- `kitchen/stations/` (unchanged)
- `kitchen/passes.py` (unchanged)
- `kitchen/heat.py` (unchanged)
- `kitchen/trust.py` (unchanged)
- `kitchen/PROTOCOL.md` (UPDATED)

### Control Tower (ENHANCED - Strategic Direction)

**Purpose:** Issue directives with execution context

**Responsibilities:**
- Issue directives to Control Tower (not Kitchen directly)
- Provide strategic context and priorities
- Track directive completion
- Decision recording

**Key Files:**
- `controltower/directives.py` (UPDATE - route to Control Tower)
- `controltower/decisions.py` (unchanged)
- `controltower/PROTOCOL.md` (UPDATED)

---

## Phase 1: Create Control Tower Structure

### 1.1 Create Directory Structure

```bash
mkdir -p controltower
mkdir -p controltower/config
mkdir -p controltower/plans
mkdir -p ~/.autonomous/paradise-city/controltower
mkdir -p ~/.autonomous/paradise-city/controltower/plans
mkdir -p ~/.autonomous/paradise-city/controltower/execution_plans
```

### 1.2 Create PROTOCOL.md

**File:** `controltower/PROTOCOL.md`

**Content:** Define Control Tower's role, responsibilities, and interfaces

### 1.3 Create __init__.py

**File:** `controltower/__init__.py`

**Content:** Package initialization

---

## Phase 2: Move Planning Logic

### 2.1 Move planning_loop.py → planner.py

**Source:** `kitchen/planning_loop.py`  
**Destination:** `controltower/planner.py`

**Changes:**
- Rename `KitchenPlan` → `ExecutionPlan`
- Update paths from `~/.autonomous/kitchen/` → `~/.autonomous/paradise-city/controltower/`
- Add method: `generate_execution_plan()` - creates detailed plan for Kitchen
- Add method: `send_to_kitchen()` - sends plan via Postal

**New Functionality:**
```python
def generate_execution_plan(self, plan: ExecutionPlan) -> dict:
    """
    Generate detailed execution plan for Kitchen.
    
    Returns:
        {
            "plan_id": str,
            "goal": str,
            "phases": [...],
            "stations": [...],
            "thresholds": {...},
            "escalation_rules": {...},
            "success_criteria": [...]
        }
    """
```

### 2.2 Move supervisor.py → coordinator.py

**Source:** `kitchen/supervisor.py`  
**Destination:** `controltower/coordinator.py`

**Changes:**
- Rename `HeadChef` → `Coordinator`
- Update to work with `ExecutionPlan` instead of `KitchenPlan`
- Add method: `coordinate_buildings()` - route work across buildings
- Add method: `allocate_resources()` - manage resource allocation

---

## Phase 3: Extract Routing Logic

### 3.1 Create router.py

**File:** `controltower/router.py`

**Extract from:** `kitchen/orchestrator.py`

**Methods to move:**
- `route_ticket()` → `route_work()`
- `_detect_priority()` → `detect_priority()`
- Station routing logic

**New Functionality:**
```python
class WorkRouter:
    def route_work(self, description: str, context: dict) -> dict:
        """
        Route work to appropriate building(s).
        
        Returns:
            {
                "primary_building": str,  # kitchen, testtrack, repairshop, etc.
                "supporting_buildings": list[str],
                "routing_reason": str,
                "estimated_complexity": str
            }
        """
    
    def route_to_kitchen(self, work_item: dict) -> str:
        """Route to specific kitchen station."""
```

### 3.2 Create execution_plans.py

**File:** `controltower/execution_plans.py`

**Purpose:** Generate detailed execution plans for Kitchen

```python
@dataclass
class ExecutionPlan:
    """Detailed execution plan for Kitchen."""
    plan_id: str
    directive_id: str
    goal: str
    phases: list[dict]
    station_assignments: list[dict]
    thresholds: dict
    escalation_rules: dict
    success_criteria: list[str]
    created_at: datetime
    
    def to_kitchen_format(self) -> dict:
        """Convert to format Kitchen expects."""
```

---

## Phase 4: Move Escalation Logic

### 4.1 Move escalation.py

**Source:** `kitchen/escalation.py`  
**Destination:** `controltower/escalation.py`

**Changes:**
- Update to work with Control Tower context
- Add method: `escalate_to_cityhall()` - escalate to Control Tower when needed
- Keep Kitchen integration for monitoring

**Note:** Kitchen will still call escalation checks, but policy is defined in Control Tower

---

## Phase 5: Simplify Kitchen Orchestrator

### 5.1 Update orchestrator.py

**File:** `kitchen/orchestrator.py`

**Remove these methods:**
- `route_ticket()` - moved to Control Tower
- `_detect_priority()` - moved to Control Tower
- `abort_ticket()` - moved to Control Tower (Kitchen reports, Tower decides)

**Keep these methods:**
- `create_ticket()` - ticket lifecycle
- `check_thresholds()` - execution monitoring
- `check_and_escalate()` - but calls Control Tower for policy
- `get_status()` - status reporting
- `detect_deadlocks()` - execution monitoring
- `check_heartbeats()` - health monitoring

**Add new methods:**
```python
def receive_execution_plan(self, plan: dict) -> str:
    """
    Receive execution plan from Control Tower.
    
    Creates tickets according to plan and begins execution.
    """

def report_to_tower(self, ticket_id: str, status: dict) -> None:
    """Report ticket status to Control Tower."""
```

### 5.2 Update Kitchen to receive plans

**New workflow:**
1. Control Tower sends execution plan via Postal
2. Kitchen receives plan in `receive_execution_plan()`
3. Kitchen creates tickets according to plan
4. Kitchen executes and reports status
5. Kitchen escalates issues to Control Tower

---

## Phase 6: Update Control Tower Integration

### 6.1 Update directives.py

**File:** `controltower/directives.py`

**Changes:**
```python
# OLD:
def issue(self, directive_type, target="kitchen", ...):
    # Send to kitchen directly

# NEW:
def issue(self, directive_type, target="controltower", ...):
    # Send to Control Tower
    # Control Tower decides which building(s) to use
```

### 6.2 Update self_improve()

**File:** `controltower/directives.py`

**Changes:**
```python
def self_improve(self, description: str, prototype: bool = False) -> str:
    # Create directive to Control Tower (not Kitchen)
    directive_id = self.issue(
        directive_type=DirectiveType.IMPLEMENT,
        target="controltower",  # Changed from "kitchen"
        description=description,
        ...
    )
```

---

## Phase 7: Update Postal Routes

### 7.1 Add Control Tower routes

**File:** `postal/routes.py`

**Add:**
```python
ROUTES = {
    # ... existing routes ...
    
    "controltower": {
        "accepts": ["directive", "status_report", "escalation"],
        "sends_to": ["kitchen", "testtrack", "repairshop", "controltower"],
        "priority": "high"
    },
    
    "kitchen": {
        "accepts": ["execution_plan", "ticket"],  # Added execution_plan
        "sends_to": ["controltower", "testtrack"],  # Added controltower
        "priority": "normal"
    }
}
```

---

## Phase 8: Configuration Files

### 8.1 Create Control Tower configs

**Files to create:**
- `controltower/config/routing_rules.json` - routing patterns
- `controltower/config/resource_limits.json` - resource allocation
- `controltower/config/escalation_policy.json` - escalation rules
- `controltower/config/buildings.json` - building capabilities

### 8.2 Update Kitchen configs

**Files to update:**
- `kitchen/config/stations.json` - remove routing rules (moved to Tower)
- `kitchen/config/thresholds.json` - keep (execution monitoring)

---

## Phase 9: Update Documentation

### 9.1 Create Control Tower docs

**Files:**
- `controltower/PROTOCOL.md` - full protocol
- `controltower/README.md` - usage guide
- `controltower/ARCHITECTURE.md` - internal design

### 9.2 Update existing docs

**Files to update:**
- `CLAUDE.md` - add Control Tower to building list
- `kitchen/PROTOCOL.md` - update to reflect tactical-only role
- `kitchen/ARCHITECTURE.md` - remove strategic components
- `controltower/PROTOCOL.md` - update to route through Control Tower
- `README.md` - update architecture diagram

---

## Phase 10: Integration & Testing

### 10.1 Create integration tests

**File:** `controltower/tests/test_integration.py`

**Test scenarios:**
- Control Tower → Control Tower → Kitchen flow
- Control Tower routing decisions
- Escalation from Kitchen → Control Tower
- Multi-building coordination

### 10.2 Update existing tests

**Files:**
- `integration_test.py` - update to include Control Tower
- `self_improve_test.py` - update directive flow

---

## Implementation Order

### Week 1: Foundation
1. ✅ Create Control Tower directory structure
2. ✅ Write PROTOCOL.md
3. ✅ Create planner.py (from planning_loop.py)
4. ✅ Create coordinator.py (from supervisor.py)
5. ✅ Create router.py (extract from orchestrator.py)

### Week 2: Integration
6. ✅ Create execution_plans.py
7. ✅ Move escalation.py
8. ✅ Update Kitchen orchestrator.py (simplify)
9. ✅ Update Postal routes
10. ✅ Update Control Tower directives.py

### Week 3: Testing & Documentation
11. ✅ Create Control Tower configs
12. ✅ Write documentation
13. ✅ Create integration tests
14. ✅ Update existing tests
15. ✅ Full system test

---

## Migration Strategy

### Backward Compatibility

During migration, support both paths:

```python
# In Kitchen orchestrator.py
def create_ticket(self, description: str, plan: Optional[dict] = None):
    if plan:
        # NEW: Execution plan from Control Tower
        return self._create_from_plan(plan)
    else:
        # OLD: Direct ticket creation (deprecated)
        return self._create_legacy(description)
```

### Gradual Rollout

1. **Phase 1:** Control Tower exists but Kitchen still works standalone
2. **Phase 2:** Control Tower routes through Control Tower, Kitchen accepts both
3. **Phase 3:** Remove legacy Kitchen paths

---

## Risk Mitigation

### Risks

1. **Breaking existing workflows** - Kitchen is heavily used
2. **Postal routing complexity** - new building in the flow
3. **Data migration** - existing tickets and plans
4. **Integration points** - many buildings depend on Kitchen

### Mitigations

1. **Backward compatibility** - support both old and new paths
2. **Comprehensive testing** - integration tests before rollout
3. **Phased migration** - gradual transition with rollback plan
4. **Documentation** - clear migration guide for users

---

## Success Criteria

### Technical
- ✅ Control Tower can generate execution plans
- ✅ Kitchen can execute plans from Control Tower
- ✅ Control Tower routes through Control Tower
- ✅ Escalation flows work correctly
- ✅ All existing tests pass
- ✅ New integration tests pass

### Architectural
- ✅ Clear separation: Strategic (Tower) vs Tactical (Kitchen)
- ✅ Kitchen is simplified and focused
- ✅ Control Tower is the coordination hub
- ✅ Control Tower issues directives to Tower
- ✅ Scalable: Tower can coordinate multiple Kitchens

### Operational
- ✅ No regression in functionality
- ✅ Performance is maintained or improved
- ✅ Monitoring and observability work
- ✅ Documentation is complete and accurate

---

## Next Steps

1. **Review this plan** - get approval on approach
2. **Create Control Tower skeleton** - basic structure
3. **Move planning_loop.py** - first major component
4. **Test in isolation** - verify Control Tower works
5. **Integrate with Kitchen** - connect the pieces
6. **Update Control Tower** - route through Tower
7. **Full system test** - end-to-end verification
8. **Documentation** - update all docs
9. **Deploy** - gradual rollout

---

## Questions for Review

1. **Building name:** "Control Tower" good? Alternatives: "Command Center", "Operations", "Dispatch"?
2. **Scope:** Should Control Tower also coordinate Test Track and Repair Shop directly?
3. **Escalation:** Should Kitchen escalate to Tower or directly to Control Tower?
4. **Backward compat:** How long to maintain legacy Kitchen paths?
5. **Data migration:** Migrate existing tickets/plans or start fresh?

---

**Status:** Ready for implementation pending approval

**Estimated Effort:** 3 weeks (1 week per phase)

**Risk Level:** Medium (significant refactor but well-planned)

**Impact:** High (cleaner architecture, better scalability)
