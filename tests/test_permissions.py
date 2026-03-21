#!/usr/bin/env python3
"""
Tests for core/permissions.py — tool permission enforcement per agent.
"""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.permissions import AgentPermissions, check_permission, PERMISSIONS


class TestAgentPermissions:
    """Unit tests for AgentPermissions dataclass."""

    def test_allowed_tool_returns_true(self):
        perms = AgentPermissions(
            agent_id="test",
            allowed_tools={"web_search", "discord_post"},
        )
        assert perms.can_use("web_search") is True
        assert perms.can_use("discord_post") is True

    def test_disallowed_tool_returns_false(self):
        perms = AgentPermissions(
            agent_id="test",
            allowed_tools={"web_search"},
        )
        assert perms.can_use("shell_exec") is False

    def test_denied_tool_takes_precedence(self):
        perms = AgentPermissions(
            agent_id="test",
            allowed_tools={"web_search", "shell_exec"},
            denied_tools={"shell_exec"},
        )
        assert perms.can_use("shell_exec") is False

    def test_empty_allowed_means_allow_all(self):
        """If allowed_tools is empty (open policy), deny only denied_tools."""
        perms = AgentPermissions(
            agent_id="test",
            denied_tools={"git_push"},
        )
        assert perms.can_use("any_tool") is True
        assert perms.can_use("git_push") is False

    def test_unknown_tool_with_allow_list_returns_false(self):
        perms = AgentPermissions(
            agent_id="test",
            allowed_tools={"ollama_query"},
        )
        assert perms.can_use("unknown_tool") is False


class TestCheckPermission:
    """Tests for the module-level check_permission() function."""

    def test_unknown_agent_returns_false(self):
        assert check_permission("ghost_agent", "web_search") is False

    def test_mcavoy_allowed_tools(self):
        assert check_permission("mcavoy", "web_search") is True
        assert check_permission("mcavoy", "rss_fetch") is True
        assert check_permission("mcavoy", "tts_generate") is True
        assert check_permission("mcavoy", "discord_post") is True
        assert check_permission("mcavoy", "ollama_query") is True

    def test_mcavoy_denied_tools(self):
        assert check_permission("mcavoy", "shell_exec") is False
        assert check_permission("mcavoy", "file_write") is False
        assert check_permission("mcavoy", "git_push") is False

    def test_cassandra_allowed_tools(self):
        assert check_permission("cassandra", "task_query") is True
        assert check_permission("cassandra", "health_check") is True
        assert check_permission("cassandra", "calendar_read") is True

    def test_cassandra_denied_tools(self):
        assert check_permission("cassandra", "shell_exec") is False
        assert check_permission("cassandra", "git_push") is False

    def test_dj_allowed_tools(self):
        assert check_permission("dj", "audio_process") is True
        assert check_permission("dj", "tts_generate") is True
        assert check_permission("dj", "discord_post") is True

    def test_dj_denied_tools(self):
        assert check_permission("dj", "shell_exec") is False
        assert check_permission("dj", "git_push") is False
        assert check_permission("dj", "web_search") is False

    def test_cassandra_unlisted_tool_not_in_allowed(self):
        """Tools not in allowed_tools for an agent with an allow list → False."""
        assert check_permission("cassandra", "audio_process") is False


class TestPermissionsRegistry:
    """Validate PERMISSIONS dict structure."""

    def test_all_canonical_agents_present(self):
        assert "mcavoy" in PERMISSIONS
        assert "cassandra" in PERMISSIONS
        assert "dj" in PERMISSIONS

    def test_agent_ids_match_keys(self):
        for key, perms in PERMISSIONS.items():
            assert perms.agent_id == key

    def test_sets_are_disjoint_per_agent(self):
        """No tool should appear in both allowed and denied for the same agent."""
        for key, perms in PERMISSIONS.items():
            overlap = perms.allowed_tools & perms.denied_tools
            assert not overlap, f"{key} has overlap: {overlap}"
