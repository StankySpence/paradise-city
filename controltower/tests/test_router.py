#!/usr/bin/env python3
"""
Unit tests for Control Tower Router

Tests routing logic extracted from Factory orchestrator.
"""

import json
import pytest
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

# Add parent directory to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from router import WorkRouter, RoutingDecision, Priority


# ─────────────────────────────────────────────────────────────────────────────
# FIXTURES
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def temp_config_dir(tmp_path):
    """Create temporary config directory with test configs."""
    config_dir = tmp_path / "controltower" / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    
    factory_config_dir = tmp_path / "factory" / "config"
    factory_config_dir.mkdir(parents=True, exist_ok=True)
    
    # Create test configs
    buildings = {
        "factory": {
            "capabilities": ["implement", "build", "create"],
            "stations": ["builder", "researcher"],
            "accepts_execution_plans": True
        },
        "testtrack": {
            "capabilities": ["test", "verify"],
            "accepts_execution_plans": False
        }
    }
    
    routing_rules = {
        "patterns": [
            {
                "pattern": "implement|build|create",
                "building": "factory",
                "confidence": 0.9
            },
            {
                "pattern": "test|verify",
                "building": "testtrack",
                "confidence": 0.9
            }
        ],
        "default_building": "factory"
    }
    
    priorities = {
        "levels": {
            "P0": {"name": "FIRE"},
            "P1": {"name": "Urgent"},
            "P2": {"name": "Normal"},
            "P3": {"name": "Background"}
        },
        "default": "P2",
        "keywords": {
            "P0": ["fire", "emergency", "critical"],
            "P1": ["urgent", "asap"],
            "P3": ["whenever", "low priority"]
        }
    }
    
    stations = {
        "stations": {
            "builder": {"description": "Core implementation"},
            "researcher": {"description": "Integration"}
        },
        "routing_rules": [
            {
                "pattern": "implement|build",
                "station": "builder"
            },
            {
                "pattern": "integrate|connect",
                "station": "researcher"
            }
        ]
    }
    
    # Write configs
    (config_dir / "buildings.json").write_text(json.dumps(buildings))
    (config_dir / "routing_rules.json").write_text(json.dumps(routing_rules))
    (config_dir / "priorities.json").write_text(json.dumps(priorities))
    (factory_config_dir / "stations.json").write_text(json.dumps(stations))
    
    return tmp_path


@pytest.fixture
def router(temp_config_dir):
    """Create router with test configuration."""
    with patch('router.CONTROLTOWER_ROOT', temp_config_dir / "controltower"):
        with patch('router.FACTORY_CONFIG_DIR', temp_config_dir / "factory" / "config"):
            router_instance = WorkRouter()
            # Clear cache before each test
            router_instance.clear_cache()
            yield router_instance
            # Clear cache after each test
            router_instance.clear_cache()


# ─────────────────────────────────────────────────────────────────────────────
# PRIORITY DETECTION TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_detect_priority_explicit(router):
    """Test priority detection with explicit hint."""
    priority = router.detect_priority("implement feature", priority_hint="P1")
    assert priority == Priority.P1


def test_detect_priority_from_keywords_p0(router):
    """Test P0 priority detection from keywords."""
    priority = router.detect_priority("FIRE: system is down!")
    assert priority == Priority.P0


def test_detect_priority_from_keywords_p1(router):
    """Test P1 priority detection from keywords."""
    priority = router.detect_priority("urgent: need this asap")
    assert priority == Priority.P1


def test_detect_priority_from_keywords_p3(router):
    """Test P3 priority detection from keywords."""
    priority = router.detect_priority("whenever you have time, low priority")
    assert priority == Priority.P3


def test_detect_priority_default(router):
    """Test default priority when no keywords match."""
    priority = router.detect_priority("implement a feature")
    assert priority == Priority.P2


# ─────────────────────────────────────────────────────────────────────────────
# BUILDING ROUTING TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_route_to_factory(router):
    """Test routing to factory building."""
    decision = router.route_work("implement authentication feature")
    assert decision.primary_building == "factory"
    assert decision.confidence >= 0.8


def test_route_to_testtrack(router):
    """Test routing to testtrack building."""
    decision = router.route_work("test the authentication flow")
    assert decision.primary_building == "testtrack"
    assert decision.confidence >= 0.8


def test_route_default_building(router):
    """Test default routing when no pattern matches."""
    decision = router.route_work("do something random")
    assert decision.primary_building == "factory"  # default
    assert decision.confidence < 0.8


# ─────────────────────────────────────────────────────────────────────────────
# STATION ROUTING TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_route_to_builder_station(router):
    """Test routing to builder station."""
    station = router.route_to_factory_station("implement new feature")
    assert station == "builder"


def test_route_to_researcher_station(router):
    """Test routing to researcher station."""
    station = router.route_to_factory_station("integrate with API")
    assert station == "researcher"


def test_route_to_default_station(router):
    """Test default station routing."""
    station = router.route_to_factory_station("do something")
    assert station == "builder"  # default


# ─────────────────────────────────────────────────────────────────────────────
# DEPENDENCY ANALYSIS TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_analyze_dependencies_explicit(router):
    """Test explicit dependencies from context."""
    context = {"dependencies": ["dep1", "dep2"]}
    deps = router.analyze_dependencies("implement feature", context)
    assert "dep1" in deps
    assert "dep2" in deps


def test_analyze_dependencies_research(router):
    """Test implicit research dependency detection."""
    deps = router.analyze_dependencies("research best practices for auth", {})
    assert "research" in deps


def test_analyze_dependencies_integration(router):
    """Test implicit integration dependency detection."""
    deps = router.analyze_dependencies("integrate with external API", {})
    assert "integration" in deps


def test_analyze_dependencies_testing(router):
    """Test implicit testing dependency detection."""
    deps = router.analyze_dependencies("verify the implementation works", {})
    assert "testing" in deps


def test_analyze_dependencies_multiple(router):
    """Test multiple implicit dependencies."""
    deps = router.analyze_dependencies(
        "research and integrate with API, then test it",
        {}
    )
    assert "research" in deps
    assert "integration" in deps
    assert "testing" in deps


# ─────────────────────────────────────────────────────────────────────────────
# COMPLEXITY ESTIMATION TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_complexity_simple(router):
    """Test simple complexity estimation."""
    decision = router.route_work("add button")
    assert decision.estimated_complexity == "simple"


def test_complexity_medium(router):
    """Test medium complexity estimation."""
    decision = router.route_work("implement user authentication with JWT tokens and session management")
    assert decision.estimated_complexity == "medium"


def test_complexity_complex(router):
    """Test complex complexity estimation."""
    description = "implement comprehensive authentication system with OAuth, JWT, refresh tokens, and role-based access control"
    decision = router.route_work(description)
    assert decision.estimated_complexity == "complex"


def test_complexity_with_dependencies(router):
    """Test complexity increases with dependencies."""
    context = {"dependencies": ["dep1", "dep2", "dep3"]}
    decision = router.route_work("implement feature", context)
    assert decision.estimated_complexity == "complex"


# ─────────────────────────────────────────────────────────────────────────────
# FULL ROUTING DECISION TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_full_routing_decision(router):
    """Test complete routing decision."""
    decision = router.route_work(
        "urgent: implement authentication feature",
        {"priority": "P1"}
    )
    
    assert decision.primary_building == "factory"
    assert decision.primary_station == "builder"
    assert decision.priority == Priority.P1
    assert decision.estimated_complexity in ["simple", "medium", "complex"]
    assert decision.confidence > 0.0
    assert decision.routing_reason is not None


def test_routing_decision_to_dict(router):
    """Test routing decision serialization."""
    decision = router.route_work("implement feature")
    data = decision.to_dict()
    
    assert "primary_building" in data
    assert "primary_station" in data
    assert "priority" in data
    assert "estimated_complexity" in data
    assert "confidence" in data
    assert "routing_reason" in data
    assert data["priority"] in ["P0", "P1", "P2", "P3"]


def test_routing_with_context(router):
    """Test routing with full context."""
    context = {
        "priority": "P0",
        "dependencies": ["research", "testing"]
    }
    decision = router.route_work("implement critical feature", context)
    
    assert decision.priority == Priority.P0
    assert "research" in decision.dependencies
    assert "testing" in decision.dependencies


# ─────────────────────────────────────────────────────────────────────────────
# EDGE CASES
# ─────────────────────────────────────────────────────────────────────────────

def test_empty_description(router):
    """Test routing with empty description."""
    decision = router.route_work("")
    assert decision.primary_building == "factory"  # default
    assert decision.priority == Priority.P2  # default


def test_very_long_description(router):
    """Test routing with very long description."""
    long_desc = "implement " + "feature " * 100
    decision = router.route_work(long_desc)
    assert decision.estimated_complexity == "complex"


def test_special_characters(router):
    """Test routing with special characters."""
    decision = router.route_work("implement @#$% feature!!!")
    assert decision.primary_building is not None


def test_case_insensitive_routing(router):
    """Test that routing is case-insensitive."""
    decision1 = router.route_work("IMPLEMENT FEATURE")
    decision2 = router.route_work("implement feature")
    assert decision1.primary_building == decision2.primary_building


# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURATION LOADING TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_router_loads_configs(temp_config_dir):
    """Test that router loads all configurations."""
    with patch('router.CONTROLTOWER_ROOT', temp_config_dir / "controltower"):
        with patch('router.FACTORY_CONFIG_DIR', temp_config_dir / "factory" / "config"):
            router = WorkRouter()
            
            assert router.buildings is not None
            assert router.routing_rules is not None
            assert router.priorities_config is not None
            assert router.stations_config is not None


def test_router_with_missing_configs(tmp_path):
    """Test router with missing config files (uses defaults)."""
    with patch('router.CONTROLTOWER_ROOT', tmp_path / "controltower"):
        with patch('router.FACTORY_CONFIG_DIR', tmp_path / "factory" / "config"):
            router = WorkRouter()
            
            # Should use default configs
            assert router.buildings is not None
            assert "factory" in router.buildings
            assert router.routing_rules is not None
            assert router.priorities_config is not None


# ─────────────────────────────────────────────────────────────────────────────
# INTEGRATION TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_multiple_routing_decisions(router):
    """Test multiple routing decisions are independent."""
    decision1 = router.route_work("implement feature A")
    decision2 = router.route_work("test feature B")
    
    assert decision1.primary_building == "factory"
    assert decision2.primary_building == "testtrack"


def test_routing_consistency(router):
    """Test that same description produces consistent routing."""
    decision1 = router.route_work("implement authentication")
    decision2 = router.route_work("implement authentication")
    
    assert decision1.primary_building == decision2.primary_building
    assert decision1.primary_station == decision2.primary_station
    assert decision1.priority == decision2.priority


# ─────────────────────────────────────────────────────────────────────────────
# RUN TESTS
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
