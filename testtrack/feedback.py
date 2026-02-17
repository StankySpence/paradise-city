#!/usr/bin/env python3
"""
TestTrack Feedback - Records test outcomes for learning.

Feeds results back to Academy for routing improvements.
"""

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

FEEDBACK_DIR = Path.home() / ".autonomous" / "paradise-city" / "testtrack" / "feedback"


@dataclass
class TestFeedback:
    """Feedback from a test run."""

    test_name: str
    building: str
    passed: bool
    model_used: Optional[str]
    duration_ms: float
    error_type: Optional[str] = None
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()


class FeedbackRecorder:
    """Records test feedback for learning."""

    def __init__(self):
        FEEDBACK_DIR.mkdir(parents=True, exist_ok=True)

    def record(self, feedback: TestFeedback) -> Path:
        """Record a test feedback entry."""
        date_str = datetime.now().strftime("%Y-%m-%d")
        feedback_file = FEEDBACK_DIR / f"feedback-{date_str}.jsonl"

        with open(feedback_file, "a") as f:
            f.write(json.dumps(asdict(feedback)) + "\n")

        return feedback_file

    def get_stats(self, days: int = 7) -> dict:
        """Get aggregated stats for routing feedback."""
        stats = {
            "total_tests": 0,
            "passed": 0,
            "failed": 0,
            "by_building": {},
            "by_model": {},
            "common_errors": {},
        }

        for feedback_file in FEEDBACK_DIR.glob("feedback-*.jsonl"):
            for line in feedback_file.read_text().strip().split("\n"):
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue

                stats["total_tests"] += 1

                if entry.get("passed"):
                    stats["passed"] += 1
                else:
                    stats["failed"] += 1

                building = entry.get("building", "unknown")
                if building not in stats["by_building"]:
                    stats["by_building"][building] = {"passed": 0, "failed": 0}
                if entry.get("passed"):
                    stats["by_building"][building]["passed"] += 1
                else:
                    stats["by_building"][building]["failed"] += 1

                model = entry.get("model_used", "unknown")
                if model and model != "unknown":
                    if model not in stats["by_model"]:
                        stats["by_model"][model] = {"passed": 0, "failed": 0}
                    if entry.get("passed"):
                        stats["by_model"][model]["passed"] += 1
                    else:
                        stats["by_model"][model]["failed"] += 1

                error = entry.get("error_type")
                if error:
                    stats["common_errors"][error] = stats["common_errors"].get(error, 0) + 1

        return stats

    def get_routing_recommendations(self) -> list[str]:
        """Generate routing recommendations based on feedback."""
        stats = self.get_stats()
        recommendations = []

        # Check for model-specific issues
        for model, results in stats.get("by_model", {}).items():
            total = results["passed"] + results["failed"]
            if total > 5:
                fail_rate = results["failed"] / total
                if fail_rate > 0.3:
                    recommendations.append(
                        f"Model '{model}' has {fail_rate:.0%} failure rate - consider routing to different model"
                    )

        # Check for building-specific issues
        for building, results in stats.get("by_building", {}).items():
            total = results["passed"] + results["failed"]
            if total > 3 and results["failed"] > results["passed"]:
                recommendations.append(
                    f"Building '{building}' has high failure rate - investigate root cause"
                )

        # Check common errors
        for error, count in stats.get("common_errors", {}).items():
            if count >= 3:
                recommendations.append(
                    f"Error '{error}' occurred {count} times - consider adding specific handling"
                )

        return recommendations


def main():
    """CLI for feedback management."""
    import argparse

    parser = argparse.ArgumentParser(description="TestTrack Feedback Manager")
    subparsers = parser.add_subparsers(dest="command", help="Command")

    # Stats command
    subparsers.add_parser("stats", help="Show feedback statistics")

    # Recommendations command
    subparsers.add_parser("recommendations", help="Show routing recommendations")

    # Record command
    record_parser = subparsers.add_parser("record", help="Record test feedback")
    record_parser.add_argument("--test", required=True, help="Test name")
    record_parser.add_argument("--building", required=True, help="Building name")
    record_parser.add_argument("--passed", action="store_true", help="Test passed")
    record_parser.add_argument("--model", help="Model used")
    record_parser.add_argument("--duration", type=float, default=0.0, help="Duration in ms")
    record_parser.add_argument("--error", help="Error type if failed")

    args = parser.parse_args()
    recorder = FeedbackRecorder()

    if args.command == "stats":
        stats = recorder.get_stats()
        print(json.dumps(stats, indent=2))
    elif args.command == "recommendations":
        recs = recorder.get_routing_recommendations()
        if recs:
            for rec in recs:
                print(f"- {rec}")
        else:
            print("No recommendations (insufficient data or all systems healthy)")
    elif args.command == "record":
        feedback = TestFeedback(
            test_name=args.test,
            building=args.building,
            passed=args.passed,
            model_used=args.model,
            duration_ms=args.duration,
            error_type=args.error if not args.passed else None,
        )
        path = recorder.record(feedback)
        print(f"Recorded to {path}")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
