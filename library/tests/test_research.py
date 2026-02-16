"""
Tests for the Library Research module.
"""

import json
import os
import sys
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock, MagicMock

import pytest

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from library.research import (
    Library,
    ResearchBackend,
    ResearchQuery,
    ResearchResult,
    Citation,
    CacheEntry,
    BraveBackend,
    PerplexityBackend,
    FirecrawlBackend,
    ResearchError,
    BackendNotAvailableError,
)


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def temp_cache_dir(tmp_path):
    """Create a temporary cache directory."""
    return tmp_path / "library_cache"


@pytest.fixture
def library(temp_cache_dir):
    """Create a Library instance with temp cache."""
    return Library(cache_dir=temp_cache_dir, cache_ttl=3600)


@pytest.fixture
def sample_citation():
    """Create a sample citation."""
    return Citation(
        source="https://example.com/article",
        title="Example Article",
        author="John Doe",
        snippet="This is a sample snippet...",
    )


@pytest.fixture
def sample_result(sample_citation):
    """Create a sample research result."""
    return ResearchResult(
        query="test query",
        content="Test content",
        backend=ResearchBackend.BRAVE,
        citations=[sample_citation],
        query_time_ms=150,
    )


@pytest.fixture
def mock_brave_response():
    """Mock response from Brave Search API."""
    return {
        "web": {
            "total": 2,
            "results": [
                {
                    "url": "https://example.com/1",
                    "title": "Result 1",
                    "description": "Description 1",
                },
                {
                    "url": "https://example.com/2",
                    "title": "Result 2",
                    "description": "Description 2",
                },
            ]
        }
    }


@pytest.fixture
def mock_perplexity_response():
    """Mock response from Perplexity API."""
    return {
        "model": "sonar-pro",
        "choices": [{
            "message": {
                "content": "Perplexity response content",
                "citations": ["https://source1.com", "https://source2.com"],
            },
            "finish_reason": "stop",
        }],
        "usage": {"prompt_tokens": 100, "completion_tokens": 200},
    }


@pytest.fixture
def mock_firecrawl_response():
    """Mock response from Firecrawl API."""
    return {
        "data": [
            {
                "url": "https://example.com/1",
                "title": "Result 1",
                "description": "Description 1",
                "markdown": "# Content 1",
            },
            {
                "url": "https://example.com/2",
                "title": "Result 2",
                "description": "Description 2",
                "markdown": "# Content 2",
            },
        ],
        "total": 2,
    }


# =============================================================================
# Citation Tests
# =============================================================================

class TestCitation:
    """Tests for Citation class."""
    
    def test_citation_creation(self):
        """Test creating a citation."""
        citation = Citation(
            source="https://example.com",
            title="Test Title",
            author="Test Author",
        )
        
        assert citation.source == "https://example.com"
        assert citation.title == "Test Title"
        assert citation.author == "Test Author"
        assert citation.accessed_at is not None
    
    def test_citation_to_dict(self, sample_citation):
        """Test converting citation to dict."""
        data = sample_citation.to_dict()
        
        assert data["source"] == "https://example.com/article"
        assert data["title"] == "Example Article"
        assert data["author"] == "John Doe"
        assert "accessed_at" in data
    
    def test_citation_from_dict(self):
        """Test creating citation from dict."""
        data = {
            "source": "https://test.com",
            "title": "Test",
            "author": "Author",
            "date": "2024-01-01",
            "snippet": "Snippet",
            "accessed_at": datetime.now(timezone.utc).isoformat(),
        }
        
        citation = Citation.from_dict(data)
        
        assert citation.source == "https://test.com"
        assert citation.title == "Test"
        assert citation.date == "2024-01-01"


# =============================================================================
# ResearchResult Tests
# =============================================================================

class TestResearchResult:
    """Tests for ResearchResult class."""
    
    def test_result_creation(self, sample_result):
        """Test creating a research result."""
        assert sample_result.query == "test query"
        assert sample_result.content == "Test content"
        assert sample_result.backend == ResearchBackend.BRAVE
        assert len(sample_result.citations) == 1
        assert sample_result.query_time_ms == 150
    
    def test_result_to_dict(self, sample_result):
        """Test converting result to dict."""
        data = sample_result.to_dict()
        
        assert data["query"] == "test query"
        assert data["content"] == "Test content"
        assert data["backend"] == "brave"
        assert len(data["citations"]) == 1
        assert data["query_time_ms"] == 150
    
    def test_result_from_dict(self):
        """Test creating result from dict."""
        data = {
            "query": "query",
            "content": "content",
            "backend": "perplexity",
            "citations": [],
            "metadata": {},
            "created_at": datetime.now(timezone.utc).isoformat(),
            "query_time_ms": 100,
            "cached": True,
        }
        
        result = ResearchResult.from_dict(data)
        
        assert result.query == "query"
        assert result.backend == ResearchBackend.PERPLEXITY
        assert result.cached is True
    
    def test_format_with_citations(self, sample_result):
        """Test formatting result with citations."""
        formatted = sample_result.format_with_citations()
        
        assert "Test content" in formatted
        assert "Sources:" in formatted
        assert "[1] Example Article" in formatted


# =============================================================================
# ResearchQuery Tests
# =============================================================================

class TestResearchQuery:
    """Tests for ResearchQuery class."""
    
    def test_query_creation(self):
        """Test creating a research query."""
        query = ResearchQuery(
            query="test query",
            backend=ResearchBackend.BRAVE,
            max_results=5,
        )
        
        assert query.query == "test query"
        assert query.backend == ResearchBackend.BRAVE
        assert query.max_results == 5
    
    def test_cache_key_generation(self):
        """Test cache key generation."""
        query = ResearchQuery(
            query="test query",
            backend=ResearchBackend.BRAVE,
            context="context",
        )
        
        key1 = query.to_cache_key()
        key2 = query.to_cache_key()
        
        # Same query should generate same key
        assert key1 == key2
        assert len(key1) == 16
        
        # Different query should generate different key
        query2 = ResearchQuery(query="different query")
        assert query.to_cache_key() != query2.to_cache_key()


# =============================================================================
# CacheEntry Tests
# =============================================================================

class TestCacheEntry:
    """Tests for CacheEntry class."""
    
    def test_cache_entry_creation(self, sample_result):
        """Test creating a cache entry."""
        entry = CacheEntry(key="test_key", result=sample_result)
        
        assert entry.key == "test_key"
        assert entry.result == sample_result
        assert entry.access_count == 0
    
    def test_cache_entry_expiration(self, sample_result):
        """Test cache entry expiration."""
        entry = CacheEntry(
            key="test_key",
            result=sample_result,
            created_at=datetime.now(timezone.utc) - timedelta(hours=2),
        )
        
        # Should be expired with 1 hour TTL
        assert entry.is_expired(3600) is True
        
        # Should not be expired with 3 hour TTL
        assert entry.is_expired(10800) is False
    
    def test_cache_entry_to_dict(self, sample_result):
        """Test converting cache entry to dict."""
        entry = CacheEntry(key="key", result=sample_result, access_count=5)
        data = entry.to_dict()
        
        assert data["key"] == "key"
        assert data["access_count"] == 5
        assert "result" in data


# =============================================================================
# Backend Tests
# =============================================================================

class TestBraveBackend:
    """Tests for BraveBackend."""
    
    def test_backend_disabled_without_key(self):
        """Test that backend is disabled without API key."""
        with patch.dict(os.environ, {}, clear=True):
            backend = BraveBackend()
            assert backend.enabled is False
    
    def test_backend_enabled_with_key(self):
        """Test that backend is enabled with API key."""
        with patch.dict(os.environ, {"BRAVE_API_KEY": "test_key"}):
            backend = BraveBackend()
            assert backend.enabled is True
            assert backend.api_key == "test_key"
    
    @pytest.mark.asyncio
    async def test_search_success(self, mock_brave_response):
        """Test successful search."""
        with patch.dict(os.environ, {"BRAVE_API_KEY": "test_key"}):
            backend = BraveBackend()
            
            # Mock aiohttp response
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value=mock_brave_response)
            
            mock_session = AsyncMock()
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)
            mock_session.get = AsyncMock(return_value=mock_response)
            
            with patch("aiohttp.ClientSession", return_value=mock_session):
                query = ResearchQuery(query="test", max_results=2)
                result = await backend.search(query)
                
                assert result.query == "test"
                assert result.backend == ResearchBackend.BRAVE
                assert len(result.citations) == 2
                assert result.query_time_ms is not None
    
    @pytest.mark.asyncio
    async def test_search_api_error(self):
        """Test handling of API error."""
        with patch.dict(os.environ, {"BRAVE_API_KEY": "test_key"}):
            backend = BraveBackend()
            
            mock_response = AsyncMock()
            mock_response.status = 429
            mock_response.text = AsyncMock(return_value="Rate limited")
            
            mock_session = AsyncMock()
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)
            mock_session.get = AsyncMock(return_value=mock_response)
            
            with patch("aiohttp.ClientSession", return_value=mock_session):
                query = ResearchQuery(query="test")
                
                with pytest.raises(ResearchError) as exc_info:
                    await backend.search(query)
                
                assert "429" in str(exc_info.value)


class TestPerplexityBackend:
    """Tests for PerplexityBackend."""
    
    def test_backend_disabled_without_key(self):
        """Test that backend is disabled without API key."""
        with patch.dict(os.environ, {}, clear=True):
            backend = PerplexityBackend()
            assert backend.enabled is False
    
    def test_backend_enabled_with_key(self):
        """Test that backend is enabled with API key."""
        with patch.dict(os.environ, {"PERPLEXITY_API_KEY": "test_key"}):
            backend = PerplexityBackend()
            assert backend.enabled is True
            assert backend.model == "sonar-pro"
    
    def test_backend_custom_model(self):
        """Test backend with custom model."""
        with patch.dict(os.environ, {
            "PERPLEXITY_API_KEY": "test_key",
            "PERPLEXITY_MODEL": "sonar-reasoning",
        }):
            backend = PerplexityBackend()
            assert backend.model == "sonar-reasoning"
    
    @pytest.mark.asyncio
    async def test_search_success(self, mock_perplexity_response):
        """Test successful search."""
        with patch.dict(os.environ, {"PERPLEXITY_API_KEY": "test_key"}):
            backend = PerplexityBackend()
            
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value=mock_perplexity_response)
            
            mock_session = AsyncMock()
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)
            mock_session.post = AsyncMock(return_value=mock_response)
            
            with patch("aiohttp.ClientSession", return_value=mock_session):
                query = ResearchQuery(query="test")
                result = await backend.search(query)
                
                assert result.query == "test"
                assert result.backend == ResearchBackend.PERPLEXITY
                assert result.content == "Perplexity response content"
                assert len(result.citations) == 2


class TestFirecrawlBackend:
    """Tests for FirecrawlBackend."""
    
    def test_backend_disabled_without_key(self):
        """Test that backend is disabled without API key."""
        with patch.dict(os.environ, {}, clear=True):
            backend = FirecrawlBackend()
            assert backend.enabled is False
    
    def test_backend_enabled_with_key(self):
        """Test that backend is enabled with API key."""
        with patch.dict(os.environ, {"FIRECRAWL_API_KEY": "test_key"}):
            backend = FirecrawlBackend()
            assert backend.enabled is True
    
    @pytest.mark.asyncio
    async def test_search_success(self, mock_firecrawl_response):
        """Test successful search."""
        with patch.dict(os.environ, {"FIRECRAWL_API_KEY": "test_key"}):
            backend = FirecrawlBackend()
            
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value=mock_firecrawl_response)
            
            mock_session = AsyncMock()
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)
            mock_session.post = AsyncMock(return_value=mock_response)
            
            with patch("aiohttp.ClientSession", return_value=mock_session):
                query = ResearchQuery(query="test", max_results=2)
                result = await backend.search(query)
                
                assert result.query == "test"
                assert result.backend == ResearchBackend.FIRECRAWL
                assert len(result.citations) == 2


# =============================================================================
# Library Tests
# =============================================================================

class TestLibraryInitialization:
    """Tests for Library initialization."""
    
    def test_default_initialization(self):
        """Test library initialization with defaults."""
        library = Library()
        
        assert library.cache_ttl == 3600
        assert library.cache_dir is not None
    
    def test_custom_initialization(self, temp_cache_dir):
        """Test library initialization with custom settings."""
        library = Library(cache_dir=temp_cache_dir, cache_ttl=7200)
        
        assert library.cache_dir == temp_cache_dir
        assert library.cache_ttl == 7200
    
    def test_ensure_directories(self, temp_cache_dir):
        """Test that directories are created."""
        library = Library(cache_dir=temp_cache_dir)
        
        assert temp_cache_dir.exists()


class TestLibraryBackends:
    """Tests for Library backend management."""
    
    def test_get_available_backends_empty(self):
        """Test getting backends when none are available."""
        with patch.dict(os.environ, {}, clear=True):
            library = Library()
            available = library.get_available_backends()
            assert available == []
    
    def test_get_available_backends_brave(self):
        """Test getting backends with Brave available."""
        with patch.dict(os.environ, {"BRAVE_API_KEY": "test"}):
            library = Library()
            available = library.get_available_backends()
            assert ResearchBackend.BRAVE in available
    
    def test_select_backend_specific(self):
        """Test selecting a specific backend."""
        with patch.dict(os.environ, {"BRAVE_API_KEY": "test"}):
            library = Library()
            selected = library._select_backend(ResearchBackend.BRAVE)
            assert selected == ResearchBackend.BRAVE
    
    def test_select_backend_auto(self):
        """Test auto-selecting a backend."""
        with patch.dict(os.environ, {"BRAVE_API_KEY": "test"}):
            library = Library()
            selected = library._select_backend(ResearchBackend.AUTO)
            assert selected == ResearchBackend.BRAVE
    
    def test_select_backend_not_available(self):
        """Test error when no backends available."""
        with patch.dict(os.environ, {}, clear=True):
            library = Library()
            
            with pytest.raises(BackendNotAvailableError):
                library._select_backend(ResearchBackend.AUTO)


class TestLibraryCache:
    """Tests for Library caching."""
    
    def test_cache_result(self, library, sample_result):
        """Test caching a result."""
        library.cache_result("test_key", sample_result)
        
        assert "test_key" in library._memory_cache
        assert library._memory_cache["test_key"].result == sample_result
    
    def test_get_cached_hit(self, library, sample_result):
        """Test getting a cached result (cache hit)."""
        library.cache_result("test_key", sample_result)
        
        entry = library.get_cached("test_key")
        
        assert entry is not None
        assert entry.result == sample_result
        assert entry.access_count == 1
        assert entry.last_accessed is not None
    
    def test_get_cached_miss(self, library):
        """Test getting a cached result (cache miss)."""
        entry = library.get_cached("nonexistent_key")
        assert entry is None
    
    def test_get_cached_expired(self, library, sample_result):
        """Test getting an expired cached result."""
        # Create expired entry
        expired_entry = CacheEntry(
            key="expired_key",
            result=sample_result,
            created_at=datetime.now(timezone.utc) - timedelta(hours=2),
        )
        library._memory_cache["expired_key"] = expired_entry
        
        # Should return None for expired entry with 1 hour TTL
        entry = library.get_cached("expired_key")
        assert entry is None
        assert "expired_key" not in library._memory_cache
    
    def test_clear_cache(self, library, sample_result):
        """Test clearing cache."""
        library.cache_result("key1", sample_result)
        library.cache_result("key2", sample_result)
        
        count = library.clear_cache()
        
        assert count == 2
        assert len(library._memory_cache) == 0
    
    def test_get_cache_stats_empty(self, library):
        """Test getting cache stats when empty."""
        stats = library.get_cache_stats()
        
        assert stats["total_entries"] == 0
        assert stats["valid_entries"] == 0
        assert stats["expired_entries"] == 0
    
    def test_get_cache_stats_with_entries(self, library, sample_result):
        """Test getting cache stats with entries."""
        library.cache_result("key1", sample_result)
        library.cache_result("key2", sample_result)
        
        # Access one entry
        library.get_cached("key1")
        library.get_cached("key1")
        
        stats = library.get_cache_stats()
        
        assert stats["total_entries"] == 2
        assert stats["valid_entries"] == 2
        assert stats["expired_entries"] == 0
        assert stats["total_accesses"] == 2


class TestLibraryResearch:
    """Tests for Library research functionality."""
    
    @pytest.mark.asyncio
    async def test_research_with_cache_hit(self, library, sample_result):
        """Test research with cache hit."""
        # Pre-populate cache
        query = ResearchQuery(query="test query")
        cache_key = query.to_cache_key()
        library.cache_result(cache_key, sample_result)
        
        result = await library.research("test query", use_cache=True)
        
        assert result.cached is True
        assert result.content == sample_result.content
    
    @pytest.mark.asyncio
    async def test_research_without_cache(self, library, mock_brave_response):
        """Test research without using cache."""
        with patch.dict(os.environ, {"BRAVE_API_KEY": "test"}):
            # Mock the backend search
            mock_backend = AsyncMock()
            mock_backend.search = AsyncMock(return_value=ResearchResult(
                query="test",
                content="Result",
                backend=ResearchBackend.BRAVE,
            ))
            
            library._backends[ResearchBackend.BRAVE] = mock_backend
            
            result = await library.research("test", use_cache=False)
            
            assert result.cached is False
            mock_backend.search.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_research_no_backends_available(self, library):
        """Test research when no backends are available."""
        with patch.dict(os.environ, {}, clear=True):
            library = Library()
            
            with pytest.raises(BackendNotAvailableError):
                await library.research("test query")


class TestLibraryFormatting:
    """Tests for Library formatting methods."""
    
    def test_format_citations_numbered(self, library, sample_result):
        """Test formatting citations in numbered style."""
        formatted = library.format_citations(sample_result, style="numbered")
        
        assert "[1] Example Article" in formatted
        assert "https://example.com/article" in formatted
    
    def test_format_citations_apa(self, library, sample_result):
        """Test formatting citations in APA style."""
        formatted = library.format_citations(sample_result, style="apa")
        
        assert "John Doe" in formatted
        assert "Example Article" in formatted
    
    def test_format_citations_mla(self, library, sample_result):
        """Test formatting citations in MLA style."""
        formatted = library.format_citations(sample_result, style="mla")
        
        assert "Example Article" in formatted
    
    def test_format_citations_empty(self, library):
        """Test formatting citations when empty."""
        result = ResearchResult(
            query="test",
            content="content",
            backend=ResearchBackend.BRAVE,
            citations=[],
        )
        
        formatted = library.format_citations(result)
        assert "No citations available" in formatted


# =============================================================================
# Integration Tests
# =============================================================================

class TestLibraryIntegration:
    """Integration tests for Library."""
    
    def test_full_workflow_with_caching(self, temp_cache_dir):
        """Test full research workflow with caching."""
        library = Library(cache_dir=temp_cache_dir, cache_ttl=3600)
        
        # Create a result
        result = ResearchResult(
            query="integration test",
            content="Integration test content",
            backend=ResearchBackend.BRAVE,
            citations=[
                Citation(source="https://test.com", title="Test"),
            ],
        )
        
        # Cache it
        library.cache_result("integration_key", result)
        
        # Retrieve it
        cached = library.get_cached("integration_key")
        assert cached is not None
        assert cached.result.content == "Integration test content"
        
        # Check stats
        stats = library.get_cache_stats()
        assert stats["total_entries"] == 1
        
        # Clear cache
        count = library.clear_cache()
        assert count == 1
        
        # Verify cleared
        assert library.get_cached("integration_key") is None
    
    def test_persistence_across_instances(self, temp_cache_dir):
        """Test that cache persists across Library instances."""
        # Create first library and cache something
        library1 = Library(cache_dir=temp_cache_dir, cache_ttl=3600)
        result = ResearchResult(
            query="persistent test",
            content="Persistent content",
            backend=ResearchBackend.BRAVE,
            citations=[],
        )
        library1.cache_result("persistent_key", result)
        
        # Create second library and verify cache is loaded
        library2 = Library(cache_dir=temp_cache_dir, cache_ttl=3600)
        cached = library2.get_cached("persistent_key")
        
        assert cached is not None
        assert cached.result.content == "Persistent content"
