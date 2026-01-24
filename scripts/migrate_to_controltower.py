#!/usr/bin/env python3
"""
Migrate City Hall → Control Tower

This script:
1. Renames cityhall/ → controltower/ (if not already done)
2. Updates all imports in Python files
3. Migrates data directories
4. Updates documentation
5. Updates postal routes

Run from project root:
    python scripts/migrate_to_controltower.py
"""

import os
import re
import shutil
from pathlib import Path


def backup_data():
    """Backup data directories before migration."""
    print("📦 Creating backup...")
    old_dir = Path.home() / ".autonomous" / "paradise-city" / "cityhall"
    if old_dir.exists():
        backup_dir = Path.home() / ".autonomous" / "paradise-city" / "cityhall.backup"
        if backup_dir.exists():
            shutil.rmtree(backup_dir)
        shutil.copytree(old_dir, backup_dir)
        print(f"   ✅ Backed up to {backup_dir}")
    else:
        print("   ℹ️  No data directory to backup")


def rename_directory():
    """Rename cityhall/ → controltower/."""
    print("\n📁 Renaming directory...")
    cityhall = Path("cityhall")
    controltower = Path("controltower")
    
    if cityhall.exists() and not controltower.exists():
        # Simple rename
        cityhall.rename(controltower)
        print("   ✅ Renamed cityhall/ → controltower/")
    elif cityhall.exists() and controltower.exists():
        # Both exist - merge
        print("   ⚠️  Both cityhall/ and controltower/ exist")
        print("   Merging cityhall/ into controltower/...")
        for item in cityhall.rglob("*"):
            if item.is_file():
                rel_path = item.relative_to(cityhall)
                dest = controltower / rel_path
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, dest)
        shutil.rmtree(cityhall)
        print("   ✅ Merged and removed cityhall/")
    elif controltower.exists():
        print("   ℹ️  Already renamed (controltower/ exists)")
    else:
        print("   ❌ Neither cityhall/ nor controltower/ found!")
        return False
    
    return True


def update_imports():
    """Update all Python imports."""
    print("\n🔄 Updating imports in Python files...")
    count = 0
    
    patterns = [
        (r'\bfrom cityhall\b', 'from controltower'),
        (r'\bimport cityhall\b', 'import controltower'),
        (r'\bcityhall\.', 'controltower.'),
        (r'"cityhall"', '"controltower"'),
        (r"'cityhall'", "'controltower'"),
    ]
    
    for py_file in Path(".").rglob("*.py"):
        # Skip this script and backups
        if "migrate_to_controltower" in str(py_file) or ".backup" in str(py_file):
            continue
        
        try:
            content = py_file.read_text()
            updated = content
            
            for pattern, replacement in patterns:
                updated = re.sub(pattern, replacement, updated)
            
            if updated != content:
                py_file.write_text(updated)
                count += 1
                print(f"   ✅ {py_file}")
        except Exception as e:
            print(f"   ⚠️  Error updating {py_file}: {e}")
    
    print(f"   Updated {count} files")


def update_paths_in_code():
    """Update hardcoded paths in Python files."""
    print("\n🛤️  Updating hardcoded paths...")
    count = 0
    
    patterns = [
        (r'paradise-city/cityhall', 'paradise-city/controltower'),
        (r'\.autonomous/cityhall', '.autonomous/controltower'),
    ]
    
    for py_file in Path(".").rglob("*.py"):
        if "migrate_to_controltower" in str(py_file) or ".backup" in str(py_file):
            continue
        
        try:
            content = py_file.read_text()
            updated = content
            
            for pattern, replacement in patterns:
                updated = re.sub(pattern, replacement, updated)
            
            if updated != content:
                py_file.write_text(updated)
                count += 1
                print(f"   ✅ {py_file}")
        except Exception as e:
            print(f"   ⚠️  Error updating {py_file}: {e}")
    
    print(f"   Updated {count} files")


def migrate_data_directories():
    """Migrate data directories."""
    print("\n💾 Migrating data directories...")
    old_dir = Path.home() / ".autonomous" / "paradise-city" / "cityhall"
    new_dir = Path.home() / ".autonomous" / "paradise-city" / "controltower"
    
    if old_dir.exists() and not new_dir.exists():
        old_dir.rename(new_dir)
        print(f"   ✅ Moved {old_dir} → {new_dir}")
    elif old_dir.exists() and new_dir.exists():
        print("   ⚠️  Both directories exist, merging...")
        for item in old_dir.rglob("*"):
            if item.is_file():
                rel_path = item.relative_to(old_dir)
                dest = new_dir / rel_path
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, dest)
        shutil.rmtree(old_dir)
        print("   ✅ Merged and removed old directory")
    elif new_dir.exists():
        print("   ℹ️  Already migrated")
    else:
        print("   ℹ️  No data directories to migrate")


def update_documentation():
    """Update documentation files."""
    print("\n📝 Updating documentation...")
    
    doc_files = [
        "CLAUDE.md",
        "README.md",
        "ARCHITECTURE_ANALYSIS.md",
        "CONTROL_TOWER_REFACTOR_PLAN.md",
    ]
    
    patterns = [
        (r'\bCity Hall\b', 'Control Tower'),
        (r'\bcityhall/', 'controltower/'),
        (r'\bcityhall\b', 'controltower'),
    ]
    
    for doc_file in doc_files:
        path = Path(doc_file)
        if not path.exists():
            continue
        
        try:
            content = path.read_text()
            updated = content
            
            for pattern, replacement in patterns:
                updated = re.sub(pattern, replacement, updated)
            
            if updated != content:
                path.write_text(updated)
                print(f"   ✅ {doc_file}")
        except Exception as e:
            print(f"   ⚠️  Error updating {doc_file}: {e}")


def update_postal_routes():
    """Update postal routes configuration."""
    print("\n📮 Updating postal routes...")
    
    routes_file = Path("postal/routes.py")
    if not routes_file.exists():
        print("   ⚠️  postal/routes.py not found")
        return
    
    try:
        content = routes_file.read_text()
        
        # Replace cityhall with controltower in routes
        updated = re.sub(r'"cityhall"', '"controltower"', content)
        updated = re.sub(r"'cityhall'", "'controltower'", updated)
        
        if updated != content:
            routes_file.write_text(updated)
            print("   ✅ Updated postal/routes.py")
        else:
            print("   ℹ️  No changes needed")
    except Exception as e:
        print(f"   ⚠️  Error updating routes: {e}")


def verify_migration():
    """Verify migration was successful."""
    print("\n✅ Verifying migration...")
    
    issues = []
    
    # Check directory exists
    if not Path("controltower").exists():
        issues.append("controltower/ directory not found")
    
    # Check for remaining cityhall references
    cityhall_refs = []
    for py_file in Path(".").rglob("*.py"):
        if "migrate_to_controltower" in str(py_file) or ".backup" in str(py_file):
            continue
        try:
            content = py_file.read_text()
            if "cityhall" in content.lower() and "controltower" not in str(py_file):
                # Check if it's in a comment or string
                for line_num, line in enumerate(content.split('\n'), 1):
                    if 'cityhall' in line.lower() and not line.strip().startswith('#'):
                        cityhall_refs.append(f"{py_file}:{line_num}")
        except:
            pass
    
    if cityhall_refs:
        issues.append(f"Found {len(cityhall_refs)} potential cityhall references")
        for ref in cityhall_refs[:5]:  # Show first 5
            print(f"   ⚠️  {ref}")
        if len(cityhall_refs) > 5:
            print(f"   ... and {len(cityhall_refs) - 5} more")
    
    if issues:
        print("\n⚠️  Issues found:")
        for issue in issues:
            print(f"   - {issue}")
        print("\n   Please review and fix manually")
    else:
        print("   ✅ All checks passed!")


def main():
    """Run migration."""
    print("=" * 60)
    print("City Hall → Control Tower Migration")
    print("=" * 60)
    
    # Confirm
    print("\nThis will:")
    print("  1. Rename cityhall/ → controltower/")
    print("  2. Update all imports and references")
    print("  3. Migrate data directories")
    print("  4. Update documentation")
    print("\nA backup will be created before migration.")
    
    response = input("\nProceed? [y/N]: ").strip().lower()
    if response != 'y':
        print("❌ Migration cancelled")
        return
    
    # Run migration steps
    backup_data()
    
    if not rename_directory():
        print("\n❌ Migration failed at directory rename")
        return
    
    update_imports()
    update_paths_in_code()
    migrate_data_directories()
    update_documentation()
    update_postal_routes()
    verify_migration()
    
    print("\n" + "=" * 60)
    print("✅ Migration complete!")
    print("=" * 60)
    print("\nNext steps:")
    print("  1. Review changes: git diff")
    print("  2. Run tests: python integration_test.py")
    print("  3. Commit changes: git add . && git commit -m 'Rename City Hall → Control Tower'")
    print("\nIf issues arise, restore from backup:")
    print("  ~/.autonomous/paradise-city/cityhall.backup")


if __name__ == "__main__":
    main()
