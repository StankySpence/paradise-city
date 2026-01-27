#!/usr/bin/env python3
"""
Antigrav Embassy Adapter - Antigrav AI model interface.

STATUS: EXPERIMENTAL
    Antigrav integration is experimental and not enabled by default.
    Set ANTIGRAV_ENABLED=1 environment variable to test.

    Why experimental:
    - Antigrav is a specialized internal deployment
    - API compatibility varies by installation
    - Not available on standard setups

USAGE (when enabled):
    python adapter.py query "what is 2+2" [--model MODEL]
    python adapter.py health
    python adapter.py models

Antigrav is a local/self-hosted AI inference server that provides
high-performance model serving with custom model support.

Model Selection:
    - antigrav-base: General purpose model
    - antigrav-code: Code-focused model
    - antigrav-fast: Quick inference model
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

# Add parent paths for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "core"))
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
    cost_per_1k_tokens: float = 0.0  # Local models are free


# Model catalog with routing preferences
MODEL_CATALOG = {
    "antigrav-base": ModelConfig(
        name="antigrav-base",
        task_types=[TaskType.REASONING, TaskType.GENERAL],
        complexity_range=(Complexity.LOW, Complexity.HIGH),
        context_length=8192,
        description="General purpose model for varied tasks",
        cost_per_1k_tokens=0.0,
    ),
    "antigrav-code": ModelConfig(
        name="antigrav-code",
        task_types=[TaskType.CODE],
        complexity_range=(Complexity.LOW, Complexity.HIGH),
        context_length=16384,
        description="Code-focused model for programming tasks",
        cost_per_1k_tokens=0.0,
    ),
    "antigrav-fast": ModelConfig(
        name="antigrav-fast",
        task_types=[TaskType.QUICK, TaskType.GENERAL],
        complexity_range=(Complexity.LOW, Complexity.MEDIUM),
        context_length=4096,
        description="Fast inference for quick queries",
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
            "  - Antigrav is a specialized internal deployment\n"
            "  - API compatibility varies by installation\n"
            "  - Not available on standard setups\n"
            "\n"
            "To enable: export ANTIGRAV_ENABLED=1"
        )


class AntigravAdapter:
    """
    Adapter for Antigrav AI inference server.

    STATUS: EXPERIMENTAL
        This adapter is experimental and disabled by default.
        Set ANTIGRAV_ENABLED=1 to use.

    Routes requests to optimal model based on task type and complexity.
    Provides health checks and model management.
    """

    def __init__(self, host: str = None):
        """
        Initialize the Antigrav adapter.

        Args:
            host: Antigrav API endpoint (defaults to ANTIGRAV_HOST env or localhost:8080)

        Raises:
            NotImplementedError: If ANTIGRAV_ENABLED is not set
        """
        _check_antigrav_enabled()

        self.host = host or os.getenv("ANTIGRAV_HOST", "http://localhost:8080")
        self.host = self.host.rstrip("/")
        self.client = httpx.Client(timeout=120.0)
        self._models_cache: Optional[list[str]] = None
        self._cache_time: float = 0
        self._cache_ttl: float = 60.0  # Cache models list for 60 seconds

    def execute(self, task: dict) -> dict:
        """
        Execute a task via Antigrav.

        Args:
            task: Task dictionary with keys:
                - prompt: The prompt to send
                - model: Optional model to use (auto-selects if None)
                - stream: Whether to stream the response

        Returns:
            Result dictionary with keys:
                - response: Model response text
                - model: Model used
                - tokens_used: Estimated tokens used
                - cost: Cost (0.0 for local models)
                - duration_ms: Execution time in milliseconds

        Raises:
            RuntimeError: If Antigrav is unavailable or query fails
        """
        prompt = task.get("prompt", "")
        model = task.get("model")
        stream = task.get("stream", False)

        if model is None:
            model = self.select_model(prompt)

        response_text = self.query(prompt, model=model, stream=stream)

        # Estimate tokens (rough approximation: 4 chars per token)
        tokens_used = (len(prompt) + len(response_text)) // 4

        return {
            "response": response_text,
            "model": model,
            "tokens_used": tokens_used,
            "cost": self.estimate_cost(task),
            "duration_ms": 0,  # Set by query method timing
        }

    def query(self, prompt: str, model: str = None, stream: bool = False) -> str:
        """
        Query Antigrav with auto-model selection if not specified.

        Args:
            prompt: The prompt to send
            model: Specific model to use (auto-selects if None)
            stream: Whether to stream the response

        Returns:
            Model response text

        Raises:
            RuntimeError: If Antigrav is unavailable or query fails
        """
        if model is None:
            model = self.select_model(prompt)

        # Verify model is available
        available = self.get_models()
        if model not in available:
            # Try to find a fallback
            fallbacks = ["antigrav-base", "antigrav-fast", "antigrav-code"]
            model = next((m for m in fallbacks if m in available), None)
            if model is None and available:
                model = available[0]
            elif model is None:
                raise RuntimeError(f"No suitable model available. Have: {available}")

        start_time = time.time()

        try:
            response = self.client.post(
                f"{self.host}/api/generate",
                json={
                    "model": model,
                    "prompt": prompt,
                    "stream": stream,
                },
            )
            response.raise_for_status()

            if stream:
                # Handle streaming response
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
                    "prompt_length": len(prompt),
                    "response_length": len(result),
                    "elapsed_ms": int(elapsed * 1000),
                },
            )

            return result

        except httpx.HTTPError as e:
            raise RuntimeError(f"Antigrav query failed: {e}")

    def health_check(self) -> bool:
        """
        Check if Antigrav is available.

        Returns:
            True if Antigrav is healthy, False otherwise
        """
        return self.health().get("available", False)

    def health(self) -> dict:
        """
        Check Antigrav availability and loaded models.

        Returns:
            Health status dict with keys:
                - available: bool
                - models: list of model names
                - latency_ms: int
                - version: str (if available)
        """
        start_time = time.time()

        try:
            # Check if Antigrav is running
            response = self.client.get(f"{self.host}/api/version")
            response.raise_for_status()
            version = response.json().get("version", "unknown")

            # Get loaded models
            models = self.get_models()

            latency = int((time.time() - start_time) * 1000)

            return {
                "available": True,
                "models": models,
                "model_count": len(models),
                "latency_ms": latency,
                "version": version,
                "host": self.host,
            }

        except (httpx.HTTPError, httpx.ConnectError) as e:
            return {
                "available": False,
                "models": [],
                "model_count": 0,
                "latency_ms": -1,
                "version": None,
                "host": self.host,
                "error": str(e),
            }

    def get_models(self) -> list[str]:
        """
        Get available models.

        Returns:
            List of model names
        """
        # Check cache
        if self._models_cache and (time.time() - self._cache_time) < self._cache_ttl:
            return self._models_cache

        try:
            response = self.client.get(f"{self.host}/api/tags")
            response.raise_for_status()
            data = response.json()

            models = [m.get("name", "") for m in data.get("models", [])]

            # Update cache
            self._models_cache = models
            self._cache_time = time.time()

            return models

        except (httpx.HTTPError, httpx.ConnectError):
            return []

    def estimate_cost(self, task: dict) -> float:
        """
        Estimate task cost.

        Args:
            task: Task dictionary with prompt and optional model

        Returns:
            Estimated cost (0.0 for local Antigrav models)
        """
        # Antigrav is a local inference server, so cost is 0
        model = task.get("model", "antigrav-base")
        config = MODEL_CATALOG.get(model)

        if config is None:
            return 0.0

        # Estimate tokens (rough approximation: 4 chars per token)
        prompt = task.get("prompt", "")
        estimated_tokens = len(prompt) // 4 + 500  # Add buffer for response

        return (estimated_tokens / 1000) * config.cost_per_1k_tokens

    def select_model(self, task: str, complexity: str = None) -> str:
        """
        Select optimal model based on task and complexity.

        Args:
            task: Task description or prompt
            complexity: Optional explicit complexity (low/medium/high)

        Returns:
            Model name
        """
        task_lower = task.lower()

        # Detect task type from keywords
        detected_type = TaskType.GENERAL
        for task_type, keywords in TASK_KEYWORDS.items():
            if any(kw in task_lower for kw in keywords):
                detected_type = task_type
                break

        # Assess complexity if not provided
        if complexity is None:
            # Simple heuristics
            if len(task) < 50:
                complexity = "low"
            elif len(task) < 200 or detected_type == TaskType.QUICK:
                complexity = "medium"
            else:
                complexity = "high"

        complexity_level = Complexity(complexity.lower())

        # Find matching model
        available = self.get_models()

        for model_name, config in MODEL_CATALOG.items():
            if detected_type in config.task_types:
                min_complexity, max_complexity = config.complexity_range
                if self._complexity_in_range(complexity_level, min_complexity, max_complexity):
                    # Check if available
                    if model_name in available or any(model_name in m for m in available):
                        return model_name

        # Fallback to first available
        if available:
            # Prefer base model for fallback
            preferred_order = ["antigrav-base", "antigrav-fast", "antigrav-code"]
            for preferred in preferred_order:
                if any(preferred in m for m in available):
                    return next(m for m in available if preferred in m)
            return available[0]

        # Last resort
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
        description="Antigrav Embassy Adapter",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python adapter.py query "what is 2+2"
    python adapter.py query "analyze this code" --model antigrav-code
    python adapter.py health
    python adapter.py models
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Query command
    query_parser = subparsers.add_parser("query", help="Query Antigrav")
    query_parser.add_argument("prompt", help="Prompt to send")
    query_parser.add_argument("--model", "-m", help="Specific model to use")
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

    adapter = AntigravAdapter()

    if args.command == "query":
        try:
            result = adapter.query(args.prompt, model=args.model, stream=args.stream)
            if args.json:
                print(
                    json.dumps(
                        {
                            "response": result,
                            "model": args.model or adapter.select_model(args.prompt),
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
        models = adapter.get_models()
        if models:
            for model in models:
                config = MODEL_CATALOG.get(model)
                if config:
                    print(f"{model}: {config.description}")
                else:
                    print(model)
        else:
            print("No models available (is Antigrav running?)", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
