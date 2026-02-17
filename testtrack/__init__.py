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
    recorder.record(TestFeedback("my_test", "factory", True, "ollama", 100.0))

    # Shadow workers for parallel verification
    from testtrack import ShadowManager, get_shadow_manager
    manager = get_shadow_manager()
    shadow_id = manager.assign_shadow("TKT-001", "original output")
"""

from .core import TestCase, TestRunner, TestStatus
from .core import TestCase as TestResult
from .feedback import FeedbackRecorder, TestFeedback
from .shadow import ShadowManager, ShadowStatus, ShadowTask, get_shadow_manager

__version__ = "0.2.0"
__all__ = [
    "TestRunner",
    "TestCase",
    "TestResult",  # Alias for TestCase (backwards compatibility)
    "TestStatus",
    "FeedbackRecorder",
    "TestFeedback",
    "ShadowManager",
    "ShadowTask",
    "ShadowStatus",
    "get_shadow_manager",
]
