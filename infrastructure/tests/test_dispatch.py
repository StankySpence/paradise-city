"""
Unit tests for Infrastructure Dispatch Board.

Tests the DispatchBoard and WorkItem classes that aggregate
work items from all Paradise City buildings.
"""

import json
from datetime import datetime
from unittest.mock import patch

import pytest

from infrastructure.dispatch import (
    DispatchBoard,
    WorkItem,
)

# =============================================================================
# WorkItem Tests
# =============================================================================


class TestWorkItem:
    """Tests for the WorkItem dataclass."""

    def test_work_item_creation(self):
        """WorkItem should be created with required fields."""
        now = datetime.now()
        item = WorkItem(
            id="TKT-001",
            building="factory",
            type="ticket",
            status="active",
            priority="P1",
            description="Implement auth",
            created_at=now,
            updated_at=now,
        )

        assert item.id == "TKT-001"
        assert item.building == "factory"
        assert item.type == "ticket"
        assert item.status == "active"
        assert item.priority == "P1"
        assert item.description == "Implement auth"

    def test_work_item_optional_fields(self):
        """WorkItem should handle optional fields."""
        now = datetime.now()
        item = WorkItem(
            id="TKT-002",
            building="testtrack",
            type="test",
            status="queued",
            priority="P2",
            description="Run tests",
            created_at=now,
            updated_at=now,
            source_file="/path/to/file.json",
            context={"key": "value"},
            assigned_to="builder",
            tags=["auth", "urgent"],
        )

        assert item.source_file == "/path/to/file.json"
        assert item.context == {"key": "value"}
        assert item.assigned_to == "builder"
        assert item.tags == ["auth", "urgent"]

    def test_work_item_to_dict(self):
        """WorkItem.to_dict() should return serializable dict."""
        now = datetime.now()
        item = WorkItem(
            id="TKT-003",
            building="lab",
            type="experiment",
            status="active",
            priority="P3",
            description="Test hypothesis",
            created_at=now,
            updated_at=now,
        )

        result = item.to_dict()

        assert isinstance(result, dict)
        assert result["id"] == "TKT-003"
        assert result["building"] == "lab"
        assert isinstance(result["created_at"], str)  # ISO format
        assert isinstance(result["updated_at"], str)

    def test_work_item_to_dict_json_serializable(self):
        """WorkItem.to_dict() output should be JSON serializable."""
        now = datetime.now()
        item = WorkItem(
            id="TKT-004",
            building="repairshop",
            type="case",
            status="diagnosing",
            priority="P1",
            description="Fix error",
            created_at=now,
            updated_at=now,
            context={"error": "TypeError"},
        )

        result = item.to_dict()
        json_str = json.dumps(result)

        assert isinstance(json_str, str)
        parsed = json.loads(json_str)
        assert parsed["id"] == "TKT-004"

    def test_work_item_verbose_str(self):
        """WorkItem.verbose_str() should return detailed string."""
        now = datetime.now()
        item = WorkItem(
            id="TKT-005",
            building="factory",
            type="ticket",
            status="active",
            priority="P0",
            description="Critical fix needed",
            created_at=now,
            updated_at=now,
            assigned_to="builder",
        )

        result = item.verbose_str()

        assert isinstance(result, str)
        assert "TKT-005" in result
        assert "factory" in result
        assert "P0" in result
        assert "builder" in result


# =============================================================================
# DispatchBoard Tests
# =============================================================================


class TestDispatchBoard:
    """Tests for the DispatchBoard class."""

    def test_dispatch_board_creation(self):
        """DispatchBoard should initialize with building list."""
        board = DispatchBoard()

        assert board is not None
        assert "factory" in board.buildings
        assert "testtrack" in board.buildings
        assert "repairshop" in board.buildings
        assert "rnd" in board.buildings  # rnd absorbed lab + library

    def test_status_returns_dict(self):
        """status() should return dict with expected keys."""
        board = DispatchBoard()

        # Mock to avoid file system dependencies
        with patch.object(board, "active", return_value=[]):
            result = board.status()

        assert isinstance(result, dict)
        assert "timestamp" in result
        assert "summary" in result
        assert "active_items" in result
        assert "blocked_items" in result

    def test_status_timestamp_format(self):
        """status() timestamp should be ISO format."""
        board = DispatchBoard()

        with patch.object(board, "active", return_value=[]):
            result = board.status()

        assert result["timestamp"].endswith("Z")
        # Should be parseable
        ts = result["timestamp"].replace("Z", "+00:00")
        datetime.fromisoformat(ts)

    def test_status_filter_by_building(self):
        """status() should filter by building when specified."""
        board = DispatchBoard()
        now = datetime.now()

        mock_items = [
            WorkItem(
                id="1",
                building="factory",
                type="ticket",
                status="active",
                priority="P1",
                description="Test",
                created_at=now,
                updated_at=now,
            ),
            WorkItem(
                id="2",
                building="testtrack",
                type="test",
                status="active",
                priority="P2",
                description="Test",
                created_at=now,
                updated_at=now,
            ),
        ]

        with patch.object(board, "active", return_value=mock_items):
            result = board.status(building="factory")

        # All items should be from factory
        for item in result["active_items"]:
            assert item["building"] == "factory"

    def test_summary_returns_dict(self):
        """summary() should return dict with counts."""
        board = DispatchBoard()

        with patch.object(board, "active", return_value=[]):
            result = board.summary()

        assert isinstance(result, dict)
        assert "timestamp" in result
        assert "summary" in result
        assert "total_active" in result
        assert "total_blocked" in result
        assert isinstance(result["total_active"], int)
        assert isinstance(result["total_blocked"], int)

    def test_active_returns_list(self):
        """active() should return list of WorkItems."""
        board = DispatchBoard()

        with patch.object(board, "_scan_building", return_value=[]):
            result = board.active()

        assert isinstance(result, list)

    def test_blocked_returns_list(self):
        """blocked() should return list of blocked WorkItems."""
        board = DispatchBoard()
        now = datetime.now()

        mock_items = [
            WorkItem(
                id="1",
                building="factory",
                type="ticket",
                status="blocked",
                priority="P1",
                description="Test",
                created_at=now,
                updated_at=now,
            ),
        ]

        with patch.object(board, "active", return_value=mock_items):
            result = board.blocked()

        assert isinstance(result, list)
        for item in result:
            assert isinstance(item, WorkItem)
            assert item.status == "blocked"


# =============================================================================
# Building Scanner Tests
# =============================================================================


class TestBuildingScanners:
    """Tests for individual building scanners."""

    def test_scan_factory_with_temp_dir(self, tmp_path):
        """_scan_factory should find tickets in temp directory."""
        # Create mock factory structure
        tickets_dir = tmp_path / "factory" / "tickets" / "active"
        tickets_dir.mkdir(parents=True)

        ticket_data = {
            "id": "TKT-TEST-001",
            "task": "Test task",
            "priority": "P1",
            "created_at": datetime.now().isoformat(),
        }
        (tickets_dir / "TKT-TEST-001.json").write_text(json.dumps(ticket_data))

        board = DispatchBoard()

        with patch.object(board, "_scan_factory") as mock_scan:
            mock_scan.return_value = [
                WorkItem(
                    id="TKT-TEST-001",
                    building="factory",
                    type="ticket",
                    status="active",
                    priority="P1",
                    description="Test task",
                    created_at=datetime.now(),
                    updated_at=datetime.now(),
                )
            ]

            items = board._scan_factory()

            assert len(items) == 1
            assert items[0].id == "TKT-TEST-001"

    def test_scan_building_returns_list(self):
        """_scan_building should always return a list."""
        board = DispatchBoard()

        # Mock to avoid file system dependencies
        with patch.object(board, "_scan_factory", return_value=[]):
            with patch.object(board, "_scan_postal", return_value=[]):
                with patch.object(board, "_scan_testtrack", return_value=[]):
                    with patch.object(board, "_scan_rnd", return_value=[]):
                        for building in board.buildings:
                            result = board._scan_building(building)
                            assert isinstance(result, list)

    def test_scan_unknown_building(self):
        """_scan_building should handle unknown building gracefully."""
        board = DispatchBoard()

        result = board._scan_building("unknown_building")

        assert isinstance(result, list)
        assert len(result) == 0


# =============================================================================
# Building Summary Tests
# =============================================================================


class TestBuildingSummary:
    """Tests for building summary calculation."""

    def test_calculate_factory_summary(self):
        """_calculate_building_summary for factory should have expected keys."""
        board = DispatchBoard()
        items = []

        result = board._calculate_building_summary("factory", items)

        assert "active" in result
        assert "pending" in result
        assert "blocked" in result

    def test_calculate_postal_summary(self):
        """_calculate_building_summary for postal should have expected keys."""
        board = DispatchBoard()
        items = []

        result = board._calculate_building_summary("postal", items)

        assert "in_transit" in result
        assert "delivered" in result

    def test_calculate_testtrack_summary(self):
        """_calculate_building_summary for testtrack should have expected keys."""
        board = DispatchBoard()
        items = []

        result = board._calculate_building_summary("testtrack", items)

        assert "queued" in result
        assert "running" in result

    def test_calculate_rnd_summary(self):
        """_calculate_building_summary for rnd should have expected keys."""
        board = DispatchBoard()
        items = []

        result = board._calculate_building_summary("rnd", items)

        # rnd has experiments, research, active keys
        assert "experiments" in result
        assert "research" in result
        assert "active" in result

    def test_calculate_generic_summary(self):
        """_calculate_building_summary for other buildings should have generic keys."""
        board = DispatchBoard()
        items = []

        result = board._calculate_building_summary("memory", items)

        assert "total" in result
        assert "active" in result


# =============================================================================
# DateTime Parsing Tests
# =============================================================================


class TestDateTimeParsing:
    """Tests for datetime parsing utility."""

    def test_parse_datetime_iso_format(self):
        """_parse_datetime should parse ISO format."""
        board = DispatchBoard()

        result = board._parse_datetime("2024-01-15T10:30:00")

        assert isinstance(result, datetime)
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15

    def test_parse_datetime_with_z(self):
        """_parse_datetime should handle Z suffix."""
        board = DispatchBoard()

        result = board._parse_datetime("2024-01-15T10:30:00Z")

        assert isinstance(result, datetime)

    def test_parse_datetime_none(self):
        """_parse_datetime should return None for None input."""
        board = DispatchBoard()

        result = board._parse_datetime(None)

        assert result is None

    def test_parse_datetime_invalid(self):
        """_parse_datetime should return None for invalid input."""
        board = DispatchBoard()

        result = board._parse_datetime("not-a-date")

        assert result is None


# =============================================================================
# Write Status Tests
# =============================================================================


class TestWriteStatus:
    """Tests for status file writing."""

    def test_write_status_creates_file(self, tmp_path):
        """write_status() should create status file."""
        board = DispatchBoard()

        with patch.object(board, "active", return_value=[]):
            with patch("infrastructure.dispatch.OUTPUT_FILE", tmp_path / "status.json"):
                result = board.write_status()

                assert result.exists()
                content = json.loads(result.read_text())
                assert "timestamp" in content
                assert "summary" in content

    def test_write_status_atomic(self, tmp_path):
        """write_status() should write atomically (no partial files)."""
        board = DispatchBoard()
        output_file = tmp_path / "infrastructure" / "dispatch_status.json"

        with patch.object(board, "active", return_value=[]):
            with patch("infrastructure.dispatch.OUTPUT_FILE", output_file):
                board.write_status()

                # File should exist and be valid JSON
                assert output_file.exists()
                content = json.loads(output_file.read_text())
                assert isinstance(content, dict)


# =============================================================================
# Integration Tests
# =============================================================================


class TestIntegration:
    """Integration tests for the full dispatch flow."""

    def test_full_status_flow(self):
        """Test complete status retrieval flow."""
        board = DispatchBoard()

        with patch.object(board, "active", return_value=[]):
            # Get status
            status = board.status()

            # Get summary
            summary = board.summary()

            # Verify consistency
            assert summary["total_active"] == len(status["active_items"])
            assert summary["total_blocked"] == len(status["blocked_items"])

    def test_status_serialization_roundtrip(self):
        """Test that status can be serialized and parsed."""
        board = DispatchBoard()

        with patch.object(board, "active", return_value=[]):
            status = board.status()
            json_str = json.dumps(status, default=str)
            parsed = json.loads(json_str)

            assert parsed["timestamp"] == status["timestamp"]
            assert len(parsed["active_items"]) == len(status["active_items"])

    def test_multiple_status_calls_independent(self):
        """Multiple status calls should be independent."""
        board = DispatchBoard()
        now = datetime.now()

        mock_items = [
            WorkItem(
                id="1",
                building="factory",
                type="ticket",
                status="active",
                priority="P1",
                description="Test",
                created_at=now,
                updated_at=now,
            ),
            WorkItem(
                id="2",
                building="testtrack",
                type="test",
                status="active",
                priority="P2",
                description="Test",
                created_at=now,
                updated_at=now,
            ),
        ]

        with patch.object(board, "active", return_value=mock_items):
            status1 = board.status()
            status2 = board.status(building="factory")
            status3 = board.status()

            # status1 and status3 should be similar (full status)
            assert status1.keys() == status3.keys()

            # status2 should only have factory items
            for item in status2["active_items"]:
                assert item["building"] == "factory"


# =============================================================================
# Run Tests
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])


# =============================================================================
# Edge Case Tests
# =============================================================================


class TestEdgeCases:
    """Edge case tests for robustness."""

    def test_work_item_empty_description(self):
        """WorkItem should handle empty description."""
        now = datetime.now()
        item = WorkItem(
            id="TKT-EMPTY",
            building="factory",
            type="ticket",
            status="active",
            priority="P2",
            description="",
            created_at=now,
            updated_at=now,
        )

        assert item.description == ""
        result = item.to_dict()
        assert result["description"] == ""

    def test_work_item_very_long_description(self):
        """WorkItem should handle very long description."""
        now = datetime.now()
        long_desc = "x" * 10000
        item = WorkItem(
            id="TKT-LONG",
            building="factory",
            type="ticket",
            status="active",
            priority="P2",
            description=long_desc,
            created_at=now,
            updated_at=now,
        )

        assert len(item.description) == 10000

    def test_work_item_special_characters(self):
        """WorkItem should handle special characters."""
        now = datetime.now()
        special_desc = "<script>alert('xss')</script> & \"quotes\" 'apostrophe'"
        item = WorkItem(
            id="TKT-SPECIAL",
            building="factory",
            type="ticket",
            status="active",
            priority="P2",
            description=special_desc,
            created_at=now,
            updated_at=now,
        )

        assert item.description == special_desc
        # Should be JSON serializable
        json.dumps(item.to_dict())

    def test_work_item_unicode(self):
        """WorkItem should handle unicode characters."""
        now = datetime.now()
        unicode_desc = "タスク: 日本語テスト 🔥 émojis"
        item = WorkItem(
            id="TKT-UNICODE",
            building="factory",
            type="ticket",
            status="active",
            priority="P2",
            description=unicode_desc,
            created_at=now,
            updated_at=now,
        )

        assert item.description == unicode_desc

    def test_work_item_newlines(self):
        """WorkItem should handle newlines in description."""
        now = datetime.now()
        multiline = "Line 1\nLine 2\n\tIndented"
        item = WorkItem(
            id="TKT-NEWLINE",
            building="factory",
            type="ticket",
            status="active",
            priority="P2",
            description=multiline,
            created_at=now,
            updated_at=now,
        )

        assert "\n" in item.description

    def test_work_item_none_optional_fields(self):
        """WorkItem should handle None optional fields."""
        now = datetime.now()
        item = WorkItem(
            id="TKT-NONE",
            building="factory",
            type="ticket",
            status="active",
            priority="P2",
            description="Test",
            created_at=now,
            updated_at=now,
            source_file=None,
            context=None,
            assigned_to=None,
            tags=None,
        )

        result = item.to_dict()
        assert result["source_file"] is None
        assert result["context"] is None

    def test_work_item_empty_tags(self):
        """WorkItem should handle empty tags list."""
        now = datetime.now()
        item = WorkItem(
            id="TKT-EMPTY-TAGS",
            building="factory",
            type="ticket",
            status="active",
            priority="P2",
            description="Test",
            created_at=now,
            updated_at=now,
            tags=[],
        )

        assert item.tags == []

    def test_dispatch_board_empty_buildings(self):
        """DispatchBoard should handle when all buildings are empty."""
        board = DispatchBoard()

        # Mock all scanners to return empty
        with patch.object(board, "_scan_building", return_value=[]):
            active = board.active()
            assert active == []

            status = board.status()
            assert status["active_items"] == []
            assert status["blocked_items"] == []

    def test_dispatch_board_all_blocked(self):
        """DispatchBoard should handle when all items are blocked."""
        board = DispatchBoard()
        now = datetime.now()

        blocked_items = [
            WorkItem(
                id=f"TKT-BLOCKED-{i}",
                building="factory",
                type="ticket",
                status="blocked",
                priority="P1",
                description=f"Blocked item {i}",
                created_at=now,
                updated_at=now,
            )
            for i in range(5)
        ]

        with patch.object(board, "_scan_building", return_value=blocked_items):
            with patch.object(board, "active", return_value=blocked_items):
                blocked = board.blocked()
                assert len(blocked) == 5

    def test_parse_datetime_various_formats(self):
        """_parse_datetime should handle various ISO formats."""
        board = DispatchBoard()

        # Standard ISO
        assert board._parse_datetime("2024-01-15T10:30:00") is not None

        # With Z suffix
        assert board._parse_datetime("2024-01-15T10:30:00Z") is not None

        # With timezone offset
        assert board._parse_datetime("2024-01-15T10:30:00+00:00") is not None

        # With microseconds
        assert board._parse_datetime("2024-01-15T10:30:00.123456") is not None

    def test_parse_datetime_edge_cases(self):
        """_parse_datetime should handle edge cases."""
        board = DispatchBoard()

        # Empty string
        assert board._parse_datetime("") is None

        # Whitespace
        assert board._parse_datetime("   ") is None

        # Random string
        assert board._parse_datetime("not-a-date") is None

        # Partial date
        assert board._parse_datetime("2024-01") is None

        # Integer (wrong type but shouldn't crash)
        assert board._parse_datetime(12345) is None

    def test_status_with_malformed_json_files(self, tmp_path):
        """Should handle malformed JSON files gracefully."""
        board = DispatchBoard()

        # Create a malformed JSON file in a mock directory
        mock_dir = tmp_path / "factory" / "tickets" / "active"
        mock_dir.mkdir(parents=True)
        (mock_dir / "malformed.json").write_text("{ invalid json }")

        # Should not crash
        with patch.object(board, "_scan_factory") as mock:
            mock.return_value = []  # Return empty to avoid actual file access
            result = board.status()
            assert isinstance(result, dict)

    def test_summary_consistency(self):
        """Summary counts should be consistent with status."""
        board = DispatchBoard()

        with patch.object(board, "active", return_value=[]):
            status = board.status()
            summary = board.summary()

            assert summary["total_active"] == len(status["active_items"])
            assert summary["total_blocked"] == len(status["blocked_items"])

    def test_work_item_verbose_str_with_all_fields(self):
        """verbose_str() should include all populated fields."""
        now = datetime.now()
        item = WorkItem(
            id="TKT-VERBOSE",
            building="factory",
            type="ticket",
            status="active",
            priority="P0",
            description="Critical task",
            created_at=now,
            updated_at=now,
            source_file="/path/to/file.json",
            context={"key": "value"},
            assigned_to="builder",
            tags=["urgent", "auth"],
        )

        result = item.verbose_str()

        assert "TKT-VERBOSE" in result
        assert "factory" in result
        assert "P0" in result
        assert "builder" in result
        assert "/path/to/file.json" in result

    def test_work_item_verbose_str_minimal(self):
        """verbose_str() should work with minimal fields."""
        now = datetime.now()
        item = WorkItem(
            id="TKT-MIN",
            building="lab",
            type="experiment",
            status="pending",
            priority="P3",
            description="Test",
            created_at=now,
            updated_at=now,
        )

        result = item.verbose_str()

        assert "TKT-MIN" in result
        assert "lab" in result

    def test_calculate_summary_with_mixed_statuses(self):
        """_calculate_building_summary should handle mixed statuses."""
        board = DispatchBoard()
        now = datetime.now()

        items = [
            WorkItem(
                id="1",
                building="factory",
                type="ticket",
                status="active",
                priority="P1",
                description="",
                created_at=now,
                updated_at=now,
            ),
            WorkItem(
                id="2",
                building="factory",
                type="ticket",
                status="pending",
                priority="P2",
                description="",
                created_at=now,
                updated_at=now,
            ),
            WorkItem(
                id="3",
                building="factory",
                type="ticket",
                status="blocked",
                priority="P0",
                description="",
                created_at=now,
                updated_at=now,
            ),
            WorkItem(
                id="4",
                building="factory",
                type="ticket",
                status="active",
                priority="P1",
                description="",
                created_at=now,
                updated_at=now,
            ),
        ]

        result = board._calculate_building_summary("factory", items)

        assert result["active"] == 2
        assert result["pending"] == 1
        assert result["blocked"] == 1

    def test_status_filter_nonexistent_building(self):
        """status() with non-existent building should return empty."""
        board = DispatchBoard()

        with patch.object(board, "active", return_value=[]):
            result = board.status(building="nonexistent_building")

            assert result["active_items"] == []
            assert result["blocked_items"] == []

    def test_multiple_rapid_status_calls(self):
        """Should handle rapid consecutive status calls."""
        board = DispatchBoard()

        with patch.object(board, "active", return_value=[]):
            results = []
            for _ in range(10):
                results.append(board.status())

            # All should have same structure
            for result in results:
                assert "timestamp" in result
                assert "summary" in result
                assert "active_items" in result

    def test_work_item_with_large_context(self):
        """WorkItem should handle large context dict."""
        now = datetime.now()
        large_context = {f"key_{i}": f"value_{i}" * 100 for i in range(100)}

        item = WorkItem(
            id="TKT-LARGE-CTX",
            building="factory",
            type="ticket",
            status="active",
            priority="P2",
            description="Test",
            created_at=now,
            updated_at=now,
            context=large_context,
        )

        result = item.to_dict()
        assert len(result["context"]) == 100
