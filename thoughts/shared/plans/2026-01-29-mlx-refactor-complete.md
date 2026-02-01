# Paradise City Complete Refactor: MLX Primary + Cleanup

**Date:** 2026-01-29
**Branch:** `refactor/mlx-primary`
**Scope:** MLX as primary provider, Ollama fallback, stale terminology cleanup, model consolidation

---

## Executive Summary

This refactor accomplishes three goals:
1. **MLX Primary** - Apple Silicon optimized inference as the default
2. **Ollama Fallback** - Keep Ollama for model availability gaps and multi-machine scenarios
3. **Codebase Cleanup** - Remove stale Academy references, consolidate model configs, fix TODOs

**Why MLX Primary:**
- M4 Max laptop + M4 Mini = 100% Apple Silicon fleet
- MLX is purpose-built for unified memory architecture
- 10-30% faster token generation vs llama.cpp/GGUF
- Native quantization support
- Growing model ecosystem (mlx-community on HuggingFace)

---

## Current State Analysis

### Model Hardcoding Locations (MUST CONSOLIDATE)

| File | Models | Action |
|------|--------|--------|
| `embassy/ollama/adapter.py:70-98` | MODEL_CATALOG dict | Keep for Ollama fallback |
| `port/client.py:74-79` | DEFAULT_MODELS (inconsistent) | DELETE - use config |
| `core/rejection_handler.py:77-90` | Task→model mapping | Refactor to use ModelResolver |
| `customs/config/model_tiers.yaml` | Tier definitions | UPDATE - add MLX |
| `customs/config/providers.json` | Provider configs | UPDATE - add MLX primary |
| `docs/MAC_MINI_SETUP.md` | Setup docs | UPDATE |
| `immigration/swarm_profiles/local_quick.json` | Swarm config | UPDATE |
| `memory/core/config.py` | Embedding config | UPDATE |
| `memory/config.py` | Duplicate config | CONSOLIDATE |

### Stale "Academy" References (39 .py files)

**Active code to fix:**
- `port/client.py` - Comment referencing Academy
- `streetsweeper/checks/` - Building validation
- `core/terminology.py` - Already marks as deprecated (good)
- `museum/cartographers/academy_cartographer.py` - Rename to `legacy_cartographer.py`
- Multiple docstrings and comments

**Already handled:**
- `.archive/academy_deprecated/` - Archived, not imported
- Plan documents - Historical references OK

### TODOs to Address

| File | Line | TODO | Action |
|------|------|------|--------|
| `factory/spawner.py:336` | Integrate actual briefing | Fix - briefing exists |
| `factory/lifecycle.py:337` | Get actual model from spawn context | Fix - pass through |
| `factory/lifecycle.py:341` | Track actual costs | Fix - Governor integration |
| `museum/cartographer_base.py:96` | Postal integration | Fix or remove |
| `controltower/slack_alerter.py:175` | AnomalyDetector callbacks | Fix or document limitation |
| `controltower/monitoring_integration.py:89` | Inverted threshold logic | Remove if not needed |

### Cognee Dependency Issue

`pyproject.toml` has `cognee[ollama]>=0.5.1` - Memory v2 uses Cognee for embeddings.

**Options:**
1. Keep Ollama for embeddings only (MLX doesn't have native embedding support yet)
2. Use sentence-transformers with MLX backend
3. Keep Cognee but make embedding model configurable

**Recommendation:** Option 1 for now - embeddings stay on Ollama, inference moves to MLX.

---

## Architecture: MLX + Ollama Hybrid

```
┌─────────────────────────────────────────────────────────────────┐
│                         PORT CLIENT                              │
│  Tier Routing: fast → balanced → powerful → embedding            │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                      MODEL RESOLVER                              │
│  Single source of truth: customs/config/model_tiers.yaml        │
│  Reads: tier + task_type + privacy_level → provider + model     │
└────────────────────────┬────────────────────────────────────────┘
                         │
          ┌──────────────┴──────────────┐
          ▼                              ▼
┌─────────────────────┐      ┌─────────────────────┐
│   MLX ADAPTER       │      │   OLLAMA ADAPTER    │
│   (PRIMARY)         │      │   (FALLBACK)        │
├─────────────────────┤      ├─────────────────────┤
│ Text Gen: YES       │      │ Text Gen: YES       │
│ Streaming: YES      │      │ Streaming: YES      │
│ Embeddings: NO      │      │ Embeddings: YES     │◄── Embedding requests
│ Cost: $0            │      │ Cost: $0            │
│ Privacy: LOCAL      │      │ Privacy: LOCAL      │
└─────────────────────┘      └─────────────────────┘
          │                              │
          ▼                              ▼
┌─────────────────────┐      ┌─────────────────────┐
│ mlx-community/      │      │ ollama.com models   │
│ HuggingFace models  │      │ (GGUF format)       │
└─────────────────────┘      └─────────────────────┘
```

### Fallback Chain

```yaml
# New model_tiers.yaml structure
tiers:
  fast:
    primary:
      provider: mlx
      model: mlx-community/Llama-3.2-3B-Instruct-4bit
    fallbacks:
      - provider: ollama
        model: llama3.2:3b
      - provider: gemini
        model: gemini-flash

  balanced:
    primary:
      provider: mlx
      model: mlx-community/Llama-3.1-8B-Instruct-4bit
    fallbacks:
      - provider: ollama
        model: llama3.1:8b
      - provider: gemini
        model: gemini-pro

  powerful:
    primary:
      provider: mlx
      model: mlx-community/Qwen2.5-32B-Instruct-4bit
    fallbacks:
      - provider: ollama
        model: nemotron-3-nano
      - provider: claude
        model: claude-sonnet

  embedding:
    # MLX doesn't have embedding support - Ollama only
    primary:
      provider: ollama
      model: nomic-embed-text
    fallbacks:
      - provider: ollama
        model: mxbai-embed-large
```

---

## Sprint Plan

### Sprint 1: MLX Embassy Adapter
**Goal:** Create `embassy/mlx/` that matches OllamaAdapter interface
**Demoable:** `python -m embassy.mlx.adapter query "Hello world"`

#### Tasks

##### Task 1.1: Create MLX adapter skeleton
- **File:** `embassy/mlx/__init__.py`, `embassy/mlx/adapter.py`
- **Change:** Implement `MLXAdapter(EmbassyAdapter)` with:
  - `execute()` - Text generation
  - `execute_stream()` - Streaming generation
  - `health_check()` - Model availability check
  - `get_models()` - List downloaded models
  - `estimate_cost()` - Always returns $0
  - `select_model()` - Task-aware model selection
- **Validation:**
  ```bash
  python -c "from embassy.mlx import MLXAdapter; print(MLXAdapter().health_check())"
  ```

##### Task 1.2: Add MLX model catalog
- **File:** `embassy/mlx/adapter.py`
- **Change:** Define MODEL_CATALOG matching Ollama's structure:
  ```python
  MODEL_CATALOG = {
      "llama-3.2-3b": ModelConfig(
          name="mlx-community/Llama-3.2-3B-Instruct-4bit",
          context_length=8192,
          capabilities=[Capability.TEXT, Capability.CODE],
          task_types=["quick_query", "formatting"],
      ),
      # ... more models
  }
  ```
- **Validation:**
  ```bash
  python -c "from embassy.mlx.adapter import MODEL_CATALOG; print(list(MODEL_CATALOG.keys()))"
  ```

##### Task 1.3: Implement streaming
- **File:** `embassy/mlx/adapter.py`
- **Change:** Use `mlx_lm.generate()` with streaming callback
- **Validation:**
  ```bash
  python -m embassy.mlx.adapter stream "Write a haiku"
  ```

##### Task 1.4: Add to Embassy registry
- **File:** `embassy/__init__.py`
- **Change:** Add `get_mlx_adapter()` lazy loader
- **Validation:**
  ```bash
  python -c "from embassy import get_mlx_adapter; print(get_mlx_adapter())"
  ```

##### Task 1.5: Create CHARTER.md
- **File:** `embassy/mlx/CHARTER.md`
- **Change:** Document capabilities, anti-patterns, allowed tools
- **Validation:** File exists with required sections

### Sprint 1 Complete When:
- [ ] `python -m embassy.mlx.adapter query "test"` returns response
- [ ] `python -m embassy.mlx.adapter stream "test"` streams tokens
- [ ] `python -m embassy.mlx.adapter health` returns available=True
- [ ] `from embassy import get_mlx_adapter` works

---

### Sprint 2: Update Customs Config
**Goal:** MLX as primary in tier routing, Ollama as fallback
**Demoable:** `python -m customs.routing route --task "test" --tier fast` shows MLX

#### Tasks

##### Task 2.1: Update providers.json
- **File:** `customs/config/providers.json`
- **Change:** Add MLX provider with priority=1, demote Ollama to priority=2
- **Validation:**
  ```bash
  python -c "import json; d=json.load(open('customs/config/providers.json')); print([p['name'] for p in d['providers']])"
  ```

##### Task 2.2: Update model_tiers.yaml
- **File:** `customs/config/model_tiers.yaml`
- **Change:** MLX models as primary, Ollama in fallbacks
- **Validation:**
  ```bash
  python -c "import yaml; d=yaml.safe_load(open('customs/config/model_tiers.yaml')); print(d['tiers']['fast']['primary'])"
  ```

##### Task 2.3: Update component_routing.yaml
- **File:** `customs/config/component_routing.yaml`
- **Change:** Ensure building→tier mappings unchanged (only provider changes)
- **Validation:** No behavior change for building routing

##### Task 2.4: Create ModelResolver consolidation
- **File:** `customs/resolver.py` (new)
- **Change:** Single class that reads all config and resolves tier→provider→model
- **Validation:**
  ```bash
  python -c "from customs.resolver import ModelResolver; r=ModelResolver(); print(r.resolve('fast'))"
  ```

### Sprint 2 Complete When:
- [ ] `customs.routing` returns MLX as primary for all non-embedding tiers
- [ ] Ollama appears in fallback chains
- [ ] Embedding tier still uses Ollama primary
- [ ] ModelResolver tested with all tiers

---

### Sprint 3: Port Client Integration
**Goal:** Port uses ModelResolver, removes hardcoded models
**Demoable:** `python -m port.client execute --task "test"` uses MLX

#### Tasks

##### Task 3.1: Remove DEFAULT_MODELS
- **File:** `port/client.py`
- **Change:** Delete lines 74-79, use ModelResolver instead
- **Validation:**
  ```bash
  grep -n "DEFAULT_MODELS" port/client.py  # Should return nothing
  ```

##### Task 3.2: Integrate ModelResolver
- **File:** `port/client.py`
- **Change:** Import and use `customs.resolver.ModelResolver` for tier→model
- **Validation:**
  ```bash
  python -m port.client status  # Shows MLX as available
  ```

##### Task 3.3: Update fallback logic
- **File:** `port/client.py`
- **Change:** Use fallback chain from ModelResolver, not hardcoded
- **Validation:**
  ```bash
  # Kill MLX, verify Ollama fallback works
  python -m port.client execute --task "test" --tier fast
  ```

##### Task 3.4: Fix rejection_handler
- **File:** `core/rejection_handler.py`
- **Change:** Remove hardcoded model names (lines 77-90), use ModelResolver
- **Validation:**
  ```bash
  grep -n "llama3.2" core/rejection_handler.py  # Should return nothing
  ```

### Sprint 3 Complete When:
- [ ] No hardcoded model names in `port/client.py`
- [ ] No hardcoded model names in `core/rejection_handler.py`
- [ ] Port client uses MLX by default
- [ ] Fallback to Ollama works when MLX unavailable

---

### Sprint 4: Memory & Embeddings
**Goal:** Embeddings stay on Ollama, inference uses MLX
**Demoable:** `python -m memory.cli search "test"` works with new routing

#### Tasks

##### Task 4.1: Consolidate memory config
- **File:** `memory/config.py`, `memory/core/config.py`
- **Change:** Single config source, remove duplication
- **Validation:**
  ```bash
  # Only one config file should have embedding_model
  grep -l "embedding_model" memory/*.py memory/core/*.py
  ```

##### Task 4.2: Separate embedding from inference routing
- **File:** `memory/ingestion/embeddings.py`
- **Change:** Explicitly use Ollama for embeddings (not tier routing)
- **Validation:**
  ```bash
  python -c "from memory.ingestion.embeddings import get_embedding; print(len(get_embedding('test')))"
  ```

##### Task 4.3: Update Memory CLI
- **File:** `memory/cli.py`
- **Change:** Remove Academy references in docstrings
- **Validation:**
  ```bash
  grep -i "academy" memory/cli.py  # Should return nothing
  ```

### Sprint 4 Complete When:
- [ ] Embeddings work via Ollama
- [ ] Memory search uses new routing for LLM calls
- [ ] No duplicate config between memory/config.py and memory/core/config.py

---

### Sprint 5: Stale Terminology Cleanup
**Goal:** Remove all active Academy references
**Demoable:** `grep -r "academy" --include="*.py" | grep -v ".archive" | wc -l` returns 0 (excluding terminology.py)

#### Tasks

##### Task 5.1: Rename academy_cartographer
- **File:** `museum/cartographers/academy_cartographer.py` → `legacy_cartographer.py`
- **Change:** Rename file, update imports in `museum/cartographers/__init__.py`
- **Validation:**
  ```bash
  ls museum/cartographers/academy_cartographer.py  # Should fail
  ls museum/cartographers/legacy_cartographer.py   # Should exist
  ```

##### Task 5.2: Update docstrings and comments
- **Files:** All 39 files with Academy references
- **Change:** Replace "Academy" with "Port Annex" or "Customs/Immigration/Embassy" as appropriate
- **Validation:**
  ```bash
  grep -r "academy" --include="*.py" . | grep -v ".archive" | grep -v "terminology.py" | wc -l
  # Should return 0
  ```

##### Task 5.3: Update streetsweeper checks
- **File:** `streetsweeper/checks/buildings.py`, `streetsweeper/checks/agent_validation.py`
- **Change:** Remove Academy from building list, add Port Annex buildings
- **Validation:**
  ```bash
  python -m streetsweeper sweep quick  # No Academy warnings
  ```

##### Task 5.4: Clean up port/client.py comment
- **File:** `port/client.py`
- **Change:** Remove Academy reference in docstring (line ~68)
- **Validation:**
  ```bash
  grep -i "academy" port/client.py  # Should return nothing
  ```

### Sprint 5 Complete When:
- [ ] Zero Academy references in active Python code (excluding terminology.py)
- [ ] Street Sweeper passes without Academy warnings
- [ ] All imports updated for renamed files

---

### Sprint 6: TODO Cleanup
**Goal:** Address all TODOs or document as intentional limitations
**Demoable:** `grep -r "TODO" --include="*.py" . | wc -l` reduced by 6

#### Tasks

##### Task 6.1: Fix spawner briefing
- **File:** `factory/spawner.py:336`
- **Change:** Import and use `infrastructure.briefing.get_briefing()`
- **Validation:**
  ```bash
  grep "Standard briefing" factory/spawner.py  # Should return nothing
  ```

##### Task 6.2: Fix lifecycle model tracking
- **File:** `factory/lifecycle.py:337`
- **Change:** Pass model from spawn context through to completion record
- **Validation:** Model field populated in completion records

##### Task 6.3: Fix lifecycle cost tracking
- **File:** `factory/lifecycle.py:341`
- **Change:** Get cost from Port response, pass to Governor
- **Validation:** Cost field populated in completion records

##### Task 6.4: Fix or remove cartographer Postal TODO
- **File:** `museum/cartographer_base.py:96`
- **Change:** Either implement Postal integration or remove TODO if not needed
- **Validation:** No TODO in file

##### Task 6.5: Document AnomalyDetector limitation
- **File:** `controltower/slack_alerter.py:175`
- **Change:** Convert TODO to documented limitation or implement
- **Validation:** Either implemented or documented

##### Task 6.6: Remove unused threshold TODO
- **File:** `controltower/monitoring_integration.py:89`
- **Change:** Remove if not needed, implement if needed
- **Validation:** No TODO in file

### Sprint 6 Complete When:
- [ ] All 6 TODOs addressed
- [ ] No new TODOs introduced
- [ ] Tests pass

---

### Sprint 7: Documentation & Dependencies
**Goal:** Update all docs, pyproject.toml, setup guides
**Demoable:** Fresh clone + setup works with MLX primary

#### Tasks

##### Task 7.1: Update pyproject.toml
- **File:** `pyproject.toml`
- **Change:** Add `mlx-lm>=0.20.0` to core dependencies, keep cognee[ollama]
- **Validation:**
  ```bash
  uv pip install -e ".[dev]"
  python -c "import mlx_lm; print(mlx_lm.__version__)"
  ```

##### Task 7.2: Update MAC_MINI_SETUP.md
- **File:** `docs/MAC_MINI_SETUP.md`
- **Change:** Add MLX model download instructions, update architecture diagram
- **Validation:** Doc is accurate for new setup

##### Task 7.3: Update CLAUDE.md
- **File:** `CLAUDE.md`
- **Change:** Update model tier table, remove Academy references
- **Validation:** Doc reflects current architecture

##### Task 7.4: Update port/PROTOCOL.md
- **File:** `port/PROTOCOL.md`
- **Change:** MLX as primary in tier table
- **Validation:** Doc matches config

##### Task 7.5: Update ARCHITECTURE_PLAN.md
- **File:** `ARCHITECTURE_PLAN.md`
- **Change:** Update model references, mark Academy migration complete
- **Validation:** Doc reflects current state

##### Task 7.6: Update memory/PROTOCOL.md
- **File:** `memory/PROTOCOL.md`
- **Change:** Document Ollama-for-embeddings, MLX-for-inference split
- **Validation:** Doc is accurate

### Sprint 7 Complete When:
- [ ] `uv pip install -e ".[dev]"` installs mlx-lm
- [ ] All PROTOCOL.md files accurate
- [ ] MAC_MINI_SETUP.md has MLX instructions
- [ ] CLAUDE.md has no Academy references

---

### Sprint 8: Testing & Validation
**Goal:** Full integration test with MLX primary
**Demoable:** `pytest` passes, integration_test.py passes

#### Tasks

##### Task 8.1: Update test_cloud_adapters.py
- **File:** `port/tests/test_cloud_adapters.py`
- **Change:** Add MLX adapter tests
- **Validation:**
  ```bash
  pytest port/tests/test_cloud_adapters.py -v
  ```

##### Task 8.2: Update test_auto_wiring.py
- **File:** `tests/test_auto_wiring.py`
- **Change:** Update model references from ollama:nemotron to mlx:llama
- **Validation:**
  ```bash
  pytest tests/test_auto_wiring.py -v
  ```

##### Task 8.3: Run integration test
- **File:** `integration_test.py`
- **Change:** Ensure MLX is used for non-embedding tiers
- **Validation:**
  ```bash
  python integration_test.py
  ```

##### Task 8.4: Run Street Sweeper
- **Command:** `python -m streetsweeper sweep deep`
- **Change:** All checks pass
- **Validation:** Exit code 0, no errors

##### Task 8.5: Test swarm engine
- **File:** `immigration/swarm_engine.py`
- **Change:** Verify swarm uses MLX by default
- **Validation:**
  ```bash
  python -m immigration.swarm_engine run audit --dry-run
  ```

### Sprint 8 Complete When:
- [ ] `pytest` passes
- [ ] `python integration_test.py` passes
- [ ] Street Sweeper deep scan passes
- [ ] Swarm engine works with MLX

---

## MLX Model Download Commands

Run after Sprint 7 completes:

```bash
# Fast tier
python -m mlx_lm.convert --hf-path meta-llama/Llama-3.2-3B-Instruct -q 4bit

# Balanced tier
python -m mlx_lm.convert --hf-path meta-llama/Llama-3.1-8B-Instruct -q 4bit

# Powerful tier (requires 32GB+ RAM for conversion)
python -m mlx_lm.convert --hf-path Qwen/Qwen2.5-32B-Instruct -q 4bit

# Or use pre-converted from mlx-community:
pip install huggingface_hub
huggingface-cli download mlx-community/Llama-3.2-3B-Instruct-4bit
huggingface-cli download mlx-community/Llama-3.1-8B-Instruct-4bit
huggingface-cli download mlx-community/Qwen2.5-32B-Instruct-4bit
```

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| MLX model not available | Fallback chain to Ollama |
| MLX slower than expected | Benchmark before committing, keep Ollama option |
| Cognee breaks without Ollama | Embeddings stay on Ollama |
| Streaming API different | Wrap in common interface |
| M4 Mini memory constraints | Use 4-bit quantization, smaller models |

---

## Success Criteria

1. **Performance:** MLX inference ≥ Ollama speed (measure before/after)
2. **Reliability:** All tests pass, Street Sweeper clean
3. **Cleanliness:** Zero Academy references in active code
4. **Consolidation:** Single source of truth for model config
5. **Documentation:** All docs accurate and updated

---

## Rollback Plan

If MLX causes issues:
1. Set `MLX_DISABLED=1` environment variable
2. ModelResolver falls back to Ollama-first
3. No code changes needed

---

## References

- [MLX LM GitHub](https://github.com/ml-explore/mlx-lm)
- [MLX Community on HuggingFace](https://huggingface.co/mlx-community)
- [Apple MLX Documentation](https://ml-explore.github.io/mlx/)
- [WWDC25: Explore LLMs on Apple Silicon](https://developer.apple.com/videos/play/wwdc2025/298/)
