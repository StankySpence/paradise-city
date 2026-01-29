#!/usr/bin/env python3
"""
Performance Testing for Control Tower Migration

Tests performance of key Control Tower components:
- Planning loop (3-5 iterations)
- Routing decisions
- Execution plan generation
- End-to-end directive flow

Compares against baseline metrics from design.md:
- Planning loop: < 30 seconds per plan
- Routing decision: < 1 second
- Execution plan generation: < 5 seconds
- Status update processing: < 1 second
"""

import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

# Add controltower to path
controltower_path = Path(__file__).parent / "controltower"
if str(controltower_path) not in sys.path:
    sys.path.insert(0, str(controltower_path))

from controltower.planner import create_plan, review_plan, MIN_ITERATIONS, MAX_ITERATIONS
from controltower.router import WorkRouter
from controltower.execution_plans import create_execution_plan, PhaseDefinition
from controltower.coordinator import Coordinator


# ─────────────────────────────────────────────────────────────────────────────
# BASELINE METRICS (from design.md)
# ─────────────────────────────────────────────────────────────────────────────

BASELINE_METRICS = {
    "planning_loop_seconds": 30.0,
    "routing_decision_seconds": 1.0,
    "execution_plan_generation_seconds": 5.0,
    "status_update_seconds": 1.0,
    "end_to_end_directive_seconds": 60.0,
}


# ─────────────────────────────────────────────────────────────────────────────
# PERFORMANCE TEST UTILITIES
# ─────────────────────────────────────────────────────────────────────────────

class PerformanceResult:
    """Result of a performance test."""
    
    def __init__(self, name: str, elapsed_seconds: float, baseline_seconds: float):
        self.name = name
        self.elapsed_seconds = elapsed_seconds
        self.baseline_seconds = baseline_seconds
        self.passed = elapsed_seconds <= baseline_seconds
        self.percentage = (elapsed_seconds / baseline_seconds) * 100 if baseline_seconds > 0 else 0
    
    def __str__(self) -> str:
        status = "✓ PASS" if self.passed else "✗ FAIL"
        return (
            f"{status} {self.name}: {self.elapsed_seconds:.3f}s "
            f"(baseline: {self.baseline_seconds:.1f}s, {self.percentage:.1f}%)"
        )
    
    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "elapsed_seconds": self.elapsed_seconds,
            "baseline_seconds": self.baseline_seconds,
            "passed": self.passed,
            "percentage": self.percentage,
        }


class PerformanceTestSuite:
    """Suite of performance tests."""
    
    def __init__(self):
        self.results: List[PerformanceResult] = []
    
    def add_result(self, result: PerformanceResult):
        """Add a test result."""
        self.results.append(result)
        print(f"  {result}")
    
    def summary(self) -> Dict:
        """Get summary of all results."""
        passed = sum(1 for r in self.results if r.passed)
        failed = sum(1 for r in self.results if not r.passed)
        total_time = sum(r.elapsed_seconds for r in self.results)
        
        return {
            "total_tests": len(self.results),
            "passed": passed,
            "failed": failed,
            "total_time_seconds": total_time,
            "all_passed": failed == 0,
            "results": [r.to_dict() for r in self.results],
        }
    
    def print_summary(self):
        """Print summary of results."""
        summary = self.summary()
        print("\n" + "=" * 80)
        print("PERFORMANCE TEST SUMMARY")
        print("=" * 80)
        print(f"Total Tests: {summary['total_tests']}")
        print(f"Passed: {summary['passed']}")
        print(f"Failed: {summary['failed']}")
        print(f"Total Time: {summary['total_time_seconds']:.3f}s")
        print(f"Overall: {'✓ ALL PASSED' if summary['all_passed'] else '✗ SOME FAILED'}")
        print("=" * 80)
        
        if not summary['all_passed']:
            print("\nFailed Tests:")
            for result in self.results:
                if not result.passed:
                    print(f"  - {result.name}: {result.elapsed_seconds:.3f}s "
                          f"(exceeded baseline by {result.elapsed_seconds - result.baseline_seconds:.3f}s)")


# ─────────────────────────────────────────────────────────────────────────────
# TEST 23.1: PLANNING LOOP PERFORMANCE
# ─────────────────────────────────────────────────────────────────────────────

def test_planning_loop_performance(suite: PerformanceTestSuite):
    """
    Test 23.1: Measure planning loop performance.
    
    Tests:
    - Minimum iterations (3)
    - Maximum iterations (5)
    - Complex plan with many phases
    """
    print("\n[23.1] Testing Planning Loop Performance...")
    
    # Test 1: Simple plan with minimum iterations
    start = time.time()
    plan = create_plan(
        directive="Implement simple feature",
        restaurant="test-app",
        cuisine="python"
    )
    plan.goal = "Add simple feature"
    plan.phases = [
        {"name": "Phase 1", "description": "Setup"},
        {"name": "Phase 2", "description": "Implement"},
        {"name": "Phase 3", "description": "Test"},
    ]
    plan.stations_needed = ["builder"]
    
    for i in range(MIN_ITERATIONS):
        plan.add_iteration([f"Iteration {i+1}"])
    
    elapsed = time.time() - start
    suite.add_result(PerformanceResult(
        "Planning Loop (min iterations)",
        elapsed,
        BASELINE_METRICS["planning_loop_seconds"]
    ))
    
    # Test 2: Complex plan with maximum iterations
    start = time.time()
    plan = create_plan(
        directive="Implement complex OAuth system",
        restaurant="test-app",
        cuisine="python"
    )
    plan.goal = "Build comprehensive OAuth authentication"
    plan.phases = [
        {"name": f"Phase {i}", "description": f"Complex phase {i}"}
        for i in range(10)
    ]
    plan.stations_needed = ["builder", "researcher", "prep_worker"]
    plan.constraints = ["Security", "Performance", "Scalability"]
    
    coordinator = Coordinator()
    for i in range(MAX_ITERATIONS):
        plan.add_iteration([f"Iteration {i+1}: Refining plan"])
        coordinator.review_plan(plan)
    
    elapsed = time.time() - start
    suite.add_result(PerformanceResult(
        "Planning Loop (max iterations)",
        elapsed,
        BASELINE_METRICS["planning_loop_seconds"]
    ))


# ─────────────────────────────────────────────────────────────────────────────
# TEST 23.2: ROUTING DECISION TIME
# ─────────────────────────────────────────────────────────────────────────────

def test_routing_decision_time(suite: PerformanceTestSuite):
    """
    Test 23.2: Measure routing decision time.
    
    Tests:
    - Single routing decision
    - Batch routing (100 decisions)
    - Complex routing with dependencies
    """
    print("\n[23.2] Testing Routing Decision Time...")
    
    router = WorkRouter()
    
    # Test 1: Single routing decision
    start = time.time()
    router.route_work("implement user authentication")
    elapsed = time.time() - start
    suite.add_result(PerformanceResult(
        "Single Routing Decision",
        elapsed,
        BASELINE_METRICS["routing_decision_seconds"]
    ))
    
    # Test 2: Batch routing (100 decisions)
    start = time.time()
    for i in range(100):
        router.route_work(f"implement feature {i}")
    elapsed = time.time() - start
    suite.add_result(PerformanceResult(
        "Batch Routing (100 decisions)",
        elapsed,
        BASELINE_METRICS["routing_decision_seconds"] * 100
    ))
    
    # Test 3: Complex routing with context
    start = time.time()
    router.route_work(
        "implement comprehensive OAuth system with role-based access control",
        context={
            "priority": "P1",
            "dependencies": ["research", "integration", "testing"],
        }
    )
    elapsed = time.time() - start
    suite.add_result(PerformanceResult(
        "Complex Routing Decision",
        elapsed,
        BASELINE_METRICS["routing_decision_seconds"]
    ))


# ─────────────────────────────────────────────────────────────────────────────
# TEST 23.3: EXECUTION PLAN GENERATION TIME
# ─────────────────────────────────────────────────────────────────────────────

def test_execution_plan_generation_time(suite: PerformanceTestSuite):
    """
    Test 23.3: Measure execution plan generation time.
    
    Tests:
    - Simple plan (3 phases)
    - Complex plan (10 phases)
    - Plan validation
    """
    print("\n[23.3] Testing Execution Plan Generation Time...")
    
    # Test 1: Simple execution plan
    start = time.time()
    simple_plan = create_execution_plan(
        plan_id="PLAN-001",
        directive_id="DIR-001",
        goal="Implement simple feature",
        phases=[
            {
                "name": "Setup",
                "description": "Setup environment",
                "station": "builder",
                "estimated_time_minutes": 5,
                "estimated_cost_dollars": 0.25,
                "success_criteria": ["Environment ready"],
                "dependencies": [],
            },
            {
                "name": "Implement",
                "description": "Write code",
                "station": "builder",
                "estimated_time_minutes": 10,
                "estimated_cost_dollars": 0.50,
                "success_criteria": ["Code written"],
                "dependencies": ["Setup"],
            },
            {
                "name": "Test",
                "description": "Run tests",
                "station": "verifier",
                "estimated_time_minutes": 5,
                "estimated_cost_dollars": 0.25,
                "success_criteria": ["Tests pass"],
                "dependencies": ["Implement"],
            },
        ],
        thresholds={
            "max_time_minutes": 30,
            "max_cost_dollars": 2.0,
            "max_turns": 50,
        },
        escalation_rules={
            "time_exceeded_action": "notify",
            "cost_exceeded_action": "abort",
        },
        success_criteria=["Feature implemented", "Tests pass"],
    )
    simple_plan.validate()
    elapsed = time.time() - start
    suite.add_result(PerformanceResult(
        "Simple Execution Plan Generation",
        elapsed,
        BASELINE_METRICS["execution_plan_generation_seconds"]
    ))
    
    # Test 2: Complex execution plan
    start = time.time()
    complex_phases = []
    for i in range(10):
        complex_phases.append({
            "name": f"Phase {i+1}",
            "description": f"Complex phase {i+1} with dependencies",
            "station": ["builder", "researcher", "prep_worker"][i % 3],
            "estimated_time_minutes": 10 + i,
            "estimated_cost_dollars": 0.5 + (i * 0.1),
            "success_criteria": [f"Phase {i+1} complete"],
            "dependencies": [f"Phase {i}"] if i > 0 else [],
        })
    
    complex_plan = create_execution_plan(
        plan_id="PLAN-002",
        directive_id="DIR-002",
        goal="Implement complex OAuth system",
        phases=complex_phases,
        thresholds={
            "max_time_minutes": 120,
            "max_cost_dollars": 10.0,
            "max_turns": 200,
        },
        escalation_rules={
            "time_exceeded_action": "notify",
            "cost_exceeded_action": "abort",
            "turns_exceeded_action": "route_repair",
        },
        success_criteria=["OAuth implemented", "All tests pass", "Security audit complete"],
    )
    complex_plan.validate()
    elapsed = time.time() - start
    suite.add_result(PerformanceResult(
        "Complex Execution Plan Generation",
        elapsed,
        BASELINE_METRICS["execution_plan_generation_seconds"]
    ))


# ─────────────────────────────────────────────────────────────────────────────
# TEST 23.4: END-TO-END DIRECTIVE FLOW
# ─────────────────────────────────────────────────────────────────────────────

def test_end_to_end_directive_flow(suite: PerformanceTestSuite):
    """
    Test 23.4: Measure end-to-end directive flow.
    
    Tests complete flow:
    1. Create plan
    2. Route work
    3. Generate execution plan
    4. Convert to kitchen format
    """
    print("\n[23.4] Testing End-to-End Directive Flow...")
    
    start = time.time()
    
    # Step 1: Create plan
    plan = create_plan(
        directive="Implement user authentication",
        restaurant="test-app",
        cuisine="python"
    )
    plan.goal = "Add OAuth authentication"
    plan.phases = [
        {"name": "Setup", "description": "Setup OAuth"},
        {"name": "Implement", "description": "Implement auth"},
        {"name": "Test", "description": "Test auth"},
    ]
    plan.stations_needed = ["builder", "researcher"]
    
    # Step 2: Planning iterations
    coordinator = Coordinator()
    for i in range(MIN_ITERATIONS):
        plan.add_iteration([f"Iteration {i+1}"])
        coordinator.review_plan(plan)
    
    # Step 3: Route work
    router = WorkRouter()
    routing = router.route_work(plan.directive)
    
    # Step 4: Generate execution plan
    execution_plan = create_execution_plan(
        plan_id=plan.id,
        directive_id="DIR-TEST",
        goal=plan.goal,
        phases=[
            {
                "name": phase["name"],
                "description": phase["description"],
                "station": routing.primary_station or "builder",
                "estimated_time_minutes": 10,
                "estimated_cost_dollars": 0.5,
                "success_criteria": [f"{phase['name']} complete"],
                "dependencies": [],
            }
            for phase in plan.phases
        ],
        thresholds={
            "max_time_minutes": 60,
            "max_cost_dollars": 5.0,
            "max_turns": 100,
        },
        escalation_rules={
            "time_exceeded_action": "notify",
            "cost_exceeded_action": "abort",
        },
        success_criteria=["Authentication implemented"],
    )
    
    # Step 5: Convert to kitchen format
    kitchen_format = plan.to_kitchen_format()
    
    elapsed = time.time() - start
    suite.add_result(PerformanceResult(
        "End-to-End Directive Flow",
        elapsed,
        BASELINE_METRICS["end_to_end_directive_seconds"]
    ))


# ─────────────────────────────────────────────────────────────────────────────
# TEST 23.5: COMPARE WITH BASELINE METRICS
# ─────────────────────────────────────────────────────────────────────────────

def compare_with_baseline(suite: PerformanceTestSuite):
    """
    Test 23.5: Compare with baseline metrics.
    
    Analyzes all results and compares with baseline.
    """
    print("\n[23.5] Comparing with Baseline Metrics...")
    
    summary = suite.summary()
    
    print(f"\nBaseline Comparison:")
    print(f"  Total Tests: {summary['total_tests']}")
    print(f"  Passed: {summary['passed']} ({summary['passed']/summary['total_tests']*100:.1f}%)")
    print(f"  Failed: {summary['failed']} ({summary['failed']/summary['total_tests']*100:.1f}%)")
    
    # Calculate average performance vs baseline
    avg_percentage = sum(r.percentage for r in suite.results) / len(suite.results)
    print(f"\nAverage Performance: {avg_percentage:.1f}% of baseline")
    
    if avg_percentage <= 100:
        print("✓ Performance meets or exceeds baseline expectations")
    else:
        print("✗ Performance below baseline expectations")


# ─────────────────────────────────────────────────────────────────────────────
# TEST 23.6: IDENTIFY PERFORMANCE REGRESSIONS
# ─────────────────────────────────────────────────────────────────────────────

def identify_regressions(suite: PerformanceTestSuite):
    """
    Test 23.6: Identify any performance regressions.
    
    Identifies tests that failed or are close to failing.
    """
    print("\n[23.6] Identifying Performance Regressions...")
    
    regressions = []
    warnings = []
    
    for result in suite.results:
        if not result.passed:
            regressions.append(result)
        elif result.percentage > 80:  # Within 80% of baseline
            warnings.append(result)
    
    if regressions:
        print(f"\n⚠ Found {len(regressions)} performance regressions:")
        for result in regressions:
            print(f"  - {result.name}: {result.elapsed_seconds:.3f}s "
                  f"(exceeded baseline by {result.elapsed_seconds - result.baseline_seconds:.3f}s)")
    else:
        print("\n✓ No performance regressions detected")
    
    if warnings:
        print(f"\n⚠ Found {len(warnings)} tests approaching baseline limit:")
        for result in warnings:
            print(f"  - {result.name}: {result.percentage:.1f}% of baseline")
    else:
        print("✓ All tests well within baseline limits")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN TEST RUNNER
# ─────────────────────────────────────────────────────────────────────────────

def main():
    """Run all performance tests."""
    print("=" * 80)
    print("CONTROL TOWER PERFORMANCE TESTING")
    print("=" * 80)
    print("\nBaseline Metrics (from design.md):")
    for key, value in BASELINE_METRICS.items():
        print(f"  {key}: {value}s")
    
    suite = PerformanceTestSuite()
    
    try:
        # Run all tests
        test_planning_loop_performance(suite)
        test_routing_decision_time(suite)
        test_execution_plan_generation_time(suite)
        test_end_to_end_directive_flow(suite)
        
        # Analysis
        compare_with_baseline(suite)
        identify_regressions(suite)
        
        # Summary
        suite.print_summary()
        
        # Save results to file
        results_file = Path("performance_test_results.json")
        with open(results_file, "w") as f:
            json.dump(suite.summary(), f, indent=2)
        print(f"\n✓ Results saved to {results_file}")
        
        # Exit with appropriate code
        sys.exit(0 if suite.summary()["all_passed"] else 1)
        
    except Exception as e:
        print(f"\n✗ Error during performance testing: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
