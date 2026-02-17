#!/usr/bin/env python3
"""
Pattern Recognizer - Detects cross-session patterns from feedback and memory.

Scans for:
- Failure clusters (repeated failures with same error patterns)
- Success patterns (successful task sequences that could become skills)
- Memory gaps (frequently searched but never found)
- Skill gaps (tasks requiring modes not yet mastered)

These patterns feed into the Forge for skill generation.

USAGE:
    python -m rnd.patterns scan              # Run all detection
    python -m rnd.patterns failures          # Scan failure clusters only
    python -m rnd.patterns successes         # Scan success patterns only
    python -m rnd.patterns gaps              # Scan memory/skill gaps
"""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


class PatternType(Enum):
    """Types of patterns we can detect."""

    FAILURE_CLUSTER = "failure_cluster"  # Repeated same failures
    SUCCESS_PATTERN = "success_pattern"  # Repeatable success sequences
    MEMORY_GAP = "memory_gap"  # Searched but not found
    SKILL_GAP = "skill_gap"  # Tasks needing unmastered modes


@dataclass
class DetectedPattern:
    """A pattern detected across sessions."""

    pattern_type: PatternType
    description: str
    occurrences: int
    confidence: float  # 0.0-1.0, based on sample size and consistency
    source_ids: list[str]  # Feedback task_ids or memory_ids
    suggested_skill: Optional[str] = None  # For skill generation
    error_signature: Optional[str] = None  # For failure clusters
    task_sequence: Optional[list[str]] = None  # For success patterns
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "pattern_type": self.pattern_type.value,
            "description": self.description,
            "occurrences": self.occurrences,
            "confidence": self.confidence,
            "source_ids": self.source_ids,
            "suggested_skill": self.suggested_skill,
            "error_signature": self.error_signature,
            "task_sequence": self.task_sequence,
            "created_at": self.created_at.isoformat(),
        }


class PatternRecognizer:
    """
    Detects cross-session patterns from feedback and memory data.

    Uses statistical analysis to find:
    - Clusters of similar failures
    - Repeatable success sequences
    - Gaps in memory/skills
    """

    # Thresholds
    MIN_OCCURRENCES = 3  # Minimum times to consider a pattern
    MIN_CONFIDENCE = 0.6  # Minimum confidence to report
    LOOKBACK_DAYS = 30  # How far back to scan

    def __init__(self, feedback=None, memory=None):
        """
        Initialize pattern recognizer.

        Args:
            feedback: Optional Feedback instance (lazy loads if None)
            memory: Optional Memory instance (lazy loads if None)
        """
        self._feedback = feedback
        self._memory = memory

    @property
    def feedback(self):
        """Lazy load Feedback."""
        if self._feedback is None:
            try:
                from controltower.feedback import get_feedback

                self._feedback = get_feedback()
            except ImportError:
                self._feedback = None
        return self._feedback

    @property
    def memory(self):
        """Lazy load Memory."""
        if self._memory is None:
            try:
                from memory import Memory

                self._memory = Memory()
            except ImportError:
                self._memory = None
        return self._memory

    def scan_failure_clusters(self, limit: int = 100) -> list[DetectedPattern]:
        """
        Find repeated failures with similar error patterns.

        Groups failures by:
        - Error type (AssertionError, TypeError, etc.)
        - Error message similarity
        - Task type

        Returns patterns where same error occurs 3+ times.
        """
        if self.feedback is None:
            return []

        # Get recent failures
        outcomes = self.feedback.get_outcomes(limit=limit)
        failures = [o for o in outcomes if not o.success and o.error]

        if not failures:
            return []

        # Group by error type and normalized message
        clusters: dict[str, list] = defaultdict(list)

        for failure in failures:
            # Extract error type from message
            error_type = "Unknown"
            if ":" in failure.error:
                error_type = failure.error.split(":")[0].strip()

            # Normalize error message (remove line numbers, paths)
            normalized = self._normalize_error(failure.error)
            key = f"{error_type}|{normalized[:100]}"
            clusters[key].append(failure)

        # Find clusters that meet threshold
        patterns = []
        for key, cluster_failures in clusters.items():
            if len(cluster_failures) >= self.MIN_OCCURRENCES:
                error_type, normalized = key.split("|", 1)

                # Calculate confidence based on cluster size and recency
                confidence = min(1.0, len(cluster_failures) / 10)

                patterns.append(
                    DetectedPattern(
                        pattern_type=PatternType.FAILURE_CLUSTER,
                        description=f"Repeated {error_type} failures: {normalized[:50]}...",
                        occurrences=len(cluster_failures),
                        confidence=confidence,
                        source_ids=[f.task_id for f in cluster_failures],
                        error_signature=key,
                        suggested_skill=f"fix_{error_type.lower()}_errors",
                    )
                )

        return sorted(patterns, key=lambda p: -p.occurrences)

    def scan_success_patterns(self, limit: int = 100) -> list[DetectedPattern]:
        """
        Find successful task sequences that could become skills.

        Looks for:
        - Same task type succeeding consistently with specific model
        - Sequences of tasks that often succeed together
        - High success rate task types that could be templated
        """
        if self.feedback is None:
            return []

        # Get success rates
        rates = self.feedback.get_success_rates(min_samples=self.MIN_OCCURRENCES)

        patterns = []
        for rate in rates:
            # High success rate = potential skill
            if rate.rate >= 0.9 and rate.total >= 5:
                confidence = min(1.0, rate.total / 20) * rate.rate

                if confidence >= self.MIN_CONFIDENCE:
                    patterns.append(
                        DetectedPattern(
                            pattern_type=PatternType.SUCCESS_PATTERN,
                            description=f"High success rate for {rate.task_type} tasks with {rate.model}",
                            occurrences=rate.total,
                            confidence=confidence,
                            source_ids=[],  # Aggregated data, no specific IDs
                            suggested_skill=f"auto_{rate.task_type}",
                            task_sequence=[rate.task_type],
                        )
                    )

        return sorted(patterns, key=lambda p: -p.confidence)

    def scan_memory_gaps(self, limit: int = 50) -> list[DetectedPattern]:
        """
        Find patterns in memory that indicate gaps.

        Looks for:
        - Frequently searched terms with low result counts
        - Intentions that keep getting snoozed
        - Memories with low retrievability that keep getting accessed
        """
        if self.memory is None:
            return []

        patterns = []

        # Check for overdue intentions (things we keep putting off)
        try:
            pending_intentions = self.memory.list_intentions(status="pending")
            snoozed_intentions = self.memory.list_intentions(status="snoozed")

            # Group snoozed intentions by content similarity
            snoozed_groups: dict[str, list] = defaultdict(list)
            for intent in snoozed_intentions:
                key = intent["content"][:50].lower()
                snoozed_groups[key].append(intent)

            for key, intents in snoozed_groups.items():
                if len(intents) >= 2:  # Snoozed multiple times
                    patterns.append(
                        DetectedPattern(
                            pattern_type=PatternType.MEMORY_GAP,
                            description=f"Repeatedly snoozed intention: {key}...",
                            occurrences=len(intents),
                            confidence=min(1.0, len(intents) / 5),
                            source_ids=[i["id"] for i in intents],
                            suggested_skill=f"automate_{key.replace(' ', '_')[:20]}",
                        )
                    )
        except Exception:
            pass  # Memory might not have intentions yet

        return patterns

    def scan_skill_gaps(self, limit: int = 50) -> list[DetectedPattern]:
        """
        Find gaps in skill coverage.

        Looks for:
        - Task types with low success rates (need better approach)
        - Modes used frequently but not yet mastered
        - Tasks that always escalate to higher tiers
        """
        patterns = []

        # Check feedback for low success rates
        if self.feedback:
            rates = self.feedback.get_success_rates(min_samples=3)

            for rate in rates:
                # Low success rate = skill gap
                if rate.rate < 0.7 and rate.total >= 5:
                    confidence = min(1.0, rate.total / 15) * (1 - rate.rate)

                    if confidence >= 0.3:
                        patterns.append(
                            DetectedPattern(
                                pattern_type=PatternType.SKILL_GAP,
                                description=f"Low success rate ({rate.rate:.0%}) for {rate.task_type}",
                                occurrences=rate.failures,
                                confidence=confidence,
                                source_ids=[],
                                suggested_skill=f"improve_{rate.task_type}",
                            )
                        )

        # Check for routing adjustments (indicates current approach isn't working)
        if self.feedback:
            adjustments = self.feedback.get_recommended_adjustments()
            for adj in adjustments:
                patterns.append(
                    DetectedPattern(
                        pattern_type=PatternType.SKILL_GAP,
                        description=f"Routing adjustment needed: {adj.task_type} ({adj.reason})",
                        occurrences=1,
                        confidence=adj.confidence,
                        source_ids=[],
                        suggested_skill=f"optimize_{adj.task_type}_routing",
                    )
                )

        return patterns

    def detect_all(self, limit: int = 100) -> list[DetectedPattern]:
        """
        Run all pattern detection and return merged results.

        Returns patterns sorted by confidence * occurrences.
        """
        all_patterns = []

        all_patterns.extend(self.scan_failure_clusters(limit))
        all_patterns.extend(self.scan_success_patterns(limit))
        all_patterns.extend(self.scan_memory_gaps(limit))
        all_patterns.extend(self.scan_skill_gaps(limit))

        # Sort by impact score (confidence * occurrences)
        return sorted(
            all_patterns,
            key=lambda p: -(p.confidence * p.occurrences),
        )

    def _normalize_error(self, error: str) -> str:
        """Normalize error message for clustering."""
        # Remove line numbers
        normalized = re.sub(r"line \d+", "line N", error)
        # Remove file paths
        normalized = re.sub(r"/[^\s:]+/", ".../", normalized)
        # Remove hex addresses
        normalized = re.sub(r"0x[0-9a-fA-F]+", "0xADDR", normalized)
        # Remove specific variable names in quotes
        normalized = re.sub(r"'[^']{20,}'", "'...'", normalized)
        return normalized.strip()

    def get_stats(self) -> dict:
        """Get pattern recognition statistics."""
        patterns = self.detect_all(limit=50)

        by_type = Counter(p.pattern_type.value for p in patterns)

        return {
            "total_patterns": len(patterns),
            "by_type": dict(by_type),
            "avg_confidence": sum(p.confidence for p in patterns) / len(patterns)
            if patterns
            else 0,
            "avg_occurrences": sum(p.occurrences for p in patterns) / len(patterns)
            if patterns
            else 0,
            "feedback_available": self.feedback is not None,
            "memory_available": self.memory is not None,
        }


# Singleton instance
_recognizer: Optional[PatternRecognizer] = None


def get_recognizer() -> PatternRecognizer:
    """Get or create singleton PatternRecognizer instance."""
    global _recognizer
    if _recognizer is None:
        _recognizer = PatternRecognizer()
    return _recognizer


def reset_recognizer() -> None:
    """Reset singleton instance."""
    global _recognizer
    _recognizer = None


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Pattern Recognizer")
    subparsers = parser.add_subparsers(dest="command")

    # scan command
    scan_parser = subparsers.add_parser("scan", help="Run all pattern detection")
    scan_parser.add_argument("--limit", type=int, default=100, help="Max items to scan")
    scan_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # failures command
    fail_parser = subparsers.add_parser("failures", help="Scan failure clusters only")
    fail_parser.add_argument("--limit", type=int, default=100)
    fail_parser.add_argument("--json", action="store_true")

    # successes command
    succ_parser = subparsers.add_parser("successes", help="Scan success patterns only")
    succ_parser.add_argument("--limit", type=int, default=100)
    succ_parser.add_argument("--json", action="store_true")

    # gaps command
    gaps_parser = subparsers.add_parser("gaps", help="Scan memory/skill gaps")
    gaps_parser.add_argument("--limit", type=int, default=50)
    gaps_parser.add_argument("--json", action="store_true")

    # stats command
    subparsers.add_parser("stats", help="Show pattern statistics")

    args = parser.parse_args()

    recognizer = get_recognizer()

    def print_patterns(patterns: list[DetectedPattern], as_json: bool = False):
        if as_json:
            print(json.dumps([p.to_dict() for p in patterns], indent=2))
        else:
            if not patterns:
                print("No patterns detected.")
                return

            print(f"\nDetected {len(patterns)} patterns:\n")
            for i, p in enumerate(patterns, 1):
                print(f"{i}. [{p.pattern_type.value}] {p.description}")
                print(f"   Occurrences: {p.occurrences}, Confidence: {p.confidence:.0%}")
                if p.suggested_skill:
                    print(f"   Suggested skill: {p.suggested_skill}")
                print()

    if args.command == "scan":
        patterns = recognizer.detect_all(limit=args.limit)
        print_patterns(patterns, args.json)

    elif args.command == "failures":
        patterns = recognizer.scan_failure_clusters(limit=args.limit)
        print_patterns(patterns, args.json)

    elif args.command == "successes":
        patterns = recognizer.scan_success_patterns(limit=args.limit)
        print_patterns(patterns, args.json)

    elif args.command == "gaps":
        patterns = recognizer.scan_memory_gaps(limit=args.limit)
        patterns.extend(recognizer.scan_skill_gaps(limit=args.limit))
        print_patterns(patterns, args.json)

    elif args.command == "stats":
        stats = recognizer.get_stats()
        print("Pattern Recognition Statistics:")
        print(f"  Total patterns: {stats['total_patterns']}")
        print(f"  By type: {stats['by_type']}")
        print(f"  Avg confidence: {stats['avg_confidence']:.0%}")
        print(f"  Avg occurrences: {stats['avg_occurrences']:.1f}")
        print(f"  Feedback available: {stats['feedback_available']}")
        print(f"  Memory available: {stats['memory_available']}")

    else:
        parser.print_help()
