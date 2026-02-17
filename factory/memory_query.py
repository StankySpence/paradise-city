#!/usr/bin/env python3
"""
Memory Query Builder - Converts tickets to memory searches.

Integrates Memory v2 into the spawn pipeline for mid-workflow injection.

Part of GitHub Issue #2: Integrate mid-workflow memory injection (PreSpawn hook)
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class MemorySearchResult:
    """A single search result from memory."""

    memory_id: str
    content: str
    retrievability: float  # FSRS-6 score: 0.0-1.0
    score: float
    metadata: dict
    source: str
    state: str = "active"
    context_boost: float = 0.0


class MemoryQueryBuilder:
    """Builds memory search queries from ticket context."""

    def __init__(self):
        self._memory = None

    @property
    def memory(self):
        """Lazy-load Memory v2 to avoid import issues."""
        if self._memory is None:
            try:
                from memory.v2 import Memory

                self._memory = Memory()
            except ImportError:
                self._memory = None
        return self._memory

    def query_for_ticket(self, ticket: dict, limit: int = 10) -> list[MemorySearchResult]:
        """
        Query Memory v2 for relevant learnings.

        Args:
            ticket: Ticket dict with description, project, domain, station
            limit: Max results to return

        Returns:
            List of search results ranked by retrievability

        Note:
            Returns empty list if Memory unavailable (graceful degradation)
        """
        if not self.memory:
            return []

        try:
            # Extract searchable context from ticket
            search_term = self._extract_keywords(ticket.get("description", ""))
            context = self._build_context(ticket)

            # Search Memory v2
            results = self.memory.search(
                query=search_term,
                context=context,
                limit=limit,
                include_dormant=True,
                mode="hybrid",
            )

            # Convert to MemorySearchResult
            return [
                MemorySearchResult(
                    memory_id=r.get("id", ""),
                    content=r.get("content", ""),
                    retrievability=r.get("retrievability", 0.5),
                    score=r.get("score", 0.0),
                    metadata=r.get("metadata", {}),
                    source=r.get("source", "unknown"),
                    state=r.get("state", "active"),
                    context_boost=r.get("context_boost", 0.0),
                )
                for r in results
            ]

        except Exception as e:
            # Graceful degradation - memory unavailable
            print(f"Warning: Memory query failed: {e}")
            return []

    def _extract_keywords(self, description: str, max_words: int = 20) -> str:
        """Extract searchable keywords from ticket description."""
        words = description.split()[:max_words]
        return " ".join(words)

    def _build_context(self, ticket: dict) -> dict:
        """Build encoding specificity context for Memory search."""
        context = {}

        if project := ticket.get("project"):
            context["project"] = project

        if domain := ticket.get("domain"):
            context["domain"] = domain

        if station := ticket.get("station"):
            context["station"] = station

        # Detect language from description
        if language := self._detect_language(ticket.get("description", "")):
            context["language"] = language

        return context

    def _detect_language(self, description: str) -> Optional[str]:
        """Detect programming language from description."""
        description_lower = description.lower()

        language_patterns = {
            "python": ["fastapi", "django", "flask", "pytest", "asyncio", "python", ".py"],
            "typescript": ["typescript", "react", "next.js", "express", "node", ".ts", ".tsx"],
            "rust": ["rust", "cargo", "tokio", ".rs"],
            "sql": ["database", "postgres", "mysql", "schema", "sql", "migration"],
            "go": ["golang", "go", "grpc"],
            "shell": ["bash", "shell", "sh", "script"],
        }

        for language, keywords in language_patterns.items():
            if any(kw in description_lower for kw in keywords):
                return language

        return None
