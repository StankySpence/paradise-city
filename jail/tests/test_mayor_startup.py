"""
Tests for Mayor startup and Cerebras integration.

Run with:
    PYTHONPATH=jail/containers/openclaw pytest jail/tests/test_mayor_startup.py -v
"""

import os
import sys
from unittest.mock import MagicMock, patch

import pytest

# Add the mayor package to path for testing
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "containers", "openclaw"))


class TestCerebrasClient:
    """Tests for the Cerebras client wrapper."""

    def test_import_cerebras_client(self):
        """Verify cerebras_client module can be imported."""
        from mayor.cerebras_client import MayorCerebrasClient, CompletionResult, ToolCall

        assert MayorCerebrasClient is not None
        assert CompletionResult is not None
        assert ToolCall is not None

    def test_client_requires_api_key(self):
        """Verify client raises if no API key provided."""
        from mayor import cerebras_client as mayor_cerebras

        # Module caches CEREBRAS_API_KEY at import; patch it so client sees no key
        with patch.object(mayor_cerebras, "CEREBRAS_API_KEY", None):
            with pytest.raises(ValueError, match="CEREBRAS_API_KEY"):
                mayor_cerebras.MayorCerebrasClient()

    def test_client_accepts_api_key_param(self):
        """Verify client accepts API key as parameter."""
        from mayor.cerebras_client import MayorCerebrasClient

        client = MayorCerebrasClient(api_key="test-key-12345")
        assert client.api_key == "test-key-12345"
        assert client.model == "llama-3.3-70b"

    def test_client_custom_model(self):
        """Verify client accepts custom model."""
        from mayor.cerebras_client import MayorCerebrasClient

        client = MayorCerebrasClient(api_key="test-key", model="llama-3.1-8b")
        assert client.model == "llama-3.1-8b"

    def test_tool_prompt_generation(self):
        """Verify tool prompt is generated correctly."""
        from mayor.cerebras_client import MayorCerebrasClient
        from mayor.tools import MAYOR_TOOLS

        client = MayorCerebrasClient(api_key="test-key")
        prompt = client._build_tool_prompt(MAYOR_TOOLS)

        assert "suggest_directive" in prompt
        assert "get_trust_status" in prompt
        assert "goal" in prompt
        assert "target_building" in prompt

    def test_tool_call_extraction(self):
        """Verify tool calls are extracted from response."""
        from mayor.cerebras_client import MayorCerebrasClient

        client = MayorCerebrasClient(api_key="test-key")

        # Test with JSON in code block
        content = '''I'll suggest a directive.

```json
{"tool": "suggest_directive", "arguments": {"goal": "test goal", "target_building": "factory"}}
```

Done!'''

        cleaned, tool_calls = client._extract_tool_calls(content)

        assert len(tool_calls) == 1
        assert tool_calls[0].name == "suggest_directive"
        assert tool_calls[0].arguments["goal"] == "test goal"
        assert "Done!" in cleaned

    def test_tool_call_extraction_bare_json(self):
        """Verify bare JSON tool calls are extracted."""
        from mayor.cerebras_client import MayorCerebrasClient

        client = MayorCerebrasClient(api_key="test-key")

        content = '{"tool": "get_trust_status", "arguments": {}}'
        cleaned, tool_calls = client._extract_tool_calls(content)

        assert len(tool_calls) == 1
        assert tool_calls[0].name == "get_trust_status"

    @patch("mayor.cerebras_client.MayorCerebrasClient._get_client")
    def test_complete_returns_result(self, mock_get_client):
        """Verify complete() returns proper CompletionResult."""
        from mayor.cerebras_client import MayorCerebrasClient

        # Mock the Cerebras response
        mock_client = MagicMock()
        mock_completion = MagicMock()
        mock_completion.choices = [MagicMock()]
        mock_completion.choices[0].message.content = "Hello, I am the Mayor."
        mock_completion.usage.prompt_tokens = 100
        mock_completion.usage.completion_tokens = 20
        mock_client.chat.completions.create.return_value = mock_completion
        mock_get_client.return_value = mock_client

        client = MayorCerebrasClient(api_key="test-key")
        result = client.complete(
            system="You are the Mayor.",
            messages=[{"role": "user", "content": "Hello"}],
        )

        assert result.content == "Hello, I am the Mayor."
        assert result.input_tokens == 100
        assert result.output_tokens == 20
        assert result.model == "llama-3.3-70b"
        assert result.latency_ms >= 0

    @patch("mayor.cerebras_client.MayorCerebrasClient._get_client")
    def test_health_check_success(self, mock_get_client):
        """Verify health check returns True on success."""
        from mayor.cerebras_client import MayorCerebrasClient

        mock_client = MagicMock()
        mock_completion = MagicMock()
        mock_completion.choices = [MagicMock()]
        mock_completion.choices[0].message.content = "ok"
        mock_completion.usage.prompt_tokens = 10
        mock_completion.usage.completion_tokens = 1
        mock_client.chat.completions.create.return_value = mock_completion
        mock_get_client.return_value = mock_client

        client = MayorCerebrasClient(api_key="test-key")
        assert client.health_check() is True

    @patch("mayor.cerebras_client.MayorCerebrasClient._get_client")
    def test_health_check_failure(self, mock_get_client):
        """Verify health check returns False on failure."""
        from mayor.cerebras_client import MayorCerebrasClient

        mock_get_client.side_effect = Exception("Connection failed")

        client = MayorCerebrasClient(api_key="test-key")
        assert client.health_check() is False


class TestMayorTools:
    """Tests for Mayor tool definitions."""

    def test_import_tools(self):
        """Verify tools module can be imported."""
        from mayor.tools import MAYOR_TOOLS, SUGGEST_DIRECTIVE_TOOL, GET_TRUST_STATUS_TOOL

        assert len(MAYOR_TOOLS) == 2
        assert SUGGEST_DIRECTIVE_TOOL["name"] == "suggest_directive"
        assert GET_TRUST_STATUS_TOOL["name"] == "get_trust_status"

    def test_suggest_directive_schema(self):
        """Verify suggest_directive has required fields."""
        from mayor.tools import SUGGEST_DIRECTIVE_TOOL

        schema = SUGGEST_DIRECTIVE_TOOL["input_schema"]
        assert "goal" in schema["properties"]
        assert "target_building" in schema["properties"]
        assert "goal" in schema["required"]
        assert "target_building" in schema["required"]

    def test_target_building_enum(self):
        """Verify target_building has valid Paradise City buildings."""
        from mayor.tools import SUGGEST_DIRECTIVE_TOOL

        buildings = SUGGEST_DIRECTIVE_TOOL["input_schema"]["properties"]["target_building"]["enum"]
        assert "factory" in buildings
        assert "rnd" in buildings
        assert "testtrack" in buildings


class TestMayorMainImports:
    """Tests for Mayor main module imports."""

    def test_main_imports_cerebras(self):
        """Verify main.py imports Cerebras client."""
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "main",
            os.path.join(
                os.path.dirname(__file__),
                "..",
                "containers",
                "openclaw",
                "mayor",
                "main.py",
            ),
        )

        # Read the file and check for imports
        main_path = os.path.join(
            os.path.dirname(__file__),
            "..",
            "containers",
            "openclaw",
            "mayor",
            "main.py",
        )
        with open(main_path) as f:
            content = f.read()

        assert "MayorCerebrasClient" in content
        assert "MAYOR_TOOLS" in content
        assert "cerebras_client" in content


def _cerebras_sdk_available():
    try:
        import cerebras.cloud.sdk  # noqa: F401
        return True
    except ImportError:
        return False


class TestIntegration:
    """Integration tests (require API key and Cerebras SDK)."""

    @pytest.mark.skipif(
        not os.environ.get("CEREBRAS_API_KEY"),
        reason="CEREBRAS_API_KEY not set"
    )
    @pytest.mark.skipif(
        not _cerebras_sdk_available(),
        reason="cerebras SDK not installed"
    )
    def test_real_cerebras_health_check(self):
        """Test actual Cerebras connection (requires API key)."""
        from mayor.cerebras_client import MayorCerebrasClient

        client = MayorCerebrasClient()
        assert client.health_check() is True

    @pytest.mark.skipif(
        not os.environ.get("CEREBRAS_API_KEY"),
        reason="CEREBRAS_API_KEY not set"
    )
    @pytest.mark.skipif(
        not _cerebras_sdk_available(),
        reason="cerebras SDK not installed"
    )
    def test_real_cerebras_completion(self):
        """Test actual Cerebras completion (requires API key)."""
        from mayor.cerebras_client import MayorCerebrasClient

        client = MayorCerebrasClient()
        result = client.complete(
            system="You are a helpful assistant. Respond briefly.",
            messages=[{"role": "user", "content": "What is 2+2? Answer with just the number."}],
            max_tokens=10,
        )

        assert "4" in result.content
        assert result.input_tokens > 0
        assert result.output_tokens > 0
