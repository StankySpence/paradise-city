#!/usr/bin/env python3
"""
Grok Embassy Adapter - xAI API for financial analysis.

USAGE:
    python adapter.py query "analyze this market data" [--model MODEL]
    python adapter.py health
    python adapter.py models

Grok offers 2M context window - ideal for large financial datasets.
"""

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Optional

import httpx

from embassy.base import (
    Capability,
    CostEstimate,
    EmbassyAdapter,
    ExecutionRequest,
    ExecutionResponse,
    HealthStatus,
    ModelInfo,
    ProviderCapabilities,
    ProviderType,
    StreamChunk,
)

# Security imports
try:
    from core.security import audit_log
except ImportError:

    def audit_log(event: str, details: dict, level: str = "INFO"):
        pass


@dataclass
class ModelConfig:
    """Configuration for a Grok model."""

    name: str
    context_window: int
    max_output: int
    description: str


MODEL_CATALOG = {
    "grok-4.1": ModelConfig(
        name="grok-4.1",
        context_window=2097152,  # 2M tokens
        max_output=131072,
        description="Latest Grok with 2M context window",
    ),
    "grok-4": ModelConfig(
        name="grok-4",
        context_window=131072,
        max_output=32768,
        description="Standard Grok model",
    ),
    "grok-4-mini": ModelConfig(
        name="grok-4-mini",
        context_window=131072,
        max_output=16384,
        description="Faster, lighter Grok",
    ),
}


class GrokAdapter(EmbassyAdapter):
    """
    Adapter for xAI's Grok API.

    Provides access to Grok models with massive context windows,
    ideal for financial analysis and large document processing.
    """

    provider_name = "grok"
    provider_type = ProviderType.CLOUD

    API_BASE = "https://api.x.ai/v1"
    DEFAULT_MODEL = "grok-4.1"

    def __init__(self, api_key: Optional[str] = None, use_port: bool = False):
        """
        Initialize the Grok adapter.

        Args:
            api_key: xAI API key (falls back to XAI_API_KEY env or MASTER_KEYS.env)
            use_port: If True, delegate LLM calls to Port client
        """
        super().__init__(use_port=use_port)
        self.api_key = api_key or self._load_api_key()
        self.client = httpx.Client(timeout=120.0)

    def _load_api_key(self) -> Optional[str]:
        """Load API key from environment or secrets file."""
        # Try environment first
        if key := os.environ.get("XAI_API_KEY"):
            return key

        # Try MASTER_KEYS.env
        secrets_path = Path.home() / ".secrets" / "MASTER_KEYS.env"
        if secrets_path.exists():
            for line in secrets_path.read_text().splitlines():
                line = line.strip()
                if line.startswith("XAI_API_KEY="):
                    value = line.split("=", 1)[1].strip()
                    return value.strip('"').strip("'")

        return None

    @property
    def available(self) -> bool:
        """Check if Grok API is available (key configured)."""
        return bool(self.api_key)

    @property
    def capabilities(self) -> ProviderCapabilities:
        """Return provider capabilities."""
        return ProviderCapabilities(
            streaming=True,
            tools=True,
            multimodal=False,
            batch=False,
            embeddings=False,
            max_context=2097152,  # 2M tokens for grok-4.1
            privacy_safe=False,  # Cloud provider
            offline=False,
        )

    def execute(self, request: ExecutionRequest) -> ExecutionResponse:
        """
        Execute a task and return the response.

        Args:
            request: The execution request with task and parameters

        Returns:
            ExecutionResponse with the generated content and metadata
        """
        if not self.api_key:
            raise RuntimeError("XAI_API_KEY not configured")

        model = request.model or self.DEFAULT_MODEL
        start_time = time.time()

        messages = []
        if request.metadata and request.metadata.get("system"):
            messages.append({"role": "system", "content": request.metadata["system"]})

        if request.metadata and request.metadata.get("messages"):
            messages.extend(request.metadata["messages"])
        else:
            messages.append({"role": "user", "content": request.task})

        try:
            response = self.client.post(
                f"{self.API_BASE}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": messages,
                    "max_tokens": request.max_tokens,
                    "temperature": request.temperature,
                },
            )
            response.raise_for_status()
            data = response.json()

            content = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            input_tokens = usage.get("prompt_tokens", 0)
            output_tokens = usage.get("completion_tokens", 0)

            elapsed_ms = int((time.time() - start_time) * 1000)

            # Estimate cost (Grok pricing not in MODEL_CATALOG yet)
            cost = self._calculate_cost(input_tokens, output_tokens, model)

            audit_log(
                "grok_execute",
                {
                    "model": model,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "elapsed_ms": elapsed_ms,
                    "cost": cost,
                },
            )

            return ExecutionResponse(
                content=content,
                model=model,
                provider=self.provider_name,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost=cost,
                latency_ms=elapsed_ms,
                metadata={
                    "finish_reason": data["choices"][0].get("finish_reason"),
                },
            )

        except httpx.HTTPStatusError as e:
            raise RuntimeError(f"Grok API error: {e.response.status_code} - {e.response.text}")
        except httpx.HTTPError as e:
            raise RuntimeError(f"Grok request failed: {e}")

    def query(
        self,
        prompt: str,
        model: str = None,
        system: str = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str:
        """
        Query Grok model.

        Args:
            prompt: The prompt to send
            model: Model name (default: grok-4.1)
            system: Optional system prompt
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate

        Returns:
            Model response text

        Raises:
            RuntimeError: If API call fails
        """
        if not self.api_key:
            raise RuntimeError("XAI_API_KEY not configured")

        model = model or self.DEFAULT_MODEL
        start_time = time.time()

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        try:
            response = self.client.post(
                f"{self.API_BASE}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": messages,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                },
            )
            response.raise_for_status()
            data = response.json()

            content = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})

            elapsed = time.time() - start_time
            audit_log(
                "grok_query",
                {
                    "model": model,
                    "prompt_length": len(prompt),
                    "response_length": len(content),
                    "tokens_in": usage.get("prompt_tokens", 0),
                    "tokens_out": usage.get("completion_tokens", 0),
                    "elapsed_ms": int(elapsed * 1000),
                },
            )

            return content

        except httpx.HTTPStatusError as e:
            raise RuntimeError(f"Grok API error: {e.response.status_code} - {e.response.text}")
        except httpx.HTTPError as e:
            raise RuntimeError(f"Grok request failed: {e}")

    def execute_stream(self, request: ExecutionRequest) -> Iterator[StreamChunk]:
        """
        Stream response chunks from Grok.

        Args:
            request: The execution request

        Yields:
            StreamChunk objects with partial responses
        """
        if not self.api_key:
            raise RuntimeError("XAI_API_KEY not configured")

        model = request.model or self.DEFAULT_MODEL

        messages = []
        if request.metadata and request.metadata.get("system"):
            messages.append({"role": "system", "content": request.metadata["system"]})

        if request.metadata and request.metadata.get("messages"):
            messages.extend(request.metadata["messages"])
        else:
            messages.append({"role": "user", "content": request.task})

        with self.client.stream(
            "POST",
            f"{self.API_BASE}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "max_tokens": request.max_tokens,
                "temperature": request.temperature,
                "stream": True,
            },
        ) as response:
            response.raise_for_status()

            for line in response.iter_lines():
                if not line or not line.startswith("data: "):
                    continue

                data_str = line[6:]  # Remove "data: " prefix
                if data_str == "[DONE]":
                    yield StreamChunk(content="", done=True, model=model)
                    break

                try:
                    chunk = json.loads(data_str)
                    delta = chunk.get("choices", [{}])[0].get("delta", {})
                    content = delta.get("content", "")
                    if content:
                        yield StreamChunk(content=content, done=False, model=model)
                except json.JSONDecodeError:
                    continue

    def execute_stream_legacy(
        self,
        prompt: str,
        model: str = None,
        system: str = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> Iterator[StreamChunk]:
        """
        Stream response chunks from Grok.

        Args:
            prompt: The prompt to send
            model: Model name
            system: Optional system prompt
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate

        Yields:
            StreamChunk objects with partial responses
        """
        if not self.api_key:
            raise RuntimeError("XAI_API_KEY not configured")

        model = model or self.DEFAULT_MODEL

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        with self.client.stream(
            "POST",
            f"{self.API_BASE}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "stream": True,
            },
        ) as response:
            response.raise_for_status()

            for line in response.iter_lines():
                if not line or not line.startswith("data: "):
                    continue

                data_str = line[6:]  # Remove "data: " prefix
                if data_str == "[DONE]":
                    yield StreamChunk(content="", done=True, model=model)
                    break

                try:
                    chunk = json.loads(data_str)
                    delta = chunk.get("choices", [{}])[0].get("delta", {})
                    content = delta.get("content", "")
                    if content:
                        yield StreamChunk(content=content, done=False, model=model)
                except json.JSONDecodeError:
                    continue

    def chat(
        self,
        messages: list[dict],
        model: str = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str:
        """
        Multi-turn chat with Grok.

        Args:
            messages: List of {"role": "...", "content": "..."} dicts
            model: Model name (default: grok-4.1)
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate

        Returns:
            Model response text
        """
        if not self.api_key:
            raise RuntimeError("XAI_API_KEY not configured")

        model = model or self.DEFAULT_MODEL
        start_time = time.time()

        try:
            response = self.client.post(
                f"{self.API_BASE}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": messages,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                },
            )
            response.raise_for_status()
            data = response.json()

            content = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})

            elapsed = time.time() - start_time
            audit_log(
                "grok_chat",
                {
                    "model": model,
                    "message_count": len(messages),
                    "tokens_in": usage.get("prompt_tokens", 0),
                    "tokens_out": usage.get("completion_tokens", 0),
                    "elapsed_ms": int(elapsed * 1000),
                },
            )

            return content

        except httpx.HTTPStatusError as e:
            raise RuntimeError(f"Grok API error: {e.response.status_code} - {e.response.text}")
        except httpx.HTTPError as e:
            raise RuntimeError(f"Grok request failed: {e}")

    def health_check(self) -> HealthStatus:
        """
        Check Grok API availability.

        Returns:
            HealthStatus with availability and diagnostic info
        """
        if not self.api_key:
            return HealthStatus(
                available=False,
                latency_ms=-1,
                models=[],
                error="XAI_API_KEY not configured",
            )

        start_time = time.time()

        try:
            response = self.client.get(
                f"{self.API_BASE}/models",
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            response.raise_for_status()

            latency_ms = int((time.time() - start_time) * 1000)
            data = response.json()
            models = [m.get("id", "") for m in data.get("data", [])]

            return HealthStatus(
                available=True,
                latency_ms=latency_ms,
                models=models,
                version="xAI API v1",
            )

        except httpx.HTTPError as e:
            return HealthStatus(
                available=False,
                latency_ms=-1,
                models=[],
                error=str(e),
            )

    def health(self) -> dict:
        """
        Check Grok API availability.

        Returns:
            Health status dict
        """
        if not self.api_key:
            return {
                "available": False,
                "models": [],
                "latency_ms": -1,
                "error": "XAI_API_KEY not configured",
            }

        start_time = time.time()

        try:
            response = self.client.get(
                f"{self.API_BASE}/models",
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            response.raise_for_status()

            latency = int((time.time() - start_time) * 1000)
            data = response.json()
            models = [m.get("id", "") for m in data.get("data", [])]

            return {
                "available": True,
                "models": models,
                "model_count": len(models),
                "latency_ms": latency,
            }

        except httpx.HTTPError as e:
            return {
                "available": False,
                "models": [],
                "latency_ms": -1,
                "error": str(e),
            }

    def get_models(self) -> list[ModelInfo]:
        """
        List available models with their capabilities.

        Returns:
            List of ModelInfo objects describing available models
        """
        models = []
        for name, config in MODEL_CATALOG.items():
            models.append(
                ModelInfo(
                    name=name,
                    display_name=name,
                    cost_per_1k_tokens=0.0,  # Pricing not yet documented
                    max_context=config.context_window,
                    capabilities=[
                        Capability.TEXT,
                        Capability.CODE,
                        Capability.STREAMING,
                        Capability.TOOLS,
                    ],
                    description=config.description,
                )
            )
        return models

    def estimate_cost(self, request: ExecutionRequest) -> CostEstimate:
        """
        Estimate cost before execution.

        Args:
            request: The execution request to estimate

        Returns:
            CostEstimate with token and cost projections
        """
        model = request.model or self.DEFAULT_MODEL
        input_tokens = self._estimate_tokens(request.task)
        output_tokens = min(request.max_tokens, 1000)

        # Grok pricing not yet public, estimate as $0
        estimated_cost = 0.0

        return CostEstimate(
            provider=self.provider_name,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            estimated_cost=estimated_cost,
            is_free=False,  # Cloud provider, just pricing TBD
        )

    def list_models(self) -> list[str]:
        """List available model names."""
        return list(MODEL_CATALOG.keys())

    def get_model_info(self, model: str) -> Optional[ModelConfig]:
        """Get info about a specific model."""
        return MODEL_CATALOG.get(model)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.client.close()


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Grok Embassy Adapter",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python adapter.py query "analyze this data"
    python adapter.py query "summarize" --model grok-4-mini
    python adapter.py health
    python adapter.py models
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Query command
    query_parser = subparsers.add_parser("query", help="Query Grok model")
    query_parser.add_argument("prompt", help="Prompt to send")
    query_parser.add_argument("--model", "-m", help="Model to use")
    query_parser.add_argument("--system", "-s", help="System prompt")
    query_parser.add_argument("--stream", action="store_true", help="Stream response")
    query_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # Health command
    subparsers.add_parser("health", help="Check Grok API health")

    # Models command
    subparsers.add_parser("models", help="List available models")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    adapter = GrokAdapter()

    if args.command == "query":
        if not adapter.available:
            print("Error: XAI_API_KEY not configured", file=sys.stderr)
            sys.exit(1)

        try:
            if args.stream:
                for chunk in adapter.execute_stream_legacy(
                    args.prompt,
                    model=args.model,
                    system=args.system,
                ):
                    print(chunk.content, end="", flush=True)
                print()
            else:
                result = adapter.query(args.prompt, model=args.model, system=args.system)
                if args.json:
                    print(
                        json.dumps(
                            {
                                "response": result,
                                "model": args.model or adapter.DEFAULT_MODEL,
                            }
                        )
                    )
                else:
                    print(result)
        except RuntimeError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "health":
        health = adapter.health()
        print(json.dumps(health, indent=2))
        sys.exit(0 if health["available"] else 1)

    elif args.command == "models":
        for name, config in MODEL_CATALOG.items():
            print(f"{name}: {config.description}")
            print(f"  Context: {config.context_window:,} tokens")
            print(f"  Max output: {config.max_output:,} tokens")


if __name__ == "__main__":
    main()
