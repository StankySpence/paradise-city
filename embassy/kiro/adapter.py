#!/usr/bin/env python3
"""
Kiro Embassy Adapter - Kiro AI model interface via MCP.

STATUS: EXPERIMENTAL
    Kiro integration is experimental and not enabled by default.
    Set KIRO_ENABLED=1 environment variable to test.

    Why experimental:
    - Kiro MCP server must be running and configured
    - Integration via MCP tools (mcp__kiro__*)
    - Protocol may change

USAGE (when enabled):
    python adapter.py query "what is 2+2" [--model MODEL]
    python adapter.py health
    python adapter.py models

Kiro is an AI-powered development assistant that provides
intelligent code assistance and reasoning capabilities through
MCP (Model Context Protocol) tools.

Model Selection (conceptual - Kiro routes internally):
    - kiro-orchestrate: Complex analysis, specs, planning
    - kiro-translate: Natural language to shell commands
    - kiro-quick: Fast responses via agents

MCP Tools Available:
    - mcp__kiro__kiro_orchestrate: Deep analysis and planning
    - mcp__kiro__kiro_translate: NL to shell translation
    - mcp__kiro__kiro_status: Check Kiro CLI status
    - mcp__kiro__kiro_agent_list: List available agents
    - mcp__kiro__cognee_search: Search Cognee memory
    - mcp__kiro__cognee_add: Add to Cognee memory
"""

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional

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

    ORCHESTRATE = "orchestrate"  # Complex analysis
    TRANSLATE = "translate"  # NL to shell
    MEMORY = "memory"  # Cognee memory operations
    QUICK = "quick"  # Simple queries
    GENERAL = "general"


class Complexity(Enum):
    """Task complexity levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass
class ModelConfig:
    """Configuration for a Kiro capability."""

    name: str
    task_types: list[TaskType]
    complexity_range: tuple[Complexity, Complexity]
    context_length: int
    description: str
    mcp_tool: str  # The MCP tool to use
    cost_per_1k_tokens: float = 0.001  # Nominal cost for tracking


# Capability catalog - maps to MCP tools
MODEL_CATALOG = {
    "kiro-orchestrate": ModelConfig(
        name="kiro-orchestrate",
        task_types=[TaskType.ORCHESTRATE, TaskType.GENERAL],
        complexity_range=(Complexity.MEDIUM, Complexity.HIGH),
        context_length=65536,
        description="Complex analysis, specs, and strategic planning",
        mcp_tool="mcp__kiro__kiro_orchestrate",
        cost_per_1k_tokens=0.003,
    ),
    "kiro-translate": ModelConfig(
        name="kiro-translate",
        task_types=[TaskType.TRANSLATE, TaskType.QUICK],
        complexity_range=(Complexity.LOW, Complexity.LOW),
        context_length=4096,
        description="Translate natural language to shell commands",
        mcp_tool="mcp__kiro__kiro_translate",
        cost_per_1k_tokens=0.0005,
    ),
    "kiro-memory": ModelConfig(
        name="kiro-memory",
        task_types=[TaskType.MEMORY],
        complexity_range=(Complexity.LOW, Complexity.MEDIUM),
        context_length=8192,
        description="Search and add to Cognee memory",
        mcp_tool="mcp__kiro__cognee_search",
        cost_per_1k_tokens=0.001,
    ),
}

# Task type detection keywords
TASK_KEYWORDS = {
    TaskType.ORCHESTRATE: [
        "analyze",
        "architect",
        "design",
        "strategy",
        "plan",
        "spec",
        "complex",
        "deep",
    ],
    TaskType.TRANSLATE: ["command", "shell", "bash", "terminal", "cli", "run", "execute"],
    TaskType.MEMORY: ["remember", "recall", "search memory", "context", "learning"],
    TaskType.QUICK: ["what is", "define", "simple", "quick", "brief"],
}


def _check_kiro_enabled():
    """Check if Kiro integration is enabled."""
    if not os.getenv("KIRO_ENABLED"):
        raise NotImplementedError(
            "Kiro integration is experimental. "
            "Set KIRO_ENABLED=1 environment variable to enable.\n"
            "\n"
            "Why experimental:\n"
            "  - Kiro MCP server must be running\n"
            "  - Requires MCP tools (mcp__kiro__*)\n"
            "  - Protocol may change\n"
            "\n"
            "To enable: export KIRO_ENABLED=1"
        )


def _check_kiro_mcp_available() -> bool:
    """
    Check if Kiro MCP tools are likely available.

    This checks if we're in a Claude Code context where MCP tools
    would be available. The kiro CLI is an IDE launcher, not an
    LLM interface - the actual LLM calls go through MCP tools.

    Returns:
        True if Kiro MCP appears to be available
    """
    # Check if we're in a Claude Code context (MCP tools would be available)
    if os.getenv("CLAUDE_PROJECT_DIR"):
        return True

    # Check if kiro IDE is installed (indicates Kiro ecosystem is set up)
    try:
        result = subprocess.run(
            ["kiro", "--version"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return result.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return False


class KiroAdapter(EmbassyAdapter):
    """
    Adapter for Kiro AI development assistant via MCP.

    STATUS: EXPERIMENTAL
        This adapter is experimental and disabled by default.
        Set KIRO_ENABLED=1 to use.

    Routes requests to appropriate Kiro MCP tools based on task type:
    - kiro_orchestrate: Complex analysis and planning
    - kiro_translate: NL to shell translation
    - cognee_search/add: Memory operations

    Note: This adapter is designed to be used within a Claude Code
    session where MCP tools are available. Direct CLI usage requires
    the kiro CLI to be installed.
    """

    provider_name = "kiro"
    provider_type = ProviderType.PLATFORM

    def __init__(self):
        """
        Initialize the Kiro adapter.

        Raises:
            NotImplementedError: If KIRO_ENABLED is not set
        """
        super().__init__(use_port=False)
        _check_kiro_enabled()

        self._mcp_available: Optional[bool] = None
        self._models_cache: Optional[list[str]] = None
        self._cache_time: float = 0
        self._cache_ttl: float = 60.0

    def _is_mcp_context(self) -> bool:
        """
        Check if we're running in an MCP-enabled context.

        In practice, this adapter is meant to be used from within
        Claude Code where MCP tools are directly callable.
        For CLI usage, we fall back to subprocess calls.
        """
        # Check for MCP environment indicators
        return os.getenv("CLAUDE_PROJECT_DIR") is not None

    # --- EmbassyAdapter ABC implementations ---

    @property
    def capabilities(self) -> ProviderCapabilities:
        """Return provider capabilities."""
        return ProviderCapabilities(
            streaming=False,
            tools=True,
            multimodal=False,
            batch=False,
            embeddings=False,
            max_context=65536,
            privacy_safe=False,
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
        prompt = request.task
        model = request.model
        priority = request.metadata.get("priority", "medium") if request.metadata else "medium"

        if model is None:
            model = self.select_model(prompt)

        config = MODEL_CATALOG.get(model, MODEL_CATALOG["kiro-orchestrate"])
        start_time = time.time()

        response_text = self._execute_via_cli(prompt, model, {"request": prompt})
        elapsed_ms = int((time.time() - start_time) * 1000)

        input_tokens = self._estimate_tokens(prompt)
        output_tokens = self._estimate_tokens(response_text)
        cost = (input_tokens + output_tokens) / 1000 * config.cost_per_1k_tokens

        audit_log(
            "kiro_execute",
            {
                "model": model,
                "mcp_tool": config.mcp_tool,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "elapsed_ms": elapsed_ms,
            },
        )

        return ExecutionResponse(
            content=response_text,
            model=model,
            provider=self.provider_name,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost=cost,
            latency_ms=elapsed_ms,
            metadata={
                "mcp_tool": config.mcp_tool,
                "priority": priority,
            },
        )

    def health_check(self) -> HealthStatus:
        """
        Check Kiro availability and health.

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
                    cost_per_1k_tokens=config.cost_per_1k_tokens,
                    max_context=config.context_length,
                    capabilities=[Capability.TEXT, Capability.CODE, Capability.TOOLS],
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
        model = request.model or "kiro-orchestrate"
        config = MODEL_CATALOG.get(model, MODEL_CATALOG["kiro-orchestrate"])

        input_tokens = self._estimate_tokens(request.task)
        output_tokens = min(request.max_tokens, 1000)
        estimated_cost = ((input_tokens + output_tokens) / 1000) * config.cost_per_1k_tokens

        return CostEstimate(
            provider=self.provider_name,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            estimated_cost=estimated_cost,
            is_free=False,
        )

    # --- Legacy methods (preserved for backward compatibility) ---

    def execute_dict(self, task: dict) -> dict:
        """
        Execute a task via Kiro (legacy dict interface).

        Prefer execute(ExecutionRequest) for new code.

        Args:
            task: Task dictionary with keys:
                - prompt: The prompt to send
                - model: Optional capability to use (auto-selects if None)
                - priority: Priority level (low/medium/high/critical)
                - context: Optional additional context
                - expected_deliverable: What output type expected

        Returns:
            Result dictionary with keys:
                - response: Model response text
                - model: Capability used
                - tokens_used: Estimated tokens used
                - cost: Estimated cost
                - duration_ms: Execution time in milliseconds
                - mcp_tool: The MCP tool that would/was be used

        Raises:
            RuntimeError: If Kiro is unavailable or query fails
        """
        prompt = task.get("prompt", "")
        model = task.get("model")
        priority = task.get("priority", "medium")
        context = task.get("context", "")
        expected = task.get("expected_deliverable", "analysis")

        if model is None:
            model = self.select_model(prompt)

        config = MODEL_CATALOG.get(model, MODEL_CATALOG["kiro-orchestrate"])
        mcp_tool = config.mcp_tool

        start_time = time.time()

        # Build the MCP call parameters based on the tool type
        if mcp_tool == "mcp__kiro__kiro_orchestrate":
            mcp_params = {
                "request": prompt,
                "priority": priority,
                "context": context if context else None,
                "expected_deliverable": expected,
            }
        elif mcp_tool == "mcp__kiro__kiro_translate":
            mcp_params = {"query": prompt}
        elif mcp_tool == "mcp__kiro__cognee_search":
            mcp_params = {"query": prompt, "max_tokens": 500}
        else:
            mcp_params = {"request": prompt}

        # Remove None values
        mcp_params = {k: v for k, v in mcp_params.items() if v is not None}

        # In a real MCP context, this would be called via the tool system
        # For now, we return the structured call info for the caller to use
        response_text = self._execute_via_cli(prompt, model, mcp_params)

        elapsed_ms = int((time.time() - start_time) * 1000)
        tokens_used = (len(prompt) + len(response_text)) // 4

        return {
            "response": response_text,
            "model": model,
            "tokens_used": tokens_used,
            "cost": self.estimate_cost_raw({"prompt": prompt, "model": model}),
            "duration_ms": elapsed_ms,
            "mcp_tool": mcp_tool,
            "mcp_params": mcp_params,
        }

    def _execute_via_cli(self, prompt: str, model: str, mcp_params: dict) -> str:
        """
        Provide execution info when not in MCP context.

        The Kiro MCP tools are only available within Claude Code sessions.
        When running standalone, this method returns the MCP call structure
        that would be used, allowing callers to understand the intended
        routing.

        Args:
            prompt: The prompt to execute
            model: The model/capability being used
            mcp_params: Parameters that would be passed to MCP

        Returns:
            Information about the MCP call that would be made
        """
        config = MODEL_CATALOG.get(model, MODEL_CATALOG["kiro-orchestrate"])

        # In MCP context, the caller should use the MCP tool directly
        # Outside MCP context, we can only provide info about what would happen
        if self._is_mcp_context():
            # We're in MCP context but being called directly
            # Return the tool call structure for the caller to use
            return json.dumps(
                {
                    "mcp_tool": config.mcp_tool,
                    "params": mcp_params,
                    "note": "Use ToolSearch to load this tool, then call it directly",
                },
                indent=2,
            )
        else:
            # Outside MCP context, provide helpful info
            return (
                f"Kiro MCP Tool Required: {config.mcp_tool}\n"
                f"Parameters: {json.dumps(mcp_params, indent=2)}\n\n"
                "This adapter routes to Kiro MCP tools which are only available\n"
                "within a Claude Code session. To use Kiro capabilities:\n\n"
                "1. Run your request in Claude Code (where MCP tools are available)\n"
                "2. Use the ToolSearch tool to load: {config.mcp_tool}\n"
                "3. Call the tool with the parameters above\n\n"
                f"Original prompt: {prompt[:200]}{'...' if len(prompt) > 200 else ''}"
            )

    def query(self, prompt: str, model: str = None, priority: str = "medium") -> str:
        """
        Query Kiro with auto-model selection if not specified.

        Args:
            prompt: The prompt to send
            model: Specific capability to use (auto-selects if None)
            priority: Priority level for orchestration

        Returns:
            Model response text

        Raises:
            RuntimeError: If Kiro is unavailable or query fails
        """
        result = self.execute_dict(
            {
                "prompt": prompt,
                "model": model,
                "priority": priority,
            }
        )
        return result.get("response", "")

    def is_healthy(self) -> bool:
        """
        Check if Kiro is available (legacy bool interface).

        Prefer health_check() -> HealthStatus for new code.

        Returns:
            True if Kiro is healthy, False otherwise
        """
        return self.health().get("available", False)

    def health(self) -> dict:
        """
        Check Kiro availability.

        Returns:
            Health status dict with keys:
                - available: bool
                - mcp_tools: list of available MCP tools
                - cli_available: bool
                - latency_ms: int
        """
        start_time = time.time()

        cli_available = _check_kiro_mcp_available()
        mcp_context = self._is_mcp_context()

        # List the MCP tools this adapter can use
        mcp_tools = [
            "mcp__kiro__kiro_orchestrate",
            "mcp__kiro__kiro_translate",
            "mcp__kiro__kiro_status",
            "mcp__kiro__kiro_agent_list",
            "mcp__kiro__cognee_search",
            "mcp__kiro__cognee_add",
        ]

        latency = int((time.time() - start_time) * 1000)

        return {
            "available": cli_available or mcp_context,
            "mcp_tools": mcp_tools,
            "mcp_context": mcp_context,
            "cli_available": cli_available,
            "models": self.list_models(),
            "model_count": len(self.list_models()),
            "latency_ms": latency,
            "version": "mcp-based",
        }

    def list_models(self) -> list[str]:
        """
        Get available capabilities as string list.

        Legacy interface. Prefer get_models() -> list[ModelInfo] for new code.

        Returns:
            List of capability names
        """
        # For Kiro, "models" are really capability mappings to MCP tools
        return list(MODEL_CATALOG.keys())

    def estimate_cost_raw(self, task: dict) -> float:
        """
        Estimate task cost (legacy dict interface).

        Prefer estimate_cost(ExecutionRequest) for new code.

        Args:
            task: Task dictionary with prompt and optional model

        Returns:
            Estimated cost based on capability pricing
        """
        model = task.get("model", "kiro-orchestrate")
        config = MODEL_CATALOG.get(model)

        if config is None:
            config = MODEL_CATALOG["kiro-orchestrate"]

        # Estimate tokens (rough approximation: 4 chars per token)
        prompt = task.get("prompt", "")
        estimated_tokens = len(prompt) // 4 + 500  # Add buffer for response

        return (estimated_tokens / 1000) * config.cost_per_1k_tokens

    def select_model(self, task: str, complexity: str = None) -> str:
        """
        Select optimal capability based on task and complexity.

        Args:
            task: Task description or prompt
            complexity: Optional explicit complexity (low/medium/high)

        Returns:
            Capability name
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
            if len(task) < 50:
                complexity = "low"
            elif len(task) < 200 or detected_type == TaskType.QUICK:
                complexity = "medium"
            else:
                complexity = "high"

        complexity_level = Complexity(complexity.lower())

        # Find matching capability
        for model_name, config in MODEL_CATALOG.items():
            if detected_type in config.task_types:
                min_complexity, max_complexity = config.complexity_range
                if self._complexity_in_range(complexity_level, min_complexity, max_complexity):
                    return model_name

        # Fallback to orchestrate for complex tasks, translate for simple
        if complexity_level == Complexity.HIGH:
            return "kiro-orchestrate"
        elif detected_type == TaskType.TRANSLATE:
            return "kiro-translate"
        else:
            return "kiro-orchestrate"

    def _complexity_in_range(
        self, level: Complexity, min_level: Complexity, max_level: Complexity
    ) -> bool:
        """Check if complexity level is within range."""
        order = [Complexity.LOW, Complexity.MEDIUM, Complexity.HIGH]
        return order.index(min_level) <= order.index(level) <= order.index(max_level)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass  # No cleanup needed for MCP-based adapter


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Kiro Embassy Adapter (MCP-based)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    KIRO_ENABLED=1 python adapter.py query "what is 2+2"
    KIRO_ENABLED=1 python adapter.py query "design a REST API" --model kiro-orchestrate
    KIRO_ENABLED=1 python adapter.py health
    KIRO_ENABLED=1 python adapter.py models

Note:
    This adapter is designed to work with Kiro MCP tools. For full
    functionality, use within a Claude Code session where MCP tools
    (mcp__kiro__*) are available.
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Query command
    query_parser = subparsers.add_parser("query", help="Query Kiro")
    query_parser.add_argument("prompt", help="Prompt to send")
    query_parser.add_argument(
        "--model",
        "-m",
        help="Capability to use (kiro-orchestrate, kiro-translate, kiro-memory)",
    )
    query_parser.add_argument(
        "--priority",
        "-p",
        choices=["low", "medium", "high", "critical"],
        default="medium",
        help="Priority level for orchestration",
    )
    query_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # Health command
    subparsers.add_parser("health", help="Check Kiro health")

    # Models command
    subparsers.add_parser("models", help="List available capabilities")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    try:
        adapter = KiroAdapter()
    except NotImplementedError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if args.command == "query":
        try:
            result = adapter.execute_dict(
                {
                    "prompt": args.prompt,
                    "model": args.model,
                    "priority": args.priority,
                }
            )
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print(result.get("response", ""))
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
                    print(f"{model}:")
                    print(f"  Description: {config.description}")
                    print(f"  MCP Tool: {config.mcp_tool}")
                    print()
        else:
            print("No capabilities available", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
