#!/usr/bin/env python3
"""
Working Memory Formatter - Makes memories agent-readable.

Formats memory search results into briefings for spawned agents.

Part of GitHub Issue #2: Integrate mid-workflow memory injection (PreSpawn hook)
"""

from dataclasses import dataclass
from typing import List, Optional

from .memory_query import MemorySearchResult


@dataclass
class MemoryBrief:
    """Formatted memory for agent briefing."""

    priority: str  # critical, high, medium, low
    memory: str  # The insight
    memory_id: str  # For reinforcement
    source: str  # Where it came from
    reason: str  # Why it matters
    confidence: float  # Retrievability score


class WorkingMemoryFormatter:
    """Formats memory search results for agent consumption."""

    def format_search_results(
        self,
        search_results: list[MemorySearchResult],
        station: Optional[str] = None,
    ) -> List[MemoryBrief]:
        """
        Convert memory search results to briefing format.

        Args:
            search_results: From MemoryQueryBuilder.query_for_ticket()
            station: Optional station for additional filtering

        Returns:
            List of MemoryBrief objects, sorted by priority
        """
        briefs = []

        for rank, result in enumerate(search_results):
            retrievability = result.retrievability

            brief = MemoryBrief(
                priority=self._rank_priority(rank, retrievability, result.score),
                memory=result.content,
                memory_id=result.memory_id,
                source=result.source,
                reason=self._explain_relevance(result),
                confidence=retrievability,
            )
            briefs.append(brief)

        # Sort by priority (critical first)
        priority_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        briefs.sort(key=lambda b: priority_order.get(b.priority, 99))

        return briefs

    def _rank_priority(self, rank: int, retrievability: float, score: float) -> str:
        """Determine priority based on rank, retrievability, and score."""
        # Combine retrievability and score for priority determination
        combined = retrievability * 0.6 + min(score / 10, 1.0) * 0.4

        if rank < 3 and combined > 0.7:
            return "critical"
        elif rank < 5 and combined > 0.5:
            return "high"
        elif combined > 0.4:
            return "medium"
        else:
            return "low"

    def _explain_relevance(self, result: MemorySearchResult) -> str:
        """Explain why this memory is relevant."""
        metadata = result.metadata
        success = metadata.get("success")

        if success is True:
            return "Pattern that led to success in similar work"
        elif success is False:
            return "Common failure pattern to avoid"

        source = metadata.get("source", "")
        if "escalation" in source.lower():
            return "Previously triggered escalation - handle carefully"
        if "error" in source.lower() or "fail" in source.lower():
            return "Error pattern from past work"

        if result.context_boost > 0.3:
            return "Strong context match with current task"
        elif result.context_boost > 0:
            return "Context match with current task"

        return "Related pattern from past work"

    def format_system_message(self, briefs: List[MemoryBrief]) -> str:
        """Format briefs into system message for agent."""
        if not briefs:
            return ""

        sections = []
        sections.append("## Working Memory Context\n")
        sections.append("_Relevant patterns from past work. Consider these before proceeding._\n")

        # Critical patterns (highest priority)
        critical = [b for b in briefs if b.priority == "critical"]
        if critical:
            sections.append("\n### Critical Patterns (High Confidence)\n")
            for b in critical:
                sections.append(f"- **{b.memory}**")
                sections.append(f"  (confidence: {b.confidence:.0%}, {b.reason})\n")

        # High priority insights
        high = [b for b in briefs if b.priority == "high"]
        if high:
            sections.append("\n### Important Insights\n")
            for b in high:
                sections.append(f"- {b.memory}")
                sections.append(f"  ({b.reason})\n")

        # Failure patterns
        failures = [
            b for b in briefs if "failure" in b.reason.lower() or "avoid" in b.reason.lower()
        ]
        if failures:
            sections.append("\n### Failure Patterns to Avoid\n")
            for b in failures:
                sections.append(f"- {b.memory}")
                sections.append(f"  (Source: {b.source})\n")

        return "".join(sections)


def inject_memory_into_briefing(briefing: dict, briefs: List[MemoryBrief]) -> dict:
    """
    Inject working memory into a briefing dict.

    Args:
        briefing: Existing briefing dict
        briefs: List of MemoryBrief objects

    Returns:
        Updated briefing dict with memory injection
    """
    if not briefs:
        briefing["memory_injection_enabled"] = False
        return briefing

    formatter = WorkingMemoryFormatter()

    # Add memory section
    briefing["working_memory"] = [
        {
            "priority": b.priority,
            "memory": b.memory,
            "memory_id": b.memory_id,
            "reason": b.reason,
            "confidence": b.confidence,
            "source": b.source,
        }
        for b in briefs
    ]

    # Add system message
    system_message = formatter.format_system_message(briefs)
    if system_message:
        briefing["memory_system_message"] = system_message
        briefing["memory_injection_enabled"] = True

    # Store IDs for reinforcement
    briefing["_injected_memory_ids"] = [{"id": b.memory_id, "priority": b.priority} for b in briefs]

    return briefing
