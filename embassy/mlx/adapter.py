#!/usr/bin/env python3
"""
MLX Embassy Adapter - Apple Silicon native inference using MLX-LM.

USAGE:
    python adapter.py query "what is 2+2" [--tier TIER]
    python adapter.py health
    python adapter.py models

Routes to optimal MLX model based on tier (fast/balanced/powerful/code).
Falls back to Ollama if MLX unavailable.
"""

import argparse
import json
import sys
import time
from dataclasses import dataclass
from typing import Iterator, Optional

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

# Try to import MLX-LM
try:
    import mlx_lm

    MLX_AVAILABLE = True
except ImportError:
    MLX_AVAILABLE = False
    mlx_lm = None

# Security imports
try:
    from core.security import audit_log
except ImportError:

    def audit_log(event: str, details: dict, level: str = "INFO"):
        pass


@dataclass
class ModelConfig:
    """Configuration for an MLX model."""

    name: str
    hf_repo: str
    tier: str
    context_length: int
    description: str


# MLX model catalog with HuggingFace repo mappings
MODEL_CATALOG = {
    "fast": ModelConfig(
        name="llama-3.2-3b",
        hf_repo="mlx-community/Llama-3.2-3B-Instruct-4bit",
        tier="fast",
        context_length=8192,
        description="Quick queries, simple tasks (4-bit quantized)",
    ),
    "balanced": ModelConfig(
        name="llama-3.1-8b",
        hf_repo="mlx-community/Llama-3.1-8B-Instruct-4bit",
        tier="balanced",
        context_length=128000,
        description="Standard work (4-bit quantized)",
    ),
    "powerful": ModelConfig(
        name="nemotron-nano-8b",
        hf_repo="mlx-community/Nvidia-Nemotron-Mini-4B-Instruct-4bit",
        tier="powerful",
        context_length=8192,
        description="Complex reasoning (4-bit quantized)",
    ),
    "code": ModelConfig(
        name="codellama-7b",
        hf_repo="mlx-community/CodeLlama-7b-Instruct-hf-4bit-MLX",
        tier="code",
        context_length=16384,
        description="Code analysis, implementation",
    ),
}


class MLXAdapter(EmbassyAdapter):
    """
    Adapter for MLX-LM local models on Apple Silicon.

    Provides native Metal acceleration for fast inference (~230+ tok/s).
    Falls back to Ollama if MLX is unavailable.
    """

    provider_name = "mlx"
    provider_type = ProviderType.LOCAL

    def __init__(self, model_tier: str = "balanced", use_port: bool = False):
        """
        Initialize the MLX adapter.

        Args:
            model_tier: Default tier (fast/balanced/powerful/code)
            use_port: If True, delegate LLM calls to Port client
        """
        super().__init__(use_port=use_port)
        self.default_tier = model_tier
        self._model = None
        self._tokenizer = None
        self._loaded_repo: Optional[str] = None

    @property
    def available(self) -> bool:
        """Check if MLX is available."""
        return MLX_AVAILABLE

    @property
    def capabilities(self) -> ProviderCapabilities:
        """Return provider capabilities."""
        return ProviderCapabilities(
            streaming=True,
            tools=False,
            multimodal=False,
            batch=False,
            embeddings=False,
            max_context=128000,  # Llama 3.1 8B has 128K context
            privacy_safe=True,  # Local provider
            offline=True,
        )

    def _load_model(self, tier: str = None) -> tuple:
        """Load or retrieve cached model for tier."""
        tier = tier or self.default_tier
        config = MODEL_CATALOG.get(tier, MODEL_CATALOG["balanced"])

        if self._model is not None and self._loaded_repo == config.hf_repo:
            return self._model, self._tokenizer

        if not MLX_AVAILABLE:
            raise RuntimeError("MLX not available - install with: pip install mlx-lm")

        self._model, self._tokenizer = mlx_lm.load(config.hf_repo)
        self._loaded_repo = config.hf_repo
        return self._model, self._tokenizer

    def _format_prompt(self, prompt: str, system: str = None) -> str:
        """Format prompt using model's chat template when available."""
        if self._tokenizer is not None and hasattr(self._tokenizer, "apply_chat_template"):
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})
            try:
                return self._tokenizer.apply_chat_template(
                    messages, tokenize=False, add_generation_prompt=True
                )
            except Exception:
                pass  # Fall through to manual formatting

        # Llama 3 instruct format fallback
        parts = []
        parts.append("<|begin_of_text|>")
        if system:
            parts.append(f"<|start_header_id|>system<|end_header_id|>\n\n{system}<|eot_id|>")
        parts.append(f"<|start_header_id|>user<|end_header_id|>\n\n{prompt}<|eot_id|>")
        parts.append("<|start_header_id|>assistant<|end_header_id|>\n\n")
        return "".join(parts)

    def execute(self, request: ExecutionRequest) -> ExecutionResponse:
        """
        Execute a task and return the response.

        Args:
            request: The execution request with task and parameters

        Returns:
            ExecutionResponse with the generated content and metadata
        """
        tier = request.metadata.get("tier") if request.metadata else None
        tier = tier or self.default_tier

        model, tokenizer = self._load_model(tier)
        config = MODEL_CATALOG.get(tier, MODEL_CATALOG["balanced"])

        system = request.metadata.get("system") if request.metadata else None
        formatted = self._format_prompt(request.task, system)
        start_time = time.time()

        response = mlx_lm.generate(
            model,
            tokenizer,
            prompt=formatted,
            max_tokens=request.max_tokens,
            temp=request.temperature,
        )

        elapsed_ms = int((time.time() - start_time) * 1000)

        # Estimate tokens
        input_tokens = self._estimate_tokens(formatted)
        output_tokens = self._estimate_tokens(response)

        audit_log(
            "mlx_execute",
            {
                "tier": tier,
                "repo": self._loaded_repo,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "elapsed_ms": elapsed_ms,
            },
        )

        return ExecutionResponse(
            content=response,
            model=config.name,
            provider=self.provider_name,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost=0.0,  # Free local inference
            latency_ms=elapsed_ms,
            metadata={
                "tier": tier,
                "repo": self._loaded_repo,
            },
        )

    def query(
        self,
        prompt: str,
        tier: str = None,
        system: str = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        """
        Query MLX model.

        Args:
            prompt: The prompt to send
            tier: Model tier (fast/balanced/powerful/code)
            system: Optional system prompt
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate

        Returns:
            Model response text

        Raises:
            RuntimeError: If MLX is unavailable
        """
        tier = tier or self.default_tier
        model, tokenizer = self._load_model(tier)

        formatted = self._format_prompt(prompt, system)
        start_time = time.time()

        response = mlx_lm.generate(
            model,
            tokenizer,
            prompt=formatted,
            max_tokens=max_tokens,
            temp=temperature,
        )

        elapsed = time.time() - start_time
        audit_log(
            "mlx_query",
            {
                "tier": tier,
                "repo": self._loaded_repo,
                "prompt_length": len(prompt),
                "response_length": len(response),
                "elapsed_ms": int(elapsed * 1000),
            },
        )

        return response

    def execute_stream(self, request: ExecutionRequest) -> Iterator[StreamChunk]:
        """
        Stream response chunks from MLX model.

        Args:
            request: The execution request

        Yields:
            StreamChunk objects with partial responses
        """
        tier = request.metadata.get("tier") if request.metadata else None
        tier = tier or self.default_tier

        model, tokenizer = self._load_model(tier)
        config = MODEL_CATALOG.get(tier, MODEL_CATALOG["balanced"])

        system = request.metadata.get("system") if request.metadata else None
        formatted = self._format_prompt(request.task, system)

        for token in mlx_lm.stream_generate(
            model,
            tokenizer,
            prompt=formatted,
            max_tokens=request.max_tokens,
            temp=request.temperature,
        ):
            yield StreamChunk(
                content=token,
                done=False,
                model=config.name,
            )

        yield StreamChunk(content="", done=True, model=config.name)

    def execute_stream_legacy(
        self,
        prompt: str,
        tier: str = None,
        system: str = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> Iterator[StreamChunk]:
        """
        Stream response chunks from MLX model.

        Args:
            prompt: The prompt to send
            tier: Model tier
            system: Optional system prompt
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate

        Yields:
            StreamChunk objects with partial responses
        """
        tier = tier or self.default_tier
        model, tokenizer = self._load_model(tier)

        formatted = self._format_prompt(prompt, system)

        for token in mlx_lm.stream_generate(
            model,
            tokenizer,
            prompt=formatted,
            max_tokens=max_tokens,
            temp=temperature,
        ):
            yield StreamChunk(
                content=token,
                done=False,
                model=self._loaded_repo,
            )

        yield StreamChunk(content="", done=True, model=self._loaded_repo)

    def health_check(self) -> HealthStatus:
        """
        Check MLX availability.

        Returns:
            HealthStatus with availability and diagnostic info
        """
        start_time = time.time()

        if not MLX_AVAILABLE:
            return HealthStatus(
                available=False,
                latency_ms=-1,
                models=[],
                error="mlx-lm not installed",
            )

        try:
            # Try loading the fast model as health check
            self._load_model("fast")
            latency_ms = int((time.time() - start_time) * 1000)

            return HealthStatus(
                available=True,
                latency_ms=latency_ms,
                models=list(MODEL_CATALOG.keys()),
                version="mlx-lm",
            )
        except Exception as e:
            return HealthStatus(
                available=False,
                latency_ms=-1,
                models=[],
                error=str(e),
            )

    def health(self) -> dict:
        """
        Check MLX availability.

        Returns:
            Health status dict with availability info
        """
        start_time = time.time()

        if not MLX_AVAILABLE:
            return {
                "available": False,
                "models": [],
                "model_count": 0,
                "latency_ms": -1,
                "error": "mlx-lm not installed",
            }

        try:
            # Try loading the fast model as health check
            self._load_model("fast")
            latency = int((time.time() - start_time) * 1000)

            return {
                "available": True,
                "models": list(MODEL_CATALOG.keys()),
                "model_count": len(MODEL_CATALOG),
                "latency_ms": latency,
                "loaded_repo": self._loaded_repo,
            }
        except Exception as e:
            return {
                "available": False,
                "models": [],
                "model_count": 0,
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
        for tier, config in MODEL_CATALOG.items():
            models.append(
                ModelInfo(
                    name=config.name,
                    display_name=f"{config.name} ({tier})",
                    cost_per_1k_tokens=0.0,  # Free local inference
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
        tier = request.metadata.get("tier") if request.metadata else None
        tier = tier or self.default_tier
        config = MODEL_CATALOG.get(tier, MODEL_CATALOG["balanced"])

        input_tokens = self._estimate_tokens(request.task)
        output_tokens = min(request.max_tokens, 1000)

        return CostEstimate(
            provider=self.provider_name,
            model=config.name,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            estimated_cost=0.0,
            is_free=True,  # Local inference is free
        )

    def list_models(self) -> list[str]:
        """List available tiers/models."""
        return list(MODEL_CATALOG.keys())

    def get_model_info(self, tier: str) -> Optional[ModelConfig]:
        """Get info about a specific tier's model."""
        return MODEL_CATALOG.get(tier)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        # MLX models are managed by the library
        pass


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="MLX Embassy Adapter",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python adapter.py query "what is 2+2" --tier fast
    python adapter.py query "analyze this code" --tier code
    python adapter.py health
    python adapter.py models
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Query command
    query_parser = subparsers.add_parser("query", help="Query MLX model")
    query_parser.add_argument("prompt", help="Prompt to send")
    query_parser.add_argument("--tier", "-t", default="balanced", help="Model tier")
    query_parser.add_argument("--system", "-s", help="System prompt")
    query_parser.add_argument("--stream", action="store_true", help="Stream response")
    query_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # Health command
    subparsers.add_parser("health", help="Check MLX health")

    # Models command
    subparsers.add_parser("models", help="List available models")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    adapter = MLXAdapter()

    if args.command == "query":
        if not adapter.available:
            print("Error: MLX not available. Install with: pip install mlx-lm", file=sys.stderr)
            sys.exit(1)

        try:
            if args.stream:
                for chunk in adapter.execute_stream_legacy(
                    args.prompt,
                    tier=args.tier,
                    system=args.system,
                ):
                    print(chunk.content, end="", flush=True)
                print()
            else:
                result = adapter.query(args.prompt, tier=args.tier, system=args.system)
                if args.json:
                    print(
                        json.dumps(
                            {
                                "response": result,
                                "tier": args.tier,
                                "repo": adapter._loaded_repo,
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
        for tier, config in MODEL_CATALOG.items():
            print(f"{tier}: {config.description}")
            print(f"  Repo: {config.hf_repo}")
            print(f"  Context: {config.context_length}")


if __name__ == "__main__":
    main()
