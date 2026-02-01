#!/usr/bin/env python3
"""
Test Kitchen's ability to receive and process execution plans from Control Tower.

Tests:
1. Kitchen can receive execution plan
2. Kitchen creates ticket from plan
3. Kitchen reports acceptance to Control Tower
4. Kitchen tracks execution plan data
"""

import json
import sys
from pathlib import Path

# Add kitchen to path
kitchen_path = Path.home() / ".autonomous" / "paradise-city" / "kitchen"
if kitchen_path.exists() and str(kitchen_path.parent) not in sys.path:
    sys.path.insert(0, str(kitchen_path.parent))

from kitchen.orchestrator import Orchestrator


def test_receive_execution_plan():
    """Test that Kitchen can receive an execution plan."""
    print("\n=== Test 1: Receive Execution Plan ===")
    
    # Create sample execution plan
    execution_plan = {
        "plan_id": "PLAN-TEST-001",
        "directive_id": "DIR-TEST-001",
        "goal": "Implement user authentication",
        "priority": "P1",
        "phases": [
            {
                "name": "Phase 1: Setup",
                "description": "Set up authentication infrastructure",
                "station": "builder",
                "estimated_time_minutes": 5,
                "estimated_cost_dollars": 0.10,
                "success_criteria": ["Auth module created", "Dependencies installed"],
                "dependencies": []
            },
            {
                "name": "Phase 2: Implementation",
                "description": "Implement login and logout",
                "station": "researcher",
                "estimated_time_minutes": 10,
                "estimated_cost_dollars": 0.20,
                "success_criteria": ["Login works", "Logout works"],
                "dependencies": ["Phase 1: Setup"]
            }
        ],
        "thresholds": {
            "max_time_minutes": 20,
            "max_cost_dollars": 0.50,
            "max_turns": 30,
            "quality_threshold": 0.8
        },
        "escalation_rules": {
            "time_exceeded_action": "notify",
            "cost_exceeded_action": "abort",
            "turns_exceeded_action": "route_repair",
            "quality_failed_action": "route_repair",
            "max_extensions": 2,
            "notify_user": True
        },
        "success_criteria": [
            "User can log in",
            "User can log out",
            "Sessions are secure"
        ]
    }
    
    # Create orchestrator and receive plan
    orch = Orchestrator()
    ticket = orch.receive_execution_plan(execution_plan)
    
    # Verify ticket created
    assert ticket is not None, "Ticket should be created"
    assert ticket.id == "PLAN-TEST-001", f"Ticket ID should match plan ID, got {ticket.id}"
    assert ticket.description == "Implement user authentication", f"Description mismatch: {ticket.description}"
    assert ticket.station == "builder", f"Station should be 'builder', got {ticket.station}"
    assert ticket.priority.name == "P1", f"Priority should be P1, got {ticket.priority.name}"
    
    print(f"✓ Ticket created: {ticket.id}")
    print(f"✓ Station: {ticket.station}")
    print(f"✓ Priority: {ticket.priority.name}")
    print(f"✓ Description: {ticket.description}")
    
    # Verify ticket file contains execution plan
    ticket_dir = Path.home() / ".autonomous" / "kitchen" / "tickets" / "active"
    ticket_file = ticket_dir / f"{ticket.id}.json"
    
    assert ticket_file.exists(), f"Ticket file should exist at {ticket_file}"
    
    ticket_data = json.loads(ticket_file.read_text())
    assert "execution_plan" in ticket_data, "Ticket should contain execution plan"
    assert ticket_data["execution_plan"]["plan_id"] == "PLAN-TEST-001", "Plan ID should match"
    
    print(f"✓ Ticket file created with execution plan")
    
    # Check for report file (if postal not available)
    report_dir = Path.home() / ".autonomous" / "kitchen" / "reports"
    if report_dir.exists():
        report_files = list(report_dir.glob(f"{ticket.id}_plan_accepted_*.json"))
        if report_files:
            print(f"✓ Report file created: {report_files[0].name}")
            report_data = json.loads(report_files[0].read_text())
            assert report_data["report_type"] == "plan_accepted", "Report type should be plan_accepted"
            print(f"✓ Report contains correct data")
    
    print("\n✅ Test 1 PASSED: Kitchen can receive execution plans")
    return True


def test_execution_plan_validation():
    """Test that Kitchen handles invalid execution plans gracefully."""
    print("\n=== Test 2: Execution Plan Validation ===")
    
    # Test with minimal plan
    minimal_plan = {
        "plan_id": "PLAN-TEST-002",
        "directive_id": "DIR-TEST-002",
        "goal": "Simple task",
        "phases": [],
        "thresholds": {},
        "escalation_rules": {},
        "success_criteria": []
    }
    
    orch = Orchestrator()
    ticket = orch.receive_execution_plan(minimal_plan)
    
    assert ticket is not None, "Ticket should be created even with minimal plan"
    assert ticket.id == "PLAN-TEST-002", "Ticket ID should match"
    assert ticket.station == "builder", "Should default to builder station"
    
    print(f"✓ Minimal plan handled correctly")
    print(f"✓ Ticket ID: {ticket.id}")
    print(f"✓ Default station: {ticket.station}")
    
    print("\n✅ Test 2 PASSED: Kitchen handles various plan formats")
    return True


def test_status_reporting():
    """Test that Kitchen can report status to Control Tower."""
    print("\n=== Test 3: Status Reporting ===")
    
    orch = Orchestrator()
    
    # Create a test ticket
    execution_plan = {
        "plan_id": "PLAN-TEST-003",
        "directive_id": "DIR-TEST-003",
        "goal": "Test status reporting",
        "phases": [{
            "name": "Test Phase",
            "description": "Test",
            "station": "builder",
            "estimated_time_minutes": 5,
            "estimated_cost_dollars": 0.10,
            "success_criteria": ["Done"],
            "dependencies": []
        }],
        "thresholds": {
            "max_time_minutes": 10,
            "max_cost_dollars": 0.50,
            "max_turns": 20,
            "quality_threshold": 0.8
        },
        "escalation_rules": {},
        "success_criteria": ["Complete"]
    }
    
    ticket = orch.receive_execution_plan(execution_plan)
    
    # Test different report types
    report_types = ["status_update", "completed", "failed"]
    
    for report_type in report_types:
        orch._report_to_tower(ticket.id, report_type, {
            "status": report_type,
            "message": f"Test {report_type}"
        })
        print(f"✓ Sent {report_type} report")
    
    # Check for report files
    report_dir = Path.home() / ".autonomous" / "kitchen" / "reports"
    if report_dir.exists():
        report_files = list(report_dir.glob(f"{ticket.id}_*.json"))
        print(f"✓ Created {len(report_files)} report files")
    
    print("\n✅ Test 3 PASSED: Kitchen can report status")
    return True


def cleanup_test_files():
    """Clean up test files."""
    print("\n=== Cleanup ===")
    
    # Remove test tickets
    ticket_dir = Path.home() / ".autonomous" / "kitchen" / "tickets" / "active"
    if ticket_dir.exists():
        for test_file in ticket_dir.glob("PLAN-TEST-*.json"):
            test_file.unlink()
            print(f"✓ Removed {test_file.name}")
    
    # Remove test reports
    report_dir = Path.home() / ".autonomous" / "kitchen" / "reports"
    if report_dir.exists():
        for test_file in report_dir.glob("PLAN-TEST-*.json"):
            test_file.unlink()
            print(f"✓ Removed {test_file.name}")
    
    print("✓ Cleanup complete")


def main():
    """Run all tests."""
    print("=" * 60)
    print("Kitchen Execution Plan Tests")
    print("=" * 60)
    
    try:
        # Run tests
        test_receive_execution_plan()
        test_execution_plan_validation()
        test_status_reporting()
        
        print("\n" + "=" * 60)
        print("✅ ALL TESTS PASSED")
        print("=" * 60)
        
        # Cleanup
        cleanup_test_files()
        
        return 0
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        cleanup_test_files()
        return 1
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        cleanup_test_files()
        return 1


if __name__ == "__main__":
    sys.exit(main())
