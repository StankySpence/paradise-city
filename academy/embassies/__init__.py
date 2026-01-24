"""Port Embassies - Provider-specific adapters.

This module provides adapters for all AI providers in the Port district.
Each adapter implements a consistent interface for:
- execute(): Run prompts through the provider
- health_check() / health(): Check provider availability
- get_models(): List available models
- estimate_cost(): Estimate task cost
- query(): Simple query interface (compatible across adapters)

Providers:
- OllamaAdapter: Local AI models (free, privacy-safe)
- GeminiAdapter: Google Gemini (fast, cost-effective)
- ClaudeAdapter: Anthropic Claude (best reasoning)
- AntigravAdapter: Air-gapped local deployment
- KiroAdapter: Kiro agent platform
"""

from .base import (
    EmbassyAdapter,
    ExecutionRequest,
    ExecutionResponse,
    StreamChunk,
    HealthStatus,
    ModelInfo,
    CostEstimate,
    ProviderCapabilities,
    ProviderType,
    Capability,
)
from .ollama import OllamaAdapter
from .antigrav import AntigravAdapter
from .kiro import KiroAdapter
from .gemini import GeminiAdapter
from .claude import ClaudeAdapter

__all__ = [
    # Base classes and data models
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
    "GeminiAdapter",
    "ClaudeAdapter",
    "AntigravAdapter",
    "KiroAdapter",
]
