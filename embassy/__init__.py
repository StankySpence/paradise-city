"""
Embassy - External Provider Adapters

The Embassy building manages connections to external AI providers and
services. It provides a unified interface for communicating with different
LLM providers while handling provider-specific details.

Responsibilities:
- Provider adapter management (Ollama, Claude, Gemini, Kiro, Antigrav)
- Connection pooling and health monitoring
- Request/response translation between internal and external formats
- Provider fallback and retry logic
- Credential management via Locksmith integration

Embassy abstracts away provider differences, presenting a consistent
interface to the rest of Paradise City.

Provider Adapters:
- OllamaAdapter: Local AI models (free, privacy-safe)
- ClaudeAdapter: Anthropic Claude (best reasoning)
- GeminiAdapter: Google Gemini (fast, cost-effective)
- KiroAdapter: Kiro agent platform (experimental)
- AntigravAdapter: Air-gapped local deployment (experimental)

Usage:
    from embassy import EmbassyAdapter, ExecutionRequest, ExecutionResponse
    from embassy import get_ollama_adapter, get_claude_adapter

    # Get an adapter
    ollama = get_ollama_adapter()
    result = ollama.query("What is 2+2?")

    # Or import directly
    from embassy.ollama import OllamaAdapter
    adapter = OllamaAdapter()
"""

from .base import (
    Capability,
    CapabilityNotSupportedError,
    CostEstimate,
    EmbassyAdapter,
    ExecutionRequest,
    ExecutionResponse,
    HealthStatus,
    ModelInfo,
    ProviderCapabilities,
    ProviderType,
    StreamChunk,
)

# Lazy imports to avoid loading all adapters at startup
_ollama_adapter = None
_claude_adapter = None
_gemini_adapter = None
_kiro_adapter = None
_antigrav_adapter = None
_mlx_adapter = None
_grok_adapter = None


def get_ollama_adapter(host: str = "http://localhost:11434"):
    """Get or create the Ollama adapter singleton."""
    global _ollama_adapter
    if _ollama_adapter is None:
        from .ollama import OllamaAdapter

        _ollama_adapter = OllamaAdapter(host=host)
    return _ollama_adapter


def get_claude_adapter(api_key: str = None, use_port: bool = True):
    """Get or create the Claude adapter singleton."""
    global _claude_adapter
    if _claude_adapter is None:
        from .claude import ClaudeAdapter

        _claude_adapter = ClaudeAdapter(api_key=api_key, use_port=use_port)
    return _claude_adapter


def get_gemini_adapter(api_key: str = None, use_port: bool = True):
    """Get or create the Gemini adapter singleton."""
    global _gemini_adapter
    if _gemini_adapter is None:
        from .gemini import GeminiAdapter

        _gemini_adapter = GeminiAdapter(api_key=api_key, use_port=use_port)
    return _gemini_adapter


def get_kiro_adapter(host: str = None):
    """
    Get or create the Kiro adapter singleton.

    Note: Kiro is experimental. Set KIRO_ENABLED=1 to use.
    """
    global _kiro_adapter
    if _kiro_adapter is None:
        from .kiro import KiroAdapter

        _kiro_adapter = KiroAdapter(host=host)
    return _kiro_adapter


def get_antigrav_adapter(host: str = None):
    """
    Get or create the Antigrav adapter singleton.

    Note: Antigrav is experimental. Set ANTIGRAV_ENABLED=1 to use.
    """
    global _antigrav_adapter
    if _antigrav_adapter is None:
        from .antigrav import AntigravAdapter

        _antigrav_adapter = AntigravAdapter(host=host)
    return _antigrav_adapter


def get_mlx_adapter(model_tier: str = "balanced"):
    """
    Get or create the MLX adapter singleton.

    MLX provides native Apple Silicon inference using Metal.
    Only available on macOS with Apple Silicon.
    """
    global _mlx_adapter
    if _mlx_adapter is None:
        from .mlx import MLXAdapter

        _mlx_adapter = MLXAdapter(model_tier=model_tier)
    return _mlx_adapter


def get_grok_adapter(api_key: str = None):
    """
    Get or create the Grok adapter singleton.

    Grok provides xAI's models with 2M context window,
    ideal for financial analysis and large documents.
    """
    global _grok_adapter
    if _grok_adapter is None:
        from .grok import GrokAdapter

        _grok_adapter = GrokAdapter(api_key=api_key)
    return _grok_adapter


# Eager imports for direct access (optional - users can import from submodules)
from .antigrav import AntigravAdapter
from .claude import ClaudeAdapter
from .gemini import GeminiAdapter
from .grok import GrokAdapter
from .kiro import KiroAdapter
from .mlx import MLX_AVAILABLE, MLXAdapter
from .ollama import OllamaAdapter

__all__ = [
    # Base classes and data models
    "CapabilityNotSupportedError",
    "EmbassyAdapter",
    "ExecutionRequest",
    "ExecutionResponse",
    "StreamChunk",
    "HealthStatus",
    "ModelInfo",
    "CostEstimate",
    "ProviderCapabilities",
    "ProviderType",
    "Capability",
    # Provider adapters
    "OllamaAdapter",
    "ClaudeAdapter",
    "GeminiAdapter",
    "KiroAdapter",
    "AntigravAdapter",
    "MLXAdapter",
    "MLX_AVAILABLE",
    "GrokAdapter",
    # Lazy getters
    "get_ollama_adapter",
    "get_claude_adapter",
    "get_gemini_adapter",
    "get_kiro_adapter",
    "get_antigrav_adapter",
    "get_mlx_adapter",
    "get_grok_adapter",
]
