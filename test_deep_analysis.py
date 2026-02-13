#!/usr/bin/env python3
"""Test deep analysis functionality."""

from streetsweeper.checks.deep import (
    check_circular_imports,
    check_dead_code,
    check_credential_leaks,
    check_deprecated_apis,
    run_deep_analysis,
)
from streetsweeper.sweeper import CheckStatus


def test_circular_imports():
    """Test circular import detection."""
    result = check_circular_imports()
    assert result.name == "circular_imports"
    assert result.status in (CheckStatus.PASSED, CheckStatus.WARNING)
    assert "files" in result.details or "checked_files" in result.details
    print(f"✓ Circular imports: {result.message}")


def test_dead_code():
    """Test dead code detection."""
    result = check_dead_code()
    assert result.name == "dead_code"
    assert result.status in (CheckStatus.PASSED, CheckStatus.WARNING)
    assert "checked_files" in result.details
    print(f"✓ Dead code: {result.message}")


def test_credential_leaks():
    """Test credential leak scanning."""
    result = check_credential_leaks()
    assert result.name == "credential_leaks"
    # Should be PASSED or FAILED (no warnings for security)
    assert result.status in (CheckStatus.PASSED, CheckStatus.FAILED)
    assert "checked_files" in result.details
    print(f"✓ Credential leaks: {result.message}")


def test_deprecated_apis():
    """Test deprecated API detection."""
    result = check_deprecated_apis()
    assert result.name == "deprecated_apis"
    assert result.status in (CheckStatus.PASSED, CheckStatus.WARNING)
    assert "checked_files" in result.details
    print(f"✓ Deprecated APIs: {result.message}")


def test_run_deep_analysis():
    """Test orchestration of all deep checks."""
    results = run_deep_analysis()
    assert "aggregated" in results
    assert "individual" in results
    assert len(results["individual"]) == 4

    aggregated = results["aggregated"]
    assert aggregated.name == "deep_analysis"
    assert aggregated.status in (CheckStatus.PASSED, CheckStatus.WARNING, CheckStatus.FAILED)

    # Check all individual results are present
    assert "circular_imports" in results["individual"]
    assert "dead_code" in results["individual"]
    assert "credential_leaks" in results["individual"]
    assert "deprecated_apis" in results["individual"]

    print(f"✓ Deep analysis orchestration: {aggregated.message}")


if __name__ == "__main__":
    print("Testing deep analysis checks...\n")
    test_circular_imports()
    test_dead_code()
    test_credential_leaks()
    test_deprecated_apis()
    test_run_deep_analysis()
    print("\n✅ All tests passed!")
