# Paradise City Project Health Dashboard

A unified dashboard for monitoring the health of all Paradise City ecosystem projects.

## Features

- **Git Status Monitoring**: Tracks branch, uncommitted changes, untracked files
- **Test Status**: Checks if tests pass, fail, or are skipped
- **Commit Health**: Monitors days since last commit
- **Open Issues**: Integrates with GitHub CLI to track issues
- **Health Scoring**: 0-100 score with color-coded status (green/yellow/red)
- **Trend Analysis**: Tracks health over time
- **Web Dashboard**: Real-time display in Paradise City Mission Control
- **API Endpoints**: RESTful API for health data

## Projects Monitored

1. **paradise-city** - Main dashboard and city management
2. **straincellar** - Strain enrichment system
3. **abledumb** - Audio synthesis engine
4. **vitruvian-engine-sandbox** - Backend API development
5. **borussia-minerals** - Admin dashboard
6. **gus-runner** - Task runner
7. **math-research** - Mathematical research tools

## CLI Usage

```bash
# Check all projects
python projects/health.py --all

# Check specific project
python projects/health.py -p straincellar

# Save snapshot to logs
python projects/health.py --all --save

# Show health trends
python projects/health.py trend --days 7

# Check for alerts (returns exit code 1 if unhealthy)
python projects/health.py alert

# Export to JSON
python projects/health.py export -o health_report.json
```

## API Endpoints

- `GET /api/projects/health` - Full health data for all projects
- `GET /api/projects/health/summary` - Summary statistics only
- `GET /api/projects/health/trend?days=7` - Health trend over time
- `POST /api/projects/health/refresh` - Force refresh health data

## Health Scoring

Projects are scored 0-100 based on:

| Factor | Deduction |
|--------|-----------|
| Uncommitted changes | -5 per change (max -20) |
| Untracked files | -2 per file (max -10) |
| Stale commits (>30 days) | -20 |
| Stale commits (>14 days) | -10 |
| Stale commits (>7 days) | -5 |
| Failing tests | -30 |
| Test error | -20 |
| Many open issues (>10) | -1 per issue (max -15) |

### Status Levels

- **🟢 Healthy** (80-100): Project is in good shape
- **🟡 Warning** (50-79): Needs attention
- **🔴 Critical** (0-49): Immediate action required

## Dashboard Integration

The Project Health panel is displayed in the Paradise City Mission Control UI at:
http://localhost:5000

The panel shows:
- Average health score across all projects
- Count of healthy/warning/critical projects
- Per-project status with git branch, test status, and alerts
- Detailed view with commit history and issues

## Daily Snapshots

Health snapshots are automatically saved to `logs/health/` when using `--save` flag.

To set up automated daily snapshots, add to crontab:

```bash
# Daily health check at 9 AM
0 9 * * * cd ~/DEV/paradise-city && python3 projects/health.py --all --save
```

## Files

- `projects/health_dashboard.py` - Core health monitoring library
- `projects/health.py` - CLI interface
- `logs/health/` - Daily snapshot storage
