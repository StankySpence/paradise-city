"""Backwards-compat shim - redirects to embassy/base.py

This module exists for backwards compatibility only.
All embassy code has been moved to the embassy/ building.

Please update your imports:
    OLD: from academy.embassies.base import EmbassyAdapter
    NEW: from embassy.base import EmbassyAdapter
"""

# Re-export everything from embassy.base for backwards compatibility
from embassy.base import *  # noqa: F401, F403
