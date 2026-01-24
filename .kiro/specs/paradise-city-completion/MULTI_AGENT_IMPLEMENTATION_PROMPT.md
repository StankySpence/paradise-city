# Paradise City Completion - Multi-Agent Implementation Prompt

**Purpose:** Comprehensive prompt for AI agents to complete all remaining Paradise City tasks
**Created:** 2026-01-23
**Target:** Complete Phases 2-4 and Final Verification

---

## 🎯 MISSION BRIEFING

You are a specialized AI agent tasked with completing the Paradise City autonomous agent city. This is a large-scale Python/Rust codebase implementing a multi-building agent orchestration system.

### Current State (Phase 1 COMPLETE ✅)
- Infrastructure: `briefing.py`, `dispatch.py` - DONE
- Lab: Full discovery implementation - DONE  
- RepairShop: Full metrics implementation - DONE
- All Phase 1 tests passing (190+ tests)

### Remaining Work
- **Phase 2:** Academy 80-mode catalog + Port multi-provider (PARTIAL - needs completion)
- **Phase 3:** Museum cartographer + Library research + Locksmith phases 2-3
- **Phase 4:** Locksmith phases 4-6 + Documentation + Standards

---

## 📋 SPRINT BREAKDOWN

### SPRINT 1: Complete Phase 2 Academy (2-3 hours)

**Objective:** Complete 80-mode catalog and all 80 preambles

**Current State:**
- `academy/catalog/modes.json` - Has 80 modes defined ✅
- `academy/preambles/` - Has 23 preambles (01-23), needs 24-80

**Tasks:**
```
[ ] Generate preambles 24-80 (57 remaining files)
[ ] Validate all 80 preambles match modes.json
[ ] Update tasks.md: Mark 2.1-2.27 as complete
```

**Preamble Template:**
```markdown
# {Mode Name}

## Mode ID: {id}
## Cluster: {cluster}
## Tier: {tier}

## Objective
{What this mode achieves - expand from description}

## Thinking Patterns
- {Pattern 1 derived from keywords}
- {Pattern 2}
- {Pattern 3}

## When to Use
{Situations where this mode is effective}

## Preamble
{The preamble text from modes.json}

## Keywords
{keywords array as comma-separated list}
```

**File Naming:** `{id:02d}_{name_snake_case}.md`
- Example: `24_risk_assessment.md`, `61_symptom_identification.md`

---

### SPRINT 2: Complete Phase 2 Port (2-3 hours)

**Objective:** Finalize all provider adapters and router integration

**Current State:**
- `port/embassies/base.py` - EmbassyAdapter base class ✅
- `port/embassies/gemini/adapter.py` - GeminiAdapter ✅
- `port/embassies/claude/adapter.py` - ClaudeAdapter ✅
- `port/embassies/antigrav/adapter.py` - AntigravAdapter ✅
- `port/embassies/kiro/adapter.py` - KiroAdapter ✅
- `port/config/providers.json` - Provider config ✅
- `port/router.py` - Needs multi-provider integration

**Tasks:**
```
[ ] Update port/router.py to use all providers
[ ] Implement provider selection logic (cost-optimized)
[ ] Implement fallback logic
[ ] Create port/tests/test_router_integration.py
[ ] Update tasks.md: Mark 2.28-2.49 as complete
```

**Router Integration Pattern:**
```python
class PortRouter:
    def __init__(self):
        self.providers = self._load_providers()
        self.config = self._load_config()
    
    def route_task(self, task: dict) -> dict:
        provider = self._select_provider(task)
        try:
            return provider.execute(task)
        except Exception:
            return self._fallback_execute(task)
    
    def _select_provider(self, task: dict) -> EmbassyAdapter:
        # Cost-optimized selection based on task type
        pass
    
    def _fallback_execute(self, task: dict) -> dict:
        # Try providers in fallback order
        pass
```

---

### SPRINT 3: Phase 3 Museum Cartographer (3-4 hours)

**Objective:** Build complete cartographer system for architectural documentation

**Tasks:**
```
[ ] Complete museum/cartographer_base.py
[ ] Create museum/cartographers/ directory
[ ] Implement 7 building cartographers:
    - PostalCartographer
    - TestTrackCartographer
    - RepairShopCartographer
    - LibraryCartographer
    - LabCartographer
    - AcademyCartographer
    - PortCartographer
[ ] Create museum/guide.py with MuseumGuide class
[ ] Create museum/tests/test_cartographer.py
[ ] Update tasks.md: Mark 3.1-3.34 as complete
```

**CartographerBase Pattern:**
```python
from abc import ABC, abstractmethod
from pathlib import Path

class CartographerBase(ABC):
    def __init__(self, building_name: str):
        self.building_name = building_name
        self.building_path = Path(__file__).parent.parent / building_name
    
    @abstractmethod
    def scan(self) -> dict:
        """Scan building structure and return metadata."""
        pass
    
    @abstractmethod
    def map(self) -> str:
        """Generate building map as markdown."""
        pass
    
    def diagram(self) -> str:
        """Generate ASCII diagram of building."""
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

**MuseumGuide Pattern:**
```python
class MuseumGuide:
    def city_map(self) -> str:
        """Generate full Paradise City map."""
        pass
    
    def locate(self, component: str) -> list[dict]:
        """Find component across all buildings."""
        pass
    
    def path(self, from_building: str, to_building: str) -> list[str]:
        """Show communication path between buildings."""
        pass
```

---

### SPRINT 4: Phase 3 Library Research (2-3 hours)

**Objective:** Add MCP-based research integration with graceful fallback

**Tasks:**
```
[ ] Implement _has_mcp_tools() method
[ ] Implement _research_via_mcp() method
[ ] Implement _add_research_note() method
[ ] Implement _has_llm_access() method
[ ] Implement _llm_synthesize() method
[ ] Add Port integration for LLM calls
[ ] Create library/tests/test_research.py
[ ] Update tasks.md: Mark 3.35-3.42 as complete
```

**Research Integration Pattern:**
```python
class Library:
    def research(self, topic: str, depth: str = "standard") -> dict:
        if self._has_mcp_tools():
            results = self._research_via_mcp(topic, depth)
        else:
            results = self._manual_research(topic)
        
        if results:
            self._add_research_note(topic, results)
        return results
    
    def _has_mcp_tools(self) -> bool:
        """Check if MCP research tools are available."""
        # Check for perplexity, nia, or firecrawl MCP
        pass
    
    def _research_via_mcp(self, topic: str, depth: str) -> dict:
        """Execute research via MCP tools."""
        pass
    
    def synthesize(self, project_id: str) -> str:
        if self._has_llm_access():
            return self._llm_synthesize(project_id)
        return self._simple_synthesize(project_id)
```

---

### SPRINT 5: Phase 3 Locksmith Phases 2-3 (4-5 hours)

**Objective:** Implement Rust intelligence layer and HUD integration

**Language:** Rust
**Location:** `locksmith/src/`

**Tasks:**
```
[ ] Create locksmith/src/intelligence/mod.rs
[ ] Implement UsageTracker
[ ] Implement AnomalyDetector
[ ] Implement HealthChecker
[ ] Implement RotationAdvisor
[ ] Create locksmith/src/hud/mod.rs
[ ] Implement StatusBar
[ ] Implement QuickActions
[ ] Implement Notifications
[ ] Create unit tests
[ ] Update tasks.md: Mark 3.43-3.53 as complete
```

**Intelligence Layer Pattern (Rust):**
```rust
// locksmith/src/intelligence/mod.rs
pub mod usage_tracker;
pub mod anomaly_detector;
pub mod health_checker;
pub mod rotation_advisor;

pub struct IntelligenceLayer {
    usage_tracker: UsageTracker,
    anomaly_detector: AnomalyDetector,
    health_checker: HealthChecker,
    rotation_advisor: RotationAdvisor,
}

impl IntelligenceLayer {
    pub fn track_usage(&mut self, credential_id: &str) -> Result<(), Error> {
        self.usage_tracker.record(credential_id)
    }
    
    pub fn detect_anomalies(&self) -> Vec<Anomaly> {
        self.anomaly_detector.scan()
    }
    
    pub fn check_health(&self) -> HealthReport {
        self.health_checker.check_all()
    }
    
    pub fn recommend_rotation(&self) -> Vec<Recommendation> {
        self.rotation_advisor.analyze()
    }
}
```

**HUD Pattern (Rust):**
```rust
// locksmith/src/hud/mod.rs
pub mod status_bar;
pub mod quick_actions;
pub mod notifications;

pub struct HUD {
    status_bar: StatusBar,
    quick_actions: QuickActions,
    notifications: NotificationManager,
}

impl HUD {
    pub fn show_status(&self) -> String {
        self.status_bar.render()
    }
    
    pub fn register_quick_actions(&mut self) {
        self.quick_actions.register_defaults()
    }
    
    pub fn notify_expiring(&self, days: u32) {
        self.notifications.send_expiring_alert(days)
    }
}
```

---

### SPRINT 6: Phase 4 Locksmith Phases 4-6 (4-5 hours)

**Objective:** Implement approval flows, sync, and ecosystem integration

**Tasks:**
```
[ ] Create locksmith/src/approval/mod.rs
[ ] Implement SecurityTier enum
[ ] Implement ApprovalFlow struct
[ ] Implement biometric/2FA/hardware key support
[ ] Create locksmith/src/sync/mod.rs
[ ] Implement SyncEngine
[ ] Implement E2EEncryption
[ ] Implement ConflictResolver
[ ] Implement DeviceTrustManager
[ ] Create locksmith/src/integration/mod.rs
[ ] Implement EcosystemIntegration
[ ] Create unit tests
[ ] Update tasks.md: Mark 4.9-4.25 as complete
```

**Security Tiers (Rust):**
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
    pub fn require_approval(&self, operation: &str) -> Result<(), Error> {
        match self.tier {
            SecurityTier::Bronze => Ok(()),
            SecurityTier::Silver => self.require_biometric(),
            SecurityTier::Gold => self.require_2fa(),
            SecurityTier::Platinum => self.require_hardware_key(),
        }
    }
}
```

---

### SPRINT 7: Phase 4 Documentation (2-3 hours)

**Objective:** Update all PROTOCOL.md files and create integration guide

**Tasks:**
```
[ ] Update postal/PROTOCOL.md to "Active"
[ ] Update testtrack/PROTOCOL.md to "Active"
[ ] Update academy/PROTOCOL.md to "Active"
[ ] Update lab/PROTOCOL.md to "Active"
[ ] Update library/PROTOCOL.md to "Active"
[ ] Update museum/PROTOCOL.md to "Active"
[ ] Update port/PROTOCOL.md to "Active"
[ ] Update repairshop/PROTOCOL.md to "Active"
[ ] Update infrastructure/PROTOCOL.md to "Active"
[ ] Update locksmith/PROTOCOL.md to "Active"
[ ] Create INTEGRATION_GUIDE.md at root
[ ] Update root README.md
[ ] Update CLAUDE.md
[ ] Update tasks.md: Mark 4.26-4.39 as complete
```

**PROTOCOL.md Update Template:**
```markdown
## Status

**Current Status:** Active
**Last Updated:** 2026-01-23
**Completion:** 100%

## Capabilities
- [List all implemented capabilities]

## Integration Points
- [List buildings this integrates with]

## Known Issues
- None

## Future Enhancements
- [Optional improvements]
```

---

### SPRINT 8: Phase 4 Standards (2-3 hours)

**Objective:** Create standards documents and learning loop

**Tasks:**
```
[ ] Create infrastructure/standards/ directory
[ ] Create infrastructure/standards/code.md
[ ] Create infrastructure/standards/docs.md
[ ] Create infrastructure/standards/comms.md
[ ] Create infrastructure/learning.py
[ ] Implement LearningLoop class
[ ] Create infrastructure/tests/test_learning.py
[ ] Update tasks.md: Mark 4.40-4.45 as complete
```

**LearningLoop Pattern:**
```python
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

@dataclass
class Outcome:
    id: str
    building: str
    work_item_id: str
    success: bool
    context: dict
    metrics: dict
    timestamp: datetime
    root_cause: Optional[str] = None

class LearningLoop:
    def __init__(self):
        self.db_path = Path(__file__).parent / "outcomes.db"
        self._init_db()
    
    def record_outcome(self, outcome: Outcome) -> None:
        """Record an outcome for learning."""
        pass
    
    def identify_patterns(self, building: str = None) -> list[dict]:
        """Identify patterns in outcomes."""
        pass
    
    def generate_recommendations(self) -> list[str]:
        """Generate improvement recommendations."""
        pass
```

---

### SPRINT 9: Final Verification (1-2 hours)

**Objective:** Run all tests, verify completion, final sign-off

**Tasks:**
```
[ ] Run all Python tests: pytest -v
[ ] Run Locksmith Rust tests: cargo test
[ ] Verify 0 NotImplementedError placeholders
[ ] Verify 0 critical TODO/FIXME comments
[ ] Check test coverage > 80%
[ ] Update tasks.md: Mark 4.46-4.49 and 5.1-5.8 as complete
[ ] Update spec status to COMPLETE
```

**Verification Commands:**
```bash
# Python tests
pytest -v --tb=short

# Rust tests
cd locksmith && cargo test

# Check for NotImplementedError
grep -r "NotImplementedError" --include="*.py" .

# Check for critical TODOs
grep -r "TODO\|FIXME" --include="*.py" --include="*.rs" .

# Coverage report
pytest --cov=. --cov-report=term-missing
```

---

## 📁 FILE STRUCTURE REFERENCE

```
paradise-city/
├── academy/
│   ├── catalog/
│   │   └── modes.json (80 modes) ✅
│   └── preambles/
│       ├── 01-23 ✅
│       └── 24-80 ❌ NEEDED
├── port/
│   ├── embassies/
│   │   ├── base.py ✅
│   │   ├── ollama/ ✅
│   │   ├── gemini/ ✅
│   │   ├── claude/ ✅
│   │   ├── antigrav/ ✅
│   │   └── kiro/ ✅
│   ├── config/
│   │   └── providers.json ✅
│   └── router.py ❌ NEEDS UPDATE
├── museum/
│   ├── cartographer_base.py ❌ NEEDS COMPLETION
│   ├── cartographers/ ❌ NEEDED
│   └── guide.py ❌ NEEDED
├── library/
│   └── library.py ❌ NEEDS RESEARCH INTEGRATION
├── locksmith/
│   └── src/
│       ├── intelligence/ ❌ NEEDED
│       ├── hud/ ❌ NEEDED
│       ├── approval/ ❌ NEEDED
│       ├── sync/ ❌ NEEDED
│       └── integration/ ❌ NEEDED
├── infrastructure/
│   ├── standards/ ❌ NEEDED
│   └── learning.py ❌ NEEDED
└── INTEGRATION_GUIDE.md ❌ NEEDED
```

---

## 🔧 CODING STANDARDS

### Python
- Use type hints everywhere
- Dataclasses for data structures
- ABC for abstract base classes
- pytest for testing
- Docstrings for all public methods

### Rust
- Use Result<T, E> for error handling
- Implement Display for custom types
- Use #[derive(Debug, Clone)] where appropriate
- Unit tests in same file with #[cfg(test)]

### Documentation
- Markdown format
- Include code examples
- Keep PROTOCOL.md files consistent

### Testing
- Unit tests for all new code
- Integration tests for cross-building communication
- Minimum 80% coverage target

---

## ⚡ PARALLEL EXECUTION STRATEGY

For maximum speed, run these sprints in parallel:

**Wave 1 (Parallel):**
- Sprint 1: Academy preambles
- Sprint 2: Port router integration

**Wave 2 (Parallel):**
- Sprint 3: Museum cartographer
- Sprint 4: Library research
- Sprint 5: Locksmith phases 2-3

**Wave 3 (Parallel):**
- Sprint 6: Locksmith phases 4-6
- Sprint 7: Documentation
- Sprint 8: Standards

**Wave 4 (Sequential):**
- Sprint 9: Final verification

---

## ✅ SUCCESS CRITERIA

- [ ] 12/12 buildings status "Active"
- [ ] 80/80 preambles generated
- [ ] All provider adapters working
- [ ] Museum cartographer system complete
- [ ] Library research integration complete
- [ ] Locksmith phases 2-6 complete
- [ ] All documentation updated
- [ ] Standards documents created
- [ ] 0 NotImplementedError placeholders
- [ ] 0 critical TODO/FIXME comments
- [ ] >80% test coverage
- [ ] All tests passing

---

## 🚀 GO GO GO!

Execute sprints in parallel waves. Update tasks.md after each sprint completion. Report progress after each wave.

**Estimated Total Time:** 20-25 hours (8-10 hours with parallelization)
