"""
OpenClaw Mayor - Main entry point.

Runs the Mayor loop: receive tasks via Slack, suggest directives, monitor progress.
Uses Cerebras for ultra-fast LLM inference.
"""

import asyncio
import hashlib
import hmac
import logging
import os
import signal
import sys
import time
from pathlib import Path
from typing import Optional

import httpx

from .cerebras_client import MayorCerebrasClient
from .message_processor import MessageProcessor
from .slack_bot import MayorSlackBot
from .tool_handlers import (
    TOOL_HANDLERS,
    set_get_trust_status_handler,
    set_suggest_directive_handler,
)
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

# Shutdown flag
_shutdown_requested = False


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


# Synchronous wrappers for tool handlers (they need sync interface)
_event_loop: Optional[asyncio.AbstractEventLoop] = None


def _sync_suggest_directive(**kwargs) -> dict:
    """Sync wrapper for suggest_directive."""
    if _event_loop is None:
        return {"status": "error", "reason": "Event loop not initialized"}
    future = asyncio.run_coroutine_threadsafe(suggest_directive(**kwargs), _event_loop)
    try:
        return future.result(timeout=30.0)
    except Exception as e:
        return {"status": "error", "reason": str(e)}


def _sync_get_trust_status() -> dict:
    """Sync wrapper for get_trust_status."""
    if _event_loop is None:
        return {"trust_level": 0, "trust_label": "Error", "error": "Event loop not initialized"}
    future = asyncio.run_coroutine_threadsafe(get_trust_status(), _event_loop)
    try:
        return future.result(timeout=10.0)
    except Exception as e:
        return {"trust_level": 0, "trust_label": "Error", "error": str(e)}


def handle_shutdown(signum, frame):
    """Handle shutdown signals gracefully."""
    global _shutdown_requested
    logger.info(f"Received signal {signum}, initiating shutdown...")
    _shutdown_requested = True


async def main():
    """Main Mayor loop."""
    global _event_loop
    _event_loop = asyncio.get_running_loop()

    # Set up signal handlers
    signal.signal(signal.SIGTERM, handle_shutdown)
    signal.signal(signal.SIGINT, handle_shutdown)

    logger.info("OpenClaw Mayor starting...")

    # Initialize shared HTTP client for connection pooling
    await init_http_client()
    logger.info("HTTP client initialized with connection pooling")

    # Set up tool handlers with sync wrappers
    set_suggest_directive_handler(_sync_suggest_directive)
    set_get_trust_status_handler(_sync_get_trust_status)

    slack_bot: Optional[MayorSlackBot] = None
    processor: Optional[MessageProcessor] = None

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

        # Initialize message processor
        processor = MessageProcessor(cerebras_client)
        for tool_name, handler in TOOL_HANDLERS.items():
            processor.register_tool_handler(tool_name, handler)
        logger.info(f"Message processor initialized with {len(TOOL_HANDLERS)} tool handlers")

        # Initialize Slack bot
        slack_bot_token = os.environ.get("SLACK_BOT_TOKEN")
        slack_app_token = os.environ.get("SLACK_APP_TOKEN")

        if slack_bot_token and slack_app_token:
            def on_message(user_id: str, channel_id: str, message: str) -> str:
                """Callback for Slack messages."""
                return processor.process(message, user_id, channel_id)

            slack_bot = MayorSlackBot(on_message_callback=on_message)

            # Health check Slack
            if slack_bot.health_check():
                logger.info("Slack health check passed")
                # Start Slack bot in background thread
                slack_bot.start(blocking=False)
                logger.info("Slack bot started (Socket Mode)")
            else:
                logger.warning("Slack health check failed - running without Slack")
                slack_bot = None
        else:
            logger.warning("Slack tokens not configured - running without Slack")
            logger.warning("Set SLACK_BOT_TOKEN and SLACK_APP_TOKEN to enable Slack integration")

        logger.info("Mayor ready. Awaiting instructions...")
        logger.info(f"Available tools: {[t['name'] for t in MAYOR_TOOLS]}")

        # Main loop - keep alive while Slack bot runs in background
        while not _shutdown_requested:
            await asyncio.sleep(60)  # Heartbeat every minute
            logger.debug("Mayor heartbeat - awaiting work")

    except Exception as e:
        logger.error(f"Fatal error: {e}")
        raise
    finally:
        # Cleanup
        if slack_bot:
            slack_bot.stop()
            logger.info("Slack bot stopped")

        await close_http_client()
        logger.info("HTTP client closed")
        logger.info("Mayor shutdown complete")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        sys.exit(0)
