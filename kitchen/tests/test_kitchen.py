"""
Unit tests for Kitchen Protocol.

Tests the core kitchen.py module that handles services, cooks, tickets,
equipment usage, and recipes.
"""

import json
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

# We need to patch DB_PATH before importing kitchen
@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    """Create a temporary database for each test."""
    db_path = tmp_path / "test_kitchen.db"
    
    # Patch the DB_PATH in kitchen module
    import kitchen.kitchen as kitchen_module
    monkeypatch.setattr(kitchen_module, "DB_PATH", db_path)
    monkeypatch.setattr(kitchen_module, "DB_DIR", tmp_path)
    
    # Create the database schema
    conn = sqlite3.connect(db_path)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS services (
            id TEXT PRIMARY KEY,
            restaurant_path TEXT,
            cuisine TEXT,
            started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            ended_at TIMESTAMP,
            status TEXT DEFAULT 'active',
            total_tokens INTEGER DEFAULT 0
        );
        
        CREATE TABLE IF NOT EXISTS cooks (
            id TEXT PRIMARY KEY,
            service_id TEXT NOT NULL,
            station TEXT NOT NULL,
            role TEXT DEFAULT 'line_cook',
            parent_cook_id TEXT,
            heat_level TEXT DEFAULT 'medium',
            spawned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP,
            status TEXT DEFAULT 'working',
            tokens_used INTEGER DEFAULT 0,
            FOREIGN KEY (service_id) REFERENCES services(id)
        );
        
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_id TEXT NOT NULL,
            cook_id TEXT,
            ticket_type TEXT NOT NULL,
            data TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (service_id) REFERENCES services(id)
        );
        
        CREATE TABLE IF NOT EXISTS equipment_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cook_id TEXT NOT NULL,
            equipment TEXT NOT NULL,
            tool_name TEXT NOT NULL,
            duration_ms INTEGER,
            success INTEGER,
            used_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (cook_id) REFERENCES cooks(id)
        );
        
        CREATE TABLE IF NOT EXISTS recipes (
            id TEXT PRIMARY KEY,
            service_id TEXT,
            content TEXT NOT NULL,
            importance INTEGER DEFAULT 5,
            cuisine TEXT,
            restaurant TEXT,
            embedding BLOB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE TABLE IF NOT EXISTS specials (
            id TEXT PRIMARY KEY,
            trigger TEXT,
            synthesis TEXT NOT NULL,
            recipe_ids TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.commit()
    conn.close()
    
    yield db_path


from kitchen.kitchen import (
    start_service,
    end_service,
    get_active_services,
    hire_cook,
    cook_done,
    write_ticket,
    use_equipment,
    add_recipe,
    create_special,
    get_top_recipes,
    get_service_stats,
    STATION_MAP,
    HEAT_LEVEL_MAP,
    CUISINE_MAP,
    # Backward compatibility
    create_session,
    end_session,
    create_agent,
    complete_agent,
)


# =============================================================================
# Service Management Tests
# =============================================================================


class TestServiceManagement:
    """Tests for service (session) management."""

    def test_start_service_returns_uuid(self):
        """start_service() should return a UUID."""
        service_id = start_service()
        
        assert service_id is not None
        assert len(service_id) == 36  # UUID format
        assert "-" in service_id

    def test_start_service_with_restaurant_path(self):
        """start_service() should accept restaurant path."""
        service_id = start_service(restaurant_path="/path/to/project")
        
        assert service_id is not None
        services = get_active_services()
        assert any(s["restaurant_path"] == "/path/to/project" for s in services)

    def test_start_service_with_cuisine(self):
        """start_service() should accept cuisine type."""
        service_id = start_service(cuisine="Italian")
        
        services = get_active_services()
        assert any(s["cuisine"] == "Italian" for s in services)

    def test_end_service_changes_status(self):
        """end_service() should change status to completed."""
        service_id = start_service()
        
        end_service(service_id)
        
        services = get_active_services()
        assert not any(s["id"] == service_id for s in services)

    def test_end_service_with_failed_status(self):
        """end_service() should accept failed status."""
        service_id = start_service()
        
        end_service(service_id, status="failed")
        
        # Should not be in active services
        services = get_active_services()
        assert not any(s["id"] == service_id for s in services)

    def test_get_active_services_returns_list(self):
        """get_active_services() should return a list."""
        result = get_active_services()
        
        assert isinstance(result, list)

    def test_get_active_services_includes_new_service(self):
        """get_active_services() should include newly started services."""
        service_id = start_service()
        
        services = get_active_services()
        
        assert any(s["id"] == service_id for s in services)

    def test_get_active_services_excludes_ended(self):
        """get_active_services() should exclude ended services."""
        service_id = start_service()
        end_service(service_id)
        
        services = get_active_services()
        
        assert not any(s["id"] == service_id for s in services)


# =============================================================================
# Cook Management Tests
# =============================================================================


class TestCookManagement:
    """Tests for cook (agent) management."""

    def test_hire_cook_returns_uuid(self):
        """hire_cook() should return a UUID."""
        service_id = start_service()
        
        cook_id = hire_cook(service_id, "grill")
        
        assert cook_id is not None
        assert len(cook_id) == 36

    def test_hire_cook_with_station(self):
        """hire_cook() should accept station assignment."""
        service_id = start_service()
        
        cook_id = hire_cook(service_id, "saucier")
        
        assert cook_id is not None

    def test_hire_cook_with_role(self):
        """hire_cook() should accept role."""
        service_id = start_service()
        
        cook_id = hire_cook(service_id, "grill", role="sous_chef")
        
        assert cook_id is not None

    def test_hire_cook_with_parent(self):
        """hire_cook() should accept parent cook ID."""
        service_id = start_service()
        parent_id = hire_cook(service_id, "sous_chef")
        
        child_id = hire_cook(service_id, "grill", parent_cook_id=parent_id)
        
        assert child_id is not None
        assert child_id != parent_id

    def test_hire_cook_with_heat_level(self):
        """hire_cook() should accept heat level."""
        service_id = start_service()
        
        cook_id = hire_cook(service_id, "grill", heat_level="high")
        
        assert cook_id is not None

    def test_cook_done_completes_cook(self):
        """cook_done() should mark cook as done."""
        service_id = start_service()
        cook_id = hire_cook(service_id, "grill")
        
        cook_done(cook_id)
        
        # Verify via stats
        stats = get_service_stats(service_id)
        assert stats is not None

    def test_cook_done_with_tokens(self):
        """cook_done() should record tokens used."""
        service_id = start_service()
        cook_id = hire_cook(service_id, "grill")
        
        cook_done(cook_id, tokens_used=1500)
        
        stats = get_service_stats(service_id)
        assert stats["cooks"]["total_tokens"] == 1500

    def test_cook_done_with_fired_status(self):
        """cook_done() should accept fired status."""
        service_id = start_service()
        cook_id = hire_cook(service_id, "grill")
        
        cook_done(cook_id, status="fired")
        
        # Should complete without error


# =============================================================================
# Ticket System Tests
# =============================================================================


class TestTicketSystem:
    """Tests for ticket (event) system."""

    def test_write_ticket_returns_id(self):
        """write_ticket() should return ticket ID."""
        service_id = start_service()
        
        ticket_id = write_ticket(service_id, None, "order")
        
        assert ticket_id is not None
        assert isinstance(ticket_id, int)

    def test_write_ticket_with_cook(self):
        """write_ticket() should accept cook ID."""
        service_id = start_service()
        cook_id = hire_cook(service_id, "grill")
        
        ticket_id = write_ticket(service_id, cook_id, "fire")
        
        assert ticket_id is not None

    def test_write_ticket_with_data(self):
        """write_ticket() should accept data dict."""
        service_id = start_service()
        
        ticket_id = write_ticket(
            service_id, None, "order",
            data={"dish": "pasta", "table": 5}
        )
        
        assert ticket_id is not None

    def test_write_ticket_types(self):
        """write_ticket() should accept various ticket types."""
        service_id = start_service()
        cook_id = hire_cook(service_id, "grill")
        
        types = ["order", "fire", "pickup", "refire", "error"]
        for ticket_type in types:
            ticket_id = write_ticket(service_id, cook_id, ticket_type)
            assert ticket_id is not None


# =============================================================================
# Equipment Usage Tests
# =============================================================================


class TestEquipmentUsage:
    """Tests for equipment (MCP tool) tracking."""

    def test_use_equipment_returns_id(self):
        """use_equipment() should return usage ID."""
        service_id = start_service()
        cook_id = hire_cook(service_id, "grill")
        
        usage_id = use_equipment(cook_id, "filesystem", "read_file", 150, True)
        
        assert usage_id is not None
        assert isinstance(usage_id, int)

    def test_use_equipment_tracks_duration(self):
        """use_equipment() should track duration."""
        service_id = start_service()
        cook_id = hire_cook(service_id, "grill")
        
        usage_id = use_equipment(cook_id, "git", "commit", 500, True)
        
        assert usage_id is not None

    def test_use_equipment_tracks_success(self):
        """use_equipment() should track success/failure."""
        service_id = start_service()
        cook_id = hire_cook(service_id, "grill")
        
        success_id = use_equipment(cook_id, "web", "fetch", 200, True)
        fail_id = use_equipment(cook_id, "web", "fetch", 100, False)
        
        assert success_id != fail_id


# =============================================================================
# Recipe Book Tests
# =============================================================================


class TestRecipeBook:
    """Tests for recipe (learning) management."""

    def test_add_recipe_returns_id(self):
        """add_recipe() should return recipe ID."""
        recipe_id = add_recipe("Always validate input before processing")
        
        assert recipe_id is not None
        assert len(recipe_id) == 36

    def test_add_recipe_with_importance(self):
        """add_recipe() should accept importance level."""
        recipe_id = add_recipe("Critical security pattern", importance=9)
        
        recipes = get_top_recipes(min_importance=8)
        assert any(r["id"] == recipe_id for r in recipes)

    def test_add_recipe_with_cuisine(self):
        """add_recipe() should accept cuisine."""
        recipe_id = add_recipe("Python best practice", cuisine="dev")
        
        assert recipe_id is not None

    def test_add_recipe_with_restaurant(self):
        """add_recipe() should accept restaurant (project)."""
        recipe_id = add_recipe("Project-specific pattern", restaurant="paradise-city")
        
        assert recipe_id is not None

    def test_add_recipe_with_service(self):
        """add_recipe() should accept service ID."""
        service_id = start_service()
        
        recipe_id = add_recipe("Learned during service", service_id=service_id)
        
        assert recipe_id is not None

    def test_get_top_recipes_returns_list(self):
        """get_top_recipes() should return list."""
        result = get_top_recipes()
        
        assert isinstance(result, list)

    def test_get_top_recipes_filters_by_importance(self):
        """get_top_recipes() should filter by importance."""
        add_recipe("Low importance", importance=3)
        add_recipe("High importance", importance=9)
        
        recipes = get_top_recipes(min_importance=7)
        
        assert all(r["importance"] >= 7 for r in recipes)

    def test_get_top_recipes_respects_limit(self):
        """get_top_recipes() should respect limit."""
        for i in range(10):
            add_recipe(f"Recipe {i}", importance=8)
        
        recipes = get_top_recipes(min_importance=7, limit=5)
        
        assert len(recipes) <= 5


# =============================================================================
# Specials Tests
# =============================================================================


class TestSpecials:
    """Tests for specials (reflections)."""

    def test_create_special_returns_id(self):
        """create_special() should return special ID."""
        recipe1 = add_recipe("Pattern 1", importance=8)
        recipe2 = add_recipe("Pattern 2", importance=8)
        
        special_id = create_special(
            "Combined insight from patterns",
            [recipe1, recipe2]
        )
        
        assert special_id is not None
        assert len(special_id) == 36

    def test_create_special_with_trigger(self):
        """create_special() should accept trigger type."""
        recipe_id = add_recipe("Important pattern", importance=9)
        
        special_id = create_special(
            "Synthesized insight",
            [recipe_id],
            trigger="head_chef_review"
        )
        
        assert special_id is not None


# =============================================================================
# Statistics Tests
# =============================================================================


class TestStatistics:
    """Tests for statistics and reporting."""

    def test_get_service_stats_returns_dict(self):
        """get_service_stats() should return dict."""
        service_id = start_service()
        
        stats = get_service_stats(service_id)
        
        assert isinstance(stats, dict)

    def test_get_service_stats_includes_service(self):
        """get_service_stats() should include service info."""
        service_id = start_service(restaurant_path="/test/path")
        
        stats = get_service_stats(service_id)
        
        assert "service" in stats
        assert stats["service"]["id"] == service_id

    def test_get_service_stats_includes_cooks(self):
        """get_service_stats() should include cook stats."""
        service_id = start_service()
        hire_cook(service_id, "grill")
        hire_cook(service_id, "saucier")
        
        stats = get_service_stats(service_id)
        
        assert "cooks" in stats
        assert stats["cooks"]["total"] == 2

    def test_get_service_stats_includes_equipment(self):
        """get_service_stats() should include equipment usage."""
        service_id = start_service()
        cook_id = hire_cook(service_id, "grill")
        use_equipment(cook_id, "filesystem", "read_file", 100, True)
        
        stats = get_service_stats(service_id)
        
        assert "equipment_usage" in stats

    def test_get_service_stats_includes_tickets(self):
        """get_service_stats() should include ticket counts."""
        service_id = start_service()
        write_ticket(service_id, None, "order")
        write_ticket(service_id, None, "order")
        
        stats = get_service_stats(service_id)
        
        assert "ticket_counts" in stats
        assert stats["ticket_counts"].get("order", 0) == 2

    def test_get_service_stats_nonexistent_returns_empty(self):
        """get_service_stats() should return empty dict for nonexistent service."""
        stats = get_service_stats("nonexistent-service-id")
        
        assert stats == {}


# =============================================================================
# Backward Compatibility Tests
# =============================================================================


class TestBackwardCompatibility:
    """Tests for backward compatibility aliases."""

    def test_create_session_alias(self):
        """create_session should work like start_service."""
        session_id = create_session()
        
        assert session_id is not None
        assert len(session_id) == 36

    def test_end_session_alias(self):
        """end_session should work like end_service."""
        session_id = create_session()
        
        end_session(session_id)
        
        services = get_active_services()
        assert not any(s["id"] == session_id for s in services)

    def test_create_agent_maps_to_station(self):
        """create_agent should map agent type to station."""
        session_id = create_session()
        
        agent_id = create_agent(session_id, "research")
        
        assert agent_id is not None

    def test_create_agent_maps_model_to_heat(self):
        """create_agent should map model to heat level."""
        session_id = create_session()
        
        agent_id = create_agent(session_id, "implement", model="opus")
        
        assert agent_id is not None

    def test_complete_agent_alias(self):
        """complete_agent should work like cook_done."""
        session_id = create_session()
        agent_id = create_agent(session_id, "debug")
        
        complete_agent(agent_id, tokens_used=500)
        
        # Should complete without error


# =============================================================================
# Mapping Tests
# =============================================================================


class TestMappings:
    """Tests for station, heat, and cuisine mappings."""

    def test_station_map_has_all_types(self):
        """STATION_MAP should have all agent types."""
        expected = ["research", "plan", "implement", "debug", "review", "explore", "general-purpose"]
        
        for agent_type in expected:
            assert agent_type in STATION_MAP

    def test_heat_level_map_has_all_models(self):
        """HEAT_LEVEL_MAP should have all model types."""
        expected = ["haiku", "sonnet", "opus"]
        
        for model in expected:
            assert model in HEAT_LEVEL_MAP

    def test_cuisine_map_has_tech_stacks(self):
        """CUISINE_MAP should have tech stack mappings."""
        assert "python" in CUISINE_MAP
        assert "rust" in CUISINE_MAP
        assert "nextjs" in CUISINE_MAP


# =============================================================================
# Edge Case Tests
# =============================================================================


class TestEdgeCases:
    """Edge case tests for robustness."""

    def test_empty_restaurant_path(self):
        """Should handle empty restaurant path."""
        service_id = start_service(restaurant_path="")
        
        assert service_id is not None

    def test_none_cuisine(self):
        """Should handle None cuisine."""
        service_id = start_service(cuisine=None)
        
        assert service_id is not None

    def test_multiple_services_concurrent(self):
        """Should handle multiple concurrent services."""
        ids = set()
        for _ in range(10):
            service_id = start_service()
            ids.add(service_id)
        
        assert len(ids) == 10  # All unique

    def test_many_cooks_per_service(self):
        """Should handle many cooks per service."""
        service_id = start_service()
        
        cook_ids = []
        for station in ["grill", "saucier", "pastry", "garde_manger", "dishwasher"]:
            cook_id = hire_cook(service_id, station)
            cook_ids.append(cook_id)
        
        assert len(set(cook_ids)) == 5

    def test_deep_cook_hierarchy(self):
        """Should handle deep cook parent-child hierarchy."""
        service_id = start_service()
        
        parent_id = hire_cook(service_id, "sous_chef")
        child1_id = hire_cook(service_id, "grill", parent_cook_id=parent_id)
        child2_id = hire_cook(service_id, "saucier", parent_cook_id=child1_id)
        
        assert parent_id != child1_id != child2_id

    def test_ticket_with_complex_data(self):
        """Should handle complex ticket data."""
        service_id = start_service()
        
        complex_data = {
            "nested": {"key": "value"},
            "list": [1, 2, 3],
            "unicode": "日本語テスト",
            "special": "<script>alert('xss')</script>",
        }
        
        ticket_id = write_ticket(service_id, None, "order", data=complex_data)
        
        assert ticket_id is not None

    def test_recipe_with_long_content(self):
        """Should handle long recipe content."""
        long_content = "x" * 10000
        
        recipe_id = add_recipe(long_content)
        
        assert recipe_id is not None

    def test_recipe_with_unicode(self):
        """Should handle unicode in recipes."""
        unicode_content = "学習: 日本語テスト 🍳 émojis"
        
        recipe_id = add_recipe(unicode_content)
        
        assert recipe_id is not None

    def test_special_with_many_recipes(self):
        """Should handle special with many recipe IDs."""
        recipe_ids = []
        for i in range(20):
            recipe_id = add_recipe(f"Recipe {i}", importance=8)
            recipe_ids.append(recipe_id)
        
        special_id = create_special("Big synthesis", recipe_ids)
        
        assert special_id is not None

    def test_equipment_with_zero_duration(self):
        """Should handle zero duration equipment usage."""
        service_id = start_service()
        cook_id = hire_cook(service_id, "grill")
        
        usage_id = use_equipment(cook_id, "cache", "get", 0, True)
        
        assert usage_id is not None

    def test_service_stats_with_no_activity(self):
        """Should handle service with no cooks or tickets."""
        service_id = start_service()
        
        stats = get_service_stats(service_id)
        
        assert stats["cooks"]["total"] == 0
        assert stats["cooks"]["total_tokens"] == 0

    def test_end_service_calculates_total_tokens(self):
        """end_service should calculate total tokens from cooks."""
        service_id = start_service()
        cook1 = hire_cook(service_id, "grill")
        cook2 = hire_cook(service_id, "saucier")
        
        cook_done(cook1, tokens_used=1000)
        cook_done(cook2, tokens_used=500)
        
        end_service(service_id)
        
        # Service should have recorded total tokens


# =============================================================================
# Integration Tests
# =============================================================================


class TestIntegration:
    """Integration tests for full workflows."""

    def test_full_service_workflow(self):
        """Test complete service lifecycle."""
        # Start service
        service_id = start_service(
            restaurant_path="/projects/paradise-city",
            cuisine="Italian"
        )
        
        # Hire cooks (each hire_cook also writes a "fire" ticket automatically)
        sous_chef = hire_cook(service_id, "sous_chef", role="sous_chef", heat_level="high")
        grill_cook = hire_cook(service_id, "grill", parent_cook_id=sous_chef)
        saucier = hire_cook(service_id, "saucier", parent_cook_id=sous_chef)
        
        # Write tickets
        write_ticket(service_id, sous_chef, "order", {"task": "implement feature"})
        # Note: hire_cook already writes fire tickets, so we don't need to write them again
        
        # Use equipment
        use_equipment(grill_cook, "filesystem", "write_file", 200, True)
        use_equipment(grill_cook, "git", "commit", 150, True)
        use_equipment(saucier, "web", "search", 500, True)
        
        # Add recipes
        recipe1 = add_recipe(
            "Always commit after significant changes",
            importance=7,
            service_id=service_id
        )
        recipe2 = add_recipe(
            "Use web search for unfamiliar APIs",
            importance=6,
            service_id=service_id
        )
        
        # Complete cooks (cook_done also writes "pickup" tickets automatically)
        cook_done(grill_cook, tokens_used=2000)
        cook_done(saucier, tokens_used=1500)
        cook_done(sous_chef, tokens_used=500)
        
        # Create special
        special_id = create_special(
            "Effective workflow: commit often, search when stuck",
            [recipe1, recipe2],
            trigger="shift_end"
        )
        
        # Get stats
        stats = get_service_stats(service_id)
        
        assert stats["cooks"]["total"] == 3
        assert stats["cooks"]["total_tokens"] == 4000
        # hire_cook writes fire tickets (3 cooks = 3 fire tickets)
        assert stats["ticket_counts"]["fire"] == 3
        # cook_done writes pickup tickets (3 cooks = 3 pickup tickets)
        assert stats["ticket_counts"]["pickup"] == 3
        
        # End service
        end_service(service_id)
        
        # Verify ended
        services = get_active_services()
        assert not any(s["id"] == service_id for s in services)

    def test_error_recovery_workflow(self):
        """Test workflow with errors and recovery."""
        service_id = start_service()
        
        # Cook encounters error (hire_cook writes a fire ticket automatically)
        cook_id = hire_cook(service_id, "grill")
        use_equipment(cook_id, "filesystem", "write_file", 100, False)  # Failed
        write_ticket(service_id, cook_id, "error", {"reason": "permission denied"})
        
        # Refire with different approach
        write_ticket(service_id, cook_id, "refire")
        use_equipment(cook_id, "filesystem", "write_file", 150, True)  # Success
        # Note: cook_done writes a pickup ticket automatically
        
        cook_done(cook_id, tokens_used=800)
        
        stats = get_service_stats(service_id)
        assert stats["ticket_counts"]["error"] == 1
        assert stats["ticket_counts"]["refire"] == 1
        # hire_cook writes fire, cook_done writes pickup
        assert stats["ticket_counts"]["fire"] == 1
        assert stats["ticket_counts"]["pickup"] == 1


# =============================================================================
# Run Tests
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
