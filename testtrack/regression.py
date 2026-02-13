"""Regression detection for test results.

Tracks test baselines and detects:
- New failures (tests that passed before but fail now)
- Flaky tests (tests that alternate pass/fail)
- Performance regressions (tests that got significantly slower)
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class TestResult:
    """Single test result."""

    name: str
    passed: bool
    duration_ms: float
    building: str

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "name": self.name,
            "passed": self.passed,
            "duration_ms": self.duration_ms,
            "building": self.building,
        }

    @classmethod
    def from_dict(cls, data: dict) -> TestResult:
        """Create from dictionary."""
        return cls(
            name=data["name"],
            passed=data["passed"],
            duration_ms=data["duration_ms"],
            building=data["building"],
        )


@dataclass
class RegressionReport:
    """Regression detection report."""

    new_failures: list[str]
    flaky_tests: list[str]
    perf_regressions: list[dict]
    summary: str


class RegressionDetector:
    """Detects regressions in test results."""

    def __init__(self, baselines_dir: Optional[Path] = None):
        """Initialize detector.

        Args:
            baselines_dir: Directory to store baselines. Defaults to testtrack/baselines/
        """
        if baselines_dir is None:
            baselines_dir = Path(__file__).parent / "baselines"
        self.baselines_dir = Path(baselines_dir)
        self.baselines_dir.mkdir(parents=True, exist_ok=True)

    def save_baseline(self, test_results: list[dict]) -> None:
        """Save current test results as baseline.

        Args:
            test_results: List of test result dicts
        """
        timestamp = datetime.now().isoformat()
        baseline_file = self.baselines_dir / f"baseline_{timestamp}.json"

        baseline_data = {
            "timestamp": timestamp,
            "results": test_results,
        }

        with open(baseline_file, "w") as f:
            json.dump(baseline_data, f, indent=2)

    def load_baseline(self) -> Optional[list[dict]]:
        """Load most recent baseline.

        Returns:
            List of test result dicts, or None if no baseline exists
        """
        baseline_files = sorted(self.baselines_dir.glob("baseline_*.json"))
        if not baseline_files:
            return None

        with open(baseline_files[-1]) as f:
            data = json.load(f)
            return data["results"]

    def detect_new_failures(
        self, current: list[dict], baseline: list[dict]
    ) -> list[str]:
        """Find tests that passed in baseline but fail now.

        Args:
            current: Current test results
            baseline: Baseline test results

        Returns:
            List of test names that are new failures
        """
        # Build lookup maps
        baseline_map = {r["name"]: r for r in baseline}
        current_map = {r["name"]: r for r in current}

        new_failures = []
        for name, current_result in current_map.items():
            baseline_result = baseline_map.get(name)
            if baseline_result is None:
                # New test, not a regression
                continue

            if baseline_result["passed"] and not current_result["passed"]:
                new_failures.append(name)

        return new_failures

    def detect_flaky_tests(self, history: list[list[dict]]) -> list[str]:
        """Find tests that alternate pass/fail.

        Args:
            history: List of test result lists (need 3+ runs)

        Returns:
            List of test names that are flaky
        """
        if len(history) < 3:
            return []

        # Track pass/fail pattern for each test
        test_patterns: dict[str, list[bool]] = {}

        for run_results in history:
            for result in run_results:
                name = result["name"]
                if name not in test_patterns:
                    test_patterns[name] = []
                test_patterns[name].append(result["passed"])

        # Detect flakiness: at least one pass and one fail
        flaky_tests = []
        for name, pattern in test_patterns.items():
            if len(pattern) >= 3:
                has_pass = any(pattern)
                has_fail = not all(pattern)
                if has_pass and has_fail:
                    flaky_tests.append(name)

        return flaky_tests

    def detect_performance_regressions(
        self, current: dict, baseline: dict, threshold: float = 0.2
    ) -> list[dict]:
        """Find tests that are >threshold slower.

        Args:
            current: Current test results as {name: duration_ms}
            baseline: Baseline test results as {name: duration_ms}
            threshold: Performance regression threshold (default: 0.2 = 20%)

        Returns:
            List of dicts with {name, baseline_ms, current_ms, slowdown_pct}
        """
        regressions = []

        for name, current_duration in current.items():
            baseline_duration = baseline.get(name)
            if baseline_duration is None:
                # New test, not a regression
                continue

            if baseline_duration == 0:
                # Avoid division by zero
                continue

            slowdown = (current_duration - baseline_duration) / baseline_duration
            if slowdown > threshold:
                regressions.append(
                    {
                        "name": name,
                        "baseline_ms": baseline_duration,
                        "current_ms": current_duration,
                        "slowdown_pct": slowdown * 100,
                    }
                )

        return regressions

    def compare(self, current_results: list[dict]) -> dict:
        """Run all detection and return report.

        Args:
            current_results: Current test results

        Returns:
            Dict with {new_failures, flaky_tests, perf_regressions, summary}
        """
        baseline = self.load_baseline()
        if baseline is None:
            return {
                "new_failures": [],
                "flaky_tests": [],
                "perf_regressions": [],
                "summary": "No baseline found. Run save_baseline() first.",
            }

        # Detect new failures
        new_failures = self.detect_new_failures(current_results, baseline)

        # Detect performance regressions
        current_perf = {r["name"]: r["duration_ms"] for r in current_results}
        baseline_perf = {r["name"]: r["duration_ms"] for r in baseline}
        perf_regressions = self.detect_performance_regressions(
            current_perf, baseline_perf
        )

        # Build summary
        summary_parts = []
        if new_failures:
            summary_parts.append(f"{len(new_failures)} new failure(s)")
        if perf_regressions:
            summary_parts.append(f"{len(perf_regressions)} performance regression(s)")

        if summary_parts:
            summary = "Regressions detected: " + ", ".join(summary_parts)
        else:
            summary = "No regressions detected"

        return {
            "new_failures": new_failures,
            "flaky_tests": [],  # Requires history tracking
            "perf_regressions": perf_regressions,
            "summary": summary,
        }
