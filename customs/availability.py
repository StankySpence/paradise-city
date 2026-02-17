#!/usr/bin/env python3
"""
Model Availability Checker - Verifies models are accessible.

Checks provider endpoints and triggers fallback when primary unavailable.
"""

import os
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class AvailabilityResult:
    """Result of availability check."""

    provider: str
    model: str
    available: bool
    latency_ms: Optional[float] = None
    error: Optional[str] = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class AvailabilityChecker:
    """
    Checks model availability across providers.

    Supports Ollama (local) and cloud providers via env var checks.
    """

    # Cache results for this many seconds
    CACHE_TTL_SECONDS = 60

    def __init__(self):
        """Initialize the checker."""
        self._cache: dict[tuple[str, str], AvailabilityResult] = {}

    def check(
        self,
        provider: str,
        model: str,
        use_cache: bool = True,
    ) -> AvailabilityResult:
        """
        Check if a model is available.

        Args:
            provider: Provider name (ollama, anthropic, google, etc.)
            model: Model name

        Returns:
            AvailabilityResult with status
        """
        cache_key = (provider, model)

        # Check cache
        if use_cache and cache_key in self._cache:
            cached = self._cache[cache_key]
            age = (datetime.now(timezone.utc) - cached.timestamp).total_seconds()
            if age < self.CACHE_TTL_SECONDS:
                return cached

        # Check availability based on provider
        if provider == "ollama":
            result = self._check_ollama(model)
        elif provider == "antigrav":
            result = self._check_antigrav(model)
        elif provider == "anthropic":
            result = self._check_anthropic(model)
        elif provider == "google":
            result = self._check_google(model)
        elif provider == "openai":
            result = self._check_openai(model)
        else:
            result = AvailabilityResult(
                provider=provider,
                model=model,
                available=False,
                error=f"Unknown provider: {provider}",
            )

        # Cache result
        self._cache[cache_key] = result
        return result

    def _check_ollama(self, model: str) -> AvailabilityResult:
        """Check Ollama model availability."""
        try:
            # Check if ollama is running
            result = subprocess.run(
                ["ollama", "list"],
                capture_output=True,
                text=True,
                timeout=5,
            )

            if result.returncode != 0:
                return AvailabilityResult(
                    provider="ollama",
                    model=model,
                    available=False,
                    error="Ollama not running",
                )

            # Check if specific model is available
            models = result.stdout.lower()
            model_base = model.split(":")[0].lower()

            available = model_base in models or model.lower() in models

            return AvailabilityResult(
                provider="ollama",
                model=model,
                available=available,
                error=None if available else f"Model {model} not found",
            )

        except subprocess.TimeoutExpired:
            return AvailabilityResult(
                provider="ollama",
                model=model,
                available=False,
                error="Ollama timeout",
            )
        except FileNotFoundError:
            return AvailabilityResult(
                provider="ollama",
                model=model,
                available=False,
                error="Ollama not installed",
            )

    def _check_antigrav(self, model: str) -> AvailabilityResult:
        """Check Antigrav availability (local router)."""
        # Antigrav is available if ANTIGRAV_URL is set
        url = os.environ.get("ANTIGRAV_URL")
        if url:
            return AvailabilityResult(
                provider="antigrav",
                model=model,
                available=True,
            )
        return AvailabilityResult(
            provider="antigrav",
            model=model,
            available=False,
            error="ANTIGRAV_URL not set",
        )

    def _check_anthropic(self, model: str) -> AvailabilityResult:
        """Check Anthropic availability via API key."""
        key = os.environ.get("ANTHROPIC_API_KEY")
        if key and len(key) > 10:
            return AvailabilityResult(
                provider="anthropic",
                model=model,
                available=True,
            )
        return AvailabilityResult(
            provider="anthropic",
            model=model,
            available=False,
            error="ANTHROPIC_API_KEY not set",
        )

    def _check_google(self, model: str) -> AvailabilityResult:
        """Check Google availability via API key."""
        key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
        if key and len(key) > 10:
            return AvailabilityResult(
                provider="google",
                model=model,
                available=True,
            )
        return AvailabilityResult(
            provider="google",
            model=model,
            available=False,
            error="GOOGLE_API_KEY not set",
        )

    def _check_openai(self, model: str) -> AvailabilityResult:
        """Check OpenAI availability via API key."""
        key = os.environ.get("OPENAI_API_KEY")
        if key and len(key) > 10:
            return AvailabilityResult(
                provider="openai",
                model=model,
                available=True,
            )
        return AvailabilityResult(
            provider="openai",
            model=model,
            available=False,
            error="OPENAI_API_KEY not set",
        )

    def clear_cache(self) -> None:
        """Clear the availability cache."""
        self._cache.clear()

    def get_cached_results(self) -> list[AvailabilityResult]:
        """Get all cached results."""
        return list(self._cache.values())


# Singleton instance
_checker: Optional[AvailabilityChecker] = None


def get_checker() -> AvailabilityChecker:
    """Get or create the singleton AvailabilityChecker."""
    global _checker
    if _checker is None:
        _checker = AvailabilityChecker()
    return _checker


def reset_checker() -> None:
    """Reset the singleton checker."""
    global _checker
    _checker = None


def is_model_available(
    provider: str,
    model: str,
    use_cache: bool = True,
) -> bool:
    """
    Check if a model is available.

    Convenience function using the singleton checker.

    Args:
        provider: Provider name
        model: Model name
        use_cache: Use cached results

    Returns:
        True if available
    """
    result = get_checker().check(provider, model, use_cache)
    return result.available


def check_availability(
    provider: str,
    model: str,
) -> AvailabilityResult:
    """
    Check model availability with full result.

    Args:
        provider: Provider name
        model: Model name

    Returns:
        AvailabilityResult with details
    """
    return get_checker().check(provider, model)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Model Availability Checker")
    parser.add_argument("provider", help="Provider name")
    parser.add_argument("model", help="Model name")
    parser.add_argument("--no-cache", action="store_true", help="Skip cache")

    args = parser.parse_args()

    result = check_availability(args.provider, args.model)
    print(f"Provider: {result.provider}")
    print(f"Model: {result.model}")
    print(f"Available: {result.available}")
    if result.latency_ms:
        print(f"Latency: {result.latency_ms:.1f}ms")
    if result.error:
        print(f"Error: {result.error}")
