"""
OpenClaw Mayor - Main entry point.

Runs the Mayor loop: receive tasks, suggest directives, monitor progress.
Uses Cerebras for ultra-fast LLM inference.
"""

import asyncio
import hashlib
import hmac
import logging
import os
import time
from pathlib import Path
from typing import Optional

import httpx

from .cerebras_client import MayorCerebrasClient
from .tools import MAYOR_TOOLS

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

SUGGESTIONS_API_URL = os.environ.get("SUGGESTIONS_API_URL", "http://localhost:8100")
OPENCLAW_SECRET = os.environ.get("OPENCLAW_SUGGESTIONS_SECRET", "")

# HTTP client configuration for connection pooling
HTTP_TIMEOUT = httpx.Timeout(
    connect=5.0,  # Connection timeout
    read=30.0,  # Read timeout
    write=10.0,  # Write timeout
    pool=5.0,  # Pool timeout
)
HTTP_LIMITS = httpx.Limits(
    max_keepalive_connections=5, max_connections=10, keepalive_expiry=30.0
)

# Module-level client (initialized in main)
_http_client: Optional[httpx.AsyncClient] = None


def get_http_client() -> httpx.AsyncClient:
    """Get the shared HTTP client (raises if not initialized)."""
    if _http_client is None:
        raise RuntimeError("HTTP client not initialized - call init_http_client() first")
    return _http_client


async def init_http_client() -> httpx.AsyncClient:
    """Initialize the shared HTTP client for connection pooling."""
    global _http_client
    if _http_client is None:
        _http_client = httpx.AsyncClient(
            timeout=HTTP_TIMEOUT,
            limits=HTTP_LIMITS,
            http2=True,  # Enable HTTP/2 for better connection reuse
        )
    return _http_client


async def close_http_client():
    """Close the shared HTTP client."""
    global _http_client
    if _http_client is not None:
        await _http_client.aclose()
        _http_client = None


def sign_request(timestamp: str) -> str:
    """Generate HMAC signature for API authentication."""
    return hmac.new(OPENCLAW_SECRET.encode(), timestamp.encode(), hashlib.sha256).hexdigest()


async def suggest_directive(
    goal: str,
    target_building: str,
    priority: str = "P2",
    context: str = None,
    reasoning: str = None,
) -> dict:
    """
    Send a suggestion to Control Tower via the Suggestions API.

    Uses shared HTTP client for connection pooling.

    Args:
        goal: What should be done
        target_building: Target building (factory, rnd, etc.)
        priority: P0-P3
        context: Additional context
        reasoning: Why this is important

    Returns:
        Response from Suggestions API
    """
    timestamp = str(int(time.time()))
    signature = sign_request(timestamp)

    client = get_http_client()
    response = await client.post(
        f"{SUGGESTIONS_API_URL}/suggest",
        json={
            "goal": goal,
            "target_building": target_building,
            "priority": priority,
            "context": context,
            "reasoning": reasoning,
        },
        headers={
            "X-OpenClaw-Signature": signature,
            "X-OpenClaw-Timestamp": timestamp,
        },
    )

    if response.status_code == 200:
        return response.json()
    else:
        logger.error(f"Suggestion rejected: {response.status_code} - {response.text}")
        return {"status": "error", "reason": response.text}


async def get_trust_status() -> dict:
    """Get current trust status from Control Tower."""
    client = get_http_client()
    response = await client.get(f"{SUGGESTIONS_API_URL}/trust")
    return response.json()


async def main():
    """Main Mayor loop."""
    logger.info("OpenClaw Mayor starting...")

    # Initialize shared HTTP client for connection pooling
    await init_http_client()
    logger.info("HTTP client initialized with connection pooling")

    try:
        # Load system prompt (will be used when processing tasks)
        system_prompt_path = Path("/app/system_prompt.txt")
        if system_prompt_path.exists():
            _system_prompt = system_prompt_path.read_text()  # noqa: F841
        else:
            _system_prompt = "You are The Mayor of Paradise City."  # noqa: F841

        # Get initial trust status
        try:
            trust = await get_trust_status()
            logger.info(f"Trust status: {trust.get('trust_label', 'unknown')}")
        except Exception as e:
            logger.warning(f"Could not fetch trust status: {e}")

        # Initialize Cerebras client for LLM calls
        try:
            cerebras_client = MayorCerebrasClient()
            logger.info(f"Cerebras client initialized (model: {cerebras_client.model})")

            # Verify Cerebras is working
            if cerebras_client.health_check():
                logger.info("Cerebras health check passed")
            else:
                logger.warning("Cerebras health check failed - may have connectivity issues")
        except Exception as e:
            logger.error(f"Failed to initialize Cerebras client: {e}")
            raise

        logger.info("Mayor ready. Awaiting instructions...")
        logger.info(f"Available tools: {[t['name'] for t in MAYOR_TOOLS]}")

        # Main loop - in production, this would receive work from Slack or other sources
        # For now, it's a simple loop that can be extended
        while True:
            await asyncio.sleep(60)  # Check for work every minute
            logger.debug("Mayor heartbeat - awaiting work")
    finally:
        # Cleanup HTTP client on shutdown
        await close_http_client()
        logger.info("HTTP client closed")


if __name__ == "__main__":
    asyncio.run(main())
