#!/usr/bin/env python3
"""
Swarm Engine Claude Bridge Tests

Verifies the Claude (Port API) and Claude-native (CLI subprocess) provider
integrations in SwarmEngine, including all system wiring:
Governor, Watchdog, TimeKeeper, Customs, Lifecycle.
"""

import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

PROJECT_ROOT = Path(__file__).parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from immigration.swarm_engine import (
    AgentStatus,
    SwarmAgent,
    SwarmEngine,
)


def _run(coro):
    """Run async coroutine in sync context."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _mock_port_module():
    """Create a mock port.client module to avoid import cascades."""
    mock_mod = MagicMock()
    mock_response = MagicMock()
    mock_response.content = "Mocked response"
    mock_response.tokens_in = 100
    mock_response.tokens_out = 50
    mock_client = MagicMock()
    mock_client.complete = AsyncMock(return_value=mock_response)
    mock_mod.get_client.return_value = mock_client
    return mock_mod, mock_client, mock_response


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def engine():
    e = SwarmEngine()
    # Use False (not None) to prevent lazy-import property getters
    # from triggering controltower imports (Python 3.9 compat issue)
    e._governor = False
    e._watchdog = False
    e._timekeeper = False
    return e


@pytest.fixture
def agent():
    return SwarmAgent(
        agent_id="test-agent-001",
        provider="claude",
        model="sonnet",
        mode_id=43,
        role="test-reviewer",
        focus="Find bugs in test code",
    )


@pytest.fixture
def native_agent():
    return SwarmAgent(
        agent_id="test-agent-002",
        provider="claude-native",
        model="sonnet",
        mode_id=79,
        role="code-auditor",
        focus="Read source files and find vulnerabilities",
    )


@pytest.fixture
def task_context():
    return {
        "prompt": "Analyze the authentication module for security issues",
        "building": "factory",
        "ticket_id": "TKT-TEST-001",
        "priority": "P2",
    }


# =============================================================================
# Test: Prompt Building
# =============================================================================


class TestPromptBuilding:
    def test_build_agent_prompt_includes_role_and_focus(self, engine, agent, task_context):
        prompt = engine._build_agent_prompt(agent, task_context)
        assert "test-reviewer" in prompt
        assert "Find bugs in test code" in prompt
        assert "authentication module" in prompt

    def test_build_agent_prompt_includes_charter(self, engine, agent, task_context):
        task_context["charter_prompt"] = "# FACTORY SPECIALIST\nYou are a factory agent."
        prompt = engine._build_agent_prompt(agent, task_context)
        assert "FACTORY SPECIALIST" in prompt

    def test_build_agent_prompt_handles_string_context(self, engine, agent):
        prompt = engine._build_agent_prompt(agent, "simple string task")
        assert "simple string task" in prompt
        assert "test-reviewer" in prompt


# =============================================================================
# Test: Claude API via Port
# =============================================================================


class TestClaudeApiSpawn:
    def test_spawn_claude_api_calls_port(self, engine, agent, task_context):
        mock_response = MagicMock()
        mock_response.content = "Found 3 vulnerabilities in auth module."
        mock_response.tokens_in = 500
        mock_response.tokens_out = 200

        mock_client = MagicMock()
        mock_client.complete = AsyncMock(return_value=mock_response)

        mock_port = MagicMock()
        mock_port.get_client.return_value = mock_client

        with (
            patch.object(engine, "_pre_spawn", return_value=(True, 0.01)),
            patch.object(engine, "_post_spawn"),
            patch.dict(sys.modules, {"port": mock_port, "port.client": mock_port}),
        ):
            # Re-import inside the patched context
            result = _run(engine._spawn_claude_agent(agent, task_context, timeout=30))

        assert "3 vulnerabilities" in result
        mock_client.complete.assert_called_once()

    def test_spawn_claude_api_governor_called(self, engine, agent, task_context):
        mock_gov = MagicMock()
        mock_gov.request_spawn.return_value = (True, "Approved")
        engine._governor = mock_gov

        mock_response = MagicMock(content="OK", tokens_in=100, tokens_out=50)
        mock_client = MagicMock()
        mock_client.complete = AsyncMock(return_value=mock_response)
        mock_port = MagicMock()
        mock_port.get_client.return_value = mock_client

        with (
            patch.dict(sys.modules, {"port": mock_port, "port.client": mock_port}),
            patch.object(engine, "_post_spawn"),
        ):
            _run(engine._spawn_claude_agent(agent, task_context, timeout=30))

        mock_gov.request_spawn.assert_called_once()

    def test_spawn_claude_api_watchdog_called(self, engine, agent, task_context):
        mock_wd = MagicMock()
        engine._watchdog = mock_wd

        agent.status = AgentStatus.COMPLETED
        agent.started_at = datetime.now(timezone.utc)
        agent.completed_at = datetime.now(timezone.utc)

        engine._post_spawn(agent, task_context, 0.01, tokens_in=100, tokens_out=50)

        mock_wd.record_completion.assert_called_once()

    def test_spawn_claude_api_token_tracking(self, engine, agent, task_context):
        mock_gov = MagicMock()
        mock_gov.request_spawn.return_value = (True, "OK")
        engine._governor = mock_gov

        mock_response = MagicMock(content="Result", tokens_in=1500, tokens_out=800)
        mock_client = MagicMock()
        mock_client.complete = AsyncMock(return_value=mock_response)
        mock_port = MagicMock()
        mock_port.get_client.return_value = mock_client

        with patch.dict(sys.modules, {"port": mock_port, "port.client": mock_port}):
            _run(engine._spawn_claude_agent(agent, task_context, timeout=30))

        mock_gov.record_token_usage.assert_called_once()


# =============================================================================
# Test: Claude Native (CLI subprocess)
# =============================================================================


class TestClaudeNativeSpawn:
    def test_spawn_native_fallback_when_cli_missing(self, engine, native_agent, task_context):
        """When claude CLI is not installed, fall back to API mode."""
        mock_response = MagicMock(content="Fallback API result", tokens_in=100, tokens_out=50)
        mock_client = MagicMock()
        mock_client.complete = AsyncMock(return_value=mock_response)
        mock_port = MagicMock()
        mock_port.get_client.return_value = mock_client

        with (
            patch("immigration.swarm_engine.shutil.which", return_value=None),
            patch.object(engine, "_pre_spawn", return_value=(True, 0.01)),
            patch.object(engine, "_post_spawn"),
            patch.dict(sys.modules, {"port": mock_port, "port.client": mock_port}),
        ):
            result = _run(engine._spawn_claude_native_agent(native_agent, task_context, timeout=30))

        assert "Fallback API result" in result

    def test_spawn_native_subprocess_called(self, engine, native_agent, task_context):
        """When CLI is available, use subprocess."""
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_proc.stdout = "Native analysis: found 2 issues"
        mock_proc.stderr = ""

        with (
            patch("immigration.swarm_engine.shutil.which", return_value="/usr/local/bin/claude"),
            patch.object(engine, "_pre_spawn", return_value=(True, 0.01)),
            patch.object(engine, "_post_spawn"),
            patch("immigration.swarm_engine.subprocess.run", return_value=mock_proc),
        ):
            result = _run(engine._spawn_claude_native_agent(native_agent, task_context, timeout=30))

        assert "found 2 issues" in result


# =============================================================================
# Test: Governor Budget Rejection
# =============================================================================


class TestGovernorBudgetRejection:
    def test_governor_rejects_spawn(self, engine, agent, task_context):
        mock_gov = MagicMock()
        mock_gov.request_spawn.return_value = (False, "Budget exhausted")
        engine._governor = mock_gov

        with pytest.raises(RuntimeError, match="Governor denied spawn"):
            engine._pre_spawn(agent, task_context)


# =============================================================================
# Test: TimeKeeper + Customs (via _post_spawn)
# =============================================================================


class TestPostSpawnIntegrations:
    def test_timekeeper_called(self, engine, agent, task_context):
        mock_tk = MagicMock()
        engine._timekeeper = mock_tk

        agent.status = AgentStatus.COMPLETED
        agent.started_at = datetime.now(timezone.utc)
        agent.completed_at = datetime.now(timezone.utc)

        engine._post_spawn(agent, task_context, 0.01)
        mock_tk.record_completion.assert_called_once()

    def test_customs_routing_outcome(self, engine, agent, task_context):
        agent.status = AgentStatus.COMPLETED
        agent.started_at = datetime.now(timezone.utc)
        agent.completed_at = datetime.now(timezone.utc)

        # Mock customs module to avoid import cascade
        mock_customs_integration = MagicMock()
        with patch.dict(
            sys.modules,
            {
                "customs": MagicMock(),
                "customs.integration": mock_customs_integration,
            },
        ):
            engine._post_spawn(agent, task_context, 0.01)
        mock_customs_integration.store_routing_outcome.assert_called_once()


# =============================================================================
# Test: Cost Estimation
# =============================================================================


class TestCostEstimation:
    def test_estimate_haiku_cost(self):
        cost = SwarmEngine._estimate_claude_cost("haiku", 1_000_000, 1_000_000)
        assert cost == pytest.approx(0.25 + 1.25, abs=0.01)

    def test_estimate_sonnet_cost(self):
        cost = SwarmEngine._estimate_claude_cost("sonnet", 1_000_000, 1_000_000)
        assert cost == pytest.approx(3.00 + 15.00, abs=0.01)

    def test_estimate_opus_cost(self):
        cost = SwarmEngine._estimate_claude_cost("opus", 1_000_000, 1_000_000)
        assert cost == pytest.approx(15.00 + 75.00, abs=0.01)

    def test_estimate_zero_tokens(self):
        cost = SwarmEngine._estimate_claude_cost("sonnet", 0, 0)
        assert cost == 0.0


# =============================================================================
# Test: Charter Injection in run_swarm
# =============================================================================


class TestCharterInjection:
    def test_charter_loaded_into_context(self, engine, task_context):
        mock_charter = MagicMock()
        mock_charter.building = "factory"
        mock_charter.purpose = "Build things"
        mock_charter.expertise = "Manufacturing"
        mock_charter.version = "1.0"
        mock_charter.responsibilities = ["Build"]
        mock_charter.allowed_integrations = []
        mock_charter.allowed_tools = []
        mock_charter.anti_patterns = []

        # Mock charter module to avoid import cascades
        mock_charter_mod = MagicMock()
        mock_charter_mod.load_charter.return_value = mock_charter

        mock_lifecycle_mod = MagicMock()
        mock_orch = MagicMock()
        mock_orch._build_charter_prompt.return_value = "# FACTORY SPECIALIST\nCharter injected"
        mock_lifecycle_mod.LifecycleOrchestrator.return_value = mock_orch

        profile = {
            "name": "TEST",
            "agents": [
                {
                    "provider": "ollama",
                    "model": "nemotron-3-nano",
                    "mode": 41,
                    "role": "test",
                    "focus": "test",
                }
            ],
            "synthesis": {"min_agents": 1},
            "completion_policy": "best_effort",
            "timeout_seconds": 5,
        }
        engine._profiles["test_charter"] = profile

        with (
            patch.dict(
                sys.modules,
                {
                    "immigration.charter": mock_charter_mod,
                    "factory.lifecycle": mock_lifecycle_mod,
                },
            ),
            patch.object(
                engine, "_spawn_ollama_agent", new_callable=AsyncMock, return_value="test result"
            ),
        ):
            result = _run(engine.run_swarm("test_charter", task_context, timeout=5))

        assert "charter_prompt" in task_context
        assert "FACTORY SPECIALIST" in task_context["charter_prompt"]


# =============================================================================
# Test: Lifecycle Integration
# =============================================================================


class TestLifecycleIntegration:
    def test_run_swarm_with_lifecycle_calls_record_completion(self):
        from immigration.swarm_engine import run_swarm_with_lifecycle_async

        mock_lifecycle = MagicMock()
        mock_ctx = MagicMock()
        mock_lifecycle.prepare_spawn.return_value = mock_ctx

        mock_lifecycle_mod = MagicMock()
        mock_lifecycle_mod.LifecycleOrchestrator.return_value = mock_lifecycle

        task_context = {"prompt": "test", "building": "factory", "ticket_id": "TKT-1"}

        mock_agent = MagicMock()
        mock_agent.status = AgentStatus.COMPLETED
        mock_agent.agent_id = "agent-1"
        mock_agent.result = "Test result"
        mock_agent.error = None
        mock_agent.duration_seconds = 5.0
        mock_agent.role = "test"
        mock_agent.provider = "claude"
        mock_agent.model = "sonnet"

        mock_result = MagicMock()
        mock_result.agents = [mock_agent]
        mock_result.swarm_id = "swarm-test"

        with (
            patch(
                "immigration.swarm_engine.run_swarm_async",
                new_callable=AsyncMock,
                return_value=mock_result,
            ),
            patch.dict(sys.modules, {"factory.lifecycle": mock_lifecycle_mod}),
        ):
            result = _run(run_swarm_with_lifecycle_async("test", task_context))

        mock_lifecycle.prepare_spawn.assert_called_once()
        mock_lifecycle.record_completion.assert_called_once()


# =============================================================================
# Test: Provider Routing
# =============================================================================


class TestProviderRouting:
    def test_claude_native_routes_correctly(self, engine, task_context):
        native_agent = SwarmAgent(
            agent_id="route-test",
            provider="claude-native",
            model="sonnet",
            mode_id=43,
            role="test",
            focus="test",
        )

        with patch.object(
            engine,
            "_spawn_claude_native_agent",
            new_callable=AsyncMock,
            return_value="native result",
        ):
            result = _run(engine.spawn_agent(native_agent, task_context, timeout=30))

        assert result.status == AgentStatus.COMPLETED
        assert result.result == "native result"
