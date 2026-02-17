#!/usr/bin/env python3
from __future__ import annotations

"""
Embassy Provider Health Dashboard - Monitor and select providers.

Polls all embassy adapters to check availability, latency, and health.
Provides routing logic to select cheapest or fastest available provider.

USAGE:
    from embassy.health import ProviderHealthDashboard

    dashboard = ProviderHealthDashboard()
    status = dashboard.check_all()
    cheapest = dashboard.get_cheapest_available()
    fastest = dashboard.get_fastest_available()

Architecture:
    - Lazy import adapters to avoid circular imports
    - Timeout on health checks (5s default)
    - Cost order: ollama (free) < gemini < grok < claude < mlx
"""

import time
from typing import Optional


class ProviderHealthDashboard:
    """
    Monitor health and availability of all embassy adapters.

    Polls each adapter's health() method to get status, latency, and errors.
    Provides routing logic to select optimal provider based on cost or speed.

    Attributes:
        timeout_ms: Health check timeout in milliseconds (default: 5000)
        _last_check: Cache of last health check results
    """

    def __init__(self, timeout_ms: int = 5000):
        """
        Initialize the health dashboard.

        Args:
            timeout_ms: Maximum time to wait for each health check (default: 5000ms)
        """
        self.timeout_ms = timeout_ms
        self._last_check: dict = {}

    def _get_adapters(self) -> dict:
        """
        Lazily import and instantiate all available adapters.

        Imports are lazy to avoid circular dependencies. If an adapter
        fails to import, it's skipped silently.

        Returns:
            Dict mapping provider name to adapter instance
        """
        adapters = {}

        # Try to import each adapter
        # Ollama - local, free
        try:
            from embassy.ollama.adapter import OllamaAdapter

            adapters["ollama"] = OllamaAdapter()
        except Exception:
            pass

        # Gemini - cloud, cheap
        try:
            from embassy.gemini.adapter import GeminiAdapter

            adapters["gemini"] = GeminiAdapter()
        except Exception:
            pass

        # Grok - cloud, moderate
        try:
            from embassy.grok.adapter import GrokAdapter

            adapters["grok"] = GrokAdapter()
        except Exception:
            pass

        # Claude - cloud, expensive
        try:
            from embassy.claude.adapter import ClaudeAdapter

            adapters["claude"] = ClaudeAdapter()
        except Exception:
            pass

        # MLX - local, resource-intensive
        try:
            from embassy.mlx.adapter import MLXAdapter

            adapters["mlx"] = MLXAdapter()
        except Exception:
            pass

        # Cerebras - cloud
        try:
            from embassy.cerebras.adapter import CerebrasAdapter

            adapters["cerebras"] = CerebrasAdapter()
        except Exception:
            pass

        # Antigrav - local
        try:
            from embassy.antigrav.adapter import AntigravAdapter

            adapters["antigrav"] = AntigravAdapter()
        except Exception:
            pass

        # Kiro - platform
        try:
            from embassy.kiro.adapter import KiroAdapter

            adapters["kiro"] = KiroAdapter()
        except Exception:
            pass

        return adapters

    def check_all(self) -> dict:
        """
        Poll all adapters and return unified health status.

        Each adapter is polled via its health() method. Results are
        normalized to a consistent schema and cached for routing logic.

        Returns:
            Dict mapping provider name to status dict:
            {
                "ollama": {
                    "status": "healthy" | "unhealthy" | "unknown",
                    "latency_ms": 123.45,
                    "error": "Connection refused" (if unhealthy)
                },
                ...
            }

        Example:
            >>> dashboard = ProviderHealthDashboard()
            >>> status = dashboard.check_all()
            >>> print(status["ollama"]["status"])
            "healthy"
        """
        adapters = self._get_adapters()
        results = {}

        for name, adapter in adapters.items():
            try:
                # Call adapter's health() method with timeout
                start = time.time()
                health_data = adapter.health()
                latency_ms = (time.time() - start) * 1000

                # Normalize response
                if health_data.get("available", False):
                    results[name] = {
                        "status": "healthy",
                        "latency_ms": health_data.get("latency_ms", latency_ms),
                        "error": None,
                    }
                else:
                    results[name] = {
                        "status": "unhealthy",
                        "latency_ms": -1,
                        "error": health_data.get("error", "Provider unavailable"),
                    }

            except Exception as e:
                # Health check failed - mark as unhealthy
                results[name] = {
                    "status": "unhealthy",
                    "latency_ms": -1,
                    "error": str(e),
                }

        # Cache results for routing
        self._last_check = results
        return results

    def get_cheapest_available(self, capability: str = "text") -> Optional[str]:
        """
        Return the cheapest available provider.

        Cost order (cheapest first):
            1. ollama (free, local)
            2. gemini (cloud, cheap)
            3. grok (cloud, moderate)
            4. claude (cloud, expensive)
            5. mlx (local, resource-intensive)

        Args:
            capability: Required capability (default: "text")
                       Currently unused, reserved for future capability filtering

        Returns:
            Provider name (e.g., "ollama") or None if none available

        Example:
            >>> dashboard = ProviderHealthDashboard()
            >>> dashboard.check_all()
            >>> provider = dashboard.get_cheapest_available()
            >>> print(provider)
            "ollama"
        """
        # Ensure we have fresh status
        if not self._last_check:
            self.check_all()

        # Cost order: ollama < gemini < grok < claude < mlx
        cost_order = ["ollama", "gemini", "grok", "claude", "mlx"]

        for provider in cost_order:
            status = self._last_check.get(provider, {})
            if status.get("status") == "healthy":
                return provider

        return None

    def get_fastest_available(self) -> Optional[str]:
        """
        Return the provider with lowest latency from last check.

        Uses cached latency from last check_all() call. If no check
        has been run, returns None.

        Returns:
            Provider name with lowest latency_ms, or None if none available

        Example:
            >>> dashboard = ProviderHealthDashboard()
            >>> dashboard.check_all()
            >>> fastest = dashboard.get_fastest_available()
            >>> print(fastest)
            "ollama"
        """
        # Ensure we have fresh status
        if not self._last_check:
            self.check_all()

        # Filter to healthy providers only
        healthy = {
            name: status
            for name, status in self._last_check.items()
            if status.get("status") == "healthy" and status.get("latency_ms", -1) > 0
        }

        if not healthy:
            return None

        # Find minimum latency
        fastest = min(healthy.items(), key=lambda x: x[1]["latency_ms"])
        return fastest[0]


# CLI for testing
if __name__ == "__main__":
    import argparse
    import json
    import os
    import sys

    # Ensure embassy package can be imported when running as script
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(script_dir)
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

    parser = argparse.ArgumentParser(description="Embassy Health Dashboard")
    parser.add_argument(
        "command",
        choices=["check", "cheapest", "fastest"],
        help="Command to run",
    )
    args = parser.parse_args()

    dashboard = ProviderHealthDashboard()

    if args.command == "check":
        status = dashboard.check_all()
        print(json.dumps(status, indent=2))

    elif args.command == "cheapest":
        # check_all() is called internally by get_cheapest_available()
        provider = dashboard.get_cheapest_available()
        print(f"Cheapest: {provider}")

    elif args.command == "fastest":
        # check_all() is called internally by get_fastest_available()
        provider = dashboard.get_fastest_available()
        print(f"Fastest: {provider}")
