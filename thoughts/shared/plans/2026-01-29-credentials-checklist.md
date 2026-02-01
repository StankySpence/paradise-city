# Credentials Checklist - M4 Mini Deployment

**Created:** 2026-01-29
**Purpose:** Ensure all required credentials are configured before Mini deployment

---

## Required Credentials

All credentials must be in `~/.secrets/MASTER_KEYS.env` on the Mini.

### Core Infrastructure

| Key | Purpose | Status | How to Get |
|-----|---------|--------|------------|
| `SLACK_BOT_TOKEN` | Postal bot messaging | Check | Slack App > OAuth > Bot Token (xoxb-...) |
| `SLACK_APP_TOKEN` | Socket Mode listener | Check | Slack App > Basic Info > App-Level Tokens (xapp-...) |
| `GITHUB_TOKEN` | Git operations, webhooks | Check | GitHub Settings > Developer > Personal Access Tokens |
| `NOTION_TOKEN` | Notion integration | Check | Notion Integrations > Internal Integration |

### Finance Sentinel

| Key | Purpose | Status | How to Get |
|-----|---------|--------|------------|
| `XAI_API_KEY` | Grok reasoning | **NEW** | https://console.x.ai/ > API Keys |
| `KALSHI_API_KEY` | Market data | Check | https://kalshi.com/api > Get API Key |
| `NCEI_TOKEN` | Weather history | Check | https://www.ncdc.noaa.gov/cdo-web/token |

### Moltbot

| Key | Purpose | Status | How to Get |
|-----|---------|--------|------------|
| ~~`TELEGRAM_BOT_TOKEN`~~ | ~~Telegram bot~~ | Removed | Using Slack only |

### Optional (Not Required for Initial Deploy)

| Key | Purpose | Status | How to Get |
|-----|---------|--------|------------|
| `ANTHROPIC_API_KEY` | Claude fallback | Optional | https://console.anthropic.com |
| `OPENAI_API_KEY` | OpenAI fallback | Optional | https://platform.openai.com |
| `REDDIT_CLIENT_ID` | Reddit API | Optional | https://www.reddit.com/prefs/apps |
| `REDDIT_CLIENT_SECRET` | Reddit API | Optional | Same as above |

---

## MASTER_KEYS.env Template

```bash
# ~/.secrets/MASTER_KEYS.env
# Source of truth for all API credentials

# === SLACK ===
export SLACK_BOT_TOKEN="xoxb-..."
export SLACK_APP_TOKEN="xapp-..."
export SLACK_BOT_POSTAL="xoxb-..."  # If separate bot for Postal

# === GITHUB ===
export GITHUB_TOKEN="ghp_..."

# === NOTION ===
export NOTION_TOKEN="secret_..."

# === XAI (GROK) ===
export XAI_API_KEY="xai-..."

# === KALSHI ===
export KALSHI_API_KEY="..."

# === WEATHER ===
export NCEI_TOKEN="..."

# === TELEGRAM (REMOVED - using Slack only) ===
# export TELEGRAM_BOT_TOKEN="..."

# === OPTIONAL ===
# export ANTHROPIC_API_KEY="sk-ant-..."
# export OPENAI_API_KEY="sk-..."
# export REDDIT_CLIENT_ID="..."
# export REDDIT_CLIENT_SECRET="..."
```

---

## Verification Script

Run this on Mini after copying credentials:

```bash
#!/bin/bash
# verify-credentials.sh

echo "=== Credential Verification ==="

source ~/.secrets/MASTER_KEYS.env

check_key() {
    local key=$1
    local required=$2
    local val="${!key}"

    if [ -n "$val" ]; then
        echo "✓ $key: ${val:0:10}..."
    elif [ "$required" = "required" ]; then
        echo "✗ $key: MISSING (REQUIRED)"
    else
        echo "○ $key: not set (optional)"
    fi
}

echo ""
echo "Core Infrastructure:"
check_key SLACK_BOT_TOKEN required
check_key SLACK_APP_TOKEN required
check_key GITHUB_TOKEN required
check_key NOTION_TOKEN required

echo ""
echo "Finance Sentinel:"
check_key XAI_API_KEY required
check_key KALSHI_API_KEY required
check_key NCEI_TOKEN required

echo ""
echo "Moltbot:"
echo "  (Uses Slack tokens above - no additional keys needed)"

echo ""
echo "Optional:"
check_key ANTHROPIC_API_KEY optional
check_key OPENAI_API_KEY optional
check_key REDDIT_CLIENT_ID optional

echo ""
echo "=== Verification Complete ==="
```

---

## New Keys to Obtain

### 1. XAI API Key (Grok)

1. Go to https://console.x.ai/
2. Sign in with X (Twitter) account
3. Navigate to API Keys
4. Create new key
5. Copy to `~/.secrets/MASTER_KEYS.env` as `XAI_API_KEY`

**Pricing:**
- Input: $0.20 per 1M tokens
- Output: $0.50 per 1M tokens
- Free tier: Check current limits

### ~~2. Telegram Bot Token~~ (Removed)

Using Slack only - no Telegram integration needed.

---

## Slack App Configuration

Ensure Slack app has these scopes:

### Bot Token Scopes
- `chat:write` - Send messages
- `chat:write.public` - Post in public channels
- `channels:read` - List channels
- `reactions:write` - Add reactions
- `files:write` - Upload files (for attachments)

### App-Level Token Scopes
- `connections:write` - Socket Mode

### Event Subscriptions
Enable Socket Mode and subscribe to:
- `app_mention` - When bot is @mentioned
- `message.im` - Direct messages to bot

---

## Transfer Checklist

Before Mini deployment:

1. [ ] Verify all credentials work on laptop first
2. [ ] Create SEPARATE Anthropic account for Moltbot (token isolation)
3. [ ] Get XAI API key for Grok (Finance Sentinel)
4. [ ] Copy MASTER_KEYS.env to Mini: `scp ~/.secrets/MASTER_KEYS.env mini:~/.secrets/`
5. [ ] Run verification script on Mini
6. [ ] Test each integration individually
7. [ ] Confirm Slack bots can post
8. [ ] Confirm Grok API responds

---

## Security Notes

- Never commit credentials to git
- MASTER_KEYS.env should be chmod 600
- Each machine has its own copy (no sync)
- Rotate tokens if compromised
- Locksmith vault can store encrypted versions as backup

