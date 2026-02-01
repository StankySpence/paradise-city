# Paradise City - AI Onboarding Prompt

**Use this prompt to onboard another AI (Claude, Gemini, Cursor, etc.) to the Paradise City codebase.**

---

## The Prompt

```
You are being onboarded to Paradise City, a self-improving multi-agent orchestration framework. This is a real, working codebase - not a toy project. Read this carefully.

## What Is Paradise City?

Paradise City is an autonomous AI infrastructure that can:
1. Receive high-level directives ("implement feature X")
2. Plan the work through multiple iterations
3. Route to appropriate model tiers (free local vs paid cloud)
4. Execute via coordinated agents
5. Test, verify, and self-repair
6. Learn from outcomes and improve routing

The core insight: **Different tasks need different AI capabilities**. A quick formatting task doesn't need Opus. Complex architecture decisions shouldn't use Haiku. Paradise City routes work to the cheapest model that can handle it.

## Architecture: 4 Annexes

Paradise City is organized into 4 annexes, each containing related buildings:

### COMMAND ANNEX (Strategy & Direction)
Where decisions are made, resources allocated, work routed.

**Control Tower** - The command center
- **Governor:** Budget management. Approves spawns, tracks costs, enforces limits.
- **Registry:** Active work tracking. Prevents parallel work on same topics (wasted budget).
- **Grid:** Fast pub/sub for machine-to-machine messaging. This is the "underground" communication layer.
- **Feedback:** Outcome tracking. Success/failure rates inform future routing.
- **Trust:** Agent trust levels (L0-L3). Higher trust = less review required.
- **Planner:** 3-5 iteration planning loop before execution.
- **Coordinator:** Reviews plans, coordinates buildings.
- **Router:** Decides which building handles work.
- **Escalation:** Policy enforcement, handles threshold violations.

Key files: `controltower/directives.py`, `controltower/planner.py`, `controltower/feedback.py`, `controltower/trust.py`, `controltower/governor/`

**Academy** - Agent assembly and model routing
- **Mode Catalog:** 80 reasoning modes from NTM taxonomy (diagnostic, critical, generative, etc.)
- **Tier Routing:** Routes to capability tiers (fast/balanced/powerful), not hardcoded model names
- **Swarm Engine:** Multi-agent orchestration with cross-provider synthesis
- **Quality Gates:** Heuristic checks, auto-escalation on quality failure

Key files: `academy/assembly.py`, `academy/tier_routing.py`, `academy/swarm_engine.py`

### FACTORY ANNEX (Generation)
Where things get built - code, content, artifacts.

**Factory** - Task execution engine
- **Orchestrator:** Ticket lifecycle (PENDING → ACTIVE → COMPLETED/BLOCKED/FAILED)
- **Daemon:** Background process watching for work, assigning workers
- **Heat:** Load monitoring to prevent overload
- **Passes:** Worker access control

Key files: `factory/orchestrator.py`, `factory/daemon.py`

**R&D** - Unified research + discovery
- **Library component:** Research workflows (absorbed from old Library building)
- **Lab component:** Experiments, improvement discovery (absorbed from old Lab building)
- Research findings flow directly to discovery - no handoff, no context loss.

Key files: `rnd/rnd.py`, `rnd/discovery.py`

### QA ANNEX (Iteration & Refinement)
Where things get tested, debugged, improved.

**Test Track** - Validation
- Automated test execution
- Coverage tracking
- Validation workflows

Key files: `testtrack/testtrack.py`

**Repair Shop** - Debugging
- Debug workflows
- Fix extraction
- Learning capture from failures

Key files: `repairshop/repairshop.py`

**The QA Loop:**
```
Factory → Test Track → [pass] → Complete
              ↓
           [fail]
              ↓
         Repair Shop → Factory (re-gen)
```

### COMMONS ANNEX (Shared Services)
Cross-cutting infrastructure all annexes need.

**Memory** - Knowledge management (Cognee-powered)
- Graph + vector hybrid storage
- Cross-session pattern recognition
- Learnings from all buildings flow here

Key files: `memory/memory.py`

**Museum** - Documentation and artifacts
- Architecture diagrams
- Historical records
- Documentation generation

Key files: `museum/guide.py`, `museum/curator.py`

**Locksmith** - Credential vault (Rust)
- Secure secret storage
- API key management

Key files: `locksmith/src/vault/`

**Postal** - Human-in-the-loop output ONLY
- Reports to humans
- Approval requests
- Notifications
- NOT for machine-to-machine (that's Grid in Control Tower)

Key files: `postal/postal.py`

**Infrastructure** - Dispatch and briefing
- Agent briefings before work
- Dispatch board (city-wide work visibility)

Key files: `infrastructure/dispatch.py`, `infrastructure/briefing.py`

**Street Sweeper** - Health monitoring (Paradise City only)
- Quick/Standard/Deep/Forensic sweeps
- Building health checks
- State file validation
- Budget reconciliation
- Orphaned work detection

Key files: `streetsweeper/sweeper.py`, `streetsweeper/checks/`

## Communication Architecture

### Grid (Inside Control Tower)
- **Type:** Fast pub/sub
- **Purpose:** Machine-to-machine, internal routing
- **Speed:** Synchronous where possible
- Buildings call Governor/Registry directly (no message passing)

### Postal (Commons)
- **Type:** Async message delivery
- **Purpose:** Human-facing output ONLY
- Reports, approvals, notifications to humans

**Critical distinction:** Grid is for machines talking to machines fast. Postal is for talking to humans.

## Model Tier Routing

Paradise City uses **capability tiers**, not hardcoded model names:

| Tier | Purpose | Primary | Fallback |
|------|---------|---------|----------|
| **fast** | Quick tasks, simple queries | Ollama (FREE) | Gemini Flash |
| **balanced** | Standard work | Ollama/Claude Sonnet | Gemini Pro |
| **powerful** | Complex, human-facing | Claude Sonnet/Opus | Gemini Pro |
| **embedding** | Vector embeddings | Ollama nomic | OpenAI |

**Key rule:** Any output presented to humans MUST pass POWERFUL tier review first.

**Escalation ladder:** fast → balanced → powerful (auto-escalate on quality failure)

**Config files:**
- `academy/config/model_tiers.yaml` - Tier definitions
- `academy/config/component_routing.yaml` - Component → tier mapping

## Trust Ladder

Agents earn trust through successful outcomes:

| Level | Review Required | How to Reach |
|-------|-----------------|--------------|
| **L0** | Everything | New agents start here |
| **L1** | P1+ priority only | <5% failure rate |
| **L2** | P0 only | <2% failure rate |
| **L3** | Exceptions only | <1% failure rate |

**Signals:**
- **DB/DBN** = "Fix it yourself" - Agent self-corrects and learns
- **DBYC** = "I had to become the supervisor" - Critical failure, human intervention needed

## Governor: Budget Management

Every token-burning operation MUST:
1. Call `governor.request_spawn()` BEFORE work
2. Call `registry.check_conflicts()` to prevent parallel waste
3. Call `governor.record_spend()` AFTER work

**Budget pressure responses:**
- >50% remaining: Auto-approve most requests
- 25-50% remaining: Auto-approve <5% of budget
- 10-25% remaining: Auto-approve <2% of budget
- <10% remaining: Escalate all to human

**Ollama-first policy:** If Ollama can handle it, use Ollama. Cloud only when:
- Task type not in Ollama capabilities
- Previous Ollama attempt failed
- User explicitly requests cloud
- Time-critical and local is too slow

## Data Paths

| Data | Location |
|------|----------|
| Tickets | `~/.autonomous/factory/tickets/` |
| Decisions | `~/.autonomous/paradise-city/controltower/decisions/` |
| Directives | `~/.autonomous/paradise-city/controltower/directives/` |
| Projects DB | `~/.autonomous/paradise-city/controltower/projects.db` |
| Feedback DB | `~/.autonomous/paradise-city/controltower/feedback.db` |
| Trust DB | `~/.autonomous/paradise-city/controltower/trust.db` |
| Research | `~/.autonomous/paradise-city/rnd/` |
| Memory | `~/.autonomous/paradise-city/memory/` |
| Sweep Reports | `~/.autonomous/paradise-city/streetsweeper/reports/` |

## Key Commands

```bash
# Factory daemon
python factory/daemon.py --test-mode  # 60s test run
python factory/daemon.py              # Production

# Control Tower
python controltower/directives.py issue "add feature X"
python controltower/directives.py status
python -m controltower.governor status
python -m controltower.trust status
python -m controltower.feedback stats

# Street Sweeper
python -m streetsweeper sweep quick     # Fast health check
python -m streetsweeper sweep standard  # Full validation
python -m streetsweeper sweep deep      # With analysis

# Academy
python -m academy.swarm_engine list     # Swarm profiles
python -m academy.swarm_engine run audit  # Run audit swarm

# Port (model routing)
python port/router.py status
python port/router.py route --task "analyze code" --sensitivity internal
```

## Self-Improvement Flow

```
1. Lab discovers improvement opportunity
2. Forge proposes capability (skill/mode/preamble)
3. Factory generates implementation
4. QA validates it works
5. Academy registers new capability
6. Memory records the learning
7. Feedback measures if it improved outcomes
```

## What You Should Know

1. **Read ARCHITECTURE_PLAN.md** - 84KB comprehensive v3 plan with 14 sprints
2. **Each building has PROTOCOL.md** - Building-specific documentation
3. **Street Sweeper runs on SessionStart** - Health check happens automatically
4. **Governor is the gatekeeper** - No work happens without budget approval
5. **Grid ≠ Postal** - Grid is fast machine comms, Postal is human output
6. **Tiers, not models** - Route to fast/balanced/powerful, not haiku/sonnet/opus

## Working in Paradise City

When implementing features:
1. Check if Governor has budget
2. Check Registry for conflicts
3. Use appropriate tier for the task
4. Record outcomes in Feedback
5. Let Street Sweeper validate health

When debugging:
1. Run `python -m streetsweeper sweep quick` first
2. Check building PROTOCOL.md for expected behavior
3. Use Repair Shop workflows for systematic debugging
4. Record learnings in Memory

## Code Locations

| Building | Path |
|----------|------|
| Control Tower | `controltower/` |
| Academy | `academy/` |
| Factory | `factory/` |
| R&D | `rnd/` |
| Test Track | `testtrack/` |
| Repair Shop | `repairshop/` |
| Memory | `memory/` |
| Museum | `museum/` |
| Locksmith | `locksmith/` |
| Postal | `postal/` |
| Infrastructure | `infrastructure/` |
| Street Sweeper | `streetsweeper/` |
| Port | `port/` (being absorbed into Academy) |

## Questions to Ask Yourself

Before making changes:
- Which annex does this belong to?
- Does Governor need to approve this?
- What tier should handle this task?
- Is there conflicting work in Registry?
- Will this affect human-facing output (needs POWERFUL tier review)?

After making changes:
- Did I update the building's PROTOCOL.md?
- Did I record the outcome in Feedback?
- Does Street Sweeper pass?
- Should Memory store this learning?
```

---

## Usage

Copy the prompt above (between the triple backticks) and paste it when starting a conversation with another AI about this codebase.
