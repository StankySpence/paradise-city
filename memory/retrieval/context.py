"""
Context Matching for Memory v2 - Encoding Specificity

Implements encoding specificity: memories retrieved in the same context
they were encoded in are recalled better.

Context fields:
    - project: Project name (e.g., 'web-api', 'weed-app')
    - building: Paradise City building (e.g., 'factory', 'memory')
    - domain: Domain area (e.g., 'development', 'personal')
    - tags: List of tags for categorization

Boost calculation:
    - Each matching field contributes to the boost
    - Exact matches get full weight
    - Partial matches (e.g., overlapping tags) get proportional weight
    - Final boost is 0.0 to 1.0

Usage:
    from memory.retrieval.context import ContextMatcher

    cm = ContextMatcher()

    # Check match between memory context and query context
    boost = cm.match_context(
        memory_context={'project': 'web-api', 'domain': 'development'},
        query_context={'project': 'web-api', 'domain': 'development'}
    )  # Returns 1.0 (exact match)

    # Apply boost to search results
    boosted_results = cm.apply_context_boost(results, query_context)
"""

from dataclasses import dataclass, field
from typing import Any, Optional


# Context fields and their weights for matching
CONTEXT_WEIGHTS = {
    "project": 0.4,   # Project match is most important
    "building": 0.2,  # Building context
    "domain": 0.2,    # Domain area
    "tags": 0.2,      # Tag overlap
}


@dataclass
class ContextMatch:
    """Result of a context matching operation."""

    memory_context: dict[str, Any]
    query_context: dict[str, Any]
    boost: float
    field_scores: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "memory_context": self.memory_context,
            "query_context": self.query_context,
            "boost": self.boost,
            "field_scores": self.field_scores,
        }


class ContextMatcher:
    """
    Matches context between memories and queries for encoding specificity.

    Encoding specificity principle: information is better recalled when
    the retrieval context matches the encoding context. This class
    computes a boost score (0.0 to 1.0) based on context field overlap.

    Usage:
        cm = ContextMatcher()

        # Simple match
        boost = cm.match_context(
            {'project': 'web-api'},
            {'project': 'web-api'}
        )  # Returns 1.0

        # Partial match
        boost = cm.match_context(
            {'project': 'web-api', 'domain': 'development'},
            {'project': 'web-api', 'domain': 'personal'}
        )  # Returns 0.5 (project matches, domain doesn't)
    """

    def __init__(self, weights: Optional[dict[str, float]] = None):
        """
        Initialize ContextMatcher.

        Args:
            weights: Optional custom weights for context fields.
                     Defaults to CONTEXT_WEIGHTS.
        """
        self.weights = weights or CONTEXT_WEIGHTS.copy()
        # Normalize weights to sum to 1.0
        total = sum(self.weights.values())
        if total > 0:
            self.weights = {k: v / total for k, v in self.weights.items()}

    def match_context(
        self,
        memory_context: Optional[dict[str, Any]],
        query_context: Optional[dict[str, Any]],
    ) -> float:
        """
        Calculate context match boost between memory and query context.

        Args:
            memory_context: Context from the stored memory
            query_context: Context from the current query

        Returns:
            Boost score from 0.0 (no match) to 1.0 (perfect match)
        """
        if not memory_context or not query_context:
            return 0.0

        field_scores = self._compute_field_scores(memory_context, query_context)

        # Weight and sum field scores
        boost = 0.0
        for field_name, score in field_scores.items():
            weight = self.weights.get(field_name, 0.0)
            boost += weight * score

        return min(1.0, max(0.0, boost))

    def match_context_detailed(
        self,
        memory_context: Optional[dict[str, Any]],
        query_context: Optional[dict[str, Any]],
    ) -> ContextMatch:
        """
        Calculate context match with detailed breakdown.

        Args:
            memory_context: Context from the stored memory
            query_context: Context from the current query

        Returns:
            ContextMatch object with boost and field-level scores
        """
        memory_ctx = memory_context or {}
        query_ctx = query_context or {}

        field_scores = self._compute_field_scores(memory_ctx, query_ctx)
        boost = self.match_context(memory_context, query_context)

        return ContextMatch(
            memory_context=memory_ctx,
            query_context=query_ctx,
            boost=boost,
            field_scores=field_scores,
        )

    def _compute_field_scores(
        self,
        memory_context: dict[str, Any],
        query_context: dict[str, Any],
    ) -> dict[str, float]:
        """
        Compute individual field match scores.

        Args:
            memory_context: Context from memory
            query_context: Context from query

        Returns:
            Dictionary of field name to match score (0.0 to 1.0)
        """
        scores = {}

        for field_name in self.weights:
            mem_value = memory_context.get(field_name)
            query_value = query_context.get(field_name)

            if mem_value is None or query_value is None:
                scores[field_name] = 0.0
            elif field_name == "tags":
                # Special handling for tags (list overlap)
                scores[field_name] = self._match_tags(mem_value, query_value)
            else:
                # Exact string/value match
                scores[field_name] = 1.0 if mem_value == query_value else 0.0

        return scores

    def _match_tags(
        self,
        memory_tags: Any,
        query_tags: Any,
    ) -> float:
        """
        Calculate tag overlap score.

        Args:
            memory_tags: Tags from memory (list or single value)
            query_tags: Tags from query (list or single value)

        Returns:
            Overlap score from 0.0 to 1.0
        """
        # Normalize to sets
        if isinstance(memory_tags, str):
            mem_set = {memory_tags}
        elif isinstance(memory_tags, (list, tuple, set)):
            mem_set = set(memory_tags)
        else:
            return 0.0

        if isinstance(query_tags, str):
            query_set = {query_tags}
        elif isinstance(query_tags, (list, tuple, set)):
            query_set = set(query_tags)
        else:
            return 0.0

        if not mem_set or not query_set:
            return 0.0

        # Calculate Jaccard similarity (intersection / union)
        intersection = len(mem_set & query_set)
        union = len(mem_set | query_set)

        return intersection / union if union > 0 else 0.0

    def apply_context_boost(
        self,
        results: list[dict[str, Any]],
        query_context: Optional[dict[str, Any]],
        boost_factor: float = 0.5,
    ) -> list[dict[str, Any]]:
        """
        Apply context boost to search results.

        Boosts scores based on context match. The boost is additive:
        new_score = score * (1 + boost_factor * context_boost)

        Args:
            results: List of search result dicts with 'metadata' and 'score'
            query_context: Context from current query
            boost_factor: How much to boost (0.5 = up to 50% boost)

        Returns:
            Results with boosted scores and context_boost field added
        """
        if not query_context:
            return results

        boosted = []
        for result in results:
            memory_context = result.get("metadata", {})
            context_boost = self.match_context(memory_context, query_context)

            # Apply boost to score
            original_score = result.get("score", 0.0)
            boosted_score = original_score * (1 + boost_factor * context_boost)

            # Create new result with boost info
            boosted_result = result.copy()
            boosted_result["score"] = boosted_score
            boosted_result["context_boost"] = context_boost
            boosted_result["original_score"] = original_score

            boosted.append(boosted_result)

        # Re-sort by boosted score
        boosted.sort(key=lambda x: -x["score"])

        return boosted

    def get_weights(self) -> dict[str, float]:
        """Get current context field weights."""
        return self.weights.copy()

    def set_weights(self, weights: dict[str, float]) -> None:
        """
        Set custom context field weights.

        Args:
            weights: New weights (will be normalized to sum to 1.0)
        """
        total = sum(weights.values())
        if total > 0:
            self.weights = {k: v / total for k, v in weights.items()}
