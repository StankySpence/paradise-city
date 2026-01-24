"""Tests for Infrastructure Learning Loop."""

import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from infrastructure.learning import LearningLoop, Outcome


@pytest.fixture
def learning_loop(tmp_path):
    """LearningLoop with temporary database."""
    db_path = tmp_path / "test_outcomes.db"
    return LearningLoop(db_path=db_path)


def test_record_outcome(learning_loop):
    """Test recording an outcome."""
    outcome = Outcome(
        id="OUT-001",
        building="kitchen",
        work_item_id="TKT-001",
        success=True,
        context={"priority": "normal"},
        metrics={"duration_ms": 1000},
        timestamp=datetime.now(timezone.utc),
    )
    learning_loop.record_outcome(outcome)
    
    outcomes = learning_loop.get_outcomes(building="kitchen")
    assert len(outcomes) == 1
    assert outcomes[0].id == "OUT-001"
    assert outcomes[0].success is True


def test_identify_patterns(learning_loop):
    """Test pattern identification."""
    # Record multiple outcomes
    for i in range(5):
        outcome = Outcome(
            id=f"OUT-{i:03d}",
            building="kitchen",
            work_item_id=f"TKT-{i:03d}",
            success=(i < 4),  # 4 success, 1 failure
            context={},
            metrics={},
            timestamp=datetime.now(timezone.utc),
        )
        learning_loop.record_outcome(outcome)
    
    patterns = learning_loop.identify_patterns(building="kitchen")
    assert len(patterns) == 1
    assert patterns[0]["building"] == "kitchen"
    assert patterns[0]["total_outcomes"] == 5
    assert patterns[0]["success_rate"] == 0.8  # 4/5


def test_generate_recommendations(learning_loop):
    """Test recommendation generation."""
    # Record low success rate
    for i in range(10):
        outcome = Outcome(
            id=f"OUT-{i:03d}",
            building="test",
            work_item_id=f"TKT-{i:03d}",
            success=(i < 3),  # 30% success
            context={},
            metrics={},
            timestamp=datetime.now(timezone.utc),
        )
        learning_loop.record_outcome(outcome)
    
    recs = learning_loop.generate_recommendations()
    assert len(recs) > 0
    assert any("test" in r.lower() and "low" in r.lower() for r in recs)


def test_get_outcomes_filtering(learning_loop):
    """Test outcome retrieval with filters."""
    # Record mix of success/failure
    for i in range(5):
        outcome = Outcome(
            id=f"OUT-{i:03d}",
            building="kitchen",
            work_item_id=f"TKT-{i:03d}",
            success=(i % 2 == 0),
            context={},
            metrics={},
            timestamp=datetime.now(timezone.utc),
        )
        learning_loop.record_outcome(outcome)
    
    successes = learning_loop.get_outcomes(building="kitchen", success=True)
    assert len(successes) == 3  # 0, 2, 4
    
    failures = learning_loop.get_outcomes(building="kitchen", success=False)
    assert len(failures) == 2  # 1, 3


def test_outcome_serialization(learning_loop):
    """Test Outcome to_dict/from_dict."""
    outcome = Outcome(
        id="OUT-001",
        building="test",
        work_item_id="TKT-001",
        success=True,
        context={"key": "value"},
        metrics={"metric": 42},
        timestamp=datetime.now(timezone.utc),
        root_cause="test",
    )
    
    d = outcome.to_dict()
    assert d["id"] == "OUT-001"
    assert isinstance(d["timestamp"], str)
    
    restored = Outcome.from_dict(d)
    assert restored.id == outcome.id
    assert restored.timestamp == outcome.timestamp
