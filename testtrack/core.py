#!/usr/bin/env python3
"""
Paradise City Test Track - Automated Test Runner

USAGE:
    # As library
    from testtrack import TestRunner, TestStatus, TestType, TestCase

    runner = TestRunner()
    test_id = runner.queue("TKT-001", "pytest tests/", test_type="unit")
    result = runner.run(test_id)
    report = runner.report(test_id)

    # CLI
    python testtrack.py queue --ticket TKT-001 --validation "pytest tests/"
    python testtrack.py queue --ticket TKT-001 --validation "python -c 'print(1)'" --type unit
    python testtrack.py run                      # Run next test
    python testtrack.py run --test TEST-001      # Run specific test
    python testtrack.py run --all                # Run all queued
    python testtrack.py status --test TEST-001   # Check status
    python testtrack.py results                  # All results
    python testtrack.py results --ticket TKT-001 # Results for ticket
    python testtrack.py report --latest          # Latest report
"""

from __future__ import annotations

import argparse
import json
import secrets
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

# =============================================================================
# Lazy Governor/Registry Integration
# =============================================================================

_governor = None
_work_registry = None


def get_governor():
    """Lazily load Governor for cost tracking (graceful if unavailable)."""
    global _governor
    if _governor is None:
        try:
            from controltower.governor import get_governor as _get_gov

            _governor = _get_gov()
        except ImportError:
            _governor = None
    return _governor


def get_work_registry():
    """Lazily load WorkRegistry for work tracking (graceful if unavailable)."""
    global _work_registry
    if _work_registry is None:
        try:
            from controltower.registry import get_registry

            _work_registry = get_registry()
        except ImportError:
            _work_registry = None
    return _work_registry


# Grid integration (lazy load)
_grid = None


def get_grid():
    """Lazily load Grid for pub/sub (graceful if unavailable)."""
    global _grid
    if _grid is None:
        try:
            from controltower.grid import get_grid as _get_grid

            _grid = _get_grid(persist=True)
        except ImportError:
            _grid = None
    return _grid


def publish_event(topic: str, data: dict, source: str = "testtrack"):
    """Publish event to Grid (fire-and-forget)."""
    grid = get_grid()
    if grid:
        try:
            grid.publish_sync(topic, data, source)
        except Exception:
            pass  # Graceful degradation


class TestStatus(Enum):
    """Status of a test run."""

    QUEUED = "queued"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"


class TestType(Enum):
    """Type of test to run."""

    UNIT = "unit"
    INTEGRATION = "integration"
    E2E = "e2e"
    VALIDATION = "validation"  # Custom validation commands


@dataclass
class TestCase:
    """A test case with its execution state and results."""

    id: str
    ticket_id: str
    test_type: TestType
    command: str  # The test command to run
    status: TestStatus
    output: str
    exit_code: int
    duration_seconds: float
    created_at: datetime
    completed_at: Optional[datetime] = None
    working_dir: Optional[str] = None  # Directory to run command in

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "ticket_id": self.ticket_id,
            "test_type": self.test_type.value,
            "command": self.command,
            "status": self.status.value,
            "output": self.output,
            "exit_code": self.exit_code,
            "duration_seconds": self.duration_seconds,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "working_dir": self.working_dir,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TestCase":
        """Create from dictionary."""
        return cls(
            id=data["id"],
            ticket_id=data["ticket_id"],
            test_type=TestType(data["test_type"]),
            command=data["command"],
            status=TestStatus(data["status"]),
            output=data.get("output", ""),
            exit_code=data.get("exit_code", -1),
            duration_seconds=data.get("duration_seconds", 0.0),
            created_at=datetime.fromisoformat(data["created_at"]),
            completed_at=(
                datetime.fromisoformat(data["completed_at"]) if data.get("completed_at") else None
            ),
            working_dir=data.get("working_dir"),
        )


class TestRunner:
    """
    Automated test runner for Paradise City.

    Manages test queuing, execution, and reporting with
    integration to Factory and Repair Shop via Postal.
    """

    DEFAULT_TESTTRACK_DIR = Path.home() / ".autonomous" / "paradise-city" / "testtrack"

    def __init__(self, testtrack_dir: Optional[Path] = None):
        """
        Initialize the test runner.

        Args:
            testtrack_dir: Base directory for test data. Defaults to
                          ~/.autonomous/paradise-city/testtrack/
        """
        self.testtrack_dir = Path(testtrack_dir) if testtrack_dir else self.DEFAULT_TESTTRACK_DIR
        self._ensure_directories()

    def _ensure_directories(self) -> None:
        """Create required directories if they don't exist."""
        dirs = [
            self.testtrack_dir / "queue",
            self.testtrack_dir / "running",
            self.testtrack_dir / "results" / "passed",
            self.testtrack_dir / "results" / "failed",
            self.testtrack_dir / "reports",
        ]

        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)

    def _generate_test_id(self) -> str:
        """Generate a unique test ID."""
        now = datetime.now(timezone.utc)
        suffix = secrets.token_hex(4)
        return f"TEST-{now.strftime('%Y%m%d')}-{suffix}"

    def _get_test_path(self, test_id: str, location: str) -> Path:
        """Get the path to a test file in a specific location."""
        if location == "results":
            # Check both passed and failed
            passed = self.testtrack_dir / "results" / "passed" / f"{test_id}.json"
            failed = self.testtrack_dir / "results" / "failed" / f"{test_id}.json"
            if passed.exists():
                return passed
            if failed.exists():
                return failed
            return passed  # Default to passed path for new files
        return self.testtrack_dir / location / f"{test_id}.json"

    def _save_test(self, test: TestCase, location: str) -> None:
        """Save test to a specific location."""
        if location == "results":
            subdir = "passed" if test.status == TestStatus.PASSED else "failed"
            path = self.testtrack_dir / "results" / subdir / f"{test.id}.json"
        else:
            path = self._get_test_path(test.id, location)

        # Atomic write
        tmp_path = path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(test.to_dict(), indent=2))
        tmp_path.rename(path)

    # Alias for backward compatibility with tests
    _save_test_case = _save_test

    def _load_test(self, test_id: str, location: str) -> Optional[TestCase]:
        """Load test from a specific location."""
        path = self._get_test_path(test_id, location)
        if not path.exists():
            return None
        data = json.loads(path.read_text())
        return TestCase.from_dict(data)

    def _load_test_case(self, test_id: str) -> Optional[TestCase]:
        """Load test case by ID (backward compatibility with tests)."""
        # Check all locations
        for location in ["queue", "running", "results"]:
            test = self._load_test(test_id, location)
            if test:
                return test
        return None

    def _load_all_tests(self, status: str = None) -> list[TestCase]:
        """Load all tests from a location (backward compatibility with tests)."""
        tests = []
        if status:
            locations = [status]
        else:
            locations = ["queue", "running"]

        for location in locations:
            dir_path = self.testtrack_dir / location
            if dir_path.exists():
                for path in dir_path.glob("*.json"):
                    try:
                        data = json.loads(path.read_text())
                        tests.append(TestCase.from_dict(data))
                    except (json.JSONDecodeError, KeyError):
                        pass
        return tests

    def _load_all_results(self, ticket_id: str = None) -> list[TestCase]:
        """Load all test results (backward compatibility with tests)."""
        results = []
        results_dir = self.testtrack_dir / "results"

        for subdir in ["passed", "failed"]:
            subdir_path = results_dir / subdir
            if subdir_path.exists():
                for path in subdir_path.glob("*.json"):
                    try:
                        data = json.loads(path.read_text())
                        test = TestCase.from_dict(data)
                        if ticket_id is None or test.ticket_id == ticket_id:
                            results.append(test)
                    except (json.JSONDecodeError, KeyError):
                        pass
        return results

    def _remove_test(self, test_id: str, location: str) -> bool:
        """Remove test file from a location."""
        path = self._get_test_path(test_id, location)
        if path.exists():
            path.unlink()
            return True
        return False

    def _execute_command(self, command: str, working_dir: str = None) -> tuple[int, str, float]:
        """Execute a test command (backward compatibility with tests)."""
        import shlex
        import subprocess
        import time

        start_time = time.time()
        try:
            cmd_parts = shlex.split(command)
            result = subprocess.run(
                cmd_parts,
                shell=False,
                capture_output=True,
                text=True,
                timeout=300,
                cwd=working_dir,
            )
            duration = time.time() - start_time
            output = result.stdout + result.stderr
            return result.returncode, output, duration
        except subprocess.TimeoutExpired as e:
            duration = time.time() - start_time
            output = f"Timeout: {e}"
            return -1, output, duration
        except Exception as e:
            duration = time.time() - start_time
            return -1, str(e), duration

    def _move_to_results(self, test: TestCase) -> None:
        """Move test to results directory (backward compatibility with tests)."""
        # Test is already saved in results by _save_test when location="results"
        pass

    def _publish_grid_event(self, topic: str, data: dict) -> None:
        """Publish event to Grid (backward compatibility with tests)."""
        publish_event(topic, data)

    def _save_report(self, test_id: str, report: dict) -> Path:
        """Save a test report (backward compatibility with tests)."""
        reports_dir = self.testtrack_dir / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)

        report_path = (
            reports_dir
            / f"report-{test_id}-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
        )
        report_path.write_text(json.dumps(report, indent=2))
        return report_path

    def queue(
        self,
        ticket_id: str,
        validation_command: str = None,
        test_type: str = "validation",
        working_dir: Optional[str] = None,
        command: str = None,  # Alias for backward compatibility with tests
    ) -> str:
        """
        Queue a test for execution.

        Args:
            ticket_id: ID of the ticket/work item being tested
            validation_command: The command to run
            test_type: Type of test (unit, integration, e2e, validation)
            working_dir: Directory to run the command in
            command: Alias for validation_command (backward compatibility)

        Returns:
            test_id: Unique ID for tracking

        Raises:
            ValueError: If test_type is invalid
        """
        # Use command as alias for validation_command
        cmd = command if command is not None else validation_command
        if cmd is None:
            raise ValueError("Either 'validation_command' or 'command' must be provided")

        # Validate test type
        try:
            ttype = TestType(test_type)
        except ValueError:
            valid = [t.value for t in TestType]
            raise ValueError(f"Invalid test type: {test_type}. Must be one of: {valid}")

        # Create test case
        test_id = self._generate_test_id()
        test = TestCase(
            id=test_id,
            ticket_id=ticket_id,
            test_type=ttype,
            command=cmd,
            status=TestStatus.QUEUED,
            output="",
            exit_code=-1,
            duration_seconds=0.0,
            created_at=datetime.now(timezone.utc),
            working_dir=working_dir,
        )

        # Save to queue
        self._save_test(test, "queue")

        return test_id

    def run(self, test_id: Optional[str] = None) -> Optional[TestCase]:
        """
        Run a specific test or the next test in queue.

        Args:
            test_id: Specific test to run, or None for next in queue

        Returns:
            TestCase with results, or None if no tests available
        """
        # Get the test to run
        if test_id:
            test = self._load_test(test_id, "queue")
            if not test:
                # Check if already running or completed
                test = self._load_test(test_id, "running")
                if test:
                    return test  # Already running
                test = self._load_test(test_id, "results")
                return test  # Return completed result
        else:
            # Get next from queue (oldest first)
            test = self._get_next_queued()
            if not test:
                return None

        # Move to running
        self._remove_test(test.id, "queue")
        test.status = TestStatus.RUNNING
        self._save_test(test, "running")

        # Publish Grid event
        publish_event(
            "testtrack.test.started",
            {
                "test_id": test.id,
                "ticket_id": test.ticket_id,
                "test_type": test.test_type.value,
            },
        )

        # Governor: Request spawn before work
        # Estimated cost is minimal for test execution (local subprocess)
        estimated_cost = 0.001  # ~$0.001 for CPU time
        gov = get_governor()
        spawn_approved = True
        if gov:
            try:
                spawn_approved, spawn_msg = gov.request_spawn("testtrack", estimated_cost, "tester")
                if not spawn_approved:
                    # Log but don't block - tests should run regardless
                    print(f"Governor: {spawn_msg}", file=sys.stderr)
            except Exception as e:
                # Graceful degradation - continue without Governor
                print(f"Governor unavailable: {e}", file=sys.stderr)

        # WorkRegistry: Register work
        registry = get_work_registry()
        if registry:
            try:
                registry.register_work(
                    building="testtrack",
                    work_id=test.id,
                    topics=["test", test.test_type.value, test.ticket_id],
                    estimated_cost=estimated_cost,
                    description=f"Running {test.test_type.value} test: {test.command[:50]}",
                )
            except Exception:
                pass  # Graceful degradation

        # Execute the test
        start_time = time.time()
        try:
            # SECURITY: Parse command safely, no shell=True
            cmd_parts = shlex.split(test.command)
            result = subprocess.run(
                cmd_parts,
                shell=False,
                capture_output=True,
                text=True,
                timeout=300,  # 5 minute timeout
                cwd=test.working_dir,
            )
            test.output = result.stdout + result.stderr
            test.exit_code = result.returncode
            test.status = TestStatus.PASSED if result.returncode == 0 else TestStatus.FAILED
        except ValueError as e:
            # shlex.split failed - malformed command
            test.output = f"Invalid command format: {e}"
            test.exit_code = -1
            test.status = TestStatus.ERROR
        except subprocess.TimeoutExpired as e:
            test.output = f"Test timed out after 300 seconds\n{e.stdout or ''}\n{e.stderr or ''}"
            test.exit_code = -1
            test.status = TestStatus.ERROR
        except Exception as e:
            test.output = f"Error executing test: {e}"
            test.exit_code = -1
            test.status = TestStatus.ERROR

        test.duration_seconds = time.time() - start_time
        test.completed_at = datetime.now(timezone.utc)

        # Governor: Record actual cost
        if gov:
            try:
                # Actual cost based on duration (very minimal for local subprocess)
                actual_cost = test.duration_seconds * 0.0001  # ~$0.0001 per second
                gov.record_spend(
                    "testtrack",
                    actual_cost,
                    f"Test {test.id}: {test.status.value} ({test.duration_seconds:.1f}s)",
                )
            except Exception:
                pass  # Graceful degradation

        # WorkRegistry: Complete work
        if registry:
            try:
                registry.complete_work(test.id)
            except Exception:
                pass  # Graceful degradation

        # Move from running to results
        self._remove_test(test.id, "running")
        self._save_test(test, "results")

        # Publish Grid event for test completion
        if test.status == TestStatus.PASSED:
            publish_event(
                "testtrack.test.passed",
                {
                    "test_id": test.id,
                    "ticket_id": test.ticket_id,
                    "duration_seconds": test.duration_seconds,
                },
            )
        else:
            publish_event(
                "testtrack.test.failed",
                {
                    "test_id": test.id,
                    "ticket_id": test.ticket_id,
                    "status": test.status.value,
                    "exit_code": test.exit_code,
                },
            )

        # Auto-send failures to Repair Shop
        if test.status in (TestStatus.FAILED, TestStatus.ERROR):
            self._on_test_failed(test)

        return test

    def run_all(self) -> list[TestCase]:
        """
        Run all queued tests.

        Returns:
            List of TestCase results
        """
        results = []
        while True:
            result = self.run()
            if result is None:
                break
            results.append(result)
        return results

    # Backward compatibility aliases for tests
    run_all_queued = run_all

    def list_queued(self) -> list[TestCase]:
        """List all queued tests (backward compatibility with tests)."""
        tests = self._load_all_tests("queue")
        # Filter to only return tests with QUEUED status
        return [t for t in tests if t.status == TestStatus.QUEUED]

    def get_results_for_ticket(self, ticket_id: str) -> list[TestCase]:
        """Get results for a specific ticket (backward compatibility with tests)."""
        return self._load_all_results(ticket_id)

    def generate_report(self, test_id: str) -> Optional[Path]:
        """Generate a report for a test (backward compatibility with tests)."""
        test = self._load_test_case(test_id)
        if test is None:
            return None

        report = {
            "test_id": test.id,
            "ticket_id": test.ticket_id,
            "status": test.status.value,
            "output": test.output,
            "duration_seconds": test.duration_seconds,
        }
        return self._save_report(test_id, report)

    def _notify_completion(self, test_id: str, ticket_id: str, status: TestStatus) -> None:
        """Notify completion (backward compatibility with tests)."""
        self._publish_grid_event(
            "testtrack.test.completed",
            {
                "test_id": test_id,
                "ticket_id": ticket_id,
                "status": status.value,
            },
        )

    def _notify_failure(self, test_id: str, ticket_id: str, output: str) -> None:
        """Notify failure (backward compatibility with tests)."""
        self._publish_grid_event(
            "testtrack.test.failed",
            {
                "test_id": test_id,
                "ticket_id": ticket_id,
                "output": output[:200],
            },
        )

    def _on_test_failed(self, test: TestCase) -> Optional[str]:
        """
        Handle test failure by creating a Postal handoff to Repair Shop.

        Args:
            test: The failed test case

        Returns:
            Handoff ID if created, None if postal not available
        """
        try:
            # Import postal service - add project root to path
            project_root = Path(__file__).parent.parent
            import sys

            if str(project_root) not in sys.path:
                sys.path.insert(0, str(project_root))
            from postal import PostalService

            postal = PostalService()

            # Extract error info from output
            error_lines = test.output.strip().split("\n")
            error_summary = error_lines[-1] if error_lines else "Test failed"

            # Determine error type from output
            error_type = "unknown"
            for line in error_lines:
                if "Error" in line or "Exception" in line:
                    # Try to extract error type (e.g., "AssertionError")
                    parts = line.split(":")
                    if parts:
                        potential_type = parts[0].strip().split()[-1]
                        if "Error" in potential_type or "Exception" in potential_type:
                            error_type = potential_type
                            break

            payload = {
                "test_id": test.id,
                "ticket_id": test.ticket_id,
                "test_type": test.test_type.value,
                "command": test.command,
                "exit_code": test.exit_code,
                "output": test.output[:2000],  # Truncate long output
                "error_type": error_type,
                "error_summary": error_summary,
                "duration_seconds": test.duration_seconds,
            }

            context = {
                "source": "testtrack",
                "reason": "test_failed",
                "working_dir": test.working_dir,
            }

            handoff_id = postal.send(
                source="testtrack",
                destination="repairshop",
                work_item_id=test.ticket_id,
                payload=payload,
                context=context,
                priority="normal",
            )

            return handoff_id

        except ImportError:
            # Postal not available - silent fail
            return None
        except Exception as e:
            # Log but don't fail the test run
            print(f"Warning: Failed to create handoff to repairshop: {e}", file=sys.stderr)
            return None

    def _get_next_queued(self) -> Optional[TestCase]:
        """Get the next test in queue (oldest first)."""
        queue_dir = self.testtrack_dir / "queue"
        tests = []

        for path in queue_dir.glob("*.json"):
            data = json.loads(path.read_text())
            tests.append(TestCase.from_dict(data))

        if not tests:
            return None

        # Sort by created_at (oldest first)
        tests.sort(key=lambda t: t.created_at)
        return tests[0]

    def status(self, test_id: str) -> Optional[TestCase]:
        """
        Get the current status of a test.

        Args:
            test_id: ID of the test

        Returns:
            TestCase or None if not found
        """
        return self._load_test_case(test_id)

    # Alias for backward compatibility with tests
    get_test = status

    def results(self, ticket_id: Optional[str] = None) -> list[TestCase]:
        """
        Get test results.

        Args:
            ticket_id: If provided, filter by ticket ID

        Returns:
            List of TestCase results
        """
        results = []
        results_dir = self.testtrack_dir / "results"

        for subdir in ["passed", "failed"]:
            subdir_path = results_dir / subdir
            if subdir_path.exists():
                for path in subdir_path.glob("*.json"):
                    data = json.loads(path.read_text())
                    test = TestCase.from_dict(data)
                    if ticket_id is None or test.ticket_id == ticket_id:
                        results.append(test)

        # Sort by completed_at (newest first)
        results.sort(key=lambda t: t.completed_at or t.created_at, reverse=True)
        return results

    def report(self, test_id: Optional[str] = None) -> dict:
        """
        Generate a test report.

        Args:
            test_id: Specific test to report on, or None for summary

        Returns:
            Report dictionary
        """
        if test_id:
            test = self.status(test_id)
            if not test:
                return {"error": f"Test not found: {test_id}"}

            return {
                "type": "single",
                "test_id": test.id,
                "ticket_id": test.ticket_id,
                "test_type": test.test_type.value,
                "status": test.status.value,
                "command": test.command,
                "exit_code": test.exit_code,
                "duration_seconds": test.duration_seconds,
                "output": test.output,
                "created_at": test.created_at.isoformat(),
                "completed_at": test.completed_at.isoformat() if test.completed_at else None,
            }

        # Summary report
        all_results = self.results()
        queued = list((self.testtrack_dir / "queue").glob("*.json"))
        running = list((self.testtrack_dir / "running").glob("*.json"))

        passed = sum(1 for t in all_results if t.status == TestStatus.PASSED)
        failed = sum(1 for t in all_results if t.status == TestStatus.FAILED)
        errors = sum(1 for t in all_results if t.status == TestStatus.ERROR)

        report_data = {
            "type": "summary",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "queued": len(queued),
            "running": len(running),
            "completed": len(all_results),
            "passed": passed,
            "failed": failed,
            "errors": errors,
            "pass_rate": round(passed / len(all_results) * 100, 1) if all_results else 0,
            "recent_failures": [
                {
                    "test_id": t.id,
                    "ticket_id": t.ticket_id,
                    "command": t.command,
                    "exit_code": t.exit_code,
                }
                for t in all_results
                if t.status in (TestStatus.FAILED, TestStatus.ERROR)
            ][:5],
        }

        # Save report
        report_path = (
            self.testtrack_dir
            / "reports"
            / f"report-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
        )
        report_path.write_text(json.dumps(report_data, indent=2))

        return report_data

    def get_latest_report(self) -> Optional[dict]:
        """Get the most recent report."""
        reports_dir = self.testtrack_dir / "reports"
        reports = sorted(reports_dir.glob("report-*.json"), reverse=True)
        if reports:
            return json.loads(reports[0].read_text())
        return None

    def _measure_coverage(self, test_results: list[TestCase]) -> dict:
        """
        Measure test coverage across Paradise City buildings.

        Args:
            test_results: List of test results to analyze

        Returns:
            Dictionary with coverage metrics:
            - buildings_tested: List of building names with tests
            - buildings_untested: List of building names without tests
            - test_count_per_building: Dict mapping building name to test count
            - pass_rate_per_building: Dict mapping building name to pass rate (0-100)
        """
        # Known buildings in Paradise City
        known_buildings = [
            "controltower",
            "factory",
            "port",
            "customs",
            "immigration",
            "embassy",
            "rnd",
            "testtrack",
            "repairshop",
            "memory",
            "museum",
            "locksmith",
            "postal",
            "infrastructure",
            "streetsweeper",
        ]

        # Track tests per building
        building_tests = {building: [] for building in known_buildings}

        # Categorize tests by building based on command or working_dir
        for test in test_results:
            detected_building = None

            # Check working_dir first
            if test.working_dir:
                for building in known_buildings:
                    if building in test.working_dir:
                        detected_building = building
                        break

            # Check command if not found in working_dir
            if not detected_building:
                for building in known_buildings:
                    if building in test.command:
                        detected_building = building
                        break

            # Add to detected building
            if detected_building:
                building_tests[detected_building].append(test)

        # Calculate metrics
        test_count_per_building = {
            building: len(tests) for building, tests in building_tests.items()
        }

        buildings_tested = [
            building for building, count in test_count_per_building.items() if count > 0
        ]

        buildings_untested = [
            building for building, count in test_count_per_building.items() if count == 0
        ]

        pass_rate_per_building = {}
        for building, tests in building_tests.items():
            if tests:
                passed = sum(1 for t in tests if t.status == TestStatus.PASSED)
                pass_rate_per_building[building] = round(passed / len(tests) * 100, 1)
            else:
                pass_rate_per_building[building] = 0

        return {
            "buildings_tested": sorted(buildings_tested),
            "buildings_untested": sorted(buildings_untested),
            "test_count_per_building": test_count_per_building,
            "pass_rate_per_building": pass_rate_per_building,
        }

    def generate_coverage_report(self) -> str:
        """
        Generate a markdown coverage report and save to testtrack/reports/coverage.md.

        Returns:
            The markdown report as a string
        """
        # Get all test results
        all_results = self.results()

        # Calculate coverage
        coverage = self._measure_coverage(all_results)

        # Build markdown report
        lines = []
        lines.append("# Paradise City Test Coverage Report")
        lines.append(f"\nGenerated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
        lines.append(f"\nTotal Tests: {len(all_results)}")
        lines.append(f"Buildings Tested: {len(coverage['buildings_tested'])}/15")
        lines.append(f"Buildings Untested: {len(coverage['buildings_untested'])}/15")

        # Summary table
        lines.append("\n## Coverage Summary")
        lines.append("\n| Building | Tests | Pass Rate |")
        lines.append("|----------|-------|-----------|")

        for building in sorted(coverage["test_count_per_building"].keys()):
            test_count = coverage["test_count_per_building"][building]
            pass_rate = coverage["pass_rate_per_building"][building]
            if test_count > 0:
                lines.append(f"| {building} | {test_count} | {pass_rate}% |")
            else:
                lines.append(f"| {building} | 0 | N/A |")

        # Untested buildings
        if coverage["buildings_untested"]:
            lines.append("\n## Untested Buildings")
            for building in coverage["buildings_untested"]:
                lines.append(f"- {building}")

        # Recommendations
        lines.append("\n## Recommendations")
        if coverage["buildings_untested"]:
            lines.append("\nPriority: Add tests for untested buildings:")
            for building in coverage["buildings_untested"][:3]:  # Top 3
                lines.append(f"- {building}")

        # Low pass rate buildings
        low_pass_buildings = [
            (building, rate)
            for building, rate in coverage["pass_rate_per_building"].items()
            if coverage["test_count_per_building"][building] > 0 and rate < 80
        ]
        if low_pass_buildings:
            lines.append("\nImprove test quality for:")
            for building, rate in sorted(low_pass_buildings, key=lambda x: x[1])[:3]:
                lines.append(f"- {building} ({rate}% pass rate)")

        report = "\n".join(lines) + "\n"

        # Save to file
        coverage_path = self.testtrack_dir / "reports" / "coverage.md"
        coverage_path.write_text(report)

        return report

    def get_untested_buildings(self) -> list[str]:
        """
        Get list of buildings that have no test files.

        Returns:
            List of building names without any tests
        """
        all_results = self.results()
        coverage = self._measure_coverage(all_results)
        return coverage["buildings_untested"]


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Paradise City Test Track - Automated Test Runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s queue --ticket TKT-001 --validation "pytest tests/"
  %(prog)s queue --ticket TKT-001 --validation "python -c 'print(1)'" --type unit
  %(prog)s run                      # Run next test
  %(prog)s run --test TEST-001      # Run specific test
  %(prog)s run --all                # Run all queued
  %(prog)s status --test TEST-001   # Check status
  %(prog)s results                  # All results
  %(prog)s results --ticket TKT-001 # Results for ticket
  %(prog)s report --latest          # Latest report
        """,
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # queue command
    queue_parser = subparsers.add_parser("queue", help="Queue a test for execution")
    queue_parser.add_argument("--ticket", "-t", required=True, help="Ticket/work item ID")
    queue_parser.add_argument("--validation", "-v", required=True, help="Validation command to run")
    queue_parser.add_argument(
        "--type",
        default="validation",
        choices=["unit", "integration", "e2e", "validation"],
        help="Test type (default: validation)",
    )
    queue_parser.add_argument("--cwd", "-c", help="Working directory for command")

    # run command
    run_parser = subparsers.add_parser("run", help="Run tests")
    run_parser.add_argument("--test", help="Specific test ID to run")
    run_parser.add_argument(
        "--all", action="store_true", dest="run_all", help="Run all queued tests"
    )

    # status command
    status_parser = subparsers.add_parser("status", help="Check test status")
    status_parser.add_argument("--test", required=True, help="Test ID to check")

    # results command
    results_parser = subparsers.add_parser("results", help="Get test results")
    results_parser.add_argument("--ticket", help="Filter by ticket ID")

    # report command
    report_parser = subparsers.add_parser("report", help="Generate test report")
    report_parser.add_argument("--test", help="Report for specific test")
    report_parser.add_argument("--latest", action="store_true", help="Show latest saved report")

    args = parser.parse_args()
    runner = TestRunner()

    if args.command == "queue":
        try:
            test_id = runner.queue(
                ticket_id=args.ticket,
                validation_command=args.validation,
                test_type=args.type,
                working_dir=args.cwd,
            )
            print(f"Test queued: {test_id}")
            print(f"  Ticket: {args.ticket}")
            print(f"  Type: {args.type}")
            print(f"  Command: {args.validation}")
            if args.cwd:
                print(f"  Working dir: {args.cwd}")
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "run":
        if args.run_all:
            results = runner.run_all()
            if results:
                print(f"Ran {len(results)} test(s):")
                for r in results:
                    status_icon = "PASS" if r.status == TestStatus.PASSED else "FAIL"
                    print(f"  [{status_icon}] {r.id}: {r.ticket_id} ({r.duration_seconds:.2f}s)")
            else:
                print("No tests in queue")
        else:
            result = runner.run(args.test)
            if result:
                status_icon = "PASS" if result.status == TestStatus.PASSED else "FAIL"
                print(f"[{status_icon}] {result.id}")
                print(f"  Ticket: {result.ticket_id}")
                print(f"  Status: {result.status.value}")
                print(f"  Exit code: {result.exit_code}")
                print(f"  Duration: {result.duration_seconds:.2f}s")
                if result.output:
                    print(f"  Output:\n{result.output[:500]}")
                    if len(result.output) > 500:
                        print(f"  ... ({len(result.output)} chars total)")
            else:
                print("No tests available to run", file=sys.stderr)
                sys.exit(1)

    elif args.command == "status":
        test = runner.status(args.test)
        if test:
            print(json.dumps(test.to_dict(), indent=2))
        else:
            print(f"Test not found: {args.test}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "results":
        results = runner.results(args.ticket)
        if results:
            for r in results:
                status_icon = {
                    TestStatus.PASSED: "PASS",
                    TestStatus.FAILED: "FAIL",
                    TestStatus.ERROR: "ERR",
                    TestStatus.QUEUED: "WAIT",
                    TestStatus.RUNNING: "RUN",
                }.get(r.status, "???")
                print(f"[{status_icon}] {r.id}: {r.ticket_id}")
                print(f"      Type: {r.test_type.value}")
                print(f"      Command: {r.command}")
                print(f"      Duration: {r.duration_seconds:.2f}s")
                print()
        else:
            ticket_msg = f" for ticket {args.ticket}" if args.ticket else ""
            print(f"No results{ticket_msg}")

    elif args.command == "report":
        if args.latest:
            report = runner.get_latest_report()
            if report:
                print(json.dumps(report, indent=2))
            else:
                print("No reports found")
        else:
            report = runner.report(args.test)
            print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
