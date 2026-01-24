# Control Tower Migration Guide

**For Users Upgrading from City Hall**

This guide helps you migrate from the old `cityhall/` structure to the new `controltower/` architecture.

---

## Overview

**What Changed:**
- `cityhall/` directory renamed to `controltower/`
- Strategic logic (swarms, decisions, directives) remains in Control Tower
- Orchestration logic (planning, routing, escalation) moved from Kitchen to Control Tower
- Kitchen simplified to focus on pure execution

**Why:**
- Better metaphor: "Control Tower" conveys active coordination
- Clear separation: Command (Control Tower) vs Execution (Kitchen)
- Centralized orchestration: All coordination in one place
- Scalable architecture: Easier to add buildings and features

---

## Migration Checklist

### For End Users

If you're using Paradise City as-is, the migration is **automatic**. The migration script has already:

- ✅ Renamed `cityhall/` to `controltower/`
- ✅ Updated all imports
- ✅ Migrated data directories
- ✅ Updated Postal routes

**Action Required:** None! Just pull the latest code.

### For Developers/Contributors

If you have custom code or scripts that reference City Hall:

#### 1. Update Import Statements

**Before:**
```python
from cityhall import directives
from cityhall.decisions import DecisionEngine
from cityhall.swarms import launch_swarm
```

**After:**
```python
from controltower import directives
from controltower.decisions import DecisionEngine
from controltower.swarms import launch_swarm
```

#### 2. Update File Paths

**Before:**
```python
CITYHALL_ROOT = Path.home() / ".autonomous" / "paradise-city" / "cityhall"
decisions_dir = CITYHALL_ROOT / "decisions"
```

**After:**
```python
CONTROLTOWER_ROOT = Path.home() / ".autonomous" / "paradise-city" / "controltower"
decisions_dir = CONTROLTOWER_ROOT / "decisions"
```

#### 3. Update Command Line Usage

**Before:**
```bash
python cityhall/directives.py issue "add feature X"
python cityhall/projects.py scan
```

**After:**
```bash
python controltower/directives.py issue "add feature X"
python controltower/projects.py scan
```

#### 4. Update Documentation References

Search your documentation for:
- "City Hall" → "Control Tower"
- "cityhall" → "controltower"
- "city hall" → "control tower"

---

## Data Migration

### Automatic Migration

The migration script automatically moved:

**Before:**
```
~/.autonomous/paradise-city/cityhall/
├── decisions/
├── directives/
├── projects.db
└── swarms/
```

**After:**
```
~/.autonomous/paradise-city/controltower/
├── decisions/
├── directives/
├── projects.db
├── plans/          # NEW: Execution plans
├── escalations/    # NEW: Escalation events
└── swarms/
```

### Backup Location

A backup was created at:
```
~/.autonomous/paradise-city/cityhall.backup/
```

You can safely delete this after verifying everything works.

### Manual Verification

Check that your data migrated correctly:

```bash
# Check directives
python controltower/directives.py status

# Check projects
python controltower/projects.py list

# Check decisions
ls ~/.autonomous/paradise-city/controltower/decisions/
```

---

## New Features in Control Tower

### 1. Orchestration Layer

Control Tower now includes full orchestration capabilities:

**Planner** - 3-5 iteration planning loop
```bash
# Plans are created automatically when you issue directives
python controltower/directives.py issue "implement OAuth"

# View plans
ls ~/.autonomous/paradise-city/controltower/plans/
```

**Router** - Intelligent work routing
```bash
# Route work to appropriate buildings
python controltower/router.py "add user authentication"
python controltower/router.py "fix critical bug" --priority P0
```

**Escalation** - Policy-driven escalation handling
```bash
# View escalation rules
python controltower/escalation.py rules

# Check escalation history
python controltower/escalation.py history

# Test escalation triggers
python controltower/escalation.py test --trigger time_exceeded
```

### 2. Execution Plans

Control Tower now generates detailed execution plans for Kitchen:

```python
from controltower.execution_plans import KitchenExecutionPlan

plan = KitchenExecutionPlan(
    plan_id="PLAN-001",
    directive_id="DIR-001",
    goal="Implement user authentication",
    phases=[...],
    thresholds={...},
    escalation_rules={...}
)

# Validate plan
if plan.validate():
    # Send to Kitchen
    plan_dict = plan.to_dict()
```

### 3. Configuration System

New configuration files in `controltower/config/`:

- `buildings.json` - Building capabilities
- `routing_rules.json` - Routing patterns
- `escalation_policy.json` - Escalation thresholds
- `resource_limits.json` - Resource allocation

You can customize these for your environment.

---

## Breaking Changes

### Import Changes

All imports from `cityhall` must change to `controltower`:

| Old Import | New Import |
|------------|------------|
| `from cityhall.directives import ...` | `from controltower.directives import ...` |
| `from cityhall.decisions import ...` | `from controltower.decisions import ...` |
| `from cityhall.projects import ...` | `from controltower.projects import ...` |
| `from cityhall.swarms import ...` | `from controltower.swarms import ...` |

### Path Changes

All file paths referencing `cityhall` must change:

| Old Path | New Path |
|----------|----------|
| `~/.autonomous/paradise-city/cityhall/` | `~/.autonomous/paradise-city/controltower/` |
| `cityhall/directives.py` | `controltower/directives.py` |
| `cityhall/config/` | `controltower/config/` |

### Postal Routes

Postal routes automatically updated:

| Old Route | New Route |
|-----------|-----------|
| `source="cityhall"` | `source="controltower"` |
| `destination="cityhall"` | `destination="controltower"` |

### Kitchen Changes

Kitchen's interface changed slightly:

**Before (Kitchen did planning):**
```python
# Kitchen handled planning internally
kitchen.create_ticket(description)
```

**After (Control Tower sends plans):**
```python
# Control Tower creates plan, Kitchen executes
plan = controltower.create_execution_plan(directive)
kitchen.receive_execution_plan(plan)
```

---

## Compatibility

### Backward Compatibility

**Not Maintained:** The old `cityhall/` structure is no longer supported.

**Migration Required:** All code must update to use `controltower/`.

### Forward Compatibility

The new `controltower/` structure is designed to be stable:

- Configuration-driven (easy to adjust without code changes)
- Modular architecture (components can evolve independently)
- Message-based integration (loose coupling)

---

## Troubleshooting

### Issue: Import Errors

**Symptom:**
```
ModuleNotFoundError: No module named 'cityhall'
```

**Solution:**
Update all imports from `cityhall` to `controltower`.

**Quick Fix:**
```bash
# Find all references
grep -r "from cityhall" .
grep -r "import cityhall" .

# Replace (be careful!)
find . -type f -name "*.py" -exec sed -i 's/from cityhall/from controltower/g' {} +
find . -type f -name "*.py" -exec sed -i 's/import cityhall/import controltower/g' {} +
```

### Issue: Data Not Found

**Symptom:**
```
FileNotFoundError: ~/.autonomous/paradise-city/cityhall/decisions/
```

**Solution:**
Update file paths to use `controltower` instead of `cityhall`.

**Check Migration:**
```bash
# Verify data was migrated
ls ~/.autonomous/paradise-city/controltower/

# Check backup exists
ls ~/.autonomous/paradise-city/cityhall.backup/
```

### Issue: Postal Routing Errors

**Symptom:**
```
Unknown destination: cityhall
```

**Solution:**
Update Postal routes to use `controltower`.

**Verify Routes:**
```bash
# Check postal configuration
cat postal/routes.py | grep controltower
```

### Issue: Kitchen Not Receiving Plans

**Symptom:**
Kitchen creates tickets but doesn't execute properly.

**Solution:**
Ensure Kitchen is updated to receive execution plans from Control Tower.

**Check Integration:**
```bash
# Test directive flow
python controltower/directives.py issue "test directive"
python controltower/directives.py status

# Check Kitchen tickets
ls ~/.autonomous/kitchen/tickets/pending/
```

---

## Testing Your Migration

### 1. Basic Functionality Test

```bash
# Test directive issuance
python controltower/directives.py issue "test migration"

# Check status
python controltower/directives.py status

# Test project scanning
python controltower/projects.py scan
python controltower/projects.py list
```

### 2. Integration Test

```bash
# Run full integration test
python integration_test.py

# Run self-improvement test
python self_improve_test.py
```

### 3. Routing Test

```bash
# Test work routing
python controltower/router.py "implement feature X"
python controltower/router.py "fix bug Y" --priority P0
python controltower/router.py "add tests" --json
```

### 4. Escalation Test

```bash
# Test escalation rules
python controltower/escalation.py rules

# Test escalation trigger
python controltower/escalation.py test --trigger time_exceeded
```

---

## Rollback Procedure

If you encounter critical issues, you can rollback:

### Step 1: Stop All Processes

```bash
# Stop Kitchen daemon if running
pkill -f "kitchen/daemon.py"

# Stop any other Paradise City processes
```

### Step 2: Restore Backup

```bash
# Remove new controltower directory
rm -rf ~/.autonomous/paradise-city/controltower/

# Restore from backup
mv ~/.autonomous/paradise-city/cityhall.backup/ ~/.autonomous/paradise-city/cityhall/
```

### Step 3: Revert Code

```bash
# Revert to previous commit
git log --oneline | grep "before migration"
git checkout <commit-hash>
```

### Step 4: Verify Rollback

```bash
# Test old structure
python cityhall/directives.py status
python cityhall/projects.py list
```

---

## Getting Help

### Documentation

- **[PROTOCOL.md](PROTOCOL.md)** - Control Tower protocol and workflows
- **[README.md](README.md)** - Quick start and overview
- **[ARCHITECTURE.md](ARCHITECTURE.md)** - Deep dive into design decisions

### Common Issues

1. **Import errors** → Update all `cityhall` imports to `controltower`
2. **Path errors** → Update all file paths to use `controltower`
3. **Data not found** → Check `~/.autonomous/paradise-city/controltower/`
4. **Routing errors** → Verify Postal routes updated

### Support Channels

1. Check the documentation (PROTOCOL.md, README.md, ARCHITECTURE.md)
2. Review escalation logs: `~/.autonomous/paradise-city/controltower/escalations/`
3. Check directive status: `python controltower/directives.py status`
4. Review migration logs: `.migration-backup/ROLLBACK_CHECKLIST.md`

---

## Migration Timeline

### Sprint 1 (Complete) ✅
- Directory renamed: `cityhall/` → `controltower/`
- All imports updated
- Data directories migrated
- Postal routes updated
- Documentation updated

### Sprint 2 (Complete) ✅
- Planning logic moved from Kitchen
- Coordination logic moved from Kitchen
- Routing logic extracted from Kitchen
- Escalation policy moved from Kitchen
- Execution plan generation created

### Sprint 3 (In Progress) ⏳
- Integration testing
- Kitchen simplification
- Documentation completion
- Performance validation

---

## What's Next

### Immediate (Sprint 3)

1. **Integration Testing** - Verify all components work together
2. **Kitchen Simplification** - Remove old orchestration code from Kitchen
3. **Documentation** - Complete all documentation
4. **Performance** - Validate performance meets targets

### Future Enhancements

1. **ML-Based Routing** - Learn optimal routing from outcomes
2. **Predictive Escalation** - Forecast violations before they happen
3. **Multi-Building Coordination** - Parallel execution across buildings
4. **Regional Control Towers** - Multiple Control Towers for different domains

---

## FAQ

### Q: Do I need to do anything?

**A:** If you're an end user, no! The migration is automatic. If you're a developer with custom code, update your imports and paths.

### Q: Will my data be lost?

**A:** No. All data is automatically migrated from `cityhall/` to `controltower/`. A backup is kept at `cityhall.backup/`.

### Q: Can I still use the old cityhall commands?

**A:** No. All `cityhall` commands must be updated to `controltower`.

### Q: What if something breaks?

**A:** Follow the rollback procedure above, or check the troubleshooting section.

### Q: How long does migration take?

**A:** The automated migration takes < 5 minutes. Manual code updates depend on how much custom code you have.

### Q: Is this a breaking change?

**A:** Yes. All imports and paths must be updated. However, the functionality remains the same.

### Q: Why "Control Tower" instead of "City Hall"?

**A:** "Control Tower" better conveys active coordination and oversight, like an air traffic control tower managing all city activity.

### Q: What happened to Kitchen's planning logic?

**A:** It moved to Control Tower. Kitchen now focuses on pure execution, receiving detailed plans from Control Tower.

### Q: Can I customize the new configuration files?

**A:** Yes! Edit the JSON files in `controltower/config/` to customize routing, escalation, and resource allocation.

### Q: Will there be more breaking changes?

**A:** No. The architecture is now stable. Future changes will be backward compatible.

---

## Summary

**What You Need to Do:**

1. ✅ **End Users:** Nothing! Pull latest code and you're done.
2. ⚠️ **Developers:** Update imports from `cityhall` to `controltower`
3. ⚠️ **Developers:** Update file paths to use `controltower`
4. ⚠️ **Developers:** Test your custom code

**What Changed:**

- Directory: `cityhall/` → `controltower/`
- Imports: `from cityhall` → `from controltower`
- Paths: `~/.autonomous/paradise-city/cityhall/` → `~/.autonomous/paradise-city/controltower/`
- Architecture: Orchestration moved from Kitchen to Control Tower

**Benefits:**

- ✅ Better metaphor (air traffic control)
- ✅ Clear separation (command vs execution)
- ✅ Centralized orchestration
- ✅ Scalable architecture
- ✅ Easier to understand and maintain

---

**Migration Status:** Sprint 2 Complete, Sprint 3 In Progress  
**Last Updated:** 2026-01-23  
**Version:** 2.0 (Post-Migration)
