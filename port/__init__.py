"""
Port - LLM API Gateway

Provides unified interface for calling LLM models.
Ollama-first design with cloud fallbacks (Claude, Gemini).

Usage:
    from port import complete, chat, embed

    # Simple completion (uses Ollama by default)
    response = await complete("What is Python?")

    # Chat with messages
    response = await chat([
        {"role": "user", "content": "Hello!"}
    ])

    # Embeddings
    vector = await embed("text to embed")

    # With cloud fallback enabled
    from port import PortClient
    client = PortClient(cloud_enabled=True)
    response = await client.complete("Complex task", tier="powerful")

Cloud Providers:
    - Anthropic: Set ANTHROPIC_API_KEY env var
    - Gemini: Set GOOGLE_API_KEY or GEMINI_API_KEY env var

Install cloud dependencies:
    uv add "paradise-city[cloud-all]"
"""

from port.client import (
    PortClient,
    PortResponse,
    chat,
    complete,
    embed,
    get_client,
)

__all__ = [
    "complete",
    "chat",
    "embed",
    "get_client",
    "PortClient",
    "PortResponse",
]
