#!/usr/bin/env python3
"""
Building Functional Tests - Verify each building's core functionality.

Usage:
    python -m testtrack.functional_tests.test_buildings [building_name]
    python -m testtrack.functional_tests.test_buildings --all

Results are stored in TestTrack for learning what works/doesn't.
"""

import json
import sys
import traceback
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

RESULTS_DIR = Path.home() / ".autonomous" / "paradise-city" / "testtrack" / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class FunctionalTestResult:
    """Result of a single functional test."""

    test_name: str
    building: str
    passed: bool
    message: str
    error: Optional[str] = None
    duration_ms: float = 0.0


@dataclass
class BuildingTestReport:
    """Complete test report for a building."""

    building: str
    timestamp: str
    tests: list[FunctionalTestResult] = field(default_factory=list)
    passed: int = 0
    failed: int = 0

    def add(self, result: FunctionalTestResult):
        self.tests.append(result)
        if result.passed:
            self.passed += 1
        else:
            self.failed += 1

    @property
    def status(self) -> str:
        if self.failed == 0:
            return "PASSED"
        elif self.passed == 0:
            return "BROKEN"
        else:
            return "PARTIAL"

    def save(self):
        """Save report to TestTrack results."""
        path = RESULTS_DIR / f"functional_{self.building}_{self.timestamp.replace(':', '-')}.json"
        path.write_text(json.dumps(asdict(self), indent=2, default=str))
        return path


def run_test(name: str, building: str, test_fn: Callable) -> FunctionalTestResult:
    """Run a single test and capture result."""
    import time

    start = time.monotonic()
    try:
        result = test_fn()
        duration = (time.monotonic() - start) * 1000
        if isinstance(result, tuple):
            passed, message = result
        else:
            passed, message = bool(result), str(result)
        return FunctionalTestResult(
            test_name=name,
            building=building,
            passed=passed,
            message=message,
            duration_ms=duration,
        )
    except Exception as e:
        duration = (time.monotonic() - start) * 1000
        return FunctionalTestResult(
            test_name=name,
            building=building,
            passed=False,
            message=f"Exception: {type(e).__name__}",
            error=traceback.format_exc(),
            duration_ms=duration,
        )


# =============================================================================
# CONTROL TOWER TESTS
# =============================================================================


def test_controltower() -> BuildingTestReport:
    """Test Control Tower functionality."""
    report = BuildingTestReport(
        building="controltower",
        timestamp=datetime.now().isoformat(),
    )

    # 1. DirectiveIssuer (returns directive_id string, not Directive object)
    def test_directive_issuer():
        from controltower.directives import DirectiveIssuer, DirectiveType

        di = DirectiveIssuer()
        directive_id = di.issue(
            directive_type=DirectiveType.IMPLEMENT,
            target="factory",
            description="Functional test directive",
            priority="P3",
        )
        # Returns string ID, not Directive object
        if isinstance(directive_id, str) and directive_id:
            return True, f"Created directive {directive_id}"
        else:
            return False, f"Returns {type(directive_id).__name__}, expected str"

    report.add(run_test("DirectiveIssuer.issue()", "controltower", test_directive_issuer))

    # 2. Planner
    def test_planner():
        from controltower.planner import create_plan

        plan = create_plan("Test task", "test-app", "python")
        if plan and hasattr(plan, "id"):
            return True, f"Created plan {plan.id} with {len(plan.phases)} phases"
        return False, "Plan creation failed"

    report.add(run_test("planner.create_plan()", "controltower", test_planner))

    # 3. Feedback
    def test_feedback():
        from controltower.feedback import Feedback

        fb = Feedback()
        fb.record_outcome(
            task_id="func-test-001",
            building="controltower",
            task_type="functional_test",
            model="test",
            provider="test",
            tier="fast",
            success=True,
            cost=0.0,
            duration_seconds=0.1,
        )
        rates = fb.get_success_rates()
        return True, f"Recorded outcome, rates: {len(rates)} entries"

    report.add(run_test("Feedback.record_outcome()", "controltower", test_feedback))

    # 4. Trust (uses outcome="success"|"failure", not success=True/False)
    def test_trust():
        from controltower.trust import TrustManager

        tm = TrustManager()
        level = tm.get_level("func-test-agent")
        # record_outcome uses outcome: str, not success: bool
        tm.record_outcome("func-test-agent", outcome="success")
        return True, f"Level L{level}, recorded outcome"

    report.add(run_test("TrustManager.get_level()", "controltower", test_trust))

    # 5. Registry
    def test_registry():
        import uuid

        from controltower.registry import get_registry

        reg = get_registry()
        work_id = str(uuid.uuid4())[:12]
        work = reg.register_work(
            building="controltower",
            work_id=work_id,
            topics=["functional-test"],
            description="test",
        )
        reg.complete_work(work_id)
        return True, f"Registered and completed {work_id}"

    report.add(run_test("Registry.register_work()", "controltower", test_registry))

    # 6. Governor
    def test_governor():
        from controltower.governor import Governor

        gov = Governor()
        status = gov.status()
        remaining = status.get("remaining", 0)
        return True, f"Budget: ${remaining:.2f} remaining"

    report.add(run_test("Governor.status()", "controltower", test_governor))

    # 7. Radar
    def test_radar():
        from controltower.radar import Radar

        radar = Radar()
        result = radar.scan()
        return (
            True,
            f"Pending: {result.pending_directives} directives, {result.pending_tickets} tickets",
        )

    report.add(run_test("Radar.scan()", "controltower", test_radar))

    # 8. TimeKeeper
    def test_timekeeper():
        from controltower.timekeeper import TimeKeeper

        tk = TimeKeeper()
        anchor = tk.get_anchor()
        return True, f"Time: {anchor.timestamp.strftime('%H:%M')} {anchor.timezone_name}"

    report.add(run_test("TimeKeeper.get_anchor()", "controltower", test_timekeeper))

    return report


# =============================================================================
# IMMIGRATION TESTS (Port Annex - replaces Academy)
# =============================================================================


def test_immigration() -> BuildingTestReport:
    """Test Immigration functionality (V3 - replaces Academy)."""
    report = BuildingTestReport(
        building="immigration",
        timestamp=datetime.now().isoformat(),
    )

    # 1. SwarmEngine
    def test_swarm():
        from immigration.swarm_engine import SwarmEngine

        se = SwarmEngine()
        profiles = se.list_profiles()
        return True, f"Profiles: {profiles}"

    report.add(run_test("SwarmEngine.list_profiles()", "immigration", test_swarm))

    # 2. Assembly
    def test_assembly():
        import immigration.assembly as asm

        exports = [x for x in dir(asm) if not x.startswith("_")]
        if "assemble_agent" in exports:
            return True, "assemble_agent available"
        return False, f"No assemble_agent. Exports: {exports[:10]}"

    report.add(run_test("assembly module", "immigration", test_assembly))

    return report


# =============================================================================
# CUSTOMS TESTS (Port Annex)
# =============================================================================


def test_customs() -> BuildingTestReport:
    """Test Customs functionality (V3 - tier routing)."""
    report = BuildingTestReport(
        building="customs",
        timestamp=datetime.now().isoformat(),
    )

    # 1. Router
    def test_router():
        from customs.router import ModelRouter

        router = ModelRouter()
        methods = [m for m in dir(router) if not m.startswith("_") and callable(getattr(router, m))]
        if hasattr(router, "route"):
            result = router.route("test task")
            return True, f"Routed task, methods: {methods[:5]}"
        return False, f"No route method. Available: {methods}"

    report.add(run_test("ModelRouter.route()", "customs", test_router))

    # 2. Tier Routing
    def test_tier_routing():
        import customs.routing as tr

        exports = [x for x in dir(tr) if not x.startswith("_")]
        if "route_to_tier" in exports or "route_task" in exports:
            return True, "route_to_tier/route_task available"
        return False, f"No route_to_tier/route_task. Exports: {exports[:10]}"

    report.add(run_test("tier_routing module", "customs", test_tier_routing))

    return report


# =============================================================================
# FACTORY TESTS
# =============================================================================


def test_factory() -> BuildingTestReport:
    """Test Factory functionality."""
    report = BuildingTestReport(
        building="factory",
        timestamp=datetime.now().isoformat(),
    )

    # 1. Orchestrator create_ticket
    def test_create_ticket():
        from factory.orchestrator import Orchestrator

        orch = Orchestrator()
        ticket = orch.create_ticket(
            description="Functional test ticket",
            priority="P3",
        )
        return True, f"Created ticket {ticket.id}"

    report.add(run_test("Orchestrator.create_ticket()", "factory", test_create_ticket))

    # 2. Orchestrator route_ticket
    def test_route_ticket():
        from factory.orchestrator import Orchestrator

        orch = Orchestrator()
        ticket = orch.create_ticket(description="Route test", priority="P3")
        station = orch.route_ticket(ticket)
        return True, f"Routed to {station}"

    report.add(run_test("Orchestrator.route_ticket()", "factory", test_route_ticket))

    # 3. Station Worker
    def test_station_worker():
        from factory.stations import BuilderWorker

        worker = BuilderWorker()
        worker.heartbeat()
        return True, f"Heartbeat sent for {worker.worker_id}"

    report.add(run_test("BuilderWorker.heartbeat()", "factory", test_station_worker))

    # 4. Daemon (uses tick() for single iteration, not poll_once)
    def test_daemon():
        from factory.daemon import FactoryDaemon

        daemon = FactoryDaemon()
        methods = [m for m in dir(daemon) if not m.startswith("_") and callable(getattr(daemon, m))]
        if "tick" in methods:
            # tick() runs one iteration of the daemon loop
            return True, "tick() available for single iteration"
        return False, f"No tick method. Methods: {methods}"

    report.add(run_test("FactoryDaemon.tick()", "factory", test_daemon))

    # 5. Spawner (via Immigration spawn_interface)
    def test_spawner():
        from immigration.spawn_interface import get_spawn_status

        status = get_spawn_status()
        return status.get(
            "available", False
        ), f"Spawn available: {status.get('available')}, Workers: {status.get('active_workers', 0)}"

    report.add(run_test("SpawnInterface.status()", "immigration", test_spawner))

    return report


# =============================================================================
# R&D TESTS
# =============================================================================


def test_rnd() -> BuildingTestReport:
    """Test R&D functionality."""
    report = BuildingTestReport(
        building="rnd",
        timestamp=datetime.now().isoformat(),
    )

    # 1. Library
    def test_library():
        from rnd import Library

        lib = Library()
        methods = [m for m in dir(lib) if not m.startswith("_") and callable(getattr(lib, m))]
        if "search" in methods:
            results = lib.search("test")
            return True, f"search() works, {len(results)} results"
        return False, f"No search method. Available: {methods}"

    report.add(run_test("Library.search()", "rnd", test_library))

    # 2. Lab
    def test_lab():
        from rnd import Lab

        lab = Lab()
        methods = [m for m in dir(lab) if not m.startswith("_") and callable(getattr(lab, m))]
        return True, f"Lab methods: {methods[:8]}"

    report.add(run_test("Lab methods", "rnd", test_lab))

    # 3. DiscoveryEngine
    def test_discovery():
        from rnd import DiscoveryEngine

        de = DiscoveryEngine()
        if hasattr(de, "discover"):
            return True, "discover() available"
        return False, "No discover method"

    report.add(run_test("DiscoveryEngine.discover()", "rnd", test_discovery))

    return report


# =============================================================================
# TESTTRACK TESTS
# =============================================================================


def test_testtrack() -> BuildingTestReport:
    """Test TestTrack functionality."""
    report = BuildingTestReport(
        building="testtrack",
        timestamp=datetime.now().isoformat(),
    )

    # 1. TestRunner
    def test_runner():
        from testtrack import TestRunner

        tr = TestRunner()
        methods = [m for m in dir(tr) if not m.startswith("_") and callable(getattr(tr, m))]
        return True, f"Methods: {methods}"

    report.add(run_test("TestRunner methods", "testtrack", test_runner))

    # 2. Daemon
    def test_daemon():
        from testtrack.daemon import TestTrackDaemon

        daemon = TestTrackDaemon()
        processed = daemon.process_inbox()
        return True, f"Processed {processed} messages"

    report.add(run_test("TestTrackDaemon.process_inbox()", "testtrack", test_daemon))

    return report


# =============================================================================
# MEMORY TESTS
# =============================================================================


def test_memory() -> BuildingTestReport:
    """Test Memory functionality."""
    report = BuildingTestReport(
        building="memory",
        timestamp=datetime.now().isoformat(),
    )

    # 1. Memory v2 search
    def test_memory_search():
        from memory import Memory

        mem = Memory()
        results = mem.search("test query")
        return True, f"Search returned {len(results)} results"

    report.add(run_test("Memory.search()", "memory", test_memory_search))

    # 2. Add memory
    def test_add():
        from memory import Memory

        mem = Memory()
        mem.add("Functional test memory entry", metadata={"type": "test"})
        return True, "Added memory entry"

    report.add(run_test("Memory.add()", "memory", test_add))

    return report


# =============================================================================
# POSTAL TESTS
# =============================================================================


def test_postal() -> BuildingTestReport:
    """Test Postal functionality."""
    report = BuildingTestReport(
        building="postal",
        timestamp=datetime.now().isoformat(),
    )

    # 1. Send
    def test_send():
        from postal.postal import PostalService

        ps = PostalService()
        msg_id = ps.send(
            source="testtrack",
            destination="factory",
            work_item_id="func-test",
            payload={"type": "test"},
            priority="low",
        )
        return True, f"Sent message {msg_id}"

    report.add(run_test("PostalService.send()", "postal", test_send))

    # 2. Receive
    def test_receive():
        from postal.postal import PostalService

        ps = PostalService()
        methods = [m for m in dir(ps) if not m.startswith("_") and callable(getattr(ps, m))]
        if "receive" in methods:
            msgs = ps.receive("factory")
            return True, f"Received {len(msgs)} messages"
        return False, f"No receive method. Available: {methods}"

    report.add(run_test("PostalService.receive()", "postal", test_receive))

    return report


# =============================================================================
# INFRASTRUCTURE TESTS
# =============================================================================


def test_infrastructure() -> BuildingTestReport:
    """Test Infrastructure functionality."""
    report = BuildingTestReport(
        building="infrastructure",
        timestamp=datetime.now().isoformat(),
    )

    # 1. DispatchBoard
    def test_dispatch():
        from infrastructure.dispatch import DispatchBoard

        db = DispatchBoard()
        status = db.status()
        return True, f"Status: {status}"

    report.add(run_test("DispatchBoard.status()", "infrastructure", test_dispatch))

    # 2. Briefing
    def test_briefing():
        import infrastructure.briefing as br

        exports = [x for x in dir(br) if not x.startswith("_")]
        if "Briefing" in exports:
            return True, "Briefing class available"
        return False, f"No Briefing class. Exports: {exports[:10]}"

    report.add(run_test("Briefing module", "infrastructure", test_briefing))

    return report


# =============================================================================
# REPAIRSHOP TESTS
# =============================================================================


def test_repairshop() -> BuildingTestReport:
    """Test Repair Shop functionality."""
    report = BuildingTestReport(
        building="repairshop",
        timestamp=datetime.now().isoformat(),
    )

    # 1. DiagnosticEngine
    def test_engine():
        from repairshop import DiagnosticEngine

        engine = DiagnosticEngine()
        methods = [m for m in dir(engine) if not m.startswith("_") and callable(getattr(engine, m))]
        return True, f"Methods: {methods}"

    report.add(run_test("DiagnosticEngine methods", "repairshop", test_engine))

    # 2. Intake a test case
    def test_intake():
        from repairshop import DiagnosticEngine

        engine = DiagnosticEngine()
        case_id = engine.intake(
            ticket_id="TEST-FUNC-001",
            error_message="AssertionError: test == test",
            error_type="AssertionError",
        )
        return bool(case_id), f"Created case: {case_id}"

    report.add(run_test("DiagnosticEngine.intake()", "repairshop", test_intake))

    # 3. Diagnose
    def test_diagnose():
        from repairshop import DiagnosticEngine

        engine = DiagnosticEngine()
        case_id = engine.intake(
            ticket_id="TEST-FUNC-002",
            error_message="TypeError: NoneType has no attribute 'foo'",
            error_type="TypeError",
        )
        case = engine.diagnose(case_id)
        return (
            case.diagnosis is not None,
            f"Diagnosis: {case.diagnosis[:50] if case.diagnosis else 'None'}...",
        )

    report.add(run_test("DiagnosticEngine.diagnose()", "repairshop", test_diagnose))

    return report


# =============================================================================
# MUSEUM TESTS
# =============================================================================


def test_museum() -> BuildingTestReport:
    """Test Museum functionality."""
    report = BuildingTestReport(
        building="museum",
        timestamp=datetime.now().isoformat(),
    )

    # 1. Guide
    def test_guide():
        try:
            from museum.guide import Guide

            guide = Guide()
            city_map = guide.city_map()
            return True, f"City map: {len(city_map)} characters"
        except ImportError as e:
            return False, f"Import error: {e}"

    report.add(run_test("Guide", "museum", test_guide))

    # 2. Curator
    def test_curator():
        try:
            from museum.curator import Curator

            curator = Curator()
            return True, "Curator available"
        except ImportError as e:
            return False, f"Import error: {e}"

    report.add(run_test("Curator", "museum", test_curator))

    return report


# =============================================================================
# PORT TESTS
# =============================================================================


def test_port() -> BuildingTestReport:
    """Test Port (LLM routing) functionality."""
    report = BuildingTestReport(
        building="port",
        timestamp=datetime.now().isoformat(),
    )

    # 1. PortClient
    def test_client():
        from port.client import get_client

        client = get_client()
        return True, f"Client created, Ollama URL: {client.OLLAMA_URL}"

    report.add(run_test("PortClient", "port", test_client))

    # 2. Tier resolution
    def test_tier_resolution():
        from port.client import PortClient

        client = PortClient()
        provider, model = client._resolve_model("fast")
        return True, f"fast tier -> {provider}/{model}"

    report.add(run_test("Tier resolution", "port", test_tier_resolution))

    return report


# =============================================================================
# STREETSWEEPER TESTS
# =============================================================================


def test_streetsweeper() -> BuildingTestReport:
    """Test Street Sweeper functionality."""
    report = BuildingTestReport(
        building="streetsweeper",
        timestamp=datetime.now().isoformat(),
    )

    # 1. Sweeper
    def test_sweeper():
        from streetsweeper.sweeper import Sweeper

        sweeper = Sweeper()
        return True, "Sweeper instantiated"

    report.add(run_test("Sweeper", "streetsweeper", test_sweeper))

    # 2. Quick sweep
    def test_quick_sweep():
        from streetsweeper.sweeper import Sweeper

        sweeper = Sweeper()
        sweep_report = sweeper.sweep(level="quick")
        return sweep_report.overall_health is not None, f"Health: {sweep_report.overall_health}"

    report.add(run_test("Quick sweep", "streetsweeper", test_quick_sweep))

    return report


# =============================================================================
# MAIN
# =============================================================================

BUILDING_TESTS = {
    "controltower": test_controltower,
    "immigration": test_immigration,  # V3: replaces academy
    "customs": test_customs,  # V3: tier routing
    "factory": test_factory,
    "rnd": test_rnd,
    "testtrack": test_testtrack,
    "memory": test_memory,
    "postal": test_postal,
    "infrastructure": test_infrastructure,
    "repairshop": test_repairshop,
    "museum": test_museum,
    "port": test_port,
    "streetsweeper": test_streetsweeper,
}


def run_all() -> dict[str, BuildingTestReport]:
    """Run all building tests and save results."""
    reports = {}
    for name, test_fn in BUILDING_TESTS.items():
        print(f"\n=== Testing {name.upper()} ===")
        report = test_fn()
        report.save()
        reports[name] = report

        for test in report.tests:
            status = "✓" if test.passed else "✗"
            print(f"  {status} {test.test_name}: {test.message}")

        print(f"  → {report.status}: {report.passed}/{report.passed + report.failed} passed")

    return reports


def main():
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if arg == "--all":
            reports = run_all()
            print("\n" + "=" * 50)
            print("SUMMARY")
            print("=" * 50)
            for name, report in reports.items():
                print(
                    f"  {name}: {report.status} ({report.passed}/{report.passed + report.failed})"
                )
        elif arg in BUILDING_TESTS:
            report = BUILDING_TESTS[arg]()
            report.save()
            print(f"\n=== {arg.upper()} ===")
            for test in report.tests:
                status = "✓" if test.passed else "✗"
                print(f"  {status} {test.test_name}: {test.message}")
            print(f"\n→ {report.status}: {report.passed}/{report.passed + report.failed} passed")
            print(f"→ Saved to: {RESULTS_DIR}")
        else:
            print(f"Unknown building: {arg}")
            print(f"Available: {list(BUILDING_TESTS.keys())}")
    else:
        print("Usage:")
        print("  python -m testtrack.functional_tests.test_buildings --all")
        print("  python -m testtrack.functional_tests.test_buildings <building>")
        print(f"\nBuildings: {list(BUILDING_TESTS.keys())}")


if __name__ == "__main__":
    main()
