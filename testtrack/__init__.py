"""
Paradise Test Track - Automated Testing Building

The Test Track executes validation commands and generates test reports.
Can be used standalone or as part of Paradise City.

Usage:
    from paradise_testtrack import TestRunner, TestResult

    runner = TestRunner()
    runner.queue("pytest tests/")
    results = runner.run()
"""

from .testtrack import TestRunner, TestCase, TestCase as TestResult, TestStatus

__version__ = "0.1.0"
__all__ = [
    "TestRunner",
    "TestCase",
    "TestResult",  # Alias for TestCase (backwards compatibility)
    "TestStatus",
]
