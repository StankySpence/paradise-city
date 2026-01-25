# Control Tower Troubleshooting Guide

**Common Issues and Solutions**

This guide helps you diagnose and fix common issues with Control Tower.

---

## Table of Contents

1. [Import Errors](#import-errors)
2. [Path Errors](#path-errors)
3. [Postal Routing Issues](#postal-routing-issues)
4. [Planning Loop Issues](#planning-loop-issues)
5. [Routing Issues](#routing-issues)
6. [Escalation Issues](#escalation-issues)
7. [Factory Integration Issues](#factory-integration-issues)
8. [Data Migration Issues](#data-migration-issues)
9. [Performance Issues](#performance-issues)
10. [Configuration Issues](#configuration-issues)

---

## Import Errors

### Issue: `ModuleNotFoundError: No module named 'cityhall'`

**Symptom:**
```python
ModuleNotFoundError: No module named 'cityhall'
```

**Cause:**
Code still references old `cityhall` module name.

**Solution:**
Update all imports to use `controltower`:

```bash
# Find all references
grep -r "from cityhall" .
grep -r "import cityhall" .

# Replace (be careful!)
find . -type f -name "*.py" -exec sed -i 's/from cityhall/from controltower/g' {} +
find . -type f -name "*.py" -exec sed -i 's/import cityhall/import controltower/g' {} +
```

**Verification:**
```bash
# Check no cityhall references remain
grep -r "cityhall" . --include="*.py"
```

---

### Issue: `ImportError: cannot import name 'X' from 'controltower'`

**Symptom:**
```python
ImportError: cannot import name 'PlanningLoop' from 'controltower'
```

**Cause:**
Trying to import something that doesn't exist or was renamed.

**Solution:**
Check the correct import path:

```python
# OLD (wrong)
from controltower import PlanningLoop

# NEW (correct)
from controltower.planner import ExecutionPlan, create_plan
```

**Common Renames:**
- `PlanningLoop` → `ExecutionPlan` (in `planner.py`)
- `FactorySupervisor` → `Coordinator` (in `coordinator.py`)
- `FactoryPlan` → `ExecutionPlan` (in `planner.py`)

---

## Path Errors

### Issue: `FileNotFoundError: ~/.autonomous/paradise-city/cityhall/`

**Symptom:**
```python
FileNotFoundError: [Errno 2] No such file or directory: 
'/Users/you/.autonomous/paradise-city/cityhall/decisions/'
```

**Cause:**
Code still references old `cityhall` directory path.

**Solution:**
Update all path references:

```python
# OLD (wrong)
CITYHALL_ROOT = Path.home() / ".autonomous" / "paradise-city" / "cityhall"

# NEW (correct)
CONTROLTOWER_ROOT = Path.home() / ".autonomous" / "paradise-city" / "controltower"
```

**Quick Fix:**
```bash
# Find all path references
grep -r "cityhall" . --include="*.py" | grep -i path

# Update manually or with sed
```

---

### Issue: Data directory not found

**Symptom:**
```
FileNotFoundError: ~/.autonomous/paradise-city/controltower/decisions/
```

**Cause:**
Data directories not created or migration incomplete.

**Solution:**
Create missing directories:

```bash
mkdir -p ~/.autonomous/paradise-city/controltower/decisions
mkdir -p ~/.autonomous/paradise-city/controltower/directives
mkdir -p ~/.autonomous/paradise-city/controltower/plans
mkdir -p ~/.autonomous/paradise-city/controltower/escalations
```

**Verification:**
```bash
ls -la ~/.autonomous/paradise-city/controltower/
```

---

## Postal Routing Issues

### Issue: `Unknown destination: cityhall`

**Symptom:**
```
PostalError: Unknown destination: cityhall
```

**Cause:**
Postal routes not updated to use `controltower`.

**Solution:**
Check and update `postal/routes.py`:

```python
# OLD (wrong)
"cityhall": {
    "accepts": ["directive", "status_update"],
    ...
}

# NEW (correct)
"controltower": {
    "accepts": ["directive", "status_update", "escalation_request"],
    ...
}
```

**Verification:**
```bash
cat postal/routes.py | grep controltower
```

---

### Issue: Messages not being delivered

**Symptom:**
Messages sent but never received.

**Cause:**
Incorrect source/destination in Postal calls.

**Solution:**
Update Postal send calls:

```python
# OLD (wrong)
postal.send(source="cityhall", destination="factory", ...)

# NEW (correct)
postal.send(source="controltower", destination="factory", ...)
```

**Debug:**
```bash
# Check Postal logs
cat ~/.autonomous/postal/logs/postal.log | tail -20
```

---

## Planning Loop Issues

### Issue: Plans never approve

**Symptom:**
Plans iterate forever, never reaching approved status.

**Cause:**
Plan missing required fields or not meeting minimum iterations.

**Solution:**
Ensure plan has all required fields:

```python
plan.goal = "Clear, detailed goal"  # Required
plan.phases = [...]  # At least one phase
plan.stations_needed = ["builder"]  # At least one station
plan.add_iteration(["Initial draft"])  # Minimum 3 iterations
plan.add_iteration(["Refinement"])
plan.add_iteration(["Final polish"])
```

**Debug:**
```python
from controltower.planner import review_plan

result = review_plan(plan)
print("Approved:", result["approved"])
print("Suggestions:", result["suggestions"])
```

---

### Issue: `can_execute()` returns False

**Symptom:**
Plan seems ready but `can_execute()` returns False.

**Cause:**
Plan status not set to APPROVED or minimum iterations not met.

**Solution:**
Check plan status and iterations:

```python
print(f"Status: {plan.status}")
print(f"Iterations: {plan.current_iteration}")
print(f"Can execute: {plan.can_execute()}")

# Force approve if needed (for testing)
plan.status = PlanStatus.APPROVED
```

---

## Routing Issues

### Issue: Work routed to wrong building

**Symptom:**
Work description clearly indicates Factory but routed to Test Track.

**Cause:**
Routing patterns not matching correctly.

**Solution:**
Check routing rules in `controltower/config/routing_rules.json`:

```json
{
  "patterns": [
    {
      "pattern": "implement|add|create|build",
      "building": "factory",
      "confidence": 0.9
    }
  ]
}
```

**Debug:**
```bash
# Test routing
python controltower/router.py "your work description" --json

# Check confidence scores
```

---

### Issue: Low routing confidence

**Symptom:**
Routing decision has confidence < 0.5.

**Cause:**
Work description doesn't match any patterns.

**Solution:**
1. Add more specific patterns to `routing_rules.json`
2. Use explicit routing hints in context
3. Improve work description

```python
from controltower.router import WorkRouter

router = WorkRouter()
decision = router.route_work(
    "vague description",
    context={"building_hint": "factory"}  # Explicit hint
)
```

---

## Escalation Issues

### Issue: Escalations not triggering

**Symptom:**
Ticket clearly exceeds thresholds but no escalation.

**Cause:**
1. Cooldown period active
2. Thresholds configured incorrectly
3. Ticket data missing required fields

**Solution:**
Check escalation configuration:

```bash
# View rules
python controltower/escalation.py rules

# Test trigger
python controltower/escalation.py test --trigger time_exceeded
```

**Debug:**
```python
from controltower.escalation import EscalationEngine

engine = EscalationEngine()
ticket = {
    "id": "TICKET-001",
    "started_at": "2026-01-23T10:00:00",  # Required
    "turns": 25,
    "cost": 0.60,
    "station": "builder"
}

escalations = engine.check_ticket(ticket)
print(f"Found {len(escalations)} escalations")
```

---

### Issue: Escalation actions not executing

**Symptom:**
Escalation triggered but action not executed.

**Cause:**
Action artifact files not being created or picked up.

**Solution:**
Check escalation directories:

```bash
ls -la ~/.autonomous/paradise-city/controltower/escalations/
ls -la ~/.autonomous/paradise-city/controltower/escalations/human_review/
ls -la ~/.autonomous/paradise-city/controltower/escalations/helper_requests/
```

**Verify:**
```python
from controltower.escalation import EscalationEngine, EscalationAction

engine = EscalationEngine()
escalation = engine.execute_action(
    ticket=ticket,
    action=EscalationAction.NOTIFY,
    params={"message": "Test"}
)

print(f"Escalation ID: {escalation.escalation_id}")
# Check if file created
```

---

## Factory Integration Issues

### Issue: Factory not receiving execution plans

**Symptom:**
Plans sent but Factory doesn't create tickets.

**Cause:**
1. Postal routing issue
2. Factory not listening for execution plans
3. Plan format incompatible

**Solution:**
Check Postal integration:

```python
# Test plan sending
plan = create_plan("test directive")
# ... configure plan ...
handoff_id = plan.send_to_factory()
print(f"Handoff ID: {handoff_id}")

# Check Factory received it
# Look in ~/.autonomous/factory/tickets/pending/
```

**Debug:**
```bash
# Check Postal logs
cat ~/.autonomous/postal/logs/postal.log | grep execution_plan

# Check Factory tickets
ls ~/.autonomous/factory/tickets/pending/
```

---

### Issue: Factory reports escalations but Control Tower doesn't respond

**Symptom:**
Factory sends escalation requests but gets no response.

**Cause:**
Control Tower not listening for escalation requests from Factory.

**Solution:**
Verify Postal routes accept escalation requests:

```python
# In postal/routes.py
"controltower": {
    "accepts": [
        "directive",
        "status_update",
        "escalation_request"  # Must be here
    ]
}
```

---

## Data Migration Issues

### Issue: Old data not accessible

**Symptom:**
Can't find old directives or decisions after migration.

**Cause:**
Data not migrated or migrated to wrong location.

**Solution:**
Check backup and restore if needed:

```bash
# Check backup exists
ls ~/.autonomous/paradise-city/cityhall.backup/

# Check new location
ls ~/.autonomous/paradise-city/controltower/

# Restore if needed
cp -r ~/.autonomous/paradise-city/cityhall.backup/* \
      ~/.autonomous/paradise-city/controltower/
```

---

### Issue: Duplicate data

**Symptom:**
Same directives appearing twice.

**Cause:**
Migration ran multiple times.

**Solution:**
Clean up duplicates:

```bash
# Check for duplicates
ls ~/.autonomous/paradise-city/controltower/directives/ | sort | uniq -d

# Remove duplicates manually
```

---

## Performance Issues

### Issue: Planning loop takes too long

**Symptom:**
Planning loop takes > 60 seconds.

**Cause:**
1. Too many iterations
2. Complex plan with many phases
3. Slow coordinator review

**Solution:**
Optimize planning:

```python
# Limit iterations
MAX_ITERATIONS = 5  # Already set

# Simplify phases
# Break complex plans into smaller directives

# Profile performance
import time
start = time.time()
plan = create_plan(...)
# ... planning ...
print(f"Planning took {time.time() - start:.2f}s")
```

---

### Issue: Routing decisions slow

**Symptom:**
Routing takes > 5 seconds.

**Cause:**
1. Complex regex patterns
2. Large routing rules file
3. Many pattern checks

**Solution:**
Optimize routing rules:

```json
{
  "patterns": [
    {
      "pattern": "simple|pattern",  // Keep patterns simple
      "building": "factory",
      "confidence": 0.9
    }
  ]
}
```

**Cache routing decisions:**
```python
# Add caching to router
from functools import lru_cache

@lru_cache(maxsize=100)
def route_work_cached(description: str) -> RoutingDecision:
    return router.route_work(description)
```

---

## Configuration Issues

### Issue: Configuration file not found

**Symptom:**
```
FileNotFoundError: controltower/config/buildings.json
```

**Cause:**
Configuration files not created.

**Solution:**
Create default configuration:

```bash
mkdir -p controltower/config

# Create buildings.json
cat > controltower/config/buildings.json << 'EOF'
{
  "factory": {
    "capabilities": ["implement", "build", "create"],
    "stations": ["builder", "researcher", "verifier", "integrator"],
    "max_concurrent_tickets": 10,
    "accepts_execution_plans": true
  }
}
EOF
```

---

### Issue: Invalid JSON in configuration

**Symptom:**
```
json.JSONDecodeError: Expecting property name enclosed in double quotes
```

**Cause:**
Syntax error in JSON configuration file.

**Solution:**
Validate JSON:

```bash
# Check JSON syntax
python -m json.tool controltower/config/buildings.json

# Fix syntax errors (common issues):
# - Missing commas
# - Trailing commas
# - Single quotes instead of double quotes
# - Missing closing braces
```

---

## Diagnostic Commands

### Check System Health

```bash
# Check Control Tower status
python controltower/directives.py status

# Check projects
python controltower/projects.py list

# Check escalation rules
python controltower/escalation.py rules

# Check recent escalations
python controltower/escalation.py history
```

### Check Data Directories

```bash
# Check all directories exist
ls -la ~/.autonomous/paradise-city/controltower/
ls -la ~/.autonomous/paradise-city/controltower/decisions/
ls -la ~/.autonomous/paradise-city/controltower/directives/
ls -la ~/.autonomous/paradise-city/controltower/plans/
ls -la ~/.autonomous/paradise-city/controltower/escalations/
```

### Check Configuration

```bash
# Validate JSON configs
python -m json.tool controltower/config/buildings.json
python -m json.tool controltower/config/routing_rules.json
python -m json.tool controltower/config/escalation_policy.json
```

### Check Integration

```bash
# Test routing
python controltower/router.py "test work" --json

# Test escalation
python controltower/escalation.py test --trigger time_exceeded

# Check Postal routes
cat postal/routes.py | grep controltower
```

---

## Getting Help

### Documentation

1. **[PROTOCOL.md](PROTOCOL.md)** - Control Tower protocol
2. **[README.md](README.md)** - Quick start guide
3. **[ARCHITECTURE.md](ARCHITECTURE.md)** - Architecture details
4. **[API.md](API.md)** - API documentation
5. **[MIGRATION_GUIDE.md](MIGRATION_GUIDE.md)** - Migration help

### Logs

Check these log locations:

```bash
# Escalation log
cat ~/.autonomous/paradise-city/controltower/escalation.jsonl

# Postal logs
cat ~/.autonomous/postal/logs/postal.log

# Factory logs
cat ~/.autonomous/factory/logs/factory.log
```

### Debug Mode

Enable debug logging:

```python
import logging
logging.basicConfig(level=logging.DEBUG)

# Now run your code
```

---

## Common Error Messages

### `ValueError: Plan must have at least 3 iterations`

**Solution:** Add more iterations to your plan before executing.

### `KeyError: 'plan_id'`

**Solution:** Ensure execution plan has all required fields.

### `AssertionError: Station not found`

**Solution:** Check station name matches configuration in `buildings.json`.

### `RuntimeError: Cooldown period active`

**Solution:** Wait for cooldown period to expire or adjust cooldown in escalation rules.

### `ConnectionError: Postal service unavailable`

**Solution:** Check Postal service is running and routes are configured.

---

## Emergency Procedures

### Complete System Reset

If everything is broken:

```bash
# 1. Stop all processes
pkill -f "controltower"
pkill -f "factory"

# 2. Backup current state
cp -r ~/.autonomous/paradise-city/controltower \
      ~/.autonomous/paradise-city/controltower.broken

# 3. Restore from backup
rm -rf ~/.autonomous/paradise-city/controltower
cp -r ~/.autonomous/paradise-city/cityhall.backup \
      ~/.autonomous/paradise-city/controltower

# 4. Verify
python controltower/directives.py status
```

### Rollback to City Hall

If Control Tower is completely broken:

```bash
# See MIGRATION_GUIDE.md "Rollback Procedure" section
```

---

## Prevention

### Best Practices

1. **Always backup before changes**
2. **Test in development first**
3. **Validate configuration files**
4. **Monitor escalation logs**
5. **Keep documentation updated**

### Health Checks

Run regular health checks:

```bash
# Daily health check script
#!/bin/bash

echo "=== Control Tower Health Check ==="

echo "1. Checking directives..."
python controltower/directives.py status

echo "2. Checking projects..."
python controltower/projects.py list

echo "3. Checking escalations..."
python controltower/escalation.py history --limit 5

echo "4. Checking configuration..."
python -m json.tool controltower/config/buildings.json > /dev/null && echo "✓ buildings.json valid"
python -m json.tool controltower/config/routing_rules.json > /dev/null && echo "✓ routing_rules.json valid"

echo "=== Health Check Complete ==="
```

---

## Still Stuck?

If this guide doesn't solve your issue:

1. Check the full documentation (PROTOCOL.md, ARCHITECTURE.md)
2. Review recent escalation logs
3. Check Postal logs for routing issues
4. Enable debug logging
5. Create a minimal reproduction case
6. Check if issue exists in backup/previous version

---

**Last Updated:** 2026-01-23  
**Version:** 2.0  
**Status:** Complete
