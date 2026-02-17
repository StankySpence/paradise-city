"""
Paradise City Library - Research Building

The Library provides research capabilities for Paradise City agents:
- Web search integration (Brave Search API)
- MCP tool support (Perplexity, Firecrawl)
- Research query handling with caching
- Citation management
- Multiple research backend support

Usage:
    from library import Library
    from library.research import ResearchBackend

    lib = Library()

    # Web search
    results = lib.search("Python asyncio best practices")

    # Research with specific backend
    project = lib.research(
        query="Latest React patterns",
        backend=ResearchBackend.PERPLEXITY
    )

    # Get cached results
    cached = lib.get_cached("query_key")
"""

from library.research import (
    CacheEntry,
    Citation,
    Library,
    ResearchBackend,
    ResearchQuery,
    ResearchResult,
)

__all__ = [
    "Library",
    "ResearchBackend",
    "ResearchQuery",
    "ResearchResult",
    "Citation",
    "CacheEntry",
]

__version__ = "1.0.0"
