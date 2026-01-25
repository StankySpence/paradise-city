"""
Functional Tests for Paradise City Buildings.

Each building has a test module that verifies its core functionality.
Results are stored in ~/.autonomous/paradise-city/testtrack/results/
"""

from pathlib import Path

RESULTS_DIR = Path.home() / ".autonomous" / "paradise-city" / "testtrack" / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
