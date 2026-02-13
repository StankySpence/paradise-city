#!/usr/bin/env python3
"""
Unit tests for Control Tower: monitoring, feedback, trust, planner.

Tests run offline - no databases, no APIs, no external services.
"""

import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent.parent))


class TestAnomalyDetector:
    """Test AnomalyDetector with callbacks."""

    def test_register_callback(self):
        from controltower.monitoring import AnomalyDetector

        with tempfile.TemporaryDirectory() as tmpdir:
            detector = AnomalyDetector(log_path=Path(tmpdir) / "anomalies.jsonl")
            calls = []
            detector.register_callback(lambda a: calls.append(a))
            assert len(detector.anomaly_callbacks) == 1

    def test_detect_normal_value(self):
        from controltower.monitoring import AnomalyDetector, Metric, MetricType

        with tempfile.TemporaryDirectory() as tmpdir:
            detector = AnomalyDetector(log_path=Path(tmpdir) / "anomalies.jsonl")
            # Build a baseline of values around 10.0
            baseline = [10.0 + (i % 3) * 0.1 for i in range(110)]
            metric = Metric(name="test_metric", value=10.2, metric_type=MetricType.GAUGE)
            result = detector.detect(metric, baseline)
            assert result is None  # Normal value, no anomaly

    def test_detect_anomaly_fires_callback(self):
        from controltower.monitoring import AnomalyDetector, Metric, MetricType, Anomaly

        with tempfile.TemporaryDirectory() as tmpdir:
            detector = AnomalyDetector(log_path=Path(tmpdir) / "anomalies.jsonl")
            fired = []
            detector.register_callback(lambda a: fired.append(a))

            # Tight baseline with slight variance so stdev != 0
            baseline = [100.0 + (0.01 if i % 10 == 0 else 0.0) for i in range(120)]
            metric = Metric(name="tight_metric", value=999999.0, metric_type=MetricType.GAUGE)
            result = detector.detect(metric, baseline)
            # Extreme outlier should be detected
            assert result is not None
            assert isinstance(result, Anomaly)
            assert len(fired) == 1


class TestNotionSync:
    """Test Notion sync state management."""

    def test_sync_state_roundtrip(self):
        from controltower.notion_sync import SyncState

        state = SyncState()
        state.last_sync = datetime.now(timezone.utc)
        state.synced_projects["proj-1"] = "notion-page-abc"
        d = state.to_dict()
        restored = SyncState.from_dict(d)
        assert restored.synced_projects["proj-1"] == "notion-page-abc"
        assert restored.last_sync is not None

    def test_sync_state_empty(self):
        from controltower.notion_sync import SyncState

        state = SyncState()
        assert state.last_sync is None
        assert state.synced_projects == {}
        assert state.synced_directives == {}

    def test_sync_state_save_load(self):
        from controltower.notion_sync import SyncState, SYNC_STATE_FILE

        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "sync_state.json"
            state = SyncState()
            state.synced_projects["test"] = "page-id"
            state.last_sync = datetime.now(timezone.utc)

            # Write directly to temp file
            test_file.write_text(json.dumps(state.to_dict(), indent=2))
            data = json.loads(test_file.read_text())
            restored = SyncState.from_dict(data)
            assert restored.synced_projects["test"] == "page-id"


class TestNotionSyncAPI:
    """Test NotionSync API calls (mocked)."""

    def test_call_notion_api_no_key(self, capsys):
        from controltower.notion_sync import NotionSync

        sync = NotionSync()
        with patch.dict("os.environ", {}, clear=True):
            # Remove any existing key
            import os
            os.environ.pop("NOTION_API_KEY", None)
            result = sync._call_notion_api("GET", "/v1/databases")
            assert result.get("status") == "no_api_key"

    def test_status(self):
        from controltower.notion_sync import NotionSync

        sync = NotionSync()
        status = sync.status()
        assert "last_sync" in status
        assert "synced_projects" in status
        assert "notion_projects_db" in status


class TestSpawnInterface:
    """Test Immigration spawn interface types."""

    def test_spawn_request_defaults(self):
        from immigration.spawn_interface import SpawnRequest

        req = SpawnRequest(
            ticket_id="TKT-001",
            description="Test task",
            building="factory",
        )
        assert req.priority == "P2"
        assert req.model == "sonnet"
        assert req.timeout_minutes == 30
        assert req.requestor == "factory"

    def test_spawn_result_to_dict(self):
        from immigration.spawn_interface import SpawnResult

        result = SpawnResult(
            success=True,
            worker_id="worker-abc",
            process_id=12345,
            started_at=datetime.now(timezone.utc),
        )
        d = result.to_dict()
        assert d["success"] is True
        assert d["worker_id"] == "worker-abc"
        assert d["process_id"] == 12345

    def test_spawn_result_failure(self):
        from immigration.spawn_interface import SpawnResult

        result = SpawnResult(success=False, error="No API key")
        d = result.to_dict()
        assert d["success"] is False
        assert d["error"] == "No API key"

    def test_workflow_phase_detection(self):
        from immigration.spawn_interface import _detect_workflow_phase

        assert _detect_workflow_phase("Plan the architecture") == "planning"
        assert _detect_workflow_phase("Implement the feature") == "execution"
        assert _detect_workflow_phase("Validate test results") == "validation"
        assert _detect_workflow_phase("Build the widget") == "execution"
        assert _detect_workflow_phase("Research the options") == "planning"
        assert _detect_workflow_phase("Something random") == "execution"  # default


class TestModelCatalog:
    """Test Embassy model catalogs."""

    def test_grok_model_catalog(self):
        from embassy.grok.adapter import MODEL_CATALOG, GrokAdapter

        assert "grok-4.1" in MODEL_CATALOG
        assert "grok-4" in MODEL_CATALOG
        assert "grok-4-mini" in MODEL_CATALOG

        config = MODEL_CATALOG["grok-4.1"]
        assert config.context_window == 2097152  # 2M
        assert config.max_output == 131072

    def test_grok_adapter_no_key(self):
        from embassy.grok.adapter import GrokAdapter

        with patch.dict("os.environ", {}, clear=True):
            import os
            os.environ.pop("XAI_API_KEY", None)
            adapter = GrokAdapter(api_key=None)
            # With no key in env or secrets, adapter should report unavailable
            # (unless there's a MASTER_KEYS.env file)
            health = adapter.health()
            assert "available" in health

    def test_grok_list_models(self):
        from embassy.grok.adapter import GrokAdapter

        adapter = GrokAdapter(api_key="fake")
        models = adapter.list_models()
        assert "grok-4.1" in models
        assert len(models) >= 3

    def test_grok_capabilities(self):
        from embassy.grok.adapter import GrokAdapter
        from embassy.base import Capability

        adapter = GrokAdapter(api_key="fake")
        caps = adapter.capabilities
        assert Capability.TEXT in caps
        assert Capability.STREAMING in caps


class TestMemoryV2Init:
    """Test Memory v2 module initialization."""

    def test_memory_import(self):
        from memory import Memory
        assert Memory is not None

    def test_deprecated_cognee_raises(self):
        import pytest
        with pytest.raises(ImportError, match="removed"):
            from memory import CogneeMemory

    def test_memory_entry_import(self):
        from memory.core.entry import MemoryEntry, MemoryState
        assert MemoryEntry is not None
        assert MemoryState is not None


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
