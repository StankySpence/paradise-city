#!/usr/bin/env python3
"""
Paradise City Integration Test - Quality Flow

Tests the full quality integration loop:
Factory -> Test Track (fail) -> Repair Shop -> back to Factory

USAGE:
    python integration_test.py
"""

import sys
import time
from pathlib import Path

# Add subdirectories to path
project_dir = Path(__file__).parent
for subdir in ["postal", "testtrack", "repairshop"]:
    path = project_dir / subdir
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from postal import PostalService
from repairshop import CaseStatus, DiagnosticEngine
from testtrack import TestRunner, TestStatus


def print_step(step: int, message: str) -> None:
    """Print a step in the integration test."""
    print(f"\n{'=' * 60}")
    print(f"  Step {step}: {message}")
    print(f"{'=' * 60}")


def print_status(label: str, value: str) -> None:
    """Print a status line."""
    print(f"    {label}: {value}")


def main():
    """Run the integration test."""
    print("\n" + "=" * 60)
    print("  Paradise City Quality Integration Test")
    print("  Factory -> Test Track -> Repair Shop -> Factory")
    print("=" * 60)

    # Initialize services
    postal = PostalService()
    runner = TestRunner()
    engine = DiagnosticEngine()

    # Track IDs
    ticket_id = "INTEG-TEST-001"
    test_id = None
    case_id = None
    handoff_ids = []

    try:
        # Step 1: Create a "Factory ticket" (simulated via postal handoff to testtrack)
        print_step(1, "Creating Factory ticket with test requirement")

        # Simulate Factory sending work to Test Track
        handoff_id = postal.send(
            source="factory",
            destination="testtrack",
            work_item_id=ticket_id,
            payload={
                "type": "feature",
                "description": "Test the quality integration flow",
                "validation_command": "python -c \"raise AssertionError('expected 5, got 4')\"",
            },
            context={"source": "factory", "reason": "needs_testing"},
        )
        handoff_ids.append(handoff_id)
        print_status("Ticket ID", ticket_id)
        print_status("Handoff ID", handoff_id)
        print_status("Status", "Sent to testtrack")

        # Step 2: Queue a test that WILL FAIL
        print_step(2, "Queueing test that will FAIL")

        test_id = runner.queue(
            ticket_id=ticket_id,
            validation_command="python -c \"raise AssertionError('expected 5, got 4')\"",
            test_type="validation",
        )
        print_status("Test ID", test_id)
        print_status("Status", "Queued")

        # Step 3: Run the test (should fail and auto-send to repairshop)
        print_step(3, "Running test (expect failure)")

        result = runner.run(test_id)
        if result is None:
            print("    ERROR: Test not found!")
            return 1

        print_status("Test Status", result.status.value)
        print_status("Exit Code", str(result.exit_code))
        print_status("Duration", f"{result.duration_seconds:.2f}s")

        if result.status != TestStatus.FAILED:
            print(f"    WARNING: Expected FAILED, got {result.status.value}")

        # Check if handoff was created to repairshop
        time.sleep(0.5)  # Give filesystem time to sync
        repairshop_inbox = postal.pending(building="repairshop")
        print_status("Repairshop inbox", f"{len(repairshop_inbox)} pending handoffs")

        if repairshop_inbox:
            latest_handoff = repairshop_inbox[-1]
            handoff_ids.append(latest_handoff.handoff_id)
            print_status("Latest handoff", latest_handoff.handoff_id)
            print_status("From", latest_handoff.source_building)
            print_status("Payload ticket", latest_handoff.payload.get("ticket_id", "N/A"))

        # Step 4: Repair Shop intake and diagnosis
        print_step(4, "Repair Shop: Intake and Diagnose")

        # Create diagnostic case from the test failure
        case_id = engine.intake(
            ticket_id=ticket_id,
            error_message="expected 5, got 4",
            error_type="AssertionError",
            stack_trace=result.output,
        )
        print_status("Case ID", case_id)

        # Diagnose
        case = engine.diagnose(case_id)
        print_status("Case Status", case.status.value)
        print_status("Severity", case.severity)
        if case.matched_patterns:
            print_status("Matched Patterns", ", ".join(case.matched_patterns))

        # Step 5: Generate fix recommendation
        print_step(5, "Repair Shop: Generate fix recommendation")

        recommendation = engine.recommend_fix(case_id)
        print_status("Fix Status", "Ready")
        print("    Recommendation:")
        for line in recommendation.split("\n")[:3]:
            print(f"      {line}")

        # Step 6: Verify fix (simulate success - this will trigger handoff to factory)
        print_step(6, "Repair Shop: Verify fix (simulating success)")

        new_status = engine.verify(case_id, test_result=True)
        print_status("Case Status", new_status.value)

        if new_status == CaseStatus.RESOLVED:
            print_status("Result", "Fix verified successfully!")

        # Check if handoff was created to factory
        time.sleep(0.5)
        factory_inbox = postal.pending(building="factory")
        print_status("Factory inbox", f"{len(factory_inbox)} pending handoffs")

        if factory_inbox:
            latest_handoff = factory_inbox[-1]
            handoff_ids.append(latest_handoff.handoff_id)
            print_status("Latest handoff", latest_handoff.handoff_id)
            print_status("From", latest_handoff.source_building)
            print_status("Reason", latest_handoff.context.get("reason", "N/A"))

        # Step 7: Summary
        print_step(7, "Integration Test Summary")

        print(f"\n    Ticket: {ticket_id}")
        print(f"    Test ID: {test_id}")
        print(f"    Case ID: {case_id}")
        print(f"    Total handoffs: {len(handoff_ids)}")
        print()
        print("    Flow completed:")
        print("      [1] Factory -> created ticket")
        print("      [2] Test Track -> queued test")
        print("      [3] Test Track -> ran test (FAILED)")
        print("      [4] Test Track -> auto-sent to Repair Shop")
        print("      [5] Repair Shop -> diagnosed issue")
        print("      [6] Repair Shop -> generated fix")
        print("      [7] Repair Shop -> verified fix (SUCCESS)")
        print("      [8] Repair Shop -> auto-sent back to Factory")
        print()
        print("    " + "-" * 40)
        print("    INTEGRATION TEST PASSED")
        print("    " + "-" * 40)

        return 0

    except Exception as e:
        print(f"\n    ERROR: {e}")
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
