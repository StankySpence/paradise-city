# Rename City Hall → Control Tower

**Date:** 2026-01-23  
**Decision:** Rename `cityhall/` to `controltower/` and consolidate all orchestration  
**Rationale:** "Control Tower" better conveys active oversight and coordination

---

## Overview

**What we're doing:**
1. Rename `cityhall/` directory → `controltower/`
2. Move strategic orchestration from `kitchen/` → `controltower/`
3. Keep all existing City Hall functionality (swarms, decisions, directives)
4. Add orchestration layer (planning, routing, escalation)
5. Update all references throughout codebase

**Result:** One unified command center called Control Tower

---

## Directory Structure

### Before
```
cityhall/
├── __init__.py
├── PROTOCOL.md
├── decisions.py
├── directives.py
├── notion_sync.py
├── projects.py
├── registry.py
└── swarms/
    └── profiles/

kitchen/
├── planning_loop.py      # MOVE TO CONTROL TOWER
├── supervisor.py          # MOVE TO CONTROL TOWER
├── orchestrator.py       # SIMPLIFY, extract routing
├── escalation.py         # MOVE TO CONTROL TOWER
└── ...
```

### After
```
controltower/
├── __init__.py
├── PROTOCOL.md
│
├── Strategic Layer (from cityhall)
├── decisions.py
├── directives.py
├── notion_sync.py
├── projects.py
├── registry.py
├── swarms/
│   └── profiles/
│
└── Orchestration Layer (from kitchen)
    ├── planner.py        # from kitchen/planning_loop.py
    ├── coordinator.py    # from kitchen/supervisor.py
    ├── router.py         # extracted from kitchen/orchestrator.py
    └── escalation.py     # from kitchen/escalation.py
```

---

## Phase 1: Rename cityhall → controltower

### 1.1 Rename Directory
```bash
git mv cityhall controltower
```

### 1.2 Update All Imports

**Files to update:**
- `controltower/*.py` - update internal imports
- `kitchen/*.py` - update cityhall imports to controltower
- `postal/routes.py` - update route names
- `infrastructure/*.py` - update imports
- `museum/*.py` - update imports
- `lab/*.py` - update imports
- `library/*.py` - update imports
- Any other files importing from cityhall

**Search pattern:**
```bash
grep -r "from cityhall" .
grep -r "import cityhall" .
grep -r "cityhall/" .
```

### 1.3 Update Configuration Paths

**Files to update:**
- `controltower/decisions.py` - update DEFAULT_DB_PATH
- `controltower/directives.py` - update DEFAULT_DB_PATH
- `controltower/projects.py` - update DEFAULT_DB_PATH
- `controltower/swarms.py` - update directory paths

**Old paths:**
```python
~/.autonomous/paradise-city/cityhall/
```

**New paths:**
```python
~/.autonomous/paradise-city/controltower/
```

### 1.4 Update Documentation

**Files to update:**
- `CLAUDE.md` - change "City Hall" to "Control Tower"
- `README.md` - update building list
- `controltower/PROTOCOL.md` - already created, verify
- Any other docs mentioning City Hall

---

## Phase 2: Move Kitchen Strategic Logic

### 2.1 Move planning_loop.py → planner.py

**Source:** `kitchen/planning_loop.py`  
**Destination:** `controltower/planner.py`

**Changes:**
```python
# Update class name
class KitchenPlan → class ExecutionPlan

# Update paths
PLANS_DIR = Path.home() / ".autonomous" / "thoughts" / "shared" / "plans"
# TO:
PLANS_DIR = Path.home() / ".autonomous" / "paradise-city" / "controltower" / "plans"

# Add method to send to Kitchen
def send_to_kitchen(self, plan: ExecutionPlan) -> None:
    """Send execution plan to Kitchen via Postal."""
    from postal import PostalService
    postal = PostalService()
    postal.send(
        source="controltower",
        destination="kitchen",
        work_item_id=plan.id,
        payload=plan.to_dict(),
        priority="urgent" if plan.priority in ["P0", "P1"] else "normal"
    )
```

### 2.2 Move supervisor.py → coordinator.py

**Source:** `kitchen/supervisor.py`  
**Destination:** `controltower/coordinator.py`

**Changes:**
```python
# Update class name
class HeadChef → class Coordinator

# Update to work with ExecutionPlan
def review_plan(self, plan: ExecutionPlan) -> ReviewDecision:
    # ... existing logic ...

# Add building coordination
def coordinate_buildings(self, plan: ExecutionPlan) -> dict:
    """
    Coordinate work across multiple buildings.
    
    Returns routing decisions for Kitchen, TestTrack, RepairShop, etc.
    """
    return {
        "primary": self._route_primary(plan),
        "supporting": self._route_supporting(plan),
        "dependencies": self._analyze_dependencies(plan)
    }
```

### 2.3 Extract Routing → router.py

**Source:** `kitchen/orchestrator.py` (extract methods)  
**Destination:** `controltower/router.py`

**Extract these methods:**
- `route_ticket()` → `route_work()`
- `_detect_priority()` → `detect_priority()`
- `_load_stations()` → `load_building_capabilities()`
- `_load_priorities()` → `load_priority_config()`

**New file structure:**
```python
class WorkRouter:
    """Routes work to appropriate buildings."""
    
    def __init__(self):
        self.buildings = self._load_buildings()
        self.routing_rules = self._load_routing_rules()
        self.priorities = self._load_priorities()
    
    def route_work(self, description: str, context: dict) -> dict:
        """
        Route work to appropriate building(s).
        
        Returns:
            {
                "primary_building": "kitchen",
                "supporting_buildings": ["testtrack"],
                "routing_reason": "Implementation work",
                "priority": "P2"
            }
        """
    
    def route_to_kitchen_station(self, work: dict) -> str:
        """Route Kitchen work to specific station."""
```

### 2.4 Move escalation.py

**Source:** `kitchen/escalation.py`  
**Destination:** `controltower/escalation.py`

**Changes:**
```python
# Update paths
CONFIG_DIR = Path.home() / ".autonomous" / "paradise-city" / "controltower" / "config"

# Add method to escalate to user/system
def escalate_to_system(self, issue: dict) -> None:
    """Escalate critical issues to system level."""
    # Log to Control Tower escalation log
    # Notify via appropriate channel
```

---

## Phase 3: Update Control Tower Integration

### 3.1 Update directives.py

**File:** `controltower/directives.py`

**Changes:**
```python
# Update to use new orchestration layer
def issue(self, directive_type, target, description, context=None, priority="P2"):
    """Issue a directive and create execution plan."""
    
    directive_id = self._generate_directive_id()
    
    # Create directive record
    # ... existing code ...
    
    # NEW: Create execution plan via planner
    from controltower.planner import create_plan
    plan = create_plan(
        ticket=description,
        directive_id=directive_id,
        context=context,
        priority=priority
    )
    
    # NEW: Route via router
    from controltower.router import WorkRouter
    router = WorkRouter()
    routing = router.route_work(description, context)
    
    # Send to appropriate building
    self._send_to_building(routing["primary_building"], plan)
    
    return directive_id
```

### 3.2 Update self_improve()

**File:** `controltower/directives.py`

**Changes:**
```python
def self_improve(self, description: str, prototype: bool = False) -> str:
    """
    Self-improvement flow with integrated orchestration.
    
    1. Launch DECISION swarm (strategic analysis)
    2. Library research (best practices)
    3. Lab prototype (if requested)
    4. Create execution plan (via planner)
    5. Route to building (via router)
    6. Monitor execution
    """
    
    # Step 1: Strategic analysis (existing)
    swarm_id = self._launch_decision_swarm(description)
    
    # Step 2: Research (existing)
    research_id = self._research_patterns(description)
    
    # Step 3: Prototype (existing, if requested)
    if prototype:
        experiment_id = self._prototype_in_lab(description)
    
    # Step 4: Create execution plan (NEW)
    from controltower.planner import create_plan
    plan = create_plan(
        ticket=description,
        context={
            "swarm_id": swarm_id,
            "research_id": research_id,
            "self_improvement": True
        }
    )
    
    # Step 5: Route to building (NEW)
    from controltower.router import WorkRouter
    router = WorkRouter()
    routing = router.route_work(description, plan.to_dict())
    
    # Step 6: Send and monitor
    self._send_and_monitor(routing, plan)
    
    return plan.id
```

---

## Phase 4: Simplify Kitchen

### 4.1 Update kitchen/orchestrator.py

**Remove these methods:**
- `route_ticket()` - moved to Control Tower
- `_detect_priority()` - moved to Control Tower
- `_load_stations()` - moved to Control Tower (for routing)
- `_load_priorities()` - moved to Control Tower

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
    
    Args:
        plan: Execution plan from Control Tower
        
    Returns:
        ticket_id: ID of created ticket
    """
    ticket = self.create_ticket(
        description=plan["goal"],
        priority=plan.get("priority", "P2")
    )
    
    # Store plan reference
    ticket.execution_plan_id = plan["plan_id"]
    ticket.phases = plan["phases"]
    ticket.thresholds = plan["thresholds"]
    ticket.save()
    
    # Report acceptance to Control Tower
    self._report_to_tower(ticket.id, "accepted")
    
    return ticket.id

def _report_to_tower(self, ticket_id: str, status: str, data: dict = None) -> None:
    """Report ticket status to Control Tower."""
    from postal import PostalService
    postal = PostalService()
    postal.send(
        source="kitchen",
        destination="controltower",
        work_item_id=ticket_id,
        payload={
            "ticket_id": ticket_id,
            "status": status,
            "data": data or {}
        }
    )
```

### 4.2 Update kitchen/PROTOCOL.md

**Changes:**
- Remove strategic planning sections
- Focus on tactical execution
- Document Control Tower integration
- Update workflow diagrams

---

## Phase 5: Update Postal Routes

### 5.1 Update postal/routes.py

**Changes:**
```python
ROUTES = {
    # Rename cityhall → controltower
    "controltower": {
        "accepts": ["request", "status_report", "escalation", "test_result"],
        "sends_to": ["kitchen", "testtrack", "repairshop", "library", "lab"],
        "priority": "high"
    },
    
    "kitchen": {
        "accepts": ["execution_plan", "ticket"],  # Added execution_plan
        "sends_to": ["controltower", "testtrack"],  # Changed cityhall → controltower
        "priority": "normal"
    },
    
    "testtrack": {
        "accepts": ["test_request"],
        "sends_to": ["controltower", "repairshop"],  # Changed cityhall → controltower
        "priority": "normal"
    },
    
    "repairshop": {
        "accepts": ["debug_case"],
        "sends_to": ["controltower", "kitchen"],  # Changed cityhall → controltower
        "priority": "high"
    },
    
    # ... other buildings ...
}
```

---

## Phase 6: Update Configuration

### 6.1 Create Control Tower Configs

**New files:**
```
controltower/config/
├── buildings.json          # Building capabilities
├── routing_rules.json      # Work routing patterns
├── escalation_policy.json  # Escalation rules
└── resource_limits.json    # Resource allocation
```

**buildings.json:**
```json
{
    "kitchen": {
        "capabilities": ["implement", "build", "create", "add"],
        "stations": ["builder", "researcher", "prep_worker", "integrator", "verifier"],
        "max_concurrent": 10,
        "cost_per_hour": 5.0
    },
    "testtrack": {
        "capabilities": ["test", "verify", "validate", "check"],
        "max_concurrent": 5,
        "cost_per_hour": 2.0
    },
    "repairshop": {
        "capabilities": ["fix", "debug", "repair", "diagnose"],
        "max_concurrent": 3,
        "cost_per_hour": 3.0
    },
    "library": {
        "capabilities": ["research", "document", "learn"],
        "max_concurrent": 2,
        "cost_per_hour": 1.0
    },
    "lab": {
        "capabilities": ["experiment", "prototype", "discover"],
        "max_concurrent": 2,
        "cost_per_hour": 2.0
    }
}
```

### 6.2 Migrate Data Directories

**Create new directories:**
```bash
mkdir -p ~/.autonomous/paradise-city/controltower/plans
mkdir -p ~/.autonomous/paradise-city/controltower/execution_plans
mkdir -p ~/.autonomous/paradise-city/controltower/config
```

**Migrate existing data:**
```bash
# Move City Hall data
mv ~/.autonomous/paradise-city/cityhall/* ~/.autonomous/paradise-city/controltower/

# Keep Kitchen execution data separate
# (tickets, passes, plates stay in Kitchen)
```

---

## Phase 7: Update Documentation

### 7.1 Update CLAUDE.md

**Changes:**
```markdown
# Paradise City - Multi-Agent Collaborative Infrastructure

## Architecture

12 buildings, each with a specific function:

| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Control Tower** | Strategic direction + tactical orchestration | `directives.py`, `planner.py`, `router.py` |
| **Kitchen** | Task execution | `orchestrator.py`, `daemon.py` |
| **Postal** | Cross-building message routing | `postal.py`, `routes.py` |
...
```

### 7.2 Update README.md

**Changes:**
- Replace "City Hall" with "Control Tower"
- Update command examples
- Update architecture diagrams

### 7.3 Update controltower/PROTOCOL.md

**Already created** - verify it's complete and accurate

---

## Phase 8: Update Tests

### 8.1 Update integration_test.py

**Changes:**
```python
# Update imports
from controltower.directives import DirectiveIssuer  # was cityhall
from controltower.decisions import DecisionEngine    # was cityhall

# Update test cases
def test_directive_flow():
    """Test Control Tower → Kitchen flow."""
    issuer = DirectiveIssuer()
    directive_id = issuer.issue(
        DirectiveType.IMPLEMENT,
        "kitchen",
        "Add feature X"
    )
    # ... verify execution plan created ...
    # ... verify routed to Kitchen ...
```

### 8.2 Update self_improve_test.py

**Changes:**
```python
from controltower.directives import DirectiveIssuer

def test_self_improve():
    """Test self-improvement flow through Control Tower."""
    issuer = DirectiveIssuer()
    directive_id = issuer.self_improve("Add logging")
    # ... verify swarm launched ...
    # ... verify plan created ...
    # ... verify routed correctly ...
```

---

## Phase 9: Migration Script

### 9.1 Create migration script

**File:** `scripts/migrate_to_controltower.py`

```python
#!/usr/bin/env python3
"""
Migrate City Hall → Control Tower

This script:
1. Renames cityhall/ → controltower/
2. Updates all imports
3. Migrates data directories
4. Updates configuration
"""

import os
import re
import shutil
from pathlib import Path

def migrate():
    print("Migrating City Hall → Control Tower...")
    
    # 1. Rename directory
    if Path("cityhall").exists():
        print("  Renaming cityhall/ → controltower/")
        shutil.move("cityhall", "controltower")
    
    # 2. Update imports in all Python files
    print("  Updating imports...")
    for py_file in Path(".").rglob("*.py"):
        content = py_file.read_text()
        updated = content.replace("from cityhall", "from controltower")
        updated = updated.replace("import cityhall", "import controltower")
        if updated != content:
            py_file.write_text(updated)
            print(f"    Updated {py_file}")
    
    # 3. Migrate data directories
    print("  Migrating data directories...")
    old_dir = Path.home() / ".autonomous" / "paradise-city" / "cityhall"
    new_dir = Path.home() / ".autonomous" / "paradise-city" / "controltower"
    if old_dir.exists():
        shutil.move(str(old_dir), str(new_dir))
        print(f"    Moved {old_dir} → {new_dir}")
    
    # 4. Update CLAUDE.md
    print("  Updating documentation...")
    claude_md = Path("CLAUDE.md")
    if claude_md.exists():
        content = claude_md.read_text()
        updated = content.replace("City Hall", "Control Tower")
        updated = updated.replace("cityhall", "controltower")
        claude_md.write_text(updated)
    
    print("✅ Migration complete!")

if __name__ == "__main__":
    migrate()
```

---

## Implementation Timeline

### Week 1: Rename & Consolidate
- Day 1: Run migration script (rename cityhall → controltower)
- Day 2: Move planning_loop.py → planner.py
- Day 3: Move supervisor.py → coordinator.py
- Day 4: Extract routing → router.py
- Day 5: Move escalation.py

### Week 2: Integration
- Day 1: Update directives.py to use orchestration layer
- Day 2: Update self_improve() flow
- Day 3: Simplify Kitchen orchestrator
- Day 4: Update Postal routes
- Day 5: Create Control Tower configs

### Week 3: Testing & Documentation
- Day 1-2: Update all tests
- Day 3: Update all documentation
- Day 4: Integration testing
- Day 5: Final verification

---

## Rollback Plan

If issues arise:

1. **Git revert** - all changes are in version control
2. **Data backup** - backup ~/.autonomous before migration
3. **Parallel operation** - keep old paths working during transition

---

## Success Criteria

- ✅ All `cityhall` references changed to `controltower`
- ✅ Strategic logic moved from Kitchen to Control Tower
- ✅ Kitchen simplified to pure execution
- ✅ All tests passing
- ✅ Documentation updated
- ✅ No broken imports or paths

---

**Status:** Ready to execute  
**Risk:** Low (mostly renaming + moving files)  
**Impact:** High (cleaner architecture, better metaphor)
