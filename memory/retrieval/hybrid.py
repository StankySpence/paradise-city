"""
Hybrid Search for Memory v2

Combines BM25 keyword search with semantic vector search using
Reciprocal Rank Fusion (RRF) for result merging.

Architecture:
    Query --> [BM25 Search] --> ranked results
         |
         --> [Semantic Search] --> ranked results
         |
         --> [RRF Fusion] --> merged final results

Usage:
    from memory.retrieval.hybrid import HybridSearch

    hs = HybridSearch()
    results = hs.search("route ordering", limit=10, mode='hybrid')

    # Access individual search modes
    bm25_results = hs.bm25("route ordering")
    semantic_results = hs.semantic("API patterns")
"""

from __future__ import annotations

import json
import math
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Optional

from memory.core.config import get_config
from memory.core.entry import MemoryEntry, MemoryState
from memory.ingestion.embeddings import embed, cosine_similarity


# Type alias for search modes
SearchMode = Literal["keyword", "semantic", "hybrid"]


@dataclass
class SearchResult:
    """A single search result with score and metadata."""

    id: str
    content: str
    score: float
    metadata: dict[str, Any]
    source: str  # 'bm25', 'semantic', or 'hybrid'
    entry: Optional[MemoryEntry] = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "content": self.content,
            "score": self.score,
            "metadata": self.metadata,
            "source": self.source,
        }


def rrf_score(rank: int, k: int = 60) -> float:
    """
    Calculate Reciprocal Rank Fusion score.

    The RRF formula: 1 / (k + rank)

    Args:
        rank: Position in the ranked list (1-indexed)
        k: Smoothing constant (default: 60, as per original RRF paper)

    Returns:
        RRF score for this rank position
    """
    return 1.0 / (k + rank)


def reciprocal_rank_fusion(
    results_lists: list[list[SearchResult]],
    k: int = 60,
) -> list[SearchResult]:
    """
    Merge multiple ranked result lists using Reciprocal Rank Fusion.

    RRF is a simple but effective rank aggregation method that:
    - Doesn't require score normalization
    - Works well with different scoring schemes
    - Gives diminishing credit for lower ranks

    Args:
        results_lists: List of ranked result lists to merge
        k: Smoothing constant (default: 60)

    Returns:
        Merged and re-ranked list of results
    """
    # Accumulate RRF scores by document ID
    scores: dict[str, float] = defaultdict(float)
    results_by_id: dict[str, SearchResult] = {}

    for result_list in results_lists:
        for rank, result in enumerate(result_list, start=1):
            scores[result.id] += rrf_score(rank, k)
            # Keep the result with highest individual score for metadata
            if result.id not in results_by_id or result.score > results_by_id[result.id].score:
                results_by_id[result.id] = result

    # Create merged results with RRF scores
    merged = []
    for doc_id, rrf in scores.items():
        original = results_by_id[doc_id]
        merged.append(
            SearchResult(
                id=doc_id,
                content=original.content,
                score=rrf,
                metadata=original.metadata,
                source="hybrid",
                entry=original.entry,
            )
        )

    # Sort by RRF score descending
    merged.sort(key=lambda x: -x.score)

    return merged


def bm25_search(
    query: str,
    limit: int = 10,
    db_path: Optional[Path] = None,
    state_filter: Optional[list[MemoryState]] = None,
) -> list[SearchResult]:
    """
    BM25 keyword search using SQLite FTS5.

    Args:
        query: Search query (supports FTS5 syntax)
        limit: Maximum results to return
        db_path: Optional database path (defaults to config)
        state_filter: Optional states to filter by

    Returns:
        List of SearchResult objects ranked by BM25 score
    """
    if db_path is None:
        config = get_config()
        db_path = config.data_dir / "memory.db"

    if not db_path.exists():
        return []

    results = []

    with sqlite3.connect(str(db_path)) as conn:
        conn.row_factory = sqlite3.Row

        # Build query with optional state filter
        # BM25 returns negative scores (more negative = more relevant)
        # We negate to get positive scores where higher = better
        sql = """
            SELECT m.*, -bm25(memories_fts) AS bm25_score
            FROM memories m
            JOIN memories_fts ON m.rowid = memories_fts.rowid
            WHERE memories_fts MATCH ?
        """
        params: list[Any] = [query]

        if state_filter:
            placeholders = ",".join("?" * len(state_filter))
            sql += f" AND m.state IN ({placeholders})"
            params.extend([s.value for s in state_filter])

        sql += " ORDER BY bm25_score DESC LIMIT ?"
        params.append(limit)

        try:
            rows = conn.execute(sql, params).fetchall()
        except sqlite3.OperationalError as e:
            # Handle case where FTS table doesn't exist or query syntax error
            if "no such table" in str(e).lower() or "fts5" in str(e).lower():
                return []
            # For syntax errors, try simple prefix match
            try:
                # Add wildcard for prefix matching
                query_escaped = query.replace('"', '""')
                params[0] = f'"{query_escaped}"*'
                rows = conn.execute(sql, params).fetchall()
            except sqlite3.OperationalError:
                return []

        for row in rows:
            metadata = json.loads(row["metadata"]) if row["metadata"] else {}
            results.append(
                SearchResult(
                    id=row["id"],
                    content=row["content"],
                    score=row["bm25_score"],
                    metadata=metadata,
                    source="bm25",
                )
            )

    return results


def semantic_search(
    query: str,
    limit: int = 10,
    db_path: Optional[Path] = None,
    state_filter: Optional[list[MemoryState]] = None,
) -> list[SearchResult]:
    """
    Semantic search using embedding cosine similarity.

    Args:
        query: Search query
        limit: Maximum results to return
        db_path: Optional database path (defaults to config)
        state_filter: Optional states to filter by

    Returns:
        List of SearchResult objects ranked by cosine similarity
    """
    if db_path is None:
        config = get_config()
        db_path = config.data_dir / "memory.db"

    if not db_path.exists():
        return []

    # Generate query embedding
    try:
        query_embedding = embed(query)
    except (ConnectionError, ValueError):
        # If Ollama is unavailable, return empty results
        return []

    results = []

    with sqlite3.connect(str(db_path)) as conn:
        conn.row_factory = sqlite3.Row

        # Get all embeddings with memory data
        sql = """
            SELECT m.*, e.embedding
            FROM memories m
            JOIN embeddings e ON m.id = e.memory_id
        """
        params: list[Any] = []

        if state_filter:
            placeholders = ",".join("?" * len(state_filter))
            sql += f" WHERE m.state IN ({placeholders})"
            params.extend([s.value for s in state_filter])

        try:
            rows = conn.execute(sql, params).fetchall()
        except sqlite3.OperationalError:
            return []

        # Calculate cosine similarity for each
        for row in rows:
            try:
                doc_embedding = json.loads(row["embedding"])
                similarity = cosine_similarity(query_embedding, doc_embedding)
            except (json.JSONDecodeError, ValueError):
                continue

            metadata = json.loads(row["metadata"]) if row["metadata"] else {}
            results.append(
                SearchResult(
                    id=row["id"],
                    content=row["content"],
                    score=similarity,
                    metadata=metadata,
                    source="semantic",
                )
            )

    # Sort by similarity descending
    results.sort(key=lambda x: -x.score)

    return results[:limit]


class HybridSearch:
    """
    Hybrid search combining BM25 and semantic search with RRF fusion.

    Supports three modes:
    - 'keyword': BM25 only (fast, exact match focused)
    - 'semantic': Vector similarity only (conceptual matching)
    - 'hybrid': Both combined with RRF (best overall)

    Usage:
        hs = HybridSearch()

        # Full hybrid search
        results = hs.search("route ordering", mode='hybrid')

        # Individual modes
        keyword_results = hs.search("FastAPI", mode='keyword')
        semantic_results = hs.search("how to order API endpoints", mode='semantic')
    """

    def __init__(
        self,
        db_path: Optional[Path] = None,
        rrf_k: int = 60,
        keyword_weight: float = 0.5,
        semantic_weight: float = 0.5,
    ):
        """
        Initialize HybridSearch.

        Args:
            db_path: Optional database path (defaults to config)
            rrf_k: RRF smoothing constant (default: 60)
            keyword_weight: Weight for keyword search in blended scoring (0.0-1.0)
            semantic_weight: Weight for semantic search in blended scoring (0.0-1.0)
        """
        if db_path is None:
            config = get_config()
            db_path = config.data_dir / "memory.db"

        self.db_path = Path(db_path)
        self.rrf_k = rrf_k
        self.keyword_weight = keyword_weight
        self.semantic_weight = semantic_weight

    def search(
        self,
        query: str,
        limit: int = 10,
        mode: SearchMode = "hybrid",
        state_filter: Optional[list[MemoryState]] = None,
    ) -> list[dict[str, Any]]:
        """
        Search memories using the specified mode.

        Args:
            query: Search query
            limit: Maximum results to return
            mode: Search mode ('keyword', 'semantic', 'hybrid')
            state_filter: Optional states to filter by

        Returns:
            List of result dictionaries with id, content, score, metadata, source
        """
        if mode == "keyword":
            results = self.bm25(query, limit=limit, state_filter=state_filter)
        elif mode == "semantic":
            results = self.semantic(query, limit=limit, state_filter=state_filter)
        else:  # hybrid
            results = self._hybrid_search(query, limit=limit, state_filter=state_filter)

        return [r.to_dict() for r in results]

    def bm25(
        self,
        query: str,
        limit: int = 10,
        state_filter: Optional[list[MemoryState]] = None,
    ) -> list[SearchResult]:
        """
        BM25 keyword search.

        Args:
            query: Search query
            limit: Maximum results
            state_filter: Optional state filter

        Returns:
            List of SearchResult objects
        """
        return bm25_search(
            query,
            limit=limit,
            db_path=self.db_path,
            state_filter=state_filter,
        )

    def semantic(
        self,
        query: str,
        limit: int = 10,
        state_filter: Optional[list[MemoryState]] = None,
    ) -> list[SearchResult]:
        """
        Semantic vector search.

        Args:
            query: Search query
            limit: Maximum results
            state_filter: Optional state filter

        Returns:
            List of SearchResult objects
        """
        return semantic_search(
            query,
            limit=limit,
            db_path=self.db_path,
            state_filter=state_filter,
        )

    def _hybrid_search(
        self,
        query: str,
        limit: int = 10,
        state_filter: Optional[list[MemoryState]] = None,
    ) -> list[SearchResult]:
        """
        Hybrid search combining BM25 and semantic with RRF.

        Args:
            query: Search query
            limit: Maximum results
            state_filter: Optional state filter

        Returns:
            List of SearchResult objects with RRF scores
        """
        # Get more results from each to have good fusion candidates
        fetch_limit = limit * 2

        bm25_results = self.bm25(query, limit=fetch_limit, state_filter=state_filter)
        semantic_results = self.semantic(query, limit=fetch_limit, state_filter=state_filter)

        # If only one source has results, return those
        if not bm25_results and not semantic_results:
            return []
        if not bm25_results:
            return semantic_results[:limit]
        if not semantic_results:
            return bm25_results[:limit]

        # Fuse results using RRF
        fused = reciprocal_rank_fusion(
            [bm25_results, semantic_results],
            k=self.rrf_k,
        )

        return fused[:limit]

    def _rerank_results(
        self,
        query: str,
        candidates: list[SearchResult],
        method: str = "rrf",
    ) -> list[SearchResult]:
        """
        Rerank search results using specified method.

        Implements Reciprocal Rank Fusion (RRF) as default reranking strategy.
        Can be extended to support other methods like cross-encoder reranking.

        Args:
            query: Original search query
            candidates: List of candidate results to rerank
            method: Reranking method ('rrf', 'relevance', 'hybrid')

        Returns:
            Reranked list of SearchResult objects
        """
        if not candidates:
            return []

        if method == "rrf":
            # Use RRF with single result list (maintains original ranking)
            return reciprocal_rank_fusion([candidates], k=self.rrf_k)

        elif method == "relevance":
            # Compute relevance scores and rerank
            scored = []
            for candidate in candidates:
                relevance = self._compute_relevance_score(query, candidate.to_dict())
                scored.append(
                    SearchResult(
                        id=candidate.id,
                        content=candidate.content,
                        score=relevance,
                        metadata=candidate.metadata,
                        source=candidate.source,
                        entry=candidate.entry,
                    )
                )
            scored.sort(key=lambda x: -x.score)
            return scored

        elif method == "hybrid":
            # Blend original scores with relevance scores
            scored = []
            for candidate in candidates:
                relevance = self._compute_relevance_score(query, candidate.to_dict())
                # Weighted blend of original score and relevance
                blended_score = (
                    self.keyword_weight * candidate.score + self.semantic_weight * relevance
                )
                scored.append(
                    SearchResult(
                        id=candidate.id,
                        content=candidate.content,
                        score=blended_score,
                        metadata=candidate.metadata,
                        source=candidate.source,
                        entry=candidate.entry,
                    )
                )
            scored.sort(key=lambda x: -x.score)
            return scored

        # Unknown method, return as-is
        return candidates

    def _compute_relevance_score(self, query: str, entry: dict[str, Any]) -> float:
        """
        Compute relevance score using TF-IDF + cosine similarity blend.

        Combines:
        - TF-IDF term matching (keyword relevance)
        - Cosine similarity (semantic relevance)

        Args:
            query: Search query
            entry: Memory entry dictionary with 'content' field

        Returns:
            Relevance score (0.0-1.0)
        """
        content = entry.get("content", "")
        if not content or not query:
            return 0.0

        # Tokenize (simple whitespace + lowercase)
        query_terms = query.lower().split()
        content_terms = content.lower().split()

        if not query_terms or not content_terms:
            return 0.0

        # --- Term Overlap Component ---
        # Percentage of query terms found in content
        query_set = set(query_terms)
        content_set = set(content_terms)
        matched_terms = query_set & content_set
        term_coverage = len(matched_terms) / len(query_set) if query_set else 0.0

        # --- TF-IDF Component ---
        # Term frequency in document
        content_counter = Counter(content_terms)
        total_terms = len(content_terms)

        # Compute TF-IDF score for matched query terms only
        tfidf_score = 0.0
        for term in matched_terms:
            tf = content_counter[term] / total_terms
            # Simplified IDF (log of inverse document frequency)
            # Higher IDF for rarer terms (terms that appear fewer times)
            idf = math.log(1 + (total_terms / content_counter[term]))
            tfidf_score += tf * idf

        # Normalize TF-IDF by number of matched terms
        if matched_terms:
            tfidf_score /= len(matched_terms)
            # Scale by coverage (reward matching more query terms)
            tfidf_score *= term_coverage

        # --- Cosine Similarity Component ---
        # Jaccard-style similarity (set overlap)
        if not matched_terms:
            cosine_sim = 0.0
        else:
            # Cosine similarity = overlap / sqrt(|query| * |content|)
            cosine_sim = len(matched_terms) / math.sqrt(len(query_set) * len(content_set))

        # --- Blend TF-IDF and Cosine ---
        # TF-IDF weight: 0.6, Cosine weight: 0.4
        # (keyword match slightly favored over set overlap)
        relevance = 0.6 * min(tfidf_score, 1.0) + 0.4 * cosine_sim

        return min(relevance, 1.0)

    def health(self) -> dict[str, Any]:
        """
        Check search system health.

        Returns:
            Dictionary with health information
        """
        status = {
            "db_exists": self.db_path.exists(),
            "db_path": str(self.db_path),
            "fts_available": False,
            "embeddings_available": False,
            "ollama_available": False,
        }

        if not self.db_path.exists():
            return status

        with sqlite3.connect(str(self.db_path)) as conn:
            # Check FTS
            try:
                conn.execute("SELECT * FROM memories_fts LIMIT 1")
                status["fts_available"] = True
            except sqlite3.OperationalError:
                pass

            # Check embeddings
            try:
                count = conn.execute("SELECT COUNT(*) FROM embeddings").fetchone()[0]
                status["embeddings_available"] = count > 0
                status["embeddings_count"] = count
            except sqlite3.OperationalError:
                pass

        # Check Ollama
        try:
            embed("test", use_cache=False)
            status["ollama_available"] = True
        except (ConnectionError, ValueError):
            pass

        return status
