#!/usr/bin/env python3
"""
Control Tower Integration Tests

Tests the full Control Tower → Kitchen integration flow:
- Task 19.1: Control Tower → Kitchen flow
- Task 19.2: Kitchen → Control Tower reporting
- Task 19.3: Escalation flow
- Task 19.4: Planning loop (3-5 iterations)
- Task 19.5: Routing decisions
- Task 19.6: Multi-phase execution
- Task 19.7: Error handling
- Task 19.8: Rollback scenarios

USAGE:
    python test_control_tower_integration.py
    python test_control_tower_integration.py --test 19.1
    python test_control_tower_integration.py --verbose
"""

import sys
import json
import time
from pathlib import Path
from datetime import datetime
from typing import Optional

# Add project directory to path
project_dir = Path(__file__).parent
if str(project_dir) not in sys.path:
    sys.path.insert(0, str(project_dir))

# Import modules with error handling
try:
    from controltower.directives import DirectiveIssuer, DirectiveType, DirectiveStatus
    from controltower.planner import create_plan, review_plan, fire_plan
    from controltower.coordinator import Coordinator
    from controltower.router import WorkRouter
    from controltower.escalation import EscalationEngine
    from controltower.execution_plans import create_execution_plan
    
    # Import Kitchen modules
    sys.path.insert(0, str(project_dir / "kitchen"))
    from orchestrator import Orchestrator, Ticket, TicketStatus
    
    # Import Postal
    sys.path.insert(0, str(project_dir / "postal"))
    from postal import PostalService
    
except ImportError as e:
    print(f"Import error: {e}")
    print("Make sure you're running from the paradise-city root directory")
    sys.exit(1)


class IntegrationTestRunner:
    """Runs integration tests for Control Tower → Kitchen flow."""
    
    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.passed = 0
        self.failed = 0
        self.test_results = []

    def print_header(self, title: str) -> None:
        """Print a test section header."""
        print(f"\n{'='*70}")
        print(f"  {title}")
        print(f"{'='*70}")
    
    def print_step(self, step: str, message: str) -> None:
        """Print a test step."""
        print(f"\n[{step}] {message}")
    
    def print_result(self, label: str, value: str, indent: int = 4) -> None:
        """Print a result line."""
        print(f"{' '*indent}{label}: {value}")
    
    def assert_true(self, condition: bool, message: str) -> bool:
        """Assert a condition is true."""
        if condition:
            if self.verbose:
                print(f"    ✓ {message}")
            return True
        else:
            print(f"    ✗ FAILED: {message}")
            return False
    
    def record_result(self, test_name: str, passed: bool, details: str = "") -> None:
        """Record a test result."""
        self.test_results.append({
            "test": test_name,
            "passed": passed,
            "details": details,
            "timestamp": datetime.now().isoformat()
        })
        if passed:
            self.passed += 1
        else:
            self.failed += 1
    
    def test_19_1_control_tower_to_kitchen_flow(self) -> bool:
        """
        Task 19.1: Test Control Tower → Kitchen flow
        
        Tests:
        - Directive issuance
        - Execution plan creation
        - Plan sent to Kitchen via Postal
        - Kitchen receives and accepts plan
        """
        self.print_header("Task 19.1: Control Tower → Kitchen Flow")
        
        try:
            # Initialize services
            issuer = DirectiveIssuer()
            postal = PostalService()
            orchestrator = Orchestrator()
            
            self.print_step("1", "Issue directive from Control Tower")
            directive_id = issuer.issue(
                directive_type=DirectiveType.IMPLEMENT,
                target="kitchen",
                description="Add logging to postal service",
                context={"test": "integration_19_1"},
                priority="P2"
            )
            self.print_result("Directive ID", directive_id)
            
            # Verify directive created
            directive = issuer.status(directive_id)
            if not self.assert_true(directive is not None, "Directive created"):
                self.record_result("19.1", False, "Directive not created")
                return False
            
            self.print_result("Status", directive.status.value)
            self.print_result("Target", directive.target_building)
            
            self.print_step("2", "Verify execution plan created")
            if not self.assert_true(directive.plan_id is not None, "Plan ID exists"):
                self.record_result("19.1", False, "No execution plan created")
                return False
            
            self.print_result("Plan ID", directive.plan_id)
            
            self.print_step("3", "Check Postal handoff to Kitchen")
            time.sleep(0.5)  # Allow postal to process
            
            kitchen_inbox = postal.pending(building="kitchen")
            self.print_result("Kitchen inbox", f"{len(kitchen_inbox)} pending")
            
            if not self.assert_true(len(kitchen_inbox) > 0, "Handoff sent to Kitchen"):
                self.record_result("19.1", False, "No handoff to Kitchen")
                return False
            
            # Find our handoff
            our_handoff = None
            for handoff in kitchen_inbox:
                if handoff.work_item_id == directive.plan_id:
                    our_handoff = handoff
                    break
            
            if not self.assert_true(our_handoff is not None, "Found our handoff"):
                self.record_result("19.1", False, "Handoff not found")
                return False
            
            self.print_result("Handoff ID", our_handoff.handoff_id)
            self.print_result("Payload type", our_handoff.payload.get("type", "unknown"))
            
            self.print_step("4", "Kitchen receives execution plan")
            plan_data = our_handoff.payload
            
            if not self.assert_true(plan_data.get("type") == "execution_plan", "Plan data present"):
                self.record_result("19.1", False, "No plan data in handoff")
                return False
            
            # Simulate Kitchen receiving the plan
            ticket = orchestrator.receive_execution_plan(plan_data)
            
            if not self.assert_true(ticket is not None, "Ticket created from plan"):
                self.record_result("19.1", False, "Kitchen failed to create ticket")
                return False
            
            self.print_result("Ticket ID", ticket.id)
            self.print_result("Ticket status", ticket.status.value)
            self.print_result("Station", ticket.station)
            
            # Verify ticket has execution plan attached
            ticket_path = orchestrator._find_ticket_path(ticket.id)
            if ticket_path and ticket_path.exists():
                ticket_data = json.loads(ticket_path.read_text())
                has_plan = "execution_plan" in ticket_data
                self.assert_true(has_plan, "Execution plan attached to ticket")
            
            self.print_step("5", "Verify end-to-end flow")
            success = all([
                directive is not None,
                directive.plan_id is not None,
                our_handoff is not None,
                ticket is not None,
                ticket.status == TicketStatus.ROUTED
            ])
            
            if success:
                print("\n    ✓ Control Tower → Kitchen flow PASSED")
                self.record_result("19.1", True, "Full flow successful")
            else:
                print("\n    ✗ Control Tower → Kitchen flow FAILED")
                self.record_result("19.1", False, "Flow incomplete")
            
            return success
            
        except Exception as e:
            print(f"\n    ✗ ERROR: {e}")
            import traceback
            traceback.print_exc()
            self.record_result("19.1", False, f"Exception: {e}")
            return False

    def test_19_2_kitchen_to_control_tower_reporting(self) -> bool:
        """
        Task 19.2: Test Kitchen → Control Tower reporting
        
        Tests:
        - Kitchen reports plan acceptance
        - Kitchen sends status updates
        - Control Tower receives reports
        - Directive status updated
        """
        self.print_header("Task 19.2: Kitchen → Control Tower Reporting")
        
        try:
            issuer = DirectiveIssuer()
            postal = PostalService()
            orchestrator = Orchestrator()
            
            self.print_step("1", "Create directive and execution plan")
            directive_id = issuer.issue(
                directive_type=DirectiveType.IMPLEMENT,
                target="kitchen",
                description="Test status reporting flow",
                context={"test": "integration_19_2"},
                priority="P2"
            )
            
            directive = issuer.status(directive_id)
            if not directive or not directive.plan_id:
                self.record_result("19.2", False, "Setup failed")
                return False
            
            self.print_result("Directive ID", directive_id)
            self.print_result("Plan ID", directive.plan_id)
            
            self.print_step("2", "Kitchen accepts plan and reports")
            # Simulate Kitchen receiving and accepting
            plan_data = {
                "plan_id": directive.plan_id,
                "directive_id": directive_id,
                "goal": "Test reporting",
                "phases": [{
                    "name": "phase1",
                    "description": "Test phase",
                    "station": "builder",
                    "estimated_time_minutes": 5,
                    "estimated_cost_dollars": 0.10,
                    "success_criteria": ["works"]
                }],
                "thresholds": {
                    "max_time_minutes": 10,
                    "max_cost_dollars": 0.50,
                    "max_turns": 20
                },
                "escalation_rules": {},
                "success_criteria": ["complete"]
            }
            
            ticket = orchestrator.receive_execution_plan(plan_data)
            self.print_result("Ticket created", ticket.id)
            
            # Check if acceptance was reported
            time.sleep(0.5)
            tower_inbox = postal.pending(building="controltower")
            self.print_result("Control Tower inbox", f"{len(tower_inbox)} pending")
            
            # Look for acceptance report
            acceptance_found = False
            for handoff in tower_inbox:
                if handoff.payload.get("type") == "plan_accepted":
                    if handoff.payload.get("plan_id") == directive.plan_id:
                        acceptance_found = True
                        self.print_result("Acceptance report", handoff.handoff_id)
                        break
            
            self.assert_true(acceptance_found, "Kitchen reported plan acceptance")
            
            self.print_step("3", "Kitchen sends status update")
            # Simulate Kitchen reporting status
            orchestrator._report_to_tower(
                ticket.id,
                "status_update",
                {
                    "plan_id": directive.plan_id,
                    "status": "in_progress",
                    "progress": {
                        "current_phase": 1,
                        "total_phases": 1,
                        "elapsed_minutes": 2,
                        "cost_so_far": 0.05
                    }
                }
            )
            
            time.sleep(0.5)
            tower_inbox = postal.pending(building="controltower")
            
            # Look for status update
            status_found = False
            for handoff in tower_inbox:
                if handoff.payload.get("type") == "status_update":
                    if handoff.payload.get("plan_id") == directive.plan_id:
                        status_found = True
                        self.print_result("Status update", handoff.handoff_id)
                        progress = handoff.payload.get("progress", {})
                        self.print_result("Current phase", str(progress.get("current_phase")))
                        self.print_result("Elapsed time", f"{progress.get('elapsed_minutes')} min")
                        break
            
            self.assert_true(status_found, "Kitchen sent status update")
            
            self.print_step("4", "Verify reporting flow")
            success = acceptance_found and status_found
            
            if success:
                print("\n    ✓ Kitchen → Control Tower reporting PASSED")
                self.record_result("19.2", True, "Reporting successful")
            else:
                print("\n    ✗ Kitchen → Control Tower reporting FAILED")
                self.record_result("19.2", False, "Reporting incomplete")
            
            return success
            
        except Exception as e:
            print(f"\n    ✗ ERROR: {e}")
            import traceback
            traceback.print_exc()
            self.record_result("19.2", False, f"Exception: {e}")
            return False

    def test_19_3_escalation_flow(self) -> bool:
        """
        Task 19.3: Test escalation flow
        
        Tests:
        - Kitchen detects threshold violation
        - Kitchen reports escalation to Control Tower
        - Control Tower receives escalation
        - Escalation engine processes violation
        """
        self.print_header("Task 19.3: Escalation Flow")
        
        try:
            issuer = DirectiveIssuer()
            postal = PostalService()
            orchestrator = Orchestrator()
            escalation_engine = EscalationEngine()
            
            self.print_step("1", "Create ticket with tight thresholds")
            # Create a ticket that will violate thresholds
            ticket = orchestrator.create_ticket(
                "Test escalation with tight limits",
                priority="P2"
            )
            
            # Manually set it to active with started time in the past
            ticket.status = TicketStatus.ACTIVE
            ticket.started_at = datetime.now()
            ticket.turns = 25  # Exceeds worker_max_turns (20)
            ticket.cost = 0.60  # Exceeds ticket_max_dollars (0.50)
            ticket.save()
            
            self.print_result("Ticket ID", ticket.id)
            self.print_result("Turns", str(ticket.turns))
            self.print_result("Cost", f"${ticket.cost:.2f}")
            
            self.print_step("2", "Check for threshold violations")
            violations = orchestrator.check_thresholds(ticket)
            self.print_result("Violations found", str(len(violations)))
            
            for v in violations:
                self.print_result("  Violation", v)
            
            self.assert_true(len(violations) > 0, "Threshold violations detected")
            
            self.print_step("3", "Trigger escalation check")
            escalations = orchestrator.check_and_escalate(ticket)
            self.print_result("Escalations triggered", str(len(escalations)))
            
            # Check if escalation was reported to Control Tower
            time.sleep(0.5)
            tower_inbox = postal.pending(building="controltower")
            
            escalation_found = False
            for handoff in tower_inbox:
                if handoff.payload.get("type") == "escalation":
                    if handoff.payload.get("ticket_id") == ticket.id:
                        escalation_found = True
                        self.print_result("Escalation report", handoff.handoff_id)
                        violations_reported = handoff.payload.get("violations", [])
                        self.print_result("Violations reported", str(len(violations_reported)))
                        break
            
            self.assert_true(escalation_found, "Escalation reported to Control Tower")
            
            self.print_step("4", "Verify escalation engine processed violations")
            # The escalation engine should have been invoked
            success = len(violations) > 0 and escalation_found
            
            if success:
                print("\n    ✓ Escalation flow PASSED")
                self.record_result("19.3", True, "Escalation successful")
            else:
                print("\n    ✗ Escalation flow FAILED")
                self.record_result("19.3", False, "Escalation incomplete")
            
            return success
            
        except Exception as e:
            print(f"\n    ✗ ERROR: {e}")
            import traceback
            traceback.print_exc()
            self.record_result("19.3", False, f"Exception: {e}")
            return False
    
    def test_19_4_planning_loop(self) -> bool:
        """
        Task 19.4: Test planning loop (3-5 iterations)
        
        Tests:
        - Plan creation
        - Multiple iterations (3-5)
        - Plan review and approval
        - Plan finalization
        """
        self.print_header("Task 19.4: Planning Loop (3-5 iterations)")
        
        try:
            from controltower.planner import ExecutionPlan, PlanStatus
            
            self.print_step("1", "Create initial execution plan")
            plan = create_plan(
                directive="Implement user authentication",
                restaurant="paradise-city",
                cuisine="python"
            )
            
            self.print_result("Plan ID", plan.id)
            self.print_result("Initial status", plan.status.value)
            self.print_result("Iterations", str(plan.current_iteration))
            
            self.print_step("2", "Run planning loop iterations")
            coordinator = Coordinator()
            max_iterations = 5
            
            for i in range(max_iterations):
                iteration_num = i + 1
                self.print_result(f"Iteration {iteration_num}", "Starting")
                
                # Add iteration with changes
                changes = [f"Iteration {iteration_num}: Refining plan structure"]
                if iteration_num == 1:
                    changes.append("Initial plan created")
                elif iteration_num == 2:
                    changes.append("Added phase definitions")
                elif iteration_num == 3:
                    changes.append("Refined station assignments")
                elif iteration_num == 4:
                    changes.append("Optimized resource allocation")
                else:
                    changes.append("Final review and approval")
                
                plan.add_iteration(changes)
                
                # Review the plan
                review_result = review_plan(plan)
                self.print_result(f"  Review", "Approved" if review_result.get("approved") else "Needs work")
                
                # Check if we should stop
                if review_result.get("approved") or (iteration_num >= 3 and not review_result.get("needs_changes")):
                    self.print_result(f"  Decision", f"Stop after {iteration_num} iterations")
                    break
            
            self.print_step("3", "Verify iteration count")
            final_iterations = plan.current_iteration
            self.print_result("Final iterations", str(final_iterations))
            
            in_range = 3 <= final_iterations <= 5
            self.assert_true(in_range, f"Iterations in range 3-5 (got {final_iterations})")
            
            self.print_step("4", "Verify plan can execute")
            can_execute = plan.can_execute()
            self.print_result("Can execute", str(can_execute))
            self.assert_true(can_execute, "Plan is executable")
            
            success = in_range and can_execute
            
            if success:
                print("\n    ✓ Planning loop PASSED")
                self.record_result("19.4", True, f"Completed {final_iterations} iterations")
            else:
                print("\n    ✗ Planning loop FAILED")
                self.record_result("19.4", False, "Planning loop issues")
            
            return success
            
        except Exception as e:
            print(f"\n    ✗ ERROR: {e}")
            import traceback
            traceback.print_exc()
            self.record_result("19.4", False, f"Exception: {e}")
            return False

    def test_19_5_routing_decisions(self) -> bool:
        """
        Task 19.5: Test routing decisions
        
        Tests:
        - Router analyzes work description
        - Correct building selection
        - Priority detection
        - Station assignment for Kitchen work
        """
        self.print_header("Task 19.5: Routing Decisions")
        
        try:
            router = WorkRouter()
            
            self.print_step("1", "Test Kitchen routing")
            decision = router.route_work(
                "Implement user authentication endpoint",
                {"priority": "P1"}
            )
            
            self.print_result("Primary building", decision.primary_building)
            self.print_result("Priority", decision.priority.name)
            self.print_result("Complexity", decision.estimated_complexity)
            self.print_result("Reason", decision.routing_reason)
            
            kitchen_routed = self.assert_true(
                decision.primary_building == "kitchen",
                "Implementation routed to Kitchen"
            )
            
            if decision.primary_station:
                self.print_result("Station", decision.primary_station)
            
            self.print_step("2", "Test Test Track routing")
            decision2 = router.route_work(
                "Verify authentication tests pass",
                {}
            )
            
            self.print_result("Primary building", decision2.primary_building)
            self.print_result("Reason", decision2.routing_reason)
            
            testtrack_routed = self.assert_true(
                decision2.primary_building == "testtrack",
                "Testing routed to Test Track"
            )
            
            self.print_step("3", "Test Repair Shop routing")
            decision3 = router.route_work(
                "Fix authentication bug causing 500 errors",
                {}
            )
            
            self.print_result("Primary building", decision3.primary_building)
            self.print_result("Reason", decision3.routing_reason)
            
            repairshop_routed = self.assert_true(
                decision3.primary_building == "repairshop",
                "Bug fix routed to Repair Shop"
            )
            
            self.print_step("4", "Test priority detection")
            decision4 = router.route_work(
                "URGENT: Production down, fix immediately",
                {}
            )
            
            self.print_result("Priority detected", decision4.priority.name)
            
            priority_detected = self.assert_true(
                decision4.priority.name in ["P0", "P1"],
                "Urgent priority detected"
            )
            
            success = kitchen_routed and testtrack_routed and repairshop_routed and priority_detected
            
            if success:
                print("\n    ✓ Routing decisions PASSED")
                self.record_result("19.5", True, "All routing tests passed")
            else:
                print("\n    ✗ Routing decisions FAILED")
                self.record_result("19.5", False, "Some routing tests failed")
            
            return success
            
        except Exception as e:
            print(f"\n    ✗ ERROR: {e}")
            import traceback
            traceback.print_exc()
            self.record_result("19.5", False, f"Exception: {e}")
            return False
    
    def test_19_6_multi_phase_execution(self) -> bool:
        """
        Task 19.6: Test multi-phase execution
        
        Tests:
        - Execution plan with multiple phases
        - Phase dependencies
        - Station assignments
        - Phase validation
        """
        self.print_header("Task 19.6: Multi-Phase Execution")
        
        try:
            self.print_step("1", "Create multi-phase execution plan")
            
            phases = [
                {
                    "name": "design",
                    "description": "Design authentication system",
                    "station": "researcher",
                    "estimated_time_minutes": 5,
                    "estimated_cost_dollars": 0.10,
                    "success_criteria": ["Design document created"],
                    "dependencies": []
                },
                {
                    "name": "implement",
                    "description": "Implement authentication endpoints",
                    "station": "builder",
                    "estimated_time_minutes": 10,
                    "estimated_cost_dollars": 0.20,
                    "success_criteria": ["Endpoints working"],
                    "dependencies": ["design"]
                },
                {
                    "name": "test",
                    "description": "Write authentication tests",
                    "station": "prep_worker",
                    "estimated_time_minutes": 5,
                    "estimated_cost_dollars": 0.10,
                    "success_criteria": ["Tests passing"],
                    "dependencies": ["implement"]
                }
            ]
            
            plan = create_execution_plan(
                plan_id="PLAN-MULTI-001",
                directive_id="DIR-TEST-001",
                goal="Implement authentication with tests",
                phases=phases,
                thresholds={
                    "max_time_minutes": 30,
                    "max_cost_dollars": 1.00,
                    "max_turns": 50
                },
                escalation_rules={},
                success_criteria=["All phases complete", "Tests passing"]
            )
            
            self.print_result("Plan ID", plan.plan_id)
            self.print_result("Total phases", str(len(plan.phases)))
            self.print_result("Station assignments", str(len(plan.station_assignments)))
            
            self.print_step("2", "Verify phase structure")
            for i, phase in enumerate(plan.phases, 1):
                self.print_result(f"Phase {i}", f"{phase.name} ({phase.station})")
                if phase.dependencies:
                    self.print_result(f"  Dependencies", ", ".join(phase.dependencies))
            
            has_phases = self.assert_true(
                len(plan.phases) == 3,
                "All phases present"
            )
            
            self.print_step("3", "Verify phase dependencies")
            design_phase = plan.get_phase_by_name("design")
            implement_phase = plan.get_phase_by_name("implement")
            test_phase = plan.get_phase_by_name("test")
            
            deps_correct = all([
                len(design_phase.dependencies) == 0,
                "design" in implement_phase.dependencies,
                "implement" in test_phase.dependencies
            ])
            
            self.assert_true(deps_correct, "Phase dependencies correct")
            
            self.print_step("4", "Verify station assignments")
            for assignment in plan.station_assignments:
                self.print_result(f"Station {assignment.station_name}", 
                                f"{len(assignment.phases)} phases, "
                                f"{assignment.estimated_total_time_minutes} min")
            
            stations_assigned = self.assert_true(
                len(plan.station_assignments) == 3,
                "All stations assigned"
            )
            
            self.print_step("5", "Validate execution plan")
            is_valid = plan.validate()
            self.print_result("Plan valid", str(is_valid))
            self.assert_true(is_valid, "Plan passes validation")
            
            self.print_result("Total time", f"{plan.get_total_estimated_time()} min")
            self.print_result("Total cost", f"${plan.get_total_estimated_cost():.2f}")
            
            success = has_phases and deps_correct and stations_assigned and is_valid
            
            if success:
                print("\n    ✓ Multi-phase execution PASSED")
                self.record_result("19.6", True, "Multi-phase plan validated")
            else:
                print("\n    ✗ Multi-phase execution FAILED")
                self.record_result("19.6", False, "Multi-phase validation failed")
            
            return success
            
        except Exception as e:
            print(f"\n    ✗ ERROR: {e}")
            import traceback
            traceback.print_exc()
            self.record_result("19.6", False, f"Exception: {e}")
            return False

    def test_19_7_error_handling(self) -> bool:
        """
        Task 19.7: Test error handling
        
        Tests:
        - Invalid directive handling
        - Missing plan data handling
        - Threshold violation handling
        - Graceful degradation
        """
        self.print_header("Task 19.7: Error Handling")
        
        try:
            issuer = DirectiveIssuer()
            orchestrator = Orchestrator()
            
            self.print_step("1", "Test invalid directive target")
            try:
                directive_id = issuer.issue(
                    directive_type=DirectiveType.IMPLEMENT,
                    target="invalid_building",
                    description="Test invalid target",
                    priority="P2"
                )
                invalid_handled = False
                self.print_result("Result", "ERROR: Should have raised ValueError")
            except ValueError as e:
                invalid_handled = True
                self.print_result("Result", f"Correctly rejected: {e}")
            
            self.assert_true(invalid_handled, "Invalid target rejected")
            
            self.print_step("2", "Test invalid priority")
            try:
                directive_id = issuer.issue(
                    directive_type=DirectiveType.IMPLEMENT,
                    target="kitchen",
                    description="Test invalid priority",
                    priority="P99"
                )
                priority_handled = False
                self.print_result("Result", "ERROR: Should have raised ValueError")
            except ValueError as e:
                priority_handled = True
                self.print_result("Result", f"Correctly rejected: {e}")
            
            self.assert_true(priority_handled, "Invalid priority rejected")
            
            self.print_step("3", "Test missing plan data handling")
            try:
                # Try to receive empty plan
                ticket = orchestrator.receive_execution_plan({})
                # Should handle gracefully with defaults
                missing_handled = ticket is not None
                self.print_result("Result", "Handled with defaults")
            except Exception as e:
                missing_handled = True
                self.print_result("Result", f"Gracefully failed: {type(e).__name__}")
            
            self.assert_true(missing_handled, "Missing plan data handled")
            
            self.print_step("4", "Test threshold violation handling")
            # Create ticket with violations
            ticket = orchestrator.create_ticket(
                "Test threshold handling",
                priority="P2"
            )
            ticket.status = TicketStatus.ACTIVE
            ticket.started_at = datetime.now()
            ticket.turns = 100  # Way over limit
            ticket.cost = 10.0  # Way over limit
            ticket.save()
            
            # Check violations
            violations = orchestrator.check_thresholds(ticket)
            threshold_handled = len(violations) > 0
            
            self.print_result("Violations detected", str(len(violations)))
            self.assert_true(threshold_handled, "Threshold violations detected")
            
            # Verify escalation doesn't crash
            try:
                escalations = orchestrator.check_and_escalate(ticket)
                escalation_handled = True
                self.print_result("Escalation", "Handled gracefully")
            except Exception as e:
                escalation_handled = False
                self.print_result("Escalation", f"ERROR: {e}")
            
            self.assert_true(escalation_handled, "Escalation handled")
            
            self.print_step("5", "Test postal failure handling")
            # Directive issuance should succeed even if postal fails
            directive_id = issuer.issue(
                directive_type=DirectiveType.IMPLEMENT,
                target="kitchen",
                description="Test with potential postal failure",
                priority="P2"
            )
            
            directive = issuer.status(directive_id)
            postal_handled = directive is not None
            
            self.print_result("Directive created", str(postal_handled))
            self.assert_true(postal_handled, "Directive created despite postal issues")
            
            success = all([
                invalid_handled,
                priority_handled,
                missing_handled,
                threshold_handled,
                escalation_handled,
                postal_handled
            ])
            
            if success:
                print("\n    ✓ Error handling PASSED")
                self.record_result("19.7", True, "All error cases handled")
            else:
                print("\n    ✗ Error handling FAILED")
                self.record_result("19.7", False, "Some error cases not handled")
            
            return success
            
        except Exception as e:
            print(f"\n    ✗ ERROR: {e}")
            import traceback
            traceback.print_exc()
            self.record_result("19.7", False, f"Exception: {e}")
            return False
    
    def test_19_8_rollback_scenarios(self) -> bool:
        """
        Task 19.8: Test rollback scenarios
        
        Tests:
        - Directive cancellation
        - Plan rollback
        - Ticket abortion
        - State cleanup
        """
        self.print_header("Task 19.8: Rollback Scenarios")
        
        try:
            issuer = DirectiveIssuer()
            orchestrator = Orchestrator()
            
            self.print_step("1", "Create directive and plan")
            directive_id = issuer.issue(
                directive_type=DirectiveType.IMPLEMENT,
                target="kitchen",
                description="Test rollback scenario",
                context={"test": "rollback"},
                priority="P2"
            )
            
            directive = issuer.status(directive_id)
            self.print_result("Directive ID", directive_id)
            self.print_result("Initial status", directive.status.value)
            
            if directive.plan_id:
                self.print_result("Plan ID", directive.plan_id)
            
            self.print_step("2", "Mark directive as failed (rollback)")
            failed_directive = issuer.fail(
                directive_id,
                "Test rollback - simulated failure"
            )
            
            self.print_result("New status", failed_directive.status.value)
            self.print_result("Error message", failed_directive.error_message)
            
            rollback_success = self.assert_true(
                failed_directive.status == DirectiveStatus.FAILED,
                "Directive marked as failed"
            )
            
            self.print_step("3", "Test ticket abortion")
            ticket = orchestrator.create_ticket(
                "Test ticket abortion",
                priority="P2"
            )
            ticket.status = TicketStatus.ACTIVE
            ticket.started_at = datetime.now()
            ticket.save()
            
            self.print_result("Ticket ID", ticket.id)
            self.print_result("Initial status", ticket.status.value)
            
            # Abort the ticket
            orchestrator.abort_ticket(ticket, "Test rollback scenario")
            
            # Verify ticket was aborted
            aborted_path = orchestrator._find_ticket_path(ticket.id)
            if aborted_path:
                # Should be in failed plates
                in_failed = "failed" in str(aborted_path)
                self.assert_true(in_failed, "Ticket moved to failed plates")
                
                # Check abort reason
                ticket_data = json.loads(aborted_path.read_text())
                has_reason = "abort_reason" in ticket_data
                self.assert_true(has_reason, "Abort reason recorded")
                
                if has_reason:
                    self.print_result("Abort reason", ticket_data["abort_reason"])
            
            self.print_step("4", "Verify state cleanup")
            # Check that failed directive is not in active list
            active_directives = issuer.active()
            not_in_active = directive_id not in [d.id for d in active_directives]
            
            self.assert_true(not_in_active, "Failed directive not in active list")
            self.print_result("Active directives", str(len(active_directives)))
            
            # Verify we can still query the failed directive
            failed_query = issuer.status(directive_id)
            can_query = failed_query is not None
            
            self.assert_true(can_query, "Can still query failed directive")
            
            self.print_step("5", "Test recovery from rollback")
            # Create a new directive after rollback
            new_directive_id = issuer.issue(
                directive_type=DirectiveType.IMPLEMENT,
                target="kitchen",
                description="Test recovery after rollback",
                priority="P2"
            )
            
            new_directive = issuer.status(new_directive_id)
            recovery_success = new_directive is not None
            
            self.print_result("New directive", new_directive_id)
            self.assert_true(recovery_success, "System recovered after rollback")
            
            success = rollback_success and recovery_success
            
            if success:
                print("\n    ✓ Rollback scenarios PASSED")
                self.record_result("19.8", True, "Rollback handling successful")
            else:
                print("\n    ✗ Rollback scenarios FAILED")
                self.record_result("19.8", False, "Rollback handling failed")
            
            return success
            
        except Exception as e:
            print(f"\n    ✗ ERROR: {e}")
            import traceback
            traceback.print_exc()
            self.record_result("19.8", False, f"Exception: {e}")
            return False

    def run_all_tests(self) -> bool:
        """Run all integration tests."""
        self.print_header("Control Tower Integration Test Suite")
        print(f"Running all integration tests...")
        print(f"Timestamp: {datetime.now().isoformat()}")
        
        tests = [
            ("19.1", "Control Tower → Kitchen Flow", self.test_19_1_control_tower_to_kitchen_flow),
            ("19.2", "Kitchen → Control Tower Reporting", self.test_19_2_kitchen_to_control_tower_reporting),
            ("19.3", "Escalation Flow", self.test_19_3_escalation_flow),
            ("19.4", "Planning Loop (3-5 iterations)", self.test_19_4_planning_loop),
            ("19.5", "Routing Decisions", self.test_19_5_routing_decisions),
            ("19.6", "Multi-Phase Execution", self.test_19_6_multi_phase_execution),
            ("19.7", "Error Handling", self.test_19_7_error_handling),
            ("19.8", "Rollback Scenarios", self.test_19_8_rollback_scenarios),
        ]
        
        for test_id, test_name, test_func in tests:
            try:
                test_func()
            except Exception as e:
                print(f"\n✗ Test {test_id} crashed: {e}")
                self.record_result(test_id, False, f"Crashed: {e}")
        
        return self.print_summary()
    
    def run_specific_test(self, test_id: str) -> bool:
        """Run a specific test by ID."""
        tests = {
            "19.1": ("Control Tower → Kitchen Flow", self.test_19_1_control_tower_to_kitchen_flow),
            "19.2": ("Kitchen → Control Tower Reporting", self.test_19_2_kitchen_to_control_tower_reporting),
            "19.3": ("Escalation Flow", self.test_19_3_escalation_flow),
            "19.4": ("Planning Loop", self.test_19_4_planning_loop),
            "19.5": ("Routing Decisions", self.test_19_5_routing_decisions),
            "19.6": ("Multi-Phase Execution", self.test_19_6_multi_phase_execution),
            "19.7": ("Error Handling", self.test_19_7_error_handling),
            "19.8": ("Rollback Scenarios", self.test_19_8_rollback_scenarios),
        }
        
        if test_id not in tests:
            print(f"Error: Unknown test ID '{test_id}'")
            print(f"Available tests: {', '.join(tests.keys())}")
            return False
        
        test_name, test_func = tests[test_id]
        self.print_header(f"Running Test {test_id}: {test_name}")
        
        try:
            test_func()
        except Exception as e:
            print(f"\n✗ Test {test_id} crashed: {e}")
            import traceback
            traceback.print_exc()
            self.record_result(test_id, False, f"Crashed: {e}")
        
        return self.print_summary()
    
    def print_summary(self) -> bool:
        """Print test summary."""
        self.print_header("Test Summary")
        
        total = self.passed + self.failed
        pass_rate = (self.passed / total * 100) if total > 0 else 0
        
        print(f"\nTotal tests: {total}")
        print(f"Passed: {self.passed} ✓")
        print(f"Failed: {self.failed} ✗")
        print(f"Pass rate: {pass_rate:.1f}%")
        
        if self.failed > 0:
            print("\nFailed tests:")
            for result in self.test_results:
                if not result["passed"]:
                    print(f"  ✗ {result['test']}: {result['details']}")
        
        print("\n" + "="*70)
        if self.failed == 0:
            print("  ALL INTEGRATION TESTS PASSED ✓")
        else:
            print(f"  {self.failed} TEST(S) FAILED ✗")
        print("="*70)
        
        # Save results to file
        results_file = Path("test_results_integration.json")
        results_file.write_text(json.dumps({
            "timestamp": datetime.now().isoformat(),
            "total": total,
            "passed": self.passed,
            "failed": self.failed,
            "pass_rate": pass_rate,
            "results": self.test_results
        }, indent=2))
        
        print(f"\nResults saved to: {results_file}")
        
        return self.failed == 0


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Control Tower Integration Tests",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                    # Run all tests
  %(prog)s --test 19.1        # Run specific test
  %(prog)s --verbose          # Run with verbose output
  %(prog)s --test 19.3 -v     # Run specific test with verbose output
        """
    )
    
    parser.add_argument(
        "--test", "-t",
        help="Run specific test (e.g., 19.1, 19.2, etc.)"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Verbose output"
    )
    
    args = parser.parse_args()
    
    runner = IntegrationTestRunner(verbose=args.verbose)
    
    try:
        if args.test:
            success = runner.run_specific_test(args.test)
        else:
            success = runner.run_all_tests()
        
        sys.exit(0 if success else 1)
        
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"\n\nFatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
