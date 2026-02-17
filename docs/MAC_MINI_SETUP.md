# Paradise Mini Setup Guide

Complete guide for setting up Paradise Mini as the always-on execution engine for Paradise City.

**Hardware:** Mac Mini M4 24GB RAM, 512GB SSD  
**Hostname:** paradise-mini  
**Purpose:** Mayor and Operator of Paradise City - running the autonomous agent infrastructure 24/7

---

## Phase 1: macOS Setup

### 1.1 Initial Configuration

```bash
# Set computer name to paradise-mini
sudo scutil --set ComputerName "paradise-mini"
sudo scutil --set HostName "paradise-mini"
sudo scutil --set LocalHostName "paradise-mini"
```

### 1.2 Energy Settings (Never Sleep)

System Settings → Energy:
- [x] Prevent automatic sleeping when display is off
- [x] Wake for network access
- [ ] Put hard disks to sleep when possible (UNCHECK)

Or via command:
```bash
sudo pmset -a sleep 0
sudo pmset -a disksleep 0
sudo pmset -a displaysleep 10  # Display can sleep
sudo pmset -a womp 1           # Wake on network
```

### 1.3 Enable FileVault

System Settings → Privacy & Security → FileVault → Turn On

This encrypts all data at rest (RESTRICTED classification requirement).

### 1.4 Enable Remote Login (SSH)

System Settings → General → Sharing → Remote Login → ON

---

## Phase 2: Developer Tools

### 2.1 Install Homebrew

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Add to PATH (M4 silicon)
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zshrc
source ~/.zshrc
```

### 2.2 Install Core Tools

```bash
# Git
brew install git gh

# Python
brew install python@3.11

# Node (for some tools)
brew install node

# uv (Python package manager)
curl -LsSf https://astral.sh/uv/install.sh | sh

# pnpm (Node package manager)
curl -fsSL https://get.pnpm.io/install.sh | sh

# Reload shell
source ~/.zshrc
```

### 2.3 Install Ollama

```bash
curl -fsSL https://ollama.ai/install.sh | sh

# Pull models (24GB RAM allows these)
ollama pull llama3.2:13b          # Main reasoning (~8GB)
ollama pull nemotron-mini         # Fast reasoning (~4GB)
ollama pull nomic-embed-text      # Embeddings (~300MB)
ollama pull codellama:7b          # Code tasks (~4GB)

# Verify
ollama list
```

---

## Phase 3: SSH & GitHub

### 3.1 Generate SSH Key

```bash
ssh-keygen -t ed25519 -C "mini@dru"
# Press enter for default location, set passphrase (optional)

# Start ssh-agent
eval "$(ssh-agent -s)"

# Add key
ssh-add ~/.ssh/id_ed25519
```

### 3.2 Add to GitHub

```bash
# Copy public key
cat ~/.ssh/id_ed25519.pub
# Go to GitHub → Settings → SSH Keys → New SSH Key → Paste
```

Or use gh CLI:
```bash
gh auth login
# Choose SSH, follow prompts
```

### 3.3 Test Connection

```bash
ssh -T git@github.com
# Should say "Hi idirectships! You've successfully authenticated..."
```

---

## Phase 4: Tailscale

### 4.1 Install Tailscale

```bash
brew install tailscale

# Or download from https://tailscale.com/download/mac
```

### 4.2 Login & Connect

```bash
# Start Tailscale
tailscale up

# Follow the auth URL it prints
# Login with your account (or create one)
```

### 4.3 Note Your Tailscale IP

```bash
tailscale ip -4
# Example output: 100.64.123.45
```

Write this down - you'll use it on your laptop.

### 4.4 Set Machine Name (Optional)

In Tailscale admin console (https://login.tailscale.com/admin/machines):
- Find your Paradise Mini
- Click "..." → Edit machine name → "paradise-mini"

Now you can use `paradise-mini` instead of the IP address.

---

## Phase 5: Clone Repos & Secrets

### 5.1 Create Directory Structure

```bash
mkdir -p ~/DEV
mkdir -p ~/.secrets
mkdir -p ~/.autonomous/factory/tickets/pending
mkdir -p ~/.autonomous/factory/tickets/active
mkdir -p ~/.autonomous/factory/tickets/completed
```

### 5.2 Clone Repositories

```bash
cd ~/DEV
git clone git@github.com:idirectships/paradise-city.git
git clone git@github.com:idirectships/finance-sentinel.git
```

### 5.3 Copy Secrets from Laptop

**On your LAPTOP:**
```bash
# Copy MASTER_KEYS.env to Paradise Mini
scp ~/.secrets/MASTER_KEYS.env paradise-mini:~/.secrets/
```

### 5.4 Configure Shell

```bash
# Add to ~/.zshrc on Mini:
cat >> ~/.zshrc << 'EOF'

# Load secrets
source ~/.secrets/MASTER_KEYS.env

# PATH additions
export PATH="$HOME/.local/bin:$PATH"
export PATH="/opt/homebrew/bin:$PATH"

# Ollama
export OLLAMA_HOST="http://localhost:11434"
EOF

source ~/.zshrc
```

### 5.5 Verify Secrets Loaded

```bash
# Should show first 10 chars of keys (not the full values!)
echo "${ANTHROPIC_API_KEY:0:10}..."
echo "${SLACK_BOT_POSTAL:0:10}..."
```

---

## Phase 6: Finance Sentinel Setup

### 6.1 Install Dependencies

```bash
cd ~/DEV/finance-sentinel
uv sync
```

### 6.2 Create Log Directory

```bash
mkdir -p ~/DEV/finance-sentinel/logs
```

### 6.3 Test Components

```bash
# Test weather bot
uv run python -m monitors.weather_bot scan

# Test reddit intel
uv run python -m monitors.reddit_intel scan

# Check alerts
uv run python -m alerts.reddit check
```

### 6.4 Install LaunchAgents

```bash
# Copy plists
cp ~/DEV/finance-sentinel/scripts/com.financesentinel.*.plist ~/Library/LaunchAgents/

# Load services
launchctl load ~/Library/LaunchAgents/com.financesentinel.reddit-intel.plist
launchctl load ~/Library/LaunchAgents/com.financesentinel.weather-bot.plist

# Verify running
launchctl list | grep financesentinel
```

---

## Phase 7: Paradise City Setup

### 7.1 Install Dependencies

```bash
cd ~/DEV/paradise-city
uv sync
```

### 7.2 Create Log Directory

```bash
mkdir -p ~/DEV/paradise-city/logs
```

### 7.3 Test Daemon

```bash
# Run 60-second test
./scripts/run-daemon.sh --test-mode

# Should see "Daemon running..." messages
```

### 7.4 Install LaunchAgents

```bash
# Copy plists from mini scripts folder
cp ~/DEV/paradise-city/scripts/mini/com.paradise-city.*.plist ~/Library/LaunchAgents/

# Load services
launchctl load ~/Library/LaunchAgents/com.paradise-city.daemon.plist
launchctl load ~/Library/LaunchAgents/com.paradise-city.git-poller.plist

# Verify running
launchctl list | grep paradise
```

---

## Phase 8: Laptop Configuration

### 8.1 Install Tailscale on Laptop

```bash
brew install tailscale
tailscale up
# Login with same account as Mini
```

### 8.2 Configure SSH

Add to `~/.ssh/config` on your **LAPTOP**:

```
Host paradise-mini
    HostName paradise-mini  # Or use 100.x.x.x Tailscale IP
    User dru
    IdentityFile ~/.ssh/id_ed25519
```

Test:
```bash
ssh paradise-mini
# Should connect without password prompt
```

### 8.3 Load Control Commands

Add to `~/.zshrc` on your **LAPTOP**:

```bash
# Paradise Mini control commands
source ~/DEV/paradise-city/scripts/mini/mini-control.sh
```

Then:
```bash
source ~/.zshrc
paradise-mini-status  # Should show Paradise Mini's status
```

---

## Verification Checklist

Run these to verify everything works:

### On Mini:
```bash
# Check services
launchctl list | grep -E "paradise|financesentinel"

# Check Ollama
ollama list

# Check git
cd ~/DEV/paradise-city && git status

# Check logs
tail ~/DEV/paradise-city/logs/daemon.stdout.log
tail ~/DEV/finance-sentinel/logs/*.log
```

### On Laptop:
```bash
# SSH works
ssh mini "echo 'Mini connected!'"

# Status command works
mini-status

# Push/pull works
cd ~/DEV/paradise-city
./scripts/mini/create-ticket.sh "Test ticket from laptop"
git add . && git commit -m "Test ticket" && git push
mini-pull  # Should show update
```

---

## Daily Operations

### From Laptop

| Command | What it does |
|---------|--------------|
| `paradise-mini-status` | Check all services on Paradise Mini |
| `paradise-mini-finance-logs` | View finance sentinel logs |
| `paradise-mini-paradise-logs` | View paradise city logs |
| `paradise-mini-restart-daemon` | Restart paradise city |
| `paradise-mini-restart-finance` | Restart finance sentinel |
| `paradise-mini-pull` | Force git pull |
| `paradise-mini-ollama` | Check Ollama models |
| `paradise-mini-deploy` | Push changes + trigger pull |

### Create Work for Paradise Mini

```bash
# From laptop
cd ~/DEV/paradise-city
./scripts/mini/create-ticket.sh "Implement feature X"
git add . && git commit -m "Add ticket" && git push

# Paradise Mini (Gus, the Mayor) will pick it up within 5 minutes
```

---

## Troubleshooting

### Services not starting

```bash
# Check for errors
launchctl list | grep -E "paradise|finance"
# If status is non-zero, check logs:
tail -100 ~/DEV/paradise-city/logs/daemon.stderr.log
```

### Can't SSH to Mini

```bash
# Check Tailscale
tailscale status
# Both machines should show "connected"

# Try IP directly
ssh 100.x.x.x  # Mini's Tailscale IP
```

### Ollama not responding

```bash
# Start Ollama manually
ollama serve &

# Check if running
curl http://localhost:11434/api/tags
```

### Git pull fails

```bash
# Check SSH key
ssh -T git@github.com

# Check remote
git remote -v

# Manual pull
git fetch origin
git reset --hard origin/main  # CAUTION: discards local changes
```

---

## Architecture Diagram

```
┌────────────────────────────────────────────────────────────────────────┐
│                         DIRECTOR (Drew)                                 │
│                         MacBook Pro - The Cockpit                       │
│                                                                        │
│  Strategic Direction                                                   │
│  ├── Plan high-level tasks                                             │
│  ├── Review Mayor's work                                               │
│  ├── Issue directives to Paradise City                                 │
│  └── Monitor via Mission Control Dashboard                             │
│                                                                        │
└───────────────────────────────┬────────────────────────────────────────┘
                                │
                          Tailscale VPN
                          (encrypted tunnel)
                                │
┌───────────────────────────────▼────────────────────────────────────────┐
│                      PARADISE MINI (Gus)                                │
│                      Mayor & Operator of Paradise City                  │
│                                                                        │
│  Paradise City (9 Buildings):                                          │
│  ├── Control Tower (Governor, Directives)    ← Receives orders         │
│  ├── Factory (Task Execution)                ← Does the work           │
│  ├── Immigration (Swarm/Agents)              ← Spawns sub-agents       │
│  ├── Library (Research)                      ← Gathers knowledge       │
│  ├── Museum (Documentation)                  ← Creates artifacts       │
│  ├── Test Track (Validation)                 ← Tests everything        │
│  ├── Repair Shop (Debugging)                 ← Fixes failures          │
│  ├── Memory (Knowledge)                      ← Remembers              │
│  └── Notifications (Alerts)                  ← Reports to Director    │
│                                                                        │
│  Gus Runtime:                                                          │
│  perceive → orient → decide → act → learn                              │
│                                                                        │
│  LaunchAgents:                                                         │
│  ├── com.paradise-city.daemon        → Mayor's heartbeat (10s)        │
│  ├── com.paradise-city.git-poller    → Sync with Director (5min)      │
│  ├── com.gus-runner.daemon           → Background tasks (60s)         │
│  └── com.financesentinel.*           → Finance monitoring             │
│                                                                        │
│  Ollama (AI Brain):                                                    │
│  ├── llama3.2:3b/13b  → Reasoning, research, analysis                 │
│  ├── codellama:7b     → Code generation                               │
│  └── nomic-embed-text → Memory embeddings                             │
│                                                                        │
│  Data (encrypted, local):                                              │
│  ├── ~/.autonomous/paradise-city/  ← City state, buildings, memory    │
│  ├── ~/.openclaw/workspace/        ← SOUL, IDENTITY, configs          │
│  ├── ~/DEV/                        ← Code repositories                │
│  └── ~/.secrets/                   ← API keys, credentials            │
│                                                                        │
└────────────────────────────────────────────────────────────────────────┘
```

---

**Created:** 2026-01-29
**Status:** Ready for deployment
