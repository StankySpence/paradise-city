"""
Unit tests for Kiro Embassy Adapter.

Tests the KiroAdapter class that provides an interface to the
Kiro AI development assistant.
"""

import json
from unittest.mock import MagicMock, patch, PropertyMock

import pytest

from port.embassies.kiro.adapter import (
    KiroAdapter,
    TaskType,
    Complexity,
    ModelConfig,
    MODEL_CATALOG,
    TASK_KEYWORDS,
)


# =============================================================================
# KiroAdapter Initialization Tests
# =============================================================================


class TestKiroAdapterInit:
    """Tests for KiroAdapter initialization."""

    def test_adapter_creation_default_host(self):
        """KiroAdapter should use default host when not specified."""
        adapter = KiroAdapter()
        
        assert adapter.host == "http://localhost:9000"

    def test_adapter_creation_custom_host(self):
        """KiroAdapter should accept custom host."""
        adapter = KiroAdapter(host="http://custom:8888")
        
        assert adapter.host == "http://custom:8888"

    def test_adapter_strips_trailing_slash(self):
        """KiroAdapter should strip trailing slash from host."""
        adapter = KiroAdapter(host="http://localhost:9000/")
        
        assert adapter.host == "http://localhost:9000"

    @patch.dict("os.environ", {"KIRO_HOST": "http://env-host:6666"})
    def test_adapter_uses_env_variable(self):
        """KiroAdapter should use KIRO_HOST env variable."""
        adapter = KiroAdapter()
        
        assert adapter.host == "http://env-host:6666"

    @patch.dict("os.environ", {"KIRO_API_KEY": "test-api-key"})
    def test_adapter_uses_api_key_env(self):
        """KiroAdapter should use KIRO_API_KEY env variable."""
        adapter = KiroAdapter()
        
        assert adapter.api_key == "test-api-key"

    def test_adapter_has_client(self):
        """KiroAdapter should have httpx client."""
        adapter = KiroAdapter()
        
        assert adapter.client is not None

    def test_adapter_has_longer_timeout(self):
        """KiroAdapter should have longer timeout for complex reasoning."""
        adapter = KiroAdapter()
        
        # Kiro uses 180s timeout vs Ollama's 120s
        assert adapter.client.timeout.read == 180.0

    def test_adapter_has_cache_attributes(self):
        """KiroAdapter should have model cache attributes."""
        adapter = KiroAdapter()
        
        assert adapter._models_cache is None
        assert adapter._cache_time == 0
        assert adapter._cache_ttl == 60.0


# =============================================================================
# Model Catalog Tests
# =============================================================================


class TestModelCatalog:
    """Tests for the model catalog configuration."""

    def test_model_catalog_has_expected_models(self):
        """MODEL_CATALOG should contain expected models."""
        expected_models = ["kiro-standard", "kiro-advanced", "kiro-quick"]
        
        for model in expected_models:
            assert model in MODEL_CATALOG

    def test_model_config_structure(self):
        """Each model config should have required fields."""
        for model_name, config in MODEL_CATALOG.items():
            assert isinstance(config, ModelConfig)
            assert config.name == model_name
            assert isinstance(config.task_types, list)
            assert isinstance(config.complexity_range, tuple)
            assert len(config.complexity_range) == 2
            assert isinstance(config.context_length, int)
            assert isinstance(config.description, str)
            assert isinstance(config.cost_per_1k_tokens, float)

    def test_kiro_standard_config(self):
        """kiro-standard should be configured for general tasks."""
        config = MODEL_CATALOG["kiro-standard"]
        
        assert TaskType.REASONING in config.task_types
        assert TaskType.CODE in config.task_types
        assert TaskType.GENERAL in config.task_types
        assert config.context_length == 32768
        assert config.cost_per_1k_tokens == 0.001

    def test_kiro_advanced_config(self):
        """kiro-advanced should be configured for complex reasoning."""
        config = MODEL_CATALOG["kiro-advanced"]
        
        assert TaskType.REASONING in config.task_types
        assert TaskType.PLANNING in config.task_types
        assert config.context_length == 65536
        assert config.cost_per_1k_tokens == 0.003

    def test_kiro_quick_config(self):
        """kiro-quick should be configured for quick tasks."""
        config = MODEL_CATALOG["kiro-quick"]
        
        assert TaskType.QUICK in config.task_types
        assert config.context_length == 8192
        assert config.cost_per_1k_tokens == 0.0005


# =============================================================================
# Task Keywords Tests
# =============================================================================


class TestTaskKeywords:
    """Tests for task type detection keywords."""

    def test_task_keywords_has_expected_types(self):
        """TASK_KEYWORDS should have expected task types."""
        expected_types = [TaskType.REASONING, TaskType.QUICK, TaskType.CODE, TaskType.PLANNING]
        
        for task_type in expected_types:
            assert task_type in TASK_KEYWORDS

    def test_reasoning_keywords(self):
        """REASONING task type should have appropriate keywords."""
        keywords = TASK_KEYWORDS[TaskType.REASONING]
        
        assert "why" in keywords
        assert "analyze" in keywords
        assert "explain" in keywords

    def test_code_keywords(self):
        """CODE task type should have appropriate keywords."""
        keywords = TASK_KEYWORDS[TaskType.CODE]
        
        assert "code" in keywords
        assert "implement" in keywords
        assert "python" in keywords

    def test_planning_keywords(self):
        """PLANNING task type should have appropriate keywords."""
        keywords = TASK_KEYWORDS[TaskType.PLANNING]
        
        assert "architect" in keywords
        assert "design" in keywords
        assert "plan" in keywords


# =============================================================================
# Model Selection Tests
# =============================================================================


class TestModelSelection:
    """Tests for model selection logic."""

    def test_select_model_returns_string(self):
        """select_model should return a model name string."""
        adapter = KiroAdapter()
        
        result = adapter.select_model("What is 2+2?")
        
        assert isinstance(result, str)

    def test_select_model_code_task(self):
        """select_model should select standard model for code tasks."""
        adapter = KiroAdapter()
        adapter._models_cache = ["kiro-standard", "kiro-advanced", "kiro-quick"]
        adapter._cache_time = float("inf")
        
        result = adapter.select_model("implement a function to sort arrays")
        
        assert result == "kiro-standard"

    def test_select_model_quick_task(self):
        """select_model should select quick model for quick tasks."""
        adapter = KiroAdapter()
        adapter._models_cache = ["kiro-standard", "kiro-advanced", "kiro-quick"]
        adapter._cache_time = float("inf")
        
        result = adapter.select_model("what is the capital of France?")
        
        assert result == "kiro-quick"

    def test_select_model_planning_task(self):
        """select_model should select advanced model for planning tasks."""
        adapter = KiroAdapter()
        adapter._models_cache = ["kiro-standard", "kiro-advanced", "kiro-quick"]
        adapter._cache_time = float("inf")
        
        result = adapter.select_model("architect a microservices system")
        
        assert result == "kiro-advanced"

    def test_select_model_with_explicit_complexity(self):
        """select_model should respect explicit complexity."""
        adapter = KiroAdapter()
        adapter._models_cache = ["kiro-standard", "kiro-advanced", "kiro-quick"]
        adapter._cache_time = float("inf")
        
        result = adapter.select_model("general task", complexity="high")
        
        assert result in MODEL_CATALOG

    def test_select_model_fallback_when_no_models(self):
        """select_model should return default when no models available."""
        adapter = KiroAdapter()
        adapter._models_cache = []
        adapter._cache_time = float("inf")
        
        result = adapter.select_model("any task")
        
        assert result == "kiro-standard"


# =============================================================================
# Complexity Range Tests
# =============================================================================


class TestComplexityRange:
    """Tests for complexity range checking."""

    def test_complexity_in_range_low(self):
        """_complexity_in_range should correctly check LOW complexity."""
        adapter = KiroAdapter()
        
        assert adapter._complexity_in_range(
            Complexity.LOW, Complexity.LOW, Complexity.HIGH
        )

    def test_complexity_in_range_medium(self):
        """_complexity_in_range should correctly check MEDIUM complexity."""
        adapter = KiroAdapter()
        
        assert adapter._complexity_in_range(
            Complexity.MEDIUM, Complexity.LOW, Complexity.HIGH
        )

    def test_complexity_in_range_high(self):
        """_complexity_in_range should correctly check HIGH complexity."""
        adapter = KiroAdapter()
        
        assert adapter._complexity_in_range(
            Complexity.HIGH, Complexity.LOW, Complexity.HIGH
        )

    def test_complexity_out_of_range(self):
        """_complexity_in_range should return False when out of range."""
        adapter = KiroAdapter()
        
        assert not adapter._complexity_in_range(
            Complexity.HIGH, Complexity.LOW, Complexity.MEDIUM
        )

    def test_complexity_advanced_model_range(self):
        """kiro-advanced should only accept MEDIUM to HIGH complexity."""
        adapter = KiroAdapter()
        config = MODEL_CATALOG["kiro-advanced"]
        min_c, max_c = config.complexity_range
        
        assert not adapter._complexity_in_range(Complexity.LOW, min_c, max_c)
        assert adapter._complexity_in_range(Complexity.MEDIUM, min_c, max_c)
        assert adapter._complexity_in_range(Complexity.HIGH, min_c, max_c)


# =============================================================================
# Cost Estimation Tests
# =============================================================================


class TestCostEstimation:
    """Tests for cost estimation."""

    def test_estimate_cost_returns_float(self):
        """estimate_cost should return a float."""
        adapter = KiroAdapter()
        
        result = adapter.estimate_cost({"prompt": "test prompt"})
        
        assert isinstance(result, float)

    def test_estimate_cost_standard_model(self):
        """estimate_cost should calculate cost for standard model."""
        adapter = KiroAdapter()
        
        result = adapter.estimate_cost({
            "prompt": "a" * 4000,  # ~1000 tokens
            "model": "kiro-standard"
        })
        
        # 1000 tokens + 500 buffer = 1500 tokens
        # 1.5 * 0.001 = 0.0015
        assert result > 0
        assert result < 0.01

    def test_estimate_cost_advanced_model_higher(self):
        """estimate_cost should be higher for advanced model."""
        adapter = KiroAdapter()
        prompt = "a" * 4000
        
        standard_cost = adapter.estimate_cost({
            "prompt": prompt,
            "model": "kiro-standard"
        })
        advanced_cost = adapter.estimate_cost({
            "prompt": prompt,
            "model": "kiro-advanced"
        })
        
        assert advanced_cost > standard_cost

    def test_estimate_cost_quick_model_lower(self):
        """estimate_cost should be lower for quick model."""
        adapter = KiroAdapter()
        prompt = "a" * 4000
        
        standard_cost = adapter.estimate_cost({
            "prompt": prompt,
            "model": "kiro-standard"
        })
        quick_cost = adapter.estimate_cost({
            "prompt": prompt,
            "model": "kiro-quick"
        })
        
        assert quick_cost < standard_cost

    def test_estimate_cost_unknown_model_uses_default(self):
        """estimate_cost should use default config for unknown model."""
        adapter = KiroAdapter()
        
        result = adapter.estimate_cost({
            "prompt": "test prompt",
            "model": "unknown-model"
        })
        
        # Should use kiro-standard pricing
        assert result > 0


# =============================================================================
# Health Check Tests
# =============================================================================


class TestHealthCheck:
    """Tests for health check functionality."""

    def test_health_check_returns_bool(self):
        """health_check should return a boolean."""
        adapter = KiroAdapter()
        
        result = adapter.health_check()
        
        assert isinstance(result, bool)

    @patch.object(KiroAdapter, "health")
    def test_health_check_uses_health_method(self, mock_health):
        """health_check should use health() method."""
        mock_health.return_value = {"available": True}
        adapter = KiroAdapter()
        
        result = adapter.health_check()
        
        assert result is True
        mock_health.assert_called_once()

    def test_health_returns_dict(self):
        """health should return a dictionary."""
        adapter = KiroAdapter()
        
        result = adapter.health()
        
        assert isinstance(result, dict)

    def test_health_has_required_keys(self):
        """health should return dict with required keys."""
        adapter = KiroAdapter()
        
        result = adapter.health()
        
        assert "available" in result
        assert "models" in result
        assert "host" in result
        assert "authenticated" in result

    def test_health_unavailable_when_server_down(self):
        """health should return available=False when server is down."""
        adapter = KiroAdapter()
        
        result = adapter.health()
        
        assert result["available"] is False
        assert "error" in result

    def test_health_shows_authentication_status(self):
        """health should show authentication status."""
        adapter = KiroAdapter()
        adapter.api_key = None
        
        result = adapter.health()
        
        assert result["authenticated"] is False


# =============================================================================
# Get Models Tests
# =============================================================================


class TestGetModels:
    """Tests for get_models functionality."""

    def test_get_models_returns_list(self):
        """get_models should return a list."""
        adapter = KiroAdapter()
        
        result = adapter.get_models()
        
        assert isinstance(result, list)

    def test_get_models_uses_cache(self):
        """get_models should use cached results."""
        adapter = KiroAdapter()
        adapter._models_cache = ["cached-model"]
        adapter._cache_time = float("inf")  # Never expires
        
        result = adapter.get_models()
        
        assert result == ["cached-model"]

    def test_get_models_empty_when_unavailable(self):
        """get_models should return empty list when server unavailable."""
        adapter = KiroAdapter()
        
        result = adapter.get_models()
        
        assert result == []


# =============================================================================
# Headers Tests
# =============================================================================


class TestHeaders:
    """Tests for request headers."""

    def test_get_headers_includes_content_type(self):
        """_get_headers should include Content-Type."""
        adapter = KiroAdapter()
        
        headers = adapter._get_headers()
        
        assert headers["Content-Type"] == "application/json"

    def test_get_headers_includes_auth_when_api_key_set(self):
        """_get_headers should include Authorization when API key is set."""
        adapter = KiroAdapter()
        adapter.api_key = "test-key"
        
        headers = adapter._get_headers()
        
        assert headers["Authorization"] == "Bearer test-key"

    def test_get_headers_no_auth_when_no_api_key(self):
        """_get_headers should not include Authorization when no API key."""
        adapter = KiroAdapter()
        adapter.api_key = None
        
        headers = adapter._get_headers()
        
        assert "Authorization" not in headers


# =============================================================================
# Execute Tests
# =============================================================================


class TestExecute:
    """Tests for execute functionality."""

    @patch.object(KiroAdapter, "query")
    @patch.object(KiroAdapter, "select_model")
    def test_execute_returns_dict(self, mock_select, mock_query):
        """execute should return a result dictionary."""
        mock_select.return_value = "kiro-standard"
        mock_query.return_value = "test response"
        adapter = KiroAdapter()
        
        result = adapter.execute({"prompt": "test"})
        
        assert isinstance(result, dict)
        assert "response" in result
        assert "model" in result
        assert "tokens_used" in result
        assert "cost" in result
        assert "duration_ms" in result

    @patch.object(KiroAdapter, "query")
    @patch.object(KiroAdapter, "select_model")
    def test_execute_uses_provided_model(self, mock_select, mock_query):
        """execute should use provided model instead of auto-selecting."""
        mock_query.return_value = "response"
        adapter = KiroAdapter()
        
        result = adapter.execute({
            "prompt": "test",
            "model": "kiro-advanced"
        })
        
        mock_select.assert_not_called()
        assert result["model"] == "kiro-advanced"

    @patch.object(KiroAdapter, "query")
    @patch.object(KiroAdapter, "select_model")
    def test_execute_estimates_tokens(self, mock_select, mock_query):
        """execute should estimate tokens used."""
        mock_select.return_value = "kiro-standard"
        mock_query.return_value = "short response"
        adapter = KiroAdapter()
        
        result = adapter.execute({"prompt": "test prompt"})
        
        assert result["tokens_used"] > 0

    @patch.object(KiroAdapter, "query")
    @patch.object(KiroAdapter, "select_model")
    def test_execute_passes_context(self, mock_select, mock_query):
        """execute should pass context to query."""
        mock_select.return_value = "kiro-standard"
        mock_query.return_value = "response"
        adapter = KiroAdapter()
        
        adapter.execute({
            "prompt": "test",
            "context": {"file": "test.py"}
        })
        
        mock_query.assert_called_once()
        call_kwargs = mock_query.call_args[1]
        assert call_kwargs["context"] == {"file": "test.py"}


# =============================================================================
# Query Tests
# =============================================================================


class TestQuery:
    """Tests for query functionality."""

    @patch.object(KiroAdapter, "get_models")
    def test_query_raises_when_no_models(self, mock_get_models):
        """query should raise RuntimeError when no models available."""
        mock_get_models.return_value = []
        adapter = KiroAdapter()
        
        with pytest.raises(RuntimeError, match="No suitable model available"):
            adapter.query("test prompt", model="nonexistent")

    @patch.object(KiroAdapter, "get_models")
    @patch("httpx.Client.post")
    def test_query_uses_fallback_model(self, mock_post, mock_get_models):
        """query should use fallback when requested model unavailable."""
        mock_get_models.return_value = ["kiro-quick"]
        mock_response = MagicMock()
        mock_response.json.return_value = {"response": "test"}
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response
        
        adapter = KiroAdapter()
        result = adapter.query("test", model="kiro-standard")
        
        # Should have used kiro-quick as fallback
        assert result == "test"

    @patch.object(KiroAdapter, "get_models")
    @patch("httpx.Client.post")
    def test_query_includes_context(self, mock_post, mock_get_models):
        """query should include context in request when provided."""
        mock_get_models.return_value = ["kiro-standard"]
        mock_response = MagicMock()
        mock_response.json.return_value = {"response": "test"}
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response
        
        adapter = KiroAdapter()
        adapter.query("test", model="kiro-standard", context={"key": "value"})
        
        # Check that context was included in request
        call_args = mock_post.call_args
        request_body = call_args[1]["json"]
        assert request_body["context"] == {"key": "value"}


# =============================================================================
# Context Manager Tests
# =============================================================================


class TestContextManager:
    """Tests for context manager functionality."""

    def test_adapter_as_context_manager(self):
        """KiroAdapter should work as context manager."""
        with KiroAdapter() as adapter:
            assert adapter is not None

    def test_context_manager_closes_client(self):
        """Context manager should close client on exit."""
        adapter = KiroAdapter()
        mock_close = MagicMock()
        adapter.client.close = mock_close
        
        adapter.__exit__(None, None, None)
        
        mock_close.assert_called_once()


# =============================================================================
# Enum Tests
# =============================================================================


class TestEnums:
    """Tests for enum definitions."""

    def test_task_type_values(self):
        """TaskType enum should have expected values."""
        assert TaskType.REASONING.value == "reasoning"
        assert TaskType.QUICK.value == "quick"
        assert TaskType.CODE.value == "code"
        assert TaskType.PLANNING.value == "planning"
        assert TaskType.GENERAL.value == "general"

    def test_complexity_values(self):
        """Complexity enum should have expected values."""
        assert Complexity.LOW.value == "low"
        assert Complexity.MEDIUM.value == "medium"
        assert Complexity.HIGH.value == "high"


# =============================================================================
# Integration Tests
# =============================================================================


class TestIntegration:
    """Integration tests for the adapter."""

    def test_model_selection_matches_catalog(self):
        """Selected models should exist in catalog."""
        adapter = KiroAdapter()
        adapter._models_cache = list(MODEL_CATALOG.keys())
        adapter._cache_time = float("inf")
        
        prompts = [
            "what is 2+2?",
            "implement a sorting algorithm",
            "design a microservices architecture",
            "why does this code fail?",
        ]
        
        for prompt in prompts:
            model = adapter.select_model(prompt)
            assert model in MODEL_CATALOG

    def test_cost_estimation_consistency(self):
        """Cost estimation should be consistent with model pricing."""
        adapter = KiroAdapter()
        
        for model_name, config in MODEL_CATALOG.items():
            cost = adapter.estimate_cost({
                "prompt": "a" * 4000,  # ~1000 tokens
                "model": model_name
            })
            
            # Cost should be proportional to model pricing
            expected_min = config.cost_per_1k_tokens * 0.5
            expected_max = config.cost_per_1k_tokens * 5
            
            assert cost >= expected_min
            assert cost <= expected_max
