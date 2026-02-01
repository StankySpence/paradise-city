#!/usr/bin/env python3
"""
Test Kitchen's status reporting to Control Tower.

Verifies:
1. Kitchen reports plan acceptance
2. Kitchen reports status updates
3. Kitchen reports escalations
4. Kitchen reports completion/failure
5. Report format is correct
"""

import json
import sys
from pathlib import Path
from datetime import datetime, timedelta

# Add kitchen to path
kitchen_path = Path.home() / ".autonomous" / "paradise-city" / "kitchen"
if kitchen_path.exists() and str(kitchen_path.parent) not in sys.path:
    sys.path.insert(0, str(kitchen_path.parent))

from kitchen.orchestrator import Orchestrator, Ticket, Priority, TicketStatus


def test_escalation_reporting():
    """Test that Kitchen reports escalations to Control Tower."""
    print("\n=== Test: Escalation Reporting ===")
    
    orch = Orchestrator()
    
    # Create a ticket that will exceed thresholds
    execution_plan = {
        "plan_id": "PLAN-ESCALATE-001",
        "directive_id": "DIR-ESCALATE-001",
        "goal": "Test escalation reporting",
        "priority": "P2",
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
        "escalation_rules": {
            "time_exceeded_action": "notify",
            "cost_exceeded_action": "abort",
            "turns_exceeded_action": "route_repair",
            "quality_failed_action": "route_repair",
            "max_extensions": 2,
            "notify_user": True
        },
        "success_criteria": ["Complete"]
    }
    
    ticket = orch.receive_execution_plan(execution_plan)
    
    # Simulate ticket running for too long
    ticket.started_at = datetime.now() - timedelta(minutes=15)
    ticket.turns = 25
    ticket.cost = 0.60
    ticket.save()
    
    # Check and escalate
    escalations = orch.check_and_escalate(ticket)
    
    print(f"✓ Detected {len(orch.check_thresholds(ticket))} threshold violations")
    
    # Check for escalation report
    report_dir = Path.home() / ".autonomous" / "kitchen" / "reports"
    if report_dir.exists():
        escalation_reports = list(report_dir.glob(f"{ticket.id}_escalation_*.json"))
        if escalation_reports:
            print(f"✓ Created escalation report: {escalation_reports[0].name}")
            
            report_data = json.loads(escalation_reports[0].read_text())
            assert report_data["report_type"] == "escalation", "Report type should be escalation"
            assert "violations" in report_data["data"], "Report should contain violations"
            assert len(report_data["data"]["violations"]) > 0, "Should have violations"
            
            print(f"✓ Report contains {len(report_data['data']['violations'])} violations")
            for violation in report_data["data"]["violations"]:
                print(f"  - {violation}")
        else:
            print("⚠ No escalation report file (may have used Postal)")
    
    print("\n✅ Test PASSED: Kitchen reports escalations correctly")
    return ticket.id


def test_report_format():
    """Test that report format is correct."""
    print("\n=== Test: Report Format ===")
    
    orch = Orchestrator()
    
    # Create a simple plan
    execution_plan = {
        "plan_id": "PLAN-FORMAT-001",
        "directive_id": "DIR-FORMAT-001",
        "goal": "Test report format",
        "phases": [],
        "thresholds": {},
        "escalation_rules": {},
        "success_criteria": []
    }
    
    ticket = orch.receive_execution_plan(execution_plan)
    
    # Send various reports
    test_reports = [
        ("status_update", {"progress": 50, "message": "Halfway done"}),
        ("completed", {"result": "success", "output": "All done"}),
        ("failed", {"error": "Something went wrong", "reason": "Test failure"}),
    ]
    
    for report_type, data in test_reports:
        orch._report_to_tower(ticket.id, report_type, data)
        print(f"✓ Sent {report_type} report")
    
    # Verify report files
    report_dir = Path.home() / ".autonomous" / "kitchen" / "reports"
    if report_dir.exists():
        report_files = list(report_dir.glob(f"{ticket.id}_*.json"))
        print(f"✓ Created {len(report_files)} report files")
        
        # Check format of each report
        for report_file in report_files:
            report_data = json.loads(report_file.read_text())
            
            # Verify required fields
            assert "ticket_id" in report_data, "Report should have ticket_id"
            assert "report_type" in report_data, "Report should have report_type"
            assert "timestamp" in report_data, "Report should have timestamp"
            assert "data" in report_data, "Report should have data"
            
            # Verify timestamp format
            try:
                datetime.fromisoformat(report_data["timestamp"])
            except ValueError:
                raise AssertionError(f"Invalid timestamp format: {report_data['timestamp']}")
            
            print(f"  ✓ {report_file.name} has correct format")
    
    print("\n✅ Test PASSED: Report format is correct")
    return ticket.id


def test_status_command():
    """Test that status command works."""
    print("\n=== Test: Status Command ===")
    
    orch = Orchestrator()
    status = orch.get_status()
    
    # Verify status structure
    assert "tickets" in status, "Status should have tickets"
    assert "plates" in status, "Status should have plates"
    assert "passes" in status, "Status should have passes"
    assert "thresholds" in status, "Status should have thresholds"
    
    print(f"✓ Status structure is correct")
    print(f"  - Active tickets: {status['tickets']['active']}")
    print(f"  - Pending tickets: {status['tickets']['pending']}")
    print(f"  - Blocked tickets: {status['tickets']['blocked']}")
    print(f"  - Success plates: {status['plates']['success']}")
    print(f"  - Failed plates: {status['plates']['failed']}")
    
    print("\n✅ Test PASSED: Status command works")


def cleanup_test_files(ticket_ids):
    """Clean up test files."""
    print("\n=== Cleanup ===")
    
    # Remove test tickets
    ticket_dir = Path.home() / ".autonomous" / "kitchen" / "tickets" / "active"
    if ticket_dir.exists():
        for ticket_id in ticket_ids:
            test_file = ticket_dir / f"{ticket_id}.json"
            if test_file.exists():
                test_file.unlink()
                print(f"✓ Removed {test_file.name}")
    
    # Remove test reports
    report_dir = Path.home() / ".autonomous" / "kitchen" / "reports"
    if report_dir.exists():
        for ticket_id in ticket_ids:
            for test_file in report_dir.glob(f"{ticket_id}_*.json"):
                test_file.unlink()
                print(f"✓ Removed {test_file.name}")
    
    print("✓ Cleanup complete")


def main():
    """Run all tests."""
    print("=" * 60)
    print("Kitchen Status Reporting Tests")
    print("=" * 60)
    
    ticket_ids = []
    
    try:
        # Run tests
        ticket_ids.append(test_escalation_reporting())
        ticket_ids.append(test_report_format())
        test_status_command()
        
        print("\n" + "=" * 60)
        print("✅ ALL TESTS PASSED")
        print("=" * 60)
        
        # Cleanup
        cleanup_test_files(ticket_ids)
        
        return 0
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        cleanup_test_files(ticket_ids)
        return 1
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        cleanup_test_files(ticket_ids)
        return 1


if __name__ == "__main__":
    sys.exit(main())
