"""
Memory Retrieval Module - Paradise City Memory v2

Hybrid retrieval combining BM25 keyword search with semantic vector search,
plus context matching for encoding specificity.

Usage:
    from memory.retrieval import HybridSearch, ContextMatcher

    # Hybrid search (BM25 + semantic + RRF fusion)
    hs = HybridSearch()
    results = hs.search("route ordering", limit=10, mode='hybrid')

    # Individual search modes
    bm25_results = hs.search("route ordering", mode='keyword')
    semantic_results = hs.search("API endpoint patterns", mode='semantic')

    # Context matching for encoding specificity
    cm = ContextMatcher()
    boost = cm.match_context(
        memory_context={'project': 'web-api'},
        query_context={'project': 'web-api'}
    )  # Returns 1.0 for exact match

Components:
    - bm25_search: FTS5-based keyword search with BM25 ranking
    - semantic_search: Vector similarity search using embeddings
    - reciprocal_rank_fusion: Merge results from multiple rankers
    - HybridSearch: Main class combining all search modes
    - ContextMatcher: Encoding specificity matching for context boost
"""

from memory.retrieval.context import (
    ContextMatcher,
)
from memory.retrieval.hybrid import (
    HybridSearch,
    bm25_search,
    reciprocal_rank_fusion,
    semantic_search,
)

__all__ = [
    "HybridSearch",
    "bm25_search",
    "semantic_search",
    "reciprocal_rank_fusion",
    "ContextMatcher",
]
