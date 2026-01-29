"""Backwards-compat shim - redirects to customs.models

This module exists for backwards compatibility only.
All model resolution code has been moved to the customs/ building.

Please update your imports:
    OLD: from academy.models import get_model, ModelSpec
    NEW: from customs.models import get_model, ModelSpec
"""

# Re-export everything from customs.models for backwards compatibility
from customs.models import *  # noqa: F401, F403
from customs.models import (
    ModelSpec,
    ModelResolver,
    get_model,
    get_resolver,
    reset_resolver,
    list_tiers,
)

__all__ = [
    "ModelSpec",
    "ModelResolver",
    "get_model",
    "get_resolver",
    "reset_resolver",
    "list_tiers",
]
