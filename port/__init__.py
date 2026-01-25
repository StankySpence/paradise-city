"""
Port - LLM API Gateway

Provides unified interface for calling LLM models.
Ollama-first design with cloud fallbacks.

Usage:
    from port import complete, chat, embed

    # Simple completion
    response = await complete("What is Python?")

    # Chat with messages
    response = await chat([
        {"role": "user", "content": "Hello!"}
    ])

    # Embeddings
    vector = await embed("text to embed")
"""

from port.client import (
    complete,
    chat,
    embed,
    PortClient,
    PortResponse,
)

__all__ = [
    "complete",
    "chat",
    "embed",
    "PortClient",
    "PortResponse",
]
