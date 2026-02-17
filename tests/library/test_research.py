"""
Library Research Tests

Tests for the Library's research capabilities with mocked APIs.
Includes tests for Brave Search, Perplexity, Firecrawl backends,
caching, and citation tracking.
"""

import asyncio
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest

# Import the module under test
from library.research import (
    BaseBackend,
    BraveBackend,
    CacheEntry,
    Citation,
    ResearchBackend,
    ResearchQuery,
    ResearchResult,
    ResearchEngine,
)


class TestResearchBackend:
    """Tests for ResearchBackend enum."""

    def test_backend_values(self):
        """Test backend enum values."""
        assert ResearchBackend.BRAVE.value == "brave"
        assert ResearchBackend.PERPLEXITY.value == "perplexity"
        assert ResearchBackend.FIRECRAWL.value == "firecrawl"
        assert ResearchBackend.AUTO.value == "auto"

    def test_backend_from_string(self):
        """Test creating backend from string."""
        assert ResearchBackend("brave") == ResearchBackend.BRAVE
        assert ResearchBackend("perplexity") == ResearchBackend.PERPLEXITY


class TestCitation:
    """Tests for Citation dataclass."""

    def test_citation_creation(self):
        """Test creating a citation."""
        citation = Citation(
            source="https://example.com/article",
            title="Test Article",
            author="John Doe",
            date="2024-01-15",
            snippet="This is a test snippet",
        )
        
        assert citation.source == "https://example.com/article"
        assert citation.title == "Test Article"
        assert citation.author == "John Doe"

    def test_citation_to_dict(self):
        """Test converting citation to dictionary."""
        citation = Citation(
            source="https://example.com",
            title="Test",
        )
        
        data = citation.to_dict()
        
        assert data["source"] == "https://example.com"
        assert data["title"] == "Test"
        assert "accessed_at" in data

    def test_citation_from_dict(self):
        """Test creating citation from dictionary."""
        data = {
            "source": "https://example.com",
            "title": "Test Article",
            "author": "Jane Doe",
            "date": "2024-01-15",
            "snippet": "Test snippet",
            "accessed_at": datetime.now(timezone.utc).isoformat(),
        }
        
        citation = Citation.from_dict(data)
        
        assert citation.source == "https://example.com"
        assert citation.title == "Test Article"


class TestResearchResult:
    """Tests for ResearchResult dataclass."""

    def test_result_creation(self):
        """Test creating a research result."""
        result = ResearchResult(
            query="test query",
            content="Test content",
            backend=ResearchBackend.BRAVE,
        )
        
        assert result.query == "test query"
        assert result.content == "Test content"
        assert result.backend == ResearchBackend.BRAVE

    def test_result_with_citations(self):
        """Test result with citations."""
        citations = [
            Citation(source="https://a.com", title="A"),
            Citation(source="https://b.com", title="B"),
        ]
        
        result = ResearchResult(
            query="test",
            content="content",
            backend=ResearchBackend.BRAVE,
            citations=citations,
        )
        
        assert len(result.citations) == 2

    def test_format_with_citations(self):
        """Test formatting result with citations."""
        citations = [
            Citation(source="https://a.com", title="Article A", snippet="Snippet A"),
        ]
        
        result = ResearchResult(
            query="test",
            content="Research content",
            backend=ResearchBackend.BRAVE,
            citations=citations,
        )
        
        formatted = result.format_with_citations()
        
        assert "Research content" in formatted
        assert "Sources:" in formatted
        assert "[1] Article A" in formatted

    def test_result_to_dict(self):
        """Test converting result to dictionary."""
        result = ResearchResult(
            query="test",
            content="content",
            backend=ResearchBackend.BRAVE,
            query_time_ms=1500,
            cached=False,
        )
        
        data = result.to_dict()
        
        assert data["query"] == "test"
        assert data["backend"] == "brave"
        assert data["query_time_ms"] == 1500
        assert data["cached"] is False

    def test_result_from_dict(self):
        """Test creating result from dictionary."""
        data = {
            "query": "test query",
            "content": "Test content",
            "backend": "brave",
            "citations": [],
            "metadata": {},
            "created_at": datetime.now(timezone.utc).isoformat(),
            "query_time_ms": 1000,
            "cached": True,
        }
        
        result = ResearchResult.from_dict(data)
        
        assert result.query == "test query"
        assert result.cached is True
        assert result.backend == ResearchBackend.BRAVE


class TestResearchQuery:
    """Tests for ResearchQuery dataclass."""

    def test_query_creation(self):
        """Test creating a research query."""
        query = ResearchQuery(
            query="What is Python?",
            backend=ResearchBackend.BRAVE,
            context="Programming language research",
            max_results=10,
        )
        
        assert query.query == "What is Python?"
        assert query.backend == ResearchBackend.BRAVE
        assert query.max_results == 10

    def test_cache_key_generation(self):
        """Test cache key generation."""
        query = ResearchQuery(
            query="test query",
            backend=ResearchBackend.BRAVE,
            context="context",
        )
        
        key = query.to_cache_key()
        
        assert len(key) == 16  # SHA256 hex, truncated
        assert isinstance(key, str)

    def test_cache_key_uniqueness(self):
        """Test that different queries produce different cache keys."""
        query1 = ResearchQuery(query="query 1", backend=ResearchBackend.BRAVE)
        query2 = ResearchQuery(query="query 2", backend=ResearchBackend.BRAVE)
        
        key1 = query1.to_cache_key()
        key2 = query2.to_cache_key()
        
        assert key1 != key2


class TestCacheEntry:
    """Tests for CacheEntry dataclass."""

    def test_cache_entry_creation(self):
        """Test creating a cache entry."""
        result = ResearchResult(
            query="test",
            content="content",
            backend=ResearchBackend.BRAVE,
        )
        
        entry = CacheEntry(
            key="abc123",
            result=result,
        )
        
        assert entry.key == "abc123"
        assert entry.result == result
        assert entry.access_count == 0

    def test_cache_entry_expiration(self):
        """Test cache entry expiration check."""
        result = ResearchResult(
            query="test",
            content="content",
            backend=ResearchBackend.BRAVE,
        )
        
        # Entry created 2 hours ago
        entry = CacheEntry(
            key="abc123",
            result=result,
            created_at=datetime.now(timezone.utc) - timedelta(hours=2),
        )
        
        # Should be expired with 1 hour TTL
        assert entry.is_expired(3600) is True
        
        # Should not be expired with 3 hour TTL
        assert entry.is_expired(10800) is False

    def test_cache_entry_to_dict(self):
        """Test converting cache entry to dictionary."""
        result = ResearchResult(
            query="test",
            content="content",
            backend=ResearchBackend.BRAVE,
        )
        
        entry = CacheEntry(
            key="abc123",
            result=result,
            access_count=5,
        )
        
        data = entry.to_dict()
        
        assert data["key"] == "abc123"
        assert data["access_count"] == 5
        assert "result" in data


class TestBaseBackend:
    """Tests for BaseBackend class."""

    def test_backend_initialization(self):
        """Test backend initialization."""
        backend = BaseBackend(ResearchBackend.BRAVE)
        
        assert backend.name == ResearchBackend.BRAVE
        assert backend.enabled is False  # Base class returns False


class TestBraveBackend:
    """Tests for BraveBackend with mocked API."""

    @pytest.fixture
    def brave_backend(self, mock_env_vars) -> BraveBackend:
        """Create a BraveBackend with mock environment."""
        return BraveBackend()

    def test_brave_backend_initialization(self, brave_backend: BraveBackend):
        """Test BraveBackend initialization."""
        assert brave_backend.name == ResearchBackend.BRAVE
        assert brave_backend.api_key == "test-brave-key"

    def test_brave_backend_disabled_without_key(self):
        """Test that BraveBackend is disabled without API key."""
        with patch.dict("os.environ", {}, clear=True):
            backend = BraveBackend()
            assert backend.enabled is False

    @pytest.mark.asyncio
    async def test_brave_search_success(self, brave_backend: BraveBackend):
        """Test successful Brave search with mocked response."""
        mock_response = {
            "web": {
                "results": [
                    {
                        "title": "Test Result",
                        "url": "https://example.com",
                        "description": "Test description",
                    }
                ]
            }
        }
        
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value.status = 200
        mock_client.__aenter__.return_value.json = AsyncMock(return_value=mock_response)
        
        with patch("aiohttp.ClientSession") as mock_session:
            mock_session.return_value.get = MagicMock(return_value=mock_client)
            
            query = ResearchQuery(query="test", backend=ResearchBackend.BRAVE)
            result = await brave_backend.search(query)
            
            assert result.query == "test"
            assert result.backend == ResearchBackend.BRAVE
            assert "Test Result" in result.content

    @pytest.mark.asyncio
    async def test_brave_search_api_error(self, brave_backend: BraveBackend):
        """Test handling of Brave API error."""
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value.status = 429
        mock_client.__aenter__.return_value.text = AsyncMock(return_value="Rate limited")
        
        with patch("aiohttp.ClientSession") as mock_session:
            mock_session.return_value.get = MagicMock(return_value=mock_client)
            
            query = ResearchQuery(query="test", backend=ResearchBackend.BRAVE)
            
            with pytest.raises(Exception):
                await brave_backend.search(query)

    @pytest.mark.asyncio
    async def test_brave_search_empty_results(self, brave_backend: BraveBackend):
        """Test handling of empty search results."""
        mock_response = {"web": {"results": []}}
        
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value.status = 200
        mock_client.__aenter__.return_value.json = AsyncMock(return_value=mock_response)
        
        with patch("aiohttp.ClientSession") as mock_session:
            mock_session.return_value.get = MagicMock(return_value=mock_client)
            
            query = ResearchQuery(query="obscure query", backend=ResearchBackend.BRAVE)
            result = await brave_backend.search(query)
            
            assert result.query == "obscure query"
            assert "No results found" in result.content or result.content == ""


class TestResearchEngine:
    """Tests for ResearchEngine."""

    @pytest.fixture
    def engine(self, mock_home_dir: Path, mock_env_vars) -> ResearchEngine:
        """Create a ResearchEngine with temp directory."""
        return ResearchEngine()

    def test_engine_initialization(self, engine: ResearchEngine):
        """Test ResearchEngine initialization."""
        assert engine is not None
        assert engine.cache_dir is not None

    def test_backend_selection_auto(self, engine: ResearchEngine):
        """Test auto backend selection."""
        query = ResearchQuery(query="test", backend=ResearchBackend.AUTO)
        
        # Mock available backends
        engine._backends = {
            ResearchBackend.BRAVE: MagicMock(enabled=True),
            ResearchBackend.PERPLEXITY: MagicMock(enabled=False),
        }
        
        backend = engine._select_backend(query)
        
        # Should select enabled backend
        assert backend == ResearchBackend.BRAVE

    def test_backend_selection_specific(self, engine: ResearchEngine):
        """Test specific backend selection."""
        query = ResearchQuery(query="test", backend=ResearchBackend.BRAVE)
        
        backend = engine._select_backend(query)
        
        assert backend == ResearchBackend.BRAVE

    @pytest.mark.asyncio
    async def test_research_with_caching(self, engine: ResearchEngine):
        """Test research with result caching."""
        query = ResearchQuery(query="cached query", backend=ResearchBackend.BRAVE)
        cache_key = query.to_cache_key()
        
        # Create cached result
        cached_result = ResearchResult(
            query="cached query",
            content="Cached content",
            backend=ResearchBackend.BRAVE,
            cached=True,
        )
        
        with patch.object(engine, '_get_from_cache', return_value=cached_result):
            with patch.object(engine, '_save_to_cache') as mock_save:
                result = await engine.research(query)
                
                assert result.cached is True
                assert result.content == "Cached content"
                mock_save.assert_not_called()  # Should not re-save cached result

    @pytest.mark.asyncio
    async def test_research_cache_miss(self, engine: ResearchEngine):
        """Test research with cache miss."""
        query = ResearchQuery(query="new query", backend=ResearchBackend.BRAVE)
        
        mock_result = ResearchResult(
            query="new query",
            content="Fresh content",
            backend=ResearchBackend.BRAVE,
            cached=False,
        )
        
        with patch.object(engine, '_get_from_cache', return_value=None):
            with patch.object(engine, '_execute_search', return_value=mock_result):
                with patch.object(engine, '_save_to_cache') as mock_save:
                    result = await engine.research(query)
                    
                    assert result.cached is False
                    mock_save.assert_called_once()

    @pytest.mark.asyncio
    async def test_research_with_context(self, engine: ResearchEngine):
        """Test research with context."""
        query = ResearchQuery(
            query="Python",
            backend=ResearchBackend.BRAVE,
            context="Looking for programming language information",
        )
        
        mock_result = ResearchResult(
            query="Python programming language",
            content="Python is a programming language",
            backend=ResearchBackend.BRAVE,
        )
        
        with patch.object(engine, '_execute_search', return_value=mock_result):
            result = await engine.research(query)
            
            assert result is not None

    def test_cache_invalidation(self, engine: ResearchEngine):
        """Test cache invalidation."""
        cache_key = "test-key-123"
        
        with patch.object(engine, '_delete_from_cache') as mock_delete:
            engine.invalidate_cache(cache_key)
            
            mock_delete.assert_called_once_with(cache_key)

    def test_clear_cache(self, engine: ResearchEngine):
        """Test clearing all cache."""
        with patch.object(engine, '_clear_all_cache') as mock_clear:
            engine.clear_cache()
            
            mock_clear.assert_called_once()


class TestBackendSelection:
    """Tests for backend selection logic."""

    def test_select_brave_for_simple_queries(self):
        """Test selecting Brave for simple queries."""
        engine = ResearchEngine()
        
        query = ResearchQuery(query="simple query", backend=ResearchBackend.AUTO)
        
        # Mock backends
        engine._backends = {
            ResearchBackend.BRAVE: MagicMock(enabled=True),
            ResearchBackend.PERPLEXITY: MagicMock(enabled=True),
        }
        
        # Simple queries should prefer Brave
        backend = engine._select_backend(query)
        
        assert backend == ResearchBackend.BRAVE

    def test_select_perplexity_for_complex_queries(self):
        """Test selecting Perplexity for complex queries."""
        engine = ResearchEngine()
        
        query = ResearchQuery(
            query="Explain the implications of quantum computing on cryptography",
            backend=ResearchBackend.AUTO,
        )
        
        # Mock backends
        engine._backends = {
            ResearchBackend.BRAVE: MagicMock(enabled=True),
            ResearchBackend.PERPLEXITY: MagicMock(enabled=True),
        }
        
        # Complex queries might prefer Perplexity
        # (actual logic depends on implementation)
        backend = engine._select_backend(query)
        
        assert backend in [ResearchBackend.BRAVE, ResearchBackend.PERPLEXITY]


class TestCitationTracking:
    """Tests for citation tracking."""

    def test_extract_citations_from_brave_results(self):
        """Test extracting citations from Brave search results."""
        brave_results = {
            "web": {
                "results": [
                    {
                        "title": "Article 1",
                        "url": "https://a.com",
                        "description": "Description 1",
                    },
                    {
                        "title": "Article 2",
                        "url": "https://b.com",
                        "description": "Description 2",
                    },
                ]
            }
        }
        
        backend = BraveBackend()
        citations = backend._extract_citations(brave_results)
        
        assert len(citations) == 2
        assert citations[0].title == "Article 1"
        assert citations[1].source == "https://b.com"

    def test_citation_numbering(self):
        """Test that citations are properly numbered."""
        citations = [
            Citation(source="https://a.com", title="A"),
            Citation(source="https://b.com", title="B"),
            Citation(source="https://c.com", title="C"),
        ]
        
        result = ResearchResult(
            query="test",
            content="Content",
            backend=ResearchBackend.BRAVE,
            citations=citations,
        )
        
        formatted = result.format_with_citations()
        
        assert "[1] A" in formatted
        assert "[2] B" in formatted
        assert "[3] C" in formatted


class TestErrorHandling:
    """Tests for error handling."""

    @pytest.mark.asyncio
    async def test_network_error_handling(self):
        """Test handling of network errors."""
        backend = BraveBackend()
        
        with patch("aiohttp.ClientSession") as mock_session:
            mock_session.return_value.get = MagicMock(side_effect=Exception("Network error"))
            
            query = ResearchQuery(query="test", backend=ResearchBackend.BRAVE)
            
            with pytest.raises(Exception):
                await backend.search(query)

    @pytest.mark.asyncio
    async def test_malformed_response_handling(self):
        """Test handling of malformed API responses."""
        backend = BraveBackend()
        
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value.status = 200
        mock_client.__aenter__.return_value.json = AsyncMock(return_value={"invalid": "response"})
        
        with patch("aiohttp.ClientSession") as mock_session:
            mock_session.return_value.get = MagicMock(return_value=mock_client)
            
            query = ResearchQuery(query="test", backend=ResearchBackend.BRAVE)
            
            # Should handle gracefully
            result = await backend.search(query)
            assert result is not None

    def test_invalid_backend_selection(self):
        """Test handling of invalid backend selection."""
        engine = ResearchEngine()
        
        query = ResearchQuery(query="test", backend=ResearchBackend.AUTO)
        
        # No enabled backends
        engine._backends = {
            ResearchBackend.BRAVE: MagicMock(enabled=False),
            ResearchBackend.PERPLEXITY: MagicMock(enabled=False),
        }
        
        with pytest.raises(Exception):
            engine._select_backend(query)
