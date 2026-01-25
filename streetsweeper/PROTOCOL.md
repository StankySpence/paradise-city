# Street Sweeper Protocol

**Purpose:** Proactive health monitoring across Paradise City.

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

## Future Enhancements

- [ ] Deep sweep with Sonnet analysis
- [ ] Forensic sweep with Opus investigation
- [ ] Auto-cleanup of orphaned work
- [ ] Scheduled sweep daemon
- [ ] Integration with Infrastructure dispatch board
