#!/usr/bin/env python3
"""
Kiro Embassy Adapter - Kiro AI model interface.

STATUS: EXPERIMENTAL
    Kiro integration is experimental and not enabled by default.
    Set KIRO_ENABLED=1 environment variable to test.

    Why experimental:
    - Kiro API is not publicly available
    - Integration requires special authentication
    - Protocol may change

USAGE (when enabled):
    python adapter.py query "what is 2+2" [--model MODEL]
    python adapter.py health
    python adapter.py models

Kiro is an AI-powered development assistant that provides
intelligent code assistance and reasoning capabilities.

Model Selection:
    - kiro-standard: Standard reasoning model
    - kiro-advanced: Advanced reasoning for complex tasks
    - kiro-quick: Fast responses for simple queries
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
    PLANNING = "planning"
    GENERAL = "general"


class Complexity(Enum):
    """Task complexity levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass
class ModelConfig:
    """Configuration for a Kiro model."""

    name: str
    task_types: list[TaskType]
    complexity_range: tuple[Complexity, Complexity]
    context_length: int
    description: str
    cost_per_1k_tokens: float = 0.001  # Nominal cost for tracking


# Model catalog with routing preferences
MODEL_CATALOG = {
    "kiro-standard": ModelConfig(
        name="kiro-standard",
        task_types=[TaskType.REASONING, TaskType.CODE, TaskType.GENERAL],
        complexity_range=(Complexity.LOW, Complexity.HIGH),
        context_length=32768,
        description="Standard reasoning model for varied tasks",
        cost_per_1k_tokens=0.001,
    ),
    "kiro-advanced": ModelConfig(
        name="kiro-advanced",
        task_types=[TaskType.REASONING, TaskType.PLANNING],
        complexity_range=(Complexity.MEDIUM, Complexity.HIGH),
        context_length=65536,
        description="Advanced reasoning for complex planning and architecture",
        cost_per_1k_tokens=0.003,
    ),
    "kiro-quick": ModelConfig(
        name="kiro-quick",
        task_types=[TaskType.QUICK, TaskType.GENERAL],
        complexity_range=(Complexity.LOW, Complexity.MEDIUM),
        context_length=8192,
        description="Fast responses for simple queries",
        cost_per_1k_tokens=0.0005,
    ),
}

# Task type detection keywords
TASK_KEYWORDS = {
    TaskType.REASONING: ["why", "how would", "explain", "analyze", "understand"],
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
    TaskType.PLANNING: ["architect", "design", "strategy", "plan", "structure", "organize"],
}


def _check_kiro_enabled():
    """Check if Kiro integration is enabled."""
    if not os.getenv("KIRO_ENABLED"):
        raise NotImplementedError(
            "Kiro integration is experimental. "
            "Set KIRO_ENABLED=1 environment variable to enable.\n"
            "\n"
            "Why experimental:\n"
            "  - Kiro API is not publicly available\n"
            "  - Integration requires special authentication\n"
            "  - Protocol may change\n"
            "\n"
            "To enable: export KIRO_ENABLED=1"
        )


class KiroAdapter:
    """
    Adapter for Kiro AI development assistant.

    STATUS: EXPERIMENTAL
        This adapter is experimental and disabled by default.
        Set KIRO_ENABLED=1 to use.

    Routes requests to optimal model based on task type and complexity.
    Provides health checks and model management.
    """

    def __init__(self, host: str = None):
        """
        Initialize the Kiro adapter.

        Args:
            host: Kiro API endpoint (defaults to KIRO_HOST env or localhost:9000)

        Raises:
            NotImplementedError: If KIRO_ENABLED is not set
        """
        _check_kiro_enabled()

        self.host = host or os.getenv("KIRO_HOST", "http://localhost:9000")
        self.host = self.host.rstrip("/")
        self.api_key = os.getenv("KIRO_API_KEY")
        self.client = httpx.Client(timeout=180.0)  # Longer timeout for complex reasoning
        self._models_cache: Optional[list[str]] = None
        self._cache_time: float = 0
        self._cache_ttl: float = 60.0  # Cache models list for 60 seconds

    def _get_headers(self) -> dict:
        """Get request headers including authentication if available."""
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def execute(self, task: dict) -> dict:
        """
        Execute a task via Kiro.

        Args:
            task: Task dictionary with keys:
                - prompt: The prompt to send
                - model: Optional model to use (auto-selects if None)
                - stream: Whether to stream the response
                - context: Optional additional context

        Returns:
            Result dictionary with keys:
                - response: Model response text
                - model: Model used
                - tokens_used: Estimated tokens used
                - cost: Estimated cost
                - duration_ms: Execution time in milliseconds

        Raises:
            RuntimeError: If Kiro is unavailable or query fails
        """
        prompt = task.get("prompt", "")
        model = task.get("model")
        stream = task.get("stream", False)
        context = task.get("context", {})

        if model is None:
            model = self.select_model(prompt)

        start_time = time.time()
        response_text = self.query(prompt, model=model, stream=stream, context=context)
        elapsed_ms = int((time.time() - start_time) * 1000)

        # Estimate tokens (rough approximation: 4 chars per token)
        tokens_used = (len(prompt) + len(response_text)) // 4

        return {
            "response": response_text,
            "model": model,
            "tokens_used": tokens_used,
            "cost": self.estimate_cost({"prompt": prompt, "model": model}),
            "duration_ms": elapsed_ms,
        }

    def query(
        self, prompt: str, model: str = None, stream: bool = False, context: dict = None
    ) -> str:
        """
        Query Kiro with auto-model selection if not specified.

        Args:
            prompt: The prompt to send
            model: Specific model to use (auto-selects if None)
            stream: Whether to stream the response
            context: Optional additional context for the query

        Returns:
            Model response text

        Raises:
            RuntimeError: If Kiro is unavailable or query fails
        """
        if model is None:
            model = self.select_model(prompt)

        # Verify model is available
        available = self.get_models()
        if model not in available:
            # Try to find a fallback
            fallbacks = ["kiro-standard", "kiro-quick", "kiro-advanced"]
            model = next((m for m in fallbacks if m in available), None)
            if model is None and available:
                model = available[0]
            elif model is None:
                raise RuntimeError(f"No suitable model available. Have: {available}")

        start_time = time.time()

        try:
            request_body = {
                "model": model,
                "prompt": prompt,
                "stream": stream,
            }

            if context:
                request_body["context"] = context

            response = self.client.post(
                f"{self.host}/api/generate",
                json=request_body,
                headers=self._get_headers(),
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
                "kiro_query",
                {
                    "model": model,
                    "prompt_length": len(prompt),
                    "response_length": len(result),
                    "elapsed_ms": int(elapsed * 1000),
                },
            )

            return result

        except httpx.HTTPError as e:
            raise RuntimeError(f"Kiro query failed: {e}")

    def health_check(self) -> bool:
        """
        Check if Kiro is available.

        Returns:
            True if Kiro is healthy, False otherwise
        """
        return self.health().get("available", False)

    def health(self) -> dict:
        """
        Check Kiro availability and loaded models.

        Returns:
            Health status dict with keys:
                - available: bool
                - models: list of model names
                - latency_ms: int
                - version: str (if available)
        """
        start_time = time.time()

        try:
            # Check if Kiro is running
            response = self.client.get(
                f"{self.host}/api/health",
                headers=self._get_headers(),
            )
            response.raise_for_status()
            data = response.json()
            version = data.get("version", "unknown")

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
                "authenticated": self.api_key is not None,
            }

        except (httpx.HTTPError, httpx.ConnectError) as e:
            return {
                "available": False,
                "models": [],
                "model_count": 0,
                "latency_ms": -1,
                "version": None,
                "host": self.host,
                "authenticated": self.api_key is not None,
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
            response = self.client.get(
                f"{self.host}/api/models",
                headers=self._get_headers(),
            )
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
            Estimated cost based on model pricing
        """
        model = task.get("model", "kiro-standard")
        config = MODEL_CATALOG.get(model)

        if config is None:
            config = MODEL_CATALOG["kiro-standard"]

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
            # Prefer standard model for fallback
            preferred_order = ["kiro-standard", "kiro-quick", "kiro-advanced"]
            for preferred in preferred_order:
                if any(preferred in m for m in available):
                    return next(m for m in available if preferred in m)
            return available[0]

        # Last resort
        return "kiro-standard"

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
        description="Kiro Embassy Adapter",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python adapter.py query "what is 2+2"
    python adapter.py query "design a REST API" --model kiro-advanced
    python adapter.py health
    python adapter.py models
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Query command
    query_parser = subparsers.add_parser("query", help="Query Kiro")
    query_parser.add_argument("prompt", help="Prompt to send")
    query_parser.add_argument("--model", "-m", help="Specific model to use")
    query_parser.add_argument("--stream", action="store_true", help="Stream response")
    query_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # Health command
    subparsers.add_parser("health", help="Check Kiro health")

    # Models command
    subparsers.add_parser("models", help="List available models")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    adapter = KiroAdapter()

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
            print("No models available (is Kiro running?)", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
