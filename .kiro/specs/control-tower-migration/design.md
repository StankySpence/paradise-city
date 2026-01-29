# Control Tower Migration - Design

**Feature:** Control Tower Migration  
**Status:** Draft  
**Created:** 2026-01-23

---

## Architecture Overview

### Current State (Before Migration)

```
┌─────────────┐
│  City Hall  │ Strategic decisions, swarms, directives
└──────┬──────┘
       │ Directive
       ↓
┌─────────────┐
│   Kitchen   │ Planning (3-5 iter) + Routing + Escalation + Execution
└─────────────┘
```

**Problem:** Kitchen has both strategic (planning, routing, escalation) and tactical (execution) responsibilities.

### Target State (After Migration)

```
┌──────────────────┐
│ Control Tower    │ Strategic + Tactical Orchestration
│                  │
│ Strategic Layer: │
│ - Swarms         │
│ - Decisions      │
│ - Directives     │
│ - Projects       │
│                  │
│ Orchestration:   │
│ - Planner        │
│ - Coordinator    │
│ - Router         │
│ - Escalation     │
└────────┬─────────┘
         │ Execution Plan
         ↓
    ┌─────────┐
    │ Kitchen │ Pure Tactical Execution
    └─────────┘
```

**Solution:** Control Tower handles all command/coordination, Kitchen handles pure execution.

---

## Component Design

### Control Tower Structure

```
controltower/
├── __init__.py
├── PROTOCOL.md
│
├── Strategic Layer (from cityhall)
├── decisions.py          # Decision recording
├── directives.py         # Directive issuance
├── notion_sync.py        # External sync
├── projects.py           # Project registry
├── registry.py           # Work registry
├── swarms.py             # Multi-agent swarms
│
├── Orchestration Layer (from kitchen)
├── planner.py            # 3-5 iteration planning (from planning_loop.py)
├── coordinator.py        # Plan review (from supervisor.py)
├── router.py             # Work routing (from orchestrator.py)
├── escalation.py         # Policy enforcement (from kitchen/escalation.py)
│
├── Integration
├── execution_plans.py    # NEW: Execution plan generation
│
├── config/
│   ├── buildings.json         # Building capabilities
│   ├── routing_rules.json     # Routing patterns
│   ├── escalation_policy.json # Escalation rules
│   └── resource_limits.json   # Resource allocation
│
└── swarms/
    └── profiles/              # Swarm configurations
```

### Kitchen Structure (Simplified)

```
kitchen/
├── orchestrator.py       # SIMPLIFIED: ticket lifecycle only
├── stations/             # Unchanged
├── passes.py             # Unchanged
├── heat.py               # Unchanged
├── trust.py              # Unchanged
├── heartbeat.py          # Unchanged
└── config/
    ├── stations.json     # Station configs (no routing)
    ├── thresholds.json   # Execution thresholds
    └── trust.json        # Trust levels
```

---

## Data Flow Design

### Directive Flow (Control Tower → Kitchen)

```
1. User Request
   ↓
2. Control Tower receives request
   ↓
3. Strategic Analysis (optional)
   - Launch swarm for multi-perspective analysis
   - Record decision
   ↓
4. Create Directive
   - directives.py creates directive record
   ↓
5. Planning Loop (3-5 iterations)
   - planner.py creates execution plan
   - coordinator.py reviews plan
   - Iterate until approved
   ↓
6. Routing Decision
   - router.py determines target building(s)
   - Generates routing metadata
   ↓
7. Generate Execution Plan
   - execution_plans.py creates detailed plan
   - Includes: phases, stations, thresholds, escalation rules
   ↓
8. Send to Kitchen
   - Via Postal service
   - Kitchen receives execution plan
   ↓
9. Kitchen Execution
   - Creates ticket from plan
   - Executes according to plan
   - Reports status to Control Tower
```

### Status Reporting Flow (Kitchen → Control Tower)

```
1. Kitchen executes work
   ↓
2. Kitchen monitors thresholds
   ↓
3. Status Update
   - Kitchen sends status via Postal
   - Control Tower receives update
   ↓
4. Control Tower tracks progress
   - Updates directive status
   - Monitors for issues
   ↓
5. If threshold violated:
   - Kitchen reports to Control Tower
   - Control Tower applies escalation policy
   - Control Tower decides: continue, abort, or route to Repair Shop
```

### Escalation Flow

```
1. Kitchen detects threshold violation
   ↓
2. Kitchen reports to Control Tower
   ↓
3. Control Tower evaluates
   - Checks escalation policy
   - Considers context and history
   ↓
4. Control Tower decides:
   - CONTINUE: Extend thresholds, continue execution
   - ABORT: Stop work, mark as failed
   - ROUTE: Send to Repair Shop for debugging
   - ESCALATE: Notify user/system
   ↓
5. Control Tower executes decision
   - Sends command to Kitchen
   - Updates directive status
   - Logs decision
```

---

## Module Design

### 1. Planner (controltower/planner.py)

**Purpose:** 3-5 iteration planning loop

**Key Classes:**
```python
class ExecutionPlan:
    """Execution plan with iteration history."""
    id: str
    directive_id: str
    goal: str
    constraints: list[str]
    phases: list[dict]
    stations_needed: list[str]
    iterations: list[PlanIteration]
    current_iteration: int
    status: PlanStatus
    
    def add_iteration(self, changes: list[str]) -> PlanIteration
    def can_execute(self) -> bool
    def needs_more_iterations(self) -> bool
    def to_kitchen_format(self) -> dict
    def send_to_kitchen(self) -> None
```

**Key Functions:**
```python
def create_plan(directive: Directive) -> ExecutionPlan
def review_plan(plan: ExecutionPlan) -> dict
def fire_plan(plan: ExecutionPlan) -> bool
```

### 2. Coordinator (controltower/coordinator.py)

**Purpose:** Plan review and approval

**Key Classes:**
```python
class Coordinator:
    """Reviews plans and coordinates buildings."""
    
    def review_plan(self, plan: ExecutionPlan) -> ReviewDecision
    def coordinate_buildings(self, plan: ExecutionPlan) -> dict
    def allocate_resources(self, plan: ExecutionPlan) -> dict
    def approve_execution(self, plan: ExecutionPlan) -> bool
```

**Review Decision:**
```python
class ReviewDecision(Enum):
    APPROVE = "approve"      # Plan is ready
    ITERATE = "iterate"      # Needs more refinement
    REJECT = "reject"        # Plan is not viable
    ESCALATE = "escalate"    # Needs human review
```

### 3. Router (controltower/router.py)

**Purpose:** Route work to appropriate buildings

**Key Classes:**
```python
class WorkRouter:
    """Routes work to appropriate buildings."""
    
    def __init__(self):
        self.buildings = self._load_buildings()
        self.routing_rules = self._load_routing_rules()
    
    def route_work(self, description: str, context: dict) -> RoutingDecision
    def route_to_kitchen_station(self, work: dict) -> str
    def detect_priority(self, description: str) -> str
    def analyze_dependencies(self, work: dict) -> list[str]
```

**Routing Decision:**
```python
@dataclass
class RoutingDecision:
    primary_building: str           # "kitchen", "testtrack", etc.
    supporting_buildings: list[str] # Buildings that may be needed
    routing_reason: str             # Why this routing
    priority: str                   # P0-P3
    estimated_complexity: str       # "simple", "medium", "complex"
    dependencies: list[str]         # Other work items needed
```

### 4. Escalation (controltower/escalation.py)

**Purpose:** Enforce escalation policy

**Key Classes:**
```python
class EscalationEngine:
    """Enforces escalation policy."""
    
    def check_ticket(self, ticket: dict) -> list[Escalation]
    def check_threshold(self, ticket: dict, threshold_type: str) -> Optional[Escalation]
    def execute_action(self, ticket: dict, action: EscalationAction) -> None
    def escalate_to_system(self, issue: dict) -> None
```

**Escalation Actions:**
```python
class EscalationAction(Enum):
    NOTIFY = "notify"           # Alert Control Tower operator
    EXTEND = "extend"           # Extend thresholds
    ABORT = "abort"             # Stop work
    ROUTE_REPAIR = "route_repair"  # Send to Repair Shop
    ESCALATE_USER = "escalate_user"  # Notify user
```

### 5. Execution Plans (controltower/execution_plans.py)

**Purpose:** Generate detailed execution plans for Kitchen

**Key Classes:**
```python
@dataclass
class KitchenExecutionPlan:
    """Detailed execution plan for Kitchen."""
    plan_id: str
    directive_id: str
    goal: str
    phases: list[PhaseDefinition]
    station_assignments: list[StationAssignment]
    thresholds: ThresholdConfig
    escalation_rules: EscalationConfig
    success_criteria: list[str]
    
    def to_dict(self) -> dict
    def validate(self) -> bool
```

**Phase Definition:**
```python
@dataclass
class PhaseDefinition:
    name: str
    description: str
    station: str                    # Which kitchen station
    estimated_time_minutes: int
    estimated_cost_dollars: float
    success_criteria: list[str]
    dependencies: list[str]         # Other phases needed first
```

---

## Database Design

### Control Tower Databases

**No changes to existing databases:**
- `decisions.db` - Decision records (unchanged)
- `directives.db` - Directive tracking (unchanged)
- `projects.db` - Project registry (unchanged)

**New tables in directives.db:**
```sql
-- Execution plans linked to directives
CREATE TABLE execution_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id TEXT UNIQUE NOT NULL,
    directive_id TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    approved_at TEXT,
    sent_at TEXT,
    plan_data TEXT,  -- JSON
    FOREIGN KEY (directive_id) REFERENCES directives(directive_id)
);

-- Plan iterations
CREATE TABLE plan_iterations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id TEXT NOT NULL,
    iteration_number INTEGER NOT NULL,
    changes TEXT,  -- JSON array
    reviewer_notes TEXT,
    approved BOOLEAN DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (plan_id) REFERENCES execution_plans(plan_id)
);
```

### Kitchen Database

**No changes needed** - Kitchen continues using existing ticket storage (JSON files).

---

## Configuration Design

### buildings.json

```json
{
    "kitchen": {
        "capabilities": ["implement", "build", "create", "add", "modify"],
        "stations": ["builder", "researcher", "prep_worker", "integrator", "verifier"],
        "max_concurrent_tickets": 10,
        "cost_per_hour": 5.0,
        "accepts_execution_plans": true
    },
    "testtrack": {
        "capabilities": ["test", "verify", "validate", "check"],
        "max_concurrent_tests": 5,
        "cost_per_hour": 2.0,
        "accepts_execution_plans": false
    },
    "repairshop": {
        "capabilities": ["fix", "debug", "repair", "diagnose"],
        "max_concurrent_cases": 3,
        "cost_per_hour": 3.0,
        "accepts_execution_plans": false
    }
}
```

### routing_rules.json

```json
{
    "patterns": [
        {
            "pattern": "implement|add|create|build",
            "building": "kitchen",
            "confidence": 0.9,
            "keywords": ["feature", "functionality", "component"]
        },
        {
            "pattern": "test|verify|validate",
            "building": "testtrack",
            "confidence": 0.9,
            "keywords": ["test", "spec", "validation"]
        },
        {
            "pattern": "fix|debug|repair",
            "building": "repairshop",
            "confidence": 0.9,
            "keywords": ["bug", "error", "issue"]
        },
        {
            "pattern": "research|learn|document",
            "building": "library",
            "confidence": 0.8,
            "keywords": ["research", "documentation", "learning"]
        }
    ],
    "default_building": "kitchen",
    "multi_building_keywords": ["integrate", "end-to-end", "full-stack"]
}
```

### escalation_policy.json

```json
{
    "time_exceeded": {
        "action": "notify",
        "threshold_multiplier": 1.5,
        "max_extensions": 2
    },
    "cost_exceeded": {
        "action": "abort",
        "threshold_multiplier": 2.0,
        "notify_user": true
    },
    "turns_exceeded": {
        "action": "route_repair",
        "threshold_multiplier": 1.5,
        "max_retries": 3
    },
    "quality_failed": {
        "action": "route_repair",
        "max_retries": 3
    },
    "blocked_too_long": {
        "action": "escalate_user",
        "threshold_minutes": 5
    },
    "deadlock_detected": {
        "action": "abort",
        "notify_user": true
    }
}
```

---

## API Design

### Control Tower → Kitchen Interface

**Send Execution Plan:**
```python
# Via Postal
postal.send(
    source="controltower",
    destination="kitchen",
    work_item_id=plan_id,
    payload={
        "type": "execution_plan",
        "plan": {
            "plan_id": "PLAN-001",
            "directive_id": "DIR-001",
            "goal": "Implement OAuth",
            "phases": [...],
            "thresholds": {...},
            "escalation_rules": {...}
        }
    },
    priority="urgent"  # if P0/P1
)
```

**Kitchen Response:**
```python
# Via Postal
postal.send(
    source="kitchen",
    destination="controltower",
    work_item_id=plan_id,
    payload={
        "type": "plan_accepted",
        "plan_id": "PLAN-001",
        "ticket_id": "TICKET-001",
        "status": "accepted"
    }
)
```

### Kitchen → Control Tower Interface

**Status Update:**
```python
postal.send(
    source="kitchen",
    destination="controltower",
    work_item_id=ticket_id,
    payload={
        "type": "status_update",
        "ticket_id": "TICKET-001",
        "plan_id": "PLAN-001",
        "status": "in_progress",
        "progress": {
            "current_phase": 2,
            "total_phases": 5,
            "elapsed_minutes": 5,
            "cost_so_far": 0.15
        }
    }
)
```

**Escalation Request:**
```python
postal.send(
    source="kitchen",
    destination="controltower",
    work_item_id=ticket_id,
    payload={
        "type": "escalation",
        "ticket_id": "TICKET-001",
        "plan_id": "PLAN-001",
        "violation_type": "time_exceeded",
        "details": {
            "threshold": 10,
            "actual": 12,
            "reason": "Complex implementation"
        }
    }
)
```

---

## Migration Strategy

### Phase 1: Rename (Week 1, Sprint 1)
1. Run migration script
2. Rename cityhall → controltower
3. Update all imports
4. Migrate data directories
5. Verify no broken references

### Phase 2: Move Strategic Logic (Week 2, Sprint 2)
1. Move planning_loop.py → planner.py
2. Move supervisor.py → coordinator.py
3. Extract routing → router.py
4. Move escalation.py
5. Create execution_plans.py

### Phase 3: Integration (Week 2-3, Sprint 2-3)
1. Update directives.py to use orchestration
2. Update self_improve() flow
3. Simplify Kitchen orchestrator
4. Update Postal routes
5. Create Control Tower configs

### Phase 4: Testing (Week 3, Sprint 3)
1. Update integration tests
2. Create Control Tower tests
3. Update Kitchen tests
4. End-to-end testing
5. Performance testing

---

## Testing Strategy

### Unit Tests
- Test each Control Tower module independently
- Test Kitchen's new interface
- Test execution plan generation
- Test routing decisions
- Test escalation policy

### Integration Tests
- Test Control Tower → Kitchen flow
- Test Kitchen → Control Tower reporting
- Test escalation flow
- Test multi-building coordination
- Test Postal routing

### End-to-End Tests
- Test full directive flow
- Test self-improvement flow
- Test error handling
- Test rollback scenarios

---

## Rollback Plan

### If Migration Fails

1. **Stop immediately**
2. **Restore from backup:**
   ```bash
   rm -rf controltower/
   mv cityhall.backup/ cityhall/
   mv ~/.autonomous/paradise-city/controltower.backup ~/.autonomous/paradise-city/cityhall
   ```
3. **Revert code changes:**
   ```bash
   git reset --hard HEAD
   ```
4. **Verify system works**
5. **Analyze failure**
6. **Fix issues**
7. **Retry migration**

---

## Performance Considerations

### Expected Performance
- Migration script: < 5 minutes
- Planning loop: < 30 seconds per plan
- Routing decision: < 1 second
- Execution plan generation: < 5 seconds
- Status update processing: < 1 second

### Optimization Opportunities
- Cache routing decisions
- Parallel plan iterations
- Async status updates
- Database indexing

---

## Security Considerations

### Data Security
- Maintain existing database encryption
- Secure Postal message passing
- Audit trail for all decisions
- Access control for Control Tower operations

### Operational Security
- Backup before migration
- Verify data integrity
- Monitor for anomalies
- Rollback capability

---

## Monitoring and Observability

### Metrics to Track
- Migration success rate
- Planning loop iterations
- Routing accuracy
- Escalation frequency
- Kitchen execution time
- Control Tower response time

### Logging
- All directive issuance
- All plan creation
- All routing decisions
- All escalations
- All status updates

---

**Status:** Ready for Task Breakdown  
**Next Step:** Create tasks.md with detailed sprint tasks
