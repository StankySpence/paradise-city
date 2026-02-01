#!/usr/bin/env python3
"""
Test script for postal routing with Control Tower migration.

Tests:
1. Kitchen can send to Control Tower
2. Control Tower can send to Kitchen
3. Execution plan messages are properly formatted
4. Status update messages are properly formatted
"""

import sys
import json
from pathlib import Path

# Add postal to path
sys.path.insert(0, str(Path(__file__).parent / "postal"))
from postal import PostalService
from routes import is_valid_route, get_destinations


def test_route_validation():
    """Test that routes are properly configured."""
    print("=" * 60)
    print("TEST 1: Route Validation")
    print("=" * 60)
    
    # Test kitchen -> controltower
    assert is_valid_route("kitchen", "controltower"), "Kitchen should be able to send to Control Tower"
    print("✓ Kitchen can send to Control Tower")
    
    # Test controltower -> kitchen
    assert is_valid_route("controltower", "kitchen"), "Control Tower should be able to send to Kitchen"
    print("✓ Control Tower can send to Kitchen")
    
    # Verify kitchen destinations include controltower
    kitchen_dests = get_destinations("kitchen")
    assert "controltower" in kitchen_dests, "Control Tower should be in Kitchen's destinations"
    print(f"✓ Kitchen destinations: {kitchen_dests}")
    
    # Verify controltower destinations include kitchen
    ct_dests = get_destinations("controltower")
    assert "kitchen" in ct_dests, "Kitchen should be in Control Tower's destinations"
    print(f"✓ Control Tower destinations: {ct_dests}")
    
    print("\n✅ All route validation tests passed!\n")


def test_execution_plan_message():
    """Test sending an execution plan from Control Tower to Kitchen."""
    print("=" * 60)
    print("TEST 2: Execution Plan Message")
    print("=" * 60)
    
    postal = PostalService()
    
    # Create execution plan payload
    payload = {
        "type": "execution_plan",
        "plan": {
            "plan_id": "PLAN-TEST-001",
            "directive_id": "DIR-TEST-001",
            "goal": "Test execution plan delivery",
            "priority": "P2",
            "phases": [
                {
                    "name": "Phase 1",
                    "description": "Test phase",
                    "station": "builder"
                }
            ],
            "thresholds": {
                "time_max_minutes": 10,
                "cost_max_dollars": 0.50
            }
        }
    }
    
    # Send from Control Tower to Kitchen
    handoff_id = postal.send(
        source="controltower",
        destination="kitchen",
        work_item_id="PLAN-TEST-001",
        payload=payload,
        context={
            "source": "controltower",
            "reason": "execution_plan_issued"
        },
        priority="normal"
    )
    
    print(f"✓ Created handoff: {handoff_id}")
    
    # Track the handoff
    handoff = postal.track(handoff_id)
    assert handoff is not None, "Handoff should exist"
    assert handoff.source_building == "controltower", "Source should be controltower"
    assert handoff.destination_building == "kitchen", "Destination should be kitchen"
    assert handoff.payload["type"] == "execution_plan", "Payload type should be execution_plan"
    print(f"✓ Handoff tracked successfully")
    print(f"  Source: {handoff.source_building}")
    print(f"  Destination: {handoff.destination_building}")
    print(f"  Type: {handoff.payload['type']}")
    
    # Check inbox
    inbox_path = Path.home() / ".autonomous" / "paradise-city" / "postal" / "inbox" / "kitchen" / f"{handoff_id}.json"
    assert inbox_path.exists(), f"Handoff should be in kitchen inbox: {inbox_path}"
    print(f"✓ Handoff in kitchen inbox: {inbox_path}")
    
    # Deliver the handoff
    delivered = postal.deliver(handoff_id)
    assert delivered, "Handoff should be delivered"
    print(f"✓ Handoff delivered successfully")
    
    # Verify inbox cleaned up
    assert not inbox_path.exists(), "Inbox should be cleaned up after delivery"
    print(f"✓ Inbox cleaned up")
    
    print("\n✅ Execution plan message test passed!\n")


def test_status_update_message():
    """Test sending a status update from Kitchen to Control Tower."""
    print("=" * 60)
    print("TEST 3: Status Update Message")
    print("=" * 60)
    
    postal = PostalService()
    
    # Create status update payload
    payload = {
        "type": "status_update",
        "ticket_id": "TICKET-TEST-001",
        "plan_id": "PLAN-TEST-001",
        "status": "in_progress",
        "progress": {
            "current_phase": 1,
            "total_phases": 3,
            "elapsed_minutes": 2,
            "cost_so_far": 0.10
        }
    }
    
    # Send from Kitchen to Control Tower
    handoff_id = postal.send(
        source="kitchen",
        destination="controltower",
        work_item_id="TICKET-TEST-001",
        payload=payload,
        context={
            "source": "kitchen",
            "reason": "status_update"
        },
        priority="normal"
    )
    
    print(f"✓ Created handoff: {handoff_id}")
    
    # Track the handoff
    handoff = postal.track(handoff_id)
    assert handoff is not None, "Handoff should exist"
    assert handoff.source_building == "kitchen", "Source should be kitchen"
    assert handoff.destination_building == "controltower", "Destination should be controltower"
    assert handoff.payload["type"] == "status_update", "Payload type should be status_update"
    print(f"✓ Handoff tracked successfully")
    print(f"  Source: {handoff.source_building}")
    print(f"  Destination: {handoff.destination_building}")
    print(f"  Type: {handoff.payload['type']}")
    
    # Check inbox
    inbox_path = Path.home() / ".autonomous" / "paradise-city" / "postal" / "inbox" / "controltower" / f"{handoff_id}.json"
    assert inbox_path.exists(), f"Handoff should be in controltower inbox: {inbox_path}"
    print(f"✓ Handoff in controltower inbox: {inbox_path}")
    
    # Deliver the handoff
    delivered = postal.deliver(handoff_id)
    assert delivered, "Handoff should be delivered"
    print(f"✓ Handoff delivered successfully")
    
    # Verify inbox cleaned up
    assert not inbox_path.exists(), "Inbox should be cleaned up after delivery"
    print(f"✓ Inbox cleaned up")
    
    print("\n✅ Status update message test passed!\n")


def test_plan_acceptance_message():
    """Test sending a plan acceptance from Kitchen to Control Tower."""
    print("=" * 60)
    print("TEST 4: Plan Acceptance Message")
    print("=" * 60)
    
    postal = PostalService()
    
    # Create plan acceptance payload
    payload = {
        "type": "plan_accepted",
        "plan_id": "PLAN-TEST-002",
        "ticket_id": "TICKET-TEST-002",
        "status": "accepted"
    }
    
    # Send from Kitchen to Control Tower
    handoff_id = postal.send(
        source="kitchen",
        destination="controltower",
        work_item_id="PLAN-TEST-002",
        payload=payload,
        context={
            "source": "kitchen",
            "reason": "execution_plan_accepted"
        },
        priority="normal"
    )
    
    print(f"✓ Created handoff: {handoff_id}")
    
    # Track the handoff
    handoff = postal.track(handoff_id)
    assert handoff is not None, "Handoff should exist"
    assert handoff.payload["type"] == "plan_accepted", "Payload type should be plan_accepted"
    print(f"✓ Plan acceptance tracked successfully")
    
    # Deliver the handoff
    delivered = postal.deliver(handoff_id)
    assert delivered, "Handoff should be delivered"
    print(f"✓ Plan acceptance delivered successfully")
    
    print("\n✅ Plan acceptance message test passed!\n")


def main():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("POSTAL ROUTING TEST SUITE")
    print("Control Tower Migration - Task 5")
    print("=" * 60 + "\n")
    
    try:
        test_route_validation()
        test_execution_plan_message()
        test_status_update_message()
        test_plan_acceptance_message()
        
        print("=" * 60)
        print("🎉 ALL TESTS PASSED!")
        print("=" * 60)
        print("\nSummary:")
        print("✓ Route validation working")
        print("✓ Execution plan messages working")
        print("✓ Status update messages working")
        print("✓ Plan acceptance messages working")
        print("\nPostal routing is ready for Control Tower migration!")
        
        return 0
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        return 1
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
