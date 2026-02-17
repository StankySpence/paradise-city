#!/usr/bin/env python3
"""
Run All Paradise City Examples
================================

Convenience script to run all building integration examples.

Usage:
    python examples/run_all.py
    ./examples/run_all.py

Examples:
---------
1. ticket_to_code.py - Feature request → Working code
2. bug_report_workflow.py - Bug alert → Resolution
3. project_onboarding.py - Project idea → Scaffolded codebase
"""

import subprocess
import sys
from pathlib import Path

EXAMPLES = [
    ("Ticket to Code", "ticket_to_code.py"),
    ("Bug Report Workflow", "bug_report_workflow.py"),
    ("Project Onboarding", "project_onboarding.py"),
]


def run_example(name: str, filename: str) -> bool:
    """Run a single example and return success status."""
    print("\n" + "=" * 70)
    print(f"RUNNING: {name}")
    print(f"File: {filename}")
    print("=" * 70 + "\n")
    
    example_path = Path(__file__).parent / filename
    
    try:
        result = subprocess.run(
            [sys.executable, str(example_path)],
            capture_output=False,
            text=True,
            check=True
        )
        return True
    except subprocess.CalledProcessError as e:
        print(f"\n❌ Example failed with exit code {e.returncode}")
        return False
    except Exception as e:
        print(f"\n❌ Error running example: {e}")
        return False


def main():
    """Run all examples."""
    print("=" * 70)
    print("PARADISE CITY BUILDING INTEGRATION EXAMPLES")
    print("=" * 70)
    print("\nThis script demonstrates how Paradise City buildings work together")
    print("to accomplish real-world software development tasks.\n")
    
    results = []
    
    for name, filename in EXAMPLES:
        success = run_example(name, filename)
        results.append((name, success))
        
        if not success:
            print(f"\n⚠️  {name} had issues but continuing...")
    
    # Print summary
    print("\n" + "=" * 70)
    print("EXECUTION SUMMARY")
    print("=" * 70)
    
    for name, success in results:
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"  {status}: {name}")
    
    passed = sum(1 for _, s in results if s)
    total = len(results)
    
    print("\n" + "=" * 70)
    print(f"Results: {passed}/{total} examples completed successfully")
    print("=" * 70)
    
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
