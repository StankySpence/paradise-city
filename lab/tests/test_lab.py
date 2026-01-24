"""
Unit tests for Lab Experiments.

Tests the Lab class and Experiment dataclass that handle
the experiment lifecycle: sketch -> experiment -> iterate -> artifact.
"""

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from lab import (
    Lab,
    Experiment,
    ExperimentStatus,
)


# =============================================================================
# Experiment Tests
# =============================================================================


class TestExperiment:
    """Tests for the Experiment dataclass."""

    def test_experiment_creation(self):
        """Experiment should be created with required fields."""
        exp = Experiment(
            id="EXP-001",
            name="auth-test",
            hypothesis="OAuth is simpler",
            sketch="Try OAuth flow",
            status=ExperimentStatus.SKETCH,
            iterations=[],
            artifact=None,
            created_at=datetime.now(timezone.utc),
        )
        
        assert exp.id == "EXP-001"
        assert exp.name == "auth-test"
        assert exp.hypothesis == "OAuth is simpler"
        assert exp.status == ExperimentStatus.SKETCH
        assert exp.iterations == []
        assert exp.artifact is None

    def test_experiment_with_iterations(self):
        """Experiment should store iterations."""
        iterations = [
            {"attempt": 1, "result": "started", "notes": "First try"},
            {"attempt": 2, "result": "pending", "notes": "Second try"},
        ]
        exp = Experiment(
            id="EXP-002",
            name="cache-test",
            hypothesis="Redis is faster",
            sketch="Implement Redis cache",
            status=ExperimentStatus.ITERATING,
            iterations=iterations,
            artifact=None,
            created_at=datetime.now(timezone.utc),
        )
        
        assert len(exp.iterations) == 2
        assert exp.iterations[0]["attempt"] == 1

    def test_experiment_to_dict(self):
        """Experiment.to_dict() should return serializable dict."""
        exp = Experiment(
            id="EXP-003",
            name="test-exp",
            hypothesis="Test hypothesis",
            sketch="Test approach",
            status=ExperimentStatus.ARTIFACT,
            iterations=[],
            artifact="Final output",
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
        )
        
        result = exp.to_dict()
        
        assert isinstance(result, dict)
        assert result["id"] == "EXP-003"
        assert result["status"] == "artifact"
        assert result["artifact"] == "Final output"
        assert isinstance(result["created_at"], str)

    def test_experiment_to_dict_json_serializable(self):
        """Experiment.to_dict() should be JSON serializable."""
        exp = Experiment(
            id="EXP-004",
            name="json-test",
            hypothesis="Test",
            sketch="Test",
            status=ExperimentStatus.COMPLETE,
            iterations=[{"attempt": 1, "result": "success", "notes": "Done"}],
            artifact="Result",
            created_at=datetime.now(timezone.utc),
        )
        
        result = exp.to_dict()
        json_str = json.dumps(result)
        
        assert isinstance(json_str, str)
        parsed = json.loads(json_str)
        assert parsed["id"] == "EXP-004"

    def test_experiment_from_dict(self):
        """Experiment.from_dict() should reconstruct experiment."""
        data = {
            "id": "EXP-005",
            "name": "from-dict-test",
            "hypothesis": "Test hypothesis",
            "sketch": "Test approach",
            "status": "sketch",
            "iterations": [],
            "artifact": None,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        
        exp = Experiment.from_dict(data)
        
        assert exp.id == "EXP-005"
        assert exp.status == ExperimentStatus.SKETCH

    def test_experiment_with_failure(self):
        """Experiment should store failure reason."""
        exp = Experiment(
            id="EXP-006",
            name="failed-exp",
            hypothesis="Bad hypothesis",
            sketch="Wrong approach",
            status=ExperimentStatus.FAILED,
            iterations=[],
            artifact=None,
            created_at=datetime.now(timezone.utc),
            failure_reason="Approach too complex",
        )
        
        assert exp.status == ExperimentStatus.FAILED
        assert exp.failure_reason == "Approach too complex"


# =============================================================================
# ExperimentStatus Tests
# =============================================================================


class TestExperimentStatus:
    """Tests for the ExperimentStatus enum."""

    def test_all_statuses_exist(self):
        """All expected statuses should exist."""
        assert ExperimentStatus.SKETCH.value == "sketch"
        assert ExperimentStatus.EXPERIMENTING.value == "experimenting"
        assert ExperimentStatus.ITERATING.value == "iterating"
        assert ExperimentStatus.ARTIFACT.value == "artifact"
        assert ExperimentStatus.COMPLETE.value == "complete"
        assert ExperimentStatus.FAILED.value == "failed"


# =============================================================================
# Lab Tests
# =============================================================================


class TestLab:
    """Tests for the Lab class."""

    @pytest.fixture
    def lab(self, tmp_path):
        """Create lab with temp directory."""
        return Lab(lab_dir=tmp_path)

    def test_lab_creation(self, lab):
        """Lab should initialize correctly."""
        assert lab is not None
        assert lab.lab_dir.exists()

    def test_lab_creates_directories(self, lab):
        """Lab should create required directories."""
        assert (lab.lab_dir / "sketches").exists()
        assert (lab.lab_dir / "experiments").exists()
        assert (lab.lab_dir / "iterations").exists()
        assert (lab.lab_dir / "artifacts").exists()
        assert (lab.lab_dir / "failed").exists()


# =============================================================================
# Sketch Tests
# =============================================================================


class TestSketch:
    """Tests for sketch functionality."""

    @pytest.fixture
    def lab(self, tmp_path):
        return Lab(lab_dir=tmp_path)

    def test_sketch_creates_experiment(self, lab):
        """sketch() should create a new experiment."""
        exp_id = lab.sketch(
            name="auth-approach",
            hypothesis="OAuth is simpler",
            approach="Try OAuth flow",
        )
        
        assert exp_id is not None
        assert exp_id.startswith("EXP-")

    def test_sketch_saves_to_disk(self, lab):
        """sketch() should save experiment to disk."""
        exp_id = lab.sketch(
            name="test-sketch",
            hypothesis="Test hypothesis",
            approach="Test approach",
        )
        
        # Should be in sketches directory
        sketch_file = lab.lab_dir / "sketches" / f"{exp_id}.json"
        assert sketch_file.exists()

    def test_sketch_sets_status(self, lab):
        """sketch() should set status to SKETCH."""
        exp_id = lab.sketch(
            name="status-test",
            hypothesis="Test",
            approach="Test",
        )
        
        exp = lab.get(exp_id)
        assert exp.status == ExperimentStatus.SKETCH


# =============================================================================
# Experiment Tests
# =============================================================================


class TestExperimentMethod:
    """Tests for experiment() method."""

    @pytest.fixture
    def lab(self, tmp_path):
        return Lab(lab_dir=tmp_path)

    def test_experiment_updates_status(self, lab):
        """experiment() should update status to EXPERIMENTING."""
        exp_id = lab.sketch(
            name="exp-test",
            hypothesis="Test",
            approach="Test",
        )
        
        result = lab.experiment(exp_id)
        
        assert result["status"] == "experimenting"

    def test_experiment_adds_iteration(self, lab):
        """experiment() should add initial iteration."""
        exp_id = lab.sketch(
            name="iter-test",
            hypothesis="Test",
            approach="Test",
        )
        
        lab.experiment(exp_id)
        exp = lab.get(exp_id)
        
        assert len(exp.iterations) == 1
        assert exp.iterations[0]["attempt"] == 1

    def test_experiment_not_found_raises(self, lab):
        """experiment() should raise for non-existent experiment."""
        with pytest.raises(ValueError, match="not found"):
            lab.experiment("EXP-NONEXISTENT")

    def test_experiment_invalid_state_raises(self, lab):
        """experiment() should raise for invalid state."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        lab.experiment(exp_id)
        lab.iterate(exp_id, "notes")
        lab.artifact(exp_id, "output")  # Now in ARTIFACT state
        
        with pytest.raises(ValueError, match="cannot be run"):
            lab.experiment(exp_id)


# =============================================================================
# Iterate Tests
# =============================================================================


class TestIterate:
    """Tests for iterate() method."""

    @pytest.fixture
    def lab(self, tmp_path):
        return Lab(lab_dir=tmp_path)

    def test_iterate_adds_iteration(self, lab):
        """iterate() should add new iteration."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        lab.experiment(exp_id)
        
        result = lab.iterate(exp_id, "First iteration notes")
        
        assert result["iteration"] == 2  # After initial iteration
        assert result["notes"] == "First iteration notes"

    def test_iterate_updates_status(self, lab):
        """iterate() should update status to ITERATING."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        lab.experiment(exp_id)
        
        lab.iterate(exp_id, "notes")
        exp = lab.get(exp_id)
        
        assert exp.status == ExperimentStatus.ITERATING

    def test_iterate_multiple_times(self, lab):
        """iterate() should support multiple iterations."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        lab.experiment(exp_id)
        
        lab.iterate(exp_id, "Iteration 1")
        lab.iterate(exp_id, "Iteration 2")
        lab.iterate(exp_id, "Iteration 3")
        
        exp = lab.get(exp_id)
        assert len(exp.iterations) == 4  # 1 initial + 3 iterations

    def test_iterate_not_found_raises(self, lab):
        """iterate() should raise for non-existent experiment."""
        with pytest.raises(ValueError, match="not found"):
            lab.iterate("EXP-NONEXISTENT", "notes")


# =============================================================================
# Artifact Tests
# =============================================================================


class TestArtifact:
    """Tests for artifact() method."""

    @pytest.fixture
    def lab(self, tmp_path):
        return Lab(lab_dir=tmp_path)

    def test_artifact_creates_artifact(self, lab):
        """artifact() should create artifact from experiment."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        lab.experiment(exp_id)
        
        result = lab.artifact(exp_id, "Final output pattern")
        
        assert result == exp_id

    def test_artifact_updates_status(self, lab):
        """artifact() should update status to ARTIFACT."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        lab.experiment(exp_id)
        lab.artifact(exp_id, "output")
        
        exp = lab.get(exp_id)
        assert exp.status == ExperimentStatus.ARTIFACT

    def test_artifact_sets_completed_at(self, lab):
        """artifact() should set completed_at timestamp."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        lab.experiment(exp_id)
        lab.artifact(exp_id, "output")
        
        exp = lab.get(exp_id)
        assert exp.completed_at is not None

    def test_artifact_stores_output(self, lab):
        """artifact() should store the output."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        lab.experiment(exp_id)
        lab.artifact(exp_id, "OAuth implementation pattern")
        
        exp = lab.get(exp_id)
        assert exp.artifact == "OAuth implementation pattern"

    def test_artifact_not_found_raises(self, lab):
        """artifact() should raise for non-existent experiment."""
        with pytest.raises(ValueError, match="not found"):
            lab.artifact("EXP-NONEXISTENT", "output")


# =============================================================================
# Fail Tests
# =============================================================================


class TestFail:
    """Tests for fail() method."""

    @pytest.fixture
    def lab(self, tmp_path):
        return Lab(lab_dir=tmp_path)

    def test_fail_updates_status(self, lab):
        """fail() should update status to FAILED."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        
        lab.fail(exp_id, "Approach too complex")
        
        exp = lab.get(exp_id)
        assert exp.status == ExperimentStatus.FAILED

    def test_fail_stores_reason(self, lab):
        """fail() should store failure reason."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        
        lab.fail(exp_id, "Did not scale")
        
        exp = lab.get(exp_id)
        assert exp.failure_reason == "Did not scale"

    def test_fail_sets_completed_at(self, lab):
        """fail() should set completed_at timestamp."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        
        lab.fail(exp_id, "reason")
        
        exp = lab.get(exp_id)
        assert exp.completed_at is not None

    def test_fail_not_found_raises(self, lab):
        """fail() should raise for non-existent experiment."""
        with pytest.raises(ValueError, match="not found"):
            lab.fail("EXP-NONEXISTENT", "reason")


# =============================================================================
# Get Tests
# =============================================================================


class TestGet:
    """Tests for get() method."""

    @pytest.fixture
    def lab(self, tmp_path):
        return Lab(lab_dir=tmp_path)

    def test_get_returns_experiment(self, lab):
        """get() should return experiment."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        
        exp = lab.get(exp_id)
        
        assert exp is not None
        assert exp.id == exp_id

    def test_get_not_found_returns_none(self, lab):
        """get() should return None for non-existent experiment."""
        result = lab.get("EXP-NONEXISTENT")
        assert result is None


# =============================================================================
# Active Tests
# =============================================================================


class TestActive:
    """Tests for active() method."""

    @pytest.fixture
    def lab(self, tmp_path):
        return Lab(lab_dir=tmp_path)

    def test_active_returns_list(self, lab):
        """active() should return list."""
        result = lab.active()
        assert isinstance(result, list)

    def test_active_includes_sketches(self, lab):
        """active() should include sketch experiments."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        
        active = lab.active()
        
        assert any(e.id == exp_id for e in active)

    def test_active_excludes_completed(self, lab):
        """active() should exclude completed experiments."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        lab.experiment(exp_id)
        lab.artifact(exp_id, "output")
        
        active = lab.active()
        
        assert not any(e.id == exp_id for e in active)

    def test_active_excludes_failed(self, lab):
        """active() should exclude failed experiments."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        lab.fail(exp_id, "reason")
        
        active = lab.active()
        
        assert not any(e.id == exp_id for e in active)


# =============================================================================
# Artifacts List Tests
# =============================================================================


class TestArtifactsList:
    """Tests for artifacts() method."""

    @pytest.fixture
    def lab(self, tmp_path):
        return Lab(lab_dir=tmp_path)

    def test_artifacts_returns_list(self, lab):
        """artifacts() should return list."""
        result = lab.artifacts()
        assert isinstance(result, list)

    def test_artifacts_includes_completed(self, lab):
        """artifacts() should include completed experiments."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        lab.experiment(exp_id)
        lab.artifact(exp_id, "output")
        
        artifacts = lab.artifacts()
        
        assert any(a["id"] == exp_id for a in artifacts)


# =============================================================================
# Failed List Tests
# =============================================================================


class TestFailedList:
    """Tests for failed() method."""

    @pytest.fixture
    def lab(self, tmp_path):
        return Lab(lab_dir=tmp_path)

    def test_failed_returns_list(self, lab):
        """failed() should return list."""
        result = lab.failed()
        assert isinstance(result, list)

    def test_failed_includes_failed_experiments(self, lab):
        """failed() should include failed experiments."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        lab.fail(exp_id, "reason")
        
        failed = lab.failed()
        
        assert any(e.id == exp_id for e in failed)


# =============================================================================
# Edge Case Tests
# =============================================================================


class TestEdgeCases:
    """Edge case tests for robustness."""

    @pytest.fixture
    def lab(self, tmp_path):
        return Lab(lab_dir=tmp_path)

    def test_empty_name(self, lab):
        """Should handle empty name."""
        exp_id = lab.sketch(name="", hypothesis="test", approach="test")
        exp = lab.get(exp_id)
        assert exp.name == ""

    def test_very_long_hypothesis(self, lab):
        """Should handle very long hypothesis."""
        long_hypothesis = "x" * 10000
        exp_id = lab.sketch(name="test", hypothesis=long_hypothesis, approach="test")
        exp = lab.get(exp_id)
        assert len(exp.hypothesis) == 10000

    def test_special_characters(self, lab):
        """Should handle special characters."""
        special = "<script>alert('xss')</script> & \"quotes\""
        exp_id = lab.sketch(name=special, hypothesis=special, approach=special)
        exp = lab.get(exp_id)
        assert exp.name == special

    def test_unicode_characters(self, lab):
        """Should handle unicode characters."""
        unicode_text = "実験: 日本語テスト 🔬 émojis"
        exp_id = lab.sketch(name=unicode_text, hypothesis=unicode_text, approach=unicode_text)
        exp = lab.get(exp_id)
        assert exp.name == unicode_text

    def test_newlines_in_text(self, lab):
        """Should handle newlines."""
        multiline = "Line 1\nLine 2\n\tIndented"
        exp_id = lab.sketch(name="test", hypothesis=multiline, approach=multiline)
        exp = lab.get(exp_id)
        assert "\n" in exp.hypothesis

    def test_concurrent_experiment_ids_unique(self, lab):
        """Multiple sketches should generate unique IDs."""
        ids = set()
        for i in range(100):
            exp_id = lab.sketch(name=f"test-{i}", hypothesis="test", approach="test")
            ids.add(exp_id)
        
        assert len(ids) == 100

    def test_corrupted_file_handling(self, lab):
        """Should handle corrupted experiment files."""
        # Create corrupted file
        corrupted = lab.lab_dir / "sketches" / "EXP-CORRUPT.json"
        corrupted.write_text("{ invalid json }")
        
        # active() should not crash
        active = lab.active()
        assert isinstance(active, list)

    def test_empty_artifact_output(self, lab):
        """Should handle empty artifact output."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        lab.experiment(exp_id)
        lab.artifact(exp_id, "")
        
        exp = lab.get(exp_id)
        assert exp.artifact == ""

    def test_very_long_artifact_output(self, lab):
        """Should handle very long artifact output."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        lab.experiment(exp_id)
        long_output = "x" * 100000
        lab.artifact(exp_id, long_output)
        
        exp = lab.get(exp_id)
        assert len(exp.artifact) == 100000

    def test_iterate_with_empty_notes(self, lab):
        """Should handle empty iteration notes."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        lab.experiment(exp_id)
        
        result = lab.iterate(exp_id, "")
        
        assert result["notes"] == ""

    def test_fail_with_empty_reason(self, lab):
        """Should handle empty failure reason."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        
        lab.fail(exp_id, "")
        
        exp = lab.get(exp_id)
        assert exp.failure_reason == ""

    def test_rapid_status_transitions(self, lab):
        """Should handle rapid status transitions."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        
        lab.experiment(exp_id)
        lab.iterate(exp_id, "iter 1")
        lab.iterate(exp_id, "iter 2")
        lab.iterate(exp_id, "iter 3")
        lab.artifact(exp_id, "final")
        
        exp = lab.get(exp_id)
        assert exp.status == ExperimentStatus.ARTIFACT
        assert len(exp.iterations) == 4

    def test_get_experiment_from_different_directories(self, lab):
        """get() should find experiment regardless of status directory."""
        exp_id = lab.sketch(name="test", hypothesis="test", approach="test")
        
        # In sketches
        assert lab.get(exp_id) is not None
        
        lab.experiment(exp_id)
        # In experiments
        assert lab.get(exp_id) is not None
        
        lab.iterate(exp_id, "notes")
        # In iterations
        assert lab.get(exp_id) is not None
        
        lab.artifact(exp_id, "output")
        # In artifacts
        assert lab.get(exp_id) is not None


# =============================================================================
# Integration Tests
# =============================================================================


class TestIntegration:
    """Integration tests for full experiment flow."""

    @pytest.fixture
    def lab(self, tmp_path):
        return Lab(lab_dir=tmp_path)

    def test_full_success_flow(self, lab):
        """Test complete flow: sketch -> experiment -> iterate -> artifact."""
        # Sketch
        exp_id = lab.sketch(
            name="oauth-test",
            hypothesis="OAuth is simpler than custom auth",
            approach="Implement OAuth flow with Google",
        )
        assert exp_id is not None
        
        # Experiment
        result = lab.experiment(exp_id)
        assert result["status"] == "experimenting"
        
        # Iterate
        lab.iterate(exp_id, "First attempt - basic flow works")
        lab.iterate(exp_id, "Added refresh token handling")
        lab.iterate(exp_id, "Optimized token storage")
        
        # Artifact
        lab.artifact(exp_id, "OAuth implementation pattern with refresh tokens")
        
        # Verify final state
        exp = lab.get(exp_id)
        assert exp.status == ExperimentStatus.ARTIFACT
        assert exp.artifact is not None
        assert len(exp.iterations) == 4
        assert exp.completed_at is not None

    def test_full_failure_flow(self, lab):
        """Test flow with failure."""
        exp_id = lab.sketch(
            name="complex-approach",
            hypothesis="Custom protocol is better",
            approach="Build custom auth protocol",
        )
        
        lab.experiment(exp_id)
        lab.iterate(exp_id, "First attempt - too complex")
        lab.iterate(exp_id, "Second attempt - still complex")
        
        lab.fail(exp_id, "Approach too complex, switching to OAuth")
        
        exp = lab.get(exp_id)
        assert exp.status == ExperimentStatus.FAILED
        assert exp.failure_reason is not None
        
        # Should be in failed list
        failed = lab.failed()
        assert any(e.id == exp_id for e in failed)
        
        # Should not be in active list
        active = lab.active()
        assert not any(e.id == exp_id for e in active)

    def test_multiple_experiments_parallel(self, lab):
        """Test multiple experiments running in parallel."""
        exp1 = lab.sketch(name="exp1", hypothesis="h1", approach="a1")
        exp2 = lab.sketch(name="exp2", hypothesis="h2", approach="a2")
        exp3 = lab.sketch(name="exp3", hypothesis="h3", approach="a3")
        
        lab.experiment(exp1)
        lab.experiment(exp2)
        lab.experiment(exp3)
        
        lab.iterate(exp1, "notes1")
        lab.iterate(exp2, "notes2")
        lab.artifact(exp3, "output3")
        
        lab.artifact(exp1, "output1")
        lab.fail(exp2, "failed")
        
        # Verify states
        assert lab.get(exp1).status == ExperimentStatus.ARTIFACT
        assert lab.get(exp2).status == ExperimentStatus.FAILED
        assert lab.get(exp3).status == ExperimentStatus.ARTIFACT


# =============================================================================
# Run Tests
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
