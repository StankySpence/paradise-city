# Integration Diagrams - M4 Mini Architecture

**Created:** 2026-01-29
**Purpose:** Detailed flow diagrams for all integration points

---

## 1. Moltbot → Paradise City Internal Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        MOLTBOT → PARADISE CITY FLOW                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  EXTERNAL TRIGGER                                                           │
│  ────────────────                                                           │
│                                                                             │
│  ┌──────────────┐                                                           │
│  │  Slack       │──┐                                                        │
│  │  @mention/DM │  │                                                        │
│  └──────────────┘  │    ┌──────────────────────────────────────────────┐   │
│                    │    │              MOLTBOT GATEWAY                 │   │
│  ┌──────────────┐  ├───▶│                                              │   │
│  │  GitHub      │  │    │  1. Receive message                          │   │
│  │  Webhook     │──┘    │  2. Match skill trigger                       │   │
│  └──────────────┘       │  3. Extract intent + context                  │   │
│                         │  4. Route to appropriate skill                │   │
│  ┌──────────────┐       │                                              │   │
│  │  Scheduled   │──────▶│  (Slack-only communication)                  │   │
│  │  Cron        │       │                                              │   │
│  └──────────────┘       └───────────────────┬──────────────────────────┘   │
│                                             │                               │
│                                             ▼                               │
│  SKILL EXECUTION                                                            │
│  ───────────────                                                            │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    PARADISE-RELAY SKILL                               │  │
│  │                                                                       │  │
│  │  1. Parse message content                                             │  │
│  │  2. Determine priority (P0-P3)                                        │  │
│  │  3. Create handoff JSON:                                              │  │
│  │     {                                                                 │  │
│  │       "handoff_id": "H-2026-001",                                     │  │
│  │       "source": "moltbot",                                            │  │
│  │       "destination": "controltower",                                  │  │
│  │       "payload": { "message": "...", "sender": "..." },               │  │
│  │       "priority": "normal",                                           │  │
│  │       "created_at": "2026-01-29T10:00:00Z"                            │  │
│  │     }                                                                 │  │
│  │  4. Write to Postal inbox                                             │  │
│  │  5. Invoke CLI: python postal/receive.py                              │  │
│  └───────────────────────────────┬───────────────────────────────────────┘  │
│                                  │                                          │
│                                  ▼                                          │
│  POSTAL RECEIVE                                                             │
│  ─────────────                                                              │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    postal/receive.py                                  │  │
│  │                                                                       │  │
│  │  1. Read handoff from inbox                                           │  │
│  │  2. Validate schema (core/schemas.py)                                 │  │
│  │  3. Route based on destination:                                       │  │
│  │     • controltower → planner.py                                       │  │
│  │     • factory → orchestrator.py                                       │  │
│  │     • rnd → discovery.py                                              │  │
│  │  4. Publish to Grid: postal.handoff.received                          │  │
│  │  5. Update tracking status                                            │  │
│  └───────────────────────────────┬───────────────────────────────────────┘  │
│                                  │                                          │
│                                  ▼                                          │
│  CONTROL TOWER PROCESSING                                                   │
│  ────────────────────────                                                   │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    controltower/planner.py                            │  │
│  │                                                                       │  │
│  │  1. Analyze intent with LLM (MLX)                                     │  │
│  │  2. Check trust level for operation                                   │  │
│  │  3. If approval needed:                                               │  │
│  │     → Create escalation                                               │  │
│  │     → Send to Postal for Slack approval                               │  │
│  │  4. If autonomous:                                                    │  │
│  │     → Create execution plan                                           │  │
│  │     → Create ticket for Factory                                       │  │
│  │  5. Publish to Grid: controltower.plan.created                        │  │
│  └───────────────────────────────┬───────────────────────────────────────┘  │
│                                  │                                          │
│                     ┌────────────┴────────────┐                             │
│                     ▼                         ▼                             │
│  ┌──────────────────────────┐  ┌──────────────────────────┐                │
│  │   NEEDS APPROVAL         │  │   AUTONOMOUS             │                │
│  │                          │  │                          │                │
│  │  postal/escalation.py    │  │  factory/orchestrator.py │                │
│  │  → Slack approval msg    │  │  → Create ticket         │                │
│  │  → Wait for button       │  │  → Spawn agent           │                │
│  │  → socket_listener.py    │  │  → Execute               │                │
│  └─────────────┬────────────┘  └─────────────┬────────────┘                │
│                │                             │                              │
│                ▼                             ▼                              │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                         RESPONSE PATH                                 │  │
│  │                                                                       │  │
│  │  1. Agent completes work                                              │  │
│  │  2. lifecycle.record_completion()                                     │  │
│  │  3. Grid: factory.ticket.completed                                    │  │
│  │  4. Postal formats response                                           │  │
│  │  5. Send to original channel (Slack or GitHub comment)                │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Finance Sentinel → Grok Analysis Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      FINANCE SENTINEL + GROK FLOW                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  TRIGGER                                                                    │
│  ───────                                                                    │
│                                                                             │
│  ┌──────────────┐         ┌──────────────┐                                  │
│  │  LaunchAgent │────────▶│   Moltbot    │                                  │
│  │  (6 AM cron) │         │   Trigger    │                                  │
│  └──────────────┘         └──────┬───────┘                                  │
│                                  │                                          │
│                                  ▼                                          │
│  DATA COLLECTION                                                            │
│  ───────────────                                                            │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    finance-sentinel skill                             │  │
│  │                                                                       │  │
│  │  Invokes: python -m monitors.weather_bot daily                        │  │
│  └───────────────────────────────┬───────────────────────────────────────┘  │
│                                  │                                          │
│                                  ▼                                          │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    monitors/weather_bot.py                            │  │
│  │                                                                       │  │
│  │  PARALLEL DATA FETCH:                                                 │  │
│  │                                                                       │  │
│  │  ┌────────────────┐  ┌────────────────┐  ┌────────────────┐          │  │
│  │  │  NWS API       │  │  Kalshi API    │  │  Reddit Intel  │          │  │
│  │  │                │  │                │  │                │          │  │
│  │  │  4 cities:     │  │  Weather       │  │  7 subreddits: │          │  │
│  │  │  • NYC         │  │  markets:      │  │  • r/Kalshi    │          │  │
│  │  │  • LA          │  │  • Temp highs  │  │  • r/Polymarket│          │  │
│  │  │  • Chicago     │  │  • Temp lows   │  │  • r/Crypto    │          │  │
│  │  │  • Phoenix     │  │  • Precip      │  │  • etc.        │          │  │
│  │  │                │  │                │  │                │          │  │
│  │  │  σ = 2.5°F     │  │  Market odds   │  │  Signals       │          │  │
│  │  └───────┬────────┘  └───────┬────────┘  └───────┬────────┘          │  │
│  │          │                   │                   │                    │  │
│  │          └───────────────────┼───────────────────┘                    │  │
│  │                              ▼                                        │  │
│  │                    ┌─────────────────┐                                │  │
│  │                    │  Edge Calc      │                                │  │
│  │                    │                 │                                │  │
│  │                    │  If NWS σ <     │                                │  │
│  │                    │  market σ:      │                                │  │
│  │                    │  EDGE DETECTED  │                                │  │
│  │                    └────────┬────────┘                                │  │
│  │                             │                                         │  │
│  └─────────────────────────────┼─────────────────────────────────────────┘  │
│                                │                                            │
│                                ▼                                            │
│  GROK ANALYSIS                                                              │
│  ─────────────                                                              │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    embassy/grok/adapter.py                            │  │
│  │                                                                       │  │
│  │  API: https://api.x.ai/v1/chat/completions                            │  │
│  │  Model: grok-4.1                                                      │  │
│  │  Context: 2,000,000 tokens                                            │  │
│  │  Cost: $0.20 input / $0.50 output per 1M                              │  │
│  │                                                                       │  │
│  │  Prompt:                                                              │  │
│  │  """                                                                  │  │
│  │  Analyze this trading opportunity:                                    │  │
│  │                                                                       │  │
│  │  NWS Forecast: 78°F (σ=2.5°F)                                         │  │
│  │  Kalshi Market: 75% chance >75°F (implied σ=4.0°F)                    │  │
│  │                                                                       │  │
│  │  Reddit signals:                                                      │  │
│  │  - r/Kalshi: 3 posts bullish on weather markets                       │  │
│  │  - r/Phoenix: Heat wave discussion                                    │  │
│  │                                                                       │  │
│  │  Should I place a paper trade? What's the expected value?             │  │
│  │  """                                                                  │  │
│  │                                                                       │  │
│  │  Response:                                                            │  │
│  │  {                                                                    │  │
│  │    "recommendation": "BUY",                                           │  │
│  │    "confidence": 0.78,                                                │  │
│  │    "expected_value": "+$2.34",                                        │  │
│  │    "reasoning": "NWS has tighter σ, market underpricing...",          │  │
│  │    "risk_factors": ["sudden weather shift", "low liquidity"]          │  │
│  │  }                                                                    │  │
│  └───────────────────────────────┬───────────────────────────────────────┘  │
│                                  │                                          │
│                                  ▼                                          │
│  DECISION & OUTPUT                                                          │
│  ─────────────────                                                          │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    DECISION GATE                                      │  │
│  │                                                                       │  │
│  │  IF Grok confidence > 0.7 AND expected_value > $1:                    │  │
│  │    → Paper trade logged                                               │  │
│  │    → Alert sent to Slack                                              │  │
│  │                                                                       │  │
│  │  ELSE:                                                                │  │
│  │    → Log opportunity (no trade)                                       │  │
│  │    → Daily summary only                                               │  │
│  └───────────────────────────────┬───────────────────────────────────────┘  │
│                                  │                                          │
│                                  ▼                                          │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    postal/slack_notify.py                             │  │
│  │                                                                       │  │
│  │  Channel: #sys-alerts                                                 │  │
│  │                                                                       │  │
│  │  ┌────────────────────────────────────────────────────────────────┐  │  │
│  │  │ 🌡️ Weather Trading Signal                                      │  │  │
│  │  │                                                                │  │  │
│  │  │ Phoenix High Temperature: BUY                                  │  │  │
│  │  │ Confidence: 78%                                                │  │  │
│  │  │ Expected Value: +$2.34                                         │  │  │
│  │  │                                                                │  │  │
│  │  │ NWS: 78°F (σ=2.5°F)                                            │  │  │
│  │  │ Kalshi: 75% >75°F                                              │  │  │
│  │  │                                                                │  │  │
│  │  │ Grok Analysis:                                                 │  │  │
│  │  │ "NWS has tighter σ, market underpricing..."                    │  │  │
│  │  │                                                                │  │  │
│  │  │ [Paper Trade Logged] [View Details]                            │  │  │
│  │  └────────────────────────────────────────────────────────────────┘  │  │
│  │                                                                       │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. MLX Primary / Ollama Fallback Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      MLX PRIMARY / OLLAMA FALLBACK                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    port/client.py                                     │  │
│  │                                                                       │  │
│  │  def execute(task: str, tier: str = "balanced"):                      │  │
│  │      """Route to appropriate LLM with fallback."""                    │  │
│  │                                                                       │  │
│  │      # 1. Check MLX availability                                      │  │
│  │      mlx_available = mlx_client.health_check()                        │  │
│  │                                                                       │  │
│  │      # 2. Try MLX first (230+ tok/s)                                  │  │
│  │      if mlx_available:                                                │  │
│  │          try:                                                         │  │
│  │              return mlx_client.execute(task, tier)                    │  │
│  │          except MLXError as e:                                        │  │
│  │              logger.warn(f"MLX failed: {e}, falling back to Ollama")  │  │
│  │                                                                       │  │
│  │      # 3. Fallback to Ollama (20-40 tok/s)                            │  │
│  │      return ollama_client.execute(task, tier)                         │  │
│  │                                                                       │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│                                                                             │
│  ┌────────────────────────────────┐  ┌────────────────────────────────┐    │
│  │       MLX (PRIMARY)            │  │      OLLAMA (FALLBACK)         │    │
│  │                                │  │                                │    │
│  │  port/mlx_client.py            │  │  port/ollama_client.py         │    │
│  │                                │  │                                │    │
│  │  Performance:                  │  │  Performance:                  │    │
│  │  • 230+ tokens/sec             │  │  • 20-40 tokens/sec            │    │
│  │  • Apple Silicon native        │  │  • Cross-platform              │    │
│  │  • Unified memory              │  │  • GGUF format                 │    │
│  │                                │  │                                │    │
│  │  Models:                       │  │  Models:                       │    │
│  │  • llama3.1-8b-instruct-mlx    │  │  • llama3.1:8b                 │    │
│  │  • nemotron-nano-mlx           │  │  • nemotron-3-nano             │    │
│  │  • codellama-7b-mlx            │  │  • codellama:7b                │    │
│  │  • llama3.2-3b-mlx             │  │  • llama3.2:3b                 │    │
│  │                                │  │                                │    │
│  │  Location:                     │  │  Location:                     │    │
│  │  ~/.cache/huggingface/mlx/     │  │  ~/.ollama/models/             │    │
│  │                                │  │                                │    │
│  └────────────────────────────────┘  └────────────────────────────────┘    │
│                                                                             │
│                                                                             │
│  TIER ROUTING                                                               │
│  ────────────                                                               │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                                                                       │  │
│  │  FAST (quick queries, <5s response)                                   │  │
│  │  ├── MLX: llama3.2-3b-mlx                                             │  │
│  │  └── Ollama: llama3.2:3b                                              │  │
│  │                                                                       │  │
│  │  BALANCED (general tasks, <30s response)                              │  │
│  │  ├── MLX: llama3.1-8b-instruct-mlx                                    │  │
│  │  └── Ollama: llama3.1:8b                                              │  │
│  │                                                                       │  │
│  │  POWERFUL (complex reasoning, <60s response)                          │  │
│  │  ├── MLX: nemotron-nano-mlx                                           │  │
│  │  └── Ollama: nemotron-3-nano                                          │  │
│  │                                                                       │  │
│  │  CODE (code analysis/generation)                                      │  │
│  │  ├── MLX: codellama-7b-mlx                                            │  │
│  │  └── Ollama: codellama:7b                                             │  │
│  │                                                                       │  │
│  │  FINANCIAL (Finance Sentinel only)                                    │  │
│  │  └── Grok: grok-4.1 (cloud, no fallback)                              │  │
│  │                                                                       │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Human-in-the-Loop Approval Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      HUMAN-IN-THE-LOOP APPROVAL                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  TRIGGER                                                                    │
│  ───────                                                                    │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │  Sensitive operations requiring approval:                             │  │
│  │                                                                       │  │
│  │  • Financial transactions (any amount)                                │  │
│  │  • Code deployments to production                                     │  │
│  │  • Data deletions                                                     │  │
│  │  • API calls above cost threshold ($1)                                │  │
│  │  • Trust level promotions                                             │  │
│  │  • External communications (emails, DMs)                              │  │
│  │                                                                       │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│                                                                             │
│  ESCALATION CREATION                                                        │
│  ───────────────────                                                        │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    postal/escalation.py                               │  │
│  │                                                                       │  │
│  │  def create_escalation(                                               │  │
│  │      ticket_id: str,                                                  │  │
│  │      operation: str,                                                  │  │
│  │      details: dict,                                                   │  │
│  │      urgency: str = "normal"                                          │  │
│  │  ) -> str:                                                            │  │
│  │      """Create escalation and send to Slack."""                       │  │
│  │                                                                       │  │
│  │      escalation_id = f"ESC-{timestamp}"                               │  │
│  │                                                                       │  │
│  │      # Store escalation state                                         │  │
│  │      save_escalation(escalation_id, {                                 │  │
│  │          "ticket_id": ticket_id,                                      │  │
│  │          "operation": operation,                                      │  │
│  │          "details": details,                                          │  │
│  │          "status": "pending",                                         │  │
│  │          "created_at": now()                                          │  │
│  │      })                                                               │  │
│  │                                                                       │  │
│  │      # Send Slack message with buttons                                │  │
│  │      send_approval_request(escalation_id)                             │  │
│  │                                                                       │  │
│  │      return escalation_id                                             │  │
│  │                                                                       │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│                                                                             │
│  SLACK MESSAGE                                                              │
│  ─────────────                                                              │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                                                                       │  │
│  │  #approvals channel                                                   │  │
│  │                                                                       │  │
│  │  ┌────────────────────────────────────────────────────────────────┐  │  │
│  │  │ 🔔 Approval Required: ESC-2026-0129-001                        │  │  │
│  │  │                                                                │  │  │
│  │  │ Operation: Deploy to production                                │  │  │
│  │  │ Ticket: TKT-2026-0129-042                                      │  │  │
│  │  │ Agent: factory-worker-03                                       │  │  │
│  │  │ Trust Level: L1                                                │  │  │
│  │  │                                                                │  │  │
│  │  │ Details:                                                       │  │  │
│  │  │ • Repository: paradise-city                                    │  │  │
│  │  │ • Branch: feature/mlx-adapter                                  │  │  │
│  │  │ • Changes: 3 files, +245 -12                                   │  │  │
│  │  │ • Tests: 42/42 passing                                         │  │  │
│  │  │                                                                │  │  │
│  │  │ ┌──────────┐  ┌──────────┐  ┌──────────┐                       │  │  │
│  │  │ │ Approve  │  │  Deny    │  │ Comment  │                       │  │  │
│  │  │ └──────────┘  └──────────┘  └──────────┘                       │  │  │
│  │  └────────────────────────────────────────────────────────────────┘  │  │
│  │                                                                       │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│                                                                             │
│  SOCKET MODE LISTENER                                                       │
│  ────────────────────                                                       │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    postal/socket_listener.py                          │  │
│  │                                                                       │  │
│  │  # Running as daemon on Mini                                          │  │
│  │                                                                       │  │
│  │  @app.action({"action_id": "approve_.*"})                             │  │
│  │  def handle_approve(ack, body, client):                               │  │
│  │      ack()  # Acknowledge immediately                                 │  │
│  │                                                                       │  │
│  │      escalation_id = extract_id(body)                                 │  │
│  │      user_id = body["user"]["id"]                                     │  │
│  │                                                                       │  │
│  │      # Update escalation status                                       │  │
│  │      update_escalation(escalation_id, {                               │  │
│  │          "status": "approved",                                        │  │
│  │          "approved_by": user_id,                                      │  │
│  │          "approved_at": now()                                         │  │
│  │      })                                                               │  │
│  │                                                                       │  │
│  │      # Update Slack message                                           │  │
│  │      client.chat_update(...)                                          │  │
│  │                                                                       │  │
│  │      # Publish to Grid                                                │  │
│  │      grid.publish("postal.approval.granted", {                        │  │
│  │          "escalation_id": escalation_id                               │  │
│  │      })                                                               │  │
│  │                                                                       │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│                                                                             │
│  RESUME EXECUTION                                                           │
│  ────────────────                                                           │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                    factory/orchestrator.py                            │  │
│  │                                                                       │  │
│  │  # Subscribed to Grid event                                           │  │
│  │                                                                       │  │
│  │  @grid.subscribe("postal.approval.granted")                           │  │
│  │  def on_approval(event):                                              │  │
│  │      escalation = get_escalation(event["escalation_id"])              │  │
│  │      ticket = get_ticket(escalation["ticket_id"])                     │  │
│  │                                                                       │  │
│  │      # Resume ticket execution                                        │  │
│  │      ticket.status = "in_progress"                                    │  │
│  │      ticket.approval_granted = True                                   │  │
│  │                                                                       │  │
│  │      # Spawn agent to complete work                                   │  │
│  │      spawn_agent(ticket)                                              │  │
│  │                                                                       │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 5. Cloud Communication Matrix

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      CLOUD COMMUNICATION MATRIX                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│                                                                             │
│  LAPTOP (Dru's workstation)                                                 │
│  ─────────────────────────                                                  │
│                                                                             │
│  ┌────────────────────────────────────────────────────────────────────┐    │
│  │                                                                    │    │
│  │  Claude Code CLI                                                   │    │
│  │  ├── git push/pull ─────────────────────────────▶ GitHub           │    │
│  │  ├── Slack messages ────────────────────────────▶ Slack            │    │
│  │  └── Notion edits ──────────────────────────────▶ Notion           │    │
│  │                                                                    │    │
│  └────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│                          ▲                                                  │
│                          │ NO DIRECT CONNECTION                             │
│                          │ (all through cloud)                              │
│                          ▼                                                  │
│                                                                             │
│  MINI (Autonomous agent platform)                                           │
│  ────────────────────────────────                                           │
│                                                                             │
│  ┌────────────────────────────────────────────────────────────────────┐    │
│  │                                                                    │    │
│  │  Paradise City + Moltbot + Finance Sentinel                        │    │
│  │  ├── git push/pull ─────────────────────────────▶ GitHub           │    │
│  │  ├── Slack bots ────────────────────────────────▶ Slack            │    │
│  │  └── Notion updates ────────────────────────────▶ Notion           │    │
│  │                                                                    │    │
│  └────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│                                                                             │
│  COMMUNICATION PATTERNS                                                     │
│  ──────────────────────                                                     │
│                                                                             │
│  ┌────────────────┬─────────────────────────────────────────────────────┐  │
│  │ Service        │ Usage Pattern                                       │  │
│  ├────────────────┼─────────────────────────────────────────────────────┤  │
│  │ GitHub         │ • Laptop: Push code, create PRs, close issues       │  │
│  │                │ • Mini: Pull code, comment on PRs, run actions      │  │
│  │                │ • Sync: Webhooks trigger Mini to pull updates       │  │
│  ├────────────────┼─────────────────────────────────────────────────────┤  │
│  │ Slack          │ • Laptop: Read alerts, click approval buttons       │  │
│  │                │ • Mini: Send alerts, listen for approvals           │  │
│  │                │ • Channels: #sys-alerts, #approvals, #sys-errors    │  │
│  ├────────────────┼─────────────────────────────────────────────────────┤  │
│  │ Notion         │ • Laptop: View dashboards, add tasks                │  │
│  │                │ • Mini: Update status, log completions              │  │
│  │                │ • Pages: Finance Sentinel, Paradise City Status     │  │
│  └────────────────┴─────────────────────────────────────────────────────┘  │
│                                                                             │
│                                                                             │
│  EXAMPLE FLOWS                                                              │
│  ─────────────                                                              │
│                                                                             │
│  Flow A: Dru creates task for Mini                                          │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐              │
│  │ Laptop   │───▶│ Slack    │───▶│ Mini     │───▶│ Paradise │              │
│  │ Claude   │    │ message  │    │ Moltbot  │    │ City     │              │
│  │ "do X"   │    │          │    │ receives │    │ executes │              │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘              │
│                                                                             │
│  Flow B: Mini reports completion                                            │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐              │
│  │ Paradise │───▶│ Slack    │───▶│ Dru sees │───▶│ Reviews  │              │
│  │ City     │    │ alert    │    │ on       │    │ on       │              │
│  │ completes│    │          │    │ laptop   │    │ laptop   │              │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘              │
│                                                                             │
│  Flow C: Code sync                                                          │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐              │
│  │ Laptop   │───▶│ GitHub   │───▶│ Webhook  │───▶│ Mini     │              │
│  │ git push │    │ repo     │    │ fires    │    │ git pull │              │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘              │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 6. Memory Architecture (Mini)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         MEMORY ARCHITECTURE (MINI)                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  TWO MEMORY SYSTEMS                                                         │
│  ─────────────────                                                          │
│                                                                             │
│  ┌────────────────────────────────┐  ┌────────────────────────────────┐    │
│  │     MOLTBOT MEMORY             │  │   PARADISE CITY MEMORY v2      │    │
│  │     (Conversation)             │  │   (Learning + Knowledge)       │    │
│  │                                │  │                                │    │
│  │  Purpose:                      │  │  Purpose:                      │    │
│  │  • Short-term conversation     │  │  • Long-term knowledge         │    │
│  │  • User preferences            │  │  • Patterns & pitfalls         │    │
│  │  • Recent context              │  │  • Spaced repetition           │    │
│  │                                │  │  • Prospective memory          │    │
│  │                                │  │                                │    │
│  │  Storage:                      │  │  Storage:                      │    │
│  │  ~/.clawdbot/memory/           │  │  ~/.autonomous/paradise-city/  │    │
│  │                                │  │  memory/                       │    │
│  │                                │  │                                │    │
│  │  Retention:                    │  │  Retention:                    │    │
│  │  • 24h conversation window     │  │  • FSRS-6 decay algorithm      │    │
│  │  • Cleared on restart          │  │  • Permanent with review       │    │
│  │                                │  │                                │    │
│  │  Format:                       │  │  Format:                       │    │
│  │  • JSON messages               │  │  • SQLite + embeddings         │    │
│  │                                │  │                                │    │
│  └────────────────────────────────┘  └────────────────────────────────┘    │
│                                                                             │
│                                                                             │
│  MEMORY FLOW                                                                │
│  ───────────                                                                │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                                                                       │  │
│  │  1. Message arrives at Moltbot                                        │  │
│  │     └── Stored in Moltbot memory (conversation context)               │  │
│  │                                                                       │  │
│  │  2. Routed to Paradise City                                           │  │
│  │     └── Moltbot memory NOT passed (clean separation)                  │  │
│  │                                                                       │  │
│  │  3. Control Tower processes                                           │  │
│  │     └── Queries PC Memory for relevant patterns                       │  │
│  │     └── Uses memories to inform planning                              │  │
│  │                                                                       │  │
│  │  4. Agent executes                                                    │  │
│  │     └── Receives briefing + memory context                            │  │
│  │                                                                       │  │
│  │  5. Completion                                                        │  │
│  │     └── New learnings added to PC Memory                              │  │
│  │     └── FSRS-6 schedules review                                       │  │
│  │                                                                       │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│                                                                             │
│  MEMORY v2 COMPONENTS                                                       │
│  ────────────────────                                                       │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                                                                       │  │
│  │  ~/.autonomous/paradise-city/memory/                                  │  │
│  │  ├── memories.db          # SQLite: all memories + metadata           │  │
│  │  ├── embeddings/          # Vector embeddings for search              │  │
│  │  ├── fsrs_state.json      # FSRS-6 scheduling state                   │  │
│  │  └── intentions/          # Prospective memory (future tasks)         │  │
│  │                                                                       │  │
│  │  Schema:                                                              │  │
│  │  ┌────────────────────────────────────────────────────────────────┐  │  │
│  │  │ memories                                                       │  │  │
│  │  │ ├── id (UUID)                                                  │  │  │
│  │  │ ├── content (text)                                             │  │  │
│  │  │ ├── memory_type (fact | pattern | pitfall | decision)          │  │  │
│  │  │ ├── source (session | agent | user)                            │  │  │
│  │  │ ├── embedding (vector)                                         │  │  │
│  │  │ ├── stability (FSRS)                                           │  │  │
│  │  │ ├── difficulty (FSRS)                                          │  │  │
│  │  │ ├── next_review (datetime)                                     │  │  │
│  │  │ └── created_at                                                 │  │  │
│  │  └────────────────────────────────────────────────────────────────┘  │  │
│  │                                                                       │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

These diagrams provide the technical foundation for implementation. Each flow can be traced from trigger to completion, with clear handoff points between systems.

