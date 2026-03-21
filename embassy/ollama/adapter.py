#!/usr/bin/env python3
"""
Ollama Embassy Adapter - Local AI model interface.

USAGE:
    python adapter.py query "what is 2+2" [--model MODEL] [--auto]
    python adapter.py health
    python adapter.py models

Routes to optimal local model based on task type and complexity.

Model Selection:
    - nemotron-3-nano: Complex reasoning, architecture
    - llama3.2:3b: Quick queries, simple tasks
    - codellama:7b: Code analysis, implementation
    - deepseek-r1:1.5b: Syntax fixes, formatting
"""

import argparse
import json
import sys
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Iterator, Optional

import httpx

# Import base types for capability reporting
from embassy.base import Capability, StreamChunk

# Add parent paths for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "core"))
try:
    from security import audit_log
except ImportError:

    def audit_log(*args: object, **kwargs: object) -> None:  # pyright: ignore[reportUnusedVariable]
        pass  # noqa: ARG001


class TaskType(Enum):
    """Types of tasks for model selection."""

    REASONING = "reasoning"
    QUICK = "quick"
    CODE = "code"
    SYNTAX = "syntax"
    GENERAL = "general"


class Complexity(Enum):
    """Task complexity levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass
class ModelConfig:
    """Configuration for an Ollama model."""

    name: str
    task_types: list[TaskType]
    complexity_range: tuple[Complexity, Complexity]
    context_length: int
    description: str


# Model catalog with routing preferences
MODEL_CATALOG = {
    "nemotron-3-nano": ModelConfig(
        name="nemotron-3-nano",
        task_types=[TaskType.REASONING, TaskType.GENERAL],
        complexity_range=(Complexity.MEDIUM, Complexity.HIGH),
        context_length=8192,
        description="Complex reasoning, architecture decisions",
    ),
    "llama3.2:3b": ModelConfig(
        name="llama3.2:3b",
        task_types=[TaskType.QUICK, TaskType.GENERAL],
        complexity_range=(Complexity.LOW, Complexity.MEDIUM),
        context_length=8192,
        description="Quick queries, simple tasks",
    ),
    "codellama:7b": ModelConfig(
        name="codellama:7b",
        task_types=[TaskType.CODE],
        complexity_range=(Complexity.LOW, Complexity.HIGH),
        context_length=16384,
        description="Code analysis, implementation",
    ),
    "deepseek-r1:1.5b": ModelConfig(
        name="deepseek-r1:1.5b",
        task_types=[TaskType.SYNTAX],
        complexity_range=(Complexity.LOW, Complexity.LOW),
        context_length=4096,
        description="Syntax fixes, formatting",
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
    TaskType.SYNTAX: ["format", "lint", "syntax", "fix typo", "spacing", "indent"],
}


class OllamaAdapter:
    """
    Adapter for Ollama local AI models.

    Routes requests to optimal model based on task type and complexity.
    Provides health checks, model management, and streaming support.
    """

    def __init__(self, host: str = "http://localhost:11434"):
        """
        Initialize the Ollama adapter.

        Args:
            host: Ollama API endpoint
        """
        self.host = host.rstrip("/")
        self.client = httpx.Client(timeout=120.0)
        self._models_cache: Optional[list[str]] = None
        self._cache_time: float = 0
        self._cache_ttl: float = 60.0  # Cache models list for 60 seconds

    @property
    def capabilities(self) -> set[Capability]:
        """
        Return provider capabilities as a set of Capability enums.

        Returns:
            Set of Capability enums this provider supports
        """
        return {
            Capability.TEXT,
            Capability.CODE,
            Capability.STREAMING,
            Capability.EMBEDDINGS,
        }

    def query(self, prompt: str, model: str | None = None, stream: bool = False, json_mode: bool = False) -> str:
        """
        Query Ollama with auto-model selection if not specified.

        Args:
            prompt: The prompt to send
            model: Specific model to use (auto-selects if None)
            stream: Whether to stream the response
            json_mode: Whether to request JSON-formatted output via Ollama format field

        Returns:
            Model response text

        Raises:
            RuntimeError: If Ollama is unavailable or query fails
        """
        if model is None:
            model = self.select_model(prompt)

        # Verify model is available
        available = self.list_models()
        if model not in available:
            # Try to find a fallback
            fallbacks = ["llama3.2:3b", "llama3.2", "llama3", "codellama:7b"]
            model = next((m for m in fallbacks if m in available), None)
            if model is None:
                raise RuntimeError(f"No suitable model available. Have: {available}")

        start_time = time.time()

        try:
            payload: dict = {
                "model": model,
                "prompt": prompt,
                "stream": stream,
            }
            if json_mode:
                payload["format"] = "json"
            if "qwen3" in model:
                payload["think"] = False

            response = self.client.post(
                f"{self.host}/api/generate",
                json=payload,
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
                "ollama_query",
                {
                    "model": model,
                    "prompt_length": len(prompt),
                    "response_length": len(result),
                    "elapsed_ms": int(elapsed * 1000),
                },
            )

            return result

        except httpx.HTTPError as e:
            raise RuntimeError(f"Ollama query failed: {e}")

    def query_json(self, prompt: str, schema: Optional[dict] = None) -> dict:
        """
        Query Ollama and parse response as JSON.

        Appends JSON formatting instructions to the prompt, calls the existing
        query method, and validates/parses the JSON response.

        Args:
            prompt: The prompt to send
            schema: Optional JSON schema to include in instructions

        Returns:
            Parsed JSON response as dict

        Raises:
            RuntimeError: If Ollama is unavailable or query fails
            json.JSONDecodeError: If response is not valid JSON
        """
        # Append JSON formatting instructions
        json_prompt = prompt + "\n\nPlease respond with valid JSON only, no additional text."
        if schema:
            json_prompt += f"\n\nFollow this JSON schema: {json.dumps(schema)}"

        # Call query with json_mode=True so Ollama enforces JSON output natively
        response = self.query(json_prompt, json_mode=True)

        # Strip markdown code blocks if present
        response = response.strip()
        if response.startswith("```json"):
            response = response[7:]
        if response.startswith("```"):
            response = response[3:]
        if response.endswith("```"):
            response = response[:-3]
        response = response.strip()

        # Parse and validate JSON
        try:
            return json.loads(response)
        except json.JSONDecodeError as e:
            audit_log(
                "ollama_json_parse_failed",
                {
                    "error": str(e),
                    "response_preview": response[:200],
                },
                level="ERROR",
            )
            raise

    def query_with_retry(self, prompt: str, max_retries: int = 3) -> str:
        """
        Query Ollama with exponential backoff retry on connection errors.

        Retries on connection errors with delays: 0.5s, 1s, 2s.

        Args:
            prompt: The prompt to send
            max_retries: Maximum number of retry attempts (default: 3)

        Returns:
            Model response text

        Raises:
            RuntimeError: If all retry attempts fail
        """
        last_error = None
        delays = [0.5, 1.0, 2.0]

        for attempt in range(max_retries):
            try:
                return self.query(prompt)
            except (httpx.ConnectError, httpx.TimeoutException) as e:
                last_error = e
                if attempt < max_retries - 1:
                    delay = delays[min(attempt, len(delays) - 1)]
                    audit_log(
                        "ollama_retry",
                        {
                            "attempt": attempt + 1,
                            "max_retries": max_retries,
                            "delay_s": delay,
                            "error": str(e),
                        },
                        level="WARNING",
                    )
                    time.sleep(delay)
                else:
                    # Final attempt failed
                    audit_log(
                        "ollama_retry_exhausted",
                        {
                            "attempts": max_retries,
                            "error": str(e),
                        },
                        level="ERROR",
                    )

        raise RuntimeError(f"Ollama query failed after {max_retries} retries: {last_error}")

    def get_model_info(self, model_name: str) -> dict:
        """
        Get model information from Ollama.

        Queries Ollama's /api/show endpoint to retrieve model metadata
        including context length and capabilities.

        Args:
            model_name: Name of the model to query

        Returns:
            Dict with keys:
                - context_length: int (model's context window size)
                - capabilities: dict (model-specific capabilities)
                - parameters: str (model parameter count, e.g., "7B")
                - family: str (model family, e.g., "llama")

        Raises:
            RuntimeError: If Ollama is unavailable or model not found
        """
        try:
            response = self.client.post(
                f"{self.host}/api/show",
                json={"name": model_name},
            )
            response.raise_for_status()
            data = response.json()

            # Extract relevant fields
            model_info = data.get("modelinfo", {})
            parameters = data.get("parameters", {})

            return {
                "context_length": model_info.get("num_ctx", 4096),
                "capabilities": {
                    "family": model_info.get("general.architecture", "unknown"),
                    "parameter_size": model_info.get("general.parameter_count", "unknown"),
                },
                "parameters": parameters,
                "family": model_info.get("general.architecture", "unknown"),
            }

        except httpx.HTTPError as e:
            raise RuntimeError(f"Failed to get model info for {model_name}: {e}")

    def execute_stream(self, prompt: str, model: str | None = None) -> Iterator[StreamChunk]:
        """
        Stream response chunks from Ollama.

        Uses Ollama's streaming API to yield chunks as they arrive,
        providing real-time output for long-running generations.

        Args:
            prompt: The prompt to send
            model: Specific model to use (auto-selects if None)

        Yields:
            StreamChunk objects with partial responses

        Raises:
            RuntimeError: If Ollama is unavailable or streaming fails
        """
        if model is None:
            model = self.select_model(prompt)

        # Verify model is available
        available = self.list_models()
        if model not in available:
            fallbacks = ["llama3.2:3b", "llama3.2", "llama3", "codellama:7b"]
            model = next((m for m in fallbacks if m in available), None)
            if model is None:
                raise RuntimeError(f"No suitable model available. Have: {available}")

        try:
            with self.client.stream(
                "POST",
                f"{self.host}/api/generate",
                json={
                    "model": model,
                    "prompt": prompt,
                    "stream": True,
                },
            ) as response:
                response.raise_for_status()

                for line in response.iter_lines():
                    if line:
                        chunk_data = json.loads(line)
                        content = chunk_data.get("response", "")
                        done = chunk_data.get("done", False)

                        yield StreamChunk(
                            content=content,
                            done=done,
                            model=model,
                            metadata={
                                "eval_count": chunk_data.get("eval_count"),
                                "eval_duration": chunk_data.get("eval_duration"),
                            }
                            if done
                            else None,
                        )

                        if done:
                            break

        except httpx.HTTPError as e:
            raise RuntimeError(f"Ollama streaming failed: {e}")

    def health(self) -> dict:
        """
        Check Ollama availability and loaded models.

        Returns:
            Health status dict with keys:
                - available: bool
                - models: list of model names
                - latency_ms: int
                - version: str (if available)
        """
        start_time = time.time()

        try:
            # Check if Ollama is running
            response = self.client.get(f"{self.host}/api/version")
            response.raise_for_status()
            version = response.json().get("version", "unknown")

            # Get loaded models
            models = self.list_models()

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

    def list_models(self) -> list[str]:
        """
        List available models.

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

    def select_model(self, task: str, complexity: str | None = None) -> str:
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
            elif len(task) < 200 or detected_type in [TaskType.QUICK, TaskType.SYNTAX]:
                complexity = "medium"
            else:
                complexity = "high"

        complexity_level = Complexity(complexity.lower())

        # Find matching model
        available = self.list_models()

        for model_name, config in MODEL_CATALOG.items():
            if detected_type in config.task_types:
                min_complexity, max_complexity = config.complexity_range
                if self._complexity_in_range(complexity_level, min_complexity, max_complexity):
                    # Check if available
                    if model_name in available or any(model_name in m for m in available):
                        return model_name

        # Fallback to first available
        if available:
            # Prefer smaller models for fallback
            preferred_order = ["llama3.2:3b", "llama3.2", "codellama:7b", "nemotron-3-nano"]
            for preferred in preferred_order:
                if any(preferred in m for m in available):
                    return next(m for m in available if preferred in m)
            return available[0]

        # Last resort
        return "llama3.2:3b"

    def _complexity_in_range(
        self, level: Complexity, min_level: Complexity, max_level: Complexity
    ) -> bool:
        """Check if complexity level is within range."""
        order = [Complexity.LOW, Complexity.MEDIUM, Complexity.HIGH]
        return order.index(min_level) <= order.index(level) <= order.index(max_level)

    def generate_embedding(self, text: str, model: str = "nomic-embed-text") -> list[float]:
        """
        Generate embeddings for text.

        Args:
            text: Text to embed
            model: Embedding model to use

        Returns:
            Embedding vector
        """
        try:
            response = self.client.post(
                f"{self.host}/api/embeddings",
                json={"model": model, "prompt": text},
            )
            response.raise_for_status()
            return response.json().get("embedding", [])
        except httpx.HTTPError as e:
            raise RuntimeError(f"Embedding generation failed: {e}")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.client.close()


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Ollama Embassy Adapter",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python adapter.py query "what is 2+2" --auto
    python adapter.py query "analyze this code" --model codellama:7b
    python adapter.py health
    python adapter.py models
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Query command
    query_parser = subparsers.add_parser("query", help="Query Ollama")
    query_parser.add_argument("prompt", help="Prompt to send")
    query_parser.add_argument("--model", "-m", help="Specific model to use")
    query_parser.add_argument("--auto", action="store_true", help="Auto-select model")
    query_parser.add_argument("--stream", action="store_true", help="Stream response")
    query_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # Health command
    subparsers.add_parser("health", help="Check Ollama health")

    # Models command
    subparsers.add_parser("models", help="List available models")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    adapter = OllamaAdapter()

    if args.command == "query":
        model = None if args.auto else args.model
        try:
            result = adapter.query(args.prompt, model=model, stream=args.stream)
            if args.json:
                print(
                    json.dumps(
                        {
                            "response": result,
                            "model": model or adapter.select_model(args.prompt),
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
        models = adapter.list_models()
        if models:
            for model in models:
                config = MODEL_CATALOG.get(model)
                if config:
                    print(f"{model}: {config.description}")
                else:
                    print(model)
        else:
            print("No models available (is Ollama running?)", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
