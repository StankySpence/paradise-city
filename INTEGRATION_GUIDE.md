# Paradise City - Integration Guide

**Purpose:** How buildings interact, data flows, and integration patterns
**Last Updated:** 2026-02-13

---

## Overview

Paradise City is a multi-building system where each building has a specific role. Buildings communicate via **Postal** (message routing) and coordinate through **Control Tower** (strategic orchestration).

---

## Core Data Flows

### 1. Self-Improvement Flow

```
Control Tower (directive) 
    ↓
Control Tower (plan + route)
    ↓
Factory (execute)
    ↓
Test Track (verify)
    ↓
Complete → Learning Loop
    ↓ (if fails)
Repair Shop (fix) → Test Track → Complete
```

**Key Files:**
- `controltower/directives.py` - Issue directives
- `controltower/planner.py` - Create execution plans
- `controltower/router.py` - Route work to buildings
- `factory/orchestrator.py` - Execute work
- `testtrack/testtrack.py` - Validate results
- `repairshop/repairshop.py` - Fix failures
- `infrastructure/learning.py` - Record outcomes

---

## 2. Research Flow

```
Control Tower (research directive)
    ↓
Library (question → research → notes → synthesis)
    ↓ (uses Port for LLM synthesis)
Port (route to LLM provider)
    ↓
Library (synthesis complete)
    ↓
Factory (implement findings)
```

**Key Files:**
- `library/library.py` - Research workflow
- `port/router.py` - LLM routing
- `infrastructure/briefing.py` - Context assembly

---

## 3. Discovery Flow

```
Lab (discover improvements)
    ↓
Lab (scan for issues: TODOs, security, performance)
    ↓
Factory (create tickets for improvements)
    ↓
Factory (execute fixes)
```

**Key Files:**
- `lab/lab.py` - Discovery system
- `lab/discovery.py` - Issue scanning
- `factory/orchestrator.py` - Ticket execution

---

## 4. Map Generation Flow

```
Building (cartographer scans structure)
    ↓
Building (generates map)
    ↓
Postal (sends map artifact)
    ↓
Museum (receives and catalogs)
    ↓
Museum (archives for future reference)
```

**Key Files:**
- `museum/cartographers/*.py` - Building cartographers
- `museum/curator.py` - Receives and catalogs
- `museum/archivist.py` - Storage and versioning
- `postal/postal.py` - Message routing

---

## 5. Swarm Lifecycle Flow (Claude Bridge)

```
SwarmEngine.run_swarm() or run_swarm_with_lifecycle()
    ↓
For each agent (parallel via asyncio.gather):
    ↓
PRE-SPAWN:
  Governor.request_spawn() → Budget gate
  Watchdog.register_spawn() → Orphan detection
  Charter injection → Agent identity scoping
    ↓
EXECUTE:
  "claude"        → Port API (force_cloud=True)
  "claude-native" → Claude Code CLI subprocess
  "ollama"        → OllamaAdapter (local, FREE)
    ↓
POST-SPAWN:
  Governor.record_spend() + record_token_usage()
  Watchdog.record_completion()
  TimeKeeper.record_completion()
  Customs.store_routing_outcome()
    ↓
LIFECYCLE (via run_swarm_with_lifecycle only):
  LifecycleOrchestrator.prepare_spawn()
  LifecycleOrchestrator.record_completion() →
    agent_registry, feedback, grid→trust,
    memory, FSRS-6 review, trajectory, shift_change
```

**Key Files:**
- `immigration/swarm_engine.py` - Swarm coordination + Claude bridge
- `factory/lifecycle.py` - Lifecycle orchestrator (7 subsystems)
- `port/client.py` - LLM transport (Anthropic SDK)
- `controltower/governor/governor.py` - Budget management
- `immigration/watchdog.py` - Orphan detection
- `customs/integration.py` - Routing outcome storage

---

## Embassy Adapter Conformance

All embassy adapters extend the `EmbassyAdapter` ABC (Abstract Base Class) defined in `embassy/base.py`. This ensures consistent behavior across all AI providers.

**Adapter Version:** 3.0 (Port Integration)

**Available Adapters:**
- `ollama` - Local models (FREE)
- `claude` - Anthropic Claude via Port
- `gemini` - Google Gemini via Port
- `cerebras` - Cerebras inference
- `grok` - xAI Grok
- `mlx` - Apple MLX
- `antigrav` - Experimental local inference
- `kiro` - Experimental custom provider

**Key Features:**
- Streaming support
- Tool/function calling
- Multimodal (text + images)
- Batch operations
- Governor cost tracking integration

**Usage Pattern:**
```python
from embassy.ollama.adapter import OllamaAdapter
from embassy.claude.adapter import ClaudeAdapter

# All adapters implement same interface
adapter = OllamaAdapter()
response = adapter.complete(prompt="analyze this code")

# Port handles routing and fallbacks
from port.client import PortClient
port = PortClient(prefer_local=True)
response = port.route_and_execute(task="synthesis", tier="balanced")
```

---

## Postal Grid Bridge

The Postal Grid Bridge (`postal/grid_bridge.py`) subscribes to Grid events and routes them to human-facing output channels (Slack, terminal, email).

**Purpose:** Bridge machine-to-machine (Grid) and machine-to-human (Postal) communication.

**Architecture:**
```
Grid Event (microsecond latency)
    ↓
PostalGridBridge (subscribe)
    ↓
Postal Service (route to humans)
    ↓
Slack / Email / Terminal
```

**Integration:**
```python
from postal.grid_bridge import PostalGridBridge

bridge = PostalGridBridge()
bridge.connect()  # Subscribes to Grid events

# Bridge automatically routes:
# - factory.ticket.completed → Slack notification
# - controltower.directive.failed → Email alert
# - governor.budget.exhausted → Terminal warning
```

**Key Topics:**
- `factory.ticket.*` - Ticket lifecycle events
- `controltower.directive.*` - Directive status changes
- `governor.budget.*` - Budget alerts
- `trust.level.*` - Trust level changes

---

## Street Sweeper Remediation

Street Sweeper includes an optional remediation framework for fixing detected issues.

**Components:**
- `remediation.py` - Base classes for remediation actions
- `checks/*.py` - Individual checks with remediation support

**Remediation Flow:**
```
Street Sweeper detects issue
    ↓
Check.suggest_remediation() → RemediationPlan
    ↓
User reviews plan (actions, reversibility, destructiveness)
    ↓
User approves/rejects
    ↓
Check.remediate() → RemediationResult
```

**Supported Remediations:**
- Orphaned files → Delete or archive
- Missing directories → Create with correct permissions
- Budget exhaustion → Reset or adjust limits
- Stale tickets → Archive or reactivate
- Import validation errors → Fix import paths
- Terminology inconsistencies → Update to canonical terms

**Safety Features:**
- All actions marked as reversible/destructive
- User approval required for destructive actions
- Backup/rollback support for reversible actions
- Dry-run mode available

**Usage:**
```bash
# Detect and remediate in one pass
python -m streetsweeper sweep standard --remediate

# Review plan before executing
python -m streetsweeper sweep standard --plan-only
python -m streetsweeper remediate --plan-id PLAN-123 --approve
```

---

## Building Integration Matrix

| Building | Sends To | Receives From | Communication Type |
|----------|----------|---------------|---------------------|
| **Control Tower** | All | All | Directives, plans, status queries |
| **Factory** | Test Track, Repair Shop, Control Tower | Control Tower, Postal | Work items, status updates |
| **Postal** | All | All | Handoffs, messages |
| **Test Track** | Factory, Repair Shop | Factory, Postal | Test results, failures |
| **Repair Shop** | Factory, Test Track | Factory, Test Track | Fixes, diagnostics |
| **Immigration** | Factory, Port, Customs | Control Tower, Factory | Agent assembly, swarm coordination, skill trees |
| **Port** | Immigration, Library | Immigration, Library | Model routing, LLM requests |
| **Library** | Factory, Lab | Control Tower, Port | Research synthesis |
| **Lab** | Factory | Library | Improvement discoveries |
| **Museum** | All (maps) | All (via Postal) | Map artifacts |
| **Infrastructure** | All (briefings) | All (status) | Briefings, dispatch board |
| **Locksmith** | All (credentials) | All (requests) | Credential access |

---

## Key Integration Points

### Postal Service

All cross-building communication uses Postal:

```python
from postal.postal import PostalService

postal = PostalService()
postal.send(
    source="factory",
    destination="testtrack",
    work_item_id="TKT-001",
    payload={"type": "test_request", "suite": "unit"},
    context={"priority": "normal"}
)
```

**Routes:** Defined in `postal/routes/routes.json`

### Control Tower Coordination

Control Tower orchestrates work across buildings:

```python
from controltower.directives import DirectiveIssuer
from controltower.planner import Planner
from controltower.router import Router

# Issue directive
directive = DirectiveIssuer()
dir_id = directive.issue("add feature X")

# Create plan
planner = Planner()
plan = planner.create_plan(dir_id)

# Route work
router = Router()
router.route_work(plan)
```

### Infrastructure Services

**Briefing Room:** Assembles context before work starts
```python
from infrastructure.briefing import BriefingAssembler

assembler = BriefingAssembler()
briefing = assembler.assemble(
    building="factory",
    work_item_id="TKT-001",
    context={"task": "implement feature"}
)
```

**Dispatch Board:** Aggregates city-wide work status
```python
from infrastructure.dispatch import DispatchBoard

board = DispatchBoard()
status = board.status()  # All active work across buildings
health = board.get_system_health()
```

**Learning Loop:** Records outcomes for improvement
```python
from infrastructure.learning import LearningLoop, Outcome

loop = LearningLoop()
outcome = Outcome(
    id="OUT-001",
    building="factory",
    work_item_id="TKT-001",
    success=True,
    context={},
    metrics={"duration_ms": 1000},
    timestamp=datetime.now(timezone.utc),
)
loop.record_outcome(outcome)
patterns = loop.identify_patterns()
recommendations = loop.generate_recommendations()
```

---

## Model Routing (Port)

Port routes AI model requests based on task complexity, sensitivity, and cost:

```python
from port.router import ModelRouter, SensitivityLevel

router = ModelRouter(prefer_local=True)

# Route to optimal provider
provider, model = router.route(
    task="analyze code complexity",
    sensitivity="internal"  # PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED
)

# Execute with automatic fallback
result = router.execute(
    task="synthesize research notes",
    sensitivity="internal"
)
```

**Sensitivity Rules:**
- **PUBLIC:** Any provider (cost-optimized)
- **INTERNAL:** Prefer local (Ollama), cloud OK
- **CONFIDENTIAL:** Local only (Ollama, Antigrav, Kiro)
- **RESTRICTED:** Local only + audit trail

---

## Data Paths

| Data Type | Location |
|-----------|----------|
| Decisions | `~/.autonomous/paradise-city/controltower/decisions/` |
| Directives | `~/.autonomous/paradise-city/controltower/directives/` |
| Projects DB | `~/.autonomous/paradise-city/controltower/projects.db` |
| Tickets | `~/.autonomous/factory/tickets/` |
| Research | `~/.autonomous/paradise-city/library/` |
| Outcomes | `~/.autonomous/paradise-city/infrastructure/outcomes.db` |
| Maps | `~/.autonomous/paradise-city/museum/archives/` |
| Credentials | `~/.keysmith/vault.db` (Locksmith) |

---

## Common Integration Patterns

### Pattern 1: Work Request → Execution → Verification

```python
# 1. Control Tower issues directive
directive_id = directives.issue("add logging")

# 2. Factory executes
factory.create_ticket(directive_id)
factory.route_ticket(ticket_id)

# 3. Test Track validates
testtrack.run_tests(ticket_id)

# 4. Learning Loop records
learning.record_outcome(Outcome(...))
```

### Pattern 2: Research → Implementation

```python
# 1. Library researches
project_id = library.question("best practices for X")
library.research(project_id)  # Uses MCP if available
synthesis = library.synthesize(project_id)  # Uses Port LLM if available

# 2. Factory implements
factory.create_ticket_from_research(project_id, synthesis)
```

### Pattern 3: Discovery → Fix

```python
# 1. Lab discovers issues
issues = lab.discover(project="my-project")

# 2. Factory creates tickets
for issue in issues:
    factory.create_ticket(issue)

# 3. Repair Shop fixes if needed
repairshop.intake(ticket_id)
repairshop.diagnose(ticket_id)
repairshop.recommend_fix(ticket_id)
```

---

## Error Handling and Escalation

### Escalation Flow

```
Building (error detected)
    ↓
Repair Shop (diagnose)
    ↓ (if critical)
Control Tower (escalate)
    ↓
Control Tower (replan or abort)
```

### Retry Logic

- Max retries: 3 (configurable)
- Exponential backoff
- After max: escalate to Repair Shop or Control Tower

---

## Testing Integration

### Integration Test Pattern

```python
def test_factory_to_testtrack():
    # Factory creates work
    ticket = factory.create_ticket("test task")
    
    # Postal routes to Test Track
    handoff = postal.send(
        source="factory",
        destination="testtrack",
        work_item_id=ticket.id
    )
    
    # Test Track receives and runs
    result = testtrack.run(handoff.work_item_id)
    
    # Verify result
    assert result.status == "passed"
```

---

## Performance Considerations

- **Postal:** Handoffs are async; use callbacks for responses
- **Port:** Provider selection cached; health checks periodic
- **Learning Loop:** Outcomes batched; patterns computed on-demand
- **Dispatch Board:** Scans are cached; refresh on demand

---

## Security Considerations

- **Credentials:** Always use Locksmith; never hardcode
- **Sensitivity:** Use appropriate Port sensitivity levels
- **Audit:** RESTRICTED operations logged via audit system
- **Isolation:** Buildings are independent; failures don't cascade

---

## Debugging Integration Issues

1. **Check Postal routes:** `postal/routes/routes.json`
2. **Check Dispatch Board:** `infrastructure/dispatch.py status --verbose`
3. **Check Learning Loop:** `infrastructure/learning.py patterns`
4. **Check Museum maps:** `museum/guide.py locate <component>`

---

## References

- **Building Protocols:** See each building's `PROTOCOL.md`
- **Standards:** `infrastructure/standards/` (code, docs, comms)
- **Architecture:** `CLAUDE.md` for high-level overview
- **Commands:** `CLAUDE.md` for CLI reference

---

**Last Updated:** 2026-02-13
