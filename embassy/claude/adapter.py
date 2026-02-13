#!/usr/bin/env python3
"""
Claude Embassy Adapter - Anthropic AI model interface.

USAGE:
    python adapter.py query "what is 2+2" [--model MODEL]
    python adapter.py health
    python adapter.py models
    python adapter.py estimate --task "analyze this code"

Routes to Anthropic's Claude models for advanced reasoning tasks.

Architecture (v3.0 - Port Integration):
    Embassy -> Port -> Anthropic API

    By default, delegates to Port for:
    - Governor cost tracking
    - Tier routing (powerful tier for Claude)
    - Unified fallback handling

    Set use_port=False for direct API access.

Model Selection:
    - claude-haiku-4-5: Fast, cost-effective for simple tasks
    - claude-sonnet-4-5: Balanced performance and cost
    - claude-opus-4-6: Most capable, adaptive thinking, 1M context
"""

import argparse
import asyncio
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Generator

# Add parent paths for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "core"))
try:
    from security import audit_log
except ImportError:

    def audit_log(event: str, details: dict, level: str = "INFO"):
        pass


@dataclass
class ModelConfig:
    """Configuration for a Claude model."""

    name: str
    display_name: str
    cost_per_1k_input: float
    cost_per_1k_output: float
    max_tokens: int
    description: str


# Claude model catalog with pricing (per 1K tokens)
CLAUDE_MODELS = {
    "claude-haiku-4-5-20251001": ModelConfig(
        name="claude-haiku-4-5-20251001",
        display_name="Claude 4.5 Haiku",
        cost_per_1k_input=0.0008,
        cost_per_1k_output=0.004,
        max_tokens=200000,
        description="Fast, cost-effective for simple tasks",
    ),
    "claude-sonnet-4-5-20250929": ModelConfig(
        name="claude-sonnet-4-5-20250929",
        display_name="Claude 4.5 Sonnet",
        cost_per_1k_input=0.003,
        cost_per_1k_output=0.015,
        max_tokens=200000,
        description="Balanced performance and cost",
    ),
    "claude-opus-4-6": ModelConfig(
        name="claude-opus-4-6",
        display_name="Claude Opus 4.6",
        cost_per_1k_input=0.015,
        cost_per_1k_output=0.075,
        max_tokens=1000000,
        description="Most capable, adaptive thinking, 1M context",
    ),
    # Legacy aliases for backward compatibility
    "claude-haiku": ModelConfig(
        name="claude-haiku-4-5-20251001",
        display_name="Claude Haiku (alias)",
        cost_per_1k_input=0.0008,
        cost_per_1k_output=0.004,
        max_tokens=200000,
        description="Alias for claude-haiku-4-5-20251001",
    ),
    "claude-sonnet": ModelConfig(
        name="claude-sonnet-4-5-20250929",
        display_name="Claude Sonnet (alias)",
        cost_per_1k_input=0.003,
        cost_per_1k_output=0.015,
        max_tokens=200000,
        description="Alias for claude-sonnet-4-5-20250929",
    ),
    "claude-opus": ModelConfig(
        name="claude-opus-4-6",
        display_name="Claude Opus (alias)",
        cost_per_1k_input=0.015,
        cost_per_1k_output=0.075,
        max_tokens=1000000,
        description="Alias for claude-opus-4-6",
    ),
}


class ClaudeAdapter:
    """
    Adapter for Anthropic Claude AI models.

    Port Integration (v3.0):
        By default, delegates LLM calls to Port client which provides:
        - Governor cost tracking (cloud usage budgeting)
        - Tier routing (uses "powerful" tier for Claude)
        - Unified fallback handling

        Set use_port=False to bypass Port and call Anthropic API directly.

    Provides:
    - execute(): Run prompts through Claude (via Port or direct)
    - execute_streaming(): Stream responses (direct only)
    - get_models(): List available models
    - estimate_cost(): Estimate task cost
    - health_check(): Check API availability
    """

    def __init__(self, api_key: str = None, use_port: bool = True):
        """
        Initialize the Claude adapter.

        Args:
            api_key: Anthropic API key (uses ANTHROPIC_API_KEY env var if None)
            use_port: If True, delegate calls to Port for Governor tracking.
                     Defaults to True for cloud cost management.
        """
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        self._client = None
        self._use_port = use_port
        self._port_client = None

    def _get_port_client(self):
        """Get or create the Port client."""
        if self._port_client is None:
            from port.client import get_client

            self._port_client = get_client()
        return self._port_client

    def _get_client(self):
        """Lazy initialization of the Anthropic client."""
        if self._client is None:
            if not self.api_key:
                raise RuntimeError(
                    "Anthropic API key not configured. Set ANTHROPIC_API_KEY environment variable."
                )
            try:
                import anthropic

                self._client = anthropic.Anthropic(api_key=self.api_key)
            except ImportError:
                raise RuntimeError(
                    "anthropic package not installed. Install with: pip install anthropic"
                )
        return self._client

    def _execute_via_port(self, task: dict) -> dict:
        """
        Execute via Port client for Governor tracking.

        Port handles:
        - Cost tracking via Governor
        - Tier-based routing
        - Automatic fallbacks

        Args:
            task: Task dict with prompt, model, etc.

        Returns:
            Result dict compatible with execute() format
        """
        prompt = task.get("prompt", "")
        model_name = task.get("model", "claude-sonnet-4-5-20250929")
        max_tokens = task.get("max_tokens", 4096)
        temperature = task.get("temperature", 0.7)
        system = task.get("system")

        # Resolve model config for cost calculation
        model_config = CLAUDE_MODELS.get(model_name)
        if not model_config:
            model_config = CLAUDE_MODELS["claude-sonnet-4-5-20250929"]

        start_time = time.time()

        try:
            # Use Port client for the LLM call
            client = self._get_port_client()

            # Run async in sync context
            async def _call():
                return await client.complete(
                    prompt=prompt,
                    tier="powerful",  # Claude = powerful tier
                    system=system,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )

            # Get or create event loop
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None

            if loop and loop.is_running():
                # Already in async context - create a new thread
                import concurrent.futures

                with concurrent.futures.ThreadPoolExecutor() as pool:
                    future = pool.submit(asyncio.run, _call())
                    port_response = future.result()
            else:
                port_response = asyncio.run(_call())

            elapsed_ms = int((time.time() - start_time) * 1000)

            # Calculate cost using Claude pricing
            cost = self._calculate_cost(
                model_config,
                port_response.tokens_in,
                port_response.tokens_out,
            )

            audit_log(
                "claude_execute_via_port",
                {
                    "model": port_response.model,
                    "input_tokens": port_response.tokens_in,
                    "output_tokens": port_response.tokens_out,
                    "cost": cost,
                    "elapsed_ms": elapsed_ms,
                    "provider": port_response.provider,
                },
            )

            return {
                "output": port_response.content,
                "model": port_response.model,
                "input_tokens": port_response.tokens_in,
                "output_tokens": port_response.tokens_out,
                "cost": cost,
                "duration_ms": elapsed_ms,
                "stop_reason": "end_turn",
                "via_port": True,
            }

        except Exception as e:
            elapsed_ms = int((time.time() - start_time) * 1000)
            audit_log(
                "claude_port_error",
                {
                    "error": str(e),
                    "elapsed_ms": elapsed_ms,
                },
                level="ERROR",
            )

            # Fall back to direct API if Port fails
            if self.api_key:
                audit_log(
                    "claude_fallback_to_direct",
                    {
                        "reason": str(e),
                    },
                )
                self._use_port = False
                return self.execute(task)

            raise RuntimeError(f"Claude execution via Port failed: {e}")

    def execute(self, task: dict) -> dict:
        """
        Execute a task via Claude API (or Port if use_port=True).

        Args:
            task: Task dict with keys:
                - prompt: The prompt to send (required)
                - model: Model name (default: claude-sonnet-4-5-20250929)
                - max_tokens: Maximum output tokens (default: 4096)
                - temperature: Sampling temperature (optional)
                - system: System prompt (optional)
                - stream: Whether to stream response (optional, direct only)

        Returns:
            Result dict with keys:
                - output: Model response text
                - model: Model used
                - input_tokens: Input token count
                - output_tokens: Output token count
                - cost: Estimated cost
                - duration_ms: Execution time in milliseconds
                - stop_reason: Why generation stopped (direct only)
        """
        prompt = task.get("prompt")
        if not prompt:
            raise ValueError("Task must include 'prompt' field")

        # Use Port for LLM calls when enabled (recommended for Governor tracking)
        if self._use_port and not task.get("stream"):
            return self._execute_via_port(task)

        # Fall back to direct API for streaming or when Port is disabled
        client = self._get_client()

        model_name = task.get("model", "claude-sonnet-4-5-20250929")

        # Resolve aliases
        model_config = CLAUDE_MODELS.get(model_name)
        if model_config:
            actual_model = model_config.name
        else:
            actual_model = model_name
            model_config = CLAUDE_MODELS.get("claude-sonnet-4-5-20250929")

        max_tokens = task.get("max_tokens", 4096)

        # Build message
        messages = [{"role": "user", "content": prompt}]

        # Build kwargs
        kwargs = {
            "model": actual_model,
            "max_tokens": max_tokens,
            "messages": messages,
        }

        if "temperature" in task:
            kwargs["temperature"] = task["temperature"]
        if "system" in task:
            kwargs["system"] = task["system"]

        start_time = time.time()

        try:
            if task.get("stream"):
                # Streaming response
                output_text = ""
                input_tokens = 0
                output_tokens = 0
                stop_reason = None

                with client.messages.stream(**kwargs) as stream:
                    for event in stream:
                        if hasattr(event, "type"):
                            if event.type == "content_block_delta":
                                if hasattr(event.delta, "text"):
                                    output_text += event.delta.text
                            elif event.type == "message_delta":
                                if hasattr(event, "usage"):
                                    output_tokens = event.usage.output_tokens
                                if hasattr(event.delta, "stop_reason"):
                                    stop_reason = event.delta.stop_reason
                            elif event.type == "message_start":
                                if hasattr(event.message, "usage"):
                                    input_tokens = event.message.usage.input_tokens
            else:
                # Non-streaming response
                response = client.messages.create(**kwargs)

                output_text = ""
                for block in response.content:
                    if hasattr(block, "text"):
                        output_text += block.text

                input_tokens = response.usage.input_tokens
                output_tokens = response.usage.output_tokens
                stop_reason = response.stop_reason

            elapsed_ms = int((time.time() - start_time) * 1000)

            # Calculate cost
            cost = self._calculate_cost(model_config, input_tokens, output_tokens)

            audit_log(
                "claude_execute",
                {
                    "model": actual_model,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "cost": cost,
                    "elapsed_ms": elapsed_ms,
                },
            )

            return {
                "output": output_text,
                "model": actual_model,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cost": cost,
                "duration_ms": elapsed_ms,
                "stop_reason": stop_reason,
            }

        except Exception as e:
            elapsed_ms = int((time.time() - start_time) * 1000)
            audit_log(
                "claude_error",
                {
                    "model": actual_model,
                    "error": str(e),
                    "elapsed_ms": elapsed_ms,
                },
                level="ERROR",
            )
            raise RuntimeError(f"Claude execution failed: {e}")

    def execute_streaming(self, task: dict) -> Generator[str, None, dict]:
        """
        Execute a task with streaming response.

        Args:
            task: Task dict (same as execute())

        Yields:
            Response text chunks

        Returns:
            Final result dict (same as execute())
        """
        client = self._get_client()

        prompt = task.get("prompt")
        if not prompt:
            raise ValueError("Task must include 'prompt' field")

        model_name = task.get("model", "claude-sonnet-4-5-20250929")
        model_config = CLAUDE_MODELS.get(model_name)
        if model_config:
            actual_model = model_config.name
        else:
            actual_model = model_name
            model_config = CLAUDE_MODELS.get("claude-sonnet-4-5-20250929")

        max_tokens = task.get("max_tokens", 4096)
        messages = [{"role": "user", "content": prompt}]

        kwargs = {
            "model": actual_model,
            "max_tokens": max_tokens,
            "messages": messages,
        }

        if "temperature" in task:
            kwargs["temperature"] = task["temperature"]
        if "system" in task:
            kwargs["system"] = task["system"]

        start_time = time.time()
        output_text = ""
        input_tokens = 0
        output_tokens = 0
        stop_reason = None

        try:
            with client.messages.stream(**kwargs) as stream:
                for event in stream:
                    if hasattr(event, "type"):
                        if event.type == "content_block_delta":
                            if hasattr(event.delta, "text"):
                                chunk = event.delta.text
                                output_text += chunk
                                yield chunk
                        elif event.type == "message_delta":
                            if hasattr(event, "usage"):
                                output_tokens = event.usage.output_tokens
                            if hasattr(event.delta, "stop_reason"):
                                stop_reason = event.delta.stop_reason
                        elif event.type == "message_start":
                            if hasattr(event.message, "usage"):
                                input_tokens = event.message.usage.input_tokens

            elapsed_ms = int((time.time() - start_time) * 1000)
            cost = self._calculate_cost(model_config, input_tokens, output_tokens)

            return {
                "output": output_text,
                "model": actual_model,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cost": cost,
                "duration_ms": elapsed_ms,
                "stop_reason": stop_reason,
            }

        except Exception as e:
            raise RuntimeError(f"Claude streaming failed: {e}")

    def get_models(self) -> list[str]:
        """
        Get list of available Claude models.

        Returns:
            List of model names
        """
        # Return primary models (not aliases)
        return [
            name
            for name, config in CLAUDE_MODELS.items()
            if name == config.name  # Filter out aliases
        ]

    def estimate_cost(self, task: dict) -> dict:
        """
        Estimate cost for a task.

        Args:
            task: Task dict with 'prompt' and optional 'model'

        Returns:
            Cost estimate dict with:
                - model: Model name
                - input_tokens: Estimated input tokens
                - output_tokens: Estimated output tokens
                - cost_per_1k_input: Input cost rate
                - cost_per_1k_output: Output cost rate
                - estimated_cost: Total estimated cost
                - is_free: Whether the task is free
        """
        prompt = task.get("prompt", "")
        model_name = task.get("model", "claude-sonnet-4-5-20250929")

        model_config = CLAUDE_MODELS.get(model_name)
        if not model_config:
            model_config = CLAUDE_MODELS["claude-sonnet-4-5-20250929"]

        # Estimate tokens (Claude uses ~4 chars per token)
        input_tokens = len(prompt) // 4
        # Assume output is similar length to input
        output_tokens = input_tokens

        cost = self._calculate_cost(model_config, input_tokens, output_tokens)

        return {
            "model": model_config.name,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_per_1k_input": model_config.cost_per_1k_input,
            "cost_per_1k_output": model_config.cost_per_1k_output,
            "estimated_cost": cost,
            "is_free": False,  # Claude is never free
        }

    def health_check(self) -> dict:
        """
        Check Claude API availability.

        Returns:
            Health status dict with:
                - available: Whether API is accessible
                - api_key_configured: Whether API key is set
                - models: List of available models
                - latency_ms: API response time
                - error: Error message if unavailable
        """
        start_time = time.time()

        # Check API key
        if not self.api_key:
            return {
                "available": False,
                "api_key_configured": False,
                "models": [],
                "latency_ms": -1,
                "error": "ANTHROPIC_API_KEY not configured",
            }

        try:
            client = self._get_client()

            # Make a minimal API call to verify connectivity
            # Using a very short prompt to minimize cost
            client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=1,
                messages=[{"role": "user", "content": "hi"}],
            )

            latency_ms = int((time.time() - start_time) * 1000)

            return {
                "available": True,
                "api_key_configured": True,
                "models": self.get_models(),
                "model_count": len(self.get_models()),
                "latency_ms": latency_ms,
            }

        except Exception as e:
            latency_ms = int((time.time() - start_time) * 1000)
            error_msg = str(e)

            # Check for specific error types
            if "authentication" in error_msg.lower() or "api key" in error_msg.lower():
                return {
                    "available": False,
                    "api_key_configured": True,
                    "models": [],
                    "latency_ms": latency_ms,
                    "error": "Invalid API key",
                }

            return {
                "available": False,
                "api_key_configured": True,
                "models": [],
                "latency_ms": latency_ms,
                "error": error_msg,
            }

    def _calculate_cost(
        self,
        model_config: ModelConfig,
        input_tokens: int,
        output_tokens: int,
    ) -> float:
        """Calculate cost for token usage."""
        input_cost = (input_tokens / 1000) * model_config.cost_per_1k_input
        output_cost = (output_tokens / 1000) * model_config.cost_per_1k_output
        return round(input_cost + output_cost, 6)

    def query(self, prompt: str, model: str = None, stream: bool = False) -> str:
        """
        Simple query interface (compatible with OllamaAdapter).

        Args:
            prompt: The prompt to send
            model: Model to use (default: claude-sonnet-4-5-20250929)
            stream: Whether to stream response

        Returns:
            Model response text
        """
        result = self.execute(
            {
                "prompt": prompt,
                "model": model or "claude-sonnet-4-5-20250929",
                "stream": stream,
            }
        )
        return result["output"]

    def health(self) -> dict:
        """Alias for health_check() (compatible with OllamaAdapter)."""
        return self.health_check()


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Claude Embassy Adapter",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python adapter.py query "what is 2+2"
    python adapter.py query "analyze this code" --model claude-opus-4-6
    python adapter.py health
    python adapter.py models
    python adapter.py estimate --task "complex analysis task"
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Query command
    query_parser = subparsers.add_parser("query", help="Query Claude")
    query_parser.add_argument("prompt", help="Prompt to send")
    query_parser.add_argument(
        "--model", "-m", default="claude-sonnet-4-5-20250929", help="Model to use"
    )
    query_parser.add_argument("--stream", action="store_true", help="Stream response")
    query_parser.add_argument("--json", action="store_true", help="Output as JSON")
    query_parser.add_argument("--system", "-s", help="System prompt")

    # Health command
    subparsers.add_parser("health", help="Check Claude API health")

    # Models command
    subparsers.add_parser("models", help="List available models")

    # Estimate command
    estimate_parser = subparsers.add_parser("estimate", help="Estimate task cost")
    estimate_parser.add_argument("--task", "-t", required=True, help="Task description")
    estimate_parser.add_argument(
        "--model", "-m", default="claude-sonnet-4-5-20250929", help="Model to use"
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    adapter = ClaudeAdapter()

    if args.command == "query":
        try:
            task = {
                "prompt": args.prompt,
                "model": args.model,
                "stream": args.stream,
            }
            if args.system:
                task["system"] = args.system

            result = adapter.execute(task)
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print(result["output"])
        except RuntimeError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "health":
        health = adapter.health_check()
        print(json.dumps(health, indent=2))
        sys.exit(0 if health["available"] else 1)

    elif args.command == "models":
        models = adapter.get_models()
        for model_name in models:
            config = CLAUDE_MODELS.get(model_name)
            if config:
                print(f"{model_name}: {config.description}")
            else:
                print(model_name)

    elif args.command == "estimate":
        estimate = adapter.estimate_cost(
            {
                "prompt": args.task,
                "model": args.model,
            }
        )
        print(json.dumps(estimate, indent=2))


if __name__ == "__main__":
    main()
