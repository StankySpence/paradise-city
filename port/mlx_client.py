#!/usr/bin/env python3
"""
MLX Client - MLX-first with Ollama fallback.

USAGE:
    from port.mlx_client import MLXClient

    client = MLXClient()
    response = await client.execute("analyze this", tier="balanced")

    # Check provider status
    health = await client.health_check()

MLX provides native Apple Silicon inference for faster local execution.
Falls back to Ollama when MLX is unavailable.
"""

import asyncio
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class MLXClient:
    """
    MLX-first LLM client with Ollama fallback.

    On Apple Silicon, uses MLX for native Metal acceleration.
    Falls back to Ollama when MLX is unavailable or fails.
    """

    def __init__(self):
        """Initialize with lazy adapter loading."""
        self._mlx = None
        self._ollama = None
        self._primary: Optional[str] = None

    def _get_mlx(self):
        """Lazy load MLX adapter."""
        if self._mlx is None:
            from embassy.mlx import MLXAdapter

            self._mlx = MLXAdapter()
        return self._mlx

    def _get_ollama(self):
        """Lazy load Ollama adapter."""
        if self._ollama is None:
            from embassy.ollama import OllamaAdapter

            self._ollama = OllamaAdapter()
        return self._ollama

    @property
    def primary_provider(self) -> str:
        """Get the current primary provider."""
        if self._primary is None:
            mlx = self._get_mlx()
            self._primary = "mlx" if mlx.available else "ollama"
        return self._primary

    async def execute(
        self,
        task: str,
        tier: str = "balanced",
        system: str = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        """
        Execute a task with MLX-first routing.

        Args:
            task: The prompt/task to execute
            tier: Capability tier (fast/balanced/powerful/code)
            system: Optional system prompt
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate

        Returns:
            Model response text
        """
        mlx = self._get_mlx()

        # Try MLX first
        if mlx.available:
            try:
                # Run sync MLX in executor for async compatibility
                loop = asyncio.get_event_loop()
                response = await loop.run_in_executor(
                    None,
                    lambda: mlx.query(
                        task,
                        tier=tier,
                        system=system,
                        temperature=temperature,
                        max_tokens=max_tokens,
                    ),
                )
                return response
            except Exception as e:
                logger.warning(f"MLX failed: {e}, falling back to Ollama")

        # Fallback to Ollama
        ollama = self._get_ollama()
        return ollama.query(task, stream=False)

    async def health_check(self) -> dict:
        """
        Check health of all providers.

        Returns:
            Dict with provider health status
        """
        mlx = self._get_mlx()
        ollama = self._get_ollama()

        mlx_health = mlx.health()
        ollama_health = ollama.health()

        return {
            "mlx": {
                "available": mlx.available,
                "healthy": mlx_health.get("available", False),
                "loaded_repo": mlx_health.get("loaded_repo"),
            },
            "ollama": {
                "available": True,
                "healthy": ollama_health.get("available", False),
                "models": ollama_health.get("models", []),
            },
            "primary": self.primary_provider,
        }


# Singleton instance
_client: Optional[MLXClient] = None


def get_mlx_client() -> MLXClient:
    """Get or create singleton MLXClient."""
    global _client
    if _client is None:
        _client = MLXClient()
    return _client


async def execute(task: str, tier: str = "balanced", **kwargs) -> str:
    """Convenience function for MLX execution."""
    return await get_mlx_client().execute(task, tier=tier, **kwargs)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="MLX Client")
    parser.add_argument("task", nargs="?", help="Task to execute")
    parser.add_argument("--tier", "-t", default="balanced", help="Tier")
    parser.add_argument("--health", action="store_true", help="Check health")

    args = parser.parse_args()

    async def main():
        client = MLXClient()

        if args.health:
            import json

            health = await client.health_check()
            print(json.dumps(health, indent=2))
        elif args.task:
            response = await client.execute(args.task, tier=args.tier)
            print(f"Provider: {client.primary_provider}")
            print(f"\n{response}")
        else:
            parser.print_help()

    asyncio.run(main())
