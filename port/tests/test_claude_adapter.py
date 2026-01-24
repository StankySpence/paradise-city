#!/usr/bin/env python3
"""
Unit tests for Claude Embassy Adapter.

Tests cover:
- Adapter initialization
- Model configuration
- Cost estimation
- Health check behavior
- Execute method (mocked)
- Streaming support
- Error handling
"""

import os
import pytest
from unittest.mock import Mock, patch, MagicMock
import sys
from pathlib import Path

# Add port to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from embassies.claude.adapter import (
    ClaudeAdapter,
    CLAUDE_MODELS,
    ModelConfig,
)


class TestClaudeAdapterInit:
    """Tests for ClaudeAdapter initialization."""

    def test_init_with_api_key(self):
        """Test initialization with explicit API key."""
        adapter = ClaudeAdapter(api_key="test-key-123")
        assert adapter.api_key == "test-key-123"
        assert adapter._client is None  # Lazy initialization

    def test_init_from_env_var(self):
        """Test initialization from environment variable."""
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "env-key-456"}):
            adapter = ClaudeAdapter()
            assert adapter.api_key == "env-key-456"

    def test_init_no_api_key(self):
        """Test initialization without API key."""
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("ANTHROPIC_API_KEY", None)
            adapter = ClaudeAdapter()
            assert adapter.api_key is None


class TestClaudeModels:
    """Tests for model configuration."""

    def test_model_catalog_exists(self):
        """Test that model catalog is populated."""
        assert len(CLAUDE_MODELS) > 0

    def test_primary_models_defined(self):
        """Test that primary models are defined."""
        primary_models = [
            "claude-3-5-haiku-latest",
            "claude-3-5-sonnet-latest",
            "claude-3-opus-latest",
        ]
        for model in primary_models:
            assert model in CLAUDE_MODELS
            config = CLAUDE_MODELS[model]
            assert isinstance(config, ModelConfig)
            assert config.name == model

    def test_legacy_aliases_exist(self):
        """Test that legacy aliases are defined."""
        assert "claude-haiku" in CLAUDE_MODELS
        assert "claude-sonnet" in CLAUDE_MODELS
        assert "claude-opus" in CLAUDE_MODELS
        # Aliases should point to actual models
        assert CLAUDE_MODELS["claude-haiku"].name == "claude-3-5-haiku-latest"
        assert CLAUDE_MODELS["claude-sonnet"].name == "claude-3-5-sonnet-latest"
        assert CLAUDE_MODELS["claude-opus"].name == "claude-3-opus-latest"

    def test_model_config_has_required_fields(self):
        """Test that model configs have all required fields."""
        for name, config in CLAUDE_MODELS.items():
            assert hasattr(config, "name")
            assert hasattr(config, "display_name")
            assert hasattr(config, "cost_per_1k_input")
            assert hasattr(config, "cost_per_1k_output")
            assert hasattr(config, "max_tokens")
            assert hasattr(config, "description")

    def test_model_costs_are_reasonable(self):
        """Test that model costs are within expected ranges."""
        for name, config in CLAUDE_MODELS.items():
            # Costs should be non-negative
            assert config.cost_per_1k_input >= 0
            assert config.cost_per_1k_output >= 0
            # Costs should be less than $1 per 1K tokens
            assert config.cost_per_1k_input < 1.0
            assert config.cost_per_1k_output < 1.0

    def test_model_cost_hierarchy(self):
        """Test that model costs follow expected hierarchy (haiku < sonnet < opus)."""
        haiku = CLAUDE_MODELS["claude-3-5-haiku-latest"]
        sonnet = CLAUDE_MODELS["claude-3-5-sonnet-latest"]
        opus = CLAUDE_MODELS["claude-3-opus-latest"]
        
        assert haiku.cost_per_1k_input < sonnet.cost_per_1k_input
        assert sonnet.cost_per_1k_input < opus.cost_per_1k_input


class TestGetModels:
    """Tests for get_models method."""

    def test_get_models_returns_list(self):
        """Test that get_models returns a list."""
        adapter = ClaudeAdapter(api_key="test-key")
        models = adapter.get_models()
        assert isinstance(models, list)

    def test_get_models_excludes_aliases(self):
        """Test that get_models excludes alias models."""
        adapter = ClaudeAdapter(api_key="test-key")
        models = adapter.get_models()
        # Should not include aliases
        assert "claude-haiku" not in models
        assert "claude-sonnet" not in models
        assert "claude-opus" not in models
        # Should include primary models
        assert "claude-3-5-sonnet-latest" in models

    def test_get_models_returns_primary_models(self):
        """Test that get_models returns primary models."""
        adapter = ClaudeAdapter(api_key="test-key")
        models = adapter.get_models()
        assert len(models) >= 3  # At least 3 primary models


class TestEstimateCost:
    """Tests for cost estimation."""

    def test_estimate_cost_basic(self):
        """Test basic cost estimation."""
        adapter = ClaudeAdapter(api_key="test-key")
        estimate = adapter.estimate_cost({
            "prompt": "Hello, world!",
            "model": "claude-3-5-sonnet-latest",
        })
        
        assert "model" in estimate
        assert "input_tokens" in estimate
        assert "output_tokens" in estimate
        assert "estimated_cost" in estimate
        assert "is_free" in estimate

    def test_estimate_cost_uses_correct_model(self):
        """Test that estimate uses the specified model."""
        adapter = ClaudeAdapter(api_key="test-key")
        estimate = adapter.estimate_cost({
            "prompt": "Test prompt",
            "model": "claude-3-opus-latest",
        })
        assert estimate["model"] == "claude-3-opus-latest"

    def test_estimate_cost_default_model(self):
        """Test that estimate uses default model when not specified."""
        adapter = ClaudeAdapter(api_key="test-key")
        estimate = adapter.estimate_cost({
            "prompt": "Test prompt",
        })
        assert estimate["model"] == "claude-3-5-sonnet-latest"

    def test_estimate_cost_scales_with_prompt_length(self):
        """Test that cost scales with prompt length."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        short_estimate = adapter.estimate_cost({
            "prompt": "Hi",
            "model": "claude-3-5-sonnet-latest",
        })
        
        long_prompt = "This is a much longer prompt " * 100
        long_estimate = adapter.estimate_cost({
            "prompt": long_prompt,
            "model": "claude-3-5-sonnet-latest",
        })
        
        assert long_estimate["input_tokens"] > short_estimate["input_tokens"]
        assert long_estimate["estimated_cost"] > short_estimate["estimated_cost"]

    def test_estimate_cost_different_models_different_costs(self):
        """Test that different models have different costs."""
        adapter = ClaudeAdapter(api_key="test-key")
        prompt = "Test prompt for cost comparison" * 10
        
        haiku_estimate = adapter.estimate_cost({
            "prompt": prompt,
            "model": "claude-3-5-haiku-latest",
        })
        
        opus_estimate = adapter.estimate_cost({
            "prompt": prompt,
            "model": "claude-3-opus-latest",
        })
        
        # Opus should be more expensive than haiku
        assert opus_estimate["cost_per_1k_input"] > haiku_estimate["cost_per_1k_input"]

    def test_estimate_cost_never_free(self):
        """Test that Claude is never marked as free."""
        adapter = ClaudeAdapter(api_key="test-key")
        estimate = adapter.estimate_cost({
            "prompt": "Test",
            "model": "claude-3-5-haiku-latest",
        })
        assert estimate["is_free"] is False

    def test_estimate_cost_handles_unknown_model(self):
        """Test that estimate handles unknown model gracefully."""
        adapter = ClaudeAdapter(api_key="test-key")
        estimate = adapter.estimate_cost({
            "prompt": "Test prompt",
            "model": "unknown-model-xyz",
        })
        # Should fall back to default model
        assert estimate["model"] == "claude-3-5-sonnet-latest"


class TestHealthCheck:
    """Tests for health check functionality."""

    def test_health_check_no_api_key(self):
        """Test health check when API key is not configured."""
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("ANTHROPIC_API_KEY", None)
            adapter = ClaudeAdapter()
            health = adapter.health_check()
            
            assert health["available"] is False
            assert health["api_key_configured"] is False
            assert "error" in health

    def test_health_check_with_api_key_configured(self):
        """Test health check structure when API key is configured."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        # Mock the anthropic client
        mock_client = Mock()
        mock_response = Mock()
        mock_response.content = [Mock(text="hi")]
        mock_response.usage = Mock(input_tokens=1, output_tokens=1)
        mock_response.stop_reason = "end_turn"
        mock_client.messages.create.return_value = mock_response
        
        with patch.object(adapter, '_get_client', return_value=mock_client):
            health = adapter.health_check()
            
            assert health["api_key_configured"] is True
            assert "latency_ms" in health

    def test_health_alias(self):
        """Test that health() is an alias for health_check()."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        with patch.object(adapter, 'health_check') as mock_health_check:
            mock_health_check.return_value = {"available": True}
            result = adapter.health()
            mock_health_check.assert_called_once()


class TestExecute:
    """Tests for execute method."""

    def test_execute_requires_prompt(self):
        """Test that execute requires a prompt."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        with pytest.raises(ValueError, match="prompt"):
            adapter.execute({})

    def test_execute_requires_api_key(self):
        """Test that execute requires API key."""
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("ANTHROPIC_API_KEY", None)
            adapter = ClaudeAdapter()
            
            with pytest.raises(RuntimeError, match="API key"):
                adapter.execute({"prompt": "test"})

    def test_execute_with_mocked_client(self):
        """Test execute with mocked Anthropic client."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        # Create mock response
        mock_content_block = Mock()
        mock_content_block.text = "This is the response"
        
        mock_response = Mock()
        mock_response.content = [mock_content_block]
        mock_response.usage = Mock(input_tokens=10, output_tokens=20)
        mock_response.stop_reason = "end_turn"
        
        mock_client = Mock()
        mock_client.messages.create.return_value = mock_response
        
        with patch.object(adapter, '_get_client', return_value=mock_client):
            result = adapter.execute({
                "prompt": "Hello, world!",
                "model": "claude-3-5-sonnet-latest",
            })
            
            assert "output" in result
            assert result["output"] == "This is the response"
            assert "model" in result
            assert "input_tokens" in result
            assert result["input_tokens"] == 10
            assert "output_tokens" in result
            assert result["output_tokens"] == 20
            assert "cost" in result
            assert "duration_ms" in result
            assert "stop_reason" in result

    def test_execute_handles_api_error(self):
        """Test that execute handles API errors gracefully."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        mock_client = Mock()
        mock_client.messages.create.side_effect = Exception("API Error")
        
        with patch.object(adapter, '_get_client', return_value=mock_client):
            with pytest.raises(RuntimeError, match="Claude execution failed"):
                adapter.execute({"prompt": "test"})

    def test_execute_with_system_prompt(self):
        """Test execute with system prompt."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        mock_content_block = Mock()
        mock_content_block.text = "Response"
        
        mock_response = Mock()
        mock_response.content = [mock_content_block]
        mock_response.usage = Mock(input_tokens=10, output_tokens=5)
        mock_response.stop_reason = "end_turn"
        
        mock_client = Mock()
        mock_client.messages.create.return_value = mock_response
        
        with patch.object(adapter, '_get_client', return_value=mock_client):
            adapter.execute({
                "prompt": "Hello",
                "system": "You are a helpful assistant.",
            })
            
            # Verify system prompt was passed
            call_kwargs = mock_client.messages.create.call_args[1]
            assert "system" in call_kwargs
            assert call_kwargs["system"] == "You are a helpful assistant."

    def test_execute_with_temperature(self):
        """Test execute with temperature parameter."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        mock_content_block = Mock()
        mock_content_block.text = "Response"
        
        mock_response = Mock()
        mock_response.content = [mock_content_block]
        mock_response.usage = Mock(input_tokens=10, output_tokens=5)
        mock_response.stop_reason = "end_turn"
        
        mock_client = Mock()
        mock_client.messages.create.return_value = mock_response
        
        with patch.object(adapter, '_get_client', return_value=mock_client):
            adapter.execute({
                "prompt": "Hello",
                "temperature": 0.5,
            })
            
            call_kwargs = mock_client.messages.create.call_args[1]
            assert "temperature" in call_kwargs
            assert call_kwargs["temperature"] == 0.5


class TestQuery:
    """Tests for query convenience method."""

    def test_query_calls_execute(self):
        """Test that query calls execute internally."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        with patch.object(adapter, 'execute') as mock_execute:
            mock_execute.return_value = {"output": "response"}
            
            result = adapter.query("Hello")
            
            mock_execute.assert_called_once()
            call_args = mock_execute.call_args[0][0]
            assert call_args["prompt"] == "Hello"

    def test_query_returns_output_text(self):
        """Test that query returns just the output text."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        with patch.object(adapter, 'execute') as mock_execute:
            mock_execute.return_value = {
                "output": "The answer is 42",
                "model": "claude-3-5-sonnet-latest",
                "cost": 0.001,
            }
            
            result = adapter.query("What is the answer?")
            
            assert result == "The answer is 42"

    def test_query_with_model_parameter(self):
        """Test query with explicit model parameter."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        with patch.object(adapter, 'execute') as mock_execute:
            mock_execute.return_value = {"output": "response"}
            
            adapter.query("Hello", model="claude-3-opus-latest")
            
            call_args = mock_execute.call_args[0][0]
            assert call_args["model"] == "claude-3-opus-latest"


class TestCostCalculation:
    """Tests for internal cost calculation."""

    def test_calculate_cost_basic(self):
        """Test basic cost calculation."""
        adapter = ClaudeAdapter(api_key="test-key")
        model_config = CLAUDE_MODELS["claude-3-5-sonnet-latest"]
        
        cost = adapter._calculate_cost(model_config, 1000, 1000)
        
        expected = (1000 / 1000) * model_config.cost_per_1k_input + \
                   (1000 / 1000) * model_config.cost_per_1k_output
        assert abs(cost - expected) < 0.0001

    def test_calculate_cost_zero_tokens(self):
        """Test cost calculation with zero tokens."""
        adapter = ClaudeAdapter(api_key="test-key")
        model_config = CLAUDE_MODELS["claude-3-5-sonnet-latest"]
        
        cost = adapter._calculate_cost(model_config, 0, 0)
        assert cost == 0.0

    def test_calculate_cost_asymmetric_tokens(self):
        """Test cost calculation with different input/output tokens."""
        adapter = ClaudeAdapter(api_key="test-key")
        model_config = CLAUDE_MODELS["claude-3-5-sonnet-latest"]
        
        # More output than input
        cost = adapter._calculate_cost(model_config, 100, 1000)
        
        input_cost = (100 / 1000) * model_config.cost_per_1k_input
        output_cost = (1000 / 1000) * model_config.cost_per_1k_output
        expected = input_cost + output_cost
        
        assert abs(cost - expected) < 0.0001


class TestModelResolution:
    """Tests for model name resolution."""

    def test_alias_resolution_claude_haiku(self):
        """Test that claude-haiku resolves to claude-3-5-haiku-latest."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        estimate = adapter.estimate_cost({"prompt": "test", "model": "claude-haiku"})
        assert estimate["model"] == "claude-3-5-haiku-latest"

    def test_alias_resolution_claude_sonnet(self):
        """Test that claude-sonnet resolves to claude-3-5-sonnet-latest."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        estimate = adapter.estimate_cost({"prompt": "test", "model": "claude-sonnet"})
        assert estimate["model"] == "claude-3-5-sonnet-latest"

    def test_alias_resolution_claude_opus(self):
        """Test that claude-opus resolves to claude-3-opus-latest."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        estimate = adapter.estimate_cost({"prompt": "test", "model": "claude-opus"})
        assert estimate["model"] == "claude-3-opus-latest"


class TestStreaming:
    """Tests for streaming functionality."""

    def test_execute_with_stream_flag(self):
        """Test execute with stream=True flag."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        # Create mock streaming context manager
        mock_stream = MagicMock()
        mock_events = [
            Mock(type='message_start', message=Mock(usage=Mock(input_tokens=10))),
            Mock(type='content_block_delta', delta=Mock(text="Hello ")),
            Mock(type='content_block_delta', delta=Mock(text="world")),
            Mock(type='message_delta', usage=Mock(output_tokens=5), delta=Mock(stop_reason="end_turn")),
        ]
        mock_stream.__enter__.return_value = iter(mock_events)
        mock_stream.__exit__ = Mock(return_value=False)
        
        mock_client = Mock()
        mock_client.messages.stream.return_value = mock_stream
        
        with patch.object(adapter, '_get_client', return_value=mock_client):
            result = adapter.execute({
                "prompt": "Hello",
                "stream": True,
            })
            
            assert "output" in result
            assert "Hello world" in result["output"]


class TestMaxTokens:
    """Tests for max_tokens handling."""

    def test_default_max_tokens(self):
        """Test that default max_tokens is 4096."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        mock_content_block = Mock()
        mock_content_block.text = "Response"
        
        mock_response = Mock()
        mock_response.content = [mock_content_block]
        mock_response.usage = Mock(input_tokens=10, output_tokens=5)
        mock_response.stop_reason = "end_turn"
        
        mock_client = Mock()
        mock_client.messages.create.return_value = mock_response
        
        with patch.object(adapter, '_get_client', return_value=mock_client):
            adapter.execute({"prompt": "Hello"})
            
            call_kwargs = mock_client.messages.create.call_args[1]
            assert call_kwargs["max_tokens"] == 4096

    def test_custom_max_tokens(self):
        """Test custom max_tokens parameter."""
        adapter = ClaudeAdapter(api_key="test-key")
        
        mock_content_block = Mock()
        mock_content_block.text = "Response"
        
        mock_response = Mock()
        mock_response.content = [mock_content_block]
        mock_response.usage = Mock(input_tokens=10, output_tokens=5)
        mock_response.stop_reason = "end_turn"
        
        mock_client = Mock()
        mock_client.messages.create.return_value = mock_response
        
        with patch.object(adapter, '_get_client', return_value=mock_client):
            adapter.execute({
                "prompt": "Hello",
                "max_tokens": 8192,
            })
            
            call_kwargs = mock_client.messages.create.call_args[1]
            assert call_kwargs["max_tokens"] == 8192


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
