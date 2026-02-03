"""
Cerebras client for Mayor LLM calls.

Provides a thin wrapper around the Cerebras Cloud SDK optimized for Mayor's
tool-use workflow. Uses llama-3.3-70b for high quality at ultra-fast speeds.

Note: Cerebras doesn't support native function calling, so we simulate it
with structured prompts and JSON parsing.
"""

import json
import logging
import os
import time
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

CEREBRAS_API_KEY = os.environ.get("CEREBRAS_API_KEY")
DEFAULT_MODEL = "llama-3.3-70b"  # Fast, high quality

# Retry configuration
MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 1.0


@dataclass
class ToolCall:
    """Represents a tool call extracted from LLM response."""

    name: str
    arguments: dict


@dataclass
class CompletionResult:
    """Result from a completion request."""

    content: str
    tool_calls: list[ToolCall]
    input_tokens: int
    output_tokens: int
    latency_ms: int
    model: str


class MayorCerebrasClient:
    """
    Cerebras client for Mayor.

    Handles LLM calls with simulated tool use (Cerebras doesn't have native
    function calling, so we use structured prompts).
    """

    def __init__(self, model: str = DEFAULT_MODEL, api_key: str = None):
        """
        Initialize the Cerebras client.

        Args:
            model: Model to use (default: llama-3.3-70b)
            api_key: API key (defaults to CEREBRAS_API_KEY env var)
        """
        self.model = model
        self.api_key = api_key or CEREBRAS_API_KEY
        self._client = None

        if not self.api_key:
            raise ValueError("CEREBRAS_API_KEY not set")

    def _get_client(self):
        """Get or create the Cerebras client (lazy init)."""
        if self._client is None:
            from cerebras.cloud.sdk import Cerebras

            self._client = Cerebras(api_key=self.api_key)
        return self._client

    def _build_tool_prompt(self, tools: list[dict]) -> str:
        """
        Build a prompt section describing available tools.

        Since Cerebras doesn't support native function calling, we describe
        tools in the prompt and expect JSON responses.
        """
        if not tools:
            return ""

        tool_descriptions = []
        for tool in tools:
            name = tool.get("name", "unknown")
            desc = tool.get("description", "")
            schema = tool.get("input_schema", {})
            properties = schema.get("properties", {})
            required = schema.get("required", [])

            params = []
            for prop_name, prop_info in properties.items():
                req_marker = " (required)" if prop_name in required else ""
                prop_type = prop_info.get("type", "string")
                prop_desc = prop_info.get("description", "")
                enum = prop_info.get("enum")
                if enum:
                    prop_type = f"enum[{', '.join(enum)}]"
                params.append(f"    - {prop_name}: {prop_type}{req_marker} - {prop_desc}")

            tool_descriptions.append(f"""
Tool: {name}
Description: {desc}
Parameters:
{chr(10).join(params)}""")

        return f"""
## Available Tools

You have access to the following tools. To use a tool, respond with a JSON block:

```json
{{"tool": "tool_name", "arguments": {{"param1": "value1"}}}}
```

{chr(10).join(tool_descriptions)}

If you want to respond without using a tool, just write your response normally.
"""

    def _extract_tool_calls(self, content: str) -> tuple[str, list[ToolCall]]:
        """
        Extract tool calls from the response content.

        Returns:
            Tuple of (cleaned content, list of tool calls)
        """
        tool_calls = []

        # Look for JSON blocks
        import re

        json_pattern = r"```json\s*(\{.*?\})\s*```"
        matches = re.findall(json_pattern, content, re.DOTALL)

        for match in matches:
            try:
                data = json.loads(match)
                if "tool" in data and "arguments" in data:
                    tool_calls.append(
                        ToolCall(name=data["tool"], arguments=data["arguments"])
                    )
            except json.JSONDecodeError:
                continue

        # Also check for bare JSON objects (without code blocks)
        try:
            data = json.loads(content.strip())
            if "tool" in data and "arguments" in data:
                tool_calls.append(
                    ToolCall(name=data["tool"], arguments=data["arguments"])
                )
        except json.JSONDecodeError:
            pass

        # Clean content by removing tool call JSON
        cleaned = re.sub(json_pattern, "", content).strip()

        return cleaned, tool_calls

    def complete(
        self,
        system: str,
        messages: list[dict],
        tools: Optional[list[dict]] = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> CompletionResult:
        """
        Complete a conversation with optional tool use.

        Args:
            system: System prompt
            messages: Conversation messages [{"role": "user/assistant", "content": "..."}]
            tools: Optional list of tool definitions
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature

        Returns:
            CompletionResult with content, tool calls, and metadata
        """
        client = self._get_client()

        # Build the full system prompt with tool descriptions
        full_system = system
        if tools:
            full_system += self._build_tool_prompt(tools)

        # Build messages array
        api_messages = [{"role": "system", "content": full_system}]
        api_messages.extend(messages)

        # Retry loop
        last_error = None
        for attempt in range(MAX_RETRIES):
            try:
                start_time = time.time()

                completion = client.chat.completions.create(
                    messages=api_messages,
                    model=self.model,
                    max_completion_tokens=max_tokens,
                    temperature=temperature,
                    top_p=1,
                )

                latency_ms = int((time.time() - start_time) * 1000)

                content = (
                    completion.choices[0].message.content if completion.choices else ""
                )
                input_tokens = completion.usage.prompt_tokens if completion.usage else 0
                output_tokens = (
                    completion.usage.completion_tokens if completion.usage else 0
                )

                # Extract any tool calls from the response
                cleaned_content, tool_calls = self._extract_tool_calls(content)

                logger.info(
                    f"Cerebras completion: {input_tokens} in, {output_tokens} out, "
                    f"{latency_ms}ms, {len(tool_calls)} tool calls"
                )

                return CompletionResult(
                    content=cleaned_content,
                    tool_calls=tool_calls,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    latency_ms=latency_ms,
                    model=self.model,
                )

            except Exception as e:
                last_error = e
                logger.warning(
                    f"Cerebras request failed (attempt {attempt + 1}/{MAX_RETRIES}): {e}"
                )
                if attempt < MAX_RETRIES - 1:
                    time.sleep(RETRY_DELAY_SECONDS * (attempt + 1))

        raise RuntimeError(f"Cerebras request failed after {MAX_RETRIES} attempts: {last_error}")

    def health_check(self) -> bool:
        """
        Check if Cerebras is available.

        Returns:
            True if healthy, False otherwise
        """
        try:
            result = self.complete(
                system="You are a test assistant.",
                messages=[{"role": "user", "content": "Say 'ok'"}],
                max_tokens=10,
            )
            return len(result.content) > 0
        except Exception as e:
            logger.error(f"Cerebras health check failed: {e}")
            return False
