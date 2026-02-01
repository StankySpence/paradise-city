# Implementation Plan: Academy Split into Port Annex Buildings

**Generated:** 2026-01-27
**Plan Agent:** Opus 4.5
**Status:** Ready for Implementation

---

## Goal

Split the Academy monolith (~2500 LOC across 9 core files) into 4 specialized buildings in the **Port Annex**:

1. **Customs** - Policy, routing, validation, budget gates
2. **Immigration** - Agent identity, assembly, skill tree, swarm engine, staffing
3. **Embassy** - External provider adapters (Claude, Gemini, Kiro, Antigrav)
4. **Port** - LLM transport (already exists, verify integration)

Additionally:
- Move charters to `museum/charters/` with CharterManager
- Update all imports across codebase
- Maintain backwards compatibility during transition

**Success Criteria:** Tests pass, existing functionality preserved, imports work from both old (`academy.X`) and new (`customs/immigration/embassy.X`) paths during transition period.

---

## Research Summary

### Current Academy Structure
```
academy/
├── __init__.py           # Exports: SkillTree, AgentBuilder, AcademyRouter
├── tier_routing.py       # TierRouter, route_task() - 320 lines
├── assembly.py           # AgentBuilder, SkillTree, SWARM_PROFILES - 1009 lines
├── swarm_engine.py       # SwarmEngine, async multi-agent - 746 lines
├── staffing.py           # StaffingManager - 465 lines
├── integration.py        # ModeSelector, Memory integration - 545 lines
├── catalog.py            # SkillTree (detailed), modes.json - 642 lines
├── models.py             # ModelSpec, ModelResolver
├── availability.py       # Model availability checks
├── tier_escalation.py    # Escalation logic
├── quality.py            # Quality checks
├── human_review.py       # Human-facing review requirements
├── watchdog.py           # Monitoring
├── synthesis.py          # Result synthesis
├── router.py             # AcademyRouter (facade)
├── config/
│   ├── component_routing.yaml
│   ├── model_tiers.yaml
│   ├── providers.json
│   └── staffing.yaml
├── charters/             # Symlinks to PROTOCOL.md files
└── embassies/
    ├── base.py           # EmbassyAdapter ABC - 616 lines
    ├── ollama/adapter.py
    ├── claude/adapter.py
    ├── gemini/adapter.py
    ├── kiro/adapter.py
    └── antigrav/adapter.py
```

### Existing Port Structure
```
port/
├── __init__.py           # Exports: complete, chat, embed, PortClient
├── client.py             # PortClient with Ollama + cloud fallbacks - 918 lines
└── tests/
    └── test_cloud_adapters.py
```

### Files Importing from Academy (14 files)
- `port/client.py` - imports `academy.models.get_model`
- `academy/integration.py` - internal
- `academy/assembly.py` - internal
- `academy/swarm_engine.py` - internal
- `academy/watchdog.py` - internal
- `academy/swarm_display.py` - internal
- `rnd/research.py` - uses Academy
- `testtrack/functional_tests/test_buildings.py` - tests
- `tests/test_auto_wiring.py` - tests
- Documentation files (3)

---

## Existing Codebase Analysis

### Key Integration Points

1. **Port ↔ Academy**: `port/client.py:188` imports `academy.models.get_model` for tier resolution
2. **Control Tower ↔ Academy**: `tier_routing.py:24` imports Governor for budget-aware routing
3. **Memory ↔ Academy**: `integration.py:47` imports Memory for routing feedback
4. **Swarm ↔ Embassies**: `swarm_engine.py:334` imports `academy.embassies.ollama.adapter`
5. **Assembly ↔ Infrastructure**: `assembly.py:28` imports `briefing.BriefingAssembler`

### Charters Location
Currently: `academy/charters/` contains symlinks to each building's `PROTOCOL.md`:
```
academy_charter.md -> ../../academy/PROTOCOL.md
factory_charter.md -> ../../factory/PROTOCOL.md
... (14 total)
```

---

## What We're NOT Doing

- [ ] Changing Port's core LLM client logic (only verifying integration)
- [ ] Modifying Control Tower's Governor or Grid
- [ ] Changing how tier routing decisions are made (just moving the code)
- [ ] Rewriting the skill tree system (just relocating it)
- [ ] Modifying swarm profile configurations (just moving them)

---

## Implementation Approach

**Strategy:** Move code in phases, maintaining backwards-compat re-exports at each step.

1. Create new building directories
2. Move files with minimal changes
3. Add re-exports from `academy/__init__.py`
4. Update direct imports
5. Remove re-exports (cleanup phase)
6. Move charters to museum

---

## Phase 1: Create Building Scaffolding

**Goal:** Create the 4 new building directories with PROTOCOL.md and __init__.py files.

### Changes Required:

#### 1.1 Create Customs Building
**Files to create:**
- `customs/__init__.py`
- `customs/PROTOCOL.md`

```python
# customs/__init__.py
"""
Customs - Policy & Inspection for Paradise City

Handles:
- Tier routing (fast/balanced/powerful lanes)
- Request validation
- Policy enforcement (rate limits, budget gates)
- Integration with Memory for routing feedback
"""

from customs.routing import (
    TierRouter,
    get_router,
    reset_router,
    route_task,
    get_routing_result,
    route_to_tier,
    RoutingResult,
)

__all__ = [
    "TierRouter",
    "get_router",
    "reset_router",
    "route_task",
    "get_routing_result",
    "route_to_tier",
    "RoutingResult",
]
```

#### 1.2 Create Immigration Building
**Files to create:**
- `immigration/__init__.py`
- `immigration/PROTOCOL.md`

```python
# immigration/__init__.py
"""
Immigration - Agent Identity & Assembly

Handles:
- Agent assembly (mode + model + context)
- Skill tree (80 reasoning modes)
- Swarm engine (multi-agent orchestration)
- Worker passes/credentials
- Staffing requirements
"""

__all__ = []  # Populated in Phase 2
```

#### 1.3 Create Embassy Building
**Files to create:**
- `embassy/__init__.py`
- `embassy/PROTOCOL.md`

```python
# embassy/__init__.py
"""
Embassy - Foreign Relations & Provider Adapters

Handles:
- External provider adapters (Claude, Gemini, Kiro, Antigrav, Ollama)
- Protocol translation between providers
- Foreign credentials management
- Base adapter class for new providers
"""

__all__ = []  # Populated in Phase 3
```

#### 1.4 Create config directories
**Files to create:**
- `customs/config/` (empty initially)
- `immigration/config/` (empty initially)

### Success Criteria:

#### Automated Verification:
- [ ] Directory structure exists: `ls -la customs/ immigration/ embassy/`
- [ ] Python can import: `python -c "import customs; import immigration; import embassy"`
- [ ] Linting passes: `uv run ruff check customs/ immigration/ embassy/`

#### Manual Verification:
- [ ] PROTOCOL.md files describe each building's purpose

**Validation Command:**
```bash
ls -la customs/ immigration/ embassy/ && python -c "import customs; import immigration; import embassy" && echo "Phase 1 complete"
```

---

## Phase 2: Move Tier Routing to Customs

**Goal:** Move tier routing logic from Academy to Customs.

### Changes Required:

#### 2.1 Move routing.py
**File:** `academy/tier_routing.py` -> `customs/routing.py`

**Changes:**
- Update internal imports to use new paths
- Governor import stays the same (from controltower)

#### 2.2 Move integration.py (routing feedback parts)
**File:** `academy/integration.py` -> `customs/integration.py`

**Changes:**
- Move `ModeSelector`, `store_routing_outcome`, `query_routing_history`, `get_routing_stats`
- Keep Memory integration intact

#### 2.3 Move config files
**Files:**
- `academy/config/component_routing.yaml` -> `customs/config/component_routing.yaml`
- `academy/config/model_tiers.yaml` -> `customs/config/model_tiers.yaml`
- `academy/config/providers.json` -> `customs/config/providers.json`

#### 2.4 Move supporting modules
**Files:**
- `academy/models.py` -> `customs/models.py`
- `academy/availability.py` -> `customs/availability.py`
- `academy/tier_escalation.py` -> `customs/tier_escalation.py`
- `academy/quality.py` -> `customs/quality.py`
- `academy/human_review.py` -> `customs/human_review.py`

#### 2.5 Add backwards-compat re-exports to Academy
**File:** `academy/__init__.py`

```python
# Backwards compatibility - import from new locations
from customs.routing import TierRouter, route_task, get_routing_result, RoutingResult
from customs.models import get_model, ModelSpec
# ... etc
```

#### 2.6 Update Customs __init__.py
```python
from customs.routing import (
    TierRouter, get_router, reset_router,
    route_task, get_routing_result, route_to_tier, RoutingResult,
)
from customs.models import get_model, ModelSpec, ModelResolver
from customs.availability import is_model_available, check_availability
from customs.tier_escalation import get_escalator
from customs.quality import check_quality, should_escalate
from customs.human_review import is_human_facing, get_reviewer
from customs.integration import (
    ModeSelector, select_for_port,
    store_routing_outcome, query_routing_history, get_routing_stats,
)

__all__ = [
    # Routing
    "TierRouter", "get_router", "reset_router",
    "route_task", "get_routing_result", "route_to_tier", "RoutingResult",
    # Models
    "get_model", "ModelSpec", "ModelResolver",
    "is_model_available", "check_availability",
    # Escalation & Quality
    "get_escalator", "check_quality", "should_escalate",
    # Human Review
    "is_human_facing", "get_reviewer",
    # Integration
    "ModeSelector", "select_for_port",
    "store_routing_outcome", "query_routing_history", "get_routing_stats",
]
```

### Success Criteria:

#### Automated Verification:
- [ ] Customs imports work: `python -c "from customs import TierRouter, route_task"`
- [ ] Academy backwards compat works: `python -c "from academy import TierRouter, route_task"`
- [ ] Config files readable: `python -c "from customs.routing import get_router; r = get_router(); print(r.config)"`
- [ ] Tests pass: `pytest testtrack/functional_tests/test_buildings.py -v`
- [ ] Type checking: `uv run pyright customs/`
- [ ] Linting: `uv run ruff check customs/`

#### Manual Verification:
- [ ] Routing result is correct: `python customs/routing.py factory --task debug`

**Validation Command:**
```bash
python -c "from customs import TierRouter, route_task; from academy import TierRouter as AT; assert TierRouter == AT" && \
pytest testtrack/functional_tests/test_buildings.py -v -k "routing or tier" && echo "Phase 2 complete"
```

---

## Phase 3: Move Agent Assembly to Immigration

**Goal:** Move agent identity and assembly code from Academy to Immigration.

### Changes Required:

#### 3.1 Move core assembly
**Files:**
- `academy/assembly.py` -> `immigration/assembly.py`
- `academy/catalog.py` -> `immigration/skill_tree.py` (rename for clarity)

**Changes in assembly.py:**
- Update imports: `from customs.routing import route_task, get_routing_result`
- Update imports: `from customs.models import get_model, ModelSpec`
- Update imports: `from customs.availability import is_model_available`
- Update imports: `from immigration.skill_tree import SkillTree, ReasoningMode`

#### 3.2 Move swarm engine
**File:** `academy/swarm_engine.py` -> `immigration/swarm_engine.py`

**Changes:**
- Update embassy import: `from embassy.ollama.adapter import OllamaAdapter`

#### 3.3 Move staffing
**Files:**
- `academy/staffing.py` -> `immigration/staffing.py`
- `academy/config/staffing.yaml` -> `immigration/config/staffing.yaml`

**Changes:**
- Update imports: `from immigration.assembly import AgentBuilder, AgentConfig`

#### 3.4 Move catalog data files
**Files:**
- `academy/catalog/` -> `immigration/catalog/` (if exists, else create)

#### 3.5 Move swarm profiles
**Files:**
- `academy/swarm_profiles/` -> `immigration/swarm_profiles/`

#### 3.6 Move supporting modules
**Files:**
- `academy/synthesis.py` -> `immigration/synthesis.py`
- `academy/swarm_display.py` -> `immigration/swarm_display.py`
- `academy/watchdog.py` -> `immigration/watchdog.py`

#### 3.7 Update Immigration __init__.py
```python
from immigration.skill_tree import SkillTree, ReasoningMode, ModeTier, ModeCatalog
from immigration.assembly import (
    AgentBuilder, AgentConfig, assemble_agent,
    SWARM_PROFILES, MODE_CLUSTERS,
)
from immigration.swarm_engine import (
    SwarmEngine, SwarmAgent, SwarmResult,
    AgentStatus, SwarmCompletionPolicy,
    spawn_agents, run_swarm, run_swarm_async,
)
from immigration.staffing import (
    StaffingManager, get_staffing_manager,
    StaffingRoster, provision_building, get_staffing_status,
)

__all__ = [
    # Skill Tree
    "SkillTree", "ReasoningMode", "ModeTier", "ModeCatalog",
    # Assembly
    "AgentBuilder", "AgentConfig", "assemble_agent",
    "SWARM_PROFILES", "MODE_CLUSTERS",
    # Swarm
    "SwarmEngine", "SwarmAgent", "SwarmResult",
    "AgentStatus", "SwarmCompletionPolicy",
    "spawn_agents", "run_swarm", "run_swarm_async",
    # Staffing
    "StaffingManager", "get_staffing_manager",
    "StaffingRoster", "provision_building", "get_staffing_status",
]
```

#### 3.8 Update Academy re-exports
```python
# academy/__init__.py - add Immigration re-exports
from immigration.skill_tree import SkillTree, ReasoningMode, ModeCatalog
from immigration.assembly import AgentBuilder, AgentConfig, SWARM_PROFILES
# ... etc for backwards compat
```

### Success Criteria:

#### Automated Verification:
- [ ] Immigration imports: `python -c "from immigration import AgentBuilder, SkillTree, SwarmEngine"`
- [ ] Academy backwards compat: `python -c "from academy import AgentBuilder, SkillTree"`
- [ ] Skill tree works: `python immigration/skill_tree.py progress`
- [ ] Assembly works: `python immigration/assembly.py modes`
- [ ] Swarm engine works: `python immigration/swarm_engine.py list`
- [ ] Staffing works: `python immigration/staffing.py status`
- [ ] Tests pass: `pytest testtrack/functional_tests/test_buildings.py -v`
- [ ] Type checking: `uv run pyright immigration/`
- [ ] Linting: `uv run ruff check immigration/`

#### Manual Verification:
- [ ] Agent config builds correctly: `python immigration/assembly.py build --type researcher --building factory`

**Validation Command:**
```bash
python -c "from immigration import AgentBuilder, SkillTree; from academy import AgentBuilder as AB; assert AgentBuilder == AB" && \
python immigration/assembly.py modes && \
pytest testtrack/functional_tests/test_buildings.py -v && echo "Phase 3 complete"
```

---

## Phase 4: Move Embassies to Embassy Building

**Goal:** Move all provider adapters from Academy to Embassy building.

### Changes Required:

#### 4.1 Move base adapter
**File:** `academy/embassies/base.py` -> `embassy/base.py`

**Changes:**
- Update Port import: `from port.client import PortClient, PortResponse` (no change needed)

#### 4.2 Move all provider adapters
**Files:**
- `academy/embassies/ollama/` -> `embassy/ollama/`
- `academy/embassies/claude/` -> `embassy/claude/`
- `academy/embassies/gemini/` -> `embassy/gemini/`
- `academy/embassies/kiro/` -> `embassy/kiro/`
- `academy/embassies/antigrav/` -> `embassy/antigrav/`

**Changes in each adapter:**
- Update base import: `from embassy.base import EmbassyAdapter, ...`

#### 4.3 Update Embassy __init__.py
```python
from embassy.base import (
    EmbassyAdapter,
    ProviderType, Capability,
    ExecutionRequest, ExecutionResponse,
    StreamChunk, HealthStatus, ModelInfo,
    CostEstimate, ProviderCapabilities,
)

# Lazy imports for providers (they may have optional dependencies)
def get_ollama_adapter():
    from embassy.ollama.adapter import OllamaAdapter
    return OllamaAdapter

def get_claude_adapter():
    from embassy.claude.adapter import ClaudeAdapter
    return ClaudeAdapter

def get_gemini_adapter():
    from embassy.gemini.adapter import GeminiAdapter
    return GeminiAdapter

def get_kiro_adapter():
    from embassy.kiro.adapter import KiroAdapter
    return KiroAdapter

def get_antigrav_adapter():
    from embassy.antigrav.adapter import AntigravAdapter
    return AntigravAdapter

__all__ = [
    # Base classes
    "EmbassyAdapter",
    "ProviderType", "Capability",
    "ExecutionRequest", "ExecutionResponse",
    "StreamChunk", "HealthStatus", "ModelInfo",
    "CostEstimate", "ProviderCapabilities",
    # Provider getters
    "get_ollama_adapter",
    "get_claude_adapter",
    "get_gemini_adapter",
    "get_kiro_adapter",
    "get_antigrav_adapter",
]
```

#### 4.4 Update Immigration swarm_engine.py
```python
# Change from:
from academy.embassies.ollama.adapter import OllamaAdapter
# To:
from embassy.ollama.adapter import OllamaAdapter
```

#### 4.5 Add Academy backwards-compat shim
```python
# academy/embassies/__init__.py - redirect to embassy
from embassy import *
from embassy.base import *

# For direct submodule access
import sys
import embassy
sys.modules['academy.embassies.ollama'] = embassy.ollama
sys.modules['academy.embassies.claude'] = embassy.claude
# ... etc
```

### Success Criteria:

#### Automated Verification:
- [ ] Embassy imports: `python -c "from embassy import EmbassyAdapter, get_ollama_adapter"`
- [ ] Ollama adapter works: `python -c "from embassy.ollama.adapter import OllamaAdapter; a = OllamaAdapter()"`
- [ ] Academy backwards compat: `python -c "from academy.embassies.base import EmbassyAdapter"`
- [ ] Swarm still works: `python immigration/swarm_engine.py list`
- [ ] Tests pass: `pytest testtrack/functional_tests/test_buildings.py -v`
- [ ] Type checking: `uv run pyright embassy/`
- [ ] Linting: `uv run ruff check embassy/`

#### Manual Verification:
- [ ] Ollama health check: `python -c "from embassy.ollama.adapter import OllamaAdapter; print(OllamaAdapter().health_check())"`

**Validation Command:**
```bash
python -c "from embassy import EmbassyAdapter; from embassy.ollama.adapter import OllamaAdapter" && \
python -c "from academy.embassies.base import EmbassyAdapter" && \
pytest testtrack/functional_tests/test_buildings.py -v && echo "Phase 4 complete"
```

---

## Phase 5: Verify Port Integration

**Goal:** Ensure Port building integrates correctly with new locations.

### Changes Required:

#### 5.1 Update Port imports
**File:** `port/client.py`

```python
# Change from:
from academy.models import get_model
# To:
from customs.models import get_model
```

#### 5.2 Verify Port -> Customs flow
No changes needed if backwards compat works, but update for cleanliness.

#### 5.3 Add Port Annex PROTOCOL.md
**File:** Update `port/PROTOCOL.md` to mention new annex structure.

### Success Criteria:

#### Automated Verification:
- [ ] Port imports work: `python -c "from port import complete, chat, embed, PortClient"`
- [ ] Tier routing via Port: `python port/client.py "test" --tier balanced`
- [ ] Tests pass: `pytest port/tests/ -v`
- [ ] Type checking: `uv run pyright port/`

#### Manual Verification:
- [ ] LLM call works: `python port/client.py "What is 2+2?" --tier fast` (requires Ollama)

**Validation Command:**
```bash
python -c "from port import PortClient; from customs import TierRouter" && \
pytest port/tests/ -v && echo "Phase 5 complete"
```

---

## Phase 6: Move Charters to Museum

**Goal:** Consolidate charters in Museum building with CharterManager.

### Changes Required:

#### 6.1 Create museum/charters/ directory
**Directory:** `museum/charters/`

#### 6.2 Move charter symlinks
Move all symlinks from `academy/charters/` to `museum/charters/`:
```bash
mv academy/charters/*_charter.md museum/charters/
```

#### 6.3 Create CharterManager
**File:** `museum/charter_manager.py`

```python
#!/usr/bin/env python3
"""
Charter Manager - Manages building charters (PROTOCOL.md files).

Provides:
- List all charters
- Get charter content for a building
- Fork/merge flow for charter experimentation
- Validate charter structure
"""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

CHARTERS_DIR = Path(__file__).parent / "charters"
EXPERIMENTS_DIR = Path.home() / ".autonomous" / "paradise-city" / "museum" / "charter_experiments"


@dataclass
class Charter:
    """A building's charter (PROTOCOL.md)."""
    building: str
    path: Path
    content: str
    last_modified: datetime

    @property
    def is_symlink(self) -> bool:
        return self.path.is_symlink()

    @property
    def real_path(self) -> Path:
        return self.path.resolve() if self.is_symlink else self.path


class CharterManager:
    """Manages building charters."""

    def __init__(self, charters_dir: Path = None):
        self.charters_dir = charters_dir or CHARTERS_DIR
        self.experiments_dir = EXPERIMENTS_DIR
        self.experiments_dir.mkdir(parents=True, exist_ok=True)

    def list_charters(self) -> list[str]:
        """List all building names with charters."""
        charters = []
        for f in self.charters_dir.glob("*_charter.md"):
            building = f.stem.replace("_charter", "")
            charters.append(building)
        return sorted(charters)

    def get_charter(self, building: str) -> Optional[Charter]:
        """Get charter for a building."""
        charter_path = self.charters_dir / f"{building}_charter.md"
        if not charter_path.exists():
            return None

        content = charter_path.read_text()
        stat = charter_path.stat()

        return Charter(
            building=building,
            path=charter_path,
            content=content,
            last_modified=datetime.fromtimestamp(stat.st_mtime),
        )

    def fork_charter(self, building: str, experiment_name: str) -> Path:
        """Create an experimental fork of a charter."""
        charter = self.get_charter(building)
        if not charter:
            raise ValueError(f"No charter for building: {building}")

        fork_dir = self.experiments_dir / experiment_name
        fork_dir.mkdir(parents=True, exist_ok=True)

        fork_path = fork_dir / f"{building}_charter.md"
        fork_path.write_text(charter.content)

        return fork_path

    def merge_charter(self, experiment_name: str, building: str) -> bool:
        """Merge experimental charter back to main."""
        fork_path = self.experiments_dir / experiment_name / f"{building}_charter.md"
        if not fork_path.exists():
            return False

        charter = self.get_charter(building)
        if not charter:
            return False

        # Get real path (resolve symlink)
        real_path = charter.real_path

        # Write new content
        new_content = fork_path.read_text()
        real_path.write_text(new_content)

        return True


def get_charter_manager() -> CharterManager:
    """Get singleton CharterManager."""
    return CharterManager()
```

#### 6.4 Update Immigration assembly.py charter loading
**File:** `immigration/assembly.py`

```python
# Change from:
CHARTERS_DIR = Path(__file__).parent / "charters"
# To:
CHARTERS_DIR = Path(__file__).parent.parent / "museum" / "charters"
```

#### 6.5 Remove academy/charters/ directory
After moving, remove the empty directory.

### Success Criteria:

#### Automated Verification:
- [ ] Charters in museum: `ls museum/charters/*.md | wc -l` (should be 14+)
- [ ] CharterManager works: `python -c "from museum.charter_manager import get_charter_manager; cm = get_charter_manager(); print(cm.list_charters())"`
- [ ] Fork/merge works: Test in unit test
- [ ] Immigration finds charters: `python immigration/assembly.py build --type researcher --building factory`
- [ ] Tests pass: `pytest testtrack/functional_tests/test_buildings.py museum/tests/ -v`

#### Manual Verification:
- [ ] Charter content correct: `cat museum/charters/factory_charter.md | head -20`

**Validation Command:**
```bash
ls museum/charters/*.md && \
python -c "from museum.charter_manager import get_charter_manager; print(get_charter_manager().list_charters())" && \
python immigration/assembly.py build --type researcher --building factory && \
echo "Phase 6 complete"
```

---

## Phase 7: Update External Imports

**Goal:** Update all files that import from Academy to use new paths (optional - can keep backwards compat).

### Changes Required:

#### 7.1 Update rnd/research.py
```python
# If it uses Academy routing/assembly, update to:
from customs import route_task, get_routing_result
from immigration import AgentBuilder, SkillTree
```

#### 7.2 Update test files
- `testtrack/functional_tests/test_buildings.py`
- `tests/test_auto_wiring.py`

Update to use new import paths.

#### 7.3 Update documentation
- `ARCHITECTURE_PLAN.md`
- `INTEGRATION_GUIDE.md`
- `UNIFIED_SPRINT_PLAN.md`
- `CLAUDE.md`

Update references to Academy split.

### Success Criteria:

#### Automated Verification:
- [ ] All tests pass: `pytest -v`
- [ ] No Academy imports remain (except re-exports): `grep -r "from academy" --include="*.py" | grep -v "__init__.py" | grep -v "# backwards"`
- [ ] Type checking: `uv run pyright`
- [ ] Linting: `uv run ruff check .`

**Validation Command:**
```bash
pytest -v && echo "Phase 7 complete"
```

---

## Phase 8: Create Cartographers

**Goal:** Create cartographers for new buildings.

### Changes Required:

#### 8.1 Create customs_cartographer.py
**File:** `museum/cartographers/customs_cartographer.py`

#### 8.2 Create immigration_cartographer.py
**File:** `museum/cartographers/immigration_cartographer.py`

#### 8.3 Create embassy_cartographer.py
**File:** `museum/cartographers/embassy_cartographer.py`

#### 8.4 Update cartographers __init__.py
Register new cartographers.

### Success Criteria:

#### Automated Verification:
- [ ] Cartographers load: `python -c "from museum.cartographers import customs_cartographer, immigration_cartographer, embassy_cartographer"`
- [ ] Tests pass: `pytest museum/tests/test_cartographer.py -v`

**Validation Command:**
```bash
python -c "from museum.cartographers import customs_cartographer" && \
pytest museum/tests/ -v && echo "Phase 8 complete"
```

---

## Phase 9: Cleanup Academy Shim

**Goal:** Remove Academy directory, leaving only a minimal backwards-compat shim.

### Changes Required:

#### 9.1 Create minimal academy/__init__.py
**File:** `academy/__init__.py`

```python
"""
Academy - DEPRECATED

This module has been split into:
- customs/ - Policy, routing, validation
- immigration/ - Agent assembly, skill tree, swarm
- embassy/ - Provider adapters

Imports here are for backwards compatibility only.
New code should import from the specific buildings.
"""

import warnings

# Re-export from new locations
from customs import (
    TierRouter, route_task, get_routing_result, RoutingResult,
    get_model, ModelSpec,
)
from immigration import (
    SkillTree, ReasoningMode, ModeCatalog,
    AgentBuilder, AgentConfig, SWARM_PROFILES,
    SwarmEngine, SwarmResult,
    StaffingManager,
)
from embassy import EmbassyAdapter

# Deprecation warning (optional - can be noisy)
# warnings.warn(
#     "academy module is deprecated. Import from customs, immigration, or embassy instead.",
#     DeprecationWarning,
#     stacklevel=2
# )

__all__ = [
    # From customs
    "TierRouter", "route_task", "get_routing_result", "RoutingResult",
    "get_model", "ModelSpec",
    # From immigration
    "SkillTree", "ReasoningMode", "ModeCatalog",
    "AgentBuilder", "AgentConfig", "SWARM_PROFILES",
    "SwarmEngine", "SwarmResult",
    "StaffingManager",
    # From embassy
    "EmbassyAdapter",
]
```

#### 9.2 Create academy/embassies/__init__.py shim
**File:** `academy/embassies/__init__.py`

```python
"""Backwards-compat shim - redirects to embassy/"""
from embassy import *
from embassy.base import *
```

#### 9.3 Remove old Academy files
After verification, remove:
- `academy/tier_routing.py`
- `academy/assembly.py`
- `academy/catalog.py`
- `academy/swarm_engine.py`
- `academy/staffing.py`
- `academy/integration.py`
- `academy/models.py`
- `academy/availability.py`
- `academy/tier_escalation.py`
- `academy/quality.py`
- `academy/human_review.py`
- `academy/watchdog.py`
- `academy/synthesis.py`
- `academy/swarm_display.py`
- `academy/router.py`
- `academy/config/` (moved to customs/immigration)
- `academy/embassies/` (except shim)
- `academy/charters/` (moved to museum)

### Success Criteria:

#### Automated Verification:
- [ ] Academy shim works: `python -c "from academy import AgentBuilder, TierRouter"`
- [ ] All tests pass: `pytest -v`
- [ ] No duplicate code: `du -sh academy/` (should be tiny)

**Validation Command:**
```bash
python -c "from academy import AgentBuilder, TierRouter, EmbassyAdapter" && \
pytest -v && echo "Phase 9 complete"
```

---

## Phase 10: Update CLAUDE.md and Documentation

**Goal:** Update documentation to reflect new structure.

### Changes Required:

#### 10.1 Update CLAUDE.md
Add Port Annex to Architecture section:

```markdown
### Port Annex (AI Interface)
| Building | Purpose | Key Files |
|----------|---------|-----------|
| **Customs** | Tier routing, policy, validation | `routing.py`, `models.py` |
| **Immigration** | Agent assembly, skill tree, swarm | `assembly.py`, `skill_tree.py`, `swarm_engine.py` |
| **Embassy** | Provider adapters (Claude, Gemini, etc) | `base.py`, `*/adapter.py` |
| **Port** | LLM transport (Ollama + cloud) | `client.py` |
```

#### 10.2 Update ARCHITECTURE_PLAN.md
Add Port Annex section.

#### 10.3 Update README.md (if exists)
Reflect new structure.

### Success Criteria:

#### Automated Verification:
- [ ] No broken links in docs
- [ ] Building list matches reality

**Validation Command:**
```bash
grep -l "Port Annex" CLAUDE.md ARCHITECTURE_PLAN.md && echo "Phase 10 complete"
```

---

## Testing Strategy

### Unit Tests
- `pytest customs/tests/` - Routing logic
- `pytest immigration/tests/` - Assembly, skill tree, swarm
- `pytest embassy/tests/` - Adapter tests
- `pytest port/tests/` - Client tests

### Integration Tests
- `pytest testtrack/functional_tests/test_buildings.py` - Full building tests
- `pytest tests/test_auto_wiring.py` - Import tests

### Manual Testing Steps
1. Run tier routing: `python customs/routing.py factory --task debug`
2. Build an agent: `python immigration/assembly.py build --type researcher --building factory`
3. Check swarm profiles: `python immigration/swarm_engine.py list`
4. Health check Ollama adapter: `python -c "from embassy.ollama.adapter import OllamaAdapter; print(OllamaAdapter().health_check())"`
5. Run Port client: `python port/client.py "Hello" --tier fast`

---

## Risks & Considerations

1. **Import Cycles**: New cross-building imports could create cycles
   - Mitigation: Use lazy imports, verify with `python -c "import customs; import immigration; import embassy; import port"`

2. **Backwards Compat**: Old imports must continue working
   - Mitigation: Re-export shims in academy/__init__.py, test extensively

3. **Config Path Changes**: Config files move to new locations
   - Mitigation: Update Path constants, test config loading

4. **Memory Integration**: Memory feedback uses routing outcome storage
   - Mitigation: Move carefully, test routing feedback flow

5. **Swarm Engine Depends on Embassies**: swarm_engine imports OllamaAdapter
   - Mitigation: Update import after Embassy move, test swarm execution

---

## Estimated Complexity

| Phase | Complexity | Files Changed | Risk |
|-------|------------|---------------|------|
| 1. Scaffolding | Low | 6 new | Low |
| 2. Customs | Medium | 10+ move | Medium |
| 3. Immigration | High | 8+ move | Medium |
| 4. Embassy | Medium | 6+ move | Low |
| 5. Port Verify | Low | 2 | Low |
| 6. Charters | Low | 15+ move | Low |
| 7. External Imports | Medium | 5+ | Medium |
| 8. Cartographers | Low | 4 new | Low |
| 9. Cleanup | Medium | 15+ delete | Low |
| 10. Documentation | Low | 3 | Low |

**Total Estimate:** 2-3 days of focused work

---

## Sprint Completion Checklist

### Sprint Complete When:
- [ ] All 4 buildings exist: customs, immigration, embassy, port
- [ ] Imports work from new locations: `from customs import ...`
- [ ] Backwards compat works: `from academy import ...`
- [ ] All tests pass: `pytest -v`
- [ ] Type checking passes: `uv run pyright`
- [ ] Linting passes: `uv run ruff check .`
- [ ] Charters in museum: `ls museum/charters/`
- [ ] Documentation updated: CLAUDE.md reflects new structure

---

## References

- Original ticket: User request for Academy split
- Current structure: `academy/__init__.py`, `academy/assembly.py`
- Port structure: `port/__init__.py`, `port/client.py`
- Charters: `academy/charters/` (symlinks to PROTOCOL.md files)
- Tests: `testtrack/functional_tests/test_buildings.py`
