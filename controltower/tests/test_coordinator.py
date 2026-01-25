#!/usr/bin/env python3
"""
Unit tests for Control Tower Coordinator

Tests coordinator logic moved from Factory supervisor.
"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock

# Add parent directory to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from coordinator import Coordinator, CoordinatorReview, ReviewDecision, get_coordinator
from planner import ExecutionPlan, create_plan


# ─────────────────────────────────────────────────────────────────────────────
# FIXTURES
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def coordinator():
    """Create a fresh coordinator instance."""
    return Coordinator()


@pytest.fixture
def basic_plan():
    """Create a basic execution plan for testing."""
    plan = create_plan(
        directive="Implement user authentication",
        restaurant="my-app",
        cuisine="python"
    )
    plan.goal = "Add OAuth authentication using standard library"
    plan.phases = [
        {"name": "Setup", "description": "Configure authentication"},
        {"name": "Implement", "description": "Build auth logic"},
        {"name": "Test", "description": "Verify authentication works"},
    ]
    plan.stations_needed = ["builder", "verifier"]
    return plan


@pytest.fixture
def minimal_plan():
    """Create a minimal plan with few iterations."""
    plan = create_plan(
        directive="Simple task",
        restaurant="test-app",
        cuisine="python"
    )
    plan.current_iteration = 1
    return plan


@pytest.fixture
def complete_plan():
    """Create a complete plan ready for approval."""
    plan = create_plan(
        directive="Complete feature",
        restaurant="prod-app",
        cuisine="python"
    )
    plan.current_iteration = 3
    plan.goal = "Implement comprehensive authentication system with OAuth support"
    plan.phases = [
        {"name": "Research", "description": "Research OAuth providers"},
        {"name": "Setup", "description": "Configure OAuth"},
        {"name": "Implement", "description": "Build authentication"},
        {"name": "Test", "description": "Verify functionality"},
    ]
    plan.stations_needed = ["researcher", "builder", "verifier"]
    return plan


# ─────────────────────────────────────────────────────────────────────────────
# PLAN REVIEW TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_review_plan_needs_more_iterations(coordinator, minimal_plan):
    """Test that plans with < 3 iterations need more work."""
    review = coordinator.review_plan(minimal_plan)
    
    assert review.decision == ReviewDecision.ITERATE
    assert "more planning iterations" in review.reason.lower()
    assert review.estimated_iterations_remaining > 0


def test_review_plan_missing_goal(coordinator, basic_plan):
    """Test that plans without proper goals need iteration."""
    basic_plan.current_iteration = 3
    basic_plan.goal = "Short"  # Too short
    
    review = coordinator.review_plan(basic_plan)
    
    assert review.decision == ReviewDecision.ITERATE
    assert "Goal could be more detailed" in review.suggestions


def test_review_plan_missing_phases(coordinator, basic_plan):
    """Test that plans without phases need iteration."""
    basic_plan.current_iteration = 3
    basic_plan.phases = []
    
    review = coordinator.review_plan(basic_plan)
    
    assert review.decision == ReviewDecision.ITERATE
    assert "Plan needs concrete phases" in review.suggestions


def test_review_plan_missing_stations(coordinator, basic_plan):
    """Test that plans without stations get suggestion."""
    basic_plan.current_iteration = 3
    basic_plan.stations_needed = []
    
    review = coordinator.review_plan(basic_plan)
    
    assert review.decision == ReviewDecision.ITERATE
    assert "stations are needed" in review.suggestions[0].lower()


def test_review_plan_approve_complete(coordinator, complete_plan):
    """Test that complete plans get approved."""
    review = coordinator.review_plan(complete_plan)
    
    assert review.decision == ReviewDecision.APPROVE
    assert "quality standards" in review.reason.lower()
    assert review.estimated_iterations_remaining == 0
    assert len(review.suggestions) == 0


def test_review_plan_approve_at_max_iterations(coordinator, basic_plan):
    """Test that plans at max iterations get approved with notes."""
    basic_plan.current_iteration = 5  # MAX_ITERATIONS
    basic_plan.goal = "Short"  # Still has issues
    
    review = coordinator.review_plan(basic_plan)
    
    assert review.decision == ReviewDecision.APPROVE
    assert "with notes" in review.reason.lower()
    assert len(review.suggestions) > 0  # Has suggestions but still approved


def test_review_plan_stations_to_involve(coordinator, complete_plan):
    """Test that approved plans include stations to involve."""
    review = coordinator.review_plan(complete_plan)
    
    assert review.decision == ReviewDecision.APPROVE
    assert review.stations_to_involve == complete_plan.stations_needed


# ─────────────────────────────────────────────────────────────────────────────
# OUTPUT REVIEW TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_review_output_with_errors(coordinator):
    """Test that outputs with errors need refire."""
    output = {"errors": ["Error 1", "Error 2"]}
    review = coordinator.review_output(output, "builder")
    
    assert review.decision == ReviewDecision.REFIRE
    assert "errors" in review.reason.lower()
    assert "builder" in review.stations_to_involve
    assert review.estimated_iterations_remaining == 1


def test_review_output_success(coordinator):
    """Test that clean outputs get approved."""
    output = {"result": "success", "data": "some data"}
    review = coordinator.review_output(output, "builder")
    
    assert review.decision == ReviewDecision.APPROVE
    assert "quality inspection" in review.reason.lower()
    assert len(review.stations_to_involve) == 0
    assert review.estimated_iterations_remaining == 0


def test_review_output_empty(coordinator):
    """Test that empty outputs get approved (no errors)."""
    output = {}
    review = coordinator.review_output(output, "researcher")
    
    assert review.decision == ReviewDecision.APPROVE


# ─────────────────────────────────────────────────────────────────────────────
# STATION COORDINATION TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_coordinate_stations_basic(coordinator, basic_plan):
    """Test basic station coordination."""
    basic_plan.current_iteration = 3
    assignments = coordinator.coordinate_stations(basic_plan)
    
    assert len(assignments) == len(basic_plan.phases)
    assert all("phase" in a for a in assignments)
    assert all("name" in a for a in assignments)
    assert all("station" in a for a in assignments)
    assert all("heat" in a for a in assignments)


def test_coordinate_stations_heat_level(coordinator, basic_plan):
    """Test station coordination with custom heat level."""
    basic_plan.current_iteration = 3
    assignments = coordinator.coordinate_stations(basic_plan, heat="high")
    
    assert all(a["heat"] == "high" for a in assignments)


def test_coordinate_stations_test_phase(coordinator):
    """Test that test phases route to dishwasher."""
    plan = create_plan("test task", "app", "python")
    plan.phases = [{"name": "Test", "description": "Verify functionality"}]
    
    assignments = coordinator.coordinate_stations(plan)
    
    assert assignments[0]["station"] == "verifier"


def test_coordinate_stations_research_phase(coordinator):
    """Test that research phases route to researcher station."""
    plan = create_plan("research task", "app", "python")
    plan.phases = [{"name": "Research", "description": "Find best practices"}]

    assignments = coordinator.coordinate_stations(plan)

    assert assignments[0]["station"] == "researcher"


def test_coordinate_stations_plan_phase(coordinator):
    """Test that planning phases route to coordinator station."""
    plan = create_plan("planning task", "app", "python")
    plan.phases = [{"name": "Design", "description": "Plan the architecture"}]

    assignments = coordinator.coordinate_stations(plan)

    assert assignments[0]["station"] == "coordinator"


def test_coordinate_stations_default_builder(coordinator):
    """Test that unknown phases default to builder station."""
    plan = create_plan("implement task", "app", "python")
    plan.phases = [{"name": "Build", "description": "Implement feature"}]

    assignments = coordinator.coordinate_stations(plan)

    assert assignments[0]["station"] == "builder"


# ─────────────────────────────────────────────────────────────────────────────
# BUILDING COORDINATION TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_coordinate_buildings_factory_only(coordinator, basic_plan):
    """Test coordination when only factory is needed."""
    basic_plan.phases = [
        {"name": "Implement", "description": "Build the feature"}
    ]
    
    result = coordinator.coordinate_buildings(basic_plan)
    
    assert result["primary_building"] == "factory"
    assert len(result["supporting_buildings"]) == 0
    assert result["total_buildings"] == 1


def test_coordinate_buildings_with_testtrack(coordinator, basic_plan):
    """Test coordination when test track is needed."""
    basic_plan.phases = [
        {"name": "Implement", "description": "Build feature"},
        {"name": "Test", "description": "Verify functionality"},
    ]
    
    result = coordinator.coordinate_buildings(basic_plan)
    
    assert result["primary_building"] == "factory"
    assert "testtrack" in result["supporting_buildings"]
    assert "Test Track" in " ".join(result["coordination_notes"])


def test_coordinate_buildings_with_repairshop(coordinator, basic_plan):
    """Test coordination when repair shop is needed."""
    basic_plan.phases = [
        {"name": "Debug", "description": "Fix the broken feature"}
    ]
    
    result = coordinator.coordinate_buildings(basic_plan)
    
    assert "repairshop" in result["supporting_buildings"]
    assert "Repair Shop" in " ".join(result["coordination_notes"])


def test_coordinate_buildings_with_library(coordinator, basic_plan):
    """Test coordination when library is needed."""
    basic_plan.phases = [
        {"name": "Research", "description": "Study best practices"}
    ]
    
    result = coordinator.coordinate_buildings(basic_plan)
    
    assert "library" in result["supporting_buildings"]
    assert "Library" in " ".join(result["coordination_notes"])


def test_coordinate_buildings_multiple_supporting(coordinator, basic_plan):
    """Test coordination with multiple supporting buildings."""
    basic_plan.phases = [
        {"name": "Research", "description": "Study patterns"},
        {"name": "Implement", "description": "Build feature"},
        {"name": "Test", "description": "Verify works"},
        {"name": "Debug", "description": "Fix issues"},
    ]
    
    result = coordinator.coordinate_buildings(basic_plan)
    
    assert result["primary_building"] == "factory"
    assert "testtrack" in result["supporting_buildings"]
    assert "library" in result["supporting_buildings"]
    assert "repairshop" in result["supporting_buildings"]
    assert result["total_buildings"] == 4


def test_coordinate_buildings_no_duplicates(coordinator, basic_plan):
    """Test that duplicate buildings aren't added."""
    basic_plan.phases = [
        {"name": "Test 1", "description": "Verify part 1"},
        {"name": "Test 2", "description": "Verify part 2"},
    ]
    
    result = coordinator.coordinate_buildings(basic_plan)
    
    # Should only have testtrack once
    assert result["supporting_buildings"].count("testtrack") == 1


# ─────────────────────────────────────────────────────────────────────────────
# RESOURCE ALLOCATION TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_allocate_resources_basic(coordinator, basic_plan):
    """Test basic resource allocation."""
    result = coordinator.allocate_resources(basic_plan)
    
    assert "estimated_time_minutes" in result
    assert "estimated_cost_dollars" in result
    assert "estimated_tokens" in result
    assert "resource_breakdown" in result
    assert result["estimated_time_minutes"] > 0
    assert result["estimated_cost_dollars"] > 0
    assert result["estimated_tokens"] > 0


def test_allocate_resources_breakdown(coordinator, basic_plan):
    """Test resource breakdown per phase."""
    result = coordinator.allocate_resources(basic_plan)
    
    breakdown = result["resource_breakdown"]
    assert len(breakdown) == len(basic_plan.phases)
    
    for item in breakdown:
        assert "phase" in item
        assert "name" in item
        assert "estimated_time_minutes" in item
        assert "estimated_cost_dollars" in item
        assert "estimated_tokens" in item


def test_allocate_resources_complex_phase(coordinator):
    """Test that complex phases get higher estimates."""
    plan = create_plan("complex task", "app", "python")
    plan.phases = [
        {"name": "Complex", "description": "Complex integration task"}
    ]
    
    result = coordinator.allocate_resources(plan)
    
    # Complex should have higher estimates
    assert result["estimated_time_minutes"] > 5  # Base is 5


def test_allocate_resources_simple_phase(coordinator):
    """Test that simple phases get lower estimates."""
    plan = create_plan("simple task", "app", "python")
    plan.phases = [
        {"name": "Simple", "description": "Simple quick task"}
    ]
    
    result = coordinator.allocate_resources(plan)
    
    # Simple should have lower estimates
    assert result["estimated_time_minutes"] < 5  # Base is 5


def test_allocate_resources_multiple_phases(coordinator, complete_plan):
    """Test resource allocation scales with phases."""
    result = coordinator.allocate_resources(complete_plan)
    
    # Should be sum of all phases
    total_from_breakdown = sum(
        item["estimated_time_minutes"]
        for item in result["resource_breakdown"]
    )
    assert result["estimated_time_minutes"] == total_from_breakdown


def test_allocate_resources_allocation_notes(coordinator, basic_plan):
    """Test that allocation notes are provided."""
    result = coordinator.allocate_resources(basic_plan)
    
    assert "allocation_notes" in result
    assert len(result["allocation_notes"]) > 0
    assert any("phases" in note.lower() for note in result["allocation_notes"])


# ─────────────────────────────────────────────────────────────────────────────
# SINGLETON PATTERN TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_get_coordinator_singleton():
    """Test that get_coordinator returns singleton."""
    coord1 = get_coordinator()
    coord2 = get_coordinator()
    
    assert coord1 is coord2


def test_coordinator_state_persists():
    """Test that coordinator state persists across calls."""
    coord = get_coordinator()
    coord.active_plans["test"] = "value"
    
    coord2 = get_coordinator()
    assert "test" in coord2.active_plans
    assert coord2.active_plans["test"] == "value"
    
    # Cleanup
    del coord.active_plans["test"]


# ─────────────────────────────────────────────────────────────────────────────
# EDGE CASES
# ─────────────────────────────────────────────────────────────────────────────

def test_review_plan_empty_phases(coordinator):
    """Test review with empty phases list."""
    plan = create_plan("task", "app", "python")
    plan.current_iteration = 3
    plan.goal = "Valid goal with enough characters"
    plan.phases = []
    plan.stations_needed = ["builder"]
    
    review = coordinator.review_plan(plan)
    
    assert review.decision == ReviewDecision.ITERATE
    assert "phases" in review.suggestions[0].lower()


def test_coordinate_stations_empty_phases(coordinator):
    """Test station coordination with no phases."""
    plan = create_plan("task", "app", "python")
    plan.phases = []
    
    assignments = coordinator.coordinate_stations(plan)
    
    assert len(assignments) == 0


def test_coordinate_buildings_empty_phases(coordinator):
    """Test building coordination with no phases."""
    plan = create_plan("task", "app", "python")
    plan.phases = []
    
    result = coordinator.coordinate_buildings(plan)
    
    assert result["primary_building"] == "factory"
    assert len(result["supporting_buildings"]) == 0


def test_allocate_resources_empty_phases(coordinator):
    """Test resource allocation with no phases."""
    plan = create_plan("task", "app", "python")
    plan.phases = []
    
    result = coordinator.allocate_resources(plan)
    
    assert result["estimated_time_minutes"] == 0
    assert result["estimated_cost_dollars"] == 0
    assert result["estimated_tokens"] == 0


# ─────────────────────────────────────────────────────────────────────────────
# INTEGRATION TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_full_coordination_workflow(coordinator, basic_plan):
    """Test complete coordination workflow."""
    # Start with minimal plan
    basic_plan.current_iteration = 1
    
    # First review - needs more iterations
    review1 = coordinator.review_plan(basic_plan)
    assert review1.decision == ReviewDecision.ITERATE
    
    # Add iterations
    basic_plan.current_iteration = 3
    
    # Second review - should approve
    review2 = coordinator.review_plan(basic_plan)
    assert review2.decision == ReviewDecision.APPROVE
    
    # Coordinate stations
    stations = coordinator.coordinate_stations(basic_plan)
    assert len(stations) > 0
    
    # Coordinate buildings
    buildings = coordinator.coordinate_buildings(basic_plan)
    assert buildings["primary_building"] == "factory"
    
    # Allocate resources
    resources = coordinator.allocate_resources(basic_plan)
    assert resources["estimated_time_minutes"] > 0


def test_coordinator_review_consistency(coordinator, complete_plan):
    """Test that multiple reviews of same plan are consistent."""
    review1 = coordinator.review_plan(complete_plan)
    review2 = coordinator.review_plan(complete_plan)
    
    assert review1.decision == review2.decision
    assert review1.reason == review2.reason


# ─────────────────────────────────────────────────────────────────────────────
# RUN TESTS
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
