"""
Integration test for execution plan generation.

Verifies that execution plans can be created and validated correctly.
"""

from controltower.execution_plans import (
    create_execution_plan,
    KitchenExecutionPlan,
    PhaseDefinition,
    StationAssignment,
    ThresholdConfig,
    EscalationConfig
)


def test_create_simple_execution_plan():
    """Test creating a simple execution plan."""
    print("\n=== Testing Simple Execution Plan Creation ===\n")
    
    # Define phases
    phases = [
        {
            "name": "Setup Environment",
            "description": "Initialize development environment",
            "station": "builder",
            "estimated_time_minutes": 5,
            "estimated_cost_dollars": 0.25,
            "success_criteria": ["Environment ready", "Dependencies installed"]
        },
        {
            "name": "Implement Feature",
            "description": "Write the core functionality",
            "station": "researcher",
            "estimated_time_minutes": 15,
            "estimated_cost_dollars": 0.75,
            "success_criteria": ["Code written", "Tests pass"],
            "dependencies": ["Setup Environment"]
        },
        {
            "name": "Documentation",
            "description": "Write documentation",
            "station": "prep_worker",
            "estimated_time_minutes": 5,
            "estimated_cost_dollars": 0.25,
            "success_criteria": ["Docs complete"],
            "dependencies": ["Implement Feature"]
        }
    ]
    
    # Define thresholds
    thresholds = {
        "max_time_minutes": 30,
        "max_cost_dollars": 2.0,
        "max_turns": 50,
        "quality_threshold": 0.85
    }
    
    # Define escalation rules
    escalation_rules = {
        "time_exceeded_action": "notify",
        "cost_exceeded_action": "abort",
        "turns_exceeded_action": "route_repair",
        "quality_failed_action": "route_repair",
        "max_extensions": 2,
        "notify_user": True
    }
    
    # Create execution plan
    plan = create_execution_plan(
        plan_id="PLAN-TEST-001",
        directive_id="DIR-TEST-001",
        goal="Implement new feature with documentation",
        phases=phases,
        thresholds=thresholds,
        escalation_rules=escalation_rules,
        success_criteria=[
            "Feature implemented",
            "Tests passing",
            "Documentation complete"
        ]
    )
    
    print(f"Plan ID: {plan.plan_id}")
    print(f"Directive ID: {plan.directive_id}")
    print(f"Goal: {plan.goal}")
    print(f"Number of phases: {len(plan.phases)}")
    print(f"Number of station assignments: {len(plan.station_assignments)}")
    
    # Validate plan
    is_valid = plan.validate()
    print(f"\nPlan validation: {'✓ PASSED' if is_valid else '✗ FAILED'}")
    
    if not is_valid:
        print("ERROR: Plan validation failed!")
        return False
    
    # Check totals
    total_time = plan.get_total_estimated_time()
    total_cost = plan.get_total_estimated_cost()
    print(f"\nTotal estimated time: {total_time} minutes")
    print(f"Total estimated cost: ${total_cost:.2f}")
    
    # Display phases
    print("\n--- Phases ---")
    for i, phase in enumerate(plan.phases, 1):
        print(f"{i}. {phase.name}")
        print(f"   Station: {phase.station}")
        print(f"   Time: {phase.estimated_time_minutes} min")
        print(f"   Cost: ${phase.estimated_cost_dollars:.2f}")
        if phase.dependencies:
            print(f"   Dependencies: {', '.join(phase.dependencies)}")
    
    # Display station assignments
    print("\n--- Station Assignments ---")
    for assignment in plan.station_assignments:
        print(f"Station: {assignment.station_name}")
        print(f"  Phases: {', '.join(assignment.phases)}")
        print(f"  Total time: {assignment.estimated_total_time_minutes} min")
        print(f"  Total cost: ${assignment.estimated_total_cost_dollars:.2f}")
    
    # Display thresholds
    print("\n--- Thresholds ---")
    print(f"Max time: {plan.thresholds.max_time_minutes} minutes")
    print(f"Max cost: ${plan.thresholds.max_cost_dollars:.2f}")
    print(f"Max turns: {plan.thresholds.max_turns}")
    print(f"Quality threshold: {plan.thresholds.quality_threshold}")
    
    # Display escalation rules
    print("\n--- Escalation Rules ---")
    print(f"Time exceeded: {plan.escalation_rules.time_exceeded_action}")
    print(f"Cost exceeded: {plan.escalation_rules.cost_exceeded_action}")
    print(f"Turns exceeded: {plan.escalation_rules.turns_exceeded_action}")
    print(f"Quality failed: {plan.escalation_rules.quality_failed_action}")
    print(f"Max extensions: {plan.escalation_rules.max_extensions}")
    
    # Convert to JSON
    print("\n--- JSON Representation ---")
    json_str = plan.to_json()
    print(f"JSON length: {len(json_str)} characters")
    print("First 200 characters:")
    print(json_str[:200] + "...")
    
    print("\n✓ Integration test PASSED!")
    return True


def test_complex_execution_plan():
    """Test creating a complex execution plan with multiple stations."""
    print("\n=== Testing Complex Execution Plan Creation ===\n")
    
    # Create plan manually
    phases = [
        PhaseDefinition(
            name="Database Schema",
            description="Design and create database schema",
            station="builder",
            estimated_time_minutes=10,
            estimated_cost_dollars=0.50,
            success_criteria=["Schema designed", "Tables created"]
        ),
        PhaseDefinition(
            name="API Endpoints",
            description="Implement REST API endpoints",
            station="researcher",
            estimated_time_minutes=20,
            estimated_cost_dollars=1.00,
            success_criteria=["Endpoints implemented", "Routes configured"],
            dependencies=["Database Schema"]
        ),
        PhaseDefinition(
            name="Authentication",
            description="Add authentication middleware",
            station="researcher",
            estimated_time_minutes=15,
            estimated_cost_dollars=0.75,
            success_criteria=["Auth working", "Tokens validated"],
            dependencies=["API Endpoints"]
        ),
        PhaseDefinition(
            name="Unit Tests",
            description="Write comprehensive unit tests",
            station="integrator",
            estimated_time_minutes=10,
            estimated_cost_dollars=0.50,
            success_criteria=["Tests written", "Coverage > 80%"],
            dependencies=["Authentication"]
        )
    ]
    
    # Create station assignments
    assignments = [
        StationAssignment(
            station_name="builder",
            phases=["Database Schema"],
            estimated_total_time_minutes=10,
            estimated_total_cost_dollars=0.50,
            priority="high"
        ),
        StationAssignment(
            station_name="researcher",
            phases=["API Endpoints", "Authentication"],
            estimated_total_time_minutes=35,
            estimated_total_cost_dollars=1.75,
            priority="high"
        ),
        StationAssignment(
            station_name="integrator",
            phases=["Unit Tests"],
            estimated_total_time_minutes=10,
            estimated_total_cost_dollars=0.50,
            priority="normal"
        )
    ]
    
    thresholds = ThresholdConfig(
        max_time_minutes=60,
        max_cost_dollars=5.0,
        max_turns=100,
        quality_threshold=0.9
    )
    
    escalation_rules = EscalationConfig(
        time_exceeded_action="extend",
        cost_exceeded_action="notify",
        turns_exceeded_action="route_repair",
        quality_failed_action="abort",
        max_extensions=3,
        notify_user=True
    )
    
    plan = KitchenExecutionPlan(
        plan_id="PLAN-COMPLEX-001",
        directive_id="DIR-COMPLEX-001",
        goal="Build authenticated REST API with tests",
        phases=phases,
        station_assignments=assignments,
        thresholds=thresholds,
        escalation_rules=escalation_rules,
        success_criteria=[
            "API fully functional",
            "Authentication working",
            "All tests passing",
            "Code coverage > 80%"
        ]
    )
    
    print(f"Plan ID: {plan.plan_id}")
    print(f"Number of phases: {len(plan.phases)}")
    print(f"Number of stations: {len(plan.station_assignments)}")
    
    # Validate
    is_valid = plan.validate()
    print(f"\nPlan validation: {'✓ PASSED' if is_valid else '✗ FAILED'}")
    
    if not is_valid:
        print("ERROR: Complex plan validation failed!")
        return False
    
    # Test helper methods
    print("\n--- Testing Helper Methods ---")
    
    # Get phase by name
    auth_phase = plan.get_phase_by_name("Authentication")
    print(f"Found phase 'Authentication': {auth_phase is not None}")
    if auth_phase:
        print(f"  Dependencies: {auth_phase.dependencies}")
    
    # Get phases for station
    saucier_phases = plan.get_phases_for_station("researcher")
    print(f"Researcher station has {len(saucier_phases)} phases")
    
    # Totals
    print(f"Total time: {plan.get_total_estimated_time()} minutes")
    print(f"Total cost: ${plan.get_total_estimated_cost():.2f}")
    
    print("\n✓ Complex integration test PASSED!")
    return True


if __name__ == "__main__":
    print("=" * 60)
    print("EXECUTION PLAN INTEGRATION TESTS")
    print("=" * 60)
    
    success = True
    
    # Run tests
    if not test_create_simple_execution_plan():
        success = False
    
    if not test_complex_execution_plan():
        success = False
    
    print("\n" + "=" * 60)
    if success:
        print("✓ ALL INTEGRATION TESTS PASSED!")
    else:
        print("✗ SOME TESTS FAILED!")
    print("=" * 60)
