#!/usr/bin/env python3
"""
Integration tests for Control Tower

Tests the full workflow:
1. Create execution plan (Planner)
2. Review plan (Coordinator)
3. Route work (Router)
4. Generate execution plan (ExecutionPlans)
5. Monitor for escalations (Escalation)

These tests verify that all Control Tower modules work together correctly.
"""

import json
import pytest
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta

# Add parent directory to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from planner import (
    ExecutionPlan,
    create_plan,
    review_plan,
    fire_plan,
    MIN_ITERATIONS,
)
from coordinator import Coordinator, ReviewDecision
from router import WorkRouter, Priority
from execution_plans import (
    FactoryExecutionPlan,
    PhaseDefinition,
    StationAssignment,
    ThresholdConfig,
    EscalationConfig,
    create_execution_plan,
)
from escalation import EscalationEngine, EscalationType


# ─────────────────────────────────────────────────────────────────────────────
# FIXTURES
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def temp_dirs(tmp_path):
    """Create temporary directories for all modules."""
    controltower_root = tmp_path / "controltower"
    controltower_root.mkdir(parents=True, exist_ok=True)
    
    plans_dir = controltower_root / "plans"
    plans_dir.mkdir(parents=True, exist_ok=True)
    
    config_dir = controltower_root / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    
    factory_root = tmp_path / "factory"
    factory_root.mkdir(parents=True, exist_ok=True)
    
    factory_config_dir = factory_root / "config"
    factory_config_dir.mkdir(parents=True, exist_ok=True)
    
    # Create test configs
    buildings = {
        "factory": {
            "capabilities": ["implement", "build", "create"],
            "stations": ["builder", "researcher", "verifier"],
            "accepts_execution_plans": True
        },
        "testtrack": {
            "capabilities": ["test", "verify"],
            "accepts_execution_plans": False
        }
    }
    
    routing_rules = {
        "patterns": [
            {
                "pattern": "implement|build|create",
                "building": "factory",
                "confidence": 0.9
            }
        ],
        "default_building": "factory"
    }
    
    priorities = {
        "levels": {
            "P0": {"name": "FIRE"},
            "P1": {"name": "Urgent"},
            "P2": {"name": "Normal"},
            "P3": {"name": "Background"}
        },
        "default": "P2",
        "keywords": {
            "P0": ["fire", "emergency"],
            "P1": ["urgent"],
            "P3": ["low priority"]
        }
    }
    
    stations = {
        "stations": {
            "builder": {"description": "Core implementation"},
            "researcher": {"description": "Integration"},
            "verifier": {"description": "Testing"}
        },
        "routing_rules": [
            {
                "pattern": "implement|build",
                "station": "builder"
            }
        ]
    }
    
    escalation_config = {
        "rules": [
            {
                "trigger": "time_exceeded",
                "threshold": 10,
                "action": "spawn_helper",
                "params": {}
            }
        ],
        "defaults": {},
        "action_configs": {}
    }
    
    # Write configs
    (config_dir / "buildings.json").write_text(json.dumps(buildings))
    (config_dir / "routing_rules.json").write_text(json.dumps(routing_rules))
    (config_dir / "priorities.json").write_text(json.dumps(priorities))
    (factory_config_dir / "stations.json").write_text(json.dumps(stations))
    (config_dir / "escalation.json").write_text(json.dumps(escalation_config))
    
    return {
        "controltower_root": controltower_root,
        "plans_dir": plans_dir,
        "config_dir": config_dir,
        "factory_root": factory_root,
        "factory_config_dir": factory_config_dir,
    }


@pytest.fixture
def integrated_system(temp_dirs):
    """Create integrated system with all components."""
    # Patch module-level paths
    import planner
    import router
    import escalation
    
    # Save original values
    original_plans_dir = planner.PLANS_DIR
    original_controltower_root = router.CONTROLTOWER_ROOT
    original_config_dir = router.CONFIG_DIR
    original_factory_config_dir = router.FACTORY_CONFIG_DIR
    original_escalation_controltower_root = escalation.CONTROLTOWER_ROOT
    original_escalation_config_dir = escalation.CONFIG_DIR
    original_escalation_factory_root = escalation.FACTORY_ROOT
    original_escalation_log = escalation.ESCALATION_LOG
    original_escalations_dir = escalation.ESCALATIONS_DIR
    
    # Apply patches
    planner.PLANS_DIR = temp_dirs["plans_dir"]
    router.CONTROLTOWER_ROOT = temp_dirs["controltower_root"]
    router.CONFIG_DIR = temp_dirs["config_dir"]
    router.FACTORY_CONFIG_DIR = temp_dirs["factory_config_dir"]
    escalation.CONTROLTOWER_ROOT = temp_dirs["controltower_root"]
    escalation.CONFIG_DIR = temp_dirs["config_dir"]
    escalation.FACTORY_ROOT = temp_dirs["factory_root"]
    escalation.ESCALATION_LOG = temp_dirs["controltower_root"] / "escalation.jsonl"
    escalation.ESCALATIONS_DIR = temp_dirs["controltower_root"] / "escalations"
    
    system = {
        "coordinator": Coordinator(),
        "router": WorkRouter(),
        "escalation_engine": EscalationEngine(),
    }
    
    yield system
    
    # Restore original values
    planner.PLANS_DIR = original_plans_dir
    router.CONTROLTOWER_ROOT = original_controltower_root
    router.CONFIG_DIR = original_config_dir
    router.FACTORY_CONFIG_DIR = original_factory_config_dir
    escalation.CONTROLTOWER_ROOT = original_escalation_controltower_root
    escalation.CONFIG_DIR = original_escalation_config_dir
    escalation.FACTORY_ROOT = original_escalation_factory_root
    escalation.ESCALATION_LOG = original_escalation_log
    escalation.ESCALATIONS_DIR = original_escalations_dir


# ─────────────────────────────────────────────────────────────────────────────
# FULL WORKFLOW TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_full_directive_workflow(temp_dirs, integrated_system):
    """Test complete workflow from directive to execution plan."""
    coordinator = integrated_system["coordinator"]
    router = integrated_system["router"]
    
    # Step 1: Create initial plan
    plan = create_plan(
        directive="Implement user authentication with OAuth",
        restaurant="my-app",
        cuisine="python"
    )
    
    assert plan.id is not None
    assert plan.directive == "Implement user authentication with OAuth"
    
    # Step 2: First iteration - draft plan
    plan.goal = "Add OAuth authentication using standard library"
    plan.constraints = ["Use existing user table", "Support Google OAuth"]
    plan.phases = [
        {"name": "Setup", "description": "Configure OAuth"},
        {"name": "Implement", "description": "Build auth logic"},
        {"name": "Test", "description": "Verify authentication"},
    ]
    plan.stations_needed = ["builder", "verifier"]
    plan.add_iteration(["Initial draft created"])
    
    # Step 3: Review - needs more iterations
    review1 = coordinator.review_plan(plan)
    assert review1.decision == ReviewDecision.ITERATE
    assert review1.estimated_iterations_remaining > 0
    
    # Step 4: Second iteration - refine
    plan.constraints.append("Handle token refresh")
    plan.add_iteration(["Added token refresh requirement"])
    
    # Step 5: Third iteration - finalize
    plan.phases.append({"name": "Document", "description": "Add API docs"})
    plan.add_iteration(["Added documentation phase"])
    
    # Step 6: Review - should approve after MIN_ITERATIONS
    review2 = coordinator.review_plan(plan)
    assert review2.decision == ReviewDecision.APPROVE
    
    # Step 7: Route the work
    routing = router.route_work(plan.directive)
    assert routing.primary_building == "factory"
    assert routing.primary_station == "builder"
    
    # Step 8: Coordinate stations
    station_assignments = coordinator.coordinate_stations(plan)
    assert len(station_assignments) > 0
    assert all("station" in a for a in station_assignments)
    
    # Step 9: Allocate resources
    resources = coordinator.allocate_resources(plan)
    assert resources["estimated_time_minutes"] > 0
    assert resources["estimated_cost_dollars"] > 0
    
    # Step 10: Generate execution plan
    factory_plan = create_execution_plan(
        plan_id=plan.id,
        directive_id="DIR-001",
        goal=plan.goal,
        phases=[
            {
                "name": phase["name"],
                "description": phase["description"],
                "station": "builder",
                "estimated_time_minutes": 10,
                "estimated_cost_dollars": 0.5,
                "success_criteria": ["Complete"]
            }
            for phase in plan.phases
        ],
        thresholds={
            "max_time_minutes": 30,
            "max_cost_dollars": 5.0,
            "max_turns": 100
        },
        escalation_rules={},
        success_criteria=["All phases complete"]
    )
    
    assert factory_plan.validate()
    assert factory_plan.plan_id == plan.id
    
    # Step 11: Fire the plan
    fired = fire_plan(plan)
    assert fired == True


def test_planning_iteration_loop(temp_dirs, integrated_system):
    """Test the 3-5 iteration planning loop."""
    coordinator = integrated_system["coordinator"]
    
    plan = create_plan(
        directive="Build REST API",
        restaurant="api-service",
        cuisine="python"
    )
    
    # Iteration 1
    plan.goal = "Create REST API"
    plan.phases = [{"name": "Setup", "description": "Initialize"}]
    plan.stations_needed = ["builder"]
    plan.add_iteration(["Initial draft"])
    
    review = coordinator.review_plan(plan)
    assert review.decision == ReviewDecision.ITERATE
    
    # Iteration 2
    plan.phases.append({"name": "Implement", "description": "Build endpoints"})
    plan.add_iteration(["Added implementation phase"])
    
    review = coordinator.review_plan(plan)
    assert review.decision == ReviewDecision.ITERATE
    
    # Iteration 3 - should approve
    plan.phases.append({"name": "Test", "description": "Verify API"})
    plan.add_iteration(["Added testing phase"])
    
    review = coordinator.review_plan(plan)
    assert review.decision == ReviewDecision.APPROVE
    assert plan.can_execute()


def test_routing_integration(temp_dirs, integrated_system):
    """Test routing integration with coordinator."""
    coordinator = integrated_system["coordinator"]
    router = integrated_system["router"]
    
    # Create plan
    plan = create_plan(
        directive="Implement and test authentication",
        restaurant="app",
        cuisine="python"
    )
    
    plan.goal = "Add authentication with tests"
    plan.phases = [
        {"name": "Implement", "description": "Build auth"},
        {"name": "Test", "description": "Verify auth"},
    ]
    plan.stations_needed = ["builder", "verifier"]
    
    # Add iterations
    for i in range(MIN_ITERATIONS):
        plan.add_iteration([f"Iteration {i+1}"])
    
    # Route work
    routing = router.route_work(plan.directive)
    assert routing.primary_building == "factory"
    
    # Coordinate buildings
    buildings = coordinator.coordinate_buildings(plan)
    assert buildings["primary_building"] == "factory"
    assert "testtrack" in buildings["supporting_buildings"]
    
    # Coordinate stations
    stations = coordinator.coordinate_stations(plan)
    assert len(stations) == 2
    assert any(s["station"] == "builder" for s in stations)
    assert any(s["station"] == "verifier" for s in stations)


def test_execution_plan_generation(temp_dirs, integrated_system):
    """Test generating execution plans from planning loop."""
    coordinator = integrated_system["coordinator"]
    
    # Create and approve plan
    plan = create_plan(
        directive="Implement feature X",
        restaurant="app",
        cuisine="python"
    )
    
    plan.goal = "Add feature X with proper testing"
    plan.phases = [
        {"name": "Design", "description": "Plan architecture"},
        {"name": "Implement", "description": "Build feature"},
        {"name": "Test", "description": "Verify feature"},
    ]
    plan.stations_needed = ["researcher", "builder", "verifier"]
    
    for i in range(MIN_ITERATIONS):
        plan.add_iteration([f"Iteration {i+1}"])
    
    # Allocate resources
    resources = coordinator.allocate_resources(plan)
    
    # Generate execution plan
    factory_plan = create_execution_plan(
        plan_id=plan.id,
        directive_id="DIR-001",
        goal=plan.goal,
        phases=[
            {
                "name": phase["name"],
                "description": phase["description"],
                "station": "builder",
                "estimated_time_minutes": resources["resource_breakdown"][i]["estimated_time_minutes"],
                "estimated_cost_dollars": resources["resource_breakdown"][i]["estimated_cost_dollars"],
                "success_criteria": ["Complete"]
            }
            for i, phase in enumerate(plan.phases)
        ],
        thresholds={
            "max_time_minutes": resources["estimated_time_minutes"] * 2,
            "max_cost_dollars": resources["estimated_cost_dollars"] * 2,
            "max_turns": 100
        },
        escalation_rules={},
        success_criteria=["All phases complete"]
    )
    
    assert factory_plan.validate()
    assert len(factory_plan.phases) == 3
    assert len(factory_plan.station_assignments) > 0


def test_escalation_monitoring(temp_dirs, integrated_system):
    """Test escalation monitoring during execution."""
    escalation_engine = integrated_system["escalation_engine"]
    
    # Create a ticket that exceeds time threshold
    ticket = {
        "id": "TICKET-001",
        "description": "Test ticket",
        "station": "builder",
        "status": "active",
        "started_at": (datetime.now() - timedelta(minutes=15)).isoformat(),
        "turns": 5,
        "cost": 0.10,
        "retries": 0,
    }
    
    # Check for escalations
    escalations = escalation_engine.check_ticket(ticket)
    
    assert len(escalations) > 0
    assert any(e.escalation_type == EscalationType.TIME_EXCEEDED for e in escalations)


# ─────────────────────────────────────────────────────────────────────────────
# MULTI-BUILDING COORDINATION TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_multi_building_coordination(temp_dirs, integrated_system):
    """Test coordination across multiple buildings."""
    coordinator = integrated_system["coordinator"]
    
    plan = create_plan(
        directive="Research, implement, and test new feature",
        restaurant="app",
        cuisine="python"
    )
    
    plan.goal = "Complete feature with research and testing"
    plan.phases = [
        {"name": "Research", "description": "Study best practices"},
        {"name": "Implement", "description": "Build feature"},
        {"name": "Test", "description": "Verify feature"},
        {"name": "Debug", "description": "Fix issues"},
    ]
    plan.stations_needed = ["researcher", "builder", "verifier"]
    
    for i in range(MIN_ITERATIONS):
        plan.add_iteration([f"Iteration {i+1}"])
    
    # Coordinate buildings
    buildings = coordinator.coordinate_buildings(plan)
    
    assert buildings["primary_building"] == "factory"
    assert "library" in buildings["supporting_buildings"]  # Research
    assert "testtrack" in buildings["supporting_buildings"]  # Test
    assert "repairshop" in buildings["supporting_buildings"]  # Debug
    assert buildings["total_buildings"] >= 3


def test_priority_routing(temp_dirs, integrated_system):
    """Test priority-based routing."""
    router = integrated_system["router"]
    
    # P0 - FIRE
    routing_p0 = router.route_work("FIRE: system is down!", {"priority": "P0"})
    assert routing_p0.priority == Priority.P0
    
    # P1 - Urgent
    routing_p1 = router.route_work("urgent: need this asap")
    assert routing_p1.priority == Priority.P1
    
    # P2 - Normal
    routing_p2 = router.route_work("implement feature")
    assert routing_p2.priority == Priority.P2
    
    # P3 - Background
    routing_p3 = router.route_work("low priority cleanup")
    assert routing_p3.priority == Priority.P3


# ─────────────────────────────────────────────────────────────────────────────
# ERROR HANDLING TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_plan_rejection_workflow(temp_dirs, integrated_system):
    """Test workflow when plan is rejected."""
    coordinator = integrated_system["coordinator"]
    
    plan = create_plan(
        directive="Vague request",
        restaurant="app",
        cuisine="python"
    )
    
    # Create incomplete plan
    plan.goal = "Do something"  # Too vague
    plan.phases = []  # No phases
    plan.stations_needed = []
    
    for i in range(MIN_ITERATIONS):
        plan.add_iteration([f"Iteration {i+1}"])
    
    # Review should suggest improvements
    review = coordinator.review_plan(plan)
    
    # Even at MIN_ITERATIONS, should iterate due to missing content
    assert review.decision == ReviewDecision.ITERATE
    assert len(review.suggestions) > 0


def test_invalid_execution_plan(temp_dirs):
    """Test handling of invalid execution plans."""
    # Create plan with invalid dependencies
    factory_plan = create_execution_plan(
        plan_id="PLAN-001",
        directive_id="DIR-001",
        goal="Test",
        phases=[
            {
                "name": "Phase 1",
                "description": "First",
                "station": "builder",
                "estimated_time_minutes": 10,
                "estimated_cost_dollars": 0.5,
                "success_criteria": ["Done"],
                "dependencies": ["Nonexistent Phase"]
            }
        ],
        thresholds={
            "max_time_minutes": 30,
            "max_cost_dollars": 5.0,
            "max_turns": 100
        },
        escalation_rules={},
        success_criteria=["Complete"]
    )
    
    # Validation should fail due to invalid dependency
    assert not factory_plan.validate()


def test_escalation_cooldown(temp_dirs, integrated_system):
    """Test that escalation cooldown prevents spam."""
    escalation_engine = integrated_system["escalation_engine"]
    
    ticket = {
        "id": "TICKET-001",
        "started_at": (datetime.now() - timedelta(minutes=15)).isoformat(),
        "cost": 0.10,
        "turns": 5,
        "retries": 0,
        "station": "builder"
    }
    
    # First check triggers escalation
    escalations1 = escalation_engine.check_ticket(ticket)
    assert len(escalations1) > 0
    
    # Second check immediately after should not trigger (cooldown)
    escalations2 = escalation_engine.check_ticket(ticket)
    assert len(escalations2) == 0


# ─────────────────────────────────────────────────────────────────────────────
# PERFORMANCE TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_planning_loop_performance(temp_dirs, integrated_system):
    """Test that planning loop completes in reasonable time."""
    import time
    
    coordinator = integrated_system["coordinator"]
    
    start_time = time.time()
    
    plan = create_plan(
        directive="Implement complex feature",
        restaurant="app",
        cuisine="python"
    )
    
    plan.goal = "Build comprehensive feature"
    plan.phases = [
        {"name": f"Phase {i}", "description": f"Phase {i} work"}
        for i in range(10)
    ]
    plan.stations_needed = ["builder", "researcher"]
    
    for i in range(MIN_ITERATIONS):
        plan.add_iteration([f"Iteration {i+1}"])
        coordinator.review_plan(plan)
    
    elapsed = time.time() - start_time
    
    # Should complete in under 1 second
    assert elapsed < 1.0


def test_routing_performance(temp_dirs, integrated_system):
    """Test that routing decisions are fast."""
    import time
    
    router = integrated_system["router"]
    
    start_time = time.time()
    
    # Make 100 routing decisions
    for i in range(100):
        router.route_work(f"implement feature {i}")
    
    elapsed = time.time() - start_time
    
    # Should complete 100 routings in under 1 second
    assert elapsed < 1.0


# ─────────────────────────────────────────────────────────────────────────────
# CONSISTENCY TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_routing_consistency(temp_dirs, integrated_system):
    """Test that routing is consistent for same input."""
    router = integrated_system["router"]
    
    description = "implement authentication feature"
    
    routing1 = router.route_work(description)
    routing2 = router.route_work(description)
    
    assert routing1.primary_building == routing2.primary_building
    assert routing1.primary_station == routing2.primary_station
    assert routing1.priority == routing2.priority


def test_plan_serialization_roundtrip(temp_dirs):
    """Test that plans can be serialized and deserialized."""
    plan = create_plan(
        directive="Test directive",
        restaurant="app",
        cuisine="python"
    )
    
    plan.goal = "Test goal"
    plan.phases = [{"name": "Phase 1", "description": "Test"}]
    plan.stations_needed = ["builder"]
    plan.add_iteration(["Test iteration"])
    
    # Serialize
    plan_dict = plan.to_dict()
    
    # Deserialize
    restored_plan = ExecutionPlan.from_dict(plan_dict)
    
    assert restored_plan.id == plan.id
    assert restored_plan.directive == plan.directive
    assert restored_plan.goal == plan.goal
    assert restored_plan.current_iteration == plan.current_iteration


# ─────────────────────────────────────────────────────────────────────────────
# EDGE CASES
# ─────────────────────────────────────────────────────────────────────────────

def test_empty_directive(temp_dirs, integrated_system):
    """Test handling of empty directive."""
    router = integrated_system["router"]
    
    routing = router.route_work("")
    
    # Should still route (to default)
    assert routing.primary_building is not None


def test_very_long_directive(temp_dirs, integrated_system):
    """Test handling of very long directive."""
    router = integrated_system["router"]
    
    long_directive = "implement " + "feature " * 100
    routing = router.route_work(long_directive)
    
    assert routing.primary_building == "factory"
    assert routing.estimated_complexity == "complex"


def test_max_iterations_boundary(temp_dirs, integrated_system):
    """Test behavior at MAX_ITERATIONS boundary."""
    coordinator = integrated_system["coordinator"]
    
    plan = create_plan(
        directive="Test",
        restaurant="app",
        cuisine="python"
    )
    
    plan.goal = "Short"  # Intentionally incomplete
    plan.phases = []
    plan.stations_needed = []
    
    # Add MAX_ITERATIONS
    from planner import MAX_ITERATIONS
    for i in range(MAX_ITERATIONS):
        plan.add_iteration([f"Iteration {i+1}"])
    
    # Should approve at max iterations even if incomplete
    review = coordinator.review_plan(plan)
    assert review.decision == ReviewDecision.APPROVE
    assert "with notes" in review.reason.lower()


# ─────────────────────────────────────────────────────────────────────────────
# RUN TESTS
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
