# Paradise City Slack Integration

This guide explains the Slack channel architecture and bot setup for Paradise City.

## Channel Architecture (Mirrors Paradise City Structure)

Paradise City's Slack channels mirror the v3 architecture:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           SLACK CHANNELS                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  #paradise-city         Main system channel (city-wide alerts)              │
│  #control-tower         Command center (monitors EVERYTHING)                │
│                                                                             │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐             │
│  │ #command-annex  │  │ #factory-annex  │  │ #qa-annex       │             │
│  │  (Strategy)     │  │  (Generation)   │  │  (Iteration)    │             │
│  ├─────────────────┤  ├─────────────────┤  ├─────────────────┤             │
│  │ Control Tower   │  │ Factory         │  │ Test Track      │             │
│  │ Academy         │  │ R&D             │  │ Repair Shop     │             │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘             │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────┐           │
│  │                    #commons-annex                            │           │
│  ├─────────────────────────────────────────────────────────────┤           │
│  │ Memory  │  Museum  │  Locksmith  │  Postal  │  Infra  │  Port│          │
│  │         │          │             │          │ Street Sweeper │          │
│  └─────────────────────────────────────────────────────────────┘           │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Channel Descriptions

| Channel | Purpose | Who Posts Here |
|---------|---------|----------------|
| **#paradise-city** | Main system channel - city-wide alerts, cross-annex coordination | Postal (approvals), any building (system alerts) |
| **#control-tower** | Command center - monitors everything, escalations, strategic decisions | Control Tower, escalations from any building |
| **#command-annex** | Command Annex group chat - strategy and direction | Control Tower, Academy |
| **#factory-annex** | Factory Annex group chat - execution and building | Factory, R&D |
| **#qa-annex** | QA Annex group chat - testing and debugging | Test Track, Repair Shop |
| **#commons-annex** | Commons Annex group chat - shared services | Memory, Museum, Locksmith, Postal, Infrastructure, Street Sweeper, Port |

## Message Routing

Buildings send to different channels based on message type:

| Message Type | Channel | Example |
|--------------|---------|---------|
| **Annex updates** | Annex channel | Factory → #factory-annex: "Ticket TKT-001 started" |
| **Escalations** | #control-tower | Any → #control-tower: "Budget exceeded, need approval" |
| **System alerts** | #paradise-city | Any → #paradise-city: "System maintenance starting" |
| **Approvals** | #paradise-city | Postal → #paradise-city: "Approval needed: ..." |

## Quick Start (Fallback Mode)

The system works immediately using your existing user token (`SLACK_MCP_XOXP_TOKEN`).
Messages will show as coming from you with building prefixes like:

> :factory: **Factory**: Task TKT-001 completed

To get proper bot identities, follow the steps below.

## Creating Channels

Create these channels in your Slack workspace:

1. **#paradise-city** - Main system channel
2. **#control-tower** - Command center
3. **#command-annex** - Command Annex
4. **#factory-annex** - Factory Annex
5. **#qa-annex** - QA Annex
6. **#commons-annex** - Commons Annex

## Creating Building Bots

### Step 1: Create Slack App

1. Go to [api.slack.com/apps](https://api.slack.com/apps)
2. Click **Create New App** → **From scratch**
3. Name it after the building (e.g., "Paradise City - Factory")
4. Select your workspace

### Step 2: Configure Bot

1. Go to **OAuth & Permissions**
2. Under **Bot Token Scopes**, add:
   - `chat:write` - Send messages
   - `channels:read` - List channels
   - `channels:history` - Read channel history (optional)
   - `users:read` - Read user info (optional)
   - `reactions:read` - Read reactions (required for approval polling)

3. Go to **App Home**
4. Enable **Always Show My Bot as Online** (optional)
5. Set **Display Name** to the building name

### Step 3: Set Bot Icon

1. Go to **Basic Information** → **Display Information**
2. Upload an icon for the building
3. Suggested icons:
   - Control Tower: Radar/dashboard icon
   - Factory: Factory/gear icon
   - Postal: Mailbox/envelope icon
   - Repair Shop: Wrench/tools icon
   - Test Track: Checkered flag icon
   - Academy: Graduation cap icon

### Step 4: Install to Workspace

1. Go to **OAuth & Permissions**
2. Click **Install to Workspace**
3. Authorize the app
4. Copy the **Bot User OAuth Token** (starts with `xoxb-`)

### Step 5: Add Token to Secrets

Add the token to `~/.secrets/MASTER_KEYS.env`:

```bash
# Paradise City Building Bots
SLACK_BOT_CONTROLTOWER=xoxb-your-token-here
SLACK_BOT_ACADEMY=xoxb-your-token-here
SLACK_BOT_FACTORY=xoxb-your-token-here
SLACK_BOT_RND=xoxb-your-token-here
SLACK_BOT_TESTTRACK=xoxb-your-token-here
SLACK_BOT_REPAIRSHOP=xoxb-your-token-here
SLACK_BOT_MEMORY=xoxb-your-token-here
SLACK_BOT_MUSEUM=xoxb-your-token-here
SLACK_BOT_LOCKSMITH=xoxb-your-token-here
SLACK_BOT_POSTAL=xoxb-your-token-here
SLACK_BOT_INFRASTRUCTURE=xoxb-your-token-here
SLACK_BOT_STREETSWEEPER=xoxb-your-token-here
SLACK_BOT_PORT=xoxb-your-token-here
```

### Step 6: Invite Bots to Channels

Each bot needs to be invited to channels where it will post:

```
/invite @Paradise City - Factory
```

**Minimum invitations:**
- All bots → #paradise-city (for system alerts)
- Control Tower → #control-tower, all annex channels (monitors everything)
- Buildings → their annex channel

## Building List

| Building | Bot Name | Annex | Default Channel | Env Variable |
|----------|----------|-------|-----------------|--------------|
| Control Tower | Paradise City - Control Tower | Command | #control-tower | `SLACK_BOT_CONTROLTOWER` |
| Academy | Paradise City - Academy | Command | #command-annex | `SLACK_BOT_ACADEMY` |
| Factory | Paradise City - Factory | Factory | #factory-annex | `SLACK_BOT_FACTORY` |
| R&D | Paradise City - R&D | Factory | #factory-annex | `SLACK_BOT_RND` |
| Test Track | Paradise City - Test Track | QA | #qa-annex | `SLACK_BOT_TESTTRACK` |
| Repair Shop | Paradise City - Repair Shop | QA | #qa-annex | `SLACK_BOT_REPAIRSHOP` |
| Memory | Paradise City - Memory | Commons | #commons-annex | `SLACK_BOT_MEMORY` |
| Museum | Paradise City - Museum | Commons | #commons-annex | `SLACK_BOT_MUSEUM` |
| Locksmith | Paradise City - Locksmith | Commons | #commons-annex | `SLACK_BOT_LOCKSMITH` |
| Postal | Paradise City - Postal | Commons | #paradise-city | `SLACK_BOT_POSTAL` |
| Infrastructure | Paradise City - Infrastructure | Commons | #commons-annex | `SLACK_BOT_INFRASTRUCTURE` |
| Street Sweeper | Paradise City - Street Sweeper | Commons | #commons-annex | `SLACK_BOT_STREETSWEEPER` |
| Port | Paradise City - Port | External | #commons-annex | `SLACK_BOT_PORT` |

## Testing

Check bot status:
```bash
uv run python -m postal.slack_bots status
```

Test a specific bot:
```bash
uv run python -m postal.slack_bots test factory
```

Send a message:
```bash
uv run python -m postal.slack_bots send factory "Hello from Factory!"
```

## Minimal Setup

If you don't want 13 bots, start with:

1. **Control Tower** - Monitors everything, escalations
2. **Postal** - Human-facing approvals and reports

These cover the most important human-in-the-loop scenarios.

## API Usage

```python
from postal.slack_bots import get_building_bot, get_registry

# Get specific bot
factory = get_building_bot("factory")
factory.send_message("#factory-annex", "Task completed!")

# Use registry (handles fallback automatically)
registry = get_registry()

# Send to building's default channel
registry.send("factory", "#factory-annex", "Task completed!")

# Send to annex channel
registry.send_to_annex("factory", "Task completed!")

# Send to main system channel
registry.send_to_system("factory", "System-wide alert!")

# Send escalation to Control Tower
registry.send_escalation("factory", "Budget exceeded!")

# Broadcast to entire annex
registry.broadcast_to_annex("factory", "All Factory Annex buildings: maintenance incoming")

# Get all channels
channels = registry.get_all_channels()
# {'system': '#paradise-city', 'control': '#control-tower', 'annexes': {...}}
```

## Human-in-the-Loop Approvals

Paradise City supports reaction-based approvals for escalation decisions.

### Required Scopes (User Token)

Your `SLACK_MCP_XOXP_TOKEN` needs these scopes to poll reactions:
- `reactions:read` - Read emoji reactions on messages

To add this scope:
1. Go to [api.slack.com/apps](https://api.slack.com/apps)
2. Select your app
3. Go to **OAuth & Permissions**
4. Under **User Token Scopes**, add `reactions:read`
5. Reinstall the app to your workspace
6. Copy the new **User OAuth Token** to `~/.secrets/MASTER_KEYS.env`

### Reaction Mapping

| Emoji | Meaning |
|-------|---------|
| 👍 / :+1: / :thumbsup: | APPROVE |
| ✅ / :white_check_mark: | APPROVE |
| 👎 / :-1: / :thumbsdown: | DENY |
| ❌ / :x: | DENY |
| ⏸️ / :pause_button: | DEFER (extend timeout) |
| ⏳ / :hourglass: | DEFER |

### Commands

```bash
# Check for approval responses
uv run python -m postal.approval_watcher check

# View pending approvals
uv run python -m postal.approval_watcher list

# Show watcher status
uv run python -m postal.approval_watcher status

# Send test approval (for testing)
uv run python -m postal.approval_watcher test --channel "#paradise-city"
```

### Socket Mode (Real-time - Optional)

For instant button-click responses instead of polling:

1. Enable Socket Mode in your Slack app settings
2. Generate an App-Level Token with `connections:write` scope
3. Add to `~/.secrets/MASTER_KEYS.env`:
   ```
   SLACK_APP_TOKEN=xapp-your-token-here
   ```
4. Install slack-bolt: `uv add slack-bolt`
5. Start listener: `uv run python -m postal.socket_listener start`

## Architecture Alignment

The Slack channel structure intentionally mirrors Paradise City v3:

- **Grid** = Machine-to-machine (internal pub/sub, NOT Slack)
- **Postal** = Human-facing output (this IS the Slack interface)
- **Annexes** = Group chats for related buildings
- **Control Tower** = Monitors everything, receives all escalations
- **#paradise-city** = City-wide coordination and alerts

This ensures that when you look at Slack, you see the city's architecture in action.
