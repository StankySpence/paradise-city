"""
Port District - Multi-model routing infrastructure.

Provides intelligent routing to AI models based on:
- Task complexity
- Data sensitivity
- Cost optimization
- Provider availability

Embassies:
- Ollama: Local AI models (free, private)
- Gemini: Google AI via Antigrav (fast, cost-effective)
- Claude: Anthropic AI (best reasoning, expensive)

Cost Tracking:
Use Governor from Control Tower for centralized budget management:
    from controltower import Governor, get_governor
"""

from .router import ModelRouter, ModelProvider, SensitivityLevel

__all__ = [
    "ModelRouter",
    "ModelProvider",
    "SensitivityLevel",
]
