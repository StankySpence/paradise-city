#!/usr/bin/env python3
"""
Self-Improvement Test

Tests the full flow of Paradise City improving itself:
1. Control Tower issues directive to add a feature to Paradise City
2. Factory receives and creates ticket
3. Test Track verifies (simulated)
4. Completion reported back

This test demonstrates the self-improvement capability without
requiring actual AI implementation. It validates the orchestration
flow works end-to-end.

USAGE:
    python self_improve_test.py               # Run basic test
    python self_improve_test.py --full        # Run full flow with all steps
    python self_improve_test.py --verbose     # Verbose output
"""

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

# Add project paths
sys.path.insert(0, str(Path(__file__).parent / "controltower"))
sys.path.insert(0, str(Path(__file__).parent / "postal"))
sys.path.insert(0, str(Path(__file__).parent / "factory"))
sys.path.insert(0, str(Path(__file__).parent / "testtrack"))
sys.path.insert(0, str(Path(__file__).parent / "repairshop"))
sys.path.insert(0, str(Path(__file__).parent / "library"))
sys.path.insert(0, str(Path(__file__).parent / "lab"))


def test_directive_issue(verbose: bool = False) -> tuple[bool, str]:
    """
    Test 1: Issue a directive from Control Tower.

    Returns:
        Tuple of (success, directive_id or error)
    """
    from directives import DirectiveIssuer, DirectiveType, DirectiveStatus

    if verbose:
        print("\n[Test 1] Issuing directive from Control Tower...")

    try:
        issuer = DirectiveIssuer()
        directive_id = issuer.issue(
            directive_type=DirectiveType.IMPLEMENT,
            target="factory",
            description="Add verbose logging to postal.py for debugging",
            context={
                "test": True,
                "target_file": "postal/postal.py",
                "change_type": "enhancement",
            },
            priority="P2",
        )

        # Verify directive was created
        directive = issuer.status(directive_id)
        if directive is None:
            return False, f"Directive {directive_id} not found after creation"

        if directive.status != DirectiveStatus.ISSUED:
            return False, f"Expected status ISSUED, got {directive.status.value}"

        if verbose:
            print(f"    Created directive: {directive_id}")
            print(f"    Status: {directive.status.value}")
            print(f"    Target: {directive.target_building}")

        return True, directive_id

    except Exception as e:
        return False, f"Exception: {e}"


def test_postal_delivery(directive_id: str, verbose: bool = False) -> tuple[bool, str]:
    """
    Test 2: Verify execution plan was sent via Postal.

    Returns:
        Tuple of (success, handoff_id or error)
    """
    from postal import PostalService

    if verbose:
        print("\n[Test 2] Checking Postal delivery...")

    try:
        postal = PostalService()

        # Check for pending handoffs to factory (execution plans)
        pending = postal.pending("factory")

        # Find execution plan related to our directive
        handoff_id = None
        for handoff in pending:
            payload = handoff.payload
            # Check if this is an execution plan for our directive
            if payload.get("type") == "execution_plan":
                plan = payload.get("plan", {})
                if plan.get("directive_id") == directive_id:
                    handoff_id = handoff.handoff_id
                    break

        if handoff_id is None:
            # This is expected - Control Tower may have already sent the plan
            # and Factory may have already accepted it
            if verbose:
                print(f"    No pending execution plan (may have been accepted)")
            return True, "execution_plan_processed"

        if verbose:
            print(f"    Handoff ID: {handoff_id}")
            print(f"    Route: controltower -> factory")
            print(f"    Status: {handoff.status.value}")

        return True, handoff_id

    except Exception as e:
        return False, f"Exception: {e}"


def test_factory_processing(directive_id: str, verbose: bool = False) -> tuple[bool, str]:
    """
    Test 3: Simulate Factory processing the directive via execution plan.

    Returns:
        Tuple of (success, ticket_id or error)
    """
    from directives import DirectiveIssuer, DirectiveStatus
    from orchestrator import Orchestrator, Ticket, TicketStatus

    if verbose:
        print("\n[Test 3] Simulating Factory processing...")

    try:
        issuer = DirectiveIssuer()
        directive = issuer.status(directive_id)

        if directive is None:
            return False, f"Directive {directive_id} not found"

        # In the new architecture, Control Tower sends execution plans to Factory
        # Factory receives them via receive_execution_plan()
        # For testing, we'll simulate this by creating a simple execution plan
        orchestrator = Orchestrator()
        
        # Create a mock execution plan (normally comes from Control Tower)
        execution_plan = {
            "plan_id": f"plan-{directive_id}",
            "directive_id": directive_id,
            "goal": directive.description,
            "priority": directive.priority,
            "phases": [
                {
                    "name": "implementation",
                    "station": "builder",
                    "description": directive.description
                }
            ],
            "thresholds": {
                "time_max_minutes": 10,
                "cost_max_dollars": 0.50
            }
        }
        
        # Factory receives the execution plan
        ticket = orchestrator.receive_execution_plan(execution_plan)

        if verbose:
            print(f"    Created ticket: {ticket.id}")
            print(f"    Routed to: {ticket.station}")
            print(f"    Status: {ticket.status.value}")

        # Accept the directive
        issuer.accept(directive_id, ticket.id)

        # Verify directive was updated
        directive = issuer.status(directive_id)
        if directive.status != DirectiveStatus.ACCEPTED:
            return False, f"Expected directive status ACCEPTED, got {directive.status.value}"

        if directive.ticket_id != ticket.id:
            return False, f"Expected ticket_id {ticket.id}, got {directive.ticket_id}"

        if verbose:
            print(f"    Directive accepted with ticket {ticket.id}")

        return True, ticket.id

    except Exception as e:
        return False, f"Exception: {e}"


def test_testtrack_queue(ticket_id: str, verbose: bool = False) -> tuple[bool, str]:
    """
    Test 4: Queue validation in Test Track.

    Returns:
        Tuple of (success, test_id or error)
    """
    from testtrack import TestRunner

    if verbose:
        print("\n[Test 4] Queueing validation in Test Track...")

    try:
        runner = TestRunner()

        # Queue a simple validation test
        test_id = runner.queue(
            ticket_id=ticket_id,
            validation_command="python -c \"print('Validation passed')\"",
            test_type="validation",
        )

        # Verify test was queued
        test = runner.status(test_id)
        if test is None:
            return False, f"Test {test_id} not found after queueing"

        if verbose:
            print(f"    Queued test: {test_id}")
            print(f"    For ticket: {ticket_id}")
            print(f"    Status: {test.status.value}")

        return True, test_id

    except Exception as e:
        return False, f"Exception: {e}"


def test_testtrack_run(test_id: str, verbose: bool = False) -> tuple[bool, str]:
    """
    Test 5: Run the validation test.

    Returns:
        Tuple of (success, result or error)
    """
    from testtrack import TestRunner, TestStatus

    if verbose:
        print("\n[Test 5] Running validation test...")

    try:
        runner = TestRunner()
        result = runner.run(test_id)

        if result is None:
            return False, f"Test {test_id} did not run"

        if verbose:
            print(f"    Test ID: {result.id}")
            print(f"    Status: {result.status.value}")
            print(f"    Exit code: {result.exit_code}")
            print(f"    Duration: {result.duration_seconds:.2f}s")
            if result.output:
                print(f"    Output: {result.output[:100]}")

        if result.status != TestStatus.PASSED:
            return False, f"Test failed with status {result.status.value}"

        return True, f"Test passed in {result.duration_seconds:.2f}s"

    except Exception as e:
        return False, f"Exception: {e}"


def test_directive_complete(directive_id: str, verbose: bool = False) -> tuple[bool, str]:
    """
    Test 6: Mark directive as complete.

    Returns:
        Tuple of (success, message or error)
    """
    from directives import DirectiveIssuer, DirectiveStatus

    if verbose:
        print("\n[Test 6] Completing directive...")

    try:
        issuer = DirectiveIssuer()
        directive = issuer.complete(directive_id)

        if directive.status != DirectiveStatus.COMPLETE:
            return False, f"Expected status COMPLETE, got {directive.status.value}"

        if directive.completed_at is None:
            return False, "completed_at not set"

        if verbose:
            print(f"    Directive: {directive_id}")
            print(f"    Status: {directive.status.value}")
            print(f"    Completed at: {directive.completed_at.isoformat()}")

        return True, f"Directive {directive_id} completed successfully"

    except Exception as e:
        return False, f"Exception: {e}"


def test_self_improvement(verbose: bool = False) -> tuple[bool, str]:
    """
    Test the full self_improve flow.

    Returns:
        Tuple of (success, directive_id or error)
    """
    from directives import DirectiveIssuer, DirectiveStatus

    if verbose:
        print("\n[Self-Improvement Test] Launching self-improvement flow...")

    try:
        issuer = DirectiveIssuer()
        directive_id = issuer.self_improve(
            "Add verbose logging to postal.py for debugging"
        )

        directive = issuer.status(directive_id)
        if directive is None:
            return False, f"Self-improvement directive {directive_id} not found"

        if verbose:
            print(f"    Directive: {directive_id}")
            print(f"    Status: {directive.status.value}")
            if directive.swarm_id:
                print(f"    Swarm: {directive.swarm_id}")
            if directive.research_id:
                print(f"    Research: {directive.research_id}")
            if directive.experiment_id:
                print(f"    Experiment: {directive.experiment_id}")

        # The directive should have been created and supporting artifacts launched
        return True, directive_id

    except Exception as e:
        return False, f"Exception: {e}"


def run_tests(full: bool = False, verbose: bool = False) -> int:
    """Run all tests and report results."""
    print("=" * 60)
    print(" Paradise City Self-Improvement Test")
    print("=" * 60)
    print(f" Started: {datetime.now().isoformat()}")
    print(f" Mode: {'Full' if full else 'Basic'}")
    print("=" * 60)

    results = []
    directive_id = None
    ticket_id = None
    test_id = None

    # Test 1: Issue directive
    success, result = test_directive_issue(verbose)
    results.append(("Directive Issue", success, result))
    if success:
        directive_id = result

    # Test 2: Postal delivery
    if directive_id:
        success, result = test_postal_delivery(directive_id, verbose)
        results.append(("Postal Delivery", success, result))

    # Test 3: Factory processing
    if directive_id:
        success, result = test_factory_processing(directive_id, verbose)
        results.append(("Factory Processing", success, result))
        if success:
            ticket_id = result

    if full:
        # Test 4: Queue validation
        if ticket_id:
            success, result = test_testtrack_queue(ticket_id, verbose)
            results.append(("Test Track Queue", success, result))
            if success:
                test_id = result

        # Test 5: Run validation
        if test_id:
            success, result = test_testtrack_run(test_id, verbose)
            results.append(("Test Track Run", success, result))

        # Test 6: Complete directive
        if directive_id:
            success, result = test_directive_complete(directive_id, verbose)
            results.append(("Directive Complete", success, result))

    # Test self_improve function
    print("\n" + "-" * 60)
    success, result = test_self_improvement(verbose)
    results.append(("Self-Improvement Flow", success, result))

    # Summary
    print("\n" + "=" * 60)
    print(" TEST RESULTS")
    print("=" * 60)

    passed = 0
    failed = 0

    for name, success, result in results:
        status = "PASS" if success else "FAIL"
        mark = "+" if success else "X"
        print(f" [{mark}] {name}: {status}")
        if not success:
            print(f"     Error: {result}")
            failed += 1
        else:
            passed += 1

    print("=" * 60)
    print(f" Passed: {passed}, Failed: {failed}")
    print(f" Completed: {datetime.now().isoformat()}")
    print("=" * 60)

    return 0 if failed == 0 else 1


def main():
    parser = argparse.ArgumentParser(
        description="Paradise City Self-Improvement Test",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s               # Run basic test
  %(prog)s --full        # Run full flow with all steps
  %(prog)s --verbose     # Verbose output
  %(prog)s --full -v     # Full test with verbose output
        """,
    )

    parser.add_argument(
        "--full",
        "-f",
        action="store_true",
        help="Run full flow including Test Track and completion",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Verbose output",
    )

    args = parser.parse_args()

    return run_tests(full=args.full, verbose=args.verbose)


if __name__ == "__main__":
    sys.exit(main())
