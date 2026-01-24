#!/usr/bin/env python3
"""
Unit tests for Gemini Embassy Adapter.

Tests cover:
- Adapter initialization
- Model configuration
- Cost estimation
- Health check behavior
- Execute method (mocked)
- Error handling
"""

import os
import pytest
from unittest.mock import Mock, patch, MagicMock
import sys
from pathlib import Path

# Add port to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from embassies.gemini.adapter import (
    GeminiAdapter,
    GEMINI_MODELS,
    ModelConfig,
)


class TestGeminiAdapterInit:
    """Tests for GeminiAdapter initialization."""

    def test_init_with_api_key(self):
        """Test initialization with explicit API key."""
        adapter = GeminiAdapter(api_key="test-key-123")
        assert adapter.api_key == "test-key-123"
        assert adapter._client is None  # Lazy initialization

    def test_init_from_env_var(self):
        """Test initialization from environment variable."""
        with patch.dict(os.environ, {"GEMINI_API_KEY": "env-key-456"}):
            adapter = GeminiAdapter()
            assert adapter.api_key == "env-key-456"

    def test_init_no_api_key(self):
        """Test initialization without API key."""
        with patch.dict(os.environ, {}, clear=True):
            # Remove GEMINI_API_KEY if it exists
            os.environ.pop("GEMINI_API_KEY", None)
            adapter = GeminiAdapter()
            assert adapter.api_key is None


class TestGeminiModels:
    """Tests for model configuration."""

    def test_model_catalog_exists(self):
        """Test that model catalog is populated."""
        assert len(GEMINI_MODELS) > 0

    def test_primary_models_defined(self):
        """Test that primary models are defined."""
        primary_models = ["gemini-2.0-flash", "gemini-1.5-pro", "gemini-1.5-flash"]
        for model in primary_models:
            assert model in GEMINI_MODELS
            config = GEMINI_MODELS[model]
            assert isinstance(config, ModelConfig)
            assert config.name == model

    def test_legacy_aliases_exist(self):
        """Test that legacy aliases are defined."""
        assert "gemini-flash" in GEMINI_MODELS
        assert "gemini-pro" in GEMINI_MODELS
        # Aliases should point to actual models
        assert GEMINI_MODELS["gemini-flash"].name == "gemini-2.0-flash"
        assert GEMINI_MODELS["gemini-pro"].name == "gemini-1.5-pro"

    def test_model_config_has_required_fields(self):
        """Test that model configs have all required fields."""
        for name, config in GEMINI_MODELS.items():
            assert hasattr(config, "name")
            assert hasattr(config, "display_name")
            assert hasattr(config, "cost_per_1k_input")
            assert hasattr(config, "cost_per_1k_output")
            assert hasattr(config, "max_tokens")
            assert hasattr(config, "description")

    def test_model_costs_are_reasonable(self):
        """Test that model costs are within expected ranges."""
        for name, config in GEMINI_MODELS.items():
            # Costs should be non-negative
            assert config.cost_per_1k_input >= 0
            assert config.cost_per_1k_output >= 0
            # Costs should be less than $1 per 1K tokens
            assert config.cost_per_1k_input < 1.0
            assert config.cost_per_1k_output < 1.0


class TestGetModels:
    """Tests for get_models method."""

    def test_get_models_returns_list(self):
        """Test that get_models returns a list."""
        adapter = GeminiAdapter(api_key="test-key")
        models = adapter.get_models()
        assert isinstance(models, list)

    def test_get_models_excludes_aliases(self):
        """Test that get_models excludes alias models."""
        adapter = GeminiAdapter(api_key="test-key")
        models = adapter.get_models()
        # Should not include aliases
        assert "gemini-flash" not in models
        assert "gemini-pro" not in models
        # Should include primary models
        assert "gemini-2.0-flash" in models

    def test_get_models_returns_primary_models(self):
        """Test that get_models returns primary models."""
        adapter = GeminiAdapter(api_key="test-key")
        models = adapter.get_models()
        assert len(models) >= 3  # At least 3 primary models


class TestEstimateCost:
    """Tests for cost estimation."""

    def test_estimate_cost_basic(self):
        """Test basic cost estimation."""
        adapter = GeminiAdapter(api_key="test-key")
        estimate = adapter.estimate_cost({
            "prompt": "Hello, world!",
            "model": "gemini-2.0-flash",
        })
        
        assert "model" in estimate
        assert "input_tokens" in estimate
        assert "output_tokens" in estimate
        assert "estimated_cost" in estimate
        assert "is_free" in estimate

    def test_estimate_cost_uses_correct_model(self):
        """Test that estimate uses the specified model."""
        adapter = GeminiAdapter(api_key="test-key")
        estimate = adapter.estimate_cost({
            "prompt": "Test prompt",
            "model": "gemini-1.5-pro",
        })
        assert estimate["model"] == "gemini-1.5-pro"

    def test_estimate_cost_default_model(self):
        """Test that estimate uses default model when not specified."""
        adapter = GeminiAdapter(api_key="test-key")
        estimate = adapter.estimate_cost({
            "prompt": "Test prompt",
        })
        assert estimate["model"] == "gemini-2.0-flash"

    def test_estimate_cost_scales_with_prompt_length(self):
        """Test that cost scales with prompt length."""
        adapter = GeminiAdapter(api_key="test-key")
        
        short_estimate = adapter.estimate_cost({
            "prompt": "Hi",
            "model": "gemini-2.0-flash",
        })
        
        long_prompt = "This is a much longer prompt " * 100
        long_estimate = adapter.estimate_cost({
            "prompt": long_prompt,
            "model": "gemini-2.0-flash",
        })
        
        assert long_estimate["input_tokens"] > short_estimate["input_tokens"]
        assert long_estimate["estimated_cost"] > short_estimate["estimated_cost"]

    def test_estimate_cost_different_models_different_costs(self):
        """Test that different models have different costs."""
        adapter = GeminiAdapter(api_key="test-key")
        prompt = "Test prompt for cost comparison" * 10
        
        flash_estimate = adapter.estimate_cost({
            "prompt": prompt,
            "model": "gemini-2.0-flash",
        })
        
        pro_estimate = adapter.estimate_cost({
            "prompt": prompt,
            "model": "gemini-1.5-pro",
        })
        
        # Pro should be more expensive than flash
        assert pro_estimate["cost_per_1k_input"] > flash_estimate["cost_per_1k_input"]

    def test_estimate_cost_handles_unknown_model(self):
        """Test that estimate handles unknown model gracefully."""
        adapter = GeminiAdapter(api_key="test-key")
        estimate = adapter.estimate_cost({
            "prompt": "Test prompt",
            "model": "unknown-model-xyz",
        })
        # Should fall back to default model
        assert estimate["model"] == "gemini-2.0-flash"


class TestHealthCheck:
    """Tests for health check functionality."""

    def test_health_check_no_api_key(self):
        """Test health check when API key is not configured."""
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("GEMINI_API_KEY", None)
            adapter = GeminiAdapter()
            health = adapter.health_check()
            
            assert health["available"] is False
            assert health["api_key_configured"] is False
            assert "error" in health

    def test_health_check_with_api_key_configured(self):
        """Test health check structure when API key is configured."""
        adapter = GeminiAdapter(api_key="test-key")
        
        # Mock the genai module
        with patch.object(adapter, '_get_client') as mock_get_client:
            mock_genai = Mock()
            mock_model = Mock()
            mock_model.name = "models/gemini-2.0-flash"
            mock_model.supported_generation_methods = [Mock(name="generateContent")]
            mock_genai.list_models.return_value = [mock_model]
            mock_get_client.return_value = mock_genai
            
            health = adapter.health_check()
            
            assert health["api_key_configured"] is True
            assert "latency_ms" in health

    def test_health_alias(self):
        """Test that health() is an alias for health_check()."""
        adapter = GeminiAdapter(api_key="test-key")
        
        with patch.object(adapter, 'health_check') as mock_health_check:
            mock_health_check.return_value = {"available": True}
            result = adapter.health()
            mock_health_check.assert_called_once()


class TestExecute:
    """Tests for execute method."""

    def test_execute_requires_prompt(self):
        """Test that execute requires a prompt."""
        adapter = GeminiAdapter(api_key="test-key")
        
        with pytest.raises(ValueError, match="prompt"):
            adapter.execute({})

    def test_execute_requires_api_key(self):
        """Test that execute requires API key."""
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("GEMINI_API_KEY", None)
            adapter = GeminiAdapter()
            
            with pytest.raises(RuntimeError, match="API key"):
                adapter.execute({"prompt": "test"})

    def test_execute_with_mocked_client(self):
        """Test execute with mocked Gemini client."""
        adapter = GeminiAdapter(api_key="test-key")
        
        # Create mock response
        mock_response = Mock()
        mock_response.text = "This is the response"
        
        mock_model = Mock()
        mock_model.generate_content.return_value = mock_response
        
        mock_genai = Mock()
        mock_genai.GenerativeModel.return_value = mock_model
        
        with patch.object(adapter, '_get_client', return_value=mock_genai):
            result = adapter.execute({
                "prompt": "Hello, world!",
                "model": "gemini-2.0-flash",
            })
            
            assert "output" in result
            assert result["output"] == "This is the response"
            assert "model" in result
            assert "input_tokens" in result
            assert "output_tokens" in result
            assert "cost" in result
            assert "duration_ms" in result

    def test_execute_handles_api_error(self):
        """Test that execute handles API errors gracefully."""
        adapter = GeminiAdapter(api_key="test-key")
        
        mock_genai = Mock()
        mock_model = Mock()
        mock_model.generate_content.side_effect = Exception("API Error")
        mock_genai.GenerativeModel.return_value = mock_model
        
        with patch.object(adapter, '_get_client', return_value=mock_genai):
            with pytest.raises(RuntimeError, match="Gemini execution failed"):
                adapter.execute({"prompt": "test"})


class TestQuery:
    """Tests for query convenience method."""

    def test_query_calls_execute(self):
        """Test that query calls execute internally."""
        adapter = GeminiAdapter(api_key="test-key")
        
        with patch.object(adapter, 'execute') as mock_execute:
            mock_execute.return_value = {"output": "response"}
            
            result = adapter.query("Hello")
            
            mock_execute.assert_called_once()
            call_args = mock_execute.call_args[0][0]
            assert call_args["prompt"] == "Hello"

    def test_query_returns_output_text(self):
        """Test that query returns just the output text."""
        adapter = GeminiAdapter(api_key="test-key")
        
        with patch.object(adapter, 'execute') as mock_execute:
            mock_execute.return_value = {
                "output": "The answer is 42",
                "model": "gemini-2.0-flash",
                "cost": 0.001,
            }
            
            result = adapter.query("What is the answer?")
            
            assert result == "The answer is 42"

    def test_query_with_model_parameter(self):
        """Test query with explicit model parameter."""
        adapter = GeminiAdapter(api_key="test-key")
        
        with patch.object(adapter, 'execute') as mock_execute:
            mock_execute.return_value = {"output": "response"}
            
            adapter.query("Hello", model="gemini-1.5-pro")
            
            call_args = mock_execute.call_args[0][0]
            assert call_args["model"] == "gemini-1.5-pro"


class TestCostCalculation:
    """Tests for internal cost calculation."""

    def test_calculate_cost_basic(self):
        """Test basic cost calculation."""
        adapter = GeminiAdapter(api_key="test-key")
        model_config = GEMINI_MODELS["gemini-2.0-flash"]
        
        cost = adapter._calculate_cost(model_config, 1000, 1000)
        
        expected = (1000 / 1000) * model_config.cost_per_1k_input + \
                   (1000 / 1000) * model_config.cost_per_1k_output
        assert abs(cost - expected) < 0.0001

    def test_calculate_cost_zero_tokens(self):
        """Test cost calculation with zero tokens."""
        adapter = GeminiAdapter(api_key="test-key")
        model_config = GEMINI_MODELS["gemini-2.0-flash"]
        
        cost = adapter._calculate_cost(model_config, 0, 0)
        assert cost == 0.0

    def test_calculate_cost_asymmetric_tokens(self):
        """Test cost calculation with different input/output tokens."""
        adapter = GeminiAdapter(api_key="test-key")
        model_config = GEMINI_MODELS["gemini-2.0-flash"]
        
        # More output than input
        cost = adapter._calculate_cost(model_config, 100, 1000)
        
        input_cost = (100 / 1000) * model_config.cost_per_1k_input
        output_cost = (1000 / 1000) * model_config.cost_per_1k_output
        expected = input_cost + output_cost
        
        assert abs(cost - expected) < 0.0001


class TestModelResolution:
    """Tests for model name resolution."""

    def test_alias_resolution_gemini_flash(self):
        """Test that gemini-flash resolves to gemini-2.0-flash."""
        adapter = GeminiAdapter(api_key="test-key")
        
        with patch.object(adapter, 'execute') as mock_execute:
            mock_execute.return_value = {"output": "test"}
            
            # The execute method should resolve the alias
            adapter.execute({"prompt": "test", "model": "gemini-flash"})
            
            # Check that the model was resolved
            call_args = mock_execute.call_args
            # Since we're mocking execute itself, we can't check internal resolution
            # But we can verify the estimate_cost resolves correctly
            
        estimate = adapter.estimate_cost({"prompt": "test", "model": "gemini-flash"})
        assert estimate["model"] == "gemini-2.0-flash"

    def test_alias_resolution_gemini_pro(self):
        """Test that gemini-pro resolves to gemini-1.5-pro."""
        adapter = GeminiAdapter(api_key="test-key")
        
        estimate = adapter.estimate_cost({"prompt": "test", "model": "gemini-pro"})
        assert estimate["model"] == "gemini-1.5-pro"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
