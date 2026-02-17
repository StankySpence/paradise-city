#!/usr/bin/env python3
"""
Cerebras Embassy Adapter - Ultra-fast cloud inference.

USAGE:
    python adapter.py query "what is 2+2" [--model MODEL]
    python adapter.py health
    python adapter.py models

Cerebras provides extremely fast inference (~2000+ tokens/sec) via their
wafer-scale chips. This adapter makes Cerebras the default for fast/balanced
tiers in Paradise City.

Models:
    - llama-3.3-70b: Primary model, excellent quality + speed
    - llama-3.1-8b: Smaller, faster for simple tasks
    - llama-4-scout-17b-16e-instruct: Latest Llama 4 Scout model
"""

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

# Import base types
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

# Add parent paths for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "core"))
try:
    from security import audit_log
except ImportError:

    def audit_log(event: str, details: dict, level: str = "INFO"):
        pass


@dataclass
class CerebrasModelConfig:
    """Configuration for a Cerebras model."""

    name: str
    display_name: str
    context_length: int
    cost_per_1m_input: float  # Cost per 1M input tokens
    cost_per_1m_output: float  # Cost per 1M output tokens
    description: str


# Cerebras model catalog - pricing as of 2026
MODEL_CATALOG = {
    "llama-3.3-70b": CerebrasModelConfig(
        name="llama-3.3-70b",
        display_name="Llama 3.3 70B",
        context_length=8192,
        cost_per_1m_input=0.85,
        cost_per_1m_output=1.20,
        description="Primary model - excellent quality and speed",
    ),
    "llama-3.1-8b": CerebrasModelConfig(
        name="llama-3.1-8b",
        display_name="Llama 3.1 8B",
        context_length=8192,
        cost_per_1m_input=0.10,
        cost_per_1m_output=0.10,
        description="Smaller model for simple/fast tasks",
    ),
    "llama-4-scout-17b-16e-instruct": CerebrasModelConfig(
        name="llama-4-scout-17b-16e-instruct",
        display_name="Llama 4 Scout 17B",
        context_length=131072,
        cost_per_1m_input=0.20,
        cost_per_1m_output=0.60,
        description="Latest Llama 4 with 128K context",
    ),
}

DEFAULT_MODEL = "llama-3.3-70b"


class CerebrasAdapter(EmbassyAdapter):
    """
    Adapter for Cerebras Cloud inference.

    Cerebras provides extremely fast inference (~2000+ tokens/sec) via their
    wafer-scale chips. This makes it ideal for the fast and balanced tiers
    in Paradise City.

    Key features:
    - Ultra-fast inference (10-20x faster than typical GPU inference)
    - OpenAI-compatible API
    - Competitive pricing
    - Llama 3.3 70B quality at unprecedented speeds
    """

    provider_name = "cerebras"
    provider_type = ProviderType.CLOUD

    def __init__(self, api_key: str = None, use_port: bool = False):
        """
        Initialize the Cerebras adapter.

        Args:
            api_key: Cerebras API key (defaults to CEREBRAS_API_KEY env var)
            use_port: If True, delegate LLM calls to Port client
        """
        super().__init__(use_port=use_port)
        self.api_key = api_key or os.environ.get("CEREBRAS_API_KEY")
        self._client = None

    def _get_client(self):
        """Get or create the Cerebras client."""
        if self._client is None:
            if not self.api_key:
                raise RuntimeError("CEREBRAS_API_KEY not set")
            try:
                from cerebras.cloud.sdk import Cerebras

                self._client = Cerebras(api_key=self.api_key)
            except ImportError:
                raise RuntimeError(
                    "cerebras-cloud-sdk not installed. Run: uv pip install cerebras-cloud-sdk"
                )
        return self._client

    @property
    def capabilities(self) -> ProviderCapabilities:
        """Return provider capabilities."""
        return ProviderCapabilities(
            streaming=True,
            tools=False,  # Cerebras doesn't support function calling yet
            multimodal=False,
            batch=False,
            embeddings=False,
            max_context=131072,  # Llama 4 Scout supports 128K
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
        client = self._get_client()
        model = request.model or DEFAULT_MODEL

        start_time = time.time()

        try:
            # Build messages
            messages = []
            if request.metadata and request.metadata.get("system"):
                messages.append({"role": "system", "content": request.metadata["system"]})

            if request.metadata and request.metadata.get("messages"):
                messages.extend(request.metadata["messages"])
            else:
                messages.append({"role": "user", "content": request.task})

            completion = client.chat.completions.create(
                messages=messages,
                model=model,
                max_completion_tokens=request.max_tokens,
                temperature=request.temperature,
                top_p=1,
                stream=False,
            )

            elapsed_ms = int((time.time() - start_time) * 1000)

            content = completion.choices[0].message.content if completion.choices else ""
            input_tokens = completion.usage.prompt_tokens if completion.usage else 0
            output_tokens = completion.usage.completion_tokens if completion.usage else 0

            # Calculate cost
            model_config = MODEL_CATALOG.get(model)
            if model_config:
                cost = (input_tokens / 1_000_000) * model_config.cost_per_1m_input + (
                    output_tokens / 1_000_000
                ) * model_config.cost_per_1m_output
            else:
                cost = 0.0

            audit_log(
                "cerebras_execute",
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
                    "finish_reason": completion.choices[0].finish_reason
                    if completion.choices
                    else None,
                },
            )

        except Exception as e:
            raise RuntimeError(f"Cerebras execution failed: {e}")

    def execute_stream(self, request: ExecutionRequest) -> Iterator[StreamChunk]:
        """
        Stream response chunks from Cerebras.

        Args:
            request: The execution request

        Yields:
            StreamChunk objects with partial responses
        """
        client = self._get_client()
        model = request.model or DEFAULT_MODEL

        try:
            messages = []
            if request.metadata and request.metadata.get("system"):
                messages.append({"role": "system", "content": request.metadata["system"]})

            if request.metadata and request.metadata.get("messages"):
                messages.extend(request.metadata["messages"])
            else:
                messages.append({"role": "user", "content": request.task})

            stream = client.chat.completions.create(
                messages=messages,
                model=model,
                max_completion_tokens=request.max_tokens,
                temperature=request.temperature,
                top_p=1,
                stream=True,
            )

            for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    done = chunk.choices[0].finish_reason is not None

                    yield StreamChunk(
                        content=content,
                        done=done,
                        model=model,
                        metadata={
                            "finish_reason": chunk.choices[0].finish_reason,
                        }
                        if done
                        else None,
                    )

        except Exception as e:
            raise RuntimeError(f"Cerebras streaming failed: {e}")

    def health_check(self) -> HealthStatus:
        """
        Check Cerebras availability and health.

        Returns:
            HealthStatus with availability and diagnostic info
        """
        start_time = time.time()

        try:
            client = self._get_client()

            # Make a minimal request to verify API is working
            completion = client.chat.completions.create(
                messages=[{"role": "user", "content": "hi"}],
                model="llama-3.1-8b",  # Use smallest model for health check
                max_completion_tokens=5,
                temperature=0,
            )

            latency_ms = int((time.time() - start_time) * 1000)

            return HealthStatus(
                available=True,
                latency_ms=latency_ms,
                models=list(MODEL_CATALOG.keys()),
                version="cerebras-cloud-sdk",
            )

        except Exception as e:
            return HealthStatus(
                available=False,
                latency_ms=-1,
                models=[],
                error=str(e),
            )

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
                    display_name=config.display_name,
                    cost_per_1k_tokens=(config.cost_per_1m_input + config.cost_per_1m_output)
                    / 2000,
                    max_context=config.context_length,
                    capabilities=[Capability.TEXT, Capability.CODE, Capability.STREAMING],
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
        model = request.model or DEFAULT_MODEL
        model_config = MODEL_CATALOG.get(model)

        input_tokens = self._estimate_tokens(request.task)
        output_tokens = min(request.max_tokens, 1000)  # Estimate ~1000 output tokens

        if model_config:
            estimated_cost = (input_tokens / 1_000_000) * model_config.cost_per_1m_input + (
                output_tokens / 1_000_000
            ) * model_config.cost_per_1m_output
        else:
            estimated_cost = 0.0

        return CostEstimate(
            provider=self.provider_name,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            estimated_cost=estimated_cost,
            is_free=False,
        )

    def select_model(self, task: str, complexity: str = None) -> str:
        """
        Select optimal model based on task and complexity.

        Args:
            task: Task description or prompt
            complexity: Optional complexity hint (low/medium/high)

        Returns:
            Model name
        """
        if complexity == "low" or len(task) < 100:
            return "llama-3.1-8b"
        elif complexity == "high" or len(task) > 2000:
            return "llama-4-scout-17b-16e-instruct"  # Use 128K context model
        else:
            return DEFAULT_MODEL

    def query(self, prompt: str, model: str = None, stream: bool = False) -> str:
        """
        Simple query interface for CLI usage.

        Args:
            prompt: The prompt to send
            model: Specific model to use
            stream: Whether to stream (prints chunks, returns full text)

        Returns:
            Model response text
        """
        request = ExecutionRequest(
            task=prompt,
            model=model or DEFAULT_MODEL,
            stream=stream,
        )

        if stream:
            full_response = ""
            for chunk in self.execute_stream(request):
                print(chunk.content, end="", flush=True)
                full_response += chunk.content
            print()  # Final newline
            return full_response
        else:
            response = self.execute(request)
            return response.content

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Cerebras Embassy Adapter - Ultra-fast inference",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python adapter.py query "what is 2+2"
    python adapter.py query "analyze this code" --model llama-3.3-70b
    python adapter.py query "explain quantum computing" --stream
    python adapter.py health
    python adapter.py models
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Query command
    query_parser = subparsers.add_parser("query", help="Query Cerebras")
    query_parser.add_argument("prompt", help="Prompt to send")
    query_parser.add_argument("--model", "-m", help="Specific model to use")
    query_parser.add_argument("--stream", action="store_true", help="Stream response")
    query_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # Health command
    subparsers.add_parser("health", help="Check Cerebras health")

    # Models command
    subparsers.add_parser("models", help="List available models")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    adapter = CerebrasAdapter()

    if args.command == "query":
        try:
            if args.stream and not args.json:
                result = adapter.query(args.prompt, model=args.model, stream=True)
            else:
                result = adapter.query(args.prompt, model=args.model, stream=False)

            if args.json:
                print(
                    json.dumps(
                        {
                            "response": result,
                            "model": args.model or DEFAULT_MODEL,
                            "provider": "cerebras",
                        }
                    )
                )
            elif not args.stream:
                print(result)

        except RuntimeError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "health":
        health = adapter.health_check()
        print(
            json.dumps(
                {
                    "available": health.available,
                    "latency_ms": health.latency_ms,
                    "models": health.models,
                    "version": health.version,
                    "error": health.error,
                },
                indent=2,
            )
        )
        sys.exit(0 if health.available else 1)

    elif args.command == "models":
        models = adapter.get_models()
        for model in models:
            print(f"{model.name}: {model.description}")
            print(f"  Context: {model.max_context:,} tokens")
            print(f"  Cost: ${model.cost_per_1k_tokens:.4f}/1K tokens")
            print()


if __name__ == "__main__":
    main()
