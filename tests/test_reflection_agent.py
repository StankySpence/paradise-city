#!/usr/bin/env python3
"""
Reflection Agent Tests

Verifies the autonomous reflection cycle:
1. Memory context gathering (due memories, search, patterns)
2. Reflection prompt building (depth levels, topic focus)
3. Swarm spawning with REFLECTIVE modes
4. Lesson extraction from synthesis
5. Special storage via factory protocol
6. FSRS-6 memory review
7. Grid event publishing
"""

import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

PROJECT_ROOT = Path(__file__).parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@pytest.fixture(autouse=True)
def _mock_imports():
    """Prevent import cascades from packages using Python 3.10+ syntax."""
    mock_protocol = MagicMock()
    mock_protocol.get_top_recipes = MagicMock(return_value=[])
    mock_protocol.create_special = MagicMock(return_value="special-test")

    # Mock ProposalManager for reflection module
    mock_proposals = MagicMock()
    mock_proposals.ProposalManager = MagicMock(return_value=MagicMock())

    with patch.dict(
        sys.modules,
        {
            "controltower": MagicMock(),
            "controltower.registry": MagicMock(),
            "controltower.governor": MagicMock(),
            "controltower.governor.governor": MagicMock(),
            "controltower.grid": MagicMock(),
            "controltower.proposals": mock_proposals,
            "factory": MagicMock(),
            "factory.protocol": mock_protocol,
            "core": MagicMock(),
            "core.security": MagicMock(),
            "immigration": MagicMock(),
            "immigration.swarm_engine": MagicMock(),
        },
    ):
        yield mock_protocol


@pytest.fixture
def agent(_mock_imports):
    # Import reflection directly as a file path to bypass controltower.__init__
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "controltower.reflection",
        PROJECT_ROOT / "controltower" / "reflection.py",
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["controltower.reflection"] = mod
    spec.loader.exec_module(mod)

    a = mod.ReflectionAgent()
    a._memory = MagicMock()
    a._grid = MagicMock()
    return a


@pytest.fixture
def mock_memory():
    mem = MagicMock()
    mem.get_due.return_value = [
        {"id": "mem-001", "content": "FastAPI static routes before dynamic"},
        {"id": "mem-002", "content": "Always validate input before processing"},
    ]
    mem.search.return_value = [
        {"content": "Auth module needs rate limiting", "score": 0.85},
        {"content": "Test coverage improved after TDD", "score": 0.72},
    ]
    mem.review.return_value = {"memory_id": "mem-001", "new_stability": 5.0}
    mem.add.return_value = "mem-new-001"
    return mem


# =============================================================================
# Test: Context Gathering
# =============================================================================


class TestContextGathering:
    def test_gather_pulls_due_memories(self, agent, mock_memory):
        agent._memory = mock_memory
        with patch("factory.protocol.get_top_recipes", return_value=[]):
            ctx = agent._gather_context()

        mock_memory.get_due.assert_called_once()
        assert len(ctx["due_memories"]) == 2

    def test_gather_searches_memories(self, agent, mock_memory):
        agent._memory = mock_memory
        with patch("factory.protocol.get_top_recipes", return_value=[]):
            ctx = agent._gather_context()

        mock_memory.search.assert_called_once()
        assert len(ctx["memories"]) == 2

    def test_gather_with_topic(self, agent, mock_memory):
        agent._memory = mock_memory
        with patch("factory.protocol.get_top_recipes", return_value=[]):
            ctx = agent._gather_context(topic="auth")

        assert ctx["topic"] == "auth"
        mock_memory.search.assert_called_once()
        call_args = mock_memory.search.call_args
        assert "auth" in call_args[0][0]

    def test_gather_without_memory(self, agent):
        # Use False sentinel — property getter checks `is None`, so False
        # bypasses lazy init but is still falsy for `if not self.memory`
        agent._memory = False
        ctx = agent._gather_context()
        assert ctx["memories"] == []
        assert ctx["due_memories"] == []

    def test_gather_includes_patterns(self, agent, mock_memory, _mock_imports):
        agent._memory = mock_memory
        mock_recipes = [{"content": "Always use type hints", "importance": 9, "cuisine": "dev"}]
        # Set directly on the pre-mocked module (patch() can't override sys.modules mocks)
        _mock_imports.get_top_recipes = MagicMock(return_value=mock_recipes)
        ctx = agent._gather_context()

        assert len(ctx["patterns"]) == 1


# =============================================================================
# Test: Prompt Building
# =============================================================================


class TestPromptBuilding:
    def test_basic_prompt_depth_1(self, agent):
        ctx = {"memories": [], "due_memories": [], "patterns": [], "topic": None}
        prompt = agent._build_reflection_prompt(ctx, depth=1)
        assert "Reflection Analysis" in prompt
        assert "Self Assessment" in prompt
        assert "Biases" not in prompt  # Only depth >= 3

    def test_deep_prompt_depth_3(self, agent):
        ctx = {"memories": [], "due_memories": [], "patterns": [], "topic": None}
        prompt = agent._build_reflection_prompt(ctx, depth=3)
        assert "Patterns" in prompt
        assert "Biases" in prompt

    def test_expert_prompt_depth_4(self, agent):
        ctx = {"memories": [], "due_memories": [], "patterns": [], "topic": None}
        prompt = agent._build_reflection_prompt(ctx, depth=4)
        assert "Meta" in prompt

    def test_prompt_includes_topic(self, agent):
        ctx = {"memories": [], "due_memories": [], "patterns": [], "topic": "authentication"}
        prompt = agent._build_reflection_prompt(ctx, depth=1)
        assert "authentication" in prompt

    def test_prompt_includes_memories(self, agent):
        ctx = {
            "memories": [{"content": "Rate limiting is important", "score": 0.9}],
            "due_memories": [{"id": "mem-001", "content": "Validate inputs"}],
            "patterns": [],
            "topic": None,
        }
        prompt = agent._build_reflection_prompt(ctx, depth=1)
        assert "Rate limiting" in prompt
        assert "Validate inputs" in prompt


# =============================================================================
# Test: Lesson Extraction
# =============================================================================


class TestLessonExtraction:
    def test_extract_numbered_lessons(self, agent):
        synthesis = """
1. Always validate input before processing
2. Use rate limiting on auth endpoints
3. Test coverage should be above 80%
"""
        lessons = agent._extract_lessons(synthesis)
        assert len(lessons) == 3
        assert "validate input" in lessons[0].lower()

    def test_extract_bullet_lessons(self, agent):
        synthesis = """
- Keep services stateless for easier scaling
- Document API contracts before implementation
"""
        lessons = agent._extract_lessons(synthesis)
        assert len(lessons) == 2

    def test_skip_short_lines(self, agent):
        synthesis = "1. OK\n2. Short\n3. This is a real lesson worth extracting"
        lessons = agent._extract_lessons(synthesis)
        assert len(lessons) == 1

    def test_cap_at_20(self, agent):
        synthesis = "\n".join([f"{i}. Lesson number {i} is quite important" for i in range(30)])
        lessons = agent._extract_lessons(synthesis)
        assert len(lessons) == 20

    def test_empty_synthesis(self, agent):
        lessons = agent._extract_lessons("")
        assert lessons == []


# =============================================================================
# Test: Memory Review
# =============================================================================


class TestMemoryReview:
    def test_review_due_memories(self, agent, mock_memory):
        agent._memory = mock_memory
        due = [{"id": "mem-001"}, {"id": "mem-002"}]
        reinforced = agent._review_memories(due)
        assert reinforced == 2
        assert mock_memory.review.call_count == 2

    def test_review_empty_list(self, agent, mock_memory):
        agent._memory = mock_memory
        reinforced = agent._review_memories([])
        assert reinforced == 0

    def test_review_without_memory(self, agent):
        agent._memory = None
        reinforced = agent._review_memories([{"id": "mem-001"}])
        assert reinforced == 0

    def test_review_handles_errors(self, agent, mock_memory):
        agent._memory = mock_memory
        mock_memory.review.side_effect = [Exception("DB locked"), {"memory_id": "mem-002"}]
        reinforced = agent._review_memories([{"id": "mem-001"}, {"id": "mem-002"}])
        assert reinforced == 1


# =============================================================================
# Test: Special Storage
# =============================================================================


class TestSpecialStorage:
    def test_store_special(self, agent, _mock_imports):
        from controltower.reflection import ReflectionResult

        result = ReflectionResult(synthesis="Important insight about testing patterns")
        _mock_imports.create_special = MagicMock(return_value="special-001")
        special_id = agent._store_special(result)
        assert special_id == "special-001"

    def test_skip_empty_synthesis(self, agent):
        from controltower.reflection import ReflectionResult

        result = ReflectionResult(synthesis="")
        special_id = agent._store_special(result)
        assert special_id is None

    def test_skip_error_synthesis(self, agent):
        from controltower.reflection import ReflectionResult

        result = ReflectionResult(synthesis="[Reflection failed: timeout]")
        special_id = agent._store_special(result)
        assert special_id is None


# =============================================================================
# Test: Lesson Storage
# =============================================================================


class TestLessonStorage:
    def test_store_lessons(self, agent, mock_memory):
        agent._memory = mock_memory
        lessons = ["Lesson A", "Lesson B"]
        agent._store_lessons(lessons, "REFLECT-001")
        assert mock_memory.add.call_count == 2
        call_args = mock_memory.add.call_args_list[0]
        assert call_args[1]["metadata"]["source"] == "reflection"

    def test_cap_at_5(self, agent, mock_memory):
        agent._memory = mock_memory
        lessons = [f"Lesson {i}" for i in range(10)]
        agent._store_lessons(lessons, "REFLECT-001")
        assert mock_memory.add.call_count == 5


# =============================================================================
# Test: Full Reflection Cycle
# =============================================================================


class TestFullReflection:
    def test_dry_run(self, agent, mock_memory):
        agent._memory = mock_memory
        with patch("factory.protocol.get_top_recipes", return_value=[]):
            result = _run(agent.reflect(dry_run=True))

        assert result.dry_run is True
        assert "DRY RUN" in result.synthesis
        assert result.memories_reviewed > 0

    def test_full_cycle(self, agent, mock_memory, _mock_imports):
        agent._memory = mock_memory

        # Mock swarm result
        mock_swarm_result = MagicMock()
        mock_agent = MagicMock()
        mock_agent.role = "self-assessor"
        mock_agent.result = "1. Performance is good\n2. Need more test coverage"
        mock_swarm_result.agents = [mock_agent]
        mock_swarm_result.synthesis = "Overall: performing well, increase test coverage"

        # Set directly on pre-mocked module (patch() can't override sys.modules mocks)
        _mock_imports.create_special = MagicMock(return_value="special-001")

        with patch.object(
            agent, "_spawn_reflection_swarm", new_callable=AsyncMock, return_value=mock_swarm_result
        ):
            result = _run(agent.reflect())

        assert result.reflection_id.startswith("REFLECT-")
        assert result.synthesis == "Overall: performing well, increase test coverage"
        assert result.special_id == "special-001"
        assert result.memories_reinforced == 2  # 2 due memories
        assert len(result.agent_outputs) == 1

    def test_grid_events_published(self, agent, mock_memory):
        agent._memory = mock_memory

        mock_swarm_result = MagicMock()
        mock_swarm_result.agents = []
        mock_swarm_result.synthesis = "Reflection synthesis"

        with (
            patch("factory.protocol.get_top_recipes", return_value=[]),
            patch.object(
                agent,
                "_spawn_reflection_swarm",
                new_callable=AsyncMock,
                return_value=mock_swarm_result,
            ),
            patch("factory.protocol.create_special", return_value="s-1"),
        ):
            _run(agent.reflect())

        # Should publish started + completed events
        calls = agent._grid.publish_sync.call_args_list
        event_types = [c[0][0] for c in calls]
        assert "reflection.started" in event_types
        assert "reflection.completed" in event_types

    def test_swarm_failure_publishes_failed_event(self, agent, mock_memory):
        agent._memory = mock_memory

        with (
            patch("factory.protocol.get_top_recipes", return_value=[]),
            patch.object(
                agent,
                "_spawn_reflection_swarm",
                new_callable=AsyncMock,
                side_effect=RuntimeError("Engine down"),
            ),
        ):
            result = _run(agent.reflect())

        assert "failed" in result.synthesis.lower()
        calls = agent._grid.publish_sync.call_args_list
        event_types = [c[0][0] for c in calls]
        assert "reflection.failed" in event_types


# =============================================================================
# Test: Fallback Synthesis
# =============================================================================


class TestFallbackSynthesis:
    def test_fallback_combines_outputs(self, agent):
        outputs = {
            "self-assessor": "Performance is strong",
            "lesson-extractor": "Key lesson: always test first",
        }
        synthesis = agent._fallback_synthesis(outputs)
        assert "Performance is strong" in synthesis
        assert "always test first" in synthesis

    def test_fallback_skips_error_outputs(self, agent):
        outputs = {
            "self-assessor": "[Error from self-assessor]: timeout",
            "lesson-extractor": "Good lesson here",
        }
        synthesis = agent._fallback_synthesis(outputs)
        assert "Good lesson here" in synthesis
        assert "Error" not in synthesis

    def test_fallback_empty_outputs(self, agent):
        synthesis = agent._fallback_synthesis({})
        assert "No agent outputs" in synthesis
