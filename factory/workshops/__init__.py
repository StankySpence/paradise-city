"""
Factory Workshops - Task execution stations.

Workshops are specialized execution units within the Factory:
- Assembly: Building and integrating components
- Foundry: Core transformations and processing
- Studio: Creative and design work

These map to Factory stations during the transition.
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class WorkshopResult:
    """Result from workshop execution."""

    status: str  # "success", "error", "timeout"
    output: str
    metrics: dict = field(default_factory=dict)
    error: Optional[str] = None


class Workshop:
    """Base class for factory workshops."""

    # Default tier for this workshop type
    DEFAULT_TIER = "balanced"

    def __init__(self, name: str):
        self.name = name

    def _get_tier(self, task: dict) -> str:
        """
        Determine tier for task using Customs routing.

        Falls back to workshop default if Customs unavailable.
        """
        task_type = task.get("type")
        config = task.get("config", {})

        # Allow explicit tier override in config
        if "tier" in config:
            return config["tier"]

        # Try Customs routing
        try:
            from customs.routing import route_task

            return route_task("factory", task_type=task_type)
        except ImportError:
            logger.debug("Customs unavailable, using workshop default tier")
            return self.DEFAULT_TIER

    def _get_client(self):
        """Get Port client instance."""
        from port.client import PortClient

        return PortClient()

    async def _execute_llm(
        self,
        prompt: str,
        tier: str,
        system: Optional[str] = None,
        config: Optional[dict] = None,
    ) -> tuple[str, dict]:
        """
        Execute LLM call via Port.

        Returns:
            Tuple of (content, metrics_dict)
        """
        config = config or {}
        client = self._get_client()

        try:
            response = await client.complete(
                prompt=prompt,
                tier=tier,
                system=system,
                temperature=config.get("temperature", 0.7),
                max_tokens=config.get("max_tokens", 2048),
            )

            metrics = {
                "model": response.model,
                "provider": response.provider,
                "tier": response.tier,
                "tokens_in": response.tokens_in,
                "tokens_out": response.tokens_out,
                "latency_ms": response.latency_ms,
                "cost_estimate": response.cost_estimate,
            }

            return response.content, metrics

        finally:
            await client.close()

    def execute(self, task: dict) -> dict:
        """
        Execute a task in this workshop.

        Args:
            task: Dict with keys:
                - type: Task type string
                - payload: Task-specific data (prompt, context, etc.)
                - config: Optional config (tier override, temperature, etc.)

        Returns:
            Dict with keys:
                - status: "success" | "error" | "timeout"
                - output: Result string
                - metrics: Execution metrics dict
                - error: Optional error message
        """
        return asyncio.run(self.execute_async(task))

    async def execute_async(self, task: dict) -> dict:
        """Async version of execute."""
        raise NotImplementedError


class AssemblyWorkshop(Workshop):
    """
    Assembly workshop - building and integration.

    Used for standard task assembly/execution:
    - Code implementation
    - Component integration
    - Standard transformations
    """

    DEFAULT_TIER = "balanced"

    def __init__(self):
        super().__init__("assembly")

    async def execute_async(self, task: dict) -> dict:
        """Execute assembly task."""
        start = time.time()
        tier = self._get_tier(task)

        payload = task.get("payload", {})
        config = task.get("config", {})

        # Build prompt from payload
        prompt = payload.get("prompt", "")
        context = payload.get("context", "")
        instructions = payload.get("instructions", "")

        if context:
            prompt = f"Context:\n{context}\n\nTask:\n{prompt}"
        if instructions:
            prompt = f"{prompt}\n\nInstructions:\n{instructions}"

        if not prompt:
            return {
                "status": "error",
                "output": "",
                "metrics": {"elapsed_ms": (time.time() - start) * 1000},
                "error": "No prompt provided in payload",
            }

        # System prompt for assembly tasks
        system = config.get(
            "system",
            "You are an assembly worker. Execute the given task precisely "
            "and return structured output.",
        )

        try:
            content, metrics = await self._execute_llm(
                prompt=prompt,
                tier=tier,
                system=system,
                config=config,
            )

            metrics["elapsed_ms"] = (time.time() - start) * 1000
            metrics["workshop"] = self.name

            return {
                "status": "success",
                "output": content,
                "metrics": metrics,
            }

        except Exception as e:
            logger.exception(f"Assembly execution failed: {e}")
            return {
                "status": "error",
                "output": "",
                "metrics": {
                    "elapsed_ms": (time.time() - start) * 1000,
                    "workshop": self.name,
                },
                "error": str(e),
            }


class FoundryWorkshop(Workshop):
    """
    Foundry workshop - core processing.

    Used for heavy computation tasks:
    - Deep analysis
    - Complex transformations
    - Synthesis operations
    """

    DEFAULT_TIER = "powerful"

    def __init__(self):
        super().__init__("foundry")

    async def execute_async(self, task: dict) -> dict:
        """Execute foundry task."""
        start = time.time()
        tier = self._get_tier(task)

        payload = task.get("payload", {})
        config = task.get("config", {})

        # Foundry tasks often have structured input
        prompt = payload.get("prompt", "")
        inputs = payload.get("inputs", [])
        operation = payload.get("operation", "transform")

        # Build prompt for foundry operations
        if inputs:
            inputs_text = "\n".join(f"- {inp}" for inp in inputs)
            prompt = f"Operation: {operation}\n\nInputs:\n{inputs_text}\n\n{prompt}"

        if not prompt:
            return {
                "status": "error",
                "output": "",
                "metrics": {"elapsed_ms": (time.time() - start) * 1000},
                "error": "No prompt or inputs provided in payload",
            }

        # System prompt for foundry tasks
        system = config.get(
            "system",
            "You are a foundry processor handling complex transformations. "
            "Analyze deeply, consider edge cases, and produce thorough results.",
        )

        # Foundry tasks may need more tokens
        if "max_tokens" not in config:
            config["max_tokens"] = 4096

        try:
            content, metrics = await self._execute_llm(
                prompt=prompt,
                tier=tier,
                system=system,
                config=config,
            )

            metrics["elapsed_ms"] = (time.time() - start) * 1000
            metrics["workshop"] = self.name
            metrics["operation"] = operation

            return {
                "status": "success",
                "output": content,
                "metrics": metrics,
            }

        except Exception as e:
            logger.exception(f"Foundry execution failed: {e}")
            return {
                "status": "error",
                "output": "",
                "metrics": {
                    "elapsed_ms": (time.time() - start) * 1000,
                    "workshop": self.name,
                },
                "error": str(e),
            }


class StudioWorkshop(Workshop):
    """
    Studio workshop - creative work.

    Used for creative/generation tasks:
    - Content generation
    - Design work
    - Creative writing
    """

    DEFAULT_TIER = "balanced"

    def __init__(self):
        super().__init__("studio")

    async def execute_async(self, task: dict) -> dict:
        """Execute studio task."""
        start = time.time()
        tier = self._get_tier(task)

        payload = task.get("payload", {})
        config = task.get("config", {})

        # Studio tasks often have creative parameters
        prompt = payload.get("prompt", "")
        style = payload.get("style", "")
        tone = payload.get("tone", "")
        format_spec = payload.get("format", "")

        # Build creative prompt
        modifiers = []
        if style:
            modifiers.append(f"Style: {style}")
        if tone:
            modifiers.append(f"Tone: {tone}")
        if format_spec:
            modifiers.append(f"Format: {format_spec}")

        if modifiers:
            prompt = f"{prompt}\n\n{chr(10).join(modifiers)}"

        if not prompt:
            return {
                "status": "error",
                "output": "",
                "metrics": {"elapsed_ms": (time.time() - start) * 1000},
                "error": "No prompt provided in payload",
            }

        # System prompt for creative tasks - slightly higher temp by default
        system = config.get(
            "system",
            "You are a creative studio producing engaging, original content. "
            "Be imaginative while staying true to the requested style and format.",
        )

        # Studio tasks may benefit from higher temperature
        if "temperature" not in config:
            config["temperature"] = 0.8

        try:
            content, metrics = await self._execute_llm(
                prompt=prompt,
                tier=tier,
                system=system,
                config=config,
            )

            metrics["elapsed_ms"] = (time.time() - start) * 1000
            metrics["workshop"] = self.name
            if style:
                metrics["style"] = style
            if tone:
                metrics["tone"] = tone

            return {
                "status": "success",
                "output": content,
                "metrics": metrics,
            }

        except Exception as e:
            logger.exception(f"Studio execution failed: {e}")
            return {
                "status": "error",
                "output": "",
                "metrics": {
                    "elapsed_ms": (time.time() - start) * 1000,
                    "workshop": self.name,
                },
                "error": str(e),
            }


__all__ = [
    "Workshop",
    "WorkshopResult",
    "AssemblyWorkshop",
    "FoundryWorkshop",
    "StudioWorkshop",
]
