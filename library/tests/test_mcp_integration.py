"""
Tests for Library MCP (Model Context Protocol) integration.

These tests verify that the Library correctly integrates with MCP tools
like Perplexity and Firecrawl.
"""

import os
import sys
import json
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from datetime import datetime, timezone

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from library.research import (
    Library,
    ResearchBackend,
    ResearchQuery,
    ResearchResult,
    Citation,
    PerplexityBackend,
    FirecrawlBackend,
    BackendNotAvailableError,
)


# =============================================================================
# MCP Tool Detection Tests
# =============================================================================

class TestMCPToolDetection:
    """Tests for MCP tool availability detection."""
    
    def test_perplexity_detected_with_api_key(self):
        """Test that Perplexity is detected when API key is present."""
        with patch.dict(os.environ, {"PERPLEXITY_API_KEY": "test_key_123"}):
            backend = PerplexityBackend()
            assert backend.enabled is True
            assert backend.api_key == "test_key_123"
    
    def test_perplexity_not_detected_without_api_key(self):
        """Test that Perplexity is not detected without API key."""
        with patch.dict(os.environ, {}, clear=True):
            backend = PerplexityBackend()
            assert backend.enabled is False
    
    def test_firecrawl_detected_with_api_key(self):
        """Test that Firecrawl is detected when API key is present."""
        with patch.dict(os.environ, {"FIRECRAWL_API_KEY": "fc_test_key"}):
            backend = FirecrawlBackend()
            assert backend.enabled is True
            assert backend.api_key == "fc_test_key"
    
    def test_firecrawl_not_detected_without_api_key(self):
        """Test that Firecrawl is not detected without API key."""
        with patch.dict(os.environ, {}, clear=True):
            backend = FirecrawlBackend()
            assert backend.enabled is False
    
    def test_library_detects_all_mcp_tools(self, tmp_path):
        """Test that Library correctly detects all available MCP tools."""
        env_vars = {
            "PERPLEXITY_API_KEY": "perp_key",
            "FIRECRAWL_API_KEY": "fc_key",
        }
        
        with patch.dict(os.environ, env_vars):
            library = Library(cache_dir=tmp_path)
            available = library.get_available_backends()
            
            assert ResearchBackend.PERPLEXITY in available
            assert ResearchBackend.FIRECRAWL in available


# =============================================================================
# Perplexity MCP Integration Tests
# =============================================================================

class TestPerplexityMCPIntegration:
    """Tests for Perplexity MCP integration."""
    
    @pytest.mark.asyncio
    async def test_perplexity_search_with_context(self):
        """Test Perplexity search with system context."""
        mock_response = {
            "model": "sonar-pro",
            "choices": [{
                "message": {
                    "content": "Detailed research response about Python async",
                    "citations": [
                        "https://docs.python.org/3/library/asyncio.html",
                        "https://realpython.com/async-python/",
                    ],
                },
                "finish_reason": "stop",
            }],
            "usage": {"prompt_tokens": 50, "completion_tokens": 500},
        }
        
        with patch.dict(os.environ, {"PERPLEXITY_API_KEY": "test_key"}):
            backend = PerplexityBackend()
            
            mock_resp = AsyncMock()
            mock_resp.status = 200
            mock_resp.json = AsyncMock(return_value=mock_response)
            
            mock_session = AsyncMock()
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)
            mock_session.post = AsyncMock(return_value=mock_resp)
            
            with patch("aiohttp.ClientSession", return_value=mock_session):
                query = ResearchQuery(
                    query="Explain Python asyncio",
                    context="You are a Python expert",
                    backend=ResearchBackend.PERPLEXITY,
                )
                
                result = await backend.search(query)
                
                assert "Python async" in result.content
                assert len(result.citations) == 2
                assert result.citations[0].source == "https://docs.python.org/3/library/asyncio.html"
                assert result.metadata["model"] == "sonar-pro"
                assert "usage" in result.metadata
    
    @pytest.mark.asyncio
    async def test_perplexity_search_without_context(self):
        """Test Perplexity search without system context."""
        mock_response = {
            "model": "sonar-pro",
            "choices": [{
                "message": {
                    "content": "Simple response",
                    "citations": [],
                },
                "finish_reason": "stop",
            }],
            "usage": {},
        }
        
        with patch.dict(os.environ, {"PERPLEXITY_API_KEY": "test_key"}):
            backend = PerplexityBackend()
            
            mock_resp = AsyncMock()
            mock_resp.status = 200
            mock_resp.json = AsyncMock(return_value=mock_response)
            
            mock_session = AsyncMock()
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)
            mock_session.post = AsyncMock(return_value=mock_resp)
            
            with patch("aiohttp.ClientSession", return_value=mock_session):
                query = ResearchQuery(query="Simple question")
                result = await backend.search(query)
                
                assert result.content == "Simple response"
                assert len(result.citations) == 0


# =============================================================================
# Firecrawl MCP Integration Tests
# =============================================================================

class TestFirecrawlMCPIntegration:
    """Tests for Firecrawl MCP integration."""
    
    @pytest.mark.asyncio
    async def test_firecrawl_search_with_markdown(self):
        """Test Firecrawl search returning markdown content."""
        mock_response = {
            "data": [
                {
                    "url": "https://example.com/page1",
                    "title": "Page 1",
                    "description": "Description 1",
                    "markdown": "# Heading 1\n\nContent here...",
                },
                {
                    "url": "https://example.com/page2",
                    "title": "Page 2",
                    "description": "Description 2",
                    "markdown": "# Heading 2\n\nMore content...",
                },
            ],
            "total": 2,
        }
        
        with patch.dict(os.environ, {"FIRECRAWL_API_KEY": "test_key"}):
            backend = FirecrawlBackend()
            
            mock_resp = AsyncMock()
            mock_resp.status = 200
            mock_resp.json = AsyncMock(return_value=mock_response)
            
            mock_session = AsyncMock()
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)
            mock_session.post = AsyncMock(return_value=mock_resp)
            
            with patch("aiohttp.ClientSession", return_value=mock_session):
                query = ResearchQuery(query="web scraping", max_results=2)
                result = await backend.search(query)
                
                assert "Page 1" in result.content
                assert "Page 2" in result.content
                assert "# Heading 1" in result.content
                assert len(result.citations) == 2
                assert result.metadata["total"] == 2
    
    @pytest.mark.asyncio
    async def test_firecrawl_search_without_markdown(self):
        """Test Firecrawl search when markdown is not available."""
        mock_response = {
            "data": [
                {
                    "url": "https://example.com",
                    "title": "Example",
                    "description": "Just a description",
                    # No markdown field
                },
            ],
            "total": 1,
        }
        
        with patch.dict(os.environ, {"FIRECRAWL_API_KEY": "test_key"}):
            backend = FirecrawlBackend()
            
            mock_resp = AsyncMock()
            mock_resp.status = 200
            mock_resp.json = AsyncMock(return_value=mock_response)
            
            mock_session = AsyncMock()
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)
            mock_session.post = AsyncMock(return_value=mock_resp)
            
            with patch("aiohttp.ClientSession", return_value=mock_session):
                query = ResearchQuery(query="test")
                result = await backend.search(query)
                
                assert "Just a description" in result.content


# =============================================================================
# Backend Selection Tests
# =============================================================================

class TestBackendSelection:
    """Tests for automatic backend selection."""
    
    def test_auto_selects_perplexity_first(self, tmp_path):
        """Test that AUTO selects Perplexity when available."""
        env_vars = {
            "PERPLEXITY_API_KEY": "perp_key",
            "BRAVE_API_KEY": "brave_key",
        }
        
        with patch.dict(os.environ, env_vars):
            library = Library(cache_dir=tmp_path)
            selected = library._select_backend(ResearchBackend.AUTO)
            
            # Perplexity has highest priority
            assert selected == ResearchBackend.PERPLEXITY
    
    def test_auto_selects_brave_when_perplexity_unavailable(self, tmp_path):
        """Test that AUTO selects Brave when Perplexity unavailable."""
        env_vars = {
            "BRAVE_API_KEY": "brave_key",
        }
        
        with patch.dict(os.environ, env_vars):
            library = Library(cache_dir=tmp_path)
            selected = library._select_backend(ResearchBackend.AUTO)
            
            assert selected == ResearchBackend.BRAVE
    
    def test_auto_selects_firecrawl_as_fallback(self, tmp_path):
        """Test that AUTO selects Firecrawl as last resort."""
        env_vars = {
            "FIRECRAWL_API_KEY": "fc_key",
        }
        
        with patch.dict(os.environ, env_vars):
            library = Library(cache_dir=tmp_path)
            selected = library._select_backend(ResearchBackend.AUTO)
            
            assert selected == ResearchBackend.FIRECRAWL
    
    def test_specific_backend_selected_when_requested(self, tmp_path):
        """Test that specific backend is used when requested."""
        env_vars = {
            "BRAVE_API_KEY": "brave_key",
            "PERPLEXITY_API_KEY": "perp_key",
        }
        
        with patch.dict(os.environ, env_vars):
            library = Library(cache_dir=tmp_path)
            
            # Explicitly request Brave
            selected = library._select_backend(ResearchBackend.BRAVE)
            assert selected == ResearchBackend.BRAVE


# =============================================================================
# Error Handling Tests
# =============================================================================

class TestMCPErrorHandling:
    """Tests for MCP error handling."""
    
    @pytest.mark.asyncio
    async def test_perplexity_api_error(self):
        """Test handling of Perplexity API errors."""
        with patch.dict(os.environ, {"PERPLEXITY_API_KEY": "test_key"}):
            backend = PerplexityBackend()
            
            mock_resp = AsyncMock()
            mock_resp.status = 401
            mock_resp.text = AsyncMock(return_value="Unauthorized")
            
            mock_session = AsyncMock()
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)
            mock_session.post = AsyncMock(return_value=mock_resp)
            
            with patch("aiohttp.ClientSession", return_value=mock_session):
                query = ResearchQuery(query="test")
                
                with pytest.raises(Exception) as exc_info:
                    await backend.search(query)
                
                assert "401" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_firecrawl_rate_limit_error(self):
        """Test handling of Firecrawl rate limit errors."""
        with patch.dict(os.environ, {"FIRECRAWL_API_KEY": "test_key"}):
            backend = FirecrawlBackend()
            
            mock_resp = AsyncMock()
            mock_resp.status = 429
            mock_resp.text = AsyncMock(return_value="Rate limit exceeded")
            
            mock_session = AsyncMock()
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)
            mock_session.post = AsyncMock(return_value=mock_resp)
            
            with patch("aiohttp.ClientSession", return_value=mock_session):
                query = ResearchQuery(query="test")
                
                with pytest.raises(Exception) as exc_info:
                    await backend.search(query)
                
                assert "429" in str(exc_info.value)


# =============================================================================
# Library Integration with MCP Tests
# =============================================================================

class TestLibraryMCPIntegration:
    """Integration tests for Library with MCP tools."""
    
    @pytest.mark.asyncio
    async def test_library_uses_perplexity_when_specified(self, tmp_path):
        """Test that Library uses Perplexity when explicitly specified."""
        mock_result = ResearchResult(
            query="test",
            content="Perplexity result",
            backend=ResearchBackend.PERPLEXITY,
            citations=[Citation(source="https://test.com", title="Test")],
        )
        
        with patch.dict(os.environ, {"PERPLEXITY_API_KEY": "test_key"}):
            library = Library(cache_dir=tmp_path)
            
            # Mock the backend
            mock_backend = AsyncMock()
            mock_backend.search = AsyncMock(return_value=mock_result)
            library._backends[ResearchBackend.PERPLEXITY] = mock_backend
            
            result = await library.research(
                query="test",
                backend=ResearchBackend.PERPLEXITY,
            )
            
            assert result.backend == ResearchBackend.PERPLEXITY
            assert result.content == "Perplexity result"
    
    @pytest.mark.asyncio
    async def test_library_uses_firecrawl_when_specified(self, tmp_path):
        """Test that Library uses Firecrawl when explicitly specified."""
        mock_result = ResearchResult(
            query="test",
            content="Firecrawl result",
            backend=ResearchBackend.FIRECRAWL,
            citations=[Citation(source="https://test.com", title="Test")],
        )
        
        with patch.dict(os.environ, {"FIRECRAWL_API_KEY": "test_key"}):
            library = Library(cache_dir=tmp_path)
            
            # Mock the backend
            mock_backend = AsyncMock()
            mock_backend.search = AsyncMock(return_value=mock_result)
            library._backends[ResearchBackend.FIRECRAWL] = mock_backend
            
            result = await library.research(
                query="test",
                backend=ResearchBackend.FIRECRAWL,
            )
            
            assert result.backend == ResearchBackend.FIRECRAWL
            assert result.content == "Firecrawl result"
    
    def test_sync_wrapper_calls_async(self, tmp_path):
        """Test that sync wrapper correctly calls async method."""
        mock_result = ResearchResult(
            query="test",
            content="Async result",
            backend=ResearchBackend.BRAVE,
            citations=[],
        )
        
        with patch.dict(os.environ, {"BRAVE_API_KEY": "test_key"}):
            library = Library(cache_dir=tmp_path)
            
            # Mock the backend
            mock_backend = AsyncMock()
            mock_backend.search = AsyncMock(return_value=mock_result)
            library._backends[ResearchBackend.BRAVE] = mock_backend
            
            # Use sync wrapper
            result = library.search(query="test")
            
            assert result.content == "Async result"
