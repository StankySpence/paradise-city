#!/usr/bin/env python3
"""
Antigrav Embassy Adapter - Air-gapped AI model interface.

STATUS: EXPERIMENTAL
    Antigrav integration is experimental and not enabled by default.
    Set ANTIGRAV_ENABLED=1 environment variable to test.

    Why experimental:
    - Antigrav is a specialized air-gapped deployment
    - May fall back to Ollama when Antigrav not available
    - Designed for maximum privacy (RESTRICTED data)

USAGE (when enabled):
    python adapter.py query "what is 2+2" [--model MODEL]
    python adapter.py health
    python adapter.py models

Antigrav is a local/air-gapped AI inference server optimized for:
- Maximum privacy (no external network calls)
- RESTRICTED and CONFIDENTIAL data processing
- Custom model deployments

When Antigrav server is not available, the adapter can optionally
fall back to Ollama with ANTIGRAV_FALLBACK_OLLAMA=1.

Model Selection:
    - antigrav-base: General purpose (maps to llama3.2:3b on Ollama)
    - antigrav-code: Code-focused (maps to codellama:7b on Ollama)
    - antigrav-fast: Quick inference (maps to llama3.2:3b on Ollama)

Environment Variables:
    ANTIGRAV_ENABLED=1     Required to use this adapter
    ANTIGRAV_HOST          Antigrav server URL (default: http://localhost:8080)
    ANTIGRAV_FALLBACK_OLLAMA=1  Fall back to Ollama if Antigrav unavailable
"""

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional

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
)

# Add parent paths for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "core"))
try:
    from security import audit_log
except ImportError:

    def audit_log(event: str, details: dict, level: str = "INFO"):
        pass


class TaskType(Enum):
    """Types of tasks for model selection."""

    REASONING = "reasoning"
    QUICK = "quick"
    CODE = "code"
    GENERAL = "general"


class Complexity(Enum):
    """Task complexity levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass
class ModelConfig:
    """Configuration for an Antigrav model."""

    name: str
    task_types: list[TaskType]
    complexity_range: tuple[Complexity, Complexity]
    context_length: int
    description: str
    ollama_fallback: str  # Ollama model to use as fallback
    cost_per_1k_tokens: float = 0.0  # Local models are free


# Model catalog with routing preferences
MODEL_CATALOG = {
    "antigrav-base": ModelConfig(
        name="antigrav-base",
        task_types=[TaskType.REASONING, TaskType.GENERAL],
        complexity_range=(Complexity.LOW, Complexity.HIGH),
        context_length=8192,
        description="General purpose model for varied tasks",
        ollama_fallback="llama3.2:3b",
        cost_per_1k_tokens=0.0,
    ),
    "antigrav-code": ModelConfig(
        name="antigrav-code",
        task_types=[TaskType.CODE],
        complexity_range=(Complexity.LOW, Complexity.HIGH),
        context_length=16384,
        description="Code-focused model for programming tasks",
        ollama_fallback="codellama:7b",
        cost_per_1k_tokens=0.0,
    ),
    "antigrav-fast": ModelConfig(
        name="antigrav-fast",
        task_types=[TaskType.QUICK, TaskType.GENERAL],
        complexity_range=(Complexity.LOW, Complexity.MEDIUM),
        context_length=4096,
        description="Fast inference for quick queries",
        ollama_fallback="llama3.2:3b",
        cost_per_1k_tokens=0.0,
    ),
}

# Task type detection keywords
TASK_KEYWORDS = {
    TaskType.REASONING: [
        "why",
        "how would",
        "architect",
        "design",
        "strategy",
        "complex",
        "analyze",
    ],
    TaskType.QUICK: ["what is", "define", "simple", "quick", "brief"],
    TaskType.CODE: [
        "code",
        "function",
        "implement",
        "refactor",
        "debug",
        "python",
        "javascript",
        "typescript",
    ],
}


def _check_antigrav_enabled():
    """Check if Antigrav integration is enabled."""
    if not os.getenv("ANTIGRAV_ENABLED"):
        raise NotImplementedError(
            "Antigrav integration is experimental. "
            "Set ANTIGRAV_ENABLED=1 environment variable to enable.\n"
            "\n"
            "Why experimental:\n"
            "  - Antigrav is a specialized air-gapped deployment\n"
            "  - May fall back to Ollama when unavailable\n"
            "  - Designed for RESTRICTED/CONFIDENTIAL data\n"
            "\n"
            "To enable: export ANTIGRAV_ENABLED=1\n"
            "For Ollama fallback: export ANTIGRAV_FALLBACK_OLLAMA=1"
        )


class AntigravAdapter(EmbassyAdapter):
    """
    Adapter for Antigrav air-gapped AI inference server.

    STATUS: EXPERIMENTAL
        This adapter is experimental and disabled by default.
        Set ANTIGRAV_ENABLED=1 to use.

    Features:
    - Routes requests to optimal model based on task type and complexity
    - Falls back to Ollama when Antigrav server unavailable (if enabled)
    - Designed for RESTRICTED and CONFIDENTIAL data processing
    - Zero external network calls (air-gapped operation)

    Fallback Mode:
        Set ANTIGRAV_FALLBACK_OLLAMA=1 to fall back to Ollama when
        Antigrav server is unavailable. Models are mapped:
        - antigrav-base -> llama3.2:3b
        - antigrav-code -> codellama:7b
        - antigrav-fast -> llama3.2:3b
    """

    provider_name = "antigrav"
    provider_type = ProviderType.LOCAL

    def __init__(self, host: str = None):
        """
        Initialize the Antigrav adapter.

        Args:
            host: Antigrav API endpoint (defaults to ANTIGRAV_HOST env or localhost:8080)

        Raises:
            NotImplementedError: If ANTIGRAV_ENABLED is not set
        """
        # Call parent first BEFORE gating check
        super().__init__(use_port=False)
        # Now check if experimental feature is enabled
        _check_antigrav_enabled()

        self.host = host or os.getenv("ANTIGRAV_HOST", "http://localhost:8080")
        self.host = self.host.rstrip("/")
        self.ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        self.ollama_host = self.ollama_host.rstrip("/")
        self.fallback_to_ollama = os.getenv("ANTIGRAV_FALLBACK_OLLAMA", "").lower() in (
            "1",
            "true",
            "yes",
        )
        self.client = httpx.Client(timeout=120.0)
        self._models_cache: Optional[list[str]] = None
        self._cache_time: float = 0
        self._cache_ttl: float = 60.0
        self._antigrav_available: Optional[bool] = None
        self._using_fallback: bool = False

    def _check_antigrav_server(self) -> bool:
        """Check if Antigrav server is responding."""
        try:
            response = self.client.get(f"{self.host}/api/version", timeout=5.0)
            return response.status_code == 200
        except (httpx.HTTPError, httpx.ConnectError):
            return False

    def _check_ollama_server(self) -> bool:
        """Check if Ollama server is responding."""
        try:
            response = self.client.get(f"{self.ollama_host}/api/version", timeout=5.0)
            return response.status_code == 200
        except (httpx.HTTPError, httpx.ConnectError):
            return False

    def _get_active_host(self) -> str:
        """Get the active server host (Antigrav or Ollama fallback)."""
        if self._antigrav_available is None:
            self._antigrav_available = self._check_antigrav_server()

        if self._antigrav_available:
            self._using_fallback = False
            return self.host

        if self.fallback_to_ollama and self._check_ollama_server():
            self._using_fallback = True
            return self.ollama_host

        return self.host  # Will fail, but at least error is clear

    def _get_actual_model(self, antigrav_model: str) -> str:
        """
        Get the actual model name to use.

        When falling back to Ollama, maps antigrav model names to Ollama equivalents.
        """
        if not self._using_fallback:
            return antigrav_model

        config = MODEL_CATALOG.get(antigrav_model)
        if config:
            return config.ollama_fallback
        return "llama3.2:3b"  # Default fallback

    # --- EmbassyAdapter ABC implementations ---

    @property
    def capabilities(self) -> ProviderCapabilities:
        """Return provider capabilities."""
        return ProviderCapabilities(
            streaming=False,
            tools=False,
            multimodal=False,
            batch=False,
            embeddings=False,
            max_context=16384,
            privacy_safe=True,
            offline=True,
        )

    def execute(self, request: ExecutionRequest) -> ExecutionResponse:
        """
        Execute a task and return the response.

        Args:
            request: The execution request with task and parameters

        Returns:
            ExecutionResponse with the generated content and metadata
        """
        prompt = request.task
        model = request.model
        if model is None:
            model = self.select_model(prompt)

        start_time = time.time()
        response_text = self.query(prompt, model=model)
        elapsed_ms = int((time.time() - start_time) * 1000)

        input_tokens = self._estimate_tokens(prompt)
        output_tokens = self._estimate_tokens(response_text)

        return ExecutionResponse(
            content=response_text,
            model=model,
            provider=self.provider_name,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost=0.0,
            latency_ms=elapsed_ms,
            metadata={
                "actual_model": self._get_actual_model(model),
                "using_fallback": self._using_fallback,
            },
        )

    def health_check(self) -> HealthStatus:
        """
        Check Antigrav availability and health.

        Returns:
            HealthStatus with availability and diagnostic info
        """
        health_data = self.health()
        return HealthStatus(
            available=health_data.get("available", False),
            latency_ms=health_data.get("latency_ms", -1),
            models=health_data.get("models", []),
            version=health_data.get("version"),
            error=health_data.get("error"),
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
                    display_name=name,
                    cost_per_1k_tokens=0.0,
                    max_context=config.context_length,
                    capabilities=[Capability.TEXT, Capability.CODE],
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
        model = request.model or "antigrav-base"
        input_tokens = self._estimate_tokens(request.task)
        output_tokens = min(request.max_tokens, 1000)

        return CostEstimate(
            provider=self.provider_name,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            estimated_cost=0.0,
            is_free=True,
        )

    # --- Legacy methods (preserved for backward compatibility) ---

    def execute_dict(self, task: dict) -> dict:
        """
        Execute a task via Antigrav (or Ollama fallback).

        Legacy dict-based interface. Prefer execute(ExecutionRequest) for new code.

        Args:
            task: Task dictionary with keys:
                - prompt: The prompt to send
                - model: Optional model to use (auto-selects if None)
                - stream: Whether to stream the response

        Returns:
            Result dictionary with keys:
                - response: Model response text
                - model: Model used
                - actual_model: Actual model name (differs in fallback mode)
                - tokens_used: Estimated tokens used
                - cost: Cost (0.0 for local models)
                - duration_ms: Execution time in milliseconds
                - using_fallback: Whether Ollama fallback was used

        Raises:
            RuntimeError: If no server is available
        """
        prompt = task.get("prompt", "")
        model = task.get("model")
        stream = task.get("stream", False)

        if model is None:
            model = self.select_model(prompt)

        start_time = time.time()
        response_text = self.query(prompt, model=model, stream=stream)
        elapsed_ms = int((time.time() - start_time) * 1000)

        tokens_used = (len(prompt) + len(response_text)) // 4

        return {
            "response": response_text,
            "model": model,
            "actual_model": self._get_actual_model(model),
            "tokens_used": tokens_used,
            "cost": 0.0,
            "duration_ms": elapsed_ms,
            "using_fallback": self._using_fallback,
        }

    def query(self, prompt: str, model: str = None, stream: bool = False) -> str:
        """
        Query Antigrav (or Ollama fallback) with auto-model selection.

        Args:
            prompt: The prompt to send
            model: Specific model to use (auto-selects if None)
            stream: Whether to stream the response

        Returns:
            Model response text

        Raises:
            RuntimeError: If no server is available
        """
        if model is None:
            model = self.select_model(prompt)

        host = self._get_active_host()
        actual_model = self._get_actual_model(model)

        # Verify we have a working server
        if not self._antigrav_available and not (
            self.fallback_to_ollama and self._check_ollama_server()
        ):
            raise RuntimeError(
                f"Antigrav server at {self.host} is unavailable.\n"
                + (
                    "Ollama fallback is disabled. Set ANTIGRAV_FALLBACK_OLLAMA=1 to enable."
                    if not self.fallback_to_ollama
                    else f"Ollama at {self.ollama_host} is also unavailable."
                )
            )

        start_time = time.time()

        try:
            response = self.client.post(
                f"{host}/api/generate",
                json={
                    "model": actual_model,
                    "prompt": prompt,
                    "stream": stream,
                },
            )
            response.raise_for_status()

            if stream:
                full_response = ""
                for line in response.iter_lines():
                    if line:
                        chunk = json.loads(line)
                        full_response += chunk.get("response", "")
                        if chunk.get("done"):
                            break
                result = full_response
            else:
                data = response.json()
                result = data.get("response", "")

            elapsed = time.time() - start_time
            audit_log(
                "antigrav_query",
                {
                    "model": model,
                    "actual_model": actual_model,
                    "prompt_length": len(prompt),
                    "response_length": len(result),
                    "elapsed_ms": int(elapsed * 1000),
                    "using_fallback": self._using_fallback,
                },
            )

            return result

        except httpx.HTTPError as e:
            raise RuntimeError(f"Query failed: {e}")

    def is_healthy(self) -> bool:
        """
        Check if Antigrav (or fallback) is available.

        Legacy bool interface. Prefer health_check() -> HealthStatus for new code.

        Returns:
            True if healthy, False otherwise
        """
        return self.health().get("available", False)

    def health(self) -> dict:
        """
        Check Antigrav availability and loaded models.

        Returns:
            Health status dict
        """
        start_time = time.time()

        antigrav_ok = self._check_antigrav_server()
        ollama_ok = self._check_ollama_server() if self.fallback_to_ollama else False

        version = "unknown"
        models = []

        if antigrav_ok:
            try:
                response = self.client.get(f"{self.host}/api/version")
                version = response.json().get("version", "unknown")
                models = self._get_models_from_server(self.host)
            except Exception:
                pass
        elif ollama_ok:
            try:
                response = self.client.get(f"{self.ollama_host}/api/version")
                version = f"ollama-{response.json().get('version', 'unknown')}"
                models = self._get_models_from_server(self.ollama_host)
            except Exception:
                pass

        latency = int((time.time() - start_time) * 1000)

        return {
            "available": antigrav_ok or ollama_ok,
            "antigrav_available": antigrav_ok,
            "ollama_fallback_available": ollama_ok,
            "using_fallback": not antigrav_ok and ollama_ok,
            "fallback_enabled": self.fallback_to_ollama,
            "models": models if models else list(MODEL_CATALOG.keys()),
            "model_count": len(models) if models else len(MODEL_CATALOG),
            "latency_ms": latency,
            "version": version,
            "antigrav_host": self.host,
            "ollama_host": self.ollama_host if self.fallback_to_ollama else None,
        }

    def _get_models_from_server(self, host: str) -> list[str]:
        """Get models from a server."""
        try:
            response = self.client.get(f"{host}/api/tags")
            response.raise_for_status()
            data = response.json()
            return [m.get("name", "") for m in data.get("models", [])]
        except (httpx.HTTPError, httpx.ConnectError):
            return []

    def list_models(self) -> list[str]:
        """
        Get available models as string list.

        Legacy interface. Prefer get_models() -> list[ModelInfo] for new code.

        Returns:
            List of model names (antigrav model names)
        """
        # Check cache
        if self._models_cache and (time.time() - self._cache_time) < self._cache_ttl:
            return self._models_cache

        host = self._get_active_host()
        server_models = self._get_models_from_server(host)

        if server_models:
            # Map back to antigrav model names if using fallback
            if self._using_fallback:
                # Return antigrav names that have available fallbacks
                models = []
                for name, config in MODEL_CATALOG.items():
                    if config.ollama_fallback in server_models:
                        models.append(name)
                self._models_cache = models if models else list(MODEL_CATALOG.keys())
            else:
                self._models_cache = server_models
        else:
            # Return catalog models as available (optimistic)
            self._models_cache = list(MODEL_CATALOG.keys())

        self._cache_time = time.time()
        return self._models_cache

    def estimate_cost_raw(self, task: dict) -> float:
        """
        Estimate task cost (legacy dict interface).

        Legacy interface. Prefer estimate_cost(ExecutionRequest) for new code.

        Args:
            task: Task dictionary with prompt and optional model

        Returns:
            Estimated cost (0.0 for local models)
        """
        return 0.0  # Antigrav and Ollama are local/free

    def select_model(self, task: str, complexity: str = None) -> str:
        """
        Select optimal model based on task and complexity.

        Args:
            task: Task description or prompt
            complexity: Optional explicit complexity (low/medium/high)

        Returns:
            Model name (antigrav model name)
        """
        task_lower = task.lower()

        detected_type = TaskType.GENERAL
        for task_type, keywords in TASK_KEYWORDS.items():
            if any(kw in task_lower for kw in keywords):
                detected_type = task_type
                break

        if complexity is None:
            if len(task) < 50:
                complexity = "low"
            elif len(task) < 200 or detected_type == TaskType.QUICK:
                complexity = "medium"
            else:
                complexity = "high"

        complexity_level = Complexity(complexity.lower())

        for model_name, config in MODEL_CATALOG.items():
            if detected_type in config.task_types:
                min_complexity, max_complexity = config.complexity_range
                if self._complexity_in_range(complexity_level, min_complexity, max_complexity):
                    return model_name

        # Fallback based on task type
        if detected_type == TaskType.CODE:
            return "antigrav-code"
        elif detected_type == TaskType.QUICK:
            return "antigrav-fast"
        return "antigrav-base"

    def _complexity_in_range(
        self, level: Complexity, min_level: Complexity, max_level: Complexity
    ) -> bool:
        """Check if complexity level is within range."""
        order = [Complexity.LOW, Complexity.MEDIUM, Complexity.HIGH]
        return order.index(min_level) <= order.index(level) <= order.index(max_level)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.client.close()


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Antigrav Embassy Adapter (Air-gapped AI)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    ANTIGRAV_ENABLED=1 python adapter.py query "what is 2+2"
    ANTIGRAV_ENABLED=1 python adapter.py query "analyze this code" --model antigrav-code
    ANTIGRAV_ENABLED=1 python adapter.py health
    ANTIGRAV_ENABLED=1 python adapter.py models

Environment Variables:
    ANTIGRAV_ENABLED=1           Required to use this adapter
    ANTIGRAV_HOST                Server URL (default: http://localhost:8080)
    ANTIGRAV_FALLBACK_OLLAMA=1   Fall back to Ollama if Antigrav unavailable
    OLLAMA_HOST                  Ollama URL (default: http://localhost:11434)
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Query command
    query_parser = subparsers.add_parser("query", help="Query Antigrav")
    query_parser.add_argument("prompt", help="Prompt to send")
    query_parser.add_argument(
        "--model",
        "-m",
        help="Model to use (antigrav-base, antigrav-code, antigrav-fast)",
    )
    query_parser.add_argument("--stream", action="store_true", help="Stream response")
    query_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # Health command
    subparsers.add_parser("health", help="Check Antigrav health")

    # Models command
    subparsers.add_parser("models", help="List available models")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    try:
        adapter = AntigravAdapter()
    except NotImplementedError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if args.command == "query":
        try:
            result = adapter.execute_dict(
                {
                    "prompt": args.prompt,
                    "model": args.model,
                    "stream": args.stream,
                }
            )
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print(result.get("response", ""))
                if result.get("using_fallback"):
                    print(
                        f"\n[Using Ollama fallback: {result.get('actual_model')}]",
                        file=sys.stderr,
                    )
        except RuntimeError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "health":
        health = adapter.health()
        print(json.dumps(health, indent=2))
        sys.exit(0 if health["available"] else 1)

    elif args.command == "models":
        models = adapter.list_models()
        health = adapter.health()
        if models:
            print(f"Available models (using_fallback={health.get('using_fallback', False)}):")
            print()
            for model in models:
                config = MODEL_CATALOG.get(model)
                if config:
                    fallback_info = (
                        f" -> {config.ollama_fallback}" if health.get("using_fallback") else ""
                    )
                    print(f"  {model}: {config.description}{fallback_info}")
                else:
                    print(f"  {model}")
        else:
            print("No models available", file=sys.stderr)
            print(f"Antigrav: {health.get('antigrav_host')}", file=sys.stderr)
            if health.get("fallback_enabled"):
                print(f"Ollama fallback: {health.get('ollama_host')}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
