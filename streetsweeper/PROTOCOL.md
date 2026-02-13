# Street Sweeper Protocol

**Purpose:** Proactive health monitoring across Paradise City.

**Scope:** Paradise City bugs ONLY. External project bugs go to the appropriate building (Factory for tickets, Repair Shop for debugging workflows).

## Status

| Field | Value |
|-------|-------|
| **Operational State** | Active |
| **Completion** | 80% |
| **Last Updated** | 2026-02-13 |
| **Known Issues** | 9 checks still missing CAN_REMEDIATE remediation support (being added in Sprint 1-2). |

---

## Responsibilities

1. **Building Health** - Verify all buildings are importable
2. **State Integrity** - Check JSON state files are valid
3. **Budget Monitoring** - Alert on Governor budget issues
4. **Orphan Detection** - Find stale/stuck work items

---

## Sweep Levels

| Level | Checks | When to Use |
|-------|--------|-------------|
| **quick** | Buildings, State | Fast check, SessionStart |
| **standard** | Quick + Budget + Orphans | Default, regular monitoring |
| **deep** | Standard + Analysis | Future: Sonnet-level review |
| **forensic** | Deep + Full Audit | Future: Opus investigation |

---

## Usage

```bash
# Quick health check
python -m streetsweeper sweep quick

# Standard sweep (default)
python -m streetsweeper sweep standard
python -m streetsweeper sweep

# Check status
python -m streetsweeper status

# View latest report
python -m streetsweeper latest
python -m streetsweeper latest --json
```

---

## Check Details

### Buildings Check
- Imports each building module
- Reports which buildings passed/failed
- Warns on deprecated aliases (factory → factory)

### State Files Check
- Validates JSON syntax
- Checks for empty files
- Monitors file size (warns if bloated)

### Budget Check
- Monitors Governor remaining budget
- Thresholds: 25% = warning, 10% = critical
- Reports closed resource gates

### Orphan Check
- Finds work active > 1 hour (warning)
- Finds work active > 4 hours (critical)
- Helps identify stuck/crashed workers

---

## Data Paths

| Data | Path |
|------|------|
| Reports | `~/.autonomous/paradise-city/streetsweeper/reports/` |

---

## Integration Points

- **SessionStart Hook** - Can trigger quick sweep
- **Governor** - Reads budget status
- **WorkRegistry** - Reads active work for orphan detection
- **All Buildings** - Import verification

---

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Healthy or degraded |
| 1 | Critical health |

---

---

## Expert Patterns

### Four Golden Signals
Monitor these for every building:
1. **Latency:** How long operations take
2. **Traffic:** Request/work item throughput
3. **Errors:** Failure rate and types
4. **Saturation:** Resource utilization (budget, memory, queue depth)

### Observability Layers
```
┌──────────────────────────────────────┐
│ L3: Business Metrics (tickets/hour) │
├──────────────────────────────────────┤
│ L2: Application Health (error rates) │
├──────────────────────────────────────┤
│ L1: Infrastructure (CPU, memory)     │
└──────────────────────────────────────┘
```

### Chaos Engineering Lite
Periodic fault injection to test resilience:
- Simulate budget exhaustion (Governor)
- Inject import failures (Buildings)
- Corrupt state files (State check)
- Create artificial orphans (Orphan check)

### Predictive Alerting
Don't just alert on thresholds, predict them:
```
if trend(budget_usage, 1h) > 0.5:
    alert("Budget exhaustion predicted in ~{remaining/rate} hours")
```

---

## Decision Trees

### Sweep Level Selection
```
Trigger received
    │
    ├─ SessionStart? ──────────► QUICK (fast, non-blocking)
    │
    ├─ Scheduled check? ───────► STANDARD (default)
    │
    ├─ After incident? ────────► DEEP (thorough analysis)
    │
    └─ Security concern? ──────► FORENSIC (full audit)
```

### Issue Escalation
```
Issue detected
    │
    ├─ Import failure? ────────► CRITICAL (blocks all work)
    │
    ├─ Budget < 10%? ──────────► CRITICAL (work will stop)
    │
    ├─ Budget < 25%? ──────────► WARNING (plan ahead)
    │
    ├─ Orphan > 4h? ───────────► CRITICAL (stuck work)
    │
    ├─ Orphan > 1h? ───────────► WARNING (slow work)
    │
    └─ State corruption? ──────► CRITICAL (data loss risk)
```

---

## Anti-Patterns

| Anti-Pattern | Why It's Bad | Fix |
|--------------|--------------|-----|
| **Alert fatigue** | Too many warnings = ignored | Tune thresholds, aggregate |
| **Sweep storms** | Frequent sweeps = overhead | Rate limit, schedule smartly |
| **Silent failures** | Missing error paths | Always surface errors |
| **Stale reports** | Old data misleads | Timestamp everything |

---

## Observability

### Key Metrics
- **Sweep duration:** How long each level takes
- **Issues per sweep:** Trend over time
- **False positive rate:** Alerts that weren't real issues
- **Time to detection:** How fast issues are found

### Health Score Formula
```
health = 100 - (critical * 30) - (warning * 10) - (info * 2)
```

### Dashboard Signals
| Signal | Meaning |
|--------|---------|
| GREEN | Health > 80, no criticals |
| YELLOW | Health 50-80 or warnings |
| RED | Health < 50 or criticals |

---

## Recovery Playbooks

### Building Import Failure
1. Identify which building failed
2. Check for syntax errors in building's `__init__.py`
3. Verify dependencies are installed
4. Run `python -c "import building"` manually
5. If persistent, create Repair Shop ticket

### Budget Exhaustion
1. Alert Control Tower immediately
2. Pause non-critical work via Governor
3. Calculate burn rate and ETA to zero
4. Request budget increase or work prioritization

### Orphaned Work
1. Query WorkRegistry for items > 4h
2. Check if worker process is alive
3. If dead, mark work as FAILED
4. Re-queue or escalate to Repair Shop

### State Corruption
1. Identify corrupted file
2. Check for backup (`.bak` file)
3. If backup exists, restore it
4. If no backup, reconstruct from logs
5. Create ticket for root cause analysis

---

## Future Enhancements

- [ ] Deep sweep with Sonnet analysis
- [ ] Forensic sweep with Opus investigation
- [ ] Auto-cleanup of orphaned work
- [ ] Scheduled sweep daemon
- [ ] Integration with Infrastructure dispatch board
