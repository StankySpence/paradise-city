#!/usr/bin/env python3
"""
Gemini Embassy Adapter - Google AI model interface.

USAGE:
    python adapter.py query "what is 2+2" [--model MODEL]
    python adapter.py health
    python adapter.py models
    python adapter.py estimate --task "analyze this code"

Routes to Google's Gemini models for fast, cost-effective AI tasks.

Architecture (v3.0 - Port Integration):
    Embassy -> Port -> Google AI API

    By default, delegates to Port for:
    - Governor cost tracking
    - Tier routing (balanced tier for Gemini)
    - Unified fallback handling

    Set use_port=False for direct API access.

Model Selection:
    - gemini-2.0-flash: Fast, cost-effective for most tasks
    - gemini-1.5-pro: Advanced reasoning, larger context
    - gemini-1.5-flash: Balance of speed and capability
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
import urllib.request
import urllib.error
import urllib.parse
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
    """Configuration for a Gemini model."""

    name: str
    display_name: str
    cost_per_1k_input: float
    cost_per_1k_output: float
    max_tokens: int
    description: str


# Gemini model catalog with pricing (per 1K tokens)
GEMINI_MODELS = {
    "gemini-2.0-flash": ModelConfig(
        name="gemini-2.0-flash",
        display_name="Gemini 2.0 Flash",
        cost_per_1k_input=0.0001,
        cost_per_1k_output=0.0004,
        max_tokens=1048576,
        description="Fast, cost-effective for most tasks",
    ),
    "gemini-1.5-pro": ModelConfig(
        name="gemini-1.5-pro",
        display_name="Gemini 1.5 Pro",
        cost_per_1k_input=0.00125,
        cost_per_1k_output=0.005,
        max_tokens=2097152,
        description="Advanced reasoning, larger context",
    ),
    "gemini-1.5-flash": ModelConfig(
        name="gemini-1.5-flash",
        display_name="Gemini 1.5 Flash",
        cost_per_1k_input=0.000075,
        cost_per_1k_output=0.0003,
        max_tokens=1048576,
        description="Balance of speed and capability",
    ),
    # Legacy aliases
    "gemini-flash": ModelConfig(
        name="gemini-2.0-flash",
        display_name="Gemini Flash (alias)",
        cost_per_1k_input=0.0001,
        cost_per_1k_output=0.0004,
        max_tokens=1048576,
        description="Alias for gemini-2.0-flash",
    ),
    "gemini-pro": ModelConfig(
        name="gemini-1.5-pro",
        display_name="Gemini Pro (alias)",
        cost_per_1k_input=0.00125,
        cost_per_1k_output=0.005,
        max_tokens=2097152,
        description="Alias for gemini-1.5-pro",
    ),
}


class GeminiAdapter:
    """
    Adapter for Google Gemini AI models.

    Port Integration (v3.0):
        By default, delegates LLM calls to Port client which provides:
        - Governor cost tracking (cloud usage budgeting)
        - Tier routing (uses "balanced" tier for Gemini)
        - Unified fallback handling

        Set use_port=False to bypass Port and call Google AI API directly.

    Provides:
    - execute(): Run prompts through Gemini (via Port or direct)
    - execute_streaming(): Stream responses (direct only)
    - get_models(): List available models
    - estimate_cost(): Estimate task cost
    - health_check(): Check API availability
    """

    def __init__(self, api_key: str = None, use_port: bool = True):
        """
        Initialize the Gemini adapter.

        Args:
            api_key: Google AI API key (uses GEMINI_API_KEY or GOOGLE_API_KEY env var if None)
            use_port: If True, delegate calls to Port for Governor tracking.
                     Defaults to True for cloud cost management.
        """
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        self._client = None
        self._genai = None
        self._use_port = use_port
        self._port_client = None
        self._base_url = "https://generativelanguage.googleapis.com/v1beta/models"

    def _get_port_client(self):
        """Get or create the Port client."""
        if self._port_client is None:
            from port.client import get_client

            self._port_client = get_client()
        return self._port_client

    def _get_client(self):
        """
        Lazy initialization of the Gemini client.

        Returns True if client is ready (API key configured).
        """
        if self._client is None:
            if not self.api_key:
                raise RuntimeError(
                    "Gemini API key not configured. Set GEMINI_API_KEY or GOOGLE_API_KEY environment variable."
                )
            self._client = True  # Mark as initialized
        return self._client

    def _make_request(self, model: str, prompt: str, generation_config: dict = None) -> dict:
        """
        Make HTTP request to Gemini API using urllib.

        Args:
            model: Model name (e.g., "gemini-2.0-flash")
            prompt: Text prompt
            generation_config: Optional generation parameters

        Returns:
            API response dict

        Raises:
            RuntimeError: If API call fails
        """
        if not self.api_key:
            raise RuntimeError(
                "Gemini API key not configured. Set GEMINI_API_KEY or GOOGLE_API_KEY environment variable."
            )

        url = f"{self._base_url}/{model}:generateContent?key={self.api_key}"

        # Build request payload
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt}
                    ]
                }
            ]
        }

        if generation_config:
            payload["generationConfig"] = generation_config

        # Make HTTP request
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            url,
            data=data,
            headers={'Content-Type': 'application/json'}
        )

        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                result = json.loads(response.read().decode('utf-8'))
                return result
        except urllib.error.HTTPError as e:
            error_body = e.read().decode('utf-8') if e.fp else str(e)
            raise RuntimeError(f"Gemini API HTTP error {e.code}: {error_body}")
        except urllib.error.URLError as e:
            raise RuntimeError(f"Gemini API network error: {e.reason}")
        except json.JSONDecodeError as e:
            raise RuntimeError(f"Gemini API response parsing error: {e}")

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
        model_name = task.get("model", "gemini-2.0-flash")
        max_tokens = task.get("max_tokens", 4096)
        temperature = task.get("temperature", 0.7)

        # Resolve model config for cost calculation
        model_config = GEMINI_MODELS.get(model_name)
        if not model_config:
            model_config = GEMINI_MODELS["gemini-2.0-flash"]

        start_time = time.time()

        try:
            # Use Port client for the LLM call
            client = self._get_port_client()

            # Run async in sync context
            async def _call():
                return await client.complete(
                    prompt=prompt,
                    tier="balanced",  # Gemini = balanced tier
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

            # Calculate cost using Gemini pricing
            cost = self._calculate_cost(
                model_config,
                port_response.tokens_in,
                port_response.tokens_out,
            )

            audit_log(
                "gemini_execute_via_port",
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
                "via_port": True,
            }

        except Exception as e:
            elapsed_ms = int((time.time() - start_time) * 1000)
            audit_log(
                "gemini_port_error",
                {
                    "error": str(e),
                    "elapsed_ms": elapsed_ms,
                },
                level="ERROR",
            )

            # Fall back to direct API if Port fails
            if self.api_key:
                audit_log(
                    "gemini_fallback_to_direct",
                    {
                        "reason": str(e),
                    },
                )
                self._use_port = False
                return self.execute(task)

            raise RuntimeError(f"Gemini execution via Port failed: {e}")

    def execute(self, task: dict) -> dict:
        """
        Execute a task via Gemini API (or Port if use_port=True).

        Args:
            task: Task dict with keys:
                - prompt: The prompt to send (required)
                - model: Model name (default: gemini-2.0-flash)
                - max_tokens: Maximum output tokens (optional)
                - temperature: Sampling temperature (optional)
                - stream: Whether to stream response (optional, direct only)

        Returns:
            Result dict with keys:
                - output: Model response text
                - model: Model used
                - input_tokens: Input token count
                - output_tokens: Output token count
                - cost: Estimated cost
                - duration_ms: Execution time in milliseconds
        """
        prompt = task.get("prompt")
        if not prompt:
            raise ValueError("Task must include 'prompt' field")

        # Use Port for LLM calls when enabled (recommended for Governor tracking)
        if self._use_port and not task.get("stream"):
            return self._execute_via_port(task)

        # Check if API key is configured
        if not self.api_key:
            # Return stub response indicating API key not configured
            return {
                "output": "[Gemini API key not configured. Set GEMINI_API_KEY or GOOGLE_API_KEY environment variable.]",
                "model": task.get("model", "gemini-2.0-flash"),
                "input_tokens": 0,
                "output_tokens": 0,
                "cost": 0.0,
                "duration_ms": 0,
                "stub": True,
            }

        # Fall back to direct API for streaming or when Port is disabled
        self._get_client()

        model_name = task.get("model", "gemini-2.0-flash")

        # Resolve aliases
        model_config = GEMINI_MODELS.get(model_name)
        if model_config:
            actual_model = model_config.name
        else:
            actual_model = model_name
            model_config = GEMINI_MODELS.get("gemini-2.0-flash")

        # Build generation config
        generation_config = {}
        if "max_tokens" in task:
            generation_config["maxOutputTokens"] = task["max_tokens"]
        if "temperature" in task:
            generation_config["temperature"] = task["temperature"]

        start_time = time.time()

        try:
            # Make API request
            response = self._make_request(
                actual_model,
                prompt,
                generation_config if generation_config else None
            )

            # Extract text from response
            output_text = ""
            if "candidates" in response and len(response["candidates"]) > 0:
                candidate = response["candidates"][0]
                if "content" in candidate and "parts" in candidate["content"]:
                    for part in candidate["content"]["parts"]:
                        if "text" in part:
                            output_text += part["text"]

            elapsed_ms = int((time.time() - start_time) * 1000)

            # Get token counts from response metadata (if available)
            usage_metadata = response.get("usageMetadata", {})
            input_tokens = usage_metadata.get("promptTokenCount", len(prompt) // 4)
            output_tokens = usage_metadata.get("candidatesTokenCount", len(output_text) // 4)

            # Calculate cost
            cost = self._calculate_cost(model_config, input_tokens, output_tokens)

            audit_log(
                "gemini_execute",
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
            }

        except Exception as e:
            elapsed_ms = int((time.time() - start_time) * 1000)
            audit_log(
                "gemini_error",
                {
                    "model": actual_model,
                    "error": str(e),
                    "elapsed_ms": elapsed_ms,
                },
                level="ERROR",
            )
            raise RuntimeError(f"Gemini execution failed: {e}")

    def execute_streaming(self, task: dict) -> Generator[str, None, dict]:
        """
        Execute a task with streaming response.

        Note: Real streaming is not implemented with urllib.
        This is a simple wrapper around execute() that yields the complete response in chunks.

        Args:
            task: Task dict (same as execute())

        Yields:
            Response text chunks

        Returns:
            Final result dict (same as execute())
        """
        # Execute the full query
        result = self.execute(task)

        # Simulate streaming by yielding chunks of the response
        output_text = result["output"]
        chunk_size = 100  # Characters per chunk

        for i in range(0, len(output_text), chunk_size):
            chunk = output_text[i:i + chunk_size]
            yield chunk

        return result

    def get_models(self) -> list[str]:
        """
        Get list of available Gemini models.

        Returns:
            List of model names
        """
        # Return primary models (not aliases)
        return [
            name
            for name, config in GEMINI_MODELS.items()
            if name == config.name  # Filter out aliases
        ]

    def list_models(self) -> list[str]:
        """
        List available Gemini model names.

        Returns:
            List of model names (hardcoded list of current Gemini models)
        """
        return [
            "gemini-2.0-flash",
            "gemini-2.5-pro",
            "gemini-2.5-flash",
            "gemini-1.5-pro",
            "gemini-1.5-flash",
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
        model_name = task.get("model", "gemini-2.0-flash")

        model_config = GEMINI_MODELS.get(model_name)
        if not model_config:
            model_config = GEMINI_MODELS["gemini-2.0-flash"]

        # Estimate tokens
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
            "is_free": cost == 0.0,
        }

    def health_check(self) -> dict:
        """
        Check Gemini API availability.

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
                "error": "GEMINI_API_KEY or GOOGLE_API_KEY not configured",
            }

        try:
            # Try a simple API call to check connectivity
            # Use the models list endpoint
            url = f"https://generativelanguage.googleapis.com/v1beta/models?key={self.api_key}"

            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=10) as response:
                result = json.loads(response.read().decode('utf-8'))

            latency_ms = int((time.time() - start_time) * 1000)

            # Extract model names from response
            models = result.get("models", [])
            available_models = [
                m.get("name", "").replace("models/", "")
                for m in models
                if "generateContent" in m.get("supportedGenerationMethods", [])
            ]

            return {
                "available": True,
                "api_key_configured": True,
                "models": available_models[:10],  # Limit to first 10
                "model_count": len(available_models),
                "latency_ms": latency_ms,
            }

        except urllib.error.HTTPError as e:
            latency_ms = int((time.time() - start_time) * 1000)
            error_body = e.read().decode('utf-8') if e.fp else str(e)
            return {
                "available": False,
                "api_key_configured": True,
                "models": [],
                "latency_ms": latency_ms,
                "error": f"HTTP {e.code}: {error_body}",
            }
        except urllib.error.URLError as e:
            latency_ms = int((time.time() - start_time) * 1000)
            return {
                "available": False,
                "api_key_configured": True,
                "models": [],
                "latency_ms": latency_ms,
                "error": f"Network error: {e.reason}",
            }
        except Exception as e:
            latency_ms = int((time.time() - start_time) * 1000)
            return {
                "available": False,
                "api_key_configured": True,
                "models": [],
                "latency_ms": latency_ms,
                "error": str(e),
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

        Makes real HTTP requests to Gemini API using urllib.request.
        If API key is not configured, returns stub response.

        Args:
            prompt: The prompt to send
            model: Model to use (default: gemini-2.0-flash)
            stream: Whether to stream response (simulated with urllib)

        Returns:
            Model response text
        """
        result = self.execute(
            {
                "prompt": prompt,
                "model": model or "gemini-2.0-flash",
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
        description="Gemini Embassy Adapter",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python adapter.py query "what is 2+2"
    python adapter.py query "analyze this code" --model gemini-1.5-pro
    python adapter.py health
    python adapter.py models
    python adapter.py estimate --task "complex analysis task"
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Query command
    query_parser = subparsers.add_parser("query", help="Query Gemini")
    query_parser.add_argument("prompt", help="Prompt to send")
    query_parser.add_argument("--model", "-m", default="gemini-2.0-flash", help="Model to use")
    query_parser.add_argument("--stream", action="store_true", help="Stream response")
    query_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # Health command
    subparsers.add_parser("health", help="Check Gemini API health")

    # Models command
    subparsers.add_parser("models", help="List available models")

    # Estimate command
    estimate_parser = subparsers.add_parser("estimate", help="Estimate task cost")
    estimate_parser.add_argument("--task", "-t", required=True, help="Task description")
    estimate_parser.add_argument("--model", "-m", default="gemini-2.0-flash", help="Model to use")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    adapter = GeminiAdapter()

    if args.command == "query":
        try:
            result = adapter.execute(
                {
                    "prompt": args.prompt,
                    "model": args.model,
                    "stream": args.stream,
                }
            )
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
            config = GEMINI_MODELS.get(model_name)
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
