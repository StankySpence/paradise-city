"""
Unit tests for Antigrav Embassy Adapter.

Tests the AntigravAdapter class that provides an interface to the
Antigrav AI inference server.
"""

import json
from unittest.mock import MagicMock, patch, PropertyMock

import pytest

from port.embassies.antigrav.adapter import (
    AntigravAdapter,
    TaskType,
    Complexity,
    ModelConfig,
    MODEL_CATALOG,
    TASK_KEYWORDS,
)


# =============================================================================
# AntigravAdapter Initialization Tests
# =============================================================================


class TestAntigravAdapterInit:
    """Tests for AntigravAdapter initialization."""

    def test_adapter_creation_default_host(self):
        """AntigravAdapter should use default host when not specified."""
        adapter = AntigravAdapter()
        
        assert adapter.host == "http://localhost:8080"

    def test_adapter_creation_custom_host(self):
        """AntigravAdapter should accept custom host."""
        adapter = AntigravAdapter(host="http://custom:9999")
        
        assert adapter.host == "http://custom:9999"

    def test_adapter_strips_trailing_slash(self):
        """AntigravAdapter should strip trailing slash from host."""
        adapter = AntigravAdapter(host="http://localhost:8080/")
        
        assert adapter.host == "http://localhost:8080"

    @patch.dict("os.environ", {"ANTIGRAV_HOST": "http://env-host:7777"})
    def test_adapter_uses_env_variable(self):
        """AntigravAdapter should use ANTIGRAV_HOST env variable."""
        adapter = AntigravAdapter()
        
        assert adapter.host == "http://env-host:7777"

    def test_adapter_has_client(self):
        """AntigravAdapter should have httpx client."""
        adapter = AntigravAdapter()
        
        assert adapter.client is not None

    def test_adapter_has_cache_attributes(self):
        """AntigravAdapter should have model cache attributes."""
        adapter = AntigravAdapter()
        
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
        expected_models = ["antigrav-base", "antigrav-code", "antigrav-fast"]
        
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

    def test_antigrav_base_config(self):
        """antigrav-base should be configured for general tasks."""
        config = MODEL_CATALOG["antigrav-base"]
        
        assert TaskType.REASONING in config.task_types
        assert TaskType.GENERAL in config.task_types
        assert config.context_length == 8192
        assert config.cost_per_1k_tokens == 0.0

    def test_antigrav_code_config(self):
        """antigrav-code should be configured for code tasks."""
        config = MODEL_CATALOG["antigrav-code"]
        
        assert TaskType.CODE in config.task_types
        assert config.context_length == 16384

    def test_antigrav_fast_config(self):
        """antigrav-fast should be configured for quick tasks."""
        config = MODEL_CATALOG["antigrav-fast"]
        
        assert TaskType.QUICK in config.task_types
        assert config.context_length == 4096


# =============================================================================
# Task Keywords Tests
# =============================================================================


class TestTaskKeywords:
    """Tests for task type detection keywords."""

    def test_task_keywords_has_expected_types(self):
        """TASK_KEYWORDS should have expected task types."""
        expected_types = [TaskType.REASONING, TaskType.QUICK, TaskType.CODE]
        
        for task_type in expected_types:
            assert task_type in TASK_KEYWORDS

    def test_reasoning_keywords(self):
        """REASONING task type should have appropriate keywords."""
        keywords = TASK_KEYWORDS[TaskType.REASONING]
        
        assert "why" in keywords
        assert "analyze" in keywords

    def test_code_keywords(self):
        """CODE task type should have appropriate keywords."""
        keywords = TASK_KEYWORDS[TaskType.CODE]
        
        assert "code" in keywords
        assert "implement" in keywords
        assert "python" in keywords


# =============================================================================
# Model Selection Tests
# =============================================================================


class TestModelSelection:
    """Tests for model selection logic."""

    def test_select_model_returns_string(self):
        """select_model should return a model name string."""
        adapter = AntigravAdapter()
        
        result = adapter.select_model("What is 2+2?")
        
        assert isinstance(result, str)

    def test_select_model_code_task(self):
        """select_model should select code model for code tasks."""
        adapter = AntigravAdapter()
        adapter._models_cache = ["antigrav-base", "antigrav-code", "antigrav-fast"]
        adapter._cache_time = float("inf")
        
        result = adapter.select_model("implement a function to sort arrays")
        
        assert result == "antigrav-code"

    def test_select_model_quick_task(self):
        """select_model should select fast model for quick tasks."""
        adapter = AntigravAdapter()
        adapter._models_cache = ["antigrav-base", "antigrav-code", "antigrav-fast"]
        adapter._cache_time = float("inf")
        
        result = adapter.select_model("what is the capital of France?")
        
        assert result == "antigrav-fast"

    def test_select_model_reasoning_task(self):
        """select_model should select base model for reasoning tasks."""
        adapter = AntigravAdapter()
        adapter._models_cache = ["antigrav-base", "antigrav-code", "antigrav-fast"]
        adapter._cache_time = float("inf")
        
        result = adapter.select_model("why does this architecture work better?")
        
        assert result == "antigrav-base"

    def test_select_model_with_explicit_complexity(self):
        """select_model should respect explicit complexity."""
        adapter = AntigravAdapter()
        adapter._models_cache = ["antigrav-base", "antigrav-code", "antigrav-fast"]
        adapter._cache_time = float("inf")
        
        result = adapter.select_model("general task", complexity="high")
        
        assert result in MODEL_CATALOG

    def test_select_model_fallback_when_no_models(self):
        """select_model should return default when no models available."""
        adapter = AntigravAdapter()
        adapter._models_cache = []
        adapter._cache_time = float("inf")
        
        result = adapter.select_model("any task")
        
        assert result == "antigrav-base"


# =============================================================================
# Complexity Range Tests
# =============================================================================


class TestComplexityRange:
    """Tests for complexity range checking."""

    def test_complexity_in_range_low(self):
        """_complexity_in_range should correctly check LOW complexity."""
        adapter = AntigravAdapter()
        
        assert adapter._complexity_in_range(
            Complexity.LOW, Complexity.LOW, Complexity.HIGH
        )

    def test_complexity_in_range_medium(self):
        """_complexity_in_range should correctly check MEDIUM complexity."""
        adapter = AntigravAdapter()
        
        assert adapter._complexity_in_range(
            Complexity.MEDIUM, Complexity.LOW, Complexity.HIGH
        )

    def test_complexity_in_range_high(self):
        """_complexity_in_range should correctly check HIGH complexity."""
        adapter = AntigravAdapter()
        
        assert adapter._complexity_in_range(
            Complexity.HIGH, Complexity.LOW, Complexity.HIGH
        )

    def test_complexity_out_of_range(self):
        """_complexity_in_range should return False when out of range."""
        adapter = AntigravAdapter()
        
        assert not adapter._complexity_in_range(
            Complexity.HIGH, Complexity.LOW, Complexity.MEDIUM
        )


# =============================================================================
# Cost Estimation Tests
# =============================================================================


class TestCostEstimation:
    """Tests for cost estimation."""

    def test_estimate_cost_returns_float(self):
        """estimate_cost should return a float."""
        adapter = AntigravAdapter()
        
        result = adapter.estimate_cost({"prompt": "test prompt"})
        
        assert isinstance(result, float)

    def test_estimate_cost_local_models_free(self):
        """estimate_cost should return 0 for local Antigrav models."""
        adapter = AntigravAdapter()
        
        result = adapter.estimate_cost({
            "prompt": "test prompt",
            "model": "antigrav-base"
        })
        
        assert result == 0.0

    def test_estimate_cost_unknown_model(self):
        """estimate_cost should handle unknown model gracefully."""
        adapter = AntigravAdapter()
        
        result = adapter.estimate_cost({
            "prompt": "test prompt",
            "model": "unknown-model"
        })
        
        assert result == 0.0


# =============================================================================
# Health Check Tests
# =============================================================================


class TestHealthCheck:
    """Tests for health check functionality."""

    def test_health_check_returns_bool(self):
        """health_check should return a boolean."""
        adapter = AntigravAdapter()
        
        # Will return False since Antigrav isn't running
        result = adapter.health_check()
        
        assert isinstance(result, bool)

    @patch.object(AntigravAdapter, "health")
    def test_health_check_uses_health_method(self, mock_health):
        """health_check should use health() method."""
        mock_health.return_value = {"available": True}
        adapter = AntigravAdapter()
        
        result = adapter.health_check()
        
        assert result is True
        mock_health.assert_called_once()

    def test_health_returns_dict(self):
        """health should return a dictionary."""
        adapter = AntigravAdapter()
        
        result = adapter.health()
        
        assert isinstance(result, dict)

    def test_health_has_required_keys(self):
        """health should return dict with required keys."""
        adapter = AntigravAdapter()
        
        result = adapter.health()
        
        assert "available" in result
        assert "models" in result
        assert "host" in result

    def test_health_unavailable_when_server_down(self):
        """health should return available=False when server is down."""
        adapter = AntigravAdapter()
        
        result = adapter.health()
        
        assert result["available"] is False
        assert "error" in result


# =============================================================================
# Get Models Tests
# =============================================================================


class TestGetModels:
    """Tests for get_models functionality."""

    def test_get_models_returns_list(self):
        """get_models should return a list."""
        adapter = AntigravAdapter()
        
        result = adapter.get_models()
        
        assert isinstance(result, list)

    def test_get_models_uses_cache(self):
        """get_models should use cached results."""
        adapter = AntigravAdapter()
        adapter._models_cache = ["cached-model"]
        adapter._cache_time = float("inf")  # Never expires
        
        result = adapter.get_models()
        
        assert result == ["cached-model"]

    def test_get_models_empty_when_unavailable(self):
        """get_models should return empty list when server unavailable."""
        adapter = AntigravAdapter()
        
        result = adapter.get_models()
        
        assert result == []


# =============================================================================
# Execute Tests
# =============================================================================


class TestExecute:
    """Tests for execute functionality."""

    @patch.object(AntigravAdapter, "query")
    @patch.object(AntigravAdapter, "select_model")
    def test_execute_returns_dict(self, mock_select, mock_query):
        """execute should return a result dictionary."""
        mock_select.return_value = "antigrav-base"
        mock_query.return_value = "test response"
        adapter = AntigravAdapter()
        
        result = adapter.execute({"prompt": "test"})
        
        assert isinstance(result, dict)
        assert "response" in result
        assert "model" in result
        assert "tokens_used" in result
        assert "cost" in result

    @patch.object(AntigravAdapter, "query")
    @patch.object(AntigravAdapter, "select_model")
    def test_execute_uses_provided_model(self, mock_select, mock_query):
        """execute should use provided model instead of auto-selecting."""
        mock_query.return_value = "response"
        adapter = AntigravAdapter()
        
        result = adapter.execute({
            "prompt": "test",
            "model": "antigrav-code"
        })
        
        mock_select.assert_not_called()
        assert result["model"] == "antigrav-code"

    @patch.object(AntigravAdapter, "query")
    @patch.object(AntigravAdapter, "select_model")
    def test_execute_estimates_tokens(self, mock_select, mock_query):
        """execute should estimate tokens used."""
        mock_select.return_value = "antigrav-base"
        mock_query.return_value = "short response"
        adapter = AntigravAdapter()
        
        result = adapter.execute({"prompt": "test prompt"})
        
        assert result["tokens_used"] > 0


# =============================================================================
# Query Tests
# =============================================================================


class TestQuery:
    """Tests for query functionality."""

    @patch.object(AntigravAdapter, "get_models")
    def test_query_raises_when_no_models(self, mock_get_models):
        """query should raise RuntimeError when no models available."""
        mock_get_models.return_value = []
        adapter = AntigravAdapter()
        
        with pytest.raises(RuntimeError, match="No suitable model available"):
            adapter.query("test prompt", model="nonexistent")

    @patch.object(AntigravAdapter, "get_models")
    @patch("httpx.Client.post")
    def test_query_uses_fallback_model(self, mock_post, mock_get_models):
        """query should use fallback when requested model unavailable."""
        mock_get_models.return_value = ["antigrav-fast"]
        mock_response = MagicMock()
        mock_response.json.return_value = {"response": "test"}
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response
        
        adapter = AntigravAdapter()
        result = adapter.query("test", model="antigrav-base")
        
        # Should have used antigrav-fast as fallback
        assert result == "test"


# =============================================================================
# Context Manager Tests
# =============================================================================


class TestContextManager:
    """Tests for context manager functionality."""

    def test_adapter_as_context_manager(self):
        """AntigravAdapter should work as context manager."""
        with AntigravAdapter() as adapter:
            assert adapter is not None

    def test_context_manager_closes_client(self):
        """Context manager should close client on exit."""
        adapter = AntigravAdapter()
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
        assert TaskType.GENERAL.value == "general"

    def test_complexity_values(self):
        """Complexity enum should have expected values."""
        assert Complexity.LOW.value == "low"
        assert Complexity.MEDIUM.value == "medium"
        assert Complexity.HIGH.value == "high"
