# Control Tower

**The Command Center of Paradise City**

Control Tower is the central orchestration hub for Paradise City, handling strategic decisions, tactical planning, work routing, and multi-agent coordination. It's where all work begins and where all escalations are resolved.

## Overview

Control Tower combines two critical functions:

1. **Strategic Layer** - High-level decisions, directives, and multi-agent swarms
2. **Orchestration Layer** - Planning, routing, coordination, and escalation management

Think of Control Tower as an air traffic control tower: it has visibility over all activity, makes routing decisions, coordinates multiple entities, and handles emergencies.

## Quick Start

### Issue a Directive

```bash
# Issue work to be done
python controltower/directives.py issue "implement user authentication"

# Check status
python controltower/directives.py status

# Complete when done
python controltower/directives.py complete DIR-001
```

### Route Work

```bash
# Determine where work should go
python controltower/router.py "add OAuth support"

# With priority
python controltower/router.py "fix critical bug" --priority P0
```

### Check Escalations

```bash
# View escalation rules
python controltower/escalation.py rules

# Check recent escalations
python controltower/escalation.py history
```

### Monitor Operations

```bash
# View real-time dashboard
python -m controltower.dashboard

# Check success metrics
python -m controltower.success_tracker report --hours 24

# Monitor for anomalies
python -m controltower.anomaly_monitor check

# View alerts
python -m controltower.monitoring alerts --limit 20
```

## Architecture

```
┌──────────────────────────────────────────────────────┐
│                  Control Tower                        │
│                                                       │
│  Strategic Layer:                                     │
│  ┌─────────────────────────────────────────────┐    │
│  │ • Directives  • Decisions  • Projects       │    │
│  │ • Swarms      • Registry                    │    │
│  └─────────────────────────────────────────────┘    │
│                                                       │
│  Orchestration Layer:                                │
│  ┌─────────────────────────────────────────────┐    │
│  │ • Planner     • Coordinator  • Router       │    │
│  │ • Escalation  • Execution Plans             │    │
│  └─────────────────────────────────────────────┘    │
│                                                       │
└───────────────────┬───────────────────────────────────┘
                    │ Execution Plans
                    ↓
            ┌───────────────┐
            │    Factory    │
            │   (Execution) │
            └───────────────┘
```

## Core Modules

### Strategic Layer

#### `directives.py`
Issues and tracks strategic directives. A directive is a high-level order that gets planned and routed to appropriate buildings.

**Key Functions:**
- `issue(description)` - Create new directive
- `status()` - Check all directive statuses
- `complete(directive_id)` - Mark directive complete
- `self_improve(description)` - Self-improvement flow

#### `decisions.py`
Records strategic decisions with context and rationale.

**Key Functions:**
- `record_decision()` - Log a decision
- `get_decision()` - Retrieve decision by ID
- `list_decisions()` - View all decisions

#### `projects.py`
Manages project registry and tracking.

**Key Functions:**
- `scan()` - Discover projects in workspace
- `list()` - Show all registered projects
- `status()` - Check project health

#### `swarms.py`
Launches multi-agent reasoning swarms for complex analysis.

**Swarm Profiles:**
- **AUDIT** - "What's wrong with this?"
- **IDEATION** - "What features should we add?"
- **DECISION** - "Should we do X or Y?"
- **POSTMORTEM** - "Why did this fail?"
- **STRATEGY** - "What's our competitive move?"
- **RISK** - "What could go wrong?"

#### `registry.py`
Maintains city-wide visibility of all work items.

### Orchestration Layer

#### `planner.py`
Implements 3-5 iteration planning loop. Creates execution plans through iterative refinement.

**Key Classes:**
- `ExecutionPlan` - Plan with iteration history
- `PlanIteration` - Single planning iteration
- `PlanStatus` - Plan lifecycle states

**Process:**
1. Create initial plan
2. Iterate 3-5 times
3. Review and refine
4. Approve when ready
5. Send to Factory

#### `coordinator.py`
Reviews plans and coordinates buildings.

**Key Functions:**
- `review_plan()` - Quality review of execution plans
- `coordinate_buildings()` - Determine building needs
- `allocate_resources()` - Estimate time/cost/tokens
- `coordinate_stations()` - Assign work to stations

#### `router.py`
Routes work to appropriate buildings and stations.

**Key Classes:**
- `WorkRouter` - Main routing engine
- `RoutingDecision` - Routing result with confidence
- `Priority` - P0 (FIRE) to P3 (Background)

**Routing Logic:**
- Pattern matching on work description
- Priority detection from keywords
- Dependency analysis
- Complexity estimation

#### `escalation.py`
Enforces escalation policy for threshold violations.

**Escalation Types:**
- `TIME_EXCEEDED` - Work taking too long
- `COST_EXCEEDED` - Budget overrun
- `TURNS_EXCEEDED` - Too many iterations
- `BLOCKED_TOO_LONG` - Stuck waiting
- `RETRIES_EXCEEDED` - Too many failures

**Escalation Actions:**
- `NOTIFY` - Log and alert
- `SPAWN_HELPER` - Add another worker
- `REASSIGN` - Move to different station
- `ESCALATE_HUMAN` - Require human review
- `ABORT` - Kill the work

#### `execution_plans.py`
Generates detailed execution plans for Factory.

**Key Classes:**
- `FactoryExecutionPlan` - Complete plan
- `PhaseDefinition` - Individual work phase
- `StationAssignment` - Station allocation
- `ThresholdConfig` - Execution limits
- `EscalationConfig` - Escalation rules

### Monitoring & Observability

#### `monitoring.py`
Comprehensive monitoring system for metrics, alerts, and anomaly detection.

**Key Classes:**
- `MetricsCollector` - Collects and stores metrics
- `AlertManager` - Threshold-based alerting
- `AnomalyDetector` - Statistical anomaly detection
- `ControlTowerMonitor` - Main monitoring interface

**Metrics Tracked:**
- Directive success/failure rates
- Plan iteration counts and generation times
- Routing decision times
- Escalation rates and patterns
- Factory execution times

#### `dashboard.py`
Real-time monitoring dashboard with visual indicators.

**Features:**
- Success metrics overview
- Recent alerts display
- Anomaly detection results
- System health indicators
- Auto-refresh capability

#### `success_tracker.py`
Detailed success metrics and quality scoring.

**Metrics:**
- Success rate calculation
- Escalation analysis
- Performance metrics
- Quality score (0-100)
- Trend tracking

#### `anomaly_monitor.py`
Continuous anomaly monitoring using statistical analysis.

**Features:**
- Real-time anomaly detection
- Pattern analysis
- Anomaly reporting
- Continuous monitoring mode

## Data Flow

### Directive → Execution

```
User Request
    ↓
Control Tower receives
    ↓
Strategic Analysis (optional swarm)
    ↓
Create Directive
    ↓
Planning Loop (3-5 iterations)
    ↓
Routing Decision
    ↓
Generate Execution Plan
    ↓
Send to Factory
    ↓
Factory Executes
    ↓
Status Reports back to Control Tower
```

### Escalation Handling

```
Factory detects violation
    ↓
Reports to Control Tower
    ↓
Control Tower evaluates policy
    ↓
Makes decision (continue/abort/route/escalate)
    ↓
Executes action
    ↓
Updates directive status
```

## Configuration

Control Tower uses JSON configuration files in `config/`:

### `buildings.json`
Defines building capabilities and capacities.

### `routing_rules.json`
Pattern-based routing rules for work distribution.

### `escalation_policy.json`
Thresholds and actions for escalation handling.

### `resource_limits.json`
Resource allocation limits and budgets.

## Directory Structure

### Code Structure
```
controltower/
├── __init__.py
├── PROTOCOL.md              # Detailed protocol documentation
├── README.md                # This file
├── ARCHITECTURE.md          # Architecture deep-dive
│
├── Strategic Layer
├── decisions.py
├── directives.py
├── projects.py
├── registry.py
├── swarms.py
├── notion_sync.py
│
├── Orchestration Layer
├── planner.py
├── coordinator.py
├── router.py
├── escalation.py
├── execution_plans.py
│
├── config/
│   ├── buildings.json
│   ├── routing_rules.json
│   ├── escalation_policy.json
│   └── resource_limits.json
│
├── swarms/
│   └── profiles/            # Swarm configurations
│
└── tests/
    ├── test_planner.py
    ├── test_coordinator.py
    ├── test_router.py
    ├── test_escalation.py
    └── test_execution_plans.py
```

### Runtime Structure
```
~/.autonomous/paradise-city/controltower/
├── registry.json            # All work items
├── ledger.md               # Unified command view
├── decisions/              # Decision records
├── directives/             # Directive tracking
├── projects.db             # Project registry
├── plans/                  # Execution plans
├── escalations/            # Escalation events
│   ├── notifications.log
│   ├── human_review/
│   ├── helper_requests/
│   ├── reassign_requests/
│   └── abort_requests/
├── swarms/
│   ├── sessions/           # Active swarms
│   └── history/            # Completed swarms
└── monitoring/             # Monitoring data
    ├── metrics.db          # Metrics database
    ├── alerts.jsonl        # Alert log
    ├── anomalies.jsonl     # Anomaly log
    └── performance.jsonl   # Performance log
```

## Integration

### With Factory
- **Sends:** Execution plans with detailed instructions
- **Receives:** Status updates, escalation requests, completion reports

### With Test Track
- **Sends:** Validation and testing directives
- **Receives:** Test results, quality reports

### With Repair Shop
- **Sends:** Debug and fix directives
- **Receives:** Diagnostic reports, fix confirmations

### With Postal
- **Uses:** Message routing between buildings
- **Provides:** Routing decisions and priorities

## Development

### Running Tests

```bash
# Run all Control Tower tests
pytest controltower/tests/

# Run specific module tests
pytest controltower/tests/test_planner.py
pytest controltower/tests/test_router.py
pytest controltower/tests/test_escalation.py
```

### Adding New Routing Rules

Edit `config/routing_rules.json`:

```json
{
  "patterns": [
    {
      "pattern": "your-pattern-here",
      "building": "target-building",
      "confidence": 0.9,
      "keywords": ["keyword1", "keyword2"]
    }
  ]
}
```

### Adding New Escalation Rules

Edit `config/escalation_policy.json`:

```json
{
  "your_threshold": {
    "action": "notify|abort|escalate_human",
    "threshold_multiplier": 1.5,
    "max_extensions": 2
  }
}
```

## Migration History

Control Tower was formerly known as "City Hall" and was renamed in Sprint 1 of the Control Tower Migration project. Sprint 2 moved orchestration logic from Factory to Control Tower, creating a clear separation between command (Control Tower) and execution (Factory).

**Key Changes:**
- Sprint 1: Renamed `cityhall/` → `controltower/`
- Sprint 2: Moved planning, routing, escalation from Factory
- Sprint 3: Integration and documentation (in progress)

## Knowledge Base

Control Tower includes a comprehensive knowledge base for migrations and operations:

- **[KNOWLEDGE_BASE_INDEX.md](KNOWLEDGE_BASE_INDEX.md)** - Central index for all knowledge resources
- **[MIGRATION_KNOWLEDGE_BASE.md](MIGRATION_KNOWLEDGE_BASE.md)** - Complete migration guide and patterns
- **[MIGRATION_QUICK_REFERENCE.md](MIGRATION_QUICK_REFERENCE.md)** - Quick lookup for common scenarios
- **[MIGRATION_GUIDE.md](MIGRATION_GUIDE.md)** - User-facing migration instructions
- **[TROUBLESHOOTING.md](TROUBLESHOOTING.md)** - Common issues and solutions

## See Also

- **[PROTOCOL.md](PROTOCOL.md)** - Detailed protocol and workflow documentation
- **[ARCHITECTURE.md](ARCHITECTURE.md)** - Architecture deep-dive and design decisions
- **[MONITORING.md](MONITORING.md)** - Monitoring system documentation
- **[API.md](API.md)** - Complete API reference
- **[Factory PROTOCOL.md](../factory/PROTOCOL.md)** - Factory execution protocol
- **[Postal README.md](../postal/README.md)** - Message routing system

## Support

For issues or questions:
1. Check the PROTOCOL.md for detailed workflows
2. Review ARCHITECTURE.md for design decisions
3. Check escalation logs in `~/.autonomous/paradise-city/controltower/escalations/`
4. Review directive status with `python controltower/directives.py status`

---

**Status:** Active - Sprint 2 complete, Sprint 3 in progress  
**Version:** 2.0 (Post-migration from City Hall)  
**Last Updated:** 2026-01-23
