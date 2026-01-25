"""
Paradise Test Track - Automated Testing Building

The Test Track executes validation commands and generates test reports.
Can be used standalone or as part of Paradise City.

Usage:
    from paradise_testtrack import TestRunner, TestResult

    runner = TestRunner()
    runner.queue("pytest tests/")
    results = runner.run()

    # Feedback for learning loop
    from testtrack import FeedbackRecorder, TestFeedback
    recorder = FeedbackRecorder()
    recorder.record(TestFeedback("my_test", "academy", True, "ollama", 100.0))
"""

from .testtrack import TestRunner, TestCase, TestCase as TestResult, TestStatus
from .feedback import FeedbackRecorder, TestFeedback

__version__ = "0.2.0"
__all__ = [
    "TestRunner",
    "TestCase",
    "TestResult",  # Alias for TestCase (backwards compatibility)
    "TestStatus",
    "FeedbackRecorder",
    "TestFeedback",
]
