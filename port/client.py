#!/usr/bin/env python3
from __future__ import annotations

"""
Port Client - Unified LLM API Client

Ollama-first design with automatic tier routing and cloud fallbacks.

Usage:
    from port.client import PortClient, complete, chat

    # Use singleton
    response = await complete("What is Python?", tier="fast")

    # Or create client
    client = PortClient()
    response = await client.complete("Hello", tier="balanced")

    # Cloud fallback (when Ollama unavailable or tier requires it)
    client = PortClient(cloud_enabled=True)
    response = await client.complete("Complex task", tier="powerful")
"""

import asyncio
import logging
import os
import statistics
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Optional, Tuple

import aiohttp

from jail.circuit_breaker.breaker import CircuitBreaker, CircuitBreakerOpen
from observability import TraceExporter, get_tracer

logger = logging.getLogger(__name__)

# Singleton tracer and exporter for observability
_tracer = get_tracer()
_exporter = TraceExporter()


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
        # Rough estimates per 1M tokens
        if self.provider == "anthropic":
            # Using Sonnet pricing as default
            return (self.tokens_in * 3.0 + self.tokens_out * 15.0) / 1_000_000
        if self.provider == "gemini":
            # Using Pro pricing as default
            return (self.tokens_in * 1.25 + self.tokens_out * 5.0) / 1_000_000
        if self.provider == "cerebras":
            # Using llama-3.3-70b pricing as default
            return (self.tokens_in * 0.85 + self.tokens_out * 1.20) / 1_000_000
        return 0.0


class PortClient:
    """
    Unified LLM client with Ollama-first routing.

    Integrates with Academy's tier routing for model selection.
    Supports cloud fallbacks (Claude, Gemini) when Ollama is unavailable.
    """

    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")

    # Default models per tier (can be overridden by Academy config)
    DEFAULT_MODELS = {
        "fast": {"provider": "ollama", "model": "llama3.2:3b"},
        "balanced": {"provider": "ollama", "model": "llama3.2:3b"},
        "powerful": {"provider": "ollama", "model": "nemotron-3-nano"},
        "embedding": {"provider": "ollama", "model": "nomic-embed-text"},
    }

    # Cloud model mappings by tier
    ANTHROPIC_MODELS = {
        "fast": "claude-haiku-4-5-20251001",
        "balanced": "claude-sonnet-4-5-20250929",
        "powerful": "claude-opus-4-6",
    }

    # Tier-based temperature defaults
    # fast: low temp for deterministic, quick answers
    # balanced: moderate for general-purpose tasks
    # powerful: excluded — adaptive thinking controls this
    TIER_TEMPERATURES = {
        "fast": 0.3,
        "balanced": 0.5,
        "powerful": 0.0,  # unused when thinking is on
    }

    GEMINI_MODELS = {
        "fast": "gemini-1.5-flash",
        "balanced": "gemini-1.5-pro",
        "powerful": "gemini-1.5-pro",
    }

    # Cerebras models by tier (ultra-fast inference)
    CEREBRAS_MODELS = {
        "fast": "llama-3.1-8b",
        "balanced": "llama-3.3-70b",
        "powerful": "llama-4-scout-17b-16e-instruct",
    }

    # Circuit breakers per provider for failure isolation
    _breakers: dict[str, CircuitBreaker] = {}

    def __init__(
        self,
        session: Optional[aiohttp.ClientSession] = None,
        cloud_enabled: bool = False,
        preferred_cloud: str = "anthropic",
    ):
        """
        Initialize the client.

        Args:
            session: Optional aiohttp session (creates one if not provided)
            cloud_enabled: Whether to enable cloud fallbacks
            preferred_cloud: Preferred cloud provider ('anthropic' or 'gemini')
        """
        self._session = session
        self._owns_session = session is None
        self._cloud_enabled = cloud_enabled
        self._preferred_cloud = preferred_cloud
        self._anthropic_client = None
        self._gemini_configured = False
        self._cerebras_client = None

        # Health check cache: (is_healthy, timestamp)
        self._health_cache: Optional[Tuple[bool, float]] = None
        self._health_cache_ttl = 60.0  # 60s TTL for health checks

        # Model availability cache: {model: (available, timestamp)}
        self._model_cache: Dict[str, Tuple[bool, float]] = {}
        self._model_cache_ttl = 60.0  # 60s TTL for model availability

        # Latency history for statistics
        self._latency_history: deque = deque(maxlen=100)

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None:
            self._session = aiohttp.ClientSession()
        return self._session

    def get_provider_breaker(self, provider: str) -> CircuitBreaker:
        """Get or create circuit breaker for a provider."""
        if provider not in self._breakers:
            self._breakers[provider] = CircuitBreaker(
                name=f"port-{provider}",
                failure_threshold=3,
                success_threshold=2,
                timeout_seconds=60,
            )
        return self._breakers[provider]

    async def close(self):
        """Close the session if we own it."""
        if self._owns_session and self._session:
            await self._session.close()
            self._session = None

    async def _health_check_loop(self) -> bool:
        """
        Perform health check on Ollama by pinging /api/tags.

        This is a lazy method called on health checks, not a background thread.
        Results are cached with 60s TTL.

        Returns:
            bool: True if Ollama is healthy, False otherwise
        """
        now = time.time()

        # Check cache first
        if self._health_cache is not None:
            is_healthy, cached_at = self._health_cache
            if now - cached_at < self._health_cache_ttl:
                return is_healthy

        # Perform health check
        try:
            session = await self._get_session()
            async with session.get(
                f"{self.OLLAMA_URL}/api/tags", timeout=aiohttp.ClientTimeout(total=5.0)
            ) as resp:
                is_healthy = resp.status == 200
                self._health_cache = (is_healthy, now)
                return is_healthy
        except (aiohttp.ClientError, asyncio.TimeoutError):
            self._health_cache = (False, now)
            return False

    def get_latency_stats(self) -> Dict[str, float]:
        """
        Get latency statistics from recent request history.

        Returns p50, p95, p99 percentiles from the last 100 requests.

        Returns:
            dict: Dictionary with keys 'p50', 'p95', 'p99' in milliseconds.
                  Returns empty dict if no history available.
        """
        if not self._latency_history:
            return {}

        latencies = list(self._latency_history)

        try:
            return {
                "p50": statistics.quantiles(latencies, n=100)[49],  # 50th percentile
                "p95": statistics.quantiles(latencies, n=100)[94],  # 95th percentile
                "p99": statistics.quantiles(latencies, n=100)[98],  # 99th percentile
            }
        except statistics.StatisticsError:
            # Not enough data for quantiles, fall back to simpler stats
            if len(latencies) == 1:
                val = latencies[0]
                return {"p50": val, "p95": val, "p99": val}
            else:
                latencies_sorted = sorted(latencies)
                return {
                    "p50": latencies_sorted[len(latencies_sorted) // 2],
                    "p95": latencies_sorted[int(len(latencies_sorted) * 0.95)],
                    "p99": latencies_sorted[int(len(latencies_sorted) * 0.99)],
                }

    async def _check_model_available(self, model: str) -> bool:
        """
        Check if a model is available in Ollama.

        Results are cached for 60s to reduce API calls.

        Args:
            model: Model name to check

        Returns:
            bool: True if model is available, False otherwise
        """
        now = time.time()

        # Check cache first
        if model in self._model_cache:
            available, cached_at = self._model_cache[model]
            if now - cached_at < self._model_cache_ttl:
                return available

        # Fetch model list from Ollama
        try:
            session = await self._get_session()
            async with session.get(
                f"{self.OLLAMA_URL}/api/tags", timeout=aiohttp.ClientTimeout(total=5.0)
            ) as resp:
                if resp.status != 200:
                    self._model_cache[model] = (False, now)
                    return False

                data = await resp.json()
                models = data.get("models", [])
                model_names = {m.get("name", "") for m in models}

                available = model in model_names
                self._model_cache[model] = (available, now)
                return available
        except (aiohttp.ClientError, asyncio.TimeoutError):
            self._model_cache[model] = (False, now)
            return False

    def _get_anthropic_client(self):
        """Lazy load Anthropic client."""
        if self._anthropic_client is None:
            try:
                import anthropic

                api_key = os.getenv("ANTHROPIC_API_KEY")
                if not api_key:
                    raise ValueError("ANTHROPIC_API_KEY not set")
                self._anthropic_client = anthropic.Anthropic(api_key=api_key)
            except ImportError:
                raise ImportError("anthropic library not installed. Install with: uv add anthropic")
        return self._anthropic_client

    def _configure_gemini(self):
        """Configure Gemini client."""
        if not self._gemini_configured:
            try:
                import google.generativeai as genai

                api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
                if not api_key:
                    raise ValueError("GOOGLE_API_KEY or GEMINI_API_KEY not set")
                genai.configure(api_key=api_key)
                self._gemini_configured = True
            except ImportError:
                raise ImportError(
                    "google-generativeai library not installed. "
                    "Install with: uv add google-generativeai"
                )

    def _get_cerebras_client(self):
        """Lazy load Cerebras client."""
        if self._cerebras_client is None:
            try:
                from cerebras.cloud.sdk import Cerebras

                api_key = os.getenv("CEREBRAS_API_KEY")
                if not api_key:
                    raise ValueError("CEREBRAS_API_KEY not set")
                self._cerebras_client = Cerebras(api_key=api_key)
            except ImportError:
                raise ImportError(
                    "cerebras-cloud-sdk not installed. "
                    "Install with: uv pip install cerebras-cloud-sdk"
                )
        return self._cerebras_client

    def _check_governor_budget(self, estimated_cost: float) -> bool:
        """Check with Governor if budget is available for cloud call."""
        try:
            from controltower.cost_wrapper import check_budget

            return check_budget(estimated_cost, building="port")
        except ImportError:
            # Governor not available, allow the call
            return True

    def _report_governor_spend(self, amount: float, description: str = "") -> None:
        """Report spend to Governor after cloud call."""
        try:
            from controltower.governor import get_governor

            gov = get_governor()
            gov.record_spend("port", amount, description)
        except ImportError:
            # Governor not available, skip reporting
            pass

    def _resolve_model(self, tier: str) -> tuple[str, str]:
        """
        Resolve tier to provider/model.

        Tries Customs' ModelResolver first, falls back to defaults.
        """
        try:
            from customs.models import get_model

            spec = get_model(tier, check_availability=False)
            return spec.provider, spec.model
        except (ImportError, ValueError):
            # Fall back to defaults
            config = self.DEFAULT_MODELS.get(tier, self.DEFAULT_MODELS["balanced"])
            return config["provider"], config["model"]

    def _get_fallback_tier(self, current_tier: str) -> Optional[str]:
        """Get the next tier to fall back to."""
        tiers = ["fast", "balanced", "powerful"]
        try:
            idx = tiers.index(current_tier)
            if idx + 1 < len(tiers):
                return tiers[idx + 1]
        except ValueError:
            pass
        return None

    async def complete(
        self,
        prompt: str,
        tier: str = "balanced",
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        force_cloud: bool = False,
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
            force_cloud: Force cloud provider (skip Ollama)
            **kwargs: Additional provider-specific options

        Returns:
            PortResponse with generated content
        """
        provider, model = self._resolve_model(tier)

        # Cerebras is the primary provider for fast/balanced tiers
        if provider == "cerebras":
            try:
                return await self._cerebras_generate(
                    prompt=prompt,
                    tier=tier,
                    system=system,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
            except (ImportError, ValueError, RuntimeError) as e:
                logger.warning(f"Cerebras unavailable ({e}), falling back to Ollama")
                provider = "ollama"  # Fall through to Ollama

        # Try Ollama if configured or as fallback
        if provider == "ollama" and not force_cloud:
            try:
                try:
                    return await self._ollama_generate(
                        prompt=prompt,
                        model=model,
                        tier=tier,
                        system=system,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        **kwargs,
                    )
                except CircuitBreakerOpen as e:
                    # Circuit is open, fail fast to cloud
                    if not self._cloud_enabled:
                        raise
                    logger.warning(f"Circuit breaker open for Ollama ({e}), falling back to cloud")
                except aiohttp.ClientConnectorError:
                    if not self._cloud_enabled:
                        raise

                    fallback_tier = self._get_fallback_tier(tier)
                    if not fallback_tier:
                        logger.warning(f"Ollama failed for {tier}, no fallback tier available")
                        raise

                    logger.warning(f"Ollama failed for {tier}, falling back to {fallback_tier}")
                    return await self.complete(
                        prompt,
                        tier=fallback_tier,
                        max_tokens=max_tokens,
                        temperature=temperature,
                        **kwargs,
                    )
            except (aiohttp.ClientError, ConnectionError) as e:
                # Catch-all for non-connector errors that should still trigger cloud fallback
                if not self._cloud_enabled:
                    raise
                logger.warning(f"Ollama unavailable ({e}), falling back to cloud")

        # Cloud fallback
        if self._cloud_enabled or force_cloud or provider in ("anthropic", "gemini"):
            return await self._cloud_generate(
                prompt=prompt,
                tier=tier,
                system=system,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            )

        raise NotImplementedError(f"Provider '{provider}' not implemented")

    async def _cloud_generate(
        self,
        prompt: str,
        tier: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs,
    ) -> PortResponse:
        """Route to appropriate cloud provider."""
        # Try Cerebras first for fast/balanced tiers (ultra-fast inference)
        if tier in ("fast", "balanced"):
            try:
                return await self._cerebras_generate(
                    prompt=prompt,
                    tier=tier,
                    system=system,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
            except (ImportError, ValueError, RuntimeError) as e:
                logger.warning(f"Cerebras unavailable ({e}), trying other cloud providers")

        if self._preferred_cloud == "gemini":
            try:
                return await self._gemini_generate(
                    prompt=prompt,
                    tier=tier,
                    system=system,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
            except (ImportError, ValueError) as e:
                logger.warning(f"Gemini unavailable ({e}), trying Anthropic")
                return await self._anthropic_generate(
                    prompt=prompt,
                    tier=tier,
                    system=system,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
        else:
            try:
                return await self._anthropic_generate(
                    prompt=prompt,
                    tier=tier,
                    system=system,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
            except (ImportError, ValueError) as e:
                logger.warning(f"Anthropic unavailable ({e}), trying Gemini")
                return await self._gemini_generate(
                    prompt=prompt,
                    tier=tier,
                    system=system,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )

    async def chat(
        self,
        messages: list[dict],
        tier: str = "balanced",
        temperature: float = 0.7,
        max_tokens: int = 2048,
        force_cloud: bool = False,
        **kwargs,
    ) -> PortResponse:
        """
        Chat completion with message history.

        Args:
            messages: List of {"role": "user"|"assistant"|"system", "content": str}
            tier: Capability tier
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            force_cloud: Force cloud provider (skip Ollama)
            **kwargs: Additional options

        Returns:
            PortResponse with assistant message
        """
        provider, model = self._resolve_model(tier)

        # Cerebras is the primary provider for fast/balanced tiers
        if provider == "cerebras":
            try:
                return await self._cerebras_chat(
                    messages=messages,
                    tier=tier,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
            except (ImportError, ValueError, RuntimeError) as e:
                logger.warning(f"Cerebras unavailable ({e}), falling back to Ollama")
                provider = "ollama"  # Fall through to Ollama

        # Try Ollama if configured or as fallback
        if provider == "ollama" and not force_cloud:
            try:
                return await self._ollama_chat(
                    messages=messages,
                    model=model,
                    tier=tier,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
            except CircuitBreakerOpen as e:
                # Circuit is open, fail fast to cloud
                if not self._cloud_enabled:
                    raise
                logger.warning(f"Circuit breaker open for Ollama ({e}), falling back to cloud")
            except (aiohttp.ClientError, ConnectionError) as e:
                if not self._cloud_enabled:
                    raise
                logger.warning(f"Ollama unavailable ({e}), falling back to cloud")

        # Cloud fallback
        if self._cloud_enabled or force_cloud or provider in ("anthropic", "gemini"):
            return await self._cloud_chat(
                messages=messages,
                tier=tier,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            )

        raise NotImplementedError(f"Provider '{provider}' not implemented")

    async def _cloud_chat(
        self,
        messages: list[dict],
        tier: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs,
    ) -> PortResponse:
        """Route chat to appropriate cloud provider."""
        # Try Cerebras first for fast/balanced tiers (ultra-fast inference)
        if tier in ("fast", "balanced"):
            try:
                return await self._cerebras_chat(
                    messages=messages,
                    tier=tier,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
            except (ImportError, ValueError, RuntimeError) as e:
                logger.warning(f"Cerebras unavailable ({e}), trying other cloud providers")

        if self._preferred_cloud == "gemini":
            try:
                return await self._gemini_chat(
                    messages=messages,
                    tier=tier,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
            except (ImportError, ValueError) as e:
                logger.warning(f"Gemini unavailable ({e}), trying Anthropic")
                return await self._anthropic_chat(
                    messages=messages,
                    tier=tier,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
        else:
            try:
                return await self._anthropic_chat(
                    messages=messages,
                    tier=tier,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
            except (ImportError, ValueError) as e:
                logger.warning(f"Anthropic unavailable ({e}), trying Gemini")
                return await self._gemini_chat(
                    messages=messages,
                    tier=tier,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )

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
        elif provider == "anthropic":
            # Anthropic doesn't offer embeddings — fall back to Ollama
            logger.info("Anthropic has no embedding API; falling back to Ollama")
            fallback_model = self.OLLAMA_MODELS.get("embedding", "nomic-embed-text")
            return await self._ollama_embed(text, fallback_model)
        elif provider == "gemini":
            # Gemini embedding fallback to Ollama (native Gemini embed TBD)
            logger.info("Gemini embedding not yet wired; falling back to Ollama")
            fallback_model = self.OLLAMA_MODELS.get("embedding", "nomic-embed-text")
            return await self._ollama_embed(text, fallback_model)
        else:
            # Unknown provider — try Ollama as last resort
            logger.warning(f"Unknown embed provider '{provider}'; falling back to Ollama")
            fallback_model = self.OLLAMA_MODELS.get("embedding", "nomic-embed-text")
            return await self._ollama_embed(text, fallback_model)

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
        breaker = self.get_provider_breaker("ollama")

        with breaker:
            with _tracer.span(
                "ollama.generate",
                {
                    "model": model,
                    "tier": tier,
                    "max_tokens": max_tokens,
                    "prompt_length": len(prompt),
                },
            ) as span:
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

                # Record latency in history
                self._latency_history.append(latency)

                # Record metrics in span
                tokens_in = data.get("prompt_eval_count", 0)
                tokens_out = data.get("eval_count", 0)
                span.set_attribute("tokens_in", tokens_in)
                span.set_attribute("tokens_out", tokens_out)
                span.set_attribute("latency_ms", latency)
                span.add_event("completion_success")

                # Export trace
                _exporter.export_single(span)

                return PortResponse(
                    content=data.get("response", ""),
                    model=model,
                    provider="ollama",
                    tier=tier,
                    tokens_in=tokens_in,
                    tokens_out=tokens_out,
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
        breaker = self.get_provider_breaker("ollama")

        with breaker:
            with _tracer.span(
                "ollama.chat",
                {
                    "model": model,
                    "tier": tier,
                    "max_tokens": max_tokens,
                    "message_count": len(messages),
                },
            ) as span:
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

                # Record latency in history
                self._latency_history.append(latency)

                # Record metrics in span
                tokens_in = data.get("prompt_eval_count", 0)
                tokens_out = data.get("eval_count", 0)
                span.set_attribute("tokens_in", tokens_in)
                span.set_attribute("tokens_out", tokens_out)
                span.set_attribute("latency_ms", latency)
                span.add_event("chat_success")

                # Export trace
                _exporter.export_single(span)

                return PortResponse(
                    content=data.get("message", {}).get("content", ""),
                    model=model,
                    provider="ollama",
                    tier=tier,
                    tokens_in=tokens_in,
                    tokens_out=tokens_out,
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

    # =========================================================================
    # Anthropic Implementation
    # =========================================================================

    async def _anthropic_generate(
        self,
        prompt: str,
        tier: str,
        system: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: int = 2048,
        **kwargs,
    ) -> PortResponse:
        """Call Anthropic API for completion."""
        model = self.ANTHROPIC_MODELS.get(tier, self.ANTHROPIC_MODELS["balanced"])

        # Estimate cost and check budget
        estimated_cost = self._estimate_anthropic_cost(len(prompt), max_tokens, model)
        if not self._check_governor_budget(estimated_cost):
            raise ValueError(f"Insufficient budget for cloud call (est: ${estimated_cost:.4f})")

        client = self._get_anthropic_client()
        start = datetime.now()

        # Build messages for Anthropic format
        messages = [{"role": "user", "content": prompt}]

        # Build API call kwargs
        api_kwargs = {
            "model": model,
            "max_tokens": max_tokens,
            "system": system or "You are a helpful assistant.",
            "messages": messages,
        }

        # Enable adaptive thinking for powerful tier (Opus 4.6)
        use_thinking = kwargs.get("use_thinking", tier == "powerful")
        if use_thinking:
            api_kwargs["thinking"] = {"type": "adaptive"}
        else:
            # Use caller's temperature if provided, otherwise tier default
            temp = temperature if temperature is not None else self.TIER_TEMPERATURES.get(tier, 0.5)
            api_kwargs["temperature"] = temp

        # Run sync client in executor for async compatibility
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: client.messages.create(**api_kwargs),
        )

        latency = (datetime.now() - start).total_seconds() * 1000

        # Extract content (skip thinking blocks)
        content = ""
        if response.content:
            for block in response.content:
                if block.type == "text":
                    content = block.text
                    break

        # Calculate actual cost
        tokens_in = response.usage.input_tokens
        tokens_out = response.usage.output_tokens
        actual_cost = self._calculate_anthropic_cost(tokens_in, tokens_out, model)

        # Report to Governor
        self._report_governor_spend(actual_cost, f"anthropic/{model}")

        return PortResponse(
            content=content,
            model=model,
            provider="anthropic",
            tier=tier,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency,
            is_fallback=True,
            raw={"model": model, "usage": {"input_tokens": tokens_in, "output_tokens": tokens_out}},
        )

    async def _anthropic_chat(
        self,
        messages: list[dict],
        tier: str,
        temperature: Optional[float] = None,
        max_tokens: int = 2048,
        **kwargs,
    ) -> PortResponse:
        """Call Anthropic API for chat."""
        model = self.ANTHROPIC_MODELS.get(tier, self.ANTHROPIC_MODELS["balanced"])

        # Extract system message if present
        system = "You are a helpful assistant."
        chat_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system = msg["content"]
            else:
                chat_messages.append({"role": msg["role"], "content": msg["content"]})

        # Estimate input tokens roughly
        total_input = sum(len(m.get("content", "")) for m in messages)
        estimated_cost = self._estimate_anthropic_cost(total_input, max_tokens, model)
        if not self._check_governor_budget(estimated_cost):
            raise ValueError(f"Insufficient budget for cloud call (est: ${estimated_cost:.4f})")

        client = self._get_anthropic_client()
        start = datetime.now()

        # Build API call kwargs
        api_kwargs = {
            "model": model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": chat_messages,
        }

        # Enable adaptive thinking for powerful tier (Opus 4.6)
        use_thinking = kwargs.get("use_thinking", tier == "powerful")
        if use_thinking:
            api_kwargs["thinking"] = {"type": "adaptive"}
        else:
            # Use caller's temperature if provided, otherwise tier default
            temp = temperature if temperature is not None else self.TIER_TEMPERATURES.get(tier, 0.5)
            api_kwargs["temperature"] = temp

        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: client.messages.create(**api_kwargs),
        )

        latency = (datetime.now() - start).total_seconds() * 1000

        # Extract content (skip thinking blocks)
        content = ""
        if response.content:
            for block in response.content:
                if block.type == "text":
                    content = block.text
                    break

        tokens_in = response.usage.input_tokens
        tokens_out = response.usage.output_tokens
        actual_cost = self._calculate_anthropic_cost(tokens_in, tokens_out, model)

        self._report_governor_spend(actual_cost, f"anthropic/{model}")

        return PortResponse(
            content=content,
            model=model,
            provider="anthropic",
            tier=tier,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency,
            is_fallback=True,
            raw={"model": model, "usage": {"input_tokens": tokens_in, "output_tokens": tokens_out}},
        )

    def _estimate_anthropic_cost(self, input_chars: int, max_output: int, model: str) -> float:
        """Estimate cost for Anthropic call (rough, for budget check)."""
        # Rough token estimate: ~4 chars per token
        est_input_tokens = input_chars // 4
        est_output_tokens = max_output // 2  # Assume half of max used

        return self._calculate_anthropic_cost(est_input_tokens, est_output_tokens, model)

    def _calculate_anthropic_cost(self, input_tokens: int, output_tokens: int, model: str) -> float:
        """Calculate actual cost for Anthropic call."""
        # Pricing per 1M tokens (as of 2025)
        pricing = {
            "claude-haiku-4-5-20251001": {"input": 0.80, "output": 4.0},
            "claude-sonnet-4-5-20250929": {"input": 3.0, "output": 15.0},
            "claude-opus-4-6": {"input": 15.0, "output": 75.0},
        }
        rates = pricing.get(model, pricing["claude-sonnet-4-5-20250929"])
        return (input_tokens * rates["input"] + output_tokens * rates["output"]) / 1_000_000

    # =========================================================================
    # Gemini Implementation
    # =========================================================================

    async def _gemini_generate(
        self,
        prompt: str,
        tier: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs,
    ) -> PortResponse:
        """Call Gemini API for completion."""
        import google.generativeai as genai

        self._configure_gemini()
        model_name = self.GEMINI_MODELS.get(tier, self.GEMINI_MODELS["balanced"])

        # Estimate cost and check budget
        estimated_cost = self._estimate_gemini_cost(len(prompt), max_tokens, model_name)
        if not self._check_governor_budget(estimated_cost):
            raise ValueError(f"Insufficient budget for cloud call (est: ${estimated_cost:.4f})")

        start = datetime.now()

        # Configure model with system instruction
        generation_config = genai.GenerationConfig(
            temperature=temperature,
            max_output_tokens=max_tokens,
        )

        model = genai.GenerativeModel(
            model_name=model_name,
            generation_config=generation_config,
            system_instruction=system,
        )

        # Run in executor for async
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: model.generate_content(prompt),
        )

        latency = (datetime.now() - start).total_seconds() * 1000

        content = response.text if response.text else ""

        # Token counts from usage metadata
        tokens_in = getattr(response.usage_metadata, "prompt_token_count", 0)
        tokens_out = getattr(response.usage_metadata, "candidates_token_count", 0)
        actual_cost = self._calculate_gemini_cost(tokens_in, tokens_out, model_name)

        self._report_governor_spend(actual_cost, f"gemini/{model_name}")

        return PortResponse(
            content=content,
            model=model_name,
            provider="gemini",
            tier=tier,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency,
            is_fallback=True,
            raw={"model": model_name},
        )

    async def _gemini_chat(
        self,
        messages: list[dict],
        tier: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs,
    ) -> PortResponse:
        """Call Gemini API for chat."""
        import google.generativeai as genai

        self._configure_gemini()
        model_name = self.GEMINI_MODELS.get(tier, self.GEMINI_MODELS["balanced"])

        # Extract system message and convert history
        system = None
        history = []
        for msg in messages[:-1]:  # All but last
            if msg["role"] == "system":
                system = msg["content"]
            else:
                role = "user" if msg["role"] == "user" else "model"
                history.append({"role": role, "parts": [msg["content"]]})

        # Last message is the current user input
        current_message = messages[-1]["content"] if messages else ""

        total_input = sum(len(m.get("content", "")) for m in messages)
        estimated_cost = self._estimate_gemini_cost(total_input, max_tokens, model_name)
        if not self._check_governor_budget(estimated_cost):
            raise ValueError(f"Insufficient budget for cloud call (est: ${estimated_cost:.4f})")

        start = datetime.now()

        generation_config = genai.GenerationConfig(
            temperature=temperature,
            max_output_tokens=max_tokens,
        )

        model = genai.GenerativeModel(
            model_name=model_name,
            generation_config=generation_config,
            system_instruction=system,
        )

        chat = model.start_chat(history=history)

        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: chat.send_message(current_message),
        )

        latency = (datetime.now() - start).total_seconds() * 1000

        content = response.text if response.text else ""

        tokens_in = getattr(response.usage_metadata, "prompt_token_count", 0)
        tokens_out = getattr(response.usage_metadata, "candidates_token_count", 0)
        actual_cost = self._calculate_gemini_cost(tokens_in, tokens_out, model_name)

        self._report_governor_spend(actual_cost, f"gemini/{model_name}")

        return PortResponse(
            content=content,
            model=model_name,
            provider="gemini",
            tier=tier,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency,
            is_fallback=True,
            raw={"model": model_name},
        )

    def _estimate_gemini_cost(self, input_chars: int, max_output: int, model: str) -> float:
        """Estimate cost for Gemini call."""
        est_input_tokens = input_chars // 4
        est_output_tokens = max_output // 2
        return self._calculate_gemini_cost(est_input_tokens, est_output_tokens, model)

    def _calculate_gemini_cost(self, input_tokens: int, output_tokens: int, model: str) -> float:
        """Calculate actual cost for Gemini call."""
        # Pricing per 1M tokens (as of 2025)
        pricing = {
            "gemini-1.5-flash": {"input": 0.075, "output": 0.30},
            "gemini-1.5-pro": {"input": 1.25, "output": 5.00},
        }
        rates = pricing.get(model, pricing["gemini-1.5-pro"])
        return (input_tokens * rates["input"] + output_tokens * rates["output"]) / 1_000_000

    # =========================================================================
    # Cerebras Implementation (Ultra-fast inference)
    # =========================================================================

    async def _cerebras_generate(
        self,
        prompt: str,
        tier: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs,
    ) -> PortResponse:
        """Call Cerebras API for completion."""
        model = self.CEREBRAS_MODELS.get(tier, self.CEREBRAS_MODELS["balanced"])

        # Estimate cost and check budget
        estimated_cost = self._estimate_cerebras_cost(len(prompt), max_tokens, model)
        if not self._check_governor_budget(estimated_cost):
            raise ValueError(f"Insufficient budget for cloud call (est: ${estimated_cost:.4f})")

        client = self._get_cerebras_client()
        start = datetime.now()

        # Build messages for Cerebras (OpenAI-compatible)
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        # Run sync client in executor for async compatibility
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: client.chat.completions.create(
                model=model,
                messages=messages,
                max_completion_tokens=max_tokens,
                temperature=temperature,
            ),
        )

        latency = (datetime.now() - start).total_seconds() * 1000

        content = ""
        if response.choices:
            content = response.choices[0].message.content or ""

        tokens_in = response.usage.prompt_tokens if response.usage else 0
        tokens_out = response.usage.completion_tokens if response.usage else 0
        actual_cost = self._calculate_cerebras_cost(tokens_in, tokens_out, model)

        self._report_governor_spend(actual_cost, f"cerebras/{model}")

        return PortResponse(
            content=content,
            model=model,
            provider="cerebras",
            tier=tier,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency,
            is_fallback=False,  # Cerebras is primary, not fallback
            raw={"model": model, "usage": {"input_tokens": tokens_in, "output_tokens": tokens_out}},
        )

    async def _cerebras_chat(
        self,
        messages: list[dict],
        tier: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs,
    ) -> PortResponse:
        """Call Cerebras API for chat."""
        model = self.CEREBRAS_MODELS.get(tier, self.CEREBRAS_MODELS["balanced"])

        # Extract system message if present, build chat messages
        chat_messages = []
        for msg in messages:
            chat_messages.append({"role": msg["role"], "content": msg["content"]})

        total_input = sum(len(m.get("content", "")) for m in messages)
        estimated_cost = self._estimate_cerebras_cost(total_input, max_tokens, model)
        if not self._check_governor_budget(estimated_cost):
            raise ValueError(f"Insufficient budget for cloud call (est: ${estimated_cost:.4f})")

        client = self._get_cerebras_client()
        start = datetime.now()

        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: client.chat.completions.create(
                model=model,
                messages=chat_messages,
                max_completion_tokens=max_tokens,
                temperature=temperature,
            ),
        )

        latency = (datetime.now() - start).total_seconds() * 1000

        content = ""
        if response.choices:
            content = response.choices[0].message.content or ""

        tokens_in = response.usage.prompt_tokens if response.usage else 0
        tokens_out = response.usage.completion_tokens if response.usage else 0
        actual_cost = self._calculate_cerebras_cost(tokens_in, tokens_out, model)

        self._report_governor_spend(actual_cost, f"cerebras/{model}")

        return PortResponse(
            content=content,
            model=model,
            provider="cerebras",
            tier=tier,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency,
            is_fallback=False,
            raw={"model": model, "usage": {"input_tokens": tokens_in, "output_tokens": tokens_out}},
        )

    def _estimate_cerebras_cost(self, input_chars: int, max_output: int, model: str) -> float:
        """Estimate cost for Cerebras call."""
        est_input_tokens = input_chars // 4
        est_output_tokens = max_output // 2
        return self._calculate_cerebras_cost(est_input_tokens, est_output_tokens, model)

    def _calculate_cerebras_cost(self, input_tokens: int, output_tokens: int, model: str) -> float:
        """Calculate actual cost for Cerebras call."""
        # Pricing per 1M tokens (as of 2026)
        pricing = {
            "llama-3.1-8b": {"input": 0.10, "output": 0.10},
            "llama-3.3-70b": {"input": 0.85, "output": 1.20},
            "llama-4-scout-17b-16e-instruct": {"input": 0.20, "output": 0.60},
        }
        rates = pricing.get(model, pricing["llama-3.3-70b"])
        return (input_tokens * rates["input"] + output_tokens * rates["output"]) / 1_000_000


# =============================================================================
# Singleton and Convenience Functions
# =============================================================================

_client: Optional[PortClient] = None


def get_circuit_status() -> dict[str, dict]:
    """Get status of all circuit breakers."""
    client = get_client()
    status = {}
    for provider, breaker in client._breakers.items():
        stats = breaker.stats()
        status[provider] = {
            "state": stats.state.value,
            "failure_count": stats.failure_count,
            "success_count": stats.success_count,
            "total_failures": stats.total_failures,
            "total_successes": stats.total_successes,
            "total_rejected": stats.total_rejected,
        }
    return status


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
