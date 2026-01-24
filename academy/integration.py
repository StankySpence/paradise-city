#!/usr/bin/env python3
"""
Academy Integration - Wire reasoning modes to Port router.

USAGE:
    from academy.integration import ModeSelector

    selector = ModeSelector()
    mode = selector.select_mode(task="debug auth failure", complexity="high")
    preamble = selector.get_preamble(mode.id)

This module bridges Academy's 80 reasoning modes with Port router,
enabling task-appropriate reasoning selection based on:
- Task type (from keywords)
- Complexity level (from Port router)
- Sensitivity level (restricts certain modes)
- Success history (prefers high-performing modes)
"""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional
import sys

# Add parent for imports
sys.path.insert(0, str(Path(__file__).parent))

from catalog import SkillTree, ReasoningMode, ModeTier


class ComplexityLevel(Enum):
    """Task complexity levels (matches Port router)."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class SensitivityLevel(Enum):
    """Data sensitivity levels (matches Port router)."""
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"


@dataclass
class ModeSelection:
    """Result of mode selection."""
    mode_id: int
    mode_name: str
    cluster: str
    preamble: str
    confidence: float  # 0.0 - 1.0 based on keyword match + history
    fallback_mode_id: Optional[int] = None


# Mode clusters mapped to task types
CLUSTER_TASK_MAPPING = {
    "DIAGNOSTIC": ["debug", "error", "fix", "bug", "issue", "crash", "fail"],
    "ANALYTICAL": ["analyze", "review", "examine", "inspect", "assess"],
    "CREATIVE": ["design", "create", "build", "implement", "new", "feature"],
    "SYNTHESIS": ["combine", "integrate", "merge", "consolidate", "aggregate"],
    "STRATEGIC": ["plan", "strategy", "roadmap", "prioritize", "decide"],
    "EXPLORATORY": ["research", "explore", "investigate", "discover", "learn"],
    "OPTIMIZATION": ["optimize", "improve", "enhance", "speed", "performance"],
    "DOCUMENTATION": ["document", "explain", "describe", "write", "clarify"],
}

# Default modes by cluster (fallbacks when no specific match)
DEFAULT_MODES = {
    "DIAGNOSTIC": 1,      # Basic Diagnostic
    "ANALYTICAL": 11,     # Basic Analytical
    "CREATIVE": 21,       # Basic Creative
    "SYNTHESIS": 31,      # Basic Synthesis
    "STRATEGIC": 41,      # Basic Strategic
    "EXPLORATORY": 51,    # Basic Exploratory
    "OPTIMIZATION": 61,   # Basic Optimization
    "DOCUMENTATION": 71,  # Basic Documentation
}

# Tier restrictions by sensitivity
TIER_BY_SENSITIVITY = {
    SensitivityLevel.PUBLIC: ModeTier.EXPERT,      # All tiers allowed
    SensitivityLevel.INTERNAL: ModeTier.EXPERT,    # All tiers allowed
    SensitivityLevel.CONFIDENTIAL: ModeTier.ADVANCED,  # Up to Advanced
    SensitivityLevel.RESTRICTED: ModeTier.INTERMEDIATE,  # Up to Intermediate
}


class ModeSelector:
    """
    Selects appropriate reasoning modes based on task characteristics.

    Integrates with:
    - Port router (complexity + sensitivity)
    - Academy catalog (mode suggestion + history)
    """

    def __init__(self):
        """Initialize with Academy skill tree."""
        self.skill_tree = SkillTree()

    def select_mode(
        self,
        task: str,
        complexity: str = "medium",
        sensitivity: str = "internal",
    ) -> ModeSelection:
        """
        Select the best reasoning mode for a task.

        Args:
            task: Task description
            complexity: LOW/MEDIUM/HIGH (from Port router)
            sensitivity: PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED

        Returns:
            ModeSelection with mode details and preamble
        """
        # Parse levels
        try:
            complexity_level = ComplexityLevel(complexity.lower())
        except ValueError:
            complexity_level = ComplexityLevel.MEDIUM

        try:
            sensitivity_level = SensitivityLevel(sensitivity.lower())
        except ValueError:
            sensitivity_level = SensitivityLevel.INTERNAL

        # Get max tier based on sensitivity
        max_tier = TIER_BY_SENSITIVITY.get(sensitivity_level, ModeTier.EXPERT)

        # Detect cluster from task keywords
        cluster = self._detect_cluster(task)

        # Get suggestions from Academy
        suggestions = self.skill_tree.suggest(task, max_tier=max_tier)

        if suggestions:
            # Use best suggestion
            mode = suggestions[0]
            confidence = self._calculate_confidence(mode, task, suggestions)
            fallback = suggestions[1].id if len(suggestions) > 1 else None
        else:
            # Fall back to default for cluster
            default_id = DEFAULT_MODES.get(cluster, 1)
            mode = self.skill_tree.get_mode(default_id)
            if not mode:
                # Ultimate fallback: mode 1
                mode = self.skill_tree.get_mode(1)
            confidence = 0.3
            fallback = None

        return ModeSelection(
            mode_id=mode.id,
            mode_name=mode.name,
            cluster=mode.cluster,
            preamble=mode.preamble,
            confidence=confidence,
            fallback_mode_id=fallback,
        )

    def get_preamble(self, mode_id: int) -> str:
        """Get the reasoning preamble for a mode."""
        mode = self.skill_tree.get_mode(mode_id)
        if mode:
            return mode.preamble
        return ""

    def record_outcome(self, mode_id: int, success: bool, task: str = None):
        """Record mode usage outcome for learning."""
        return self.skill_tree.record_usage(mode_id, success, task)

    def _detect_cluster(self, task: str) -> str:
        """Detect the most likely cluster for a task."""
        task_lower = task.lower()
        scores = {}

        for cluster, keywords in CLUSTER_TASK_MAPPING.items():
            score = sum(1 for kw in keywords if kw in task_lower)
            if score > 0:
                scores[cluster] = score

        if scores:
            return max(scores, key=scores.get)
        return "ANALYTICAL"  # Default cluster

    def _calculate_confidence(
        self,
        mode: ReasoningMode,
        task: str,
        all_suggestions: list[ReasoningMode],
    ) -> float:
        """Calculate confidence score for mode selection."""
        confidence = 0.5  # Base confidence

        # Boost for keyword matches
        task_lower = task.lower()
        keyword_hits = sum(1 for kw in mode.keywords if kw in task_lower)
        confidence += min(keyword_hits * 0.1, 0.3)

        # Boost for high success rate
        if mode.usage_count > 5:
            confidence += mode.success_rate * 0.2

        # Reduce if many alternatives
        if len(all_suggestions) > 3:
            confidence -= 0.1

        return min(max(confidence, 0.0), 1.0)


def select_for_port(task: str, complexity: str, sensitivity: str) -> dict:
    """
    Entry point for Port router integration.

    Args:
        task: Task description
        complexity: Complexity level from Port
        sensitivity: Sensitivity level

    Returns:
        Dict with mode_id, preamble, confidence for Port to use
    """
    selector = ModeSelector()
    selection = selector.select_mode(task, complexity, sensitivity)
    return {
        "mode_id": selection.mode_id,
        "mode_name": selection.mode_name,
        "preamble": selection.preamble,
        "confidence": selection.confidence,
        "fallback_mode_id": selection.fallback_mode_id,
    }


if __name__ == "__main__":
    # Test the integration
    import argparse

    parser = argparse.ArgumentParser(description="Academy Mode Integration")
    parser.add_argument("--task", "-t", required=True, help="Task description")
    parser.add_argument("--complexity", "-c", default="medium",
                        choices=["low", "medium", "high"])
    parser.add_argument("--sensitivity", "-s", default="internal",
                        choices=["public", "internal", "confidential", "restricted"])
    args = parser.parse_args()

    result = select_for_port(args.task, args.complexity, args.sensitivity)
    print(f"Mode: {result['mode_name']} (ID: {result['mode_id']})")
    print(f"Confidence: {result['confidence']:.0%}")
    if result['preamble']:
        print(f"Preamble: {result['preamble'][:100]}...")
