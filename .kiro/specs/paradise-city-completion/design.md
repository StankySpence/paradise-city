# Paradise City Completion - Design

**Feature:** Complete all outstanding Paradise City building implementations
**Status:** In Progress (Phase 1 Complete)
**Created:** 2026-01-23
**Last Updated:** 2026-01-23

---

## Architecture Overview

### Current State

Paradise City has 12 buildings with varying completion levels:

```
✅ COMPLETE (Active):
- Control Tower (strategic orchestration)
- Kitchen (tactical execution)
- Postal (message routing)
- Infrastructure (briefing, dispatch - Phase 1 complete)
- Lab (fully implemented, 55 tests passing)
- Repair Shop (fully implemented, 55 tests passing)

⚠️ PARTIAL (Draft/Active):
- Academy (35/80 modes, needs completion)
- Port (Ollama only, Gemini/Claude NotImplementedError)
- Museum (cartographer pattern incomplete)
- Library (research skill integration missing)
- Test Track (functional but needs validation)

❌ NOT IMPLEMENTED:
- Locksmith (Phase 1 only, needs 2-6) — **UPDATE:** Phases 4-6 complete (approval, sync, integration)

✅ COMPLETE:
- Art Studio (Mermaid + ASCII diagrams, Museum integration)
```

### Phase 1 Completion Summary

**Completed Components:**
- `infrastructure/briefing.py` - BriefingAssembler with BriefingPacket (32 tests passing)
- `infrastructure/dispatch.py` - DispatchBoard with WorkItem aggregation (48 tests passing)
- `lab/lab.py` - Full discovery implementation (55 tests passing)
- `repairshop/repairshop.py` - Full metrics implementation (55 tests passing)

**Design Decisions Made:**
1. BriefingPacket uses dataclass with token budgeting via `_apply_token_budget()`
2. DispatchBoard scans buildings via `_scan_*` methods for each building type
3. Lab discovery uses `_scan_for_*` pattern for different issue types
4. RepairShop metrics integrated into `metrics()` method

### Target State

All 12 buildings fully operational with "Active" status:

```
┌──────────────────────────────────────────────────────────┐
│                    PARADISE CITY                         │
│                                                          │
│  Strategic Layer:                                        │
│  ┌─────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ Control     │  │ Academy      │  │ Infrastructure│  │
│  │ Tower       │  │ (80 modes)   │  │ (briefing,   │  │
│  │             │  │              │  │  dispatch)   │  │
│  └─────────────┘  └──────────────┘  └──────────────┘  │
│                                                          │
│  Execution Layer:                                        │
│  ┌─────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ Kitchen     │  │ Test Track   │  │ Repair Shop  │  │
│  │ (execute)   │  │ (validate)   │  │ (diagnose)   │  │
│  └─────────────┘  └──────────────┘  └──────────────┘  │
│                                                          │
│  Knowledge Layer:                                        │
│  ┌─────────────┐  │  Museum      │  ┌──────────────┐  │
│  │ Library     │  │ (maps,       │  │ Lab          │  │
│  │ (research)  │  │  artifacts)  │  │ (discovery)  │  │
│  └─────────────┘  └──────────────┘  └──────────────┘  │
│                                                          │
│  Integration Layer:                                      │
│  ┌─────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ Port        │  │ Postal       │  │ Locksmith    │  │
│  │ (AI APIs)   │  │ (routing)    │  │ (secrets)    │  │
│  └─────────────┘  └──────────────┘  └──────────────┘  │
└──────────────────────────────────────────────────────────┘
```

---

## Component Design

### Epic 1: Infrastructure Building

**Purpose:** Central services for all buildings

**Structure:**
```
infrastructure/
├── __init__.py
├── PROTOCOL.md
├── briefing.py          # Context assembly
├── dispatch.py          # Work aggregation
├── templates/           # Agent templates
│   ├── debugger.md
│   ├── implementer.md
│   ├── researcher.md
│   └── reviewer.md
└── standards/           # NEW
    ├── code.md
    ├── docs.md
    └── comms.md
```

#### 1.1 Briefing Room (briefing.py) ✅ COMPLETE

**Status:** Implemented as BriefingAssembler with 32 tests passing

**Implemented Classes:**
```python
@dataclass
class BriefingPacket:
    """Assembled context for agent execution."""
    agent_type: str
    task_description: str
    building_context: dict
    standards: list[str]
    relevant_files: list[str]
    token_count: int
    priority_score: float
    
    def to_prompt(self) -> str:
        """Convert to agent prompt."""

class BriefingAssembler:
    """Assembles context packets for agents."""
    
    def __init__(self):
        self.standards_dir = Path(__file__).parent / "standards"
        self.templates_dir = Path(__file__).parent / "templates"
    
    def assemble(
        self,
        agent_type: str,
        task: dict,
        max_tokens: int = 4000
    ) -> BriefingPacket:
        """Assemble context packet for agent."""
    
    def _get_building_state(self, building: str) -> dict:
        """Get current building state."""
    
    def _apply_token_budget(self, items: list, max_tokens: int) -> list:
        """Apply token budget to context items."""
```

**Design Decision:** Renamed from `BriefingRoom` to `BriefingAssembler` for clarity. Uses `_apply_token_budget()` instead of `_prioritize_context()` to better describe the token management functionality.

#### 1.2 Dispatch Board (dispatch.py) ✅ COMPLETE

**Status:** Implemented with 48 tests passing

**Implemented Classes:**
```python
@dataclass
class WorkItem:
    """Unified work item across buildings."""
    id: str
    building: str
    type: str  # "ticket", "test", "case", "note", "improvement"
    status: str
    priority: str
    created_at: datetime
    updated_at: datetime
    metadata: dict

class DispatchBoard:
    """Aggregates work from all buildings."""
    
    def __init__(self):
        self.buildings = {
            "kitchen": self._scan_kitchen,
            "testtrack": self._scan_testtrack,
            "repairshop": self._scan_repairshop,
            "lab": self._scan_lab,
            "library": self._scan_library
        }
    
    def get_all_work(self) -> list[WorkItem]:
        """Get all active work city-wide."""
    
    def get_work_by_building(self, building: str) -> list[WorkItem]:
        """Get work for specific building."""
    
    def get_work_by_status(self, status: str) -> list[WorkItem]:
        """Get work by status."""
    
    def status(self) -> dict:
        """Get overall system health metrics."""
```

**Design Decision:** Uses `_scan_*` method pattern for building queries, allowing easy extension for new buildings. The `status()` method replaces `get_system_health()` for consistency with other buildings.

#### 1.3 Standards Office

**Standards Documents:**

**code.md:**
- Python style guide (PEP 8, type hints, docstrings)
- Error handling patterns
- Testing requirements
- Performance guidelines

**docs.md:**
- PROTOCOL.md format
- README structure
- API documentation format
- Comment standards

**comms.md:**
- Postal message format
- Status update format
- Error reporting format
- Log message format

#### 1.4 Learning Loop

**Key Classes:**
```python
@dataclass
class Outcome:
    """Recorded outcome for learning."""
    id: str
    building: str
    work_item_id: str
    success: bool
    context: dict
    metrics: dict
    timestamp: datetime
    root_cause: Optional[str] = None

class LearningLoop:
    """Records outcomes and generates insights."""
    
    def record_outcome(self, outcome: Outcome) -> None:
        """Record an outcome."""
        pass
    
    def identify_patterns(self, building: str = None) -> list[dict]:
        """Identify patterns in outcomes."""
        pass
    
    def generate_recommendations(self) -> list[str]:
        """Generate improvement recommendations."""
        pass
```

---

### Epic 2: Complete Truncated Implementations

#### 2.1 Lab Improvement Discovery ✅ COMPLETE

**Status:** Fully implemented with 55 tests passing

**Implemented Methods:**
```python
class Lab:
    def discover(self, project_path: Path) -> list[dict]:
        """Main discovery entry point - orchestrates all scanners."""
        
    def _scan_for_dx_issues(self, project_path: Path) -> list[dict]:
        """Scan for developer experience issues."""
        
    def _scan_for_todos(self, project_path: Path) -> list[dict]:
        """Scan for TODO/FIXME comments (code smells)."""
        
    def _scan_for_security(self, project_path: Path) -> list[dict]:
        """Scan for security issues."""
```

**Design Decision:** The Lab uses a unified `discover()` method that orchestrates individual `_scan_for_*` methods, providing a cleaner API than separate public methods.

#### 2.2 Repair Shop Metrics ✅ COMPLETE

**Status:** Fully implemented with 55 tests passing

**Implemented Methods:**
```python
class RepairShop:
    def metrics(self) -> dict:
        """Calculate diagnostic metrics including:
        - total_cases
        - resolved_cases  
        - resolution_rate
        - avg_time_to_resolution
        - pattern_effectiveness
        """
        
    def status(self) -> dict:
        """Get current repair shop status and health."""
```

**Design Decision:** Metrics are consolidated into a single `metrics()` method rather than separate tracking methods, simplifying the API and reducing database queries.

---

### Epic 3: Academy Expansion

**Current State:** 35/80 modes defined in modes.json

**Target:** All 80 modes from NTM taxonomy

#### 3.1 Mode Catalog Structure

**Mode Definition:**
```json
{
  "id": "mode_001",
  "name": "Analytical Reasoning",
  "cluster": "analytical",
  "tier": 1,
  "keywords": ["analyze", "break down", "examine", "investigate"],
  "preamble_file": "analytical_reasoning.md",
  "description": "Break down complex problems into components"
}
```

**80 Modes by Cluster:**
- Analytical (10 modes): reasoning, decomposition, root cause
- Creative (10 modes): brainstorming, ideation, innovation
- Strategic (10 modes): planning, decision-making, prioritization
- Tactical (10 modes): execution, implementation, optimization
- Collaborative (10 modes): coordination, communication, facilitation
- Reflective (10 modes): retrospection, learning, improvement
- Diagnostic (10 modes): debugging, troubleshooting, investigation
- Synthesis (10 modes): integration, consolidation, summarization

#### 3.2 Preamble System

**Structure:**
```
academy/
├── catalog/
│   └── modes.json (80 modes)
└── preambles/
    ├── analytical_reasoning.md
    ├── creative_brainstorming.md
    ├── strategic_planning.md
    └── ... (80 total)
```

**Preamble Template:**
```markdown
# {Mode Name}

## Objective
{What this mode achieves}

## Thinking Patterns
- {Pattern 1}
- {Pattern 2}
- {Pattern 3}

## When to Use
{Situations where this mode is effective}

## Example Application
{Concrete example}
```

---

### Epic 4: Port Provider Implementation

**Current State:** Only Ollama implemented, Gemini/Claude raise NotImplementedError

#### 4.1 Embassy Pattern

**Structure:**
```
port/
├── embassies/
│   ├── __init__.py
│   ├── ollama/
│   │   ├── __init__.py
│   │   └── adapter.py (✅ complete)
│   ├── gemini/
│   │   ├── __init__.py
│   │   └── adapter.py (❌ NotImplementedError)
│   ├── claude/
│   │   ├── __init__.py
│   │   └── adapter.py (❌ NotImplementedError)
│   ├── antigrav/
│   │   ├── __init__.py
│   │   └── adapter.py (❌ not created)
│   └── kiro/
│       ├── __init__.py
│       └── adapter.py (❌ not created)
└── router.py
```

**Base Embassy Interface:**
```python
class EmbassyAdapter(ABC):
    """Base class for AI provider adapters."""
    
    @abstractmethod
    def execute(self, task: dict) -> dict:
        """Execute task via provider."""
        pass
    
    @abstractmethod
    def get_models(self) -> list[str]:
        """Get available models."""
        pass
    
    @abstractmethod
    def estimate_cost(self, task: dict) -> float:
        """Estimate task cost."""
        pass
    
    @abstractmethod
    def health_check(self) -> bool:
        """Check provider health."""
        pass
```

#### 4.2 Gemini Implementation

**Key Classes:**
```python
class GeminiAdapter(EmbassyAdapter):
    """Google Gemini API adapter."""
    
    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY")
        self.models = {
            "gemini-flash": {"cost_per_1k": 0.0001, "speed": "fast"},
            "gemini-pro": {"cost_per_1k": 0.0005, "speed": "medium"}
        }
    
    def execute(self, task: dict) -> dict:
        """Execute via Gemini API."""
        model = task.get("model", "gemini-flash")
        # Implementation using google.generativeai
        pass
    
    def get_models(self) -> list[str]:
        return list(self.models.keys())
    
    def estimate_cost(self, task: dict) -> float:
        tokens = self._estimate_tokens(task)
        model = task.get("model", "gemini-flash")
        return (tokens / 1000) * self.models[model]["cost_per_1k"]
```

#### 4.3 Claude Implementation

**Key Classes:**
```python
class ClaudeAdapter(EmbassyAdapter):
    """Anthropic Claude API adapter."""
    
    def __init__(self):
        self.api_key = os.getenv("ANTHROPIC_API_KEY")
        self.models = {
            "claude-haiku": {"cost_per_1k": 0.0008, "speed": "fast"},
            "claude-sonnet": {"cost_per_1k": 0.003, "speed": "medium"},
            "claude-opus": {"cost_per_1k": 0.015, "speed": "slow"}
        }
    
    def execute(self, task: dict) -> dict:
        """Execute via Claude API with streaming."""
        model = task.get("model", "claude-sonnet")
        # Implementation using anthropic SDK
        pass
```

---

### Epic 5: Museum Cartographer System

**Purpose:** Automated architectural documentation

#### 5.1 Cartographer Base Class

**Structure:**
```
museum/
├── __init__.py
├── cartographer_base.py (✅ exists, needs completion)
├── curator.py
├── archivist.py
├── guide.py (❌ needs creation)
└── cartographers/
    ├── __init__.py
    ├── postal_cartographer.py
    ├── testtrack_cartographer.py
    ├── repairshop_cartographer.py
    ├── library_cartographer.py
    ├── lab_cartographer.py
    ├── academy_cartographer.py
    └── port_cartographer.py
```

**Base Class:**
```python
class CartographerBase(ABC):
    """Base class for building cartographers."""
    
    def __init__(self, building_name: str):
        self.building_name = building_name
        self.building_path = Path(__file__).parent.parent / building_name
    
    @abstractmethod
    def scan(self) -> dict:
        """Scan building structure."""
        pass
    
    @abstractmethod
    def map(self) -> str:
        """Generate building map."""
        pass
    
    def diagram(self) -> str:
        """Generate ASCII diagram."""
        # Default implementation
        pass
    
    def send_to_museum(self) -> None:
        """Send map to Museum via Postal."""
        from postal.postal import Postal
        postal = Postal()
        postal.send(
            source=self.building_name,
            destination="museum",
            work_item_id=f"map-{self.building_name}",
            payload={"type": "map", "content": self.map()}
        )
```

#### 5.2 Museum Guide

**Key Classes:**
```python
class MuseumGuide:
    """Navigate Paradise City architecture."""
    
    def __init__(self):
        self.museum_path = Path(__file__).parent
        self.artifacts_path = self.museum_path / "artifacts"
    
    def city_map(self) -> str:
        """Generate full city map."""
        buildings = self._load_all_maps()
        return self._render_city_map(buildings)
    
    def locate(self, component: str) -> list[dict]:
        """Find component across buildings."""
        results = []
        for building in self._get_buildings():
            if self._component_in_building(component, building):
                results.append({
                    "building": building,
                    "location": self._get_location(component, building)
                })
        return results
    
    def path(self, from_building: str, to_building: str) -> list[str]:
        """Show communication path between buildings."""
        # Uses Postal routes
        pass
```

---

### Epic 6: Library Research Integration

**Current State:** Research skill exists but doesn't invoke external tools

#### 6.1 Research Skill Enhancement

**Key Changes:**
```python
class Library:
    def research(self, topic: str, depth: str = "standard") -> dict:
        """Enhanced research with MCP integration."""
        
        # Try MCP tools first
        if self._has_mcp_tools():
            results = self._research_via_mcp(topic, depth)
        else:
            # Fallback to manual research
            results = self._manual_research(topic)
        
        # Auto-add to project
        if results:
            self._add_research_note(topic, results)
        
        return results
    
    def _research_via_mcp(self, topic: str, depth: str) -> dict:
        """Research using MCP tools."""
        # Try Perplexity, Nia, or Firecrawl
        pass
```

#### 6.2 Synthesis Enhancement

**Key Changes:**
```python
class Library:
    def synthesize(self, project_id: str) -> str:
        """Enhanced synthesis with LLM."""
        
        notes = self._load_project_notes(project_id)
        
        # Try LLM synthesis
        if self._has_llm_access():
            synthesis = self._llm_synthesize(notes)
        else:
            # Fallback to concatenation
            synthesis = self._simple_synthesize(notes)
        
        return synthesis
    
    def _llm_synthesize(self, notes: list[dict]) -> str:
        """Use LLM to synthesize notes."""
        prompt = self._build_synthesis_prompt(notes)
        # Call Port for LLM execution
        from port.router import PortRouter
        router = PortRouter()
        result = router.route_task({
            "type": "synthesis",
            "prompt": prompt,
            "model": "gemini-flash"  # Low cost for synthesis
        })
        return result["output"]
```

---

### Epic 7: Locksmith Phases 2-6

**Current State:** Phase 1 complete (basic vault)

**Target:** Phases 2-6 (intelligence, HUD, approval, sync, integration)

#### 7.1 Phase 2 - Intelligence Layer

**Structure:**
```rust
// locksmith/src/intelligence/
mod usage_tracker;
mod anomaly_detector;
mod health_checker;
mod rotation_advisor;

pub struct IntelligenceLayer {
    usage_tracker: UsageTracker,
    anomaly_detector: AnomalyDetector,
    health_checker: HealthChecker,
    rotation_advisor: RotationAdvisor,
}

impl IntelligenceLayer {
    pub fn track_usage(&mut self, credential_id: &str) -> Result<()> {
        // Track credential usage patterns
    }
    
    pub fn detect_anomalies(&self) -> Vec<Anomaly> {
        // Detect unusual access patterns
    }
    
    pub fn check_health(&self) -> HealthReport {
        // Check credential validity
    }
    
    pub fn recommend_rotation(&self) -> Vec<Recommendation> {
        // Recommend credential rotation
    }
}
```

#### 7.2 Phase 3 - HUD Integration

**Structure:**
```rust
// locksmith/src/hud/
mod status_bar;
mod quick_actions;
mod notifications;

pub struct HUD {
    status_bar: StatusBar,
    quick_actions: QuickActions,
    notifications: NotificationManager,
}

impl HUD {
    pub fn show_status(&self) -> String {
        // Show credential health in status bar
    }
    
    pub fn register_quick_actions(&mut self) {
        // Register quick access commands
    }
    
    pub fn notify_expiring(&self, days: u32) {
        // Notify about expiring credentials
    }
}
```

#### 7.3 Phase 4 - Approval Flows

**Security Tiers:**
```rust
pub enum SecurityTier {
    Bronze,   // Basic password
    Silver,   // Password + biometric
    Gold,     // Password + biometric + 2FA
    Platinum, // Password + biometric + 2FA + hardware key
}

pub struct ApprovalFlow {
    tier: SecurityTier,
    approvers: Vec<String>,
}

impl ApprovalFlow {
    pub fn require_approval(&self, operation: &str) -> Result<()> {
        match self.tier {
            SecurityTier::Bronze => Ok(()),
            SecurityTier::Silver => self.require_biometric(),
            SecurityTier::Gold => self.require_2fa(),
            SecurityTier::Platinum => self.require_hardware_key(),
        }
    }
}
```

#### 7.4 Phase 5 - Multi-Device Sync

**Structure:**
```rust
// locksmith/src/sync/
mod protocol;
mod encryption;
mod conflict_resolution;
mod device_trust;

pub struct SyncEngine {
    protocol: SyncProtocol,
    encryption: E2EEncryption,
    conflict_resolver: ConflictResolver,
    device_manager: DeviceTrustManager,
}

impl SyncEngine {
    pub fn sync_to_device(&mut self, device_id: &str) -> Result<()> {
        // Sync credentials to device
    }
    
    pub fn resolve_conflicts(&mut self) -> Result<()> {
        // Resolve concurrent changes
    }
    
    pub fn trust_device(&mut self, device_id: &str) -> Result<()> {
        // Add device to trust list
    }
}
```

#### 7.5 Phase 6 - Ecosystem Integration

**Integration Points:**
```rust
// locksmith/src/integration/
mod controltower;
mod kitchen;
mod port;
mod library;

pub struct EcosystemIntegration {
    buildings: HashMap<String, BuildingAdapter>,
}

impl EcosystemIntegration {
    pub fn authenticate_agent(&self, agent_id: &str) -> Result<Token> {
        // Authenticate agent via Locksmith
    }
    
    pub fn audit_access(&self, credential_id: &str) -> Vec<AccessLog> {
        // Get audit trail for credential
    }
    
    pub fn integrate_with_controltower(&mut self) -> Result<()> {
        // Integrate with Control Tower monitoring
    }
}
```

---

### Epic 8: Status Updates and Documentation

#### 8.1 Building Status Updates

**PROTOCOL.md Updates:**
```markdown
## Status

**Current Status:** Active
**Last Updated:** 2026-01-23
**Completion:** 100%

## Capabilities
- [List of capabilities]

## Integration Points
- [Buildings this integrates with]

## Known Issues
- None

## Future Enhancements
- [Optional improvements]
```

#### 8.2 Integration Documentation

**New Document:** `INTEGRATION_GUIDE.md`

**Structure:**
```markdown
# Paradise City Integration Guide

## Message Patterns

### Request-Response
Building A → Postal → Building B → Postal → Building A

### Fire-and-Forget
Building A → Postal → Building B

### Broadcast
Building A → Postal → All Buildings

## Message Schemas

### Work Request
{
  "type": "work_request",
  "source": "controltower",
  "destination": "kitchen",
  "work_item_id": "PLAN-001",
  "payload": {...}
}

### Status Update
{
  "type": "status_update",
  "source": "kitchen",
  "destination": "controltower",
  "work_item_id": "TICKET-001",
  "payload": {...}
}

## Integration Examples

### Control Tower → Kitchen
[Example workflow]

### Kitchen → Test Track
[Example workflow]

### Library → Museum
[Example workflow]
```

---

## Data Flow Design

### Directive Flow (Full System)

```
1. User Request
   ↓
2. Control Tower receives
   ↓
3. Infrastructure: Assemble Briefing
   - Load standards
   - Gather context
   - Prioritize information
   ↓
4. Academy: Select Agent Mode
   - Analyze task type
   - Select optimal mode
   - Load preamble
   ↓
5. Control Tower: Create Plan
   - 3-5 iteration planning
   - Coordinator review
   - Router decision
   ↓
6. Port: Route to AI Provider (if needed)
   - Select provider (Ollama/Gemini/Claude)
   - Execute task
   - Track cost
   ↓
7. Kitchen: Execute Plan
   - Create ticket
   - Execute phases
   - Report status
   ↓
8. Test Track: Validate (if needed)
   - Run tests
   - Report results
   ↓
9. Museum: Document
   - Capture artifacts
   - Update maps
   ↓
10. Library: Record Knowledge
    - Add to research
    - Update synthesis
    ↓
11. Infrastructure: Record Outcome
    - Learning loop
    - Generate insights
```

---

## Database Design

### Infrastructure Databases

**outcomes.db:**
```sql
CREATE TABLE outcomes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    outcome_id TEXT UNIQUE NOT NULL,
    building TEXT NOT NULL,
    work_item_id TEXT NOT NULL,
    success BOOLEAN NOT NULL,
    context TEXT,  -- JSON
    metrics TEXT,  -- JSON
    root_cause TEXT,
    timestamp TEXT NOT NULL
);

CREATE TABLE patterns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pattern_id TEXT UNIQUE NOT NULL,
    building TEXT,
    pattern_type TEXT NOT NULL,
    description TEXT NOT NULL,
    frequency INTEGER DEFAULT 1,
    confidence REAL DEFAULT 0.0,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL
);

CREATE TABLE recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recommendation_id TEXT UNIQUE NOT NULL,
    building TEXT,
    recommendation TEXT NOT NULL,
    priority TEXT NOT NULL,
    based_on TEXT,  -- JSON array of pattern_ids
    created_at TEXT NOT NULL,
    implemented BOOLEAN DEFAULT 0
);
```

### Lab Database Updates

**improvements.db (new tables):**
```sql
CREATE TABLE dx_issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_path TEXT NOT NULL,
    issue_type TEXT NOT NULL,
    description TEXT NOT NULL,
    severity TEXT NOT NULL,
    file_path TEXT,
    line_number INTEGER,
    discovered_at TEXT NOT NULL
);

CREATE TABLE code_smells (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_path TEXT NOT NULL,
    smell_type TEXT NOT NULL,
    description TEXT NOT NULL,
    file_path TEXT NOT NULL,
    line_number INTEGER,
    discovered_at TEXT NOT NULL
);
```

### Repair Shop Database Updates

**diagnostics.db (new tables):**
```sql
CREATE TABLE metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    metric_date TEXT NOT NULL,
    total_cases INTEGER DEFAULT 0,
    resolved_cases INTEGER DEFAULT 0,
    resolution_rate REAL DEFAULT 0.0,
    avg_time_to_resolution REAL DEFAULT 0.0
);

CREATE TABLE pattern_effectiveness (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pattern_name TEXT NOT NULL,
    times_used INTEGER DEFAULT 0,
    times_successful INTEGER DEFAULT 0,
    success_rate REAL DEFAULT 0.0,
    last_updated TEXT NOT NULL
);
```

---

## Configuration Design

### Infrastructure Config

**infrastructure/config/briefing.json:**
```json
{
    "max_tokens": 4000,
    "priority_weights": {
        "standards": 0.3,
        "task_context": 0.4,
        "building_context": 0.2,
        "relevant_files": 0.1
    },
    "agent_templates": {
        "implementer": "templates/implementer.md",
        "debugger": "templates/debugger.md",
        "researcher": "templates/researcher.md",
        "reviewer": "templates/reviewer.md"
    }
}
```

### Academy Config Updates

**academy/config/mode_selection.json:**
```json
{
    "selection_strategy": "keyword_match",
    "fallback_mode": "mode_001",
    "tier_preferences": {
        "simple": [1, 2],
        "medium": [2, 3],
        "complex": [3, 4]
    },
    "cluster_keywords": {
        "analytical": ["analyze", "investigate", "examine"],
        "creative": ["brainstorm", "ideate", "innovate"],
        "strategic": ["plan", "decide", "prioritize"],
        "tactical": ["execute", "implement", "optimize"]
    }
}
```

### Port Config Updates

**port/config/providers.json:**
```json
{
    "providers": {
        "ollama": {
            "enabled": true,
            "endpoint": "http://localhost:11434",
            "models": ["nemotron-3-nano", "llama3.2", "codellama"]
        },
        "gemini": {
            "enabled": true,
            "api_key_env": "GEMINI_API_KEY",
            "models": ["gemini-flash", "gemini-pro"]
        },
        "claude": {
            "enabled": true,
            "api_key_env": "ANTHROPIC_API_KEY",
            "models": ["claude-haiku", "claude-sonnet", "claude-opus"]
        },
        "antigrav": {
            "enabled": false,
            "endpoint": "http://localhost:8080"
        },
        "kiro": {
            "enabled": false,
            "endpoint": "http://localhost:9000"
        }
    },
    "routing_strategy": "cost_optimized",
    "fallback_provider": "ollama"
}
```

---

## API Design

### Infrastructure APIs

**Briefing Room:**
```python
# Assemble briefing
POST /infrastructure/briefing/assemble
{
    "agent_type": "implementer",
    "task": {...},
    "max_tokens": 4000
}

Response:
{
    "context_packet": {...},
    "token_count": 3500,
    "priority_score": 0.85
}
```

**Dispatch Board:**
```python
# Get all work
GET /infrastructure/dispatch/work

# Get work by building
GET /infrastructure/dispatch/work?building=kitchen

# Get system health
GET /infrastructure/dispatch/health

Response:
{
    "total_work_items": 15,
    "by_building": {...},
    "by_status": {...},
    "health_score": 0.92
}
```

### Academy APIs

**Mode Selection:**
```python
# Select mode for task
POST /academy/mode/select
{
    "task_description": "Debug authentication issue",
    "complexity": "medium"
}

Response:
{
    "mode_id": "mode_067",
    "mode_name": "Diagnostic Investigation",
    "cluster": "diagnostic",
    "preamble": "...",
    "confidence": 0.89
}
```

### Port APIs

**Provider Execution:**
```python
# Execute via provider
POST /port/execute
{
    "provider": "gemini",
    "model": "gemini-flash",
    "task": {...}
}

Response:
{
    "result": {...},
    "cost": 0.0015,
    "duration_ms": 1200,
    "tokens_used": 1500
}

# Get provider health
GET /port/health

Response:
{
    "ollama": {"status": "healthy", "models": 3},
    "gemini": {"status": "healthy", "models": 2},
    "claude": {"status": "healthy", "models": 3}
}
```

### Museum APIs

**Cartographer:**
```python
# Generate building map
POST /museum/cartographer/map
{
    "building": "kitchen"
}

Response:
{
    "map": "...",
    "diagram": "...",
    "sent_to_museum": true
}

# Get city map
GET /museum/guide/city-map

# Locate component
GET /museum/guide/locate?component=router

# Get path between buildings
GET /museum/guide/path?from=controltower&to=kitchen
```

---

## Implementation Strategy

### Phase 1: Foundation (Week 1-2) ✅ COMPLETE
**Priority:** P0 tasks

1. **Infrastructure Building** ✅
   - Implemented briefing.py (BriefingAssembler, BriefingPacket)
   - Implemented dispatch.py (DispatchBoard, WorkItem)
   - Agent templates exist in templates/
   - Standards documents pending (Phase 4)
   - Learning loop pending (Phase 4)

2. **Complete Truncated Files** ✅
   - lab.py fully implemented (55 tests passing)
   - repairshop.py fully implemented (55 tests passing)
   - All discovery scanners working
   - All metrics calculations working

**Deliverables:** ✅
- Infrastructure briefing and dispatch operational
- Lab discovery complete
- Repair Shop metrics complete
- All P0 acceptance criteria met
- 190 total tests passing (32 + 48 + 55 + 55)

### Phase 2: Expansion (Week 3-4)
**Priority:** P1 tasks

1. **Academy Expansion**
   - Define all 80 modes in modes.json (currently 35)
   - Generate 80 preamble files
   - Update mode selection algorithm
   - Test with Control Tower swarms

2. **Port Provider Implementation**
   - Implement Gemini adapter
   - Implement Claude adapter
   - Create Antigrav adapter
   - Create Kiro adapter
   - Test all providers

**Deliverables:**
- Academy 80-mode catalog complete
- Port all providers working
- All P1 acceptance criteria met

### Phase 3: Integration (Week 5-6)
**Priority:** P2 tasks

1. **Museum Cartographer System**
   - Complete CartographerBase
   - Create 7 building cartographers
   - Implement Museum Guide
   - Test map generation

2. **Library Research Integration**
   - Implement MCP integration
   - Enhance synthesis with LLM
   - Test research workflows

3. **Locksmith Phases 2-3**
   - Implement intelligence layer
   - Implement HUD integration
   - Test credential monitoring

**Deliverables:**
- Museum cartographer system complete
- Library research enhanced
- Locksmith phases 2-3 complete
- All P2 acceptance criteria met (partial)

### Phase 4: Advanced Features (Week 7-8)
**Priority:** P2-P3 tasks

1. **Locksmith Phases 4-6**
   - Implement approval flows
   - Implement multi-device sync
   - Implement ecosystem integration
   - Test end-to-end

2. **Status Updates and Documentation**
   - Update all PROTOCOL.md files
   - Create INTEGRATION_GUIDE.md
   - Update README files
   - Create troubleshooting guides

**Deliverables:**
- Locksmith fully complete
- All documentation updated
- All buildings "Active" status
- All acceptance criteria met

---

## Testing Strategy

### Unit Tests

**Infrastructure:**
- Test briefing assembly
- Test dispatch aggregation
- Test learning loop pattern detection
- Test standards loading

**Academy:**
- Test mode selection algorithm
- Test preamble loading
- Test agent assembly with all modes
- Test swarm profile integration

**Port:**
- Test each provider adapter
- Test cost estimation
- Test health checks
- Test fallback logic

**Museum:**
- Test cartographer base class
- Test each building cartographer
- Test guide navigation
- Test map generation

**Library:**
- Test MCP integration
- Test LLM synthesis
- Test fallback logic

**Locksmith:**
- Test intelligence layer
- Test HUD integration
- Test approval flows
- Test sync protocol

### Integration Tests

**Cross-Building Flows:**
- Control Tower → Infrastructure → Academy → Kitchen
- Kitchen → Test Track → Control Tower
- Lab → Library → Museum
- Port → All buildings (provider routing)
- Locksmith → All buildings (authentication)

**End-to-End Scenarios:**
1. Full directive flow with all buildings
2. Research workflow (Library → Port → Museum)
3. Diagnostic workflow (Repair Shop → Lab → Library)
4. Learning loop (Infrastructure → all buildings)

### Performance Tests

**Benchmarks:**
- Briefing assembly: < 500ms
- Dispatch board query: < 1s
- Mode selection: < 100ms
- Provider routing: < 200ms
- Cartographer map generation: < 2s
- Research skill: < 10s

**Load Tests:**
- 10 concurrent directives
- 50 concurrent work items
- 100 dispatch board queries/sec
- 20 concurrent provider requests

---

## Migration and Rollout

### Pre-Deployment Checklist

- [ ] All P0 tasks complete
- [ ] All P1 tasks complete
- [ ] All P2 tasks complete (optional)
- [ ] All unit tests passing
- [ ] All integration tests passing
- [ ] Performance benchmarks met
- [ ] Documentation complete
- [ ] Backward compatibility verified

### Deployment Sequence

1. **Infrastructure** (enables all other buildings)
2. **Academy** (needed by Control Tower)
3. **Port** (needed by multiple buildings)
4. **Lab + Repair Shop** (complete truncated files)
5. **Museum** (cartographer system)
6. **Library** (research integration)
7. **Locksmith** (phases 2-6)
8. **Status Updates** (mark all Active)

### Rollback Plan

**If issues arise:**
1. Identify failing component
2. Disable new functionality
3. Revert to previous version
4. Fix issues in development
5. Re-deploy when ready

**Rollback triggers:**
- Critical bugs in production
- Performance degradation > 20%
- Data loss or corruption
- Integration failures

---

## Performance Considerations

### Optimization Opportunities

**Infrastructure:**
- Cache assembled briefings
- Parallel dispatch queries
- Async learning loop processing

**Academy:**
- Cache mode selections
- Pre-load preambles
- Index mode catalog

**Port:**
- Connection pooling
- Request batching
- Response caching

**Museum:**
- Incremental map updates
- Lazy cartographer loading
- Cached diagrams

### Resource Management

**Memory:**
- Limit briefing context size
- Stream large responses
- Clean up old outcomes

**CPU:**
- Async I/O for all network calls
- Parallel test execution
- Background map generation

**Storage:**
- Rotate old logs
- Archive old outcomes
- Compress artifacts

---

## Security Considerations

### Data Security

**Infrastructure:**
- Sanitize context packets
- Encrypt outcome data
- Audit trail for all operations

**Locksmith:**
- End-to-end encryption
- Hardware security module support
- Audit logging
- Access control

**Port:**
- Secure API key storage
- Rate limiting
- Request validation

### Operational Security

**Access Control:**
- Building-level permissions
- API authentication
- Audit logging

**Monitoring:**
- Anomaly detection
- Security alerts
- Compliance reporting

---

## Monitoring and Observability

### Metrics to Track

**Infrastructure:**
- Briefings assembled per hour
- Dispatch board query latency
- Learning loop patterns identified
- Recommendation acceptance rate

**Academy:**
- Mode selections per hour
- Mode selection accuracy
- Preamble load time
- Agent assembly success rate

**Port:**
- Requests per provider
- Cost per provider
- Provider latency
- Provider error rate

**Museum:**
- Maps generated per day
- Cartographer execution time
- Guide queries per hour
- Artifact storage size

**Library:**
- Research requests per day
- MCP tool usage
- Synthesis generation time
- Note creation rate

**Locksmith:**
- Credential access per hour
- Anomalies detected
- Rotation recommendations
- Sync operations per day

### Logging Strategy

**Log Levels:**
- DEBUG: Detailed execution flow
- INFO: Normal operations
- WARNING: Potential issues
- ERROR: Failures requiring attention
- CRITICAL: System-wide failures

**Log Aggregation:**
- Centralized logging via Infrastructure
- Structured JSON logs
- Correlation IDs for tracing
- Retention: 30 days

### Alerting

**Critical Alerts:**
- Infrastructure briefing failures
- Port provider outages
- Locksmith security violations
- Data corruption

**Warning Alerts:**
- Performance degradation
- High error rates
- Resource exhaustion
- Anomaly detection

---

## Documentation Requirements

### Per-Building Documentation

**PROTOCOL.md Updates:**
- Current status (Active)
- Completion percentage (100%)
- Capabilities list
- Integration points
- Known issues (none)
- Future enhancements

**README.md:**
- Building purpose
- Quick start guide
- CLI commands
- Configuration options
- Examples

**API.md (if applicable):**
- API endpoints
- Request/response schemas
- Authentication
- Rate limits
- Examples

### System-Wide Documentation

**INTEGRATION_GUIDE.md:**
- Message patterns
- Message schemas
- Integration examples
- Best practices

**TROUBLESHOOTING.md:**
- Common issues
- Diagnostic steps
- Resolution procedures
- Escalation paths

**ARCHITECTURE.md:**
- System overview
- Building relationships
- Data flows
- Design decisions

---

## Success Criteria

### Functional Completeness

- ✅ Phase 1 complete (Infrastructure, Lab, Repair Shop)
- ⬜ All 12 buildings implemented
- ⬜ All P0 tasks complete (90% - standards/learning pending)
- ⬜ All P1 tasks complete (Academy, Port)
- ⬜ All P2 tasks complete (Museum, Library, Locksmith 2-3)
- ⬜ All building statuses "Active"
- ⬜ Zero NotImplementedError placeholders
- ⬜ Zero TODO/FIXME in core functionality

### Quality Metrics

- ✅ Test coverage > 80% for Phase 1 components
- ⬜ All integration tests passing
- ⬜ Performance benchmarks met
- ⬜ Documentation complete
- ✅ No critical bugs in Phase 1
- ✅ Backward compatibility maintained

### Operational Readiness

- ⬜ Monitoring in place
- ⬜ Alerting configured
- ⬜ Logging centralized
- ⬜ Rollback plan tested
- ⬜ Runbooks created
- ⬜ Team trained

### Current Test Summary

| Building | Tests | Status |
|----------|-------|--------|
| Infrastructure (briefing) | 32 | ✅ Passing |
| Infrastructure (dispatch) | 48 | ✅ Passing |
| Lab | 55 | ✅ Passing |
| Repair Shop | 55 | ✅ Passing |
| **Total Phase 1** | **190** | ✅ **All Passing** |

---

## Future Enhancements (Out of Scope)

### Phase 2 Features

**Infrastructure:**
- Machine learning for pattern detection
- Predictive analytics
- Auto-scaling

**Academy:**
- Dynamic mode generation
- Mode effectiveness tracking
- Custom mode creation

**Port:**
- Auto-provider selection
- Cost optimization
- Request batching

**Museum:**
- Interactive maps
- 3D visualization
- Real-time updates

**Library:**
- Knowledge graph
- Semantic search
- Auto-summarization

**Locksmith:**
- Blockchain integration
- Quantum-resistant encryption
- Federated identity

---

**Status:** Phase 1 Complete, Ready for Phase 2
**Current Phase:** Phase 2 - Academy Expansion & Port Providers
**Completed:** Phase 1 (Infrastructure, Lab, Repair Shop)
**Next Step:** Execute Phase 2 tasks starting with Academy IDEATION swarm
**Estimated Remaining Duration:** 6 weeks (Phases 2-4)
**Estimated Remaining Effort:** 15-20 hours

