#!/usr/bin/env python3
"""
Quality Checker - Validates output quality and triggers escalation.

Checks output against quality thresholds and recommends escalation when needed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional
import re


# Module-level quality log for tracking trends
_quality_log: list[dict] = []


class QualityDimension(Enum):
    """Dimensions of quality assessment."""
    COMPLETENESS = "completeness"  # Did it answer the question?
    ACCURACY = "accuracy"          # Is the answer correct?
    CLARITY = "clarity"            # Is it clear and well-structured?
    RELEVANCE = "relevance"        # Is it relevant to the task?
    FORMAT = "format"              # Does it follow expected format?


@dataclass
class QualityResult:
    """Result of quality assessment."""
    score: float  # 0.0 to 1.0
    passed: bool
    dimensions: dict[str, float]
    issues: list[str]
    recommendation: str


class QualityChecker:
    """
    Checks output quality using heuristics.

    Note: Full quality assessment would use an LLM, but this provides
    fast heuristic checks that can run locally.
    """

    # Default thresholds
    DEFAULT_PASS_THRESHOLD = 0.7
    ESCALATION_THRESHOLD = 0.5

    def __init__(self, pass_threshold: float = DEFAULT_PASS_THRESHOLD):
        """
        Initialize the quality checker.

        Args:
            pass_threshold: Minimum score to pass (0.0-1.0)
        """
        self.pass_threshold = pass_threshold

    def check(
        self,
        output: str,
        expected_format: Optional[str] = None,
        min_length: int = 10,
        max_length: Optional[int] = None,
        required_keywords: Optional[list[str]] = None,
    ) -> QualityResult:
        """
        Check output quality.

        Args:
            output: The output to check
            expected_format: Expected format (json, markdown, code, etc.)
            min_length: Minimum acceptable length
            max_length: Maximum acceptable length
            required_keywords: Keywords that must appear

        Returns:
            QualityResult with score and issues
        """
        dimensions = {}
        issues = []

        # Completeness check (length-based)
        completeness = self._check_completeness(output, min_length, max_length)
        dimensions[QualityDimension.COMPLETENESS.value] = completeness
        if completeness < 0.5:
            issues.append(f"Output too short ({len(output)} chars)")

        # Format check
        format_score = self._check_format(output, expected_format)
        dimensions[QualityDimension.FORMAT.value] = format_score
        if format_score < 0.5:
            issues.append(f"Format mismatch: expected {expected_format}")

        # Relevance check (keyword-based)
        relevance = self._check_relevance(output, required_keywords)
        dimensions[QualityDimension.RELEVANCE.value] = relevance
        if relevance < 0.5 and required_keywords:
            missing = [k for k in required_keywords if k.lower() not in output.lower()]
            issues.append(f"Missing keywords: {missing[:3]}")

        # Clarity check (basic heuristics)
        clarity = self._check_clarity(output)
        dimensions[QualityDimension.CLARITY.value] = clarity
        if clarity < 0.5:
            issues.append("Output lacks clarity or structure")

        # Calculate overall score
        weights = {
            QualityDimension.COMPLETENESS.value: 0.3,
            QualityDimension.FORMAT.value: 0.2,
            QualityDimension.RELEVANCE.value: 0.3,
            QualityDimension.CLARITY.value: 0.2,
        }

        score = sum(dimensions.get(k, 0.5) * w for k, w in weights.items())
        passed = score >= self.pass_threshold

        # Generate recommendation
        if passed:
            recommendation = "Output passes quality check"
        elif score >= self.ESCALATION_THRESHOLD:
            recommendation = "Consider retry or minor revision"
        else:
            recommendation = "Recommend escalation to higher tier"

        return QualityResult(
            score=score,
            passed=passed,
            dimensions=dimensions,
            issues=issues,
            recommendation=recommendation,
        )

    def _check_completeness(
        self,
        output: str,
        min_length: int,
        max_length: Optional[int],
    ) -> float:
        """Check output completeness based on length."""
        length = len(output.strip())

        if length < min_length:
            return max(0.0, length / min_length)

        if max_length and length > max_length:
            return max(0.5, 1.0 - (length - max_length) / max_length)

        return 1.0

    def _check_format(self, output: str, expected_format: Optional[str]) -> float:
        """Check if output matches expected format."""
        if not expected_format:
            return 1.0

        output_stripped = output.strip()

        if expected_format == "json":
            try:
                import json
                json.loads(output_stripped)
                return 1.0
            except json.JSONDecodeError:
                return 0.0

        if expected_format == "markdown":
            # Check for markdown markers
            has_headers = bool(re.search(r"^#+\s", output, re.MULTILINE))
            has_lists = bool(re.search(r"^[\-\*]\s", output, re.MULTILINE))
            has_code = "```" in output
            score = sum([has_headers, has_lists, has_code]) / 3
            return max(0.3, score)  # Minimum score for any text

        if expected_format == "code":
            # Check for code indicators
            has_functions = bool(re.search(r"def \w+|function \w+|const \w+", output))
            has_blocks = bool(re.search(r"[\{\}]|\bif\b|\bfor\b|\bwhile\b", output))
            return 0.5 + 0.5 * (has_functions or has_blocks)

        return 1.0  # Unknown format, assume OK

    def _check_relevance(
        self,
        output: str,
        required_keywords: Optional[list[str]],
    ) -> float:
        """Check if output contains required keywords."""
        if not required_keywords:
            return 1.0

        output_lower = output.lower()
        found = sum(1 for k in required_keywords if k.lower() in output_lower)
        return found / len(required_keywords)

    def _check_clarity(self, output: str) -> float:
        """Check output clarity using heuristics."""
        # Basic clarity checks
        scores = []

        # Has some structure (paragraphs, lists, or sections)
        has_structure = bool(re.search(r"\n\n|\n[\-\*]|\n#+", output))
        scores.append(0.8 if has_structure else 0.5)

        # Not too repetitive
        words = output.lower().split()
        if len(words) > 10:
            unique_ratio = len(set(words)) / len(words)
            scores.append(min(1.0, unique_ratio * 2))
        else:
            scores.append(0.7)

        # Has complete sentences (ends with punctuation)
        has_endings = bool(re.search(r"[.!?](\s|$)", output))
        scores.append(0.8 if has_endings else 0.4)

        return sum(scores) / len(scores)


# Convenience functions
def check_quality(
    output: str,
    expected_format: Optional[str] = None,
    min_length: int = 10,
    required_keywords: Optional[list[str]] = None,
    threshold: float = 0.7,
) -> QualityResult:
    """
    Check output quality.

    Convenience function for quick quality checks.
    """
    checker = QualityChecker(pass_threshold=threshold)
    return checker.check(
        output,
        expected_format=expected_format,
        min_length=min_length,
        required_keywords=required_keywords,
    )


def should_escalate(quality_result: QualityResult) -> bool:
    """Check if quality result indicates escalation is needed."""
    return not quality_result.passed and quality_result.score < 0.5


def record_quality_score(
    request_id: str,
    score: float,
    dimensions: Optional[dict] = None,
) -> None:
    """
    Record a quality score for tracking trends.

    Args:
        request_id: Unique identifier for the request
        score: Overall quality score (0.0-1.0)
        dimensions: Optional dict of dimension scores
    """
    record = {
        "request_id": request_id,
        "score": score,
        "dimensions": dimensions or {},
        "timestamp": datetime.now(),
        "building": dimensions.get("building") if dimensions else None,
    }
    _quality_log.append(record)


def get_quality_trends(
    building: Optional[str] = None,
    window_days: int = 7,
) -> dict:
    """
    Get quality trends over time.

    Args:
        building: Optional building name to filter by
        window_days: Number of days to look back (default: 7)

    Returns:
        Dict with keys: avg, min, max, count
    """
    cutoff = datetime.now() - timedelta(days=window_days)

    # Filter records by time window and building
    filtered = [
        r for r in _quality_log
        if r["timestamp"] >= cutoff
        and (building is None or r.get("building") == building)
    ]

    if not filtered:
        return {
            "avg": 0.0,
            "min": 0.0,
            "max": 0.0,
            "count": 0,
        }

    scores = [r["score"] for r in filtered]

    return {
        "avg": sum(scores) / len(scores),
        "min": min(scores),
        "max": max(scores),
        "count": len(scores),
    }


def should_escalate_tier(building: str) -> bool:
    """
    Check if a building should escalate to a higher tier.

    Returns True if average quality score for building is below 0.6
    over last 10 requests.

    Args:
        building: Building name to check

    Returns:
        True if escalation recommended, False otherwise
    """
    # Get last 10 requests for this building
    building_records = [
        r for r in _quality_log
        if r.get("building") == building
    ]

    # Take last 10
    recent = building_records[-10:] if len(building_records) >= 10 else building_records

    if not recent:
        return False

    avg_score = sum(r["score"] for r in recent) / len(recent)
    return avg_score < 0.6


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Quality Checker")
    parser.add_argument("--text", "-t", help="Text to check")
    parser.add_argument("--format", "-f", help="Expected format")
    parser.add_argument("--keywords", "-k", nargs="*", help="Required keywords")

    args = parser.parse_args()

    if args.text:
        result = check_quality(
            args.text,
            expected_format=args.format,
            required_keywords=args.keywords,
        )
        print(f"Score: {result.score:.2f}")
        print(f"Passed: {result.passed}")
        print(f"Issues: {result.issues}")
        print(f"Recommendation: {result.recommendation}")
    else:
        print("Quality Checker loaded successfully")
        print("Use --text to check a specific output")
