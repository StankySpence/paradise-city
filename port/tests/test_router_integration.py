#!/usr/bin/env python3
"""
Integration tests for Port router.

Tests cover:
- Provider loading from config
- route() returns valid provider+model
- Sensitivity rules (e.g. restricted -> local only)
- Fallback chain on execute failure
- estimate_cost(), get_provider_status(), get_available_providers
"""

import json
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

# Ensure port parent is on path for router imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

# Import after path setup - router uses embassies.*
from port.router import (
    ModelRouter,
    ModelProvider,
    SensitivityLevel,
    ProviderConfig,
    RoutingConfig,
)


def _minimal_config(tmp_path: Path) -> Path:
    """Write minimal providers.json that router can parse."""
    cfg = {
        "routing_strategy": "cost_optimized",
        "fallback_provider": "ollama",
        "fallback_chain": ["ollama", "gemini", "claude"],
        "sensitivity_rules": {
            "public": {"allowed_providers": ["ollama", "gemini", "claude"]},
            "internal": {"allowed_providers": ["ollama", "gemini", "claude"]},
            "confidential": {"allowed_providers": ["ollama"]},
            "restricted": {"allowed_providers": ["ollama"], "audit_required": True},
        },
        "complexity_routing": {
            "low": {"preferred_models": ["llama3.2:3b"]},
            "medium": {"preferred_models": ["gemini-flash"]},
            "high": {"preferred_models": ["claude-sonnet"]},
        },
        "providers": {
            "ollama": {
                "enabled": True,
                "models": {
                    "llama3.2:3b": {"cost_per_1k": 0.0, "context_length": 8192},
                    "codellama:7b": {"cost_per_1k": 0.0, "context_length": 16384},
                },
                "privacy_safe": True,
                "supports_streaming": True,
            },
            "gemini": {
                "enabled": True,
                "models": {
                    "gemini-flash": {"cost_per_1k": 0.0001, "context_length": 32768},
                    "gemini-pro": {"cost_per_1k": 0.0005, "context_length": 32768},
                },
                "privacy_safe": False,
                "supports_streaming": True,
            },
            "claude": {
                "enabled": True,
                "models": {
                    "claude-haiku": {"cost_per_1k": 0.00025, "context_length": 200000},
                    "claude-sonnet": {"cost_per_1k": 0.003, "context_length": 200000},
                },
                "privacy_safe": False,
                "supports_streaming": True,
            },
        },
    }
    p = tmp_path / "providers.json"
    p.write_text(json.dumps(cfg))
    return p


@pytest.fixture
def router_with_mock_adapters(tmp_path):
    """ModelRouter with temp config and mocked adapters (no real API calls)."""
    config_path = _minimal_config(tmp_path)
    with patch.object(ModelRouter, "_init_providers"):
        r = ModelRouter(prefer_local=False, config_path=config_path)
    # Inject mock adapters
    mock_ollama = MagicMock()
    mock_ollama.health.return_value = {"available": True, "models": ["llama3.2:3b", "codellama:7b"]}
    mock_ollama.query.return_value = "mock ollama response"
    r.adapters[ModelProvider.OLLAMA] = mock_ollama

    mock_gemini = MagicMock()
    mock_gemini.health_check.return_value = True
    mock_gemini.execute.return_value = {"response": "mock gemini response"}
    r.adapters[ModelProvider.GEMINI] = mock_gemini

    mock_claude = MagicMock()
    mock_claude.health_check.return_value = True
    mock_claude.execute.return_value = {"response": "mock claude response"}
    r.adapters[ModelProvider.CLAUDE] = mock_claude

    return r


class TestRouterConfig:
    """Config loading and provider setup."""

    def test_load_config_from_custom_path(self, tmp_path):
        config_path = _minimal_config(tmp_path)
        with patch.object(ModelRouter, "_init_providers"):
            r = ModelRouter(config_path=config_path)
        assert r.routing_config.routing_strategy == "cost_optimized"
        assert r.routing_config.fallback_chain == ["ollama", "gemini", "claude"]
        assert "ollama" in r.routing_config.providers
        assert "gemini" in r.routing_config.providers

    def test_provider_configs_built_from_config(self, tmp_path):
        config_path = _minimal_config(tmp_path)
        with patch.object(ModelRouter, "_init_providers"):
            r = ModelRouter(config_path=config_path)
        assert ModelProvider.OLLAMA in r.provider_configs
        assert ModelProvider.GEMINI in r.provider_configs
        pc = r.provider_configs[ModelProvider.OLLAMA]
        assert "llama3.2:3b" in pc.models
        assert pc.models["llama3.2:3b"].get("cost_per_1k") == 0.0


class TestRoute:
    """route() selection logic."""

    def test_route_returns_provider_and_model(self, router_with_mock_adapters):
        r = router_with_mock_adapters
        provider, model = r.route("what is python", sensitivity="public")
        assert provider in (ModelProvider.OLLAMA, ModelProvider.GEMINI, ModelProvider.CLAUDE)
        assert isinstance(model, str)
        assert len(model) > 0

    def test_route_uses_allowed_providers_for_sensitivity(self, router_with_mock_adapters):
        r = router_with_mock_adapters
        # internal: ollama, gemini, claude allowed
        p, _ = r.route("simple task", sensitivity="internal")
        assert p in (ModelProvider.OLLAMA, ModelProvider.GEMINI, ModelProvider.CLAUDE)

    def test_route_restricted_local_only(self, router_with_mock_adapters):
        r = router_with_mock_adapters
        # restricted: only ollama allowed per config
        p, m = r.route("sensitive task", sensitivity="restricted")
        assert p == ModelProvider.OLLAMA
        assert m in ("llama3.2:3b", "codellama:7b")

    def test_route_raises_when_no_providers_available(self, tmp_path):
        config_path = _minimal_config(tmp_path)
        with patch.object(ModelRouter, "_init_providers"):
            r = ModelRouter(config_path=config_path)
        # No adapters injected
        with pytest.raises(RuntimeError, match="No providers available"):
            r.route("task", sensitivity="public")


class TestExecuteAndFallback:
    """execute() and fallback behavior."""

    def test_execute_returns_response(self, router_with_mock_adapters):
        r = router_with_mock_adapters
        out = r.execute("what is python", sensitivity="public")
        assert isinstance(out, str)
        assert "mock" in out.lower() and ("ollama" in out.lower() or "gemini" in out.lower() or "claude" in out.lower())

    def test_execute_fallback_on_primary_failure(self, router_with_mock_adapters):
        r = router_with_mock_adapters
        # Make ollama fail; gemini/claude succeed
        r.adapters[ModelProvider.OLLAMA].query.side_effect = RuntimeError("ollama down")
        out = r.execute("what is python", sensitivity="public")
        assert isinstance(out, str)
        assert "mock" in out.lower()

    def test_execute_raises_when_all_fail(self, router_with_mock_adapters):
        r = router_with_mock_adapters
        # Router uses .query for Ollama, .execute for others
        r.adapters[ModelProvider.OLLAMA].query.side_effect = RuntimeError("down")
        r.adapters[ModelProvider.GEMINI].execute.side_effect = RuntimeError("down")
        r.adapters[ModelProvider.CLAUDE].execute.side_effect = RuntimeError("down")
        with pytest.raises(RuntimeError, match="All providers failed"):
            r.execute("task", sensitivity="public")


class TestRouterHelpers:
    """estimate_cost, status, available providers."""

    def test_estimate_cost(self, router_with_mock_adapters):
        r = router_with_mock_adapters
        est = r.estimate_cost("hello world")
        assert "provider" in est
        assert "model" in est
        assert "estimated_cost" in est
        assert "input_tokens" in est
        assert "output_tokens" in est

    def test_get_available_providers(self, router_with_mock_adapters):
        r = router_with_mock_adapters
        providers = r.get_available_providers()
        assert "ollama" in providers
        assert "gemini" in providers
        assert "claude" in providers

    def test_get_provider_status(self, router_with_mock_adapters):
        r = router_with_mock_adapters
        status = r.get_provider_status()
        assert "ollama" in status
        assert "gemini" in status
        assert status["ollama"]["available"] is True
        assert "models" in status["ollama"]
