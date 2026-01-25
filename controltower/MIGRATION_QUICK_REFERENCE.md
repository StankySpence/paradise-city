# Migration Quick Reference

**Purpose:** Fast lookup guide for common migration scenarios  
**Created:** January 23, 2026  
**For:** Developers performing migrations in Paradise City

---

## 🚀 Quick Start

### Before You Begin

```bash
# 1. Create backup
cp -r building_name/ .backup-building_name/

# 2. Create git branch
git checkout -b migration/building-rename

# 3. Document current state
python scripts/document_baseline.py
```

---

## 📋 Common Scenarios

### Scenario 1: Rename a Building

**Time:** 1-2 days  
**Risk:** Low-Medium

```bash
# Run migration script
python scripts/migrate_building.py \
  --old cityhall \
  --new controltower

# Verify
python -m pytest
grep -r "cityhall" . --exclude-dir=.backup*
```

**Checklist:**
- [ ] Backup created
- [ ] Directory renamed
- [ ] Imports updated
- [ ] Paths updated
- [ ] Postal routes updated
- [ ] Tests passing
- [ ] Docs updated

---

### Scenario 2: Move Module Between Buildings

**Time:** 2-3 days  
**Risk:** Medium

```python
# 1. Copy module
cp factory/planning_loop.py controltower/planner.py

# 2. Update module
# - Rename classes
# - Update imports
# - Update paths
# - Add integration methods

# 3. Update source building
# - Remove old module
# - Update imports
# - Add integration layer

# 4. Test
python -m pytest controltower/tests/test_planner.py
python -m pytest factory/tests/
```

**Checklist:**
- [ ] Module copied
- [ ] Classes renamed
- [ ] Imports updated
- [ ] Integration layer added
- [ ] Tests created
- [ ] Old module removed
- [ ] Both buildings tested

---

### Scenario 3: Create Integration Layer

**Time:** 1-2 days  
**Risk:** Medium

```python
# 1. Define data structures
@dataclass
class ExecutionPlan:
    plan_id: str
    goal: str
    phases: list[dict]
    
    def to_dict(self) -> dict:
        return asdict(self)

# 2. Create sender
def send_to_factory(plan: ExecutionPlan):
    postal.send(
        source="controltower",
        destination="factory",
        payload={"type": "execution_plan", "plan": plan.to_dict()}
    )

# 3. Create receiver
def receive_from_controltower(payload: dict):
    plan = ExecutionPlan(**payload["plan"])
    return create_ticket_from_plan(plan)

# 4. Update Postal routes
ROUTES["controltower"]["sends_to"].append("factory")
ROUTES["factory"]["accepts"].append("execution_plan")
```

**Checklist:**
- [ ] Data structures defined
- [ ] Sender implemented
- [ ] Receiver implemented
- [ ] Postal routes updated
- [ ] Integration tested
- [ ] Error handling added

---

### Scenario 4: Update All Imports

**Time:** 1 hour  
**Risk:** Low

```python
# Automated approach
import re
from pathlib import Path

def update_imports(old_name: str, new_name: str):
    for py_file in Path(".").rglob("*.py"):
        content = py_file.read_text()
        
        # Update imports
        content = re.sub(
            f"from {old_name}",
            f"from {new_name}",
            content
        )
        content = re.sub(
            f"import {old_name}",
            f"import {new_name}",
            content
        )
        
        py_file.write_text(content)

update_imports("cityhall", "controltower")
```

**Verification:**
```bash
# Check for missed imports
grep -r "from cityhall" . --exclude-dir=.backup*
grep -r "import cityhall" . --exclude-dir=.backup*
```

---

### Scenario 5: Migrate Data Directories

**Time:** 30 minutes  
**Risk:** High (data loss possible)

```bash
# 1. Backup data
cp -r ~/.autonomous/paradise-city/cityhall/ \
      ~/.autonomous/paradise-city/cityhall.backup/

# 2. Migrate
mv ~/.autonomous/paradise-city/cityhall/ \
   ~/.autonomous/paradise-city/controltower/

# 3. Verify
ls -la ~/.autonomous/paradise-city/controltower/
sqlite3 ~/.autonomous/paradise-city/controltower/decisions.db ".tables"
```

**Checklist:**
- [ ] Backup created
- [ ] Data moved
- [ ] Permissions correct
- [ ] Databases accessible
- [ ] No data loss

---

### Scenario 6: Update Postal Routes

**Time:** 30 minutes  
**Risk:** Low

```python
# postal/routes.py

# Before
ROUTES = {
    "cityhall": {
        "accepts": ["directive"],
        "sends_to": ["factory"]
    }
}

# After
ROUTES = {
    "controltower": {  # Renamed
        "accepts": ["directive", "status_update"],  # Added
        "sends_to": ["factory", "testtrack"]  # Added
    }
}
```

**Test:**
```python
def test_postal_routing():
    postal.send(
        source="controltower",
        destination="factory",
        payload={"test": "data"}
    )
    # Verify delivery
```

---

### Scenario 7: Rollback Migration

**Time:** 15-30 minutes  
**Risk:** Low

```bash
# Full rollback
./scripts/rollback_migration.sh

# Or manual
rm -rf controltower/
mv .backup-cityhall/ cityhall/
mv ~/.autonomous/paradise-city/controltower.backup/ \
   ~/.autonomous/paradise-city/cityhall/
git reset --hard HEAD~1
```

**Verify:**
```bash
python -m pytest
python integration_test.py
```

---

## 🔧 Common Commands

### Testing

```bash
# Run all tests
python -m pytest

# Run specific test file
python -m pytest controltower/tests/test_planner.py

# Run with coverage
python -m pytest --cov=controltower --cov-report=html

# Run integration tests
python -m pytest controltower/tests/test_integration.py -v
```

### Search & Replace

```bash
# Find old references
grep -r "cityhall" . --exclude-dir=.backup*
grep -r "City Hall" . --exclude-dir=.backup*

# Replace in files
find . -name "*.py" -exec sed -i 's/cityhall/controltower/g' {} +
find . -name "*.md" -exec sed -i 's/City Hall/Control Tower/g' {} +
```

### Verification

```bash
# Check imports
python -c "import controltower; print('OK')"

# Check no old imports
! grep -r "from cityhall" . --exclude-dir=.backup*

# Check tests
python -m pytest --collect-only

# Check coverage
python -m pytest --cov=controltower --cov-report=term-missing
```

---

## ⚠️ Common Pitfalls

### Pitfall 1: Forgetting Test Files

```bash
# ❌ Wrong: Only update source files
find . -path "*/tests" -prune -o -name "*.py" -exec sed -i 's/old/new/g' {} +

# ✅ Correct: Update all Python files
find . -name "*.py" -exec sed -i 's/old/new/g' {} +
```

### Pitfall 2: Missing Data Directories

```bash
# ❌ Wrong: Only migrate code
mv cityhall/ controltower/

# ✅ Correct: Migrate code AND data
mv cityhall/ controltower/
mv ~/.autonomous/paradise-city/cityhall/ \
   ~/.autonomous/paradise-city/controltower/
```

### Pitfall 3: Not Testing Integration

```python
# ❌ Wrong: Only unit tests
pytest controltower/tests/test_planner.py

# ✅ Correct: Unit + Integration
pytest controltower/tests/test_planner.py
pytest controltower/tests/test_integration.py
pytest integration_test.py
```

### Pitfall 4: Incomplete Documentation

```bash
# ❌ Wrong: Update code only
sed -i 's/cityhall/controltower/g' *.py

# ✅ Correct: Update code AND docs
sed -i 's/cityhall/controltower/g' *.py
sed -i 's/City Hall/Control Tower/g' *.md
sed -i 's/cityhall/controltower/g' docs/*.md
```

---

## 📊 Success Metrics

### Must Have (100%)
- ✅ All tests passing
- ✅ No broken imports
- ✅ No data loss
- ✅ Rollback tested

### Should Have (>80%)
- ✅ Code coverage >80%
- ✅ Documentation complete
- ✅ Performance maintained

### Nice to Have
- ✅ Performance improved
- ✅ Code simplified
- ✅ Better architecture

---

## 🆘 Emergency Procedures

### If Migration Fails

1. **STOP immediately**
2. **Don't make more changes**
3. **Run rollback script**
4. **Verify system works**
5. **Analyze what went wrong**
6. **Fix and retry**

### If Tests Fail

1. **Check error messages**
2. **Verify imports updated**
3. **Check paths updated**
4. **Verify data accessible**
5. **Run specific test with -v**
6. **Fix and retest**

### If Data Lost

1. **STOP immediately**
2. **Restore from backup**
3. **Verify data integrity**
4. **Document what happened**
5. **Improve backup strategy**
6. **Retry with better backups**

---

## 📞 Getting Help

### Self-Service
1. Check [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
2. Review [MIGRATION_KNOWLEDGE_BASE.md](MIGRATION_KNOWLEDGE_BASE.md)
3. Search for similar issues

### Team Support
1. Ask in team chat
2. Schedule pair programming
3. Request code review

### Escalation
1. Document issue clearly
2. Include reproduction steps
3. Attach logs and errors
4. Request architecture review

---

## 🎯 Quick Decision Tree

```
Need to migrate?
│
├─ Rename only?
│  └─ Use Scenario 1 (1-2 days)
│
├─ Move functionality?
│  └─ Use Scenario 2 (2-3 days)
│
├─ Connect buildings?
│  └─ Use Scenario 3 (1-2 days)
│
├─ Update imports only?
│  └─ Use Scenario 4 (1 hour)
│
├─ Migrate data?
│  └─ Use Scenario 5 (30 min)
│
└─ Update routes?
   └─ Use Scenario 6 (30 min)
```

---

## 📚 Related Documents

- [MIGRATION_KNOWLEDGE_BASE.md](MIGRATION_KNOWLEDGE_BASE.md) - Complete guide
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) - Problem solving
- [ARCHITECTURE.md](ARCHITECTURE.md) - System design
- [API.md](API.md) - API reference

---

**Last Updated:** January 23, 2026  
**Version:** 1.0.0  
**Maintainer:** Paradise City Architecture Team

