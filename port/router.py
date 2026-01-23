#!/usr/bin/env python3
"""
Port Router - Multi-model routing based on task, sensitivity, and cost.

USAGE:
    python router.py route --task "simple question" --sensitivity public
    python router.py route --task "analyze code" --sensitivity internal
    python router.py execute --task "what is python"

Routes to optimal provider:
    - OLLAMA: Local, free, private
    - GEMINI: Cloud, fast, cost-effective
    - CLAUDE: Cloud, best reasoning, expensive

Sensitivity levels:
    - PUBLIC: Any provider OK
    - INTERNAL: Prefer local, cloud OK
    - CONFIDENTIAL: Local only
    - RESTRICTED: Local only + audit trail
"""

import argparse
import json
import os
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional

# Add parent paths for imports
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "core"))

try:
    from embassies.ollama.adapter import OllamaAdapter
except ImportError:
    OllamaAdapter = None

try:
    from security import audit_log
except ImportError:
    def audit_log(event: str, details: dict, level: str = "INFO"):
        pass

try:
    from cost_tracker import CostTracker
except ImportError:
    CostTracker = None


class ModelProvider(Enum):
    """Available model providers."""
    OLLAMA = "ollama"
    GEMINI = "gemini"
    CLAUDE = "claude"


class SensitivityLevel(Enum):
    """Data sensitivity levels for routing decisions."""
    PUBLIC = "public"          # Any provider OK
    INTERNAL = "internal"      # Prefer local, cloud OK
    CONFIDENTIAL = "confidential"  # Local only
    RESTRICTED = "restricted"  # Local only + audit trail


@dataclass
class ProviderConfig:
    """Configuration for a model provider."""
    provider: ModelProvider
    models: dict[str, float]  # model_name -> cost_per_1k_tokens
    max_tokens: int
    supports_streaming: bool
    privacy_safe: bool


# Provider configurations with cost per 1K tokens
PROVIDER_CONFIGS = {
    ModelProvider.OLLAMA: ProviderConfig(
        provider=ModelProvider.OLLAMA,
        models={
            "nemotron-3-nano": 0.0,
            "llama3.2:3b": 0.0,
            "codellama:7b": 0.0,
            "deepseek-r1:1.5b": 0.0,
        },
        max_tokens=8192,
        supports_streaming=True,
        privacy_safe=True,
    ),
    ModelProvider.GEMINI: ProviderConfig(
        provider=ModelProvider.GEMINI,
        models={
            "gemini-flash": 0.0001,
            "gemini-pro": 0.0005,
        },
        max_tokens=32768,
        supports_streaming=True,
        privacy_safe=False,
    ),
    ModelProvider.CLAUDE: ProviderConfig(
        provider=ModelProvider.CLAUDE,
        models={
            "claude-haiku": 0.00025,
            "claude-sonnet": 0.003,
            "claude-opus": 0.015,
        },
        max_tokens=200000,
        supports_streaming=True,
        privacy_safe=False,
    ),
}

# Complexity indicators in prompts
COMPLEXITY_INDICATORS = {
    "high": [
        "architect", "design system", "complex", "multiple", "integrate",
        "strategy", "comprehensive", "full implementation", "refactor entire",
    ],
    "medium": [
        "analyze", "explain", "implement", "review", "compare", "debug",
    ],
    "low": [
        "what is", "define", "simple", "quick", "brief", "format", "fix",
    ],
}


class ModelRouter:
    """
    Routes requests to optimal model provider based on:
    - Task complexity
    - Data sensitivity
    - Cost optimization
    - Provider availability
    """

    def __init__(self, prefer_local: bool = True):
        """
        Initialize the model router.

        Args:
            prefer_local: Prefer local (Ollama) models when possible
        """
        self.prefer_local = prefer_local
        self.ollama: Optional[OllamaAdapter] = None
        self.cost_tracker: Optional[CostTracker] = None
        self._init_providers()

    def _init_providers(self):
        """Initialize available providers."""
        # Initialize Ollama
        if OllamaAdapter:
            self.ollama = OllamaAdapter()
            health = self.ollama.health()
            if not health.get("available"):
                self.ollama = None

        # Initialize cost tracker
        if CostTracker:
            self.cost_tracker = CostTracker()

    def route(
        self,
        task: str,
        sensitivity: str = "internal",
        prefer_local: bool = None,
    ) -> tuple[ModelProvider, str]:
        """
        Route to optimal provider/model.

        Args:
            task: Task description or prompt
            sensitivity: Data sensitivity level
            prefer_local: Override instance preference

        Returns:
            Tuple of (provider, model_name)
        """
        prefer_local = prefer_local if prefer_local is not None else self.prefer_local

        try:
            sensitivity_level = SensitivityLevel(sensitivity.lower())
        except ValueError:
            sensitivity_level = SensitivityLevel.INTERNAL

        # Check sensitivity constraints
        if sensitivity_level in [SensitivityLevel.CONFIDENTIAL, SensitivityLevel.RESTRICTED]:
            # Must use local
            if self.ollama:
                model = self.ollama.select_model(task)
                return (ModelProvider.OLLAMA, model)
            else:
                raise RuntimeError(
                    f"Sensitivity level {sensitivity} requires local model, "
                    "but Ollama is not available"
                )

        # Assess complexity
        complexity = self._assess_complexity(task)

        # Route based on complexity and preference
        if prefer_local and self.ollama:
            # Try local first
            if complexity in ["low", "medium"]:
                model = self.ollama.select_model(task, complexity)
                return (ModelProvider.OLLAMA, model)
            elif complexity == "high":
                # High complexity might need cloud
                # Check if task seems to need large context
                if len(task) > 4000:
                    # Needs larger context - use Claude
                    return (ModelProvider.CLAUDE, "claude-sonnet")
                else:
                    # Try nemotron for reasoning
                    return (ModelProvider.OLLAMA, "nemotron-3-nano")

        # Cloud routing
        if complexity == "low":
            return (ModelProvider.GEMINI, "gemini-flash")
        elif complexity == "medium":
            return (ModelProvider.CLAUDE, "claude-haiku")
        else:
            return (ModelProvider.CLAUDE, "claude-sonnet")

    def execute(
        self,
        task: str,
        sensitivity: str = "internal",
        prefer_local: bool = None,
    ) -> str:
        """
        Route and execute in one call.

        Args:
            task: Task/prompt to execute
            sensitivity: Data sensitivity level
            prefer_local: Override instance preference

        Returns:
            Model response
        """
        provider, model = self.route(task, sensitivity, prefer_local)

        try:
            sensitivity_level = SensitivityLevel(sensitivity.lower())
        except ValueError:
            sensitivity_level = SensitivityLevel.INTERNAL

        # Audit if restricted
        if sensitivity_level == SensitivityLevel.RESTRICTED:
            audit_log("restricted_query", {
                "provider": provider.value,
                "model": model,
                "task_length": len(task),
            }, level="WARN")

        # Execute based on provider
        if provider == ModelProvider.OLLAMA:
            if not self.ollama:
                raise RuntimeError("Ollama not available")
            result = self.ollama.query(task, model=model)
            self._track_cost(provider, model, len(task), len(result))
            return result

        elif provider == ModelProvider.GEMINI:
            return self._execute_gemini(task, model)

        elif provider == ModelProvider.CLAUDE:
            return self._execute_claude(task, model)

        raise RuntimeError(f"Unknown provider: {provider}")

    def _assess_complexity(self, task: str) -> str:
        """
        Assess task complexity from prompt content.

        Args:
            task: Task description

        Returns:
            Complexity level: "low", "medium", or "high"
        """
        task_lower = task.lower()

        # Check for high complexity indicators
        for indicator in COMPLEXITY_INDICATORS["high"]:
            if indicator in task_lower:
                return "high"

        # Check for medium complexity indicators
        for indicator in COMPLEXITY_INDICATORS["medium"]:
            if indicator in task_lower:
                return "medium"

        # Check for low complexity indicators
        for indicator in COMPLEXITY_INDICATORS["low"]:
            if indicator in task_lower:
                return "low"

        # Default based on length
        if len(task) < 100:
            return "low"
        elif len(task) < 500:
            return "medium"
        else:
            return "high"

    def _execute_gemini(self, task: str, model: str) -> str:
        """
        Execute via Gemini (Antigrav integration point).

        Args:
            task: Task to execute
            model: Gemini model name

        Returns:
            Model response
        """
        # Placeholder for Antigrav integration
        # In production, this would call the Antigrav embassy
        raise NotImplementedError(
            "Gemini execution requires Antigrav embassy. "
            "Use: python -m antigrav query --prompt '...' --model gemini-flash"
        )

    def _execute_claude(self, task: str, model: str) -> str:
        """
        Execute via Claude API.

        Args:
            task: Task to execute
            model: Claude model name

        Returns:
            Model response
        """
        # Placeholder for Claude API integration
        # In production, this would call Claude directly or via MCP
        raise NotImplementedError(
            "Claude execution requires API integration. "
            "Use Claude Code directly for complex tasks."
        )

    def _track_cost(
        self,
        provider: ModelProvider,
        model: str,
        input_tokens: int,
        output_tokens: int,
    ):
        """Track usage cost."""
        if not self.cost_tracker:
            return

        config = PROVIDER_CONFIGS.get(provider)
        if not config:
            return

        cost_per_1k = config.models.get(model, 0.0)
        total_tokens = (input_tokens + output_tokens) // 4  # Rough char to token
        cost = (total_tokens / 1000) * cost_per_1k

        self.cost_tracker.record(provider.value, model, total_tokens, cost)

    def get_provider_status(self) -> dict:
        """
        Get status of all providers.

        Returns:
            Dict with provider status information
        """
        status = {}

        # Ollama status
        if self.ollama:
            health = self.ollama.health()
            status["ollama"] = {
                "available": health.get("available", False),
                "models": health.get("models", []),
                "latency_ms": health.get("latency_ms"),
            }
        else:
            status["ollama"] = {"available": False, "models": []}

        # Gemini status (check env var)
        status["gemini"] = {
            "available": bool(os.environ.get("GEMINI_API_KEY")),
            "models": list(PROVIDER_CONFIGS[ModelProvider.GEMINI].models.keys()),
        }

        # Claude status (check env var)
        status["claude"] = {
            "available": bool(os.environ.get("ANTHROPIC_API_KEY")),
            "models": list(PROVIDER_CONFIGS[ModelProvider.CLAUDE].models.keys()),
        }

        return status

    def estimate_cost(
        self,
        task: str,
        provider: ModelProvider = None,
        model: str = None,
    ) -> dict:
        """
        Estimate cost for a task.

        Args:
            task: Task to estimate
            provider: Specific provider (auto-routes if None)
            model: Specific model (auto-selects if None)

        Returns:
            Cost estimate dict
        """
        if provider is None:
            provider, model = self.route(task)

        config = PROVIDER_CONFIGS.get(provider)
        if not config:
            return {"error": f"Unknown provider: {provider}"}

        # Estimate tokens (rough: 4 chars per token)
        input_tokens = len(task) // 4
        # Assume output is similar length
        output_tokens = input_tokens

        cost_per_1k = config.models.get(model, 0.0)
        total_tokens = input_tokens + output_tokens
        estimated_cost = (total_tokens / 1000) * cost_per_1k

        return {
            "provider": provider.value,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_per_1k": cost_per_1k,
            "estimated_cost": estimated_cost,
            "is_free": cost_per_1k == 0.0,
        }


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Port Router - Multi-model routing",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python router.py route --task "what is python"
    python router.py route --task "analyze code" --sensitivity internal
    python router.py route --task "process financial data" --sensitivity restricted
    python router.py execute --task "simple question"
    python router.py status
    python router.py estimate --task "complex analysis"
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Route command
    route_parser = subparsers.add_parser("route", help="Route to optimal provider")
    route_parser.add_argument("--task", "-t", required=True, help="Task description")
    route_parser.add_argument(
        "--sensitivity", "-s",
        default="internal",
        choices=["public", "internal", "confidential", "restricted"],
        help="Data sensitivity level",
    )
    route_parser.add_argument("--no-local", action="store_true", help="Don't prefer local")
    route_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # Execute command
    exec_parser = subparsers.add_parser("execute", help="Route and execute")
    exec_parser.add_argument("--task", "-t", required=True, help="Task/prompt")
    exec_parser.add_argument(
        "--sensitivity", "-s",
        default="internal",
        choices=["public", "internal", "confidential", "restricted"],
        help="Data sensitivity level",
    )
    exec_parser.add_argument("--no-local", action="store_true", help="Don't prefer local")

    # Status command
    subparsers.add_parser("status", help="Show provider status")

    # Estimate command
    estimate_parser = subparsers.add_parser("estimate", help="Estimate task cost")
    estimate_parser.add_argument("--task", "-t", required=True, help="Task description")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    router = ModelRouter(prefer_local=not getattr(args, "no_local", False))

    if args.command == "route":
        try:
            provider, model = router.route(
                args.task,
                sensitivity=args.sensitivity,
            )
            if args.json:
                estimate = router.estimate_cost(args.task, provider, model)
                print(json.dumps({
                    "provider": provider.value,
                    "model": model,
                    "sensitivity": args.sensitivity,
                    **estimate,
                }, indent=2))
            else:
                print(f"Provider: {provider.value}")
                print(f"Model: {model}")
                print(f"Sensitivity: {args.sensitivity}")
        except RuntimeError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "execute":
        try:
            result = router.execute(
                args.task,
                sensitivity=args.sensitivity,
            )
            print(result)
        except (RuntimeError, NotImplementedError) as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "status":
        status = router.get_provider_status()
        print(json.dumps(status, indent=2))

    elif args.command == "estimate":
        estimate = router.estimate_cost(args.task)
        print(json.dumps(estimate, indent=2))


if __name__ == "__main__":
    main()
