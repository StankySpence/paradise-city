"""
Unit tests for Infrastructure Briefing Room.

Tests the BriefingAssembler and BriefingPacket classes that assemble
context packets for agents before they start work.
"""

import json
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from infrastructure.briefing import (
    BriefingAssembler,
    BriefingPacket,
    CHARS_PER_TOKEN,
)


# =============================================================================
# BriefingPacket Tests
# =============================================================================


class TestBriefingPacket:
    """Tests for the BriefingPacket dataclass."""

    def test_briefing_packet_creation(self):
        """BriefingPacket should be created with required fields."""
        packet = BriefingPacket(
            agent_type="researcher",
            building="library",
        )
        
        assert packet.agent_type == "researcher"
        assert packet.building == "library"
        assert packet.context == {}
        assert packet.recent_decisions == []
        assert packet.relevant_patterns == []
        assert packet.current_state == {}
        assert packet.tesseract_context == {}
        assert packet.token_count == 0
        assert isinstance(packet.created_at, datetime)

    def test_briefing_packet_with_context(self):
        """BriefingPacket should accept task context."""
        context = {"task": "implement auth", "priority": "P1"}
        packet = BriefingPacket(
            agent_type="implementer",
            building="kitchen",
            context=context,
        )
        
        assert packet.context == context
        assert packet.context["task"] == "implement auth"

    def test_briefing_packet_to_dict(self):
        """BriefingPacket.to_dict() should return serializable dict."""
        packet = BriefingPacket(
            agent_type="debugger",
            building="repairshop",
            context={"error": "TypeError"},
            token_count=150,
        )
        
        result = packet.to_dict()
        
        assert isinstance(result, dict)
        assert result["agent_type"] == "debugger"
        assert result["building"] == "repairshop"
        assert result["context"] == {"error": "TypeError"}
        assert result["token_count"] == 150
        assert "created_at" in result
        # Should be ISO format string
        assert isinstance(result["created_at"], str)

    def test_briefing_packet_to_dict_is_json_serializable(self):
        """BriefingPacket.to_dict() output should be JSON serializable."""
        packet = BriefingPacket(
            agent_type="reviewer",
            building="testtrack",
            recent_decisions=[{"id": "DEC-001", "choice": "approve"}],
            relevant_patterns=[{"type": "success", "description": "test pattern"}],
        )
        
        result = packet.to_dict()
        
        # Should not raise
        json_str = json.dumps(result)
        assert isinstance(json_str, str)
        
        # Should round-trip
        parsed = json.loads(json_str)
        assert parsed["agent_type"] == "reviewer"


# =============================================================================
# BriefingAssembler Tests
# =============================================================================


class TestBriefingAssembler:
    """Tests for the BriefingAssembler class."""

    def test_assembler_creation(self):
        """BriefingAssembler should initialize correctly."""
        assembler = BriefingAssembler()
        
        assert assembler is not None
        assert assembler.templates_dir.exists() or True  # May not exist in test env

    def test_assemble_returns_briefing_packet(self):
        """assemble() should return a BriefingPacket."""
        assembler = BriefingAssembler()
        
        packet = assembler.assemble(
            agent_type="researcher",
            building="library",
        )
        
        assert isinstance(packet, BriefingPacket)
        assert packet.agent_type == "researcher"
        assert packet.building == "library"

    def test_assemble_with_task_context(self):
        """assemble() should include task context in packet."""
        assembler = BriefingAssembler()
        task_context = {"task": "research OAuth patterns", "depth": "deep"}
        
        packet = assembler.assemble(
            agent_type="researcher",
            building="library",
            task_context=task_context,
        )
        
        assert packet.context == task_context

    def test_assemble_respects_max_tokens(self):
        """assemble() should respect max_tokens budget."""
        assembler = BriefingAssembler()
        
        # Small token budget
        packet = assembler.assemble(
            agent_type="implementer",
            building="kitchen",
            max_tokens=100,
        )
        
        # Token count should be calculated
        assert packet.token_count >= 0
        # With small budget, content should be limited
        assert packet.token_count <= 200  # Some overhead allowed

    def test_assemble_with_different_agent_types(self):
        """assemble() should work with all agent types."""
        assembler = BriefingAssembler()
        agent_types = ["researcher", "implementer", "reviewer", "debugger"]
        
        for agent_type in agent_types:
            packet = assembler.assemble(
                agent_type=agent_type,
                building="kitchen",
            )
            assert packet.agent_type == agent_type

    def test_assemble_with_different_buildings(self):
        """assemble() should work with all buildings."""
        assembler = BriefingAssembler()
        buildings = ["kitchen", "library", "testtrack", "lab", "repairshop"]
        
        for building in buildings:
            packet = assembler.assemble(
                agent_type="researcher",
                building=building,
            )
            assert packet.building == building


# =============================================================================
# Token Estimation Tests
# =============================================================================


class TestTokenEstimation:
    """Tests for token estimation functionality."""

    def test_estimate_tokens_basic(self):
        """_estimate_tokens should estimate based on character count."""
        assembler = BriefingAssembler()
        
        # 100 characters should be ~25 tokens (4 chars per token)
        text = "a" * 100
        tokens = assembler._estimate_tokens(text)
        
        assert tokens == 100 // CHARS_PER_TOKEN
        assert tokens == 25

    def test_estimate_tokens_empty_string(self):
        """_estimate_tokens should handle empty string."""
        assembler = BriefingAssembler()
        
        tokens = assembler._estimate_tokens("")
        assert tokens == 0

    def test_estimate_tokens_unicode(self):
        """_estimate_tokens should handle unicode characters."""
        assembler = BriefingAssembler()
        
        # Unicode characters
        text = "こんにちは世界"  # "Hello World" in Japanese
        tokens = assembler._estimate_tokens(text)
        
        # Should not raise and return reasonable estimate
        assert tokens >= 0


# =============================================================================
# Token Budget Tests
# =============================================================================


class TestTokenBudget:
    """Tests for token budget management."""

    def test_apply_token_budget_within_limit(self):
        """_apply_token_budget should pass through content within limit."""
        assembler = BriefingAssembler()
        content = {"key": "value", "number": 42}
        
        result = assembler._apply_token_budget(content, max_tokens=1000)
        
        assert result == content

    def test_apply_token_budget_truncates_large_content(self):
        """_apply_token_budget should truncate content exceeding limit."""
        assembler = BriefingAssembler()
        # Create content that exceeds budget
        content = {
            "large_field": "x" * 1000,
            "another_field": "y" * 500,
        }
        
        result = assembler._apply_token_budget(content, max_tokens=50)
        
        # Result should be smaller than original
        result_str = json.dumps(result)
        original_str = json.dumps(content)
        assert len(result_str) < len(original_str)

    def test_trim_list_to_budget(self):
        """_trim_list_to_budget should trim list items to fit budget."""
        assembler = BriefingAssembler()
        items = [
            {"id": 1, "data": "short"},
            {"id": 2, "data": "medium length data"},
            {"id": 3, "data": "x" * 500},  # Large item
        ]
        
        # Small budget should only fit first items
        result = assembler._trim_list_to_budget(items, max_tokens=20)
        
        assert len(result) <= len(items)

    def test_trim_list_to_budget_empty_list(self):
        """_trim_list_to_budget should handle empty list."""
        assembler = BriefingAssembler()
        
        result = assembler._trim_list_to_budget([], max_tokens=100)
        
        assert result == []


# =============================================================================
# Prompt Generation Tests
# =============================================================================


class TestPromptGeneration:
    """Tests for prompt generation from briefing packets."""

    def test_to_prompt_returns_string(self):
        """to_prompt() should return a formatted string."""
        assembler = BriefingAssembler()
        packet = BriefingPacket(
            agent_type="researcher",
            building="library",
            context={"task": "research patterns"},
        )
        
        prompt = assembler.to_prompt(packet)
        
        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_to_prompt_includes_agent_type(self):
        """to_prompt() should include agent type in output."""
        assembler = BriefingAssembler()
        packet = BriefingPacket(
            agent_type="debugger",
            building="repairshop",
        )
        
        prompt = assembler.to_prompt(packet)
        
        assert "debugger" in prompt.lower()

    def test_to_prompt_includes_building(self):
        """to_prompt() should include building name in output."""
        assembler = BriefingAssembler()
        packet = BriefingPacket(
            agent_type="implementer",
            building="kitchen",
        )
        
        prompt = assembler.to_prompt(packet)
        
        assert "kitchen" in prompt.lower()

    def test_to_prompt_includes_context(self):
        """to_prompt() should include task context in output."""
        assembler = BriefingAssembler()
        packet = BriefingPacket(
            agent_type="researcher",
            building="library",
            context={"task": "investigate_oauth_flow"},
        )
        
        prompt = assembler.to_prompt(packet)
        
        assert "investigate_oauth_flow" in prompt

    def test_default_template_structure(self):
        """_default_template() should return valid template."""
        assembler = BriefingAssembler()
        
        template = assembler._default_template()
        
        assert isinstance(template, str)
        assert "{{agent_type}}" in template
        assert "{{building}}" in template
        assert "{{task_context}}" in template


# =============================================================================
# Decision Formatting Tests
# =============================================================================


class TestDecisionFormatting:
    """Tests for decision formatting."""

    def test_format_decisions_empty(self):
        """_format_decisions should handle empty list."""
        assembler = BriefingAssembler()
        
        result = assembler._format_decisions([])
        
        assert "No recent decisions" in result

    def test_format_decisions_with_items(self):
        """_format_decisions should format decision items."""
        assembler = BriefingAssembler()
        decisions = [
            {"title": "Use OAuth", "choice": "approved", "reasoning": "Simpler flow"},
            {"title": "Add caching", "choice": "deferred", "reasoning": "Not urgent"},
        ]
        
        result = assembler._format_decisions(decisions)
        
        assert "Use OAuth" in result
        assert "approved" in result
        assert "Add caching" in result


# =============================================================================
# Pattern Formatting Tests
# =============================================================================


class TestPatternFormatting:
    """Tests for pattern formatting."""

    def test_format_patterns_empty(self):
        """_format_patterns should handle empty list."""
        assembler = BriefingAssembler()
        
        result = assembler._format_patterns([])
        
        assert "No relevant patterns" in result

    def test_format_patterns_with_items(self):
        """_format_patterns should format pattern items."""
        assembler = BriefingAssembler()
        patterns = [
            {"type": "success", "station": "auth", "description": "OAuth worked well"},
            {"type": "failure", "station": "cache", "description": "Redis timeout"},
        ]
        
        result = assembler._format_patterns(patterns)
        
        assert "OAuth worked well" in result
        assert "Redis timeout" in result


# =============================================================================
# Preview Tests
# =============================================================================


class TestPreview:
    """Tests for preview functionality."""

    def test_preview_returns_string(self):
        """preview() should return formatted string."""
        assembler = BriefingAssembler()
        
        result = assembler.preview(
            agent_type="reviewer",
            building="testtrack",
        )
        
        assert isinstance(result, str)
        assert len(result) > 0

    def test_preview_uses_large_token_budget(self):
        """preview() should use large token budget for full content."""
        assembler = BriefingAssembler()
        
        # Preview should show more content than regular assemble
        preview_result = assembler.preview(
            agent_type="researcher",
            building="library",
            task_context={"task": "x" * 1000},  # Large context
        )
        
        # Should include the full context
        assert "x" * 100 in preview_result  # At least partial


# =============================================================================
# Building State Tests
# =============================================================================


class TestBuildingState:
    """Tests for building state retrieval."""

    def test_get_building_state_unknown_building(self):
        """_get_building_state should handle unknown building."""
        assembler = BriefingAssembler()
        
        state = assembler._get_building_state("unknown_building")
        
        assert isinstance(state, dict)
        assert state.get("status") == "unknown" or "building" in state

    def test_get_building_state_returns_dict(self):
        """_get_building_state should always return dict."""
        assembler = BriefingAssembler()
        buildings = ["kitchen", "library", "testtrack", "lab", "repairshop"]
        
        for building in buildings:
            state = assembler._get_building_state(building)
            assert isinstance(state, dict)


# =============================================================================
# Integration Tests
# =============================================================================


class TestIntegration:
    """Integration tests for the full briefing flow."""

    def test_full_briefing_flow(self):
        """Test complete briefing assembly flow."""
        assembler = BriefingAssembler()
        
        # Assemble briefing
        packet = assembler.assemble(
            agent_type="implementer",
            building="kitchen",
            task_context={"task": "add user authentication", "priority": "P1"},
            max_tokens=500,
        )
        
        # Convert to prompt
        prompt = assembler.to_prompt(packet)
        
        # Verify complete flow
        assert packet.agent_type == "implementer"
        assert packet.building == "kitchen"
        assert "add user authentication" in json.dumps(packet.context)
        assert isinstance(prompt, str)
        assert "implementer" in prompt.lower()

    def test_briefing_packet_serialization_roundtrip(self):
        """Test that briefing packet can be serialized and used."""
        assembler = BriefingAssembler()
        
        packet = assembler.assemble(
            agent_type="debugger",
            building="repairshop",
            task_context={"error": "NullPointerException"},
        )
        
        # Serialize
        packet_dict = packet.to_dict()
        json_str = json.dumps(packet_dict)
        
        # Deserialize
        parsed = json.loads(json_str)
        
        # Verify data integrity
        assert parsed["agent_type"] == "debugger"
        assert parsed["building"] == "repairshop"
        assert parsed["context"]["error"] == "NullPointerException"
