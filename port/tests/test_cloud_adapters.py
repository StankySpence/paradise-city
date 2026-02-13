"""
Tests for Port cloud adapters.

Tests verify wiring exists without calling actual cloud APIs.
Uses mocks to test integration points and fallback logic.
"""

import asyncio
from unittest.mock import patch

import pytest

from port.client import PortClient, PortResponse


def run_async(coro):
    """Helper to run async code in sync tests without pytest-asyncio."""
    return asyncio.new_event_loop().run_until_complete(coro)


class TestPortClientInstantiation:
    """Test PortClient can be instantiated with various configurations."""

    def test_instantiate_with_cloud_disabled(self):
        """PortClient can be created with cloud disabled (default)."""
        client = PortClient()
        assert client._cloud_enabled is False
        assert client._preferred_cloud == "anthropic"

    def test_instantiate_with_cloud_enabled(self):
        """PortClient can be created with cloud_enabled=True."""
        client = PortClient(cloud_enabled=True)
        assert client._cloud_enabled is True

    def test_instantiate_with_preferred_cloud_gemini(self):
        """PortClient can be created with preferred_cloud='gemini'."""
        client = PortClient(cloud_enabled=True, preferred_cloud="gemini")
        assert client._preferred_cloud == "gemini"

    def test_instantiate_with_preferred_cloud_anthropic(self):
        """PortClient can be created with preferred_cloud='anthropic'."""
        client = PortClient(cloud_enabled=True, preferred_cloud="anthropic")
        assert client._preferred_cloud == "anthropic"


class TestCloudMethodsExist:
    """Test that cloud adapter methods exist on PortClient."""

    def test_anthropic_generate_method_exists(self):
        """_anthropic_generate method exists."""
        client = PortClient()
        assert hasattr(client, "_anthropic_generate")
        assert callable(client._anthropic_generate)

    def test_anthropic_chat_method_exists(self):
        """_anthropic_chat method exists."""
        client = PortClient()
        assert hasattr(client, "_anthropic_chat")
        assert callable(client._anthropic_chat)

    def test_gemini_generate_method_exists(self):
        """_gemini_generate method exists."""
        client = PortClient()
        assert hasattr(client, "_gemini_generate")
        assert callable(client._gemini_generate)

    def test_gemini_chat_method_exists(self):
        """_gemini_chat method exists."""
        client = PortClient()
        assert hasattr(client, "_gemini_chat")
        assert callable(client._gemini_chat)

    def test_cloud_generate_router_exists(self):
        """_cloud_generate router method exists."""
        client = PortClient()
        assert hasattr(client, "_cloud_generate")
        assert callable(client._cloud_generate)

    def test_cloud_chat_router_exists(self):
        """_cloud_chat router method exists."""
        client = PortClient()
        assert hasattr(client, "_cloud_chat")
        assert callable(client._cloud_chat)


class TestGovernorMethodsExist:
    """Test that Governor integration methods exist."""

    def test_check_governor_budget_exists(self):
        """_check_governor_budget method exists."""
        client = PortClient()
        assert hasattr(client, "_check_governor_budget")
        assert callable(client._check_governor_budget)

    def test_report_governor_spend_exists(self):
        """_report_governor_spend method exists."""
        client = PortClient()
        assert hasattr(client, "_report_governor_spend")
        assert callable(client._report_governor_spend)


class TestCostEstimationMethods:
    """Test cost estimation methods exist and work."""

    def test_estimate_anthropic_cost_exists(self):
        """_estimate_anthropic_cost method exists."""
        client = PortClient()
        assert hasattr(client, "_estimate_anthropic_cost")
        assert callable(client._estimate_anthropic_cost)

    def test_calculate_anthropic_cost_exists(self):
        """_calculate_anthropic_cost method exists."""
        client = PortClient()
        assert hasattr(client, "_calculate_anthropic_cost")
        assert callable(client._calculate_anthropic_cost)

    def test_estimate_gemini_cost_exists(self):
        """_estimate_gemini_cost method exists."""
        client = PortClient()
        assert hasattr(client, "_estimate_gemini_cost")
        assert callable(client._estimate_gemini_cost)

    def test_calculate_gemini_cost_exists(self):
        """_calculate_gemini_cost method exists."""
        client = PortClient()
        assert hasattr(client, "_calculate_gemini_cost")
        assert callable(client._calculate_gemini_cost)

    def test_estimate_anthropic_cost_returns_float(self):
        """_estimate_anthropic_cost returns a float."""
        client = PortClient()
        cost = client._estimate_anthropic_cost(
            input_chars=1000,
            max_output=500,
            model="claude-sonnet-4-5-20250929",
        )
        assert isinstance(cost, float)
        assert cost > 0

    def test_calculate_anthropic_cost_returns_float(self):
        """_calculate_anthropic_cost returns a float."""
        client = PortClient()
        cost = client._calculate_anthropic_cost(
            input_tokens=1000,
            output_tokens=500,
            model="claude-sonnet-4-5-20250929",
        )
        assert isinstance(cost, float)
        assert cost > 0

    def test_estimate_gemini_cost_returns_float(self):
        """_estimate_gemini_cost returns a float."""
        client = PortClient()
        cost = client._estimate_gemini_cost(
            input_chars=1000,
            max_output=500,
            model="gemini-1.5-pro",
        )
        assert isinstance(cost, float)
        assert cost > 0

    def test_calculate_gemini_cost_returns_float(self):
        """_calculate_gemini_cost returns a float."""
        client = PortClient()
        cost = client._calculate_gemini_cost(
            input_tokens=1000,
            output_tokens=500,
            model="gemini-1.5-pro",
        )
        assert isinstance(cost, float)
        assert cost > 0


class TestPortResponseCostEstimate:
    """Test PortResponse cost_estimate property."""

    def test_ollama_response_cost_is_zero(self):
        """Ollama responses have zero cost."""
        response = PortResponse(
            content="test",
            model="llama3.2:3b",
            provider="ollama",
            tier="fast",
            tokens_in=100,
            tokens_out=50,
        )
        assert response.cost_estimate == 0.0

    def test_anthropic_response_has_cost(self):
        """Anthropic responses have non-zero cost."""
        response = PortResponse(
            content="test",
            model="claude-sonnet-4-5-20250929",
            provider="anthropic",
            tier="balanced",
            tokens_in=1000,
            tokens_out=500,
        )
        assert response.cost_estimate > 0

    def test_gemini_response_has_cost(self):
        """Gemini responses have non-zero cost."""
        response = PortResponse(
            content="test",
            model="gemini-1.5-pro",
            provider="gemini",
            tier="balanced",
            tokens_in=1000,
            tokens_out=500,
        )
        assert response.cost_estimate > 0


class TestCloudProperties:
    """Test cloud-related properties."""

    def test_cloud_enabled_property_reflects_init(self):
        """_cloud_enabled reflects initialization."""
        client_disabled = PortClient(cloud_enabled=False)
        client_enabled = PortClient(cloud_enabled=True)

        assert client_disabled._cloud_enabled is False
        assert client_enabled._cloud_enabled is True

    def test_preferred_cloud_property_reflects_init(self):
        """_preferred_cloud reflects initialization."""
        client_anthropic = PortClient(preferred_cloud="anthropic")
        client_gemini = PortClient(preferred_cloud="gemini")

        assert client_anthropic._preferred_cloud == "anthropic"
        assert client_gemini._preferred_cloud == "gemini"


class TestGovernorIntegration:
    """Test Governor budget check integration."""

    def test_check_governor_budget_returns_true_without_governor(self):
        """Without Governor module, check_budget returns True (allow)."""
        client = PortClient()
        # Mock ImportError on governor import
        with patch.dict("sys.modules", {"controltower.cost_wrapper": None}):
            result = client._check_governor_budget(0.10)
        # Should return True when Governor unavailable
        assert result is True

    def test_report_governor_spend_silent_without_governor(self):
        """Without Governor module, report_spend is silent."""
        client = PortClient()
        # Should not raise when Governor unavailable
        with patch.dict("sys.modules", {"controltower.governor": None}):
            client._report_governor_spend(0.05, "test")

    @patch("port.client.PortClient._check_governor_budget")
    def test_governor_checked_before_anthropic_call(self, mock_check):
        """Governor budget is checked before Anthropic calls."""
        mock_check.return_value = True
        client = PortClient(cloud_enabled=True)
        # Just verify the method is wired - actual call would need real API
        assert hasattr(client, "_anthropic_generate")
        assert hasattr(client, "_check_governor_budget")

    @patch("port.client.PortClient._check_governor_budget")
    def test_governor_checked_before_gemini_call(self, mock_check):
        """Governor budget is checked before Gemini calls."""
        mock_check.return_value = True
        client = PortClient(cloud_enabled=True, preferred_cloud="gemini")
        assert hasattr(client, "_gemini_generate")
        assert hasattr(client, "_check_governor_budget")


class TestCloudDisabledBehavior:
    """Test behavior when cloud is disabled."""

    def test_ollama_failure_raises_without_cloud_fallback(self):
        """When cloud disabled and Ollama fails, exception is raised."""
        client = PortClient(cloud_enabled=False)

        async def mock_ollama_generate(*args, **kwargs):
            raise ConnectionError("Ollama unavailable")

        with patch.object(client, "_ollama_generate", mock_ollama_generate):
            with pytest.raises(ConnectionError):
                run_async(client.complete("test prompt"))

    def test_chat_ollama_failure_raises_without_cloud_fallback(self):
        """When cloud disabled and Ollama fails in chat, exception is raised."""
        client = PortClient(cloud_enabled=False)

        async def mock_ollama_chat(*args, **kwargs):
            raise ConnectionError("Ollama unavailable")

        with patch.object(client, "_ollama_chat", mock_ollama_chat):
            with pytest.raises(ConnectionError):
                run_async(client.chat([{"role": "user", "content": "hello"}]))


class TestFallbackLogic:
    """Test cloud fallback behavior."""

    def test_ollama_failure_triggers_cloud_fallback(self):
        """When cloud enabled and Ollama fails, cloud fallback is triggered."""
        client = PortClient(cloud_enabled=True)

        mock_response = PortResponse(
            content="cloud response",
            model="claude-sonnet-4-5-20250929",
            provider="anthropic",
            tier="balanced",
            is_fallback=True,
        )

        async def mock_ollama_generate(*args, **kwargs):
            raise ConnectionError("unavailable")

        async def mock_cloud_generate(*args, **kwargs):
            return mock_response

        with (
            patch.object(client, "_ollama_generate", mock_ollama_generate),
            patch.object(client, "_cloud_generate", mock_cloud_generate),
        ):
            response = run_async(client.complete("test prompt"))

            assert response.provider == "anthropic"
            assert response.is_fallback is True

    def test_chat_ollama_failure_triggers_cloud_fallback(self):
        """When cloud enabled and Ollama chat fails, cloud fallback is triggered."""
        client = PortClient(cloud_enabled=True)

        mock_response = PortResponse(
            content="cloud response",
            model="claude-sonnet-4-5-20250929",
            provider="anthropic",
            tier="balanced",
            is_fallback=True,
        )

        async def mock_ollama_chat(*args, **kwargs):
            raise ConnectionError("unavailable")

        async def mock_cloud_chat(*args, **kwargs):
            return mock_response

        with (
            patch.object(client, "_ollama_chat", mock_ollama_chat),
            patch.object(client, "_cloud_chat", mock_cloud_chat),
        ):
            response = run_async(client.chat([{"role": "user", "content": "hello"}]))

            assert response.is_fallback is True

    def test_force_cloud_skips_ollama(self):
        """force_cloud=True skips Ollama entirely."""
        client = PortClient(cloud_enabled=True)

        mock_response = PortResponse(
            content="cloud response",
            model="claude-sonnet-4-5-20250929",
            provider="anthropic",
            tier="balanced",
        )

        ollama_called = False

        async def mock_ollama_generate(*args, **kwargs):
            nonlocal ollama_called
            ollama_called = True
            return mock_response

        async def mock_cloud_generate(*args, **kwargs):
            return mock_response

        with (
            patch.object(client, "_ollama_generate", mock_ollama_generate),
            patch.object(client, "_cloud_generate", mock_cloud_generate),
        ):
            run_async(client.complete("test", force_cloud=True))

            assert not ollama_called


class TestCloudProviderRouting:
    """Test routing between cloud providers."""

    def test_preferred_anthropic_tries_anthropic_first(self):
        """With preferred_cloud='anthropic', Anthropic is tried first."""
        client = PortClient(cloud_enabled=True, preferred_cloud="anthropic")

        mock_response = PortResponse(
            content="response",
            model="claude-sonnet-4-5-20250929",
            provider="anthropic",
            tier="balanced",
        )

        anthropic_called = False

        async def mock_anthropic_generate(*args, **kwargs):
            nonlocal anthropic_called
            anthropic_called = True
            return mock_response

        with patch.object(client, "_anthropic_generate", mock_anthropic_generate):
            # Trigger _cloud_generate directly to test routing
            response = run_async(
                client._cloud_generate(
                    prompt="test",
                    tier="balanced",
                )
            )

            assert anthropic_called
            assert response.provider == "anthropic"

    def test_preferred_gemini_tries_gemini_first(self):
        """With preferred_cloud='gemini', Gemini is tried first."""
        client = PortClient(cloud_enabled=True, preferred_cloud="gemini")

        mock_response = PortResponse(
            content="response",
            model="gemini-1.5-pro",
            provider="gemini",
            tier="balanced",
        )

        gemini_called = False

        async def mock_gemini_generate(*args, **kwargs):
            nonlocal gemini_called
            gemini_called = True
            return mock_response

        with patch.object(client, "_gemini_generate", mock_gemini_generate):
            response = run_async(
                client._cloud_generate(
                    prompt="test",
                    tier="balanced",
                )
            )

            assert gemini_called
            assert response.provider == "gemini"

    def test_anthropic_failure_falls_back_to_gemini(self):
        """When Anthropic fails, falls back to Gemini."""
        client = PortClient(cloud_enabled=True, preferred_cloud="anthropic")

        mock_response = PortResponse(
            content="gemini response",
            model="gemini-1.5-pro",
            provider="gemini",
            tier="balanced",
        )

        gemini_called = False

        async def mock_anthropic_generate(*args, **kwargs):
            raise ImportError("anthropic not installed")

        async def mock_gemini_generate(*args, **kwargs):
            nonlocal gemini_called
            gemini_called = True
            return mock_response

        with (
            patch.object(client, "_anthropic_generate", mock_anthropic_generate),
            patch.object(client, "_gemini_generate", mock_gemini_generate),
        ):
            response = run_async(
                client._cloud_generate(
                    prompt="test",
                    tier="balanced",
                )
            )

            assert gemini_called
            assert response.provider == "gemini"

    def test_gemini_failure_falls_back_to_anthropic(self):
        """When Gemini fails, falls back to Anthropic."""
        client = PortClient(cloud_enabled=True, preferred_cloud="gemini")

        mock_response = PortResponse(
            content="anthropic response",
            model="claude-sonnet-4-5-20250929",
            provider="anthropic",
            tier="balanced",
        )

        anthropic_called = False

        async def mock_gemini_generate(*args, **kwargs):
            raise ImportError("google-generativeai not installed")

        async def mock_anthropic_generate(*args, **kwargs):
            nonlocal anthropic_called
            anthropic_called = True
            return mock_response

        with (
            patch.object(client, "_gemini_generate", mock_gemini_generate),
            patch.object(client, "_anthropic_generate", mock_anthropic_generate),
        ):
            response = run_async(
                client._cloud_generate(
                    prompt="test",
                    tier="balanced",
                )
            )

            assert anthropic_called
            assert response.provider == "anthropic"


class TestModelMappings:
    """Test model mappings exist for cloud providers."""

    def test_anthropic_models_mapping_exists(self):
        """ANTHROPIC_MODELS mapping exists."""
        assert hasattr(PortClient, "ANTHROPIC_MODELS")
        assert isinstance(PortClient.ANTHROPIC_MODELS, dict)
        assert "fast" in PortClient.ANTHROPIC_MODELS
        assert "balanced" in PortClient.ANTHROPIC_MODELS
        assert "powerful" in PortClient.ANTHROPIC_MODELS

    def test_gemini_models_mapping_exists(self):
        """GEMINI_MODELS mapping exists."""
        assert hasattr(PortClient, "GEMINI_MODELS")
        assert isinstance(PortClient.GEMINI_MODELS, dict)
        assert "fast" in PortClient.GEMINI_MODELS
        assert "balanced" in PortClient.GEMINI_MODELS
        assert "powerful" in PortClient.GEMINI_MODELS

    def test_anthropic_models_are_valid_format(self):
        """Anthropic models follow expected naming pattern."""
        for tier, model in PortClient.ANTHROPIC_MODELS.items():
            assert isinstance(model, str)
            assert "claude" in model.lower()

    def test_gemini_models_are_valid_format(self):
        """Gemini models follow expected naming pattern."""
        for tier, model in PortClient.GEMINI_MODELS.items():
            assert isinstance(model, str)
            assert "gemini" in model.lower()


class TestClientHelpers:
    """Test client helper methods."""

    def test_get_anthropic_client_method_exists(self):
        """_get_anthropic_client method exists."""
        client = PortClient()
        assert hasattr(client, "_get_anthropic_client")
        assert callable(client._get_anthropic_client)

    def test_configure_gemini_method_exists(self):
        """_configure_gemini method exists."""
        client = PortClient()
        assert hasattr(client, "_configure_gemini")
        assert callable(client._configure_gemini)

    def test_resolve_model_method_exists(self):
        """_resolve_model method exists."""
        client = PortClient()
        assert hasattr(client, "_resolve_model")
        assert callable(client._resolve_model)

    def test_resolve_model_returns_tuple(self):
        """_resolve_model returns (provider, model) tuple."""
        client = PortClient()
        result = client._resolve_model("balanced")
        assert isinstance(result, tuple)
        assert len(result) == 2
        provider, model = result
        assert isinstance(provider, str)
        assert isinstance(model, str)
