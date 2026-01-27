#!/usr/bin/env python3
"""
Customs Integration - Wire reasoning modes to routing + Memory feedback.

USAGE:
    from customs.integration import ModeSelector, store_routing_outcome, query_routing_history

    # Mode selection (existing)
    selector = ModeSelector()
    mode = selector.select_mode(task="debug auth failure", complexity="high")
    preamble = selector.get_preamble(mode.id)

    # Store routing outcomes (NEW)
    store_routing_outcome(
        task_type="debug",
        tier_used="balanced",
        model_used="ollama:nemotron-3-nano",
        success=True,
        feedback="completed in 2 iterations"
    )

    # Query past outcomes (NEW)
    history = query_routing_history(task_type="debug", limit=5)

This module bridges Academy's 80 reasoning modes with routing,
enabling task-appropriate reasoning selection based on:
- Task type (from keywords)
- Complexity level (from routing)
- Sensitivity level (restricts certain modes)
- Success history (prefers high-performing modes)
- Memory feedback (learns from past routing outcomes)
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional

# Import from Immigration (reasoning modes moved there)
try:
    from immigration.skill_tree import ModeTier, ReasoningMode, SkillTree
except ImportError:
    # Fallback for backwards compat during transition
    from academy.catalog import ModeTier, ReasoningMode, SkillTree

# Lazy Memory import for feedback learning (graceful if unavailable)
_memory = None


def get_memory():
    """Lazily load Memory v2 (graceful if unavailable)."""
    global _memory
    if _memory is None:
        try:
            from memory import Memory
            _memory = Memory()
        except ImportError:
            _memory = False  # Mark as unavailable
        except Exception:
            _memory = False  # Initialization failed
    return _memory if _memory else None


class ComplexityLevel(Enum):
    """Task complexity levels (matches routing)."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class SensitivityLevel(Enum):
    """Data sensitivity levels (matches routing)."""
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
    - Routing (complexity + sensitivity)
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
            complexity: LOW/MEDIUM/HIGH (from routing)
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


def select_for_routing(task: str, complexity: str, sensitivity: str) -> dict:
    """
    Entry point for routing integration.

    Args:
        task: Task description
        complexity: Complexity level from routing
        sensitivity: Sensitivity level

    Returns:
        Dict with mode_id, preamble, confidence for routing to use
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


# Backwards compatibility alias
select_for_port = select_for_routing


# =============================================================================
# Memory Integration - Routing Feedback Learning
# =============================================================================


@dataclass
class RoutingOutcome:
    """Represents a routing outcome for learning."""
    task_type: str
    tier_used: str
    model_used: str
    success: bool
    feedback: Optional[str] = None
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    duration_seconds: Optional[float] = None
    iterations: Optional[int] = None

    def to_memory_content(self) -> str:
        """Convert to searchable memory content."""
        status = "succeeded" if self.success else "failed"
        content = f"Routing outcome: {self.task_type} task {status} with tier={self.tier_used} model={self.model_used}"
        if self.feedback:
            content += f". Feedback: {self.feedback}"
        if self.iterations:
            content += f". Iterations: {self.iterations}"
        return content

    def to_metadata(self) -> dict:
        """Convert to memory metadata."""
        return {
            "source": "customs_routing",
            "type": "routing_outcome",
            "task_type": self.task_type,
            "tier": self.tier_used,
            "model": self.model_used,
            "success": self.success,
            "timestamp": self.timestamp,
            "duration_seconds": self.duration_seconds,
            "iterations": self.iterations,
        }


def store_routing_outcome(
    task_type: str,
    tier_used: str,
    model_used: str,
    success: bool,
    feedback: Optional[str] = None,
    duration_seconds: Optional[float] = None,
    iterations: Optional[int] = None,
) -> Optional[str]:
    """
    Store a routing outcome in Memory for future learning.

    Customs uses this to learn which tier/model combinations work best
    for different task types. Memory stores these as searchable entries.

    Args:
        task_type: Type of task (e.g., "debug", "implement", "review")
        tier_used: Tier used (e.g., "fast", "balanced", "powerful")
        model_used: Model identifier (e.g., "ollama:nemotron-3-nano")
        success: Whether the task completed successfully
        feedback: Optional feedback text about the outcome
        duration_seconds: Optional task duration
        iterations: Optional number of iterations/attempts

    Returns:
        Memory ID if stored, None if Memory unavailable

    Example:
        store_routing_outcome(
            task_type="debug",
            tier_used="balanced",
            model_used="ollama:nemotron-3-nano",
            success=True,
            feedback="Found bug in 2 iterations"
        )
    """
    memory = get_memory()
    if not memory:
        return None

    outcome = RoutingOutcome(
        task_type=task_type,
        tier_used=tier_used,
        model_used=model_used,
        success=success,
        feedback=feedback,
        duration_seconds=duration_seconds,
        iterations=iterations,
    )

    try:
        memory_id = memory.add(
            content=outcome.to_memory_content(),
            metadata=outcome.to_metadata(),
        )
        return memory_id
    except Exception:
        return None


def query_routing_history(
    task_type: Optional[str] = None,
    tier: Optional[str] = None,
    success_only: bool = False,
    limit: int = 10,
) -> list[dict]:
    """
    Query past routing outcomes from Memory.

    Use this to inform routing decisions based on historical performance.

    Args:
        task_type: Filter by task type (e.g., "debug", "implement")
        tier: Filter by tier (e.g., "fast", "balanced", "powerful")
        success_only: Only return successful outcomes
        limit: Maximum results to return

    Returns:
        List of routing outcome dicts

    Example:
        # Find what worked for debug tasks
        history = query_routing_history(task_type="debug", success_only=True)
        for outcome in history:
            print(f"{outcome['tier']} / {outcome['model']}: {outcome['content']}")
    """
    memory = get_memory()
    if not memory:
        return []

    # Build search query
    query_parts = ["routing outcome"]
    if task_type:
        query_parts.append(task_type)
    if tier:
        query_parts.append(f"tier={tier}")
    if success_only:
        query_parts.append("succeeded")

    query = " ".join(query_parts)

    try:
        results = memory.search(query, limit=limit * 2)  # Get extra for filtering

        # Filter by metadata
        filtered = []
        for r in results:
            meta = r.get("metadata", {})
            if meta.get("source") != "customs_routing":
                continue
            if task_type and meta.get("task_type") != task_type:
                continue
            if tier and meta.get("tier") != tier:
                continue
            if success_only and not meta.get("success"):
                continue
            filtered.append({
                "id": r.get("id"),
                "content": r.get("content"),
                "task_type": meta.get("task_type"),
                "tier": meta.get("tier"),
                "model": meta.get("model"),
                "success": meta.get("success"),
                "timestamp": meta.get("timestamp"),
                "score": r.get("score", 0),
            })

        return filtered[:limit]
    except Exception:
        return []


def get_routing_stats(task_type: Optional[str] = None) -> dict:
    """
    Get aggregate statistics on routing outcomes.

    Args:
        task_type: Optional filter by task type

    Returns:
        Dict with success rates by tier, model, etc.

    Example:
        stats = get_routing_stats(task_type="debug")
        print(f"Debug success rate: {stats['overall_success_rate']:.0%}")
        print(f"Best tier: {stats['best_tier']}")
    """
    history = query_routing_history(task_type=task_type, limit=100)

    if not history:
        return {
            "total_outcomes": 0,
            "overall_success_rate": 0.0,
            "by_tier": {},
            "by_model": {},
            "best_tier": None,
            "best_model": None,
        }

    total = len(history)
    successes = sum(1 for h in history if h.get("success"))

    # Aggregate by tier
    by_tier: dict[str, dict] = {}
    for h in history:
        tier = h.get("tier", "unknown")
        if tier not in by_tier:
            by_tier[tier] = {"total": 0, "success": 0}
        by_tier[tier]["total"] += 1
        if h.get("success"):
            by_tier[tier]["success"] += 1

    # Calculate tier success rates
    for tier in by_tier:
        t = by_tier[tier]["total"]
        by_tier[tier]["rate"] = by_tier[tier]["success"] / t if t > 0 else 0.0

    # Aggregate by model
    by_model: dict[str, dict] = {}
    for h in history:
        model = h.get("model", "unknown")
        if model not in by_model:
            by_model[model] = {"total": 0, "success": 0}
        by_model[model]["total"] += 1
        if h.get("success"):
            by_model[model]["success"] += 1

    for model in by_model:
        m = by_model[model]["total"]
        by_model[model]["rate"] = by_model[model]["success"] / m if m > 0 else 0.0

    # Find best performers (minimum 3 samples)
    best_tier = None
    best_tier_rate = 0.0
    for tier, stats in by_tier.items():
        if stats["total"] >= 3 and stats["rate"] > best_tier_rate:
            best_tier = tier
            best_tier_rate = stats["rate"]

    best_model = None
    best_model_rate = 0.0
    for model, stats in by_model.items():
        if stats["total"] >= 3 and stats["rate"] > best_model_rate:
            best_model = model
            best_model_rate = stats["rate"]

    return {
        "total_outcomes": total,
        "overall_success_rate": successes / total if total > 0 else 0.0,
        "by_tier": by_tier,
        "by_model": by_model,
        "best_tier": best_tier,
        "best_model": best_model,
    }


if __name__ == "__main__":
    # Test the integration
    import argparse

    parser = argparse.ArgumentParser(description="Customs Mode Integration")
    parser.add_argument("--task", "-t", required=True, help="Task description")
    parser.add_argument("--complexity", "-c", default="medium",
                        choices=["low", "medium", "high"])
    parser.add_argument("--sensitivity", "-s", default="internal",
                        choices=["public", "internal", "confidential", "restricted"])
    args = parser.parse_args()

    result = select_for_routing(args.task, args.complexity, args.sensitivity)
    print(f"Mode: {result['mode_name']} (ID: {result['mode_id']})")
    print(f"Confidence: {result['confidence']:.0%}")
    if result['preamble']:
        print(f"Preamble: {result['preamble'][:100]}...")
