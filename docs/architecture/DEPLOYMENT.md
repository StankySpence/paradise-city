# Paradise City Deployment Guide

**Version:** 1.0.0  
**Last Updated:** 2026-02-16  

---

## Deployment Options

| Method | Use Case | Complexity |
|--------|----------|------------|
| **LaunchAgent** | Personal macOS | Low |
| **systemd** | Linux server | Low |
| **Docker** | Containerized | Medium |
| **Docker Compose** | Full stack | Medium |
| **Manual** | Development | Low |

---

## LaunchAgent Configuration (macOS)

### Factory Daemon

```xml
<!-- scripts/mini/com.paradise-city.daemon.plist -->
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.paradise-city.daemon</string>

    <key>ProgramArguments</key>
    <array>
        <string>/Users/dru/.local/bin/uv</string>
        <string>run</string>
        <string>python</string>
        <string>factory/daemon.py</string>
    </array>

    <key>WorkingDirectory</key>
    <string>/Users/dru/DEV/paradise-city</string>

    <key>EnvironmentVariables</key>
    <dict>
        <key>PYTHONPATH</key>
        <string>/Users/dru/DEV/paradise-city</string>
        <key>PATH</key>
        <string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/Users/dru/.local/bin</string>
    </dict>

    <key>RunAtLoad</key>
    <true/>

    <key>KeepAlive</key>
    <dict>
        <key>SuccessfulExit</key>
        <false/>
    </dict>

    <key>StandardOutPath</key>
    <string>/Users/dru/.autonomous/paradise-city/logs/daemon.stdout.log</string>

    <key>StandardErrorPath</key>
    <string>/Users/dru/.autonomous/paradise-city/logs/daemon.stderr.log</string>

    <key>ThrottleInterval</key>
    <integer>60</integer>
</dict>
</plist>
```

### Installation

```bash
# 1. Copy plist to LaunchAgents
cp scripts/mini/com.paradise-city.daemon.plist ~/Library/LaunchAgents/

# 2. Load the service
launchctl load ~/Library/LaunchAgents/com.paradise-city.daemon.plist

# 3. Verify it's running
launchctl list | grep paradise-city

# 4. Check logs
tail -f ~/.autonomous/paradise-city/logs/daemon.stdout.log
```

### Management Commands

```bash
# Start
launchctl start com.paradise-city.daemon

# Stop
launchctl stop com.paradise-city.daemon

# Unload
launchctl unload ~/Library/LaunchAgents/com.paradise-city.daemon.plist

# Reload after changes
launchctl unload ~/Library/LaunchAgents/com.paradise-city.daemon.plist
launchctl load ~/Library/LaunchAgents/com.paradise-city.daemon.plist
```

### Git Poller (Auto-Update)

```xml
<!-- scripts/mini/com.paradise-city.git-poller.plist -->
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.paradise-city.git-poller</string>
    
    <key>ProgramArguments</key>
    <array>
        <string>/bin/sh</string>
        <string>/Users/dru/DEV/paradise-city/scripts/git-poll.sh</string>
    </array>
    
    <key>StartInterval</key>
    <integer>60</integer>
    
    <key>RunAtLoad</key>
    <true/>
</dict>
</plist>
```

---

## systemd Configuration (Linux)

### Factory Daemon

```ini
# /etc/systemd/system/paradise-city.service
[Unit]
Description=Paradise City Factory Daemon
After=network.target

[Service]
Type=simple
User=paradise
Group=paradise
WorkingDirectory=/opt/paradise-city
Environment=PYTHONPATH=/opt/paradise-city
Environment=PATH=/usr/local/bin:/usr/bin:/bin
ExecStart=/opt/paradise-city/venv/bin/python factory/daemon.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### Installation

```bash
# 1. Copy service file
sudo cp paradise-city.service /etc/systemd/system/

# 2. Reload systemd
sudo systemctl daemon-reload

# 3. Enable and start
sudo systemctl enable paradise-city
sudo systemctl start paradise-city

# 4. Check status
sudo systemctl status paradise-city
```

### Management Commands

```bash
sudo systemctl start paradise-city
sudo systemctl stop paradise-city
sudo systemctl restart paradise-city
sudo systemctl status paradise-city
sudo journalctl -u paradise-city -f
```

---

## Docker Deployment

### OpenClaw Mayor Container

```dockerfile
# jail/containers/openclaw/Dockerfile
FROM python:3.12-slim

WORKDIR /app

# Install dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python packages
RUN pip install --no-cache-dir \
    cerebras-cloud-sdk \
    httpx \
    pydantic \
    python-telegram-bot

# Create non-root user
RUN useradd -m -s /bin/bash mayor
USER mayor

# Copy application
COPY --chown=mayor:mayor mayor/ /app/mayor/
COPY --chown=mayor:mayor system_prompt.txt /app/

ENTRYPOINT ["python", "-m", "mayor.main"]
```

### Build and Run

```bash
# Build
cd jail/containers/openclaw
docker build -t openclaw-mayor:latest .

# Run
docker run -d \
  --name openclaw-mayor \
  --env-file .env \
  openclaw-mayor:latest
```

---

## Docker Compose (Full Stack)

```yaml
# docker-compose.yml
version: '3.8'

services:
  # Paradise City Core
  paradise-city:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: paradise-city
    restart: unless-stopped
    volumes:
      - ./:/app
      - paradise-data:/app/data
      - ~/.autonomous:/root/.autonomous
    environment:
      - PYTHONPATH=/app
      - ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}
      - OPENAI_API_KEY=${OPENAI_API_KEY}
    ports:
      - "5000:5000"  # Dashboard
    networks:
      - paradise-network

  # PostgreSQL (optional, for scaling)
  postgres:
    image: postgres:16-alpine
    container_name: paradise-postgres
    restart: unless-stopped
    environment:
      POSTGRES_USER: paradise
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: paradise
    volumes:
      - postgres-data:/var/lib/postgresql/data
    networks:
      - paradise-network

  # Redis (optional, for queue)
  redis:
    image: redis:7-alpine
    container_name: paradise-redis
    restart: unless-stopped
    networks:
      - paradise-network

  # Ollama (local LLM)
  ollama:
    image: ollama/ollama:latest
    container_name: paradise-ollama
    restart: unless-stopped
    volumes:
      - ollama-data:/root/.ollama
    networks:
      - paradise-network

  # Monitoring
  prometheus:
    image: prom/prometheus:latest
    container_name: paradise-prometheus
    restart: unless-stopped
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml
    ports:
      - "9090:9090"
    networks:
      - paradise-network

volumes:
  paradise-data:
  postgres-data:
  ollama-data:

networks:
  paradise-network:
    driver: bridge
```

### Usage

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop
docker-compose down

# Update
docker-compose pull
docker-compose up -d
```

---

## Environment Variables

### Required

| Variable | Purpose | Example |
|----------|---------|---------|
| `PYTHONPATH` | Module path | `/Users/dru/DEV/paradise-city` |
| `HOME` | User home | `/Users/dru` |

### API Keys (via Locksmith)

| Variable | Service | Used By |
|----------|---------|---------|
| `ANTHROPIC_API_KEY` | Claude API | Embassy |
| `OPENAI_API_KEY` | OpenAI API | Embassy |
| `GOOGLE_API_KEY` | Gemini API | Embassy |
| `CEREBRAS_API_KEY` | Cerebras API | Embassy |
| `SLACK_BOT_TOKEN` | Slack API | Postal |
| `GITHUB_TOKEN` | GitHub API | Factory |
| `NOTION_TOKEN` | Notion API | Various |

**Note:** Store in Locksmith vault, not environment:

```python
from locksmith import get_credential
api_key = get_credential("ANTHROPIC_API_KEY")
```

### Docker-Specific

| Variable | Purpose | Example |
|----------|---------|---------|
| `OLLAMA_HOST` | Ollama URL | `http://ollama:11434` |
| `DATABASE_URL` | PostgreSQL | `postgresql://...` |
| `REDIS_URL` | Redis | `redis://redis:6379` |

### .env Template

```bash
# .env.template
# Copy to .env and fill in values

# API Keys (only for Docker, otherwise use Locksmith)
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
CEREBRAS_API_KEY=...

# Slack
SLACK_BOT_TOKEN=xoxb-...
SLACK_SIGNING_SECRET=...

# PostgreSQL (if using)
POSTGRES_PASSWORD=secure_password

# GitHub
GITHUB_TOKEN_READONLY=ghp_...

# Telegram
TELEGRAM_BOT_TOKEN=...
```

---

## Monitoring Setup

### Street Sweeper (Built-in)

```bash
# Run automatically via session hook
.claude/hooks/session-start-sweeper.sh

# Or manually
python -m streetsweeper sweep quick
python -m streetsweeper sweep standard
python -m streetsweeper sweep deep
```

### Prometheus Metrics

```python
# monitoring/metrics.py
from prometheus_client import Counter, Histogram, Gauge

requests_total = Counter('paradise_requests_total', 'Total requests')
request_duration = Histogram('paradise_request_duration_seconds', 'Request duration')
active_agents = Gauge('paradise_active_agents', 'Number of active agents')
governor_budget = Gauge('paradise_governor_budget_remaining', 'Remaining budget')
```

### Health Endpoint

```python
# app.py
@app.route('/health')
def health():
    return {
        'status': 'healthy',
        'governor': get_governor().status(),
        'buildings': get_building_health(),
        'timestamp': datetime.now().isoformat()
    }
```

### Alerting Rules

```yaml
# monitoring/alerts.yml
alerts:
  - name: GovernorBudgetLow
    condition: governor_budget < 10%
    severity: warning
    action: notify_slack

  - name: BuildingUnhealthy
    condition: building_health < 50%
    severity: critical
    action: page_oncall

  - name: AgentStuck
    condition: agent_runtime > 1h
    severity: warning
    action: notify_slack
```

---

## Log Management

### Log Locations

| Component | Log Path |
|-----------|----------|
| Factory Daemon | `~/.autonomous/paradise-city/logs/daemon.*.log` |
| Street Sweeper | `~/.autonomous/paradise-city/logs/sweeper.log` |
| Radar | `~/.autonomous/paradise-city/logs/radar.log` |
| App | `~/.autonomous/paradise-city/logs/app.log` |

### Log Rotation

```python
# logging.conf
[handlers]
keys=rotating

[handler_rotating]
class=handlers.RotatingFileHandler
args=('app.log', 'a', 10485760, 5)  # 10MB, 5 backups
```

### Centralized Logging (Future)

```yaml
# docker-compose.logging.yml
services:
  loki:
    image: grafana/loki:latest
    ports:
      - "3100:3100"
  
  promtail:
    image: grafana/promtail:latest
    volumes:
      - /var/log:/var/log:ro
      - ./promtail.yml:/etc/promtail/config.yml
```

---

## Backup Strategy

### What to Back Up

| Path | Priority | Method |
|------|----------|--------|
| `~/.autonomous/paradise-city/*.db` | Critical | Daily |
| `~/.autonomous/factory/tickets/` | High | Daily |
| `~/.secrets/paradise-city/` | Critical | Weekly |
| `~/DEV/paradise-city/` | Medium | Git |

### Backup Script

```bash
#!/bin/bash
# scripts/backup.sh

BACKUP_DIR="$HOME/.backups/paradise-city/$(date +%Y%m%d)"
mkdir -p "$BACKUP_DIR"

# Databases
cp ~/.autonomous/paradise-city/controltower/*.db "$BACKUP_DIR/"
cp ~/.autonomous/paradise-city/memory/*.db "$BACKUP_DIR/"
cp ~/.autonomous/factory/*.db "$BACKUP_DIR/"

# Vault (encrypted)
locksmith backup --encrypt --output="$BACKUP_DIR/vault.enc"

# Compress
tar czf "$BACKUP_DIR.tar.gz" "$BACKUP_DIR"
rm -rf "$BACKUP_DIR"

# Upload to cloud (optional)
# aws s3 cp "$BACKUP_DIR.tar.gz" s3://paradise-backups/
```

### Recovery

```bash
#!/bin/bash
# scripts/restore.sh

BACKUP_FILE="$1"

# Stop services
launchctl stop com.paradise-city.daemon

# Restore
tar xzf "$BACKUP_FILE" -C ~/.autonomous/

# Restore vault
locksmith restore --input=vault.enc

# Start services
launchctl start com.paradise-city.daemon
```

---

## Security Checklist

### Before Production

- [ ] Locksmith vault initialized
- [ ] All DB files have 0600 permissions
- [ ] No hardcoded API keys in code
- [ ] Log rotation configured
- [ ] Backup strategy tested
- [ ] Monitoring alerts active
- [ ] `.env` in `.gitignore`

### Regular Maintenance

- [ ] Review audit logs weekly
- [ ] Rotate API keys quarterly
- [ ] Test restore from backup monthly
- [ ] Update dependencies monthly
- [ ] Review Street Sweeper alerts daily

---

## Troubleshooting

### Service Won't Start

```bash
# Check logs
launchctl stderr com.paradise-city.daemon

# Check permissions
ls -la ~/.autonomous/paradise-city/

# Verify Python path
python -c "import paradise; print('OK')"
```

### Database Locked

```bash
# Find and kill process
lsof ~/.autonomous/paradise-city/controltower/projects.db

# Or restart service
launchctl stop com.paradise-city.daemon
launchctl start com.paradise-city.daemon
```

### Out of Disk Space

```bash
# Check usage
du -sh ~/.autonomous/paradise-city/

# Clean logs
find ~/.autonomous/paradise-city/logs -name "*.log.*" -mtime +7 -delete

# Archive old tickets
python -m factory archive --older-than 30d
```

---

## Related Documents

- [OVERVIEW.md](./OVERVIEW.md) - System architecture
- [SCALING.md](./SCALING.md) - Scaling strategies
- [SECURITY.md](./SECURITY.md) - Security configuration
