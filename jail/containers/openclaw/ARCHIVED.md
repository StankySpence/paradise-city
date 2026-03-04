# OpenClaw Jail Container — ARCHIVED

**Date:** 2026-02-20
**Reason:** OpenClaw separated from Paradise City as independent research agent

## What This Was
The `openclaw-mayor` Docker container ran a Python app that:
- Received Telegram messages via the OpenClaw gateway
- Generated "suggestions" for Paradise City operations
- Sent suggestions to the Control Tower's Suggestions API (port 8100)
- Used HMAC-signed requests for authentication
- Operated under a trust ladder (L0-L3)

## Why It Was Removed
- Minimal usage: 2 suggestions total, trust level stayed at L0
- Tight coupling added complexity without proportional value
- OpenClaw restructured as a dedicated AI/ML research & intelligence agent

## What Replaced It
OpenClaw now operates independently via its gateway LaunchAgent (`ai.openclaw.gateway`).
It no longer interacts with Paradise City's Control Tower or Suggestions API.

## Code History
All original code remains in git history. The container definitions, Dockerfile,
docker-compose.yml, and mayor Python code are preserved in this directory.
