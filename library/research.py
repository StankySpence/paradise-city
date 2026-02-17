#!/usr/bin/env python3
"""
Paradise City Library - Research Module

Provides comprehensive research capabilities:
- Web search via Brave Search API
- MCP tool integration (Perplexity, Firecrawl)
- Result caching with TTL
- Citation tracking
- Multiple backend support
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import sys
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, timedelta
from enum import Enum, auto
from pathlib import Path
from typing import Optional, List, Dict, Any, Callable, Awaitable, Tuple
from urllib.parse import urlparse
import uuid

# =============================================================================
# Type Definitions
# =============================================================================

class ResearchBackend(Enum):
    """Available research backends."""
    BRAVE = "brave"           # Brave Search API
    PERPLEXITY = "perplexity" # Perplexity AI via MCP
    FIRECRAWL = "firecrawl"   # Firecrawl via MCP
    AUTO = "auto"             # Auto-select best backend


@dataclass
class Citation:
    """A citation for research results."""
    source: str                    # URL or source identifier
    title: Optional[str] = None
    author: Optional[str] = None
    date: Optional[str] = None
    snippet: Optional[str] = None
    accessed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    
    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "title": self.title,
            "author": self.author,
            "date": self.date,
            "snippet": self.snippet,
            "accessed_at": self.accessed_at.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> Citation:
        return cls(
            source=data["source"],
            title=data.get("title"),
            author=data.get("author"),
            date=data.get("date"),
            snippet=data.get("snippet"),
            accessed_at=datetime.fromisoformat(data["accessed_at"]),
        )


@dataclass
class ResearchResult:
    """Result of a research query."""
    query: str
    content: str
    backend: ResearchBackend
    citations: List[Citation] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    query_time_ms: Optional[int] = None
    cached: bool = False
    
    def to_dict(self) -> dict:
        return {
            "query": self.query,
            "content": self.content,
            "backend": self.backend.value,
            "citations": [c.to_dict() for c in self.citations],
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
            "query_time_ms": self.query_time_ms,
            "cached": self.cached,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> ResearchResult:
        return cls(
            query=data["query"],
            content=data["content"],
            backend=ResearchBackend(data["backend"]),
            citations=[Citation.from_dict(c) for c in data.get("citations", [])],
            metadata=data.get("metadata", {}),
            created_at=datetime.fromisoformat(data["created_at"]),
            query_time_ms=data.get("query_time_ms"),
            cached=data.get("cached", False),
        )
    
    def format_with_citations(self) -> str:
        """Format result with numbered citations."""
        lines = [self.content, "", "---", "Sources:"]
        for i, citation in enumerate(self.citations, 1):
            title = citation.title or citation.source
            lines.append(f"[{i}] {title}")
            if citation.snippet:
                lines.append(f"    {citation.snippet[:100]}...")
        return "\n".join(lines)


@dataclass
class ResearchQuery:
    """A research query specification."""
    query: str
    backend: ResearchBackend = ResearchBackend.AUTO
    context: Optional[str] = None
    max_results: int = 10
    freshness: Optional[str] = None  # pd, pw, pm, py for time filters
    recency_days: Optional[int] = None
    
    def to_cache_key(self) -> str:
        """Generate a cache key for this query."""
        key_data = f"{self.query}:{self.backend.value}:{self.context or ''}:{self.freshness or ''}"
        return hashlib.sha256(key_data.encode()).hexdigest()[:16]


@dataclass
class CacheEntry:
    """A cached research result."""
    key: str
    result: ResearchResult
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    access_count: int = 0
    last_accessed: Optional[datetime] = None
    
    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "result": self.result.to_dict(),
            "created_at": self.created_at.isoformat(),
            "access_count": self.access_count,
            "last_accessed": self.last_accessed.isoformat() if self.last_accessed else None,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> CacheEntry:
        return cls(
            key=data["key"],
            result=ResearchResult.from_dict(data["result"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            access_count=data.get("access_count", 0),
            last_accessed=datetime.fromisoformat(data["last_accessed"]) if data.get("last_accessed") else None,
        )
    
    def is_expired(self, ttl_seconds: int) -> bool:
        """Check if this cache entry has expired."""
        expiry = self.created_at + timedelta(seconds=ttl_seconds)
        return datetime.now(timezone.utc) > expiry


# =============================================================================
# Backend Implementations
# =============================================================================

class BaseBackend:
    """Base class for research backends."""
    
    def __init__(self, name: ResearchBackend):
        self.name = name
        self.enabled = self._check_enabled()
    
    def _check_enabled(self) -> bool:
        """Check if this backend is enabled/available."""
        return False
    
    async def search(self, query: ResearchQuery) -> ResearchResult:
        """Execute a search query."""
        raise NotImplementedError


class BraveBackend(BaseBackend):
    """Brave Search API backend."""
    
    API_URL = "https://api.search.brave.com/res/v1/web/search"
    
    def __init__(self):
        self.api_key = os.environ.get("BRAVE_API_KEY")
        super().__init__(ResearchBackend.BRAVE)
    
    def _check_enabled(self) -> bool:
        return bool(self.api_key)
    
    async def search(self, query: ResearchQuery) -> ResearchResult:
        """Execute search via Brave Search API."""
        import aiohttp
        
        start_time = time.time()
        
        headers = {
            "Accept": "application/json",
            "X-Subscription-Token": self.api_key,
        }
        
        params = {
            "q": query.query,
            "count": min(query.max_results, 20),
            "offset": 0,
        }
        
        if query.freshness:
            params["freshness"] = query.freshness
        
        async with aiohttp.ClientSession() as session:
            async with session.get(self.API_URL, headers=headers, params=params) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    raise ResearchError(f"Brave API error {resp.status}: {error_text}")
                
                data = await resp.json()
        
        # Extract results
        web_results = data.get("web", {}).get("results", [])
        
        citations = []
        content_parts = []
        
        for result in web_results[:query.max_results]:
            citation = Citation(
                source=result.get("url", ""),
                title=result.get("title"),
                snippet=result.get("description"),
            )
            citations.append(citation)
            
            content_parts.append(f"## {result.get('title', 'Untitled')}\n")
            content_parts.append(f"Source: {result.get('url', 'Unknown')}\n")
            content_parts.append(f"{result.get('description', 'No description')}\n")
        
        query_time_ms = int((time.time() - start_time) * 1000)
        
        return ResearchResult(
            query=query.query,
            content="\n".join(content_parts),
            backend=ResearchBackend.BRAVE,
            citations=citations,
            metadata={
                "total_results": data.get("web", {}).get("total", 0),
                "api_version": "v1",
            },
            query_time_ms=query_time_ms,
        )


class PerplexityBackend(BaseBackend):
    """Perplexity AI backend via MCP."""
    
    def __init__(self):
        self.api_key = os.environ.get("PERPLEXITY_API_KEY")
        self.model = os.environ.get("PERPLEXITY_MODEL", "sonar-pro")
        super().__init__(ResearchBackend.PERPLEXITY)
    
    def _check_enabled(self) -> bool:
        return bool(self.api_key)
    
    async def search(self, query: ResearchQuery) -> ResearchResult:
        """Execute search via Perplexity API."""
        import aiohttp
        
        start_time = time.time()
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        
        messages = []
        if query.context:
            messages.append({"role": "system", "content": query.context})
        
        messages.append({"role": "user", "content": query.query})
        
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": 2000,
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.perplexity.ai/chat/completions",
                headers=headers,
                json=payload
            ) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    raise ResearchError(f"Perplexity API error {resp.status}: {error_text}")
                
                data = await resp.json()
        
        choice = data.get("choices", [{}])[0]
        message = choice.get("message", {})
        content = message.get("content", "")
        
        # Extract citations from Perplexity response
        citations = []
        raw_citations = message.get("citations", [])
        
        for i, cite_url in enumerate(raw_citations, 1):
            citations.append(Citation(
                source=cite_url,
                title=f"Source {i}",
            ))
        
        query_time_ms = int((time.time() - start_time) * 1000)
        
        return ResearchResult(
            query=query.query,
            content=content,
            backend=ResearchBackend.PERPLEXITY,
            citations=citations,
            metadata={
                "model": data.get("model"),
                "usage": data.get("usage", {}),
                "finish_reason": choice.get("finish_reason"),
            },
            query_time_ms=query_time_ms,
        )


class FirecrawlBackend(BaseBackend):
    """Firecrawl backend via MCP for web scraping."""
    
    def __init__(self):
        self.api_key = os.environ.get("FIRECRAWL_API_KEY")
        super().__init__(ResearchBackend.FIRECRAWL)
    
    def _check_enabled(self) -> bool:
        return bool(self.api_key)
    
    async def search(self, query: ResearchQuery) -> ResearchResult:
        """Execute search via Firecrawl (scrapes URLs if provided in query).n"""
        import aiohttp
        
        start_time = time.time()
        
        # Firecrawl works best with URLs, so we first search for URLs
        # This is a simplified implementation
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        
        # First, use search to find relevant URLs
        search_payload = {
            "query": query.query,
            "limit": query.max_results,
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.firecrawl.dev/v1/search",
                headers=headers,
                json=search_payload
            ) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    raise ResearchError(f"Firecrawl API error {resp.status}: {error_text}")
                
                data = await resp.json()
        
        results = data.get("data", [])
        
        citations = []
        content_parts = []
        
        for result in results:
            citation = Citation(
                source=result.get("url", ""),
                title=result.get("title"),
                snippet=result.get("description") or result.get("markdown", "")[:200],
            )
            citations.append(citation)
            
            content_parts.append(f"## {result.get('title', 'Untitled')}\n")
            content_parts.append(f"Source: {result.get('url', 'Unknown')}\n")
            
            # Firecrawl returns markdown content
            markdown = result.get("markdown", "")
            if markdown:
                content_parts.append(f"{markdown[:1000]}...\n")
            else:
                content_parts.append(f"{result.get('description', 'No description')}\n")
        
        query_time_ms = int((time.time() - start_time) * 1000)
        
        return ResearchResult(
            query=query.query,
            content="\n".join(content_parts),
            backend=ResearchBackend.FIRECRAWL,
            citations=citations,
            metadata={
                "total": data.get("total"),
            },
            query_time_ms=query_time_ms,
        )


# =============================================================================
# Exceptions
# =============================================================================

class ResearchError(Exception):
    """Error during research operation."""
    pass


class BackendNotAvailableError(ResearchError):
    """Requested backend is not available."""
    pass


class CacheError(ResearchError):
    """Error with cache operations."""
    pass


# =============================================================================
# Library Class
# =============================================================================

class Library:
    """
    Paradise City Library - Research Building
    
    Provides comprehensive research capabilities with multiple backends,
    result caching, and citation management.
    """
    
    DEFAULT_CACHE_DIR = Path.home() / ".autonomous" / "paradise-city" / "library" / "cache"
    DEFAULT_CACHE_TTL = 3600  # 1 hour default TTL
    
    def __init__(
        self,
        cache_dir: Optional[Path] = None,
        cache_ttl: int = DEFAULT_CACHE_TTL,
    ):
        """
        Initialize the Library.
        
        Args:
            cache_dir: Directory for cache storage
            cache_ttl: Default cache TTL in seconds
        """
        self.cache_dir = Path(cache_dir) if cache_dir else self.DEFAULT_CACHE_DIR
        self.cache_ttl = cache_ttl
        
        # Initialize backends
        self._backends: Dict[ResearchBackend, BaseBackend] = {
            ResearchBackend.BRAVE: BraveBackend(),
            ResearchBackend.PERPLEXITY: PerplexityBackend(),
            ResearchBackend.FIRECRAWL: FirecrawlBackend(),
        }
        
        # In-memory cache
        self._memory_cache: Dict[str, CacheEntry] = {}
        
        # Ensure directories exist
        self._ensure_directories()
        
        # Load existing cache
        self._load_cache()
    
    def _ensure_directories(self) -> None:
        """Create required directories."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_cache_path(self, key: str) -> Path:
        """Get path to cache file for a key."""
        return self.cache_dir / f"{key}.json"
    
    def _load_cache(self) -> None:
        """Load cache from disk."""
        if not self.cache_dir.exists():
            return
        
        for cache_file in self.cache_dir.glob("*.json"):
            try:
                data = json.loads(cache_file.read_text())
                entry = CacheEntry.from_dict(data)
                self._memory_cache[entry.key] = entry
            except (json.JSONDecodeError, KeyError) as e:
                # Remove corrupted cache files
                cache_file.unlink(missing_ok=True)
    
    def _save_cache_entry(self, entry: CacheEntry) -> None:
        """Save a cache entry to disk."""
        cache_path = self._get_cache_path(entry.key)
        tmp_path = cache_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(entry.to_dict(), indent=2))
        tmp_path.rename(cache_path)
    
    def _cleanup_expired_cache(self) -> None:
        """Remove expired cache entries."""
        expired_keys = [
            key for key, entry in self._memory_cache.items()
            if entry.is_expired(self.cache_ttl)
        ]
        
        for key in expired_keys:
            entry = self._memory_cache.pop(key)
            cache_path = self._get_cache_path(key)
            cache_path.unlink(missing_ok=True)
    
    def get_available_backends(self) -> List[ResearchBackend]:
        """Get list of available backends."""
        return [
            backend for backend, impl in self._backends.items()
            if impl.enabled
        ]
    
    def _select_backend(self, preferred: ResearchBackend) -> ResearchBackend:
        """Select the best available backend."""
        if preferred != ResearchBackend.AUTO and self._backends[preferred].enabled:
            return preferred
        
        # Priority order for auto-selection
        priority_order = [
            ResearchBackend.PERPLEXITY,
            ResearchBackend.BRAVE,
            ResearchBackend.FIRECRAWL,
        ]
        
        for backend in priority_order:
            if self._backends[backend].enabled:
                return backend
        
        raise BackendNotAvailableError("No research backends are available")
    
    async def research(
        self,
        query: str,
        backend: ResearchBackend = ResearchBackend.AUTO,
        context: Optional[str] = None,
        max_results: int = 10,
        use_cache: bool = True,
        freshness: Optional[str] = None,
    ) -> ResearchResult:
        """
        Execute a research query.
        
        Args:
            query: The research query
            backend: Which backend to use (AUTO for best available)
            context: Additional context for the query
            max_results: Maximum number of results
            use_cache: Whether to use cached results
            freshness: Time filter (pd=past day, pw=week, pm=month, py=year)
        
        Returns:
            ResearchResult with content and citations
        """
        research_query = ResearchQuery(
            query=query,
            backend=backend,
            context=context,
            max_results=max_results,
            freshness=freshness,
        )
        
        # Check cache
        if use_cache:
            cache_key = research_query.to_cache_key()
            cached = self.get_cached(cache_key)
            if cached:
                cached.result.cached = True
                return cached.result
        
        # Select backend
        selected_backend = self._select_backend(backend)
        backend_impl = self._backends[selected_backend]
        
        # Update query with selected backend
        research_query.backend = selected_backend
        
        # Execute search
        result = await backend_impl.search(research_query)
        
        # Cache result
        if use_cache:
            self.cache_result(cache_key, result)
        
        return result
    
    def search(
        self,
        query: str,
        backend: ResearchBackend = ResearchBackend.AUTO,
        **kwargs
    ) -> ResearchResult:
        """
        Synchronous wrapper for research().
        
        Args:
            query: The research query
            backend: Which backend to use
            **kwargs: Additional arguments passed to research()
        
        Returns:
            ResearchResult with content and citations
        """
        return asyncio.run(self.research(query, backend, **kwargs))
    
    def cache_result(self, key: str, result: ResearchResult) -> None:
        """
        Cache a research result.
        
        Args:
            key: Cache key
            result: ResearchResult to cache
        """
        entry = CacheEntry(key=key, result=result)
        self._memory_cache[key] = entry
        self._save_cache_entry(entry)
    
    def get_cached(self, key: str) -> Optional[CacheEntry]:
        """
        Get a cached result if available and not expired.
        
        Args:
            key: Cache key
        
        Returns:
            CacheEntry if found and valid, None otherwise
        """
        entry = self._memory_cache.get(key)
        
        if entry is None:
            # Try loading from disk
            cache_path = self._get_cache_path(key)
            if cache_path.exists():
                try:
                    data = json.loads(cache_path.read_text())
                    entry = CacheEntry.from_dict(data)
                    self._memory_cache[key] = entry
                except (json.JSONDecodeError, KeyError):
                    return None
            else:
                return None
        
        # Check expiration
        if entry.is_expired(self.cache_ttl):
            # Remove expired entry
            self._memory_cache.pop(key, None)
            self._get_cache_path(key).unlink(missing_ok=True)
            return None
        
        # Update access stats
        entry.access_count += 1
        entry.last_accessed = datetime.now(timezone.utc)
        
        return entry
    
    def clear_cache(self) -> int:
        """
        Clear all cached results.
        
        Returns:
            Number of entries cleared
        """
        count = len(self._memory_cache)
        self._memory_cache.clear()
        
        # Remove all cache files
        for cache_file in self.cache_dir.glob("*.json"):
            cache_file.unlink()
        
        return count
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.
        
        Returns:
            Dict with cache statistics
        """
        total_entries = len(self._memory_cache)
        expired_entries = sum(
            1 for entry in self._memory_cache.values()
            if entry.is_expired(self.cache_ttl)
        )
        
        total_accesses = sum(e.access_count for e in self._memory_cache.values())
        
        # Calculate cache size
        cache_size = sum(
            self._get_cache_path(key).stat().st_size
            for key in self._memory_cache.keys()
            if self._get_cache_path(key).exists()
        )
        
        return {
            "total_entries": total_entries,
            "expired_entries": expired_entries,
            "valid_entries": total_entries - expired_entries,
            "total_accesses": total_accesses,
            "cache_size_bytes": cache_size,
            "cache_size_mb": round(cache_size / (1024 * 1024), 2),
            "ttl_seconds": self.cache_ttl,
        }
    
    def format_citations(self, result: ResearchResult, style: str = "numbered") -> str:
        """
        Format citations in a specific style.
        
        Args:
            result: ResearchResult with citations
            style: Citation style (numbered, apa, mla)
        
        Returns:
            Formatted citations string
        """
        if not result.citations:
            return "No citations available."
        
        lines = []
        
        for i, citation in enumerate(result.citations, 1):
            if style == "numbered":
                lines.append(f"[{i}] {citation.title or citation.source}")
                if citation.source:
                    lines.append(f"    {citation.source}")
                if citation.snippet:
                    lines.append(f"    {citation.snippet[:100]}...")
            
            elif style == "apa":
                author = citation.author or "n.d."
                year = citation.date[:4] if citation.date else "n.d."
                title = citation.title or "Untitled"
                lines.append(f"{author} ({year}). {title}. {citation.source}")
            
            elif style == "mla":
                author = citation.author or "Unknown"
                title = citation.title or "Untitled"
                lines.append(f'"{title}." {citation.source}, {citation.date or "n.d."}.')
            
            lines.append("")
        
        return "\n".join(lines)


# =============================================================================
# CLI Interface
# =============================================================================

def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Paradise City Library - Research Tools",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s search "Python asyncio best practices"
  %(prog)s search "Latest React patterns" --backend perplexity
  %(prog)s cache --stats
  %(prog)s cache --clear
        """,
    )
    
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    # search command
    search_parser = subparsers.add_parser("search", help="Search for information")
    search_parser.add_argument("query", help="Search query")
    search_parser.add_argument(
        "--backend", "-b",
        choices=[b.value for b in ResearchBackend],
        default="auto",
        help="Research backend to use"
    )
    search_parser.add_argument(
        "--max-results", "-n",
        type=int,
        default=10,
        help="Maximum number of results"
    )
    search_parser.add_argument(
        "--freshness", "-f",
        choices=["pd", "pw", "pm", "py"],
        help="Time filter (pd=day, pw=week, pm=month, py=year)"
    )
    search_parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Skip cache and fetch fresh results"
    )
    search_parser.add_argument(
        "--citations", "-c",
        choices=["numbered", "apa", "mla"],
        default="numbered",
        help="Citation format"
    )
    
    # cache command
    cache_parser = subparsers.add_parser("cache", help="Manage cache")
    cache_parser.add_argument(
        "--stats",
        action="store_true",
        help="Show cache statistics"
    )
    cache_parser.add_argument(
        "--clear",
        action="store_true",
        help="Clear all cached results"
    )
    
    # backends command
    backends_parser = subparsers.add_parser("backends", help="List available backends")
    
    args = parser.parse_args()
    
    try:
        if args.command == "search":
            library = Library()
            
            backend = ResearchBackend(args.backend)
            
            result = library.search(
                query=args.query,
                backend=backend,
                max_results=args.max_results,
                use_cache=not args.no_cache,
                freshness=args.freshness,
            )
            
            print(f"Query: {result.query}")
            print(f"Backend: {result.backend.value}")
            print(f"Cached: {result.cached}")
            if result.query_time_ms:
                print(f"Query time: {result.query_time_ms}ms")
            print("-" * 60)
            print(result.content)
            print("-" * 60)
            
            if result.citations:
                print("\nCitations:")
                print(library.format_citations(result, style=args.citations))
        
        elif args.command == "cache":
            library = Library()
            
            if args.clear:
                count = library.clear_cache()
                print(f"Cleared {count} cached entries")
            
            elif args.stats or not (args.clear):
                stats = library.get_cache_stats()
                print("Cache Statistics:")
                print(f"  Total entries: {stats['total_entries']}")
                print(f"  Valid entries: {stats['valid_entries']}")
                print(f"  Expired entries: {stats['expired_entries']}")
                print(f"  Total accesses: {stats['total_accesses']}")
                print(f"  Cache size: {stats['cache_size_mb']} MB")
                print(f"  TTL: {stats['ttl_seconds']} seconds")
        
        elif args.command == "backends":
            library = Library()
            available = library.get_available_backends()
            
            print("Available Backends:")
            for backend in ResearchBackend:
                status = "✓" if backend in available else "✗"
                print(f"  [{status}] {backend.value}")
            
            print("\nEnvironment variables needed:")
            print("  BRAVE_API_KEY       - For Brave Search")
            print("  PERPLEXITY_API_KEY  - For Perplexity AI")
            print("  FIRECRAWL_API_KEY   - For Firecrawl")
    
    except BackendNotAvailableError as e:
        print(f"Error: {e}", file=sys.stderr)
        print("\nMake sure you have set the required API keys:", file=sys.stderr)
        print("  export BRAVE_API_KEY=your_key_here", file=sys.stderr)
        sys.exit(1)
    
    except ResearchError as e:
        print(f"Research error: {e}", file=sys.stderr)
        sys.exit(1)
    
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
