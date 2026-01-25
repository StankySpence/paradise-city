#!/usr/bin/env python3
"""
Port Client - Unified LLM API Client

Ollama-first design with automatic tier routing and fallbacks.

Usage:
    from port.client import PortClient, complete, chat

    # Use singleton
    response = await complete("What is Python?", tier="fast")

    # Or create client
    client = PortClient()
    response = await client.complete("Hello", tier="balanced")
"""

import asyncio
import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional
from pathlib import Path

import aiohttp


@dataclass
class PortResponse:
    """Response from an LLM call."""

    content: str
    model: str
    provider: str
    tier: str
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: float = 0.0
    is_fallback: bool = False
    raw: dict = field(default_factory=dict)

    @property
    def cost_estimate(self) -> float:
        """Estimate cost in USD (0 for local models)."""
        if self.provider == "ollama":
            return 0.0
        # Rough estimates for cloud models
        if self.provider == "anthropic":
            # Sonnet pricing roughly
            return (self.tokens_in * 0.003 + self.tokens_out * 0.015) / 1000
        return 0.0


class PortClient:
    """
    Unified LLM client with Ollama-first routing.

    Integrates with Academy's tier routing for model selection.
    """

    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")

    # Default models per tier (can be overridden by Academy config)
    DEFAULT_MODELS = {
        "fast": {"provider": "ollama", "model": "llama3.2:3b"},
        "balanced": {"provider": "ollama", "model": "llama3.1:8b"},
        "powerful": {"provider": "ollama", "model": "nemotron-3-nano"},
        "embedding": {"provider": "ollama", "model": "nomic-embed-text"},
    }

    def __init__(self, session: Optional[aiohttp.ClientSession] = None):
        """
        Initialize the client.

        Args:
            session: Optional aiohttp session (creates one if not provided)
        """
        self._session = session
        self._owns_session = session is None

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self):
        """Close the session if we own it."""
        if self._owns_session and self._session:
            await self._session.close()
            self._session = None

    def _resolve_model(self, tier: str) -> tuple[str, str]:
        """
        Resolve tier to provider/model.

        Tries Academy's ModelResolver first, falls back to defaults.
        """
        try:
            from academy.models import get_model

            spec = get_model(tier, check_availability=False)
            return spec.provider, spec.model
        except (ImportError, ValueError):
            # Fall back to defaults
            config = self.DEFAULT_MODELS.get(tier, self.DEFAULT_MODELS["balanced"])
            return config["provider"], config["model"]

    async def complete(
        self,
        prompt: str,
        tier: str = "balanced",
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs,
    ) -> PortResponse:
        """
        Generate a completion.

        Args:
            prompt: The prompt to complete
            tier: Capability tier (fast, balanced, powerful)
            system: Optional system prompt
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            **kwargs: Additional provider-specific options

        Returns:
            PortResponse with generated content
        """
        provider, model = self._resolve_model(tier)

        if provider == "ollama":
            return await self._ollama_generate(
                prompt=prompt,
                model=model,
                tier=tier,
                system=system,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            )
        else:
            raise NotImplementedError(f"Provider '{provider}' not implemented")

    async def chat(
        self,
        messages: list[dict],
        tier: str = "balanced",
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs,
    ) -> PortResponse:
        """
        Chat completion with message history.

        Args:
            messages: List of {"role": "user"|"assistant"|"system", "content": str}
            tier: Capability tier
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            **kwargs: Additional options

        Returns:
            PortResponse with assistant message
        """
        provider, model = self._resolve_model(tier)

        if provider == "ollama":
            return await self._ollama_chat(
                messages=messages,
                model=model,
                tier=tier,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            )
        else:
            raise NotImplementedError(f"Provider '{provider}' not implemented")

    async def embed(
        self,
        text: str | list[str],
        tier: str = "embedding",
    ) -> list[float] | list[list[float]]:
        """
        Generate embeddings.

        Args:
            text: Text or list of texts to embed
            tier: Tier (usually "embedding")

        Returns:
            Embedding vector(s)
        """
        provider, model = self._resolve_model(tier)

        if provider == "ollama":
            return await self._ollama_embed(text, model)
        else:
            raise NotImplementedError(f"Provider '{provider}' not implemented")

    # =========================================================================
    # Ollama Implementation
    # =========================================================================

    async def _ollama_generate(
        self,
        prompt: str,
        model: str,
        tier: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs,
    ) -> PortResponse:
        """Call Ollama generate endpoint."""
        session = await self._get_session()
        start = datetime.now()

        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        if system:
            payload["system"] = system

        async with session.post(
            f"{self.OLLAMA_URL}/api/generate",
            json=payload,
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()

        latency = (datetime.now() - start).total_seconds() * 1000

        return PortResponse(
            content=data.get("response", ""),
            model=model,
            provider="ollama",
            tier=tier,
            tokens_in=data.get("prompt_eval_count", 0),
            tokens_out=data.get("eval_count", 0),
            latency_ms=latency,
            raw=data,
        )

    async def _ollama_chat(
        self,
        messages: list[dict],
        model: str,
        tier: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs,
    ) -> PortResponse:
        """Call Ollama chat endpoint."""
        session = await self._get_session()
        start = datetime.now()

        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }

        async with session.post(
            f"{self.OLLAMA_URL}/api/chat",
            json=payload,
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()

        latency = (datetime.now() - start).total_seconds() * 1000

        return PortResponse(
            content=data.get("message", {}).get("content", ""),
            model=model,
            provider="ollama",
            tier=tier,
            tokens_in=data.get("prompt_eval_count", 0),
            tokens_out=data.get("eval_count", 0),
            latency_ms=latency,
            raw=data,
        )

    async def _ollama_embed(
        self,
        text: str | list[str],
        model: str,
    ) -> list[float] | list[list[float]]:
        """Call Ollama embeddings endpoint."""
        session = await self._get_session()

        is_batch = isinstance(text, list)
        texts = text if is_batch else [text]

        embeddings = []
        for t in texts:
            async with session.post(
                f"{self.OLLAMA_URL}/api/embeddings",
                json={"model": model, "prompt": t},
            ) as resp:
                resp.raise_for_status()
                data = await resp.json()
                embeddings.append(data.get("embedding", []))

        return embeddings if is_batch else embeddings[0]


# =============================================================================
# Singleton and Convenience Functions
# =============================================================================

_client: Optional[PortClient] = None


def get_client() -> PortClient:
    """Get or create singleton client."""
    global _client
    if _client is None:
        _client = PortClient()
    return _client


async def complete(
    prompt: str,
    tier: str = "balanced",
    **kwargs,
) -> PortResponse:
    """Convenience function for completions."""
    return await get_client().complete(prompt, tier=tier, **kwargs)


async def chat(
    messages: list[dict],
    tier: str = "balanced",
    **kwargs,
) -> PortResponse:
    """Convenience function for chat."""
    return await get_client().chat(messages, tier=tier, **kwargs)


async def embed(
    text: str | list[str],
    tier: str = "embedding",
) -> list[float] | list[list[float]]:
    """Convenience function for embeddings."""
    return await get_client().embed(text, tier=tier)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Port LLM Client")
    parser.add_argument("prompt", nargs="?", help="Prompt to complete")
    parser.add_argument("--tier", "-t", default="balanced", help="Tier")
    parser.add_argument("--chat", "-c", action="store_true", help="Chat mode")

    args = parser.parse_args()

    async def main():
        if args.prompt:
            if args.chat:
                response = await chat([{"role": "user", "content": args.prompt}], tier=args.tier)
            else:
                response = await complete(args.prompt, tier=args.tier)

            print(f"Model: {response.model}")
            print(f"Tier: {response.tier}")
            print(f"Latency: {response.latency_ms:.0f}ms")
            print(f"Tokens: {response.tokens_in} in, {response.tokens_out} out")
            print(f"\n{response.content}")
        else:
            parser.print_help()

    asyncio.run(main())
