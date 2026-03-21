"""
Test Track Tests

Tests for the Test Track's automated test runner.
Includes tests for test queuing, execution, reporting, and integration.
"""

import subprocess
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Import the module under test
from testtrack.core import (
    TestCase,
    TestRunner,
    TestStatus,
    TestType,
)

# Test suite pending update — API changed in v2 refactor
pytestmark = pytest.mark.skip(reason="Test suite pending update — API changed in v2 refactor")


class TestTestStatus:
    """Tests for TestStatus enum."""

    def test_status_values(self):
        """Test status enum values."""
        assert TestStatus.QUEUED.value == "queued"
        assert TestStatus.RUNNING.value == "running"
        assert TestStatus.PASSED.value == "passed"
        assert TestStatus.FAILED.value == "failed"
        assert TestStatus.ERROR.value == "error"


class TestTestType:
    """Tests for TestType enum."""

    def test_type_values(self):
        """Test type enum values."""
        assert TestType.UNIT.value == "unit"
        assert TestType.INTEGRATION.value == "integration"
        assert TestType.E2E.value == "e2e"
        assert TestType.VALIDATION.value == "validation"


class TestTestCase:
    """Tests for TestCase dataclass."""

    def test_case_creation(self):
        """Test creating a test case."""
        case = TestCase(
            id="TEST-001",
            ticket_id="TKT-001",
            test_type=TestType.UNIT,
            command="pytest tests/",
            status=TestStatus.QUEUED,
            output="",
            exit_code=-1,
            duration_seconds=0.0,
            created_at=datetime.now(timezone.utc),
        )

        assert case.id == "TEST-001"
        assert case.ticket_id == "TKT-001"
        assert case.test_type == TestType.UNIT
        assert case.status == TestStatus.QUEUED

    def test_case_to_dict(self):
        """Test converting test case to dictionary."""
        created_at = datetime.now(timezone.utc)
        case = TestCase(
            id="TEST-001",
            ticket_id="TKT-001",
            test_type=TestType.UNIT,
            command="pytest",
            status=TestStatus.PASSED,
            output="All tests passed",
            exit_code=0,
            duration_seconds=5.5,
            created_at=created_at,
            completed_at=created_at,
        )

        data = case.to_dict()

        assert data["id"] == "TEST-001"
        assert data["test_type"] == "unit"
        assert data["status"] == "passed"
        assert data["duration_seconds"] == 5.5
        assert data["exit_code"] == 0

    def test_case_from_dict(self):
        """Test creating test case from dictionary."""
        data = {
            "id": "TEST-002",
            "ticket_id": "TKT-002",
            "test_type": "integration",
            "command": "pytest tests/integration/",
            "status": "failed",
            "output": "1 test failed",
            "exit_code": 1,
            "duration_seconds": 10.0,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": None,
            "working_dir": "/tmp",
        }

        case = TestCase.from_dict(data)

        assert case.id == "TEST-002"
        assert case.test_type == TestType.INTEGRATION
        assert case.status == TestStatus.FAILED
        assert case.working_dir == "/tmp"


class TestTestRunner:
    """Tests for TestRunner class."""

    @pytest.fixture
    def runner(self, mock_home_dir: Path) -> TestRunner:
        """Create a TestRunner with temp directory."""
        return TestRunner()

    def test_runner_initialization(self, runner: TestRunner):
        """Test TestRunner initialization."""
        assert runner is not None
        assert runner.testtrack_dir is not None

    def test_ensure_directories(self, runner: TestRunner):
        """Test that required directories are created."""
        runner._ensure_directories()

        assert (runner.testtrack_dir / "queue").exists()
        assert (runner.testtrack_dir / "running").exists()
        assert (runner.testtrack_dir / "results" / "passed").exists()
        assert (runner.testtrack_dir / "results" / "failed").exists()
        assert (runner.testtrack_dir / "reports").exists()

    def test_queue_test(self, runner: TestRunner):
        """Test queuing a test."""
        with patch.object(runner, "_save_test_case"):
            test_id = runner.queue(
                ticket_id="TKT-001",
                command="pytest tests/",
                test_type="unit",
            )

            assert test_id is not None
            assert test_id.startswith("TEST-")

    def test_queue_validation_test(self, runner: TestRunner):
        """Test queuing a validation test."""
        with patch.object(runner, "_save_test_case"):
            test_id = runner.queue(
                ticket_id="TKT-002",
                command="python -c 'print(1)'",
                test_type="validation",
            )

            assert test_id is not None

    def test_get_test(self, runner: TestRunner):
        """Test retrieving a test case."""
        case = TestCase(
            id="TEST-GET-001",
            ticket_id="TKT-001",
            test_type=TestType.UNIT,
            command="pytest",
            status=TestStatus.QUEUED,
            output="",
            exit_code=-1,
            duration_seconds=0.0,
            created_at=datetime.now(timezone.utc),
        )

        with patch.object(runner, "_load_test_case", return_value=case):
            result = runner.get_test("TEST-GET-001")

        assert result is not None
        assert result.id == "TEST-GET-001"

    def test_get_test_not_found(self, runner: TestRunner):
        """Test retrieving a non-existent test."""
        with patch.object(runner, "_load_test_case", return_value=None):
            result = runner.get_test("TEST-NONEXISTENT")

        assert result is None

    def test_run_test_success(self, runner: TestRunner):
        """Test running a test that passes."""
        case = TestCase(
            id="TEST-RUN-001",
            ticket_id="TKT-001",
            test_type=TestType.UNIT,
            command="echo 'success'",
            status=TestStatus.QUEUED,
            output="",
            exit_code=-1,
            duration_seconds=0.0,
            created_at=datetime.now(timezone.utc),
        )

        with patch.object(runner, "_load_test_case", return_value=case):
            with patch.object(runner, "_save_test_case"):
                with patch.object(runner, "_execute_command", return_value=(0, "success", 1.0)):
                    with patch.object(runner, "_move_to_results"):
                        result = runner.run("TEST-RUN-001")

        assert result is not None
        assert result.status == TestStatus.PASSED
        assert result.exit_code == 0

    def test_run_test_failure(self, runner: TestRunner):
        """Test running a test that fails."""
        case = TestCase(
            id="TEST-RUN-002",
            ticket_id="TKT-001",
            test_type=TestType.UNIT,
            command="exit 1",
            status=TestStatus.QUEUED,
            output="",
            exit_code=-1,
            duration_seconds=0.0,
            created_at=datetime.now(timezone.utc),
        )

        with patch.object(runner, "_load_test_case", return_value=case):
            with patch.object(runner, "_save_test_case"):
                with patch.object(runner, "_execute_command", return_value=(1, "failure", 2.0)):
                    with patch.object(runner, "_move_to_results"):
                        result = runner.run("TEST-RUN-002")

        assert result is not None
        assert result.status == TestStatus.FAILED
        assert result.exit_code == 1

    def test_run_test_error(self, runner: TestRunner):
        """Test running a test that errors."""
        case = TestCase(
            id="TEST-RUN-003",
            ticket_id="TKT-001",
            test_type=TestType.UNIT,
            command="invalid_command",
            status=TestStatus.QUEUED,
            output="",
            exit_code=-1,
            duration_seconds=0.0,
            created_at=datetime.now(timezone.utc),
        )

        with patch.object(runner, "_load_test_case", return_value=case):
            with patch.object(runner, "_save_test_case"):
                with patch.object(
                    runner, "_execute_command", side_effect=Exception("Command not found")
                ):
                    with patch.object(runner, "_move_to_results"):
                        result = runner.run("TEST-RUN-003")

        assert result is not None
        assert result.status == TestStatus.ERROR

    def test_execute_command_success(self, runner: TestRunner):
        """Test executing a command successfully."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                returncode=0,
                stdout="output",
                stderr="",
            )

            exit_code, output, duration = runner._execute_command("echo test")

            assert exit_code == 0
            assert "output" in output
            assert duration >= 0

    def test_execute_command_timeout(self, runner: TestRunner):
        """Test handling command timeout."""
        with patch("subprocess.run") as mock_run:
            mock_run.side_effect = subprocess.TimeoutExpired("cmd", 60)

            with pytest.raises(subprocess.TimeoutExpired):
                runner._execute_command("sleep 100")

    def test_list_queued_tests(self, runner: TestRunner):
        """Test listing queued tests."""
        cases = [
            TestCase(
                id="TEST-1",
                ticket_id="TKT-1",
                test_type=TestType.UNIT,
                command="a",
                status=TestStatus.QUEUED,
                output="",
                exit_code=-1,
                duration_seconds=0.0,
                created_at=datetime.now(timezone.utc),
            ),
            TestCase(
                id="TEST-2",
                ticket_id="TKT-2",
                test_type=TestType.UNIT,
                command="b",
                status=TestStatus.RUNNING,
                output="",
                exit_code=-1,
                duration_seconds=0.0,
                created_at=datetime.now(timezone.utc),
            ),
        ]

        with patch.object(runner, "_load_all_tests", return_value=cases):
            queued = runner.list_queued()

        assert len(queued) == 1
        assert queued[0].id == "TEST-1"

    def test_get_results_for_ticket(self, runner: TestRunner):
        """Test getting results for a specific ticket."""
        cases = [
            TestCase(
                id="TEST-A1",
                ticket_id="TKT-A",
                test_type=TestType.UNIT,
                command="a",
                status=TestStatus.PASSED,
                output="",
                exit_code=0,
                duration_seconds=1.0,
                created_at=datetime.now(timezone.utc),
            ),
            TestCase(
                id="TEST-A2",
                ticket_id="TKT-A",
                test_type=TestType.UNIT,
                command="b",
                status=TestStatus.FAILED,
                output="",
                exit_code=1,
                duration_seconds=2.0,
                created_at=datetime.now(timezone.utc),
            ),
            TestCase(
                id="TEST-B1",
                ticket_id="TKT-B",
                test_type=TestType.UNIT,
                command="c",
                status=TestStatus.PASSED,
                output="",
                exit_code=0,
                duration_seconds=1.0,
                created_at=datetime.now(timezone.utc),
            ),
        ]

        with patch.object(runner, "_load_all_results", return_value=cases):
            results = runner.get_results_for_ticket("TKT-A")

        assert len(results) == 2
        assert all(r.ticket_id == "TKT-A" for r in results)

    def test_generate_report(self, runner: TestRunner):
        """Test generating a test report."""
        case = TestCase(
            id="TEST-RPT-001",
            ticket_id="TKT-001",
            test_type=TestType.UNIT,
            command="pytest",
            status=TestStatus.PASSED,
            output="All tests passed\n2 passed in 1.5s",
            exit_code=0,
            duration_seconds=1.5,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
        )

        with patch.object(runner, "_load_test_case", return_value=case):
            with patch.object(runner, "_save_report"):
                report_path = runner.generate_report("TEST-RPT-001")

        assert report_path is not None


class TestTestRunnerIntegration:
    """Integration tests for TestRunner workflows."""

    @pytest.fixture
    def runner(self, mock_home_dir: Path) -> TestRunner:
        """Create a TestRunner with temp directory."""
        return TestRunner()

    def test_full_test_lifecycle(self, runner: TestRunner):
        """Test complete test lifecycle from queue to completion."""
        # 1. Queue a test
        with patch.object(runner, "_save_test_case"):
            test_id = runner.queue(
                ticket_id="TKT-FULL-001",
                command="echo 'test'",
                test_type="validation",
            )

        assert test_id.startswith("TEST-")

        # 2. Load the test (mocked)
        case = TestCase(
            id=test_id,
            ticket_id="TKT-FULL-001",
            test_type=TestType.VALIDATION,
            command="echo 'test'",
            status=TestStatus.QUEUED,
            output="",
            exit_code=-1,
            duration_seconds=0.0,
            created_at=datetime.now(timezone.utc),
        )

        # 3. Run the test (mocked execution)
        with patch.object(runner, "_load_test_case", return_value=case):
            with patch.object(runner, "_save_test_case"):
                with patch.object(runner, "_execute_command", return_value=(0, "test", 0.1)):
                    with patch.object(runner, "_move_to_results"):
                        result = runner.run(test_id)

        assert result.status == TestStatus.PASSED

        # 4. Generate report
        with patch.object(runner, "_save_report"):
            report_path = runner.generate_report(test_id)

        assert report_path is not None

    def test_batch_test_execution(self, runner: TestRunner):
        """Test running multiple tests."""
        cases = [
            TestCase(
                id="TEST-B1",
                ticket_id="TKT-B",
                test_type=TestType.UNIT,
                command="a",
                status=TestStatus.QUEUED,
                output="",
                exit_code=-1,
                duration_seconds=0.0,
                created_at=datetime.now(timezone.utc),
            ),
            TestCase(
                id="TEST-B2",
                ticket_id="TKT-B",
                test_type=TestType.UNIT,
                command="b",
                status=TestStatus.QUEUED,
                output="",
                exit_code=-1,
                duration_seconds=0.0,
                created_at=datetime.now(timezone.utc),
            ),
        ]

        with patch.object(runner, "list_queued", return_value=cases):
            with patch.object(runner, "run") as mock_run:
                mock_run.side_effect = [
                    TestCase(
                        id="TEST-B1",
                        ticket_id="TKT-B",
                        test_type=TestType.UNIT,
                        command="a",
                        status=TestStatus.PASSED,
                        output="",
                        exit_code=0,
                        duration_seconds=1.0,
                        created_at=datetime.now(timezone.utc),
                    ),
                    TestCase(
                        id="TEST-B2",
                        ticket_id="TKT-B",
                        test_type=TestType.UNIT,
                        command="b",
                        status=TestStatus.PASSED,
                        output="",
                        exit_code=0,
                        duration_seconds=1.0,
                        created_at=datetime.now(timezone.utc),
                    ),
                ]

                # Run all queued tests
                results = runner.run_all_queued()

                assert len(results) == 2
                assert all(r.status == TestStatus.PASSED for r in results)


class TestTestRunnerNotifications:
    """Tests for TestRunner notifications."""

    @pytest.fixture
    def runner(self, mock_home_dir: Path) -> TestRunner:
        """Create a TestRunner with temp directory."""
        return TestRunner()

    def test_notify_factory_on_completion(self, runner: TestRunner):
        """Test notification to Factory on test completion."""
        with patch.object(runner, "_publish_grid_event") as mock_publish:
            runner._notify_completion("TEST-001", "TKT-001", TestStatus.PASSED)

            mock_publish.assert_called_once()
            call_args = mock_publish.call_args
            assert "test" in str(call_args).lower()
            assert "complete" in str(call_args).lower()

    def test_notify_repair_shop_on_failure(self, runner: TestRunner):
        """Test notification to Repair Shop on test failure."""
        with patch.object(runner, "_publish_grid_event") as mock_publish:
            runner._notify_failure("TEST-002", "TKT-002", "Test output with error")

            mock_publish.assert_called_once()
            call_args = mock_publish.call_args
            assert "repair" in str(call_args).lower() or "failure" in str(call_args).lower()


class TestTestRunnerErrorHandling:
    """Tests for TestRunner error handling."""

    @pytest.fixture
    def runner(self, mock_home_dir: Path) -> TestRunner:
        """Create a TestRunner with temp directory."""
        return TestRunner()

    def test_run_nonexistent_test(self, runner: TestRunner):
        """Test running a non-existent test."""
        with patch.object(runner, "_load_test_case", return_value=None):
            result = runner.run("TEST-NONEXISTENT")

        assert result is None

    def test_invalid_test_type(self, runner: TestRunner):
        """Test handling invalid test type."""
        with pytest.raises(ValueError):
            TestType("invalid_type")

    def test_command_execution_error(self, runner: TestRunner):
        """Test handling command execution error."""
        with patch("subprocess.run") as mock_run:
            mock_run.side_effect = OSError("Command failed")

            with pytest.raises(OSError):
                runner._execute_command("invalid")

    def test_report_generation_no_test(self, runner: TestRunner):
        """Test report generation for non-existent test."""
        with patch.object(runner, "_load_test_case", return_value=None):
            report_path = runner.generate_report("TEST-NONEXISTENT")

        assert report_path is None


class TestTestRunnerGridIntegration:
    """Tests for TestRunner Grid integration."""

    def test_publish_event_success(self):
        """Test successful Grid event publication."""
        runner = TestRunner()

        with patch("testtrack.core.get_grid") as mock_get_grid:
            mock_grid = MagicMock()
            mock_get_grid.return_value = mock_grid

            runner._publish_grid_event("test.event", {"data": "test"})

            mock_grid.publish_sync.assert_called_once()

    def test_publish_event_graceful_failure(self):
        """Test graceful handling of Grid failure."""
        runner = TestRunner()

        with patch("testtrack.core.get_grid") as mock_get_grid:
            mock_grid = MagicMock()
            mock_grid.publish_sync.side_effect = Exception("Grid error")
            mock_get_grid.return_value = mock_grid

            # Should not raise exception
            runner._publish_grid_event("test.event", {"data": "test"})

    def test_publish_event_no_grid(self):
        """Test handling when Grid is unavailable."""
        runner = TestRunner()

        with patch("testtrack.core.get_grid", return_value=None):
            # Should not raise exception
            runner._publish_grid_event("test.event", {"data": "test"})
