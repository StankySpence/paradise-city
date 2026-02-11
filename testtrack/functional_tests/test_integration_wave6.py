"""
Wave 6: Integration Tests - Grid Catalog, Dashboard, Budget, Swarm Coordinator, Lifecycle
"""
from __future__ import annotations

import json

import pytest


# === Grid Event Catalog ===


def test_grid_catalog_has_topics():
    """GridEventCatalog has 10 defined topics."""
    from controltower.grid_catalog import GridEventCatalog

    cat = GridEventCatalog()
    assert len(cat.ALL_TOPICS) == 10
    assert "factory.ticket.completed" in cat.ALL_TOPICS
    assert "controltower.trust.updated" in cat.ALL_TOPICS
    assert "immigration.agent.spawned" in cat.ALL_TOPICS


def test_grid_catalog_validate_event_good():
    """validate_event passes with correct data."""
    from controltower.grid_catalog import GridEventCatalog

    cat = GridEventCatalog()
    valid, errors = cat.validate_event(
        "factory.ticket.completed",
        {"ticket_id": "TKT-001", "status": "success", "duration_ms": 500},
    )
    assert valid is True
    assert errors == []


def test_grid_catalog_validate_event_bad():
    """validate_event fails with missing fields."""
    from controltower.grid_catalog import GridEventCatalog

    cat = GridEventCatalog()
    valid, errors = cat.validate_event("factory.ticket.completed", {"ticket_id": "T1"})
    assert valid is False
    assert len(errors) > 0


def test_grid_catalog_subscribers():
    """get_subscribers returns building list."""
    from controltower.grid_catalog import GridEventCatalog

    cat = GridEventCatalog()
    subs = cat.get_subscribers("factory.ticket.completed")
    assert isinstance(subs, list)
    assert len(subs) > 0


def test_grid_catalog_list_topics():
    """list_topics returns all topic names."""
    from controltower.grid_catalog import GridEventCatalog

    cat = GridEventCatalog()
    topics = cat.list_topics()
    assert isinstance(topics, list)
    assert len(topics) == 10


# === City Dashboard ===


def test_dashboard_instantiates():
    """CityDashboard can be created."""
    from controltower.dashboard import CityDashboard

    d = CityDashboard()
    assert d is not None


def test_dashboard_all_buildings():
    """get_all_buildings returns 15 buildings."""
    from controltower.dashboard import CityDashboard

    d = CityDashboard()
    buildings = d.get_all_buildings()
    assert isinstance(buildings, list)
    assert len(buildings) == 15


def test_dashboard_building_health():
    """get_building_health returns dict with expected keys."""
    from controltower.dashboard import CityDashboard

    d = CityDashboard()
    h = d.get_building_health("factory")
    assert isinstance(h, dict)
    assert h["building"] == "factory"
    assert "status" in h
    assert "agent_count" in h
    assert "success_rate" in h


def test_dashboard_governor_status():
    """get_governor_status returns budget dict."""
    from controltower.dashboard import CityDashboard

    d = CityDashboard()
    gov = d.get_governor_status()
    assert isinstance(gov, dict)
    assert "budget_total" in gov
    assert "budget_remaining" in gov


def test_dashboard_to_json():
    """to_json returns valid JSON string."""
    from controltower.dashboard import CityDashboard

    d = CityDashboard()
    j = d.to_json()
    assert isinstance(j, str)
    parsed = json.loads(j)
    assert isinstance(parsed, dict)


def test_dashboard_to_text():
    """to_text returns non-empty string."""
    from controltower.dashboard import CityDashboard

    d = CityDashboard()
    txt = d.to_text()
    assert isinstance(txt, str)
    assert len(txt) > 0


# === Budget Policy ===


def test_budget_policy_instantiates():
    """BudgetPolicy can be created with defaults."""
    from controltower.governor.budget_policy import BudgetPolicy

    bp = BudgetPolicy()
    assert bp is not None


def test_budget_policy_get_building():
    """get_building_budget returns correct structure."""
    from controltower.governor.budget_policy import BudgetPolicy

    bp = BudgetPolicy(default_limit=5.0)
    b = bp.get_building_budget("factory")
    assert isinstance(b, dict)
    assert b["building"] == "factory"
    assert b["limit"] == 5.0
    assert b["spent"] == 0.0
    assert b["remaining"] == 5.0


def test_budget_policy_record_spending():
    """record_spending tracks spending correctly."""
    from controltower.governor.budget_policy import BudgetPolicy

    bp = BudgetPolicy(default_limit=10.0)
    result = bp.record_spending("factory", 3.50, "test call")
    assert result["spent"] == 3.50
    assert result["remaining"] == 6.50

    result2 = bp.record_spending("factory", 1.50)
    assert result2["spent"] == 5.0
    assert result2["remaining"] == 5.0


def test_budget_policy_over_budget():
    """is_over_budget detects exceeded limits."""
    from controltower.governor.budget_policy import BudgetPolicy

    bp = BudgetPolicy(default_limit=2.0)
    assert bp.is_over_budget("factory") is False
    bp.record_spending("factory", 3.0)
    assert bp.is_over_budget("factory") is True


def test_budget_policy_redistribute():
    """redistribute_unused moves budget between buildings."""
    from controltower.governor.budget_policy import BudgetPolicy

    bp = BudgetPolicy(default_limit=10.0)
    result = bp.redistribute_unused("rnd", "factory", 2.0)
    assert isinstance(result, dict)


def test_budget_policy_spending_report():
    """get_spending_report returns summary."""
    from controltower.governor.budget_policy import BudgetPolicy

    bp = BudgetPolicy()
    bp.record_spending("factory", 1.0)
    bp.record_spending("rnd", 2.0)
    report = bp.get_spending_report("daily")
    assert isinstance(report, dict)
    assert report["period"] == "daily"
    assert "total_spent" in report


# === Swarm Coordinator ===


def test_swarm_coordinator_instantiates():
    """SwarmCoordinator can be created."""
    from immigration.swarm_coordinator import SwarmCoordinator

    sc = SwarmCoordinator()
    assert sc is not None


def test_swarm_coordinator_plan_waves_no_conflicts():
    """plan_waves puts non-conflicting tasks in same wave."""
    from immigration.swarm_coordinator import SwarmCoordinator

    sc = SwarmCoordinator()
    tasks = [
        {"name": "a", "file_locks": ["file1.py"]},
        {"name": "b", "file_locks": ["file2.py"]},
    ]
    waves = sc.plan_waves(tasks)
    assert len(waves) == 1
    assert len(waves[0]) == 2


def test_swarm_coordinator_plan_waves_with_conflicts():
    """plan_waves separates conflicting tasks into different waves."""
    from immigration.swarm_coordinator import SwarmCoordinator

    sc = SwarmCoordinator()
    tasks = [
        {"name": "a", "file_locks": ["file1.py"]},
        {"name": "b", "file_locks": ["file2.py"]},
        {"name": "c", "file_locks": ["file1.py", "file3.py"]},
    ]
    waves = sc.plan_waves(tasks)
    assert len(waves) == 2

    wave0_names = [t["name"] for t in waves[0]]
    wave1_names = [t["name"] for t in waves[1]]
    assert "a" in wave0_names
    assert "b" in wave0_names
    assert "c" in wave1_names


def test_swarm_coordinator_detect_conflicts():
    """detect_conflicts finds overlapping file locks."""
    from immigration.swarm_coordinator import SwarmCoordinator

    sc = SwarmCoordinator()
    tasks = [
        {"name": "a", "file_locks": ["shared.py"]},
        {"name": "b", "file_locks": ["shared.py"]},
    ]
    conflicts = sc.detect_conflicts(tasks)
    assert isinstance(conflicts, list)
    assert len(conflicts) == 1
    assert "shared.py" in conflicts[0]["shared_files"]


def test_swarm_coordinator_validate_results():
    """validate_wave_results counts pass/fail."""
    from immigration.swarm_coordinator import SwarmCoordinator

    sc = SwarmCoordinator()
    wave = [
        {"name": "a", "status": "completed"},
        {"name": "b", "status": "failed"},
    ]
    result = sc.validate_wave_results(wave)
    assert result["passed"] == 1
    assert result["failed"] == 1
    assert result["all_passed"] is False


def test_swarm_coordinator_wave_summary():
    """get_wave_summary returns correct counts."""
    from immigration.swarm_coordinator import SwarmCoordinator

    sc = SwarmCoordinator()
    tasks = [
        {"name": "a", "file_locks": ["f1.py"]},
        {"name": "b", "file_locks": ["f2.py"]},
        {"name": "c", "file_locks": ["f1.py"]},
    ]
    waves = sc.plan_waves(tasks)
    summary = sc.get_wave_summary(waves)
    assert summary["total_waves"] == 2
    assert summary["total_tasks"] == 3


# === Factory Lifecycle Integration ===


def test_integration_check_runs():
    """run_integration_check returns results dict."""
    from factory.integration import run_integration_check

    result = run_integration_check()
    assert isinstance(result, dict)
    assert "subsystems" in result
    assert "all_passed" in result
    assert "passed_count" in result


def test_integration_check_subsystems():
    """run_integration_check tests 7 subsystems."""
    from factory.integration import run_integration_check

    result = run_integration_check()
    assert len(result["subsystems"]) == 7
    assert result["passed_count"] + result["failed_count"] == 7


def test_integration_check_all_pass():
    """All 7 subsystems should pass basic import checks."""
    from factory.integration import run_integration_check

    result = run_integration_check()
    assert result["all_passed"] is True
    for name, info in result["subsystems"].items():
        assert info["status"] == "pass", f"{name} failed: {info.get('error')}"


# === Swarm Profiles ===


def test_building_self_audit_profile_valid():
    """building_self_audit.json is valid JSON with agents."""
    import json
    from pathlib import Path

    profile_path = Path("immigration/swarm_profiles/building_self_audit.json")
    assert profile_path.exists()

    with open(profile_path) as f:
        data = json.load(f)

    assert "agents" in data
    assert len(data["agents"]) >= 4


def test_integration_test_profile_valid():
    """integration_test.json is valid JSON with agents."""
    import json
    from pathlib import Path

    profile_path = Path("immigration/swarm_profiles/integration_test.json")
    assert profile_path.exists()

    with open(profile_path) as f:
        data = json.load(f)

    assert "agents" in data
    assert len(data["agents"]) >= 4
