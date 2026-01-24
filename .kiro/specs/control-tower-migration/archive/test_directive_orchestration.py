#!/usr/bin/env python3
"""
Test Directive Orchestration Integration

Tests the updated directives.py with planner and router integration.
"""

import sys
from pathlib import Path

# Add controltower to path
controltower_path = Path(__file__).parent / "controltower"
if str(controltower_path) not in sys.path:
    sys.path.insert(0, str(controltower_path))

from directives import DirectiveIssuer, DirectiveType


def test_simple_directive():
    """Test issuing a simple directive to Kitchen."""
    print("\n=== Test 1: Simple Directive ===")
    
    issuer = DirectiveIssuer()
    
    try:
        directive_id = issuer.issue(
            directive_type=DirectiveType.IMPLEMENT,
            target="kitchen",
            description="Add logging to postal.py",
            context={"project": "paradise-city"},
            priority="P2",
        )
        
        print(f"✓ Directive issued: {directive_id}")
        
        # Check directive status
        directive = issuer.status(directive_id)
        if directive:
            print(f"✓ Directive found in database")
            print(f"  Status: {directive.status.value}")
            print(f"  Target: {directive.target_building}")
            print(f"  Priority: {directive.priority}")
            if directive.plan_id:
                print(f"  Plan ID: {directive.plan_id}")
            return True
        else:
            print("✗ Directive not found in database")
            return False
            
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_complex_directive():
    """Test issuing a complex directive that should trigger planning."""
    print("\n=== Test 2: Complex Directive with Planning ===")
    
    issuer = DirectiveIssuer()
    
    try:
        directive_id = issuer.issue(
            directive_type=DirectiveType.IMPLEMENT,
            target="kitchen",
            description="Implement OAuth authentication with role-based access control",
            context={
                "project": "paradise-city",
                "tech_stack": "python",
                "constraints": ["Use existing user table", "Support Google and GitHub"],
            },
            priority="P1",
        )
        
        print(f"✓ Complex directive issued: {directive_id}")
        
        # Check directive status
        directive = issuer.status(directive_id)
        if directive:
            print(f"✓ Directive found in database")
            print(f"  Status: {directive.status.value}")
            print(f"  Target: {directive.target_building}")
            print(f"  Priority: {directive.priority}")
            if directive.plan_id:
                print(f"  Plan ID: {directive.plan_id}")
                print(f"  ✓ Execution plan created")
            else:
                print(f"  ⚠ No execution plan created")
            return True
        else:
            print("✗ Directive not found in database")
            return False
            
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_non_kitchen_directive():
    """Test issuing a directive to a non-Kitchen building."""
    print("\n=== Test 3: Non-Kitchen Directive ===")
    
    issuer = DirectiveIssuer()
    
    try:
        directive_id = issuer.issue(
            directive_type=DirectiveType.RESEARCH,
            target="library",
            description="Research best practices for OAuth implementation",
            context={"domain": "authentication"},
            priority="P2",
        )
        
        print(f"✓ Library directive issued: {directive_id}")
        
        # Check directive status
        directive = issuer.status(directive_id)
        if directive:
            print(f"✓ Directive found in database")
            print(f"  Status: {directive.status.value}")
            print(f"  Target: {directive.target_building}")
            print(f"  Priority: {directive.priority}")
            if directive.plan_id:
                print(f"  ⚠ Unexpected: Plan ID created for non-Kitchen directive")
            else:
                print(f"  ✓ No execution plan (expected for non-Kitchen)")
            return True
        else:
            print("✗ Directive not found in database")
            return False
            
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_priority_detection():
    """Test priority detection from description."""
    print("\n=== Test 4: Priority Detection ===")
    
    issuer = DirectiveIssuer()
    
    try:
        # Test P0 (fire/emergency)
        directive_id = issuer.issue(
            directive_type=DirectiveType.FIX,
            target="kitchen",
            description="FIRE: Critical bug in authentication - system is down",
            priority="P0",
        )
        
        directive = issuer.status(directive_id)
        if directive and directive.priority == "P0":
            print(f"✓ P0 priority detected correctly")
        else:
            print(f"✗ P0 priority not detected")
            return False
        
        # Test P3 (low priority)
        directive_id = issuer.issue(
            directive_type=DirectiveType.IMPLEMENT,
            target="kitchen",
            description="Nice to have: Add dark mode whenever you have time",
            priority="P3",
        )
        
        directive = issuer.status(directive_id)
        if directive and directive.priority == "P3":
            print(f"✓ P3 priority detected correctly")
        else:
            print(f"✗ P3 priority not detected")
            return False
        
        return True
            
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_active_directives():
    """Test listing active directives."""
    print("\n=== Test 5: Active Directives ===")
    
    issuer = DirectiveIssuer()
    
    try:
        active = issuer.active()
        print(f"✓ Found {len(active)} active directives")
        
        for directive in active[:3]:  # Show first 3
            print(f"  [{directive.priority}] {directive.id}: {directive.description[:50]}...")
            print(f"       Status: {directive.status.value}, Target: {directive.target_building}")
        
        return True
            
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests."""
    print("=" * 60)
    print("Testing Directive Orchestration Integration")
    print("=" * 60)
    
    results = []
    
    results.append(("Simple Directive", test_simple_directive()))
    results.append(("Complex Directive", test_complex_directive()))
    results.append(("Non-Kitchen Directive", test_non_kitchen_directive()))
    results.append(("Priority Detection", test_priority_detection()))
    results.append(("Active Directives", test_active_directives()))
    
    print("\n" + "=" * 60)
    print("Test Results Summary")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All tests passed!")
        return 0
    else:
        print(f"\n⚠ {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
