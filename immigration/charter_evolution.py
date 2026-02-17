"""Charter evolution based on feedback patterns."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from immigration.charter import BuildingCharter, load_charter
from immigration.charter_history import CharterHistory


@dataclass
class CharterChange:
    """A single suggested change to a charter."""

    section: str  # e.g., "anti_patterns", "quality_standards"
    change_type: str  # "add", "remove", "modify"
    content: str
    reason: str
    confidence: float  # 0.0-1.0


@dataclass
class EvolutionResult:
    """Result of charter evolution analysis."""

    building: str
    current_version: str
    suggested_changes: list[CharterChange]
    confidence: float  # Overall confidence in recommendations
    analysis_summary: str


class CharterEvolution:
    """
    Evolves building charters based on feedback patterns.

    Analyzes success/failure rates to suggest charter improvements like:
    - Adding new anti-patterns for common failures
    - Updating quality standards based on recurring issues
    - Modifying allowed tools based on usage patterns
    """

    def __init__(self, evolution_dir: Optional[Path] = None):
        """
        Initialize charter evolution tracker.

        Args:
            evolution_dir: Directory for evolution history (defaults to ~/.autonomous/paradise-city/immigration/)
        """
        self.evolution_dir = evolution_dir or (
            Path.home() / ".autonomous" / "paradise-city" / "immigration" / "evolution"
        )
        self.evolution_dir.mkdir(parents=True, exist_ok=True)
        self.history = CharterHistory()

    def _analyze_feedback(self, feedback_data: list[dict]) -> dict[str, any]:
        """
        Analyze feedback patterns to identify issues.

        Args:
            feedback_data: List of feedback records with keys: task_id, task_type,
                          success, error, model, building

        Returns:
            Dict with:
                - success_rate: float
                - failure_count: int
                - common_errors: list of (error_type, count)
                - task_types: dict of task_type -> success_rate
        """
        if not feedback_data:
            return {
                "success_rate": 1.0,
                "failure_count": 0,
                "common_errors": [],
                "task_types": {},
            }

        total = len(feedback_data)
        successes = sum(1 for f in feedback_data if f.get("success", False))
        failures = [f for f in feedback_data if not f.get("success", False)]

        # Count error patterns
        error_counts: dict[str, int] = {}
        for failure in failures:
            error = failure.get("error", "unknown")
            # Extract error type (first part before colon or full message)
            error_type = error.split(":")[0].strip() if ":" in error else error[:50]
            error_counts[error_type] = error_counts.get(error_type, 0) + 1

        # Analyze by task type
        task_types: dict[str, dict] = {}
        for record in feedback_data:
            task_type = record.get("task_type", "unknown")
            if task_type not in task_types:
                task_types[task_type] = {"total": 0, "success": 0}
            task_types[task_type]["total"] += 1
            if record.get("success", False):
                task_types[task_type]["success"] += 1

        task_type_rates = {
            tt: data["success"] / data["total"] if data["total"] > 0 else 0.0
            for tt, data in task_types.items()
        }

        return {
            "success_rate": successes / total if total > 0 else 1.0,
            "failure_count": len(failures),
            "common_errors": sorted(error_counts.items(), key=lambda x: x[1], reverse=True),
            "task_types": task_type_rates,
        }

    def _generate_suggestions(
        self,
        building: str,
        current_charter: BuildingCharter,
        analysis: dict,
    ) -> list[CharterChange]:
        """
        Generate charter change suggestions based on feedback analysis.

        Args:
            building: Building name
            current_charter: Current charter
            analysis: Analysis from _analyze_feedback

        Returns:
            List of CharterChange suggestions
        """
        suggestions = []

        # Suggest anti-patterns for common errors (>= 3 occurrences)
        for error_type, count in analysis["common_errors"]:
            if count >= 3:
                # Check if already in anti-patterns
                existing = any(
                    error_type.lower() in ap.lower() for ap in current_charter.anti_patterns
                )
                if not existing:
                    suggestions.append(
                        CharterChange(
                            section="anti_patterns",
                            change_type="add",
                            content=f"DO NOT {error_type.lower()} (common failure pattern)",
                            reason=f"Error occurred {count} times in recent feedback",
                            confidence=min(0.9, 0.5 + (count * 0.1)),
                        )
                    )

        # Suggest quality standards for task types with low success rates
        for task_type, success_rate in analysis["task_types"].items():
            if success_rate < 0.7 and task_type != "unknown":
                suggestions.append(
                    CharterChange(
                        section="quality_standards",
                        change_type="add",
                        content=f"For {task_type} tasks: validate inputs before processing (success rate: {success_rate:.0%})",
                        reason=f"Task type {task_type} has low success rate: {success_rate:.0%}",
                        confidence=0.6,
                    )
                )

        # Overall low success rate suggests process issue
        if analysis["success_rate"] < 0.7 and analysis["failure_count"] >= 5:
            suggestions.append(
                CharterChange(
                    section="quality_standards",
                    change_type="add",
                    content=f"Implement pre-execution validation checklist (current success: {analysis['success_rate']:.0%})",
                    reason=f"Overall success rate {analysis['success_rate']:.0%} indicates need for better validation",
                    confidence=0.8,
                )
            )

        return suggestions

    def evolve_charter(self, building: str, feedback_data: list[dict]) -> EvolutionResult:
        """
        Analyze feedback and suggest charter updates.

        Args:
            building: Building name (e.g., "factory", "controltower")
            feedback_data: List of feedback records, each a dict with:
                - task_id: str
                - task_type: str
                - success: bool
                - error: Optional[str]
                - model: str
                - building: str

        Returns:
            EvolutionResult with current version and suggested changes
        """
        # Load current charter
        current_charter = load_charter(building)

        # Analyze feedback patterns
        analysis = self._analyze_feedback(feedback_data)

        # Generate suggestions
        suggestions = self._generate_suggestions(building, current_charter, analysis)

        # Calculate overall confidence
        if not suggestions:
            overall_confidence = 1.0
            summary = f"No changes recommended. Success rate: {analysis['success_rate']:.0%}"
        else:
            overall_confidence = sum(s.confidence for s in suggestions) / len(suggestions)
            summary = (
                f"Analyzed {len(feedback_data)} feedback records. "
                f"Success rate: {analysis['success_rate']:.0%}. "
                f"Suggesting {len(suggestions)} improvements."
            )

        return EvolutionResult(
            building=building,
            current_version=current_charter.version,
            suggested_changes=suggestions,
            confidence=overall_confidence,
            analysis_summary=summary,
        )

    def _diff_charter(self, old: dict, new: dict) -> list[dict]:
        """
        Compare two charter dictionaries and return list of changes.

        Args:
            old: Old charter as dict
            new: New charter as dict

        Returns:
            List of change dicts with keys: field, change_type, old_value, new_value
        """
        changes = []

        all_keys = set(old.keys()) | set(new.keys())

        for key in all_keys:
            old_val = old.get(key)
            new_val = new.get(key)

            if key not in old:
                changes.append(
                    {
                        "field": key,
                        "change_type": "added",
                        "old_value": None,
                        "new_value": new_val,
                    }
                )
            elif key not in new:
                changes.append(
                    {
                        "field": key,
                        "change_type": "removed",
                        "old_value": old_val,
                        "new_value": None,
                    }
                )
            elif old_val != new_val:
                # Handle list fields specially
                if isinstance(old_val, list) and isinstance(new_val, list):
                    added = [item for item in new_val if item not in old_val]
                    removed = [item for item in old_val if item not in new_val]
                    if added or removed:
                        changes.append(
                            {
                                "field": key,
                                "change_type": "modified",
                                "old_value": old_val,
                                "new_value": new_val,
                                "added_items": added,
                                "removed_items": removed,
                            }
                        )
                else:
                    changes.append(
                        {
                            "field": key,
                            "change_type": "modified",
                            "old_value": old_val,
                            "new_value": new_val,
                        }
                    )

        return changes

    def get_evolution_history(self, building: str, limit: int = 10) -> list[dict]:
        """
        Get past charter evolution events for a building.

        Args:
            building: Building name
            limit: Maximum number of events to return

        Returns:
            List of evolution event dicts with keys:
                - timestamp: str (ISO format)
                - version: str
                - changes: list of CharterChange dicts
                - applied: bool
        """
        history_file = self.evolution_dir / f"{building}_evolution.json"

        if not history_file.exists():
            return []

        try:
            with open(history_file, "r") as f:
                all_events = json.load(f)

            # Return most recent events
            return sorted(
                all_events,
                key=lambda x: x.get("timestamp", ""),
                reverse=True,
            )[:limit]

        except (json.JSONDecodeError, IOError):
            return []

    def record_evolution(
        self,
        building: str,
        result: EvolutionResult,
        applied: bool = False,
    ) -> None:
        """
        Record a charter evolution event.

        Args:
            building: Building name
            result: EvolutionResult from evolve_charter
            applied: Whether changes were actually applied to charter
        """
        history_file = self.evolution_dir / f"{building}_evolution.json"

        # Load existing history
        if history_file.exists():
            try:
                with open(history_file, "r") as f:
                    events = json.load(f)
            except (json.JSONDecodeError, IOError):
                events = []
        else:
            events = []

        # Add new event
        event = {
            "timestamp": datetime.now().isoformat(),
            "version": result.current_version,
            "changes": [asdict(change) for change in result.suggested_changes],
            "confidence": result.confidence,
            "analysis_summary": result.analysis_summary,
            "applied": applied,
        }

        events.append(event)

        # Save updated history
        with open(history_file, "w") as f:
            json.dump(events, f, indent=2)


def evolve_charter(building: str, feedback_data: list[dict]) -> dict:
    """
    Main entry point: analyze feedback and suggest charter updates.

    Args:
        building: Building name
        feedback_data: List of feedback record dicts

    Returns:
        Dict with keys:
            - current_version: str
            - suggested_changes: list of dicts
            - confidence: float
            - analysis_summary: str
    """
    evolution = CharterEvolution()
    result = evolution.evolve_charter(building, feedback_data)

    # Record this evolution event
    evolution.record_evolution(building, result, applied=False)

    return {
        "current_version": result.current_version,
        "suggested_changes": [asdict(change) for change in result.suggested_changes],
        "confidence": result.confidence,
        "analysis_summary": result.analysis_summary,
    }


# CLI for testing
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python charter_evolution.py <building>")
        print("Example: python charter_evolution.py factory")
        sys.exit(1)

    building = sys.argv[1]

    # Mock feedback data for testing
    mock_feedback = [
        {
            "task_id": "T1",
            "task_type": "code_review",
            "success": True,
            "error": None,
            "model": "claude",
            "building": building,
        },
        {
            "task_id": "T2",
            "task_type": "code_review",
            "success": False,
            "error": "Path validation failed",
            "model": "claude",
            "building": building,
        },
        {
            "task_id": "T3",
            "task_type": "test_execution",
            "success": False,
            "error": "Path validation failed",
            "model": "claude",
            "building": building,
        },
        {
            "task_id": "T4",
            "task_type": "test_execution",
            "success": False,
            "error": "Path validation failed",
            "model": "claude",
            "building": building,
        },
        {
            "task_id": "T5",
            "task_type": "deployment",
            "success": True,
            "error": None,
            "model": "claude",
            "building": building,
        },
    ]

    result = evolve_charter(building, mock_feedback)

    print(f"\n=== Charter Evolution for {building} ===")
    print(f"Current Version: {result['current_version']}")
    print(f"Confidence: {result['confidence']:.2f}")
    print(f"\nAnalysis: {result['analysis_summary']}")
    print(f"\nSuggested Changes ({len(result['suggested_changes'])}):")

    for i, change in enumerate(result["suggested_changes"], 1):
        print(f"\n{i}. [{change['change_type'].upper()}] {change['section']}")
        print(f"   Content: {change['content']}")
        print(f"   Reason: {change['reason']}")
        print(f"   Confidence: {change['confidence']:.2f}")
