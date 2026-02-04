# OpenClaw Mayor

The Mayor is Paradise City's AI advisor - an isolated Claude-like agent that suggests directives to Control Tower. It runs in a Docker container with strict network isolation for security.

## Architecture

```
Slack → Mayor (Docker) → Suggestions API → Control Tower → Factory
           ↑                     ↓
      Cerebras LLM         Trust System
```

**Key Design**: Mayor SUGGESTS, never executes. Control Tower validates and decides.

## Requirements

### API Keys

Add to `~/.secrets/MASTER_KEYS.env`:

```bash
# REQUIRED: Cerebras API for LLM inference
# Get from: https://cloud.cerebras.ai
export CEREBRAS_API_KEY="csk-..."

# REQUIRED: Shared secret for Suggestions API authentication
# Generate: openssl rand -hex 32
export OPENCLAW_SUGGESTIONS_SECRET="..."

# OPTIONAL: GitHub read-only token for repo awareness
export GITHUB_TOKEN_READONLY="ghp_..."

# REQUIRED (Phase 2): Slack tokens for communication
export SLACK_BOT_TOKEN="xoxb-..."
export SLACK_APP_TOKEN="xapp-..."
```

### LLM Model

Mayor uses **Cerebras llama-3.3-70b** for inference:
- Ultra-fast: ~2000+ tokens/sec
- High quality: Comparable to GPT-4 class models
- Cost-effective: ~$0.85/1M input, $1.20/1M output

## Quick Start

```bash
# 1. Ensure environment variables are set
source ~/.secrets/MASTER_KEYS.env

# 2. Start the Suggestions API (Control Tower)
python -m controltower.suggestions_api &

# 3. Start Mayor container
./scripts/start-mayor.sh

# 4. Check status
./scripts/mayor-status.sh
```

## Docker Commands

```bash
# Build image
docker build -t openclaw-mayor jail/containers/openclaw/

# Start container
docker-compose -f jail/containers/openclaw/docker-compose.yml up -d

# View logs
docker logs -f openclaw-mayor

# Stop container
docker-compose -f jail/containers/openclaw/docker-compose.yml down
```

## Network Isolation

Mayor runs in a jail with strict network policies:

**Allowed:**
- Cerebras API (api.cerebras.ai)
- Slack API (slack.com, *.slack.com)
- Suggestions API (localhost:8100)
- Ollama (localhost:11434)

**Blocked:**
- All private networks (10.x, 172.x, 192.168.x)
- Most messaging apps
- Full GitHub access (only readonly endpoints allowed)

See `jail/config/openclaw.yaml` for full whitelist.

## Trust System

Mayor starts at L0 (Baby) and earns trust through successful suggestions:

| Level | Name | Capabilities |
|-------|------|--------------|
| L0 | Baby | All suggestions reviewed |
| L1 | Toddler | P2+ auto-approved |
| L2 | Child | P1+ auto-approved |
| L3 | Adult | Most auto-approved |

Trust increases when suggestions lead to successful directives.
Trust decreases when suggestions fail or are rejected.

## Tools Available

Mayor has access to two tools:

1. **suggest_directive** - Suggest work to Control Tower
2. **get_trust_status** - Check current trust level

See `mayor/tools.py` for full schemas.

## Development

```bash
# Run tests
PYTHONPATH=jail/containers/openclaw pytest jail/tests/ -v

# Test Cerebras client locally
python -c "
from mayor.cerebras_client import MayorCerebrasClient
client = MayorCerebrasClient()
print('Health:', client.health_check())
"
```

## Troubleshooting

### "CEREBRAS_API_KEY not set"
Ensure `~/.secrets/MASTER_KEYS.env` is sourced and the key is exported.

### Container can't reach Suggestions API
Check that `host.docker.internal` resolves correctly:
```bash
docker exec openclaw-mayor ping -c1 host.docker.internal
```

### Trust level stuck at L0
Suggestions must be accepted AND the resulting directives must succeed.
Check `curl http://localhost:8100/trust` for details.

## Files

| File | Purpose |
|------|---------|
| `mayor/main.py` | Main entry point and loop |
| `mayor/cerebras_client.py` | Cerebras LLM wrapper |
| `mayor/tools.py` | Tool definitions |
| `mayor/slack_bot.py` | Slack integration (Phase 2) |
| `Dockerfile` | Container build |
| `docker-compose.yml` | Container orchestration |
| `system_prompt.txt` | Mayor's personality and rules |
