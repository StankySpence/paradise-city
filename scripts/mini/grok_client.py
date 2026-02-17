#!/usr/bin/env python3
"""
Grok Client for Finance Sentinel - Standalone version.

USAGE:
    from grok_client import GrokClient, analyze_opportunity

    client = GrokClient()
    result = client.analyze_opportunity(nws_data, market_data, signals)

Deploy to: ~/DEV/finance-sentinel/monitors/grok_client.py
"""

import json
import os
import re
from pathlib import Path
from typing import Optional

import httpx


class GrokClient:
    """
    Grok Client for financial analysis.

    Uses xAI's Grok-4.1 with 2M context window for
    processing large financial datasets.
    """

    API_BASE = "https://api.x.ai/v1"
    MODEL = "grok-4.1"

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize client.

        Args:
            api_key: xAI API key (falls back to XAI_API_KEY env or MASTER_KEYS.env)
        """
        self.api_key = api_key or self._load_key()
        self.client = httpx.Client(timeout=120.0)

    def _load_key(self) -> Optional[str]:
        """Load API key from environment or secrets."""
        if key := os.environ.get("XAI_API_KEY"):
            return key

        secrets = Path.home() / ".secrets" / "MASTER_KEYS.env"
        if secrets.exists():
            for line in secrets.read_text().splitlines():
                line = line.strip()
                if line.startswith("XAI_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"')

        return None

    @property
    def available(self) -> bool:
        """Check if API key is configured."""
        return bool(self.api_key)

    def _call(self, prompt: str, max_tokens: int = 2048) -> str:
        """Make API call to Grok."""
        if not self.api_key:
            raise RuntimeError("XAI_API_KEY not configured")

        response = self.client.post(
            f"{self.API_BASE}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_tokens,
                "temperature": 0.3,  # Lower temp for analysis
            },
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]

    def analyze_opportunity(
        self,
        nws: dict,
        market: dict,
        signals: list,
        context: str = "",
    ) -> dict:
        """
        Analyze trading opportunity with Grok.

        Args:
            nws: NWS weather data dict
            market: Market data dict
            signals: List of signal dictionaries
            context: Additional context string

        Returns:
            Analysis result dict with recommendation, confidence, reasoning
        """
        prompt = f"""Analyze this trading opportunity based on weather and market data.

## NWS Weather Data
{json.dumps(nws, indent=2)}

## Market Data
{json.dumps(market, indent=2)}

## Signals ({len(signals)} items)
{json.dumps(signals[:10], indent=2)}
{"... and " + str(len(signals) - 10) + " more signals" if len(signals) > 10 else ""}

{"## Additional Context" + chr(10) + context if context else ""}

## Analysis Required
Evaluate the correlation between weather patterns and market movements.
Consider:
1. Historical weather impact on relevant commodities
2. Current signal strength and reliability
3. Market timing factors
4. Risk assessment

Return your analysis as JSON in this exact format:
{{"recommendation": "BUY|SELL|HOLD", "confidence": 0.0-1.0, "reasoning": "Brief explanation", "risk_level": "LOW|MEDIUM|HIGH", "time_horizon": "hours|days|weeks"}}

JSON Response:"""

        try:
            content = self._call(prompt, max_tokens=1024)

            # Extract JSON from response
            json_match = re.search(r"\{[^{}]*\}", content, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())

            # Fallback if no JSON found
            return {
                "recommendation": "HOLD",
                "confidence": 0.0,
                "reasoning": "Could not parse analysis",
                "risk_level": "UNKNOWN",
                "time_horizon": "unknown",
                "raw_response": content,
            }

        except Exception as e:
            return {
                "recommendation": "HOLD",
                "confidence": 0.0,
                "reasoning": f"Analysis failed: {e}",
                "risk_level": "UNKNOWN",
                "time_horizon": "unknown",
                "error": str(e),
            }

    def summarize_market(self, data: dict, max_length: int = 500) -> str:
        """
        Generate a market summary.

        Args:
            data: Market data dict
            max_length: Max summary length in chars

        Returns:
            Summary string
        """
        prompt = f"""Summarize this market data in {max_length} characters or less:

{json.dumps(data, indent=2)}

Focus on:
- Key trends
- Notable movements
- Risk factors
- Opportunities

Summary:"""

        try:
            return self._call(prompt, max_tokens=512)
        except Exception as e:
            return f"Summary unavailable: {e}"

    def close(self):
        """Close HTTP client."""
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


# Convenience function
def analyze_opportunity(nws: dict, market: dict, signals: list) -> dict:
    """Quick analysis using default client."""
    with GrokClient() as client:
        return client.analyze_opportunity(nws, market, signals)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Grok Finance Client")
    parser.add_argument("--test", action="store_true", help="Test with sample data")
    parser.add_argument("--check", action="store_true", help="Check API availability")

    args = parser.parse_args()

    client = GrokClient()

    if args.check:
        print(f"API Key configured: {client.available}")
        if client.available:
            try:
                # Quick test
                result = client._call("Say 'OK' if you can hear me.", max_tokens=10)
                print(f"API Response: {result}")
            except Exception as e:
                print(f"API Error: {e}")

    elif args.test:
        if not client.available:
            print("Error: XAI_API_KEY not configured")
            exit(1)

        # Sample data
        sample_nws = {"temperature": 85, "precipitation": "low", "forecast": "clear"}
        sample_market = {"commodity": "corn", "price": 4.52, "change": 0.03}
        sample_signals = [{"type": "drought", "confidence": 0.75}]

        result = client.analyze_opportunity(sample_nws, sample_market, sample_signals)
        print(json.dumps(result, indent=2))

    else:
        parser.print_help()
