# Jail Building

Container isolation for untrusted workloads in Paradise City.

## Purpose

Jail provides secure isolation for running untrusted code:
- Network quarantine (whitelist-only access)
- Resource limits (CPU, memory, disk)
- Circuit breaker for failure isolation
- Emergency quarantine capability

## Usage

### Start OpenClaw Mayor
```bash
scripts/start-mayor.sh
```

### Check Status
```bash
scripts/mayor-status.sh
```

### Emergency Quarantine
```bash
scripts/quarantine-mayor.sh "reason"
```

### Release from Quarantine
```bash
scripts/release-mayor.sh
```

## Network Policy

OpenClaw Mayor is allowed to access:
- Slack (messaging)
- Anthropic API, OpenAI API (thinking)
- GitHub (limited write access)
- Ollama (local LLM)
- Suggestions API (localhost:8100)

### GitHub Permissions

OpenClaw CAN:
- View issues, PRs, and repository contents
- Create and update issues
- Create PRs from feature branches
- Push commits to feature branches
- Check CI status and review commit history

OpenClaw CANNOT:
- Merge PRs to main/master (human approves merges)
- Push directly to main/master (protected branches)
- Delete branches
- Modify repository settings or collaborators

This is enforced by:
1. GitHub token scopes (no merge capability)
2. Branch protection rules on main/master

Blocked:
- Tailscale (user's laptop - prevents lateral movement)
- ClawHub (supply chain risk)
- Personal messaging (Signal, WhatsApp, Telegram, Discord)

## Trust Evolution

| Level | Name | Review Threshold |
|-------|------|------------------|
| L0 | Baby | All suggestions |
| L1 | Toddler | P0/P1 only |
| L2 | Child | P0 only |
| L3 | Adult | None (auto-approve) |

Promotion requires 95%+ acceptance rate and minimum suggestion count.

## Circuit Breaker

Trips after:
- 3 container crashes in 5 minutes
- Network policy violation
- Manual quarantine

When tripped:
- Container stopped
- Restart blocked
- Alert sent to Slack
- Requires manual `release-mayor.sh` to restart

## Files

| File | Purpose |
|------|---------|
| `containers/manager.py` | Docker lifecycle management |
| `containers/policies.py` | Security policy definitions |
| `network/firewall.py` | macOS pf firewall rules |
| `network/whitelist.py` | Allowed endpoints |
| `circuit_breaker/breaker.py` | Failure isolation |
| `config/openclaw.yaml` | OpenClaw network policy |
