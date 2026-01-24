"""Tests for Library research integration (MCP, LLM hooks)."""

import os
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

# Ensure parent on path for library + port
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from library.library import Library, ResearchProject, ResearchStatus


@pytest.fixture
def lib(tmp_path):
    return Library(library_dir=tmp_path)


def test_has_mcp_tools_default_false(lib):
    assert lib._has_mcp_tools() is False


def test_has_mcp_tools_env_hook(lib):
    with patch.dict(os.environ, {"LIBRARY_MCP_RESEARCH": "1"}):
        assert lib._has_mcp_tools() is True


def test_research_via_mcp_no_mcp(lib):
    proj = ResearchProject(
        id="p1",
        question="q",
        status=ResearchStatus.QUESTION,
        notes=[],
        synthesis=None,
        created_at=datetime.now(timezone.utc),
    )
    assert lib._research_via_mcp(proj) == []


def test_research_via_mcp_mock_notes(lib):
    with patch.dict(os.environ, {"LIBRARY_MCP_RESEARCH": "1", "LIBRARY_MCP_MOCK_NOTES": "1"}):
        proj = ResearchProject(
            id="p1",
            question="foo?",
            status=ResearchStatus.QUESTION,
            notes=[],
            synthesis=None,
            created_at=datetime.now(timezone.utc),
        )
        notes = lib._research_via_mcp(proj)
        assert len(notes) == 1
        assert notes[0]["source"] == "mcp-mock"
        assert "foo?" in notes[0]["content"]


def test_add_research_note(lib):
    pid = lib.question("test q")
    n = lib._add_research_note(pid, "source1", "content1")
    assert n["source"] == "source1"
    assert n["content"] == "content1"
    proj = lib._load_project(pid)
    assert len(proj.notes) == 1


def test_has_llm_access_no_crash(lib):
    """_has_llm_access should not crash; may be True if Port/Ollama available."""
    try:
        lib._has_llm_access()
    except Exception:
        pytest.fail("_has_llm_access raised")


def test_synthesize_fallback_no_llm(lib):
    pid = lib.question("q")
    lib.add_note(pid, "s1", "note 1")
    with patch.object(lib, "_has_llm_access", return_value=False):
        syn = lib.synthesize(pid)
    assert "Research Synthesis" in syn
    assert "q" in syn
    assert "s1" in syn
    assert "note 1" in syn


def test_invoke_research_skill_no_mcp(lib):
    pid = lib.question("q")
    proj = lib._load_project(pid)
    out = lib._invoke_research_skill(proj)
    assert out is None
