"""Backwards-compat shim - redirects to embassy/

This module exists for backwards compatibility only.
All embassy code has been moved to the embassy/ building.

Please update your imports:
    OLD: from academy.embassies import OllamaAdapter
    NEW: from embassy import OllamaAdapter

    OLD: from academy.embassies.base import EmbassyAdapter
    NEW: from embassy.base import EmbassyAdapter
"""

# Re-export everything from embassy for backwards compatibility
from embassy import *  # noqa: F401, F403
from embassy.base import *  # noqa: F401, F403
