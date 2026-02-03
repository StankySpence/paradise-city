# Stream B: OpenClaw Mayor Integration - Hyper-Detailed Plan

## Overview

**Goal**: Complete the OpenClaw Mayor integration - bringing a Claude-powered "Mayor" into Paradise City that runs in an isolated Docker container, receives instructions via Slack, and suggests directives to Control Tower.

**LLM Provider**: Cerebras (fast inference via `embassy/cerebras/adapter.py`)

**Branch**: `stream-b/openclaw-mayor`
**Base Commit**: `907864a` (scaffolding already merged)

---

## Current State Analysis

### Already Completed (in scaffolding commit)

| Component | Status | Location |
|-----------|--------|----------|
| Jail Manager | ✅ Complete | `jail/containers/manager.py` |
| Circuit Breaker | ✅ Complete | `jail/circuit_breaker/breaker.py` |
| Security Policies | ✅ Complete | `jail/containers/policies.py` |
| Network Whitelist | ✅ Complete | `jail/network/whitelist.py`, `jail/config/openclaw.yaml` |
| Firewall Manager | ✅ Complete | `jail/network/firewall.py` |
| Suggestions API | ✅ Complete | `controltower/suggestions_api.py` |
| Trust Tracker | ✅ Complete | In `suggestions_api.py` |
| Mayor Tools Schema | ✅ Complete | `jail/containers/openclaw/mayor/tools.py` |
| Mayor Main Loop (skeleton) | ✅ Complete | `jail/containers/openclaw/mayor/main.py` |
| Docker Compose | ✅ Complete | `jail/containers/openclaw/docker-compose.yml` |
| Dockerfile | ✅ Complete | `jail/containers/openclaw/Dockerfile` |
| Start/Stop Scripts | ✅ Complete | `scripts/start-mayor.sh`, `scripts/stop-mayor.sh` |

### Dependencies/Blockers

| Blocker | Description | Status | Resolution |
|---------|-------------|--------|------------|
| **Cerebras Integration** | Mayor needs Cerebras API for LLM calls (per user requirement) | ⚠️ Requires wiring | Wire Cerebras adapter into Mayor main.py |
| **Slack Bot Setup** | Need Slack app credentials in MASTER_KEYS.env | ⚠️ External | User creates Slack app, adds tokens |
| **Stream A Completion** | Observability + token budgets add value but not blocking | ℹ️ Nice-to-have | Can proceed without |

---

## Phased Implementation Plan

### Phase 1: Cerebras Integration into Mayor
**Dependency**: None (can start immediately)
**Estimated Tasks**: 6

#### Task 1.1: Update Mayor Dockerfile for Cerebras
- **File**: `jail/containers/openclaw/Dockerfile`
- **Change**: Add cerebras-cloud-sdk to pip install
- **Agent**: implementer (haiku)
- **Validation**:
  ```bash
  docker build -t openclaw-mayor-test jail/containers/openclaw/ && \
  docker run --rm openclaw-mayor-test python -c "import cerebras_cloud_sdk; print('OK')"
  ```

#### Task 1.2: Create Cerebras wrapper in Mayor
- **File**: `jail/containers/openclaw/mayor/cerebras_client.py` (new)
- **Change**: Create thin wrapper for Cerebras API calls with retry logic
- **Agent**: implementer (sonnet)
- **Code Sketch**:
  ```python
  """Cerebras client for Mayor LLM calls."""
  import os
  from cerebras_cloud_sdk import Cerebras

  CEREBRAS_API_KEY = os.environ.get("CEREBRAS_API_KEY")
  DEFAULT_MODEL = "llama-3.3-70b"  # Fast, high quality

  class MayorCerebrasClient:
      def __init__(self, model: str = DEFAULT_MODEL):
          self.client = Cerebras(api_key=CEREBRAS_API_KEY)
          self.model = model

      async def complete(self, system: str, messages: list[dict], tools: list[dict] = None) -> dict:
          """Complete a conversation with optional tool use."""
          # Implementation
  ```
- **Validation**:
  ```bash
  python -c "from mayor.cerebras_client import MayorCerebrasClient; print('OK')"
  ```

#### Task 1.3: Wire Cerebras client into main.py
- **File**: `jail/containers/openclaw/mayor/main.py`
- **Change**: Replace Anthropic client with Cerebras client, update main loop
- **Agent**: implementer (sonnet)
- **Dependencies**: 1.2
- **Validation**:
  ```bash
  grep -l "MayorCerebrasClient" jail/containers/openclaw/mayor/main.py
  ```

#### Task 1.4: Update docker-compose.yml with Cerebras env var
- **File**: `jail/containers/openclaw/docker-compose.yml`
- **Change**: Add `CEREBRAS_API_KEY=${CEREBRAS_API_KEY}` to environment
- **Agent**: implementer (haiku)
- **Validation**:
  ```bash
  grep "CEREBRAS_API_KEY" jail/containers/openclaw/docker-compose.yml
  ```

#### Task 1.5: Document Cerebras API key setup
- **File**: `jail/containers/openclaw/README.md` (new)
- **Change**: Document required env vars and setup steps
- **Agent**: documentor (haiku)
- **Validation**:
  ```bash
  test -f jail/containers/openclaw/README.md && grep "CEREBRAS_API_KEY" jail/containers/openclaw/README.md
  ```

#### Task 1.6: Integration test - Mayor starts with Cerebras
- **File**: `jail/tests/test_mayor_startup.py` (new)
- **Change**: Test that Mayor initializes Cerebras client correctly
- **Agent**: implementer (sonnet)
- **Dependencies**: 1.1, 1.2, 1.3, 1.4
- **Validation**:
  ```bash
  PYTHONPATH=jail/containers/openclaw pytest jail/tests/test_mayor_startup.py -v
  ```

### Phase 1 Success Criteria:
- [x] Docker image builds with Cerebras SDK
- [x] Mayor main.py uses Cerebras for LLM calls
- [x] Container starts without errors (mocked Slack) ✅ Verified 2026-02-03
- [x] README documents setup

---

### Phase 2: Slack Integration
**Dependency**: User creates Slack app (external)
**Estimated Tasks**: 8

#### Task 2.1: Create Slack bot module
- **File**: `jail/containers/openclaw/mayor/slack_bot.py` (new)
- **Change**: Implement Slack Bot using Socket Mode for real-time messaging
- **Agent**: implementer (sonnet)
- **Code Sketch**:
  ```python
  """Slack bot for Mayor - receives messages and sends responses."""
  import os
  from slack_bolt import App
  from slack_bolt.adapter.socket_mode import SocketModeHandler

  SLACK_BOT_TOKEN = os.environ.get("SLACK_BOT_TOKEN")
  SLACK_APP_TOKEN = os.environ.get("SLACK_APP_TOKEN")

  class MayorSlackBot:
      def __init__(self, on_message_callback):
          self.app = App(token=SLACK_BOT_TOKEN)
          self.on_message = on_message_callback
          self._setup_handlers()

      def _setup_handlers(self):
          @self.app.event("app_mention")
          def handle_mention(event, say):
              # Process message through Mayor and respond
              pass

      def start(self):
          handler = SocketModeHandler(self.app, SLACK_APP_TOKEN)
          handler.start()
  ```
- **Validation**:
  ```bash
  python -c "from mayor.slack_bot import MayorSlackBot; print('OK')"
  ```

#### Task 2.2: Update Dockerfile for Slack dependencies
- **File**: `jail/containers/openclaw/Dockerfile`
- **Change**: Add slack-bolt and slack-sdk to pip install
- **Agent**: implementer (haiku)
- **Dependencies**: 1.1
- **Validation**:
  ```bash
  docker build -t openclaw-mayor-test jail/containers/openclaw/ && \
  docker run --rm openclaw-mayor-test python -c "from slack_bolt import App; print('OK')"
  ```

#### Task 2.3: Wire Slack bot into main.py
- **File**: `jail/containers/openclaw/mayor/main.py`
- **Change**: Initialize Slack bot, connect to message callback
- **Agent**: implementer (sonnet)
- **Dependencies**: 2.1, 1.3
- **Validation**:
  ```bash
  grep -l "MayorSlackBot" jail/containers/openclaw/mayor/main.py
  ```

#### Task 2.4: Implement message processing pipeline
- **File**: `jail/containers/openclaw/mayor/message_processor.py` (new)
- **Change**: Process incoming Slack messages → Cerebras → Tool calls → Response
- **Agent**: implementer (sonnet)
- **Dependencies**: 1.2, 2.1
- **Code Sketch**:
  ```python
  """Message processing pipeline for Mayor."""
  from .cerebras_client import MayorCerebrasClient
  from .tools import MAYOR_TOOLS

  class MessageProcessor:
      def __init__(self, cerebras_client: MayorCerebrasClient):
          self.llm = cerebras_client
          self.system_prompt = self._load_system_prompt()

      async def process(self, user_message: str, channel_id: str) -> str:
          """Process a message and return response."""
          # 1. Build conversation with system prompt
          # 2. Call Cerebras with tools
          # 3. Handle tool calls (suggest_directive, get_trust_status)
          # 4. Return final response
  ```
- **Validation**:
  ```bash
  python -c "from mayor.message_processor import MessageProcessor; print('OK')"
  ```

#### Task 2.5: Implement tool handlers
- **File**: `jail/containers/openclaw/mayor/tool_handlers.py` (new)
- **Change**: Handlers for suggest_directive and get_trust_status tools
- **Agent**: implementer (sonnet)
- **Dependencies**: 2.4
- **Validation**:
  ```bash
  python -c "from mayor.tool_handlers import handle_suggest_directive, handle_get_trust_status; print('OK')"
  ```

#### Task 2.6: Update docker-compose.yml with Slack env vars
- **File**: `jail/containers/openclaw/docker-compose.yml`
- **Change**: Add Slack bot tokens to environment
- **Agent**: implementer (haiku)
- **Validation**:
  ```bash
  grep -E "SLACK_BOT_TOKEN|SLACK_APP_TOKEN" jail/containers/openclaw/docker-compose.yml
  ```

#### Task 2.7: Create Slack app setup guide
- **File**: `docs/SLACK_APP_SETUP.md` (new)
- **Change**: Step-by-step guide for creating Slack app and getting tokens
- **Agent**: documentor (sonnet)
- **Content**:
  - Create app at api.slack.com/apps
  - Enable Socket Mode
  - Add bot scopes: chat:write, channels:read, app_mentions:read
  - Create App-Level Token with connections:write
  - Install to workspace
  - Copy tokens to MASTER_KEYS.env
- **Validation**:
  ```bash
  test -f docs/SLACK_APP_SETUP.md
  ```

#### Task 2.8: End-to-end test with mock Slack
- **File**: `jail/tests/test_mayor_e2e.py` (new)
- **Change**: Mock Slack event, verify message flows through to suggestion
- **Agent**: implementer (sonnet)
- **Dependencies**: 2.1-2.5
- **Validation**:
  ```bash
  PYTHONPATH=jail/containers/openclaw pytest jail/tests/test_mayor_e2e.py -v
  ```

### Phase 2 Success Criteria:
- [ ] Mayor responds to @mentions in Slack
- [ ] Messages flow: Slack → Cerebras → Tool call → Suggestions API → Response
- [ ] Documentation covers Slack app setup
- [ ] E2E test passes

---

### Phase 3: Trust System UI & Monitoring
**Dependency**: Phase 2 complete
**Estimated Tasks**: 6

#### Task 3.1: Create Mayor status CLI
- **File**: `jail/containers/openclaw/mayor/cli.py` (new)
- **Change**: CLI tool for checking Mayor status, trust level, recent suggestions
- **Agent**: implementer (sonnet)
- **Validation**:
  ```bash
  python -m mayor.cli status
  ```

#### Task 3.2: Add trust status to Slack responses
- **File**: `jail/containers/openclaw/mayor/message_processor.py`
- **Change**: Include trust level badge in responses (🟢 L0-Baby, etc.)
- **Agent**: implementer (haiku)
- **Dependencies**: 2.4
- **Validation**:
  ```bash
  grep -l "trust_level" jail/containers/openclaw/mayor/message_processor.py
  ```

#### Task 3.3: Create Street Sweeper check for Mayor
- **File**: `streetsweeper/checks/mayor_health.py` (new)
- **Change**: Health check that verifies Mayor container + trust API
- **Agent**: implementer (sonnet)
- **Validation**:
  ```bash
  python -c "from streetsweeper.checks.mayor_health import check_mayor_health; print('OK')"
  ```

#### Task 3.4: Register Mayor health check
- **File**: `streetsweeper/checks/__init__.py`
- **Change**: Add mayor_health to check registry
- **Agent**: implementer (haiku)
- **Dependencies**: 3.3
- **Validation**:
  ```bash
  grep -l "mayor_health" streetsweeper/checks/__init__.py
  ```

#### Task 3.5: Add Mayor to Postal alerts
- **File**: `postal/escalation.py`
- **Change**: Configure alert channel for Mayor events (quarantine, demotion)
- **Agent**: implementer (haiku)
- **Validation**:
  ```bash
  grep -l "mayor\|jail" postal/escalation.py
  ```

#### Task 3.6: Create Mayor dashboard command
- **File**: `scripts/mayor-dashboard.sh` (new)
- **Change**: Show trust level, recent suggestions, container status in terminal
- **Agent**: implementer (haiku)
- **Validation**:
  ```bash
  test -x scripts/mayor-dashboard.sh
  ```

### Phase 3 Success Criteria:
- [ ] `mayor-dashboard.sh` shows live status
- [ ] Trust level visible in Slack responses
- [ ] Street Sweeper monitors Mayor health
- [ ] Alerts fire on quarantine/demotion

---

### Phase 4: Advanced Features
**Dependency**: Phase 3 complete
**Estimated Tasks**: 7

#### Task 4.1: Implement conversation memory
- **File**: `jail/containers/openclaw/mayor/memory.py` (new)
- **Change**: Short-term conversation context (last N messages per channel)
- **Agent**: implementer (sonnet)
- **Code Sketch**:
  ```python
  """Conversation memory for Mayor."""
  from collections import defaultdict
  from dataclasses import dataclass

  @dataclass
  class Message:
      role: str
      content: str
      timestamp: float

  class ConversationMemory:
      def __init__(self, max_messages: int = 10, max_age_seconds: int = 3600):
          self.conversations = defaultdict(list)
          # Methods: add_message, get_context, clear_channel
  ```
- **Validation**:
  ```bash
  python -c "from mayor.memory import ConversationMemory; print('OK')"
  ```

#### Task 4.2: Wire memory into message processor
- **File**: `jail/containers/openclaw/mayor/message_processor.py`
- **Change**: Include conversation context in Cerebras calls
- **Agent**: implementer (sonnet)
- **Dependencies**: 4.1
- **Validation**:
  ```bash
  grep -l "ConversationMemory" jail/containers/openclaw/mayor/message_processor.py
  ```

#### Task 4.3: Implement proactive suggestions
- **File**: `jail/containers/openclaw/mayor/proactive.py` (new)
- **Change**: Mayor can suggest directives without being asked (cron-like)
- **Agent**: implementer (sonnet)
- **Code Sketch**:
  ```python
  """Proactive suggestion triggers for Mayor."""
  import asyncio

  class ProactiveTriggers:
      async def check_for_opportunities(self) -> list[dict]:
          """Check for situations that might need attention."""
          # Examples:
          # - Factory has stale tickets
          # - Memory has old unreviewed items
          # - Street Sweeper found issues
  ```
- **Validation**:
  ```bash
  python -c "from mayor.proactive import ProactiveTriggers; print('OK')"
  ```

#### Task 4.4: Add rate limiting to proactive suggestions
- **File**: `jail/containers/openclaw/mayor/proactive.py`
- **Change**: Max 1 proactive suggestion per 10 minutes
- **Agent**: implementer (haiku)
- **Dependencies**: 4.3
- **Validation**:
  ```bash
  grep -l "rate_limit\|last_suggestion" jail/containers/openclaw/mayor/proactive.py
  ```

#### Task 4.5: Implement suggestion feedback loop
- **File**: `jail/containers/openclaw/mayor/feedback.py` (new)
- **Change**: Track directive outcomes, inform trust system
- **Agent**: implementer (sonnet)
- **Code Sketch**:
  ```python
  """Feedback loop - track how suggestions turned out."""
  class SuggestionFeedback:
      async def poll_directive_status(self, directive_id: str) -> str:
          """Check if directive succeeded/failed."""

      async def update_trust_from_outcome(self, suggestion_id: str, success: bool):
          """Inform trust system of outcome."""
  ```
- **Validation**:
  ```bash
  python -c "from mayor.feedback import SuggestionFeedback; print('OK')"
  ```

#### Task 4.6: Add outcome notifications to Slack
- **File**: `jail/containers/openclaw/mayor/message_processor.py`
- **Change**: Report back to Slack when directive completes
- **Agent**: implementer (sonnet)
- **Dependencies**: 4.5
- **Validation**:
  ```bash
  grep -l "directive_completed\|outcome" jail/containers/openclaw/mayor/message_processor.py
  ```

#### Task 4.7: Comprehensive integration test
- **File**: `jail/tests/test_mayor_integration.py` (new)
- **Change**: Full flow: Slack → suggestion → directive → completion → feedback
- **Agent**: implementer (sonnet)
- **Dependencies**: 4.1-4.6
- **Validation**:
  ```bash
  PYTHONPATH=jail/containers/openclaw pytest jail/tests/test_mayor_integration.py -v
  ```

### Phase 4 Success Criteria:
- [ ] Mayor remembers recent conversation context
- [ ] Proactive suggestions work (rate-limited)
- [ ] Feedback loop updates trust based on outcomes
- [ ] Full integration test passes

---

### Phase 5: Hardening & Production Readiness
**Dependency**: Phase 4 complete
**Estimated Tasks**: 8

#### Task 5.1: Add graceful shutdown
- **File**: `jail/containers/openclaw/mayor/main.py`
- **Change**: Handle SIGTERM, clean up connections
- **Agent**: implementer (sonnet)
- **Validation**:
  ```bash
  grep -l "signal\|SIGTERM" jail/containers/openclaw/mayor/main.py
  ```

#### Task 5.2: Add healthcheck endpoint
- **File**: `jail/containers/openclaw/mayor/health.py` (new)
- **Change**: HTTP endpoint for container health (Docker healthcheck)
- **Agent**: implementer (haiku)
- **Validation**:
  ```bash
  curl http://localhost:18789/health
  ```

#### Task 5.3: Update Dockerfile with healthcheck
- **File**: `jail/containers/openclaw/Dockerfile`
- **Change**: Add HEALTHCHECK instruction
- **Agent**: implementer (haiku)
- **Dependencies**: 5.2
- **Validation**:
  ```bash
  grep "HEALTHCHECK" jail/containers/openclaw/Dockerfile
  ```

#### Task 5.4: Add metrics export
- **File**: `jail/containers/openclaw/mayor/metrics.py` (new)
- **Change**: Export metrics (suggestions/min, latency, errors)
- **Agent**: implementer (sonnet)
- **Validation**:
  ```bash
  python -c "from mayor.metrics import MayorMetrics; print('OK')"
  ```

#### Task 5.5: Create LaunchDaemon for Mac Mini
- **File**: `scripts/mini/com.paradise-city.mayor.plist` (new)
- **Change**: launchd plist for auto-start on boot
- **Agent**: implementer (haiku)
- **Validation**:
  ```bash
  plutil -lint scripts/mini/com.paradise-city.mayor.plist
  ```

#### Task 5.6: Create backup/restore scripts
- **File**: `scripts/mayor-backup.sh`, `scripts/mayor-restore.sh` (new)
- **Change**: Backup trust state and conversation history
- **Agent**: implementer (haiku)
- **Validation**:
  ```bash
  test -x scripts/mayor-backup.sh && test -x scripts/mayor-restore.sh
  ```

#### Task 5.7: Security audit checklist
- **File**: `jail/containers/openclaw/SECURITY_CHECKLIST.md` (new)
- **Change**: Pre-deployment security verification checklist
- **Agent**: documentor (sonnet)
- **Content**:
  - [ ] Network whitelist reviewed
  - [ ] No credentials in code
  - [ ] Container runs as non-root
  - [ ] Resource limits set
  - [ ] Circuit breaker configured
  - [ ] Trust starts at L0
  - [ ] Injection patterns up-to-date
- **Validation**:
  ```bash
  test -f jail/containers/openclaw/SECURITY_CHECKLIST.md
  ```

#### Task 5.8: Update CLAUDE.md with Mayor commands
- **File**: `CLAUDE.md`
- **Change**: Add Mayor section with commands and status
- **Agent**: documentor (haiku)
- **Dependencies**: All phases complete
- **Validation**:
  ```bash
  grep -A10 "Mayor" CLAUDE.md | head -15
  ```

### Phase 5 Success Criteria:
- [ ] Graceful shutdown works
- [ ] Health endpoint responds
- [ ] LaunchDaemon configured for Mac Mini
- [ ] Security checklist complete
- [ ] CLAUDE.md updated

---

## Dependency Graph

```
Phase 1 (Cerebras):
  1.1 ─┬─→ 1.2 ─→ 1.3 ─┬─→ 1.6
      │               │
  1.4 ─┘           1.5 ┘

Phase 2 (Slack):
  1.3 ─→ 2.1 ─→ 2.2 ─→ 2.3 ─┬─→ 2.8
              │              │
           2.4 ─→ 2.5 ─────┘
              │
           2.6 ─→ 2.7

Phase 3 (Monitoring):
  2.* ─→ 3.1, 3.2, 3.3 ─→ 3.4, 3.5, 3.6

Phase 4 (Advanced):
  3.* ─→ 4.1 ─→ 4.2
       4.3 ─→ 4.4
       4.5 ─→ 4.6 ─→ 4.7

Phase 5 (Hardening):
  4.* ─→ 5.1-5.8 (mostly parallel)
```

---

## Swarm Execution Waves

### Wave 1 (No Dependencies)
| Task | File Lock | Agent |
|------|-----------|-------|
| 1.1 | `jail/containers/openclaw/Dockerfile` | haiku |
| 1.4 | `jail/containers/openclaw/docker-compose.yml` | haiku |
| 1.5 | `jail/containers/openclaw/README.md` | haiku |

### Wave 2 (After Wave 1)
| Task | File Lock | Agent |
|------|-----------|-------|
| 1.2 | `jail/containers/openclaw/mayor/cerebras_client.py` | sonnet |
| 2.2 | `jail/containers/openclaw/Dockerfile` | haiku |
| 2.6 | `jail/containers/openclaw/docker-compose.yml` | haiku |

### Wave 3 (After Wave 2)
| Task | File Lock | Agent |
|------|-----------|-------|
| 1.3 | `jail/containers/openclaw/mayor/main.py` | sonnet |
| 2.1 | `jail/containers/openclaw/mayor/slack_bot.py` | sonnet |
| 2.7 | `docs/SLACK_APP_SETUP.md` | sonnet |

### Wave 4 (After Wave 3)
| Task | File Lock | Agent |
|------|-----------|-------|
| 2.3 | `jail/containers/openclaw/mayor/main.py` | sonnet |
| 2.4 | `jail/containers/openclaw/mayor/message_processor.py` | sonnet |
| 1.6 | `jail/tests/test_mayor_startup.py` | sonnet |

### Wave 5 (After Wave 4)
| Task | File Lock | Agent |
|------|-----------|-------|
| 2.5 | `jail/containers/openclaw/mayor/tool_handlers.py` | sonnet |
| 3.1 | `jail/containers/openclaw/mayor/cli.py` | sonnet |
| 3.3 | `streetsweeper/checks/mayor_health.py` | sonnet |

### Wave 6 (After Wave 5)
| Task | File Lock | Agent |
|------|-----------|-------|
| 2.8 | `jail/tests/test_mayor_e2e.py` | sonnet |
| 3.2 | `jail/containers/openclaw/mayor/message_processor.py` | haiku |
| 3.4 | `streetsweeper/checks/__init__.py` | haiku |
| 3.5 | `postal/escalation.py` | haiku |
| 3.6 | `scripts/mayor-dashboard.sh` | haiku |

### Wave 7 (After Wave 6)
| Task | File Lock | Agent |
|------|-----------|-------|
| 4.1 | `jail/containers/openclaw/mayor/memory.py` | sonnet |
| 4.3 | `jail/containers/openclaw/mayor/proactive.py` | sonnet |
| 4.5 | `jail/containers/openclaw/mayor/feedback.py` | sonnet |

### Wave 8 (After Wave 7)
| Task | File Lock | Agent |
|------|-----------|-------|
| 4.2 | `jail/containers/openclaw/mayor/message_processor.py` | sonnet |
| 4.4 | `jail/containers/openclaw/mayor/proactive.py` | haiku |

### Wave 9 (After Wave 8)
| Task | File Lock | Agent |
|------|-----------|-------|
| 4.6 | `jail/containers/openclaw/mayor/message_processor.py` | sonnet |
| 4.7 | `jail/tests/test_mayor_integration.py` | sonnet |

### Wave 10 (Hardening - After Wave 9)
| Task | File Lock | Agent |
|------|-----------|-------|
| 5.1 | `jail/containers/openclaw/mayor/main.py` | sonnet |
| 5.2 | `jail/containers/openclaw/mayor/health.py` | haiku |
| 5.4 | `jail/containers/openclaw/mayor/metrics.py` | sonnet |
| 5.5 | `scripts/mini/com.paradise-city.mayor.plist` | haiku |
| 5.6 | `scripts/mayor-backup.sh` | haiku |
| 5.7 | `jail/containers/openclaw/SECURITY_CHECKLIST.md` | sonnet |

### Wave 11 (Final)
| Task | File Lock | Agent |
|------|-----------|-------|
| 5.3 | `jail/containers/openclaw/Dockerfile` | haiku |
| 5.8 | `CLAUDE.md` | haiku |

---

## Validation Suite

### Phase 1 Validation
```bash
# Build test
docker build -t openclaw-mayor-test jail/containers/openclaw/

# Import test
docker run --rm openclaw-mayor-test python -c "
from mayor.cerebras_client import MayorCerebrasClient
print('Cerebras client OK')
"

# Startup test (mocked)
PYTHONPATH=jail/containers/openclaw pytest jail/tests/test_mayor_startup.py -v
```

### Phase 2 Validation
```bash
# Slack import test
docker run --rm openclaw-mayor-test python -c "
from mayor.slack_bot import MayorSlackBot
from mayor.message_processor import MessageProcessor
from mayor.tool_handlers import handle_suggest_directive
print('Slack integration OK')
"

# E2E test
PYTHONPATH=jail/containers/openclaw pytest jail/tests/test_mayor_e2e.py -v
```

### Phase 3 Validation
```bash
# CLI test
docker run --rm openclaw-mayor-test python -m mayor.cli status

# Health check
python -c "from streetsweeper.checks.mayor_health import check_mayor_health; print('OK')"

# Dashboard
./scripts/mayor-dashboard.sh
```

### Phase 4 Validation
```bash
# Memory test
python -c "from mayor.memory import ConversationMemory; m = ConversationMemory(); print('OK')"

# Full integration
PYTHONPATH=jail/containers/openclaw pytest jail/tests/test_mayor_integration.py -v
```

### Phase 5 Validation
```bash
# Health endpoint
docker run -d --name mayor-test openclaw-mayor-test
sleep 5
curl http://localhost:18789/health
docker rm -f mayor-test

# Security checklist
cat jail/containers/openclaw/SECURITY_CHECKLIST.md

# Plist validation
plutil -lint scripts/mini/com.paradise-city.mayor.plist

# CLAUDE.md
grep -A20 "## Mayor" CLAUDE.md
```

### Final Integration Test
```bash
# Full stack test
./scripts/start-mayor.sh
sleep 10
./scripts/mayor-status.sh
curl http://localhost:8100/trust
./scripts/stop-mayor.sh
```

---

## Environment Variables Required

Add to `~/.secrets/MASTER_KEYS.env`:

```bash
# Cerebras (REQUIRED - Mayor's brain)
export CEREBRAS_API_KEY="<from https://cloud.cerebras.ai>"

# Slack (REQUIRED - Mayor's ears and mouth)
export SLACK_BOT_TOKEN="xoxb-..."  # Bot User OAuth Token
export SLACK_APP_TOKEN="xapp-..."  # App-Level Token with connections:write

# Suggestions API secret (auto-generated if missing)
export OPENCLAW_SUGGESTIONS_SECRET="<generated on first start>"

# Optional: GitHub read-only token for repo awareness
export GITHUB_TOKEN_READONLY="ghp_..."
```

---

## Rollback Plan

```bash
# Stop Mayor
./scripts/stop-mayor.sh

# Remove container and image
docker rm -f openclaw-mayor
docker rmi openclaw-mayor

# Reset trust (if needed)
curl -X POST http://localhost:8100/reset

# Paradise City continues working without Mayor
# Control Tower still accepts directives from other sources
```

---

## Blocker Resolution Checklist

Before starting execution:

- [ ] **Cerebras API Key**: Obtain from https://cloud.cerebras.ai
- [ ] **Slack App Created**: Follow docs/SLACK_APP_SETUP.md
- [ ] **Tokens in MASTER_KEYS.env**: CEREBRAS_API_KEY, SLACK_BOT_TOKEN, SLACK_APP_TOKEN
- [ ] **Docker running on Mac Mini**: `docker info` succeeds
- [ ] **Suggestions API tested**: `curl http://localhost:8100/health`

---

**Plan Created**: 2026-02-03
**Tasks**: 35 total across 5 phases
**Estimated Waves**: 11 (parallel execution)
**Status**: Ready for execution when blockers clear
