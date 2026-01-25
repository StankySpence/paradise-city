#!/usr/bin/env python3
"""
Unit tests for Control Tower Planner

Tests the planning loop with 3-5 iteration requirement.
"""

import json
import pytest
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock, call
from datetime import datetime

# Add parent directory to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from planner import (
    ExecutionPlan,
    PlanIteration,
    PlanStatus,
    create_plan,
    review_plan,
    fire_plan,
    MIN_ITERATIONS,
    MAX_ITERATIONS,
)


# ─────────────────────────────────────────────────────────────────────────────
# FIXTURES
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def temp_plans_dir(tmp_path, monkeypatch):
    """Create temporary plans directory."""
    plans_dir = tmp_path / "plans"
    plans_dir.mkdir(parents=True, exist_ok=True)
    
    # Patch PLANS_DIR
    import planner
    monkeypatch.setattr(planner, 'PLANS_DIR', plans_dir)
    
    return plans_dir


@pytest.fixture
def basic_plan():
    """Create a basic execution plan for testing."""
    return create_plan(
        directive="Implement user authentication",
        restaurant="my-app",
        cuisine="nextjs",
    )


@pytest.fixture
def complete_plan():
    """Create a complete plan with all fields populated."""
    plan = create_plan(
        directive="Implement OAuth authentication",
        restaurant="my-app",
        cuisine="nextjs",
    )
    plan.goal = "Add OAuth authentication using NextAuth.js"
    plan.constraints = ["Use existing user table", "Support Google and GitHub"]
    plan.phases = [
        {"name": "Setup NextAuth", "description": "Install and configure", "status": "pending"},
        {"name": "Add providers", "description": "Configure OAuth providers", "status": "pending"},
        {"name": "Update UI", "description": "Add login/logout buttons", "status": "pending"},
    ]
    plan.stations_needed = ["researcher", "builder"]
    plan.estimated_tokens = 5000
    return plan


# ─────────────────────────────────────────────────────────────────────────────
# PLAN CREATION TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_create_plan_basic():
    """Test basic plan creation."""
    plan = create_plan(
        directive="Implement feature X",
        restaurant="test-app",
        cuisine="python",
    )
    
    assert plan.id.startswith("plan-")
    assert plan.directive == "Implement feature X"
    assert plan.restaurant == "test-app"
    assert plan.cuisine == "python"
    assert plan.status == PlanStatus.DRAFTING
    assert plan.current_iteration == 0
    assert len(plan.iterations) == 0


def test_create_plan_minimal():
    """Test plan creation with minimal parameters."""
    plan = create_plan(directive="Do something")
    
    assert plan.directive == "Do something"
    assert plan.restaurant == ""
    assert plan.cuisine == ""


# ─────────────────────────────────────────────────────────────────────────────
# ITERATION TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_add_iteration(basic_plan):
    """Test adding an iteration to a plan."""
    iteration = basic_plan.add_iteration(["Initial draft created"])
    
    assert basic_plan.current_iteration == 1
    assert len(basic_plan.iterations) == 1
    assert iteration.number == 1
    assert iteration.changes == ["Initial draft created"]
    assert iteration.approved == False


def test_add_multiple_iterations(basic_plan):
    """Test adding multiple iterations."""
    basic_plan.add_iteration(["First iteration"])
    basic_plan.add_iteration(["Second iteration"])
    basic_plan.add_iteration(["Third iteration"])
    
    assert basic_plan.current_iteration == 3
    assert len(basic_plan.iterations) == 3
    assert basic_plan.iterations[0].number == 1
    assert basic_plan.iterations[1].number == 2
    assert basic_plan.iterations[2].number == 3


def test_auto_approve_after_min_iterations(basic_plan):
    """Test auto-approval after MIN_ITERATIONS without issues."""
    # Add MIN_ITERATIONS without reviewer notes
    for i in range(MIN_ITERATIONS):
        basic_plan.add_iteration([f"Iteration {i+1}"])
    
    # Last iteration should be auto-approved
    assert basic_plan.iterations[-1].approved == True
    assert basic_plan.status == PlanStatus.APPROVED


def test_no_auto_approve_with_reviewer_notes(basic_plan):
    """Test that reviewer notes prevent auto-approval."""
    for i in range(MIN_ITERATIONS):
        notes = "Needs more work" if i == MIN_ITERATIONS - 1 else ""
        basic_plan.add_iteration([f"Iteration {i+1}"], reviewer_notes=notes)
    
    # Should not be auto-approved due to reviewer notes
    assert basic_plan.iterations[-1].approved == False
    assert basic_plan.status == PlanStatus.DRAFTING


def test_iteration_timestamps(basic_plan):
    """Test that iterations have timestamps."""
    iteration = basic_plan.add_iteration(["Test"])
    
    assert iteration.timestamp is not None
    # Should be valid ISO format
    datetime.fromisoformat(iteration.timestamp)


# ─────────────────────────────────────────────────────────────────────────────
# EXECUTION READINESS TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_can_execute_approved_plan(basic_plan):
    """Test that approved plans can execute."""
    basic_plan.status = PlanStatus.APPROVED
    assert basic_plan.can_execute() == True


def test_can_execute_after_min_iterations_approved(basic_plan):
    """Test execution after MIN_ITERATIONS with approval."""
    for i in range(MIN_ITERATIONS):
        basic_plan.add_iteration([f"Iteration {i+1}"])
    
    # Auto-approved, should be executable
    assert basic_plan.can_execute() == True


def test_cannot_execute_before_min_iterations(basic_plan):
    """Test that plans cannot execute before MIN_ITERATIONS."""
    basic_plan.add_iteration(["First iteration"])
    assert basic_plan.can_execute() == False


def test_cannot_execute_drafting_plan(basic_plan):
    """Test that drafting plans cannot execute."""
    basic_plan.status = PlanStatus.DRAFTING
    assert basic_plan.can_execute() == False


# ─────────────────────────────────────────────────────────────────────────────
# ITERATION REQUIREMENT TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_needs_more_iterations_before_min(basic_plan):
    """Test that more iterations are needed before MIN_ITERATIONS."""
    basic_plan.add_iteration(["First"])
    assert basic_plan.needs_more_iterations() == True


def test_needs_more_iterations_with_issues(basic_plan):
    """Test that more iterations are needed when issues exist."""
    for i in range(MIN_ITERATIONS):
        basic_plan.add_iteration([f"Iteration {i+1}"])
    
    # Add one more with reviewer notes
    basic_plan.add_iteration(["Fix this"], reviewer_notes="Needs changes")
    
    assert basic_plan.needs_more_iterations() == True


def test_no_more_iterations_after_max(basic_plan):
    """Test that no more iterations are allowed after MAX_ITERATIONS."""
    for i in range(MAX_ITERATIONS):
        basic_plan.add_iteration([f"Iteration {i+1}"])
    
    assert basic_plan.needs_more_iterations() == False


def test_no_more_iterations_when_approved(basic_plan):
    """Test that no more iterations needed when approved."""
    for i in range(MIN_ITERATIONS):
        basic_plan.add_iteration([f"Iteration {i+1}"])
    
    # Auto-approved after MIN_ITERATIONS
    assert basic_plan.needs_more_iterations() == False


# ─────────────────────────────────────────────────────────────────────────────
# PLAN REVIEW TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_review_plan_insufficient_iterations(basic_plan):
    """Test review fails with insufficient iterations."""
    basic_plan.add_iteration(["First iteration"])
    
    result = review_plan(basic_plan)
    
    assert result["approved"] == False
    assert result["needs_changes"] == True
    assert any("more iterations" in s.lower() for s in result["suggestions"])


def test_review_plan_missing_goal(basic_plan):
    """Test review fails without goal."""
    for i in range(MIN_ITERATIONS):
        basic_plan.add_iteration([f"Iteration {i+1}"])
    
    # No goal set
    result = review_plan(basic_plan)
    
    assert result["approved"] == False
    assert any("goal" in s.lower() for s in result["suggestions"])


def test_review_plan_missing_phases(complete_plan):
    """Test review fails without phases."""
    for i in range(MIN_ITERATIONS):
        complete_plan.add_iteration([f"Iteration {i+1}"])
    
    complete_plan.phases = []  # Remove phases
    
    result = review_plan(complete_plan)
    
    assert result["approved"] == False
    assert any("phase" in s.lower() for s in result["suggestions"])


def test_review_plan_missing_stations(complete_plan):
    """Test review fails without stations."""
    for i in range(MIN_ITERATIONS):
        complete_plan.add_iteration([f"Iteration {i+1}"])
    
    complete_plan.stations_needed = []  # Remove stations
    
    result = review_plan(complete_plan)
    
    assert result["approved"] == False
    assert any("station" in s.lower() for s in result["suggestions"])


def test_review_plan_success(complete_plan):
    """Test successful plan review."""
    for i in range(MIN_ITERATIONS):
        complete_plan.add_iteration([f"Iteration {i+1}"])
    
    result = review_plan(complete_plan)
    
    assert result["approved"] == True
    assert result["needs_changes"] == False
    assert len(result["suggestions"]) == 0
    assert complete_plan.status == PlanStatus.APPROVED


# ─────────────────────────────────────────────────────────────────────────────
# FIRE PLAN TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_fire_plan_success(complete_plan, temp_plans_dir):
    """Test firing an approved plan."""
    # Approve the plan
    for i in range(MIN_ITERATIONS):
        complete_plan.add_iteration([f"Iteration {i+1}"])
    
    result = fire_plan(complete_plan)
    
    assert result == True
    assert complete_plan.status == PlanStatus.EXECUTING


def test_fire_plan_not_ready(basic_plan):
    """Test firing a plan that's not ready."""
    result = fire_plan(basic_plan)
    
    assert result == False
    assert basic_plan.status == PlanStatus.DRAFTING


def test_fire_plan_saves_to_disk(complete_plan, temp_plans_dir):
    """Test that firing a plan saves it to disk."""
    for i in range(MIN_ITERATIONS):
        complete_plan.add_iteration([f"Iteration {i+1}"])
    
    fire_plan(complete_plan)
    
    # Check that file was created
    files = list(temp_plans_dir.glob("*.md"))
    assert len(files) > 0


# ─────────────────────────────────────────────────────────────────────────────
# SERIALIZATION TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_plan_to_dict(complete_plan):
    """Test plan serialization to dict."""
    complete_plan.add_iteration(["Test iteration"])
    
    data = complete_plan.to_dict()
    
    assert data["id"] == complete_plan.id
    assert data["directive"] == complete_plan.directive
    assert data["goal"] == complete_plan.goal
    assert data["constraints"] == complete_plan.constraints
    assert data["phases"] == complete_plan.phases
    assert data["stations_needed"] == complete_plan.stations_needed
    assert data["current_iteration"] == 1
    assert len(data["iterations"]) == 1


def test_plan_from_dict(complete_plan):
    """Test plan deserialization from dict."""
    complete_plan.add_iteration(["Test iteration"])
    data = complete_plan.to_dict()
    
    restored_plan = ExecutionPlan.from_dict(data)
    
    assert restored_plan.id == complete_plan.id
    assert restored_plan.directive == complete_plan.directive
    assert restored_plan.goal == complete_plan.goal
    assert restored_plan.current_iteration == complete_plan.current_iteration
    assert len(restored_plan.iterations) == len(complete_plan.iterations)


def test_plan_to_markdown(complete_plan):
    """Test plan markdown generation."""
    complete_plan.add_iteration(["First iteration"])
    complete_plan.add_iteration(["Second iteration"])
    
    markdown = complete_plan.to_markdown()
    
    assert f"# Plan: {complete_plan.id}" in markdown
    assert complete_plan.directive in markdown
    assert complete_plan.goal in markdown
    assert "## Constraints" in markdown
    assert "## Phases" in markdown
    assert "## Stations" in markdown
    assert "## Iteration History" in markdown


# ─────────────────────────────────────────────────────────────────────────────
# FACTORY FORMAT TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_to_factory_format(complete_plan):
    """Test conversion to factory format."""
    complete_plan.add_iteration(["Test"])
    
    factory_data = complete_plan.to_factory_format()
    
    assert factory_data["plan_id"] == complete_plan.id
    assert factory_data["type"] == "execution_plan"
    assert factory_data["directive"] == complete_plan.directive
    assert factory_data["goal"] == complete_plan.goal
    assert factory_data["constraints"] == complete_plan.constraints
    assert factory_data["phases"] == complete_plan.phases
    assert factory_data["stations_needed"] == complete_plan.stations_needed
    assert "metadata" in factory_data
    assert factory_data["metadata"]["iterations"] == 1


def test_factory_format_includes_metadata(complete_plan):
    """Test that factory format includes all metadata."""
    factory_data = complete_plan.to_factory_format()
    metadata = factory_data["metadata"]
    
    assert "restaurant" in metadata
    assert "cuisine" in metadata
    assert "iterations" in metadata
    assert "status" in metadata
    assert "created_at" in metadata
    assert "updated_at" in metadata


# ─────────────────────────────────────────────────────────────────────────────
# SEND TO FACTORY TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_send_to_factory_success(complete_plan, temp_plans_dir, monkeypatch):
    """Test sending plan to factory via postal."""
    # Setup mock postal
    mock_postal = MagicMock()
    mock_postal.send.return_value = "H-20260123-abcd1234"
    
    # Mock the PostalService import
    mock_postal_class = MagicMock(return_value=mock_postal)
    
    # Patch at the point of use (inside send_to_factory)
    with patch.dict('sys.modules', {'postal': MagicMock(PostalService=mock_postal_class)}):
        # Approve the plan
        for i in range(MIN_ITERATIONS):
            complete_plan.add_iteration([f"Iteration {i+1}"])
        
        # Send to factory
        handoff_id = complete_plan.send_to_factory()
        
        # Verify
        assert handoff_id == "H-20260123-abcd1234"
        assert complete_plan.status == PlanStatus.EXECUTING
        mock_postal.send.assert_called_once()
        
        # Check call arguments
        call_args = mock_postal.send.call_args
        assert call_args[1]["source"] == "controltower"
        assert call_args[1]["destination"] == "factory"
        assert call_args[1]["work_item_id"] == complete_plan.id


def test_send_to_factory_not_ready(basic_plan, monkeypatch):
    """Test that unready plans cannot be sent to factory."""
    # Setup mock postal
    mock_postal = MagicMock()
    mock_postal_class = MagicMock(return_value=mock_postal)
    
    with patch.dict('sys.modules', {'postal': MagicMock(PostalService=mock_postal_class)}):
        handoff_id = basic_plan.send_to_factory()
        
        assert handoff_id is None
        mock_postal.send.assert_not_called()


def test_send_to_factory_includes_context(complete_plan, monkeypatch):
    """Test that postal context includes plan metadata."""
    # Setup mock postal
    mock_postal = MagicMock()
    mock_postal.send.return_value = "H-123"
    mock_postal_class = MagicMock(return_value=mock_postal)
    
    with patch.dict('sys.modules', {'postal': MagicMock(PostalService=mock_postal_class)}):
        # Approve the plan
        for i in range(MIN_ITERATIONS):
            complete_plan.add_iteration([f"Iteration {i+1}"])
        
        complete_plan.send_to_factory()
        
        # Check context
        call_args = mock_postal.send.call_args
        context = call_args[1]["context"]
        assert context["plan_type"] == "execution_plan"
        assert context["iterations"] == MIN_ITERATIONS
        assert context["approved"] == True


# ─────────────────────────────────────────────────────────────────────────────
# FILE PERSISTENCE TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_save_plan(complete_plan, temp_plans_dir):
    """Test saving plan to disk."""
    filepath = complete_plan.save()
    
    assert filepath.exists()
    assert filepath.parent == temp_plans_dir
    assert filepath.suffix == ".md"
    assert complete_plan.id in filepath.name


def test_save_plan_creates_directory(complete_plan, tmp_path, monkeypatch):
    """Test that save creates directory if it doesn't exist."""
    import planner
    new_dir = tmp_path / "new_plans_dir"
    monkeypatch.setattr(planner, 'PLANS_DIR', new_dir)
    
    filepath = complete_plan.save()
    
    assert new_dir.exists()
    assert filepath.exists()


def test_save_plan_content(complete_plan, temp_plans_dir):
    """Test that saved plan contains correct content."""
    complete_plan.add_iteration(["Test iteration"])
    filepath = complete_plan.save()
    
    content = filepath.read_text()
    
    assert complete_plan.id in content
    assert complete_plan.directive in content
    assert complete_plan.goal in content


# ─────────────────────────────────────────────────────────────────────────────
# EDGE CASES
# ─────────────────────────────────────────────────────────────────────────────

def test_empty_directive():
    """Test plan with empty directive."""
    plan = create_plan(directive="")
    assert plan.directive == ""


def test_very_long_directive():
    """Test plan with very long directive."""
    long_directive = "Implement " + "feature " * 100
    plan = create_plan(directive=long_directive)
    assert plan.directive == long_directive


def test_special_characters_in_directive():
    """Test plan with special characters."""
    plan = create_plan(directive="Implement @#$% feature!!!")
    assert "@#$%" in plan.directive


def test_max_iterations_boundary():
    """Test behavior at MAX_ITERATIONS boundary."""
    plan = create_plan(directive="Test")
    
    for i in range(MAX_ITERATIONS):
        plan.add_iteration([f"Iteration {i+1}"])
    
    assert plan.current_iteration == MAX_ITERATIONS
    assert plan.needs_more_iterations() == False


def test_unicode_in_plan():
    """Test plan with unicode characters."""
    plan = create_plan(
        directive="Implement 日本語 feature with émojis 🚀",
        restaurant="my-app",
        cuisine="python"
    )
    assert "日本語" in plan.directive
    assert "🚀" in plan.directive


# ─────────────────────────────────────────────────────────────────────────────
# INTEGRATION TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_full_planning_workflow(temp_plans_dir):
    """Test complete planning workflow from creation to firing."""
    # Create plan
    plan = create_plan(
        directive="Implement OAuth authentication",
        restaurant="my-app",
        cuisine="nextjs"
    )
    
    # First iteration - initial draft
    plan.goal = "Add OAuth authentication"
    plan.constraints = ["Use NextAuth.js"]
    plan.phases = [{"name": "Setup", "description": "Install NextAuth"}]
    plan.stations_needed = ["researcher"]
    plan.add_iteration(["Initial draft"])
    
    # Second iteration - refine
    plan.constraints.append("Support Google OAuth")
    plan.add_iteration(["Added Google OAuth"])
    
    # Third iteration - finalize
    plan.phases.append({"name": "Test", "description": "Verify auth flow"})
    plan.add_iteration(["Added testing phase"])
    
    # Review
    result = review_plan(plan)
    assert result["approved"] == True
    
    # Fire
    fired = fire_plan(plan)
    assert fired == True
    assert plan.status == PlanStatus.EXECUTING


def test_end_to_end_with_factory_send(temp_plans_dir, monkeypatch):
    """Test end-to-end workflow including sending to factory."""
    # Setup mock postal
    mock_postal = MagicMock()
    mock_postal.send.return_value = "H-123"
    mock_postal_class = MagicMock(return_value=mock_postal)
    
    with patch.dict('sys.modules', {'postal': MagicMock(PostalService=mock_postal_class)}):
        # Create and complete plan
        plan = create_plan(directive="Implement feature")
        plan.goal = "Add feature X"
        plan.phases = [{"name": "Phase 1"}]
        plan.stations_needed = ["builder"]
        
        for i in range(MIN_ITERATIONS):
            plan.add_iteration([f"Iteration {i+1}"])
        
        # Send to factory
        handoff_id = plan.send_to_factory()
        
        assert handoff_id is not None
        assert plan.status == PlanStatus.EXECUTING
        mock_postal.send.assert_called_once()


# ─────────────────────────────────────────────────────────────────────────────
# RUN TESTS
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
