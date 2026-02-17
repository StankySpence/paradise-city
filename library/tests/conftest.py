"""
Pytest configuration for Library tests.
"""

import sys
from pathlib import Path

# Add project root to path
_root = Path(__file__).resolve().parent.parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

# pytest-asyncio configuration
import pytest_asyncio

pytest_plugins = ["pytest_asyncio"]
