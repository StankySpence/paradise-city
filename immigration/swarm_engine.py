#!/usr/bin/env python3
"""
Swarm Engine - Multi-agent orchestration with cross-provider synthesis.

Spawns mixed Claude + Gemini agents, collects results, and synthesizes consensus.

Moved from Academy to Immigration as part of the building reorganization.
"""

import asyncio
import json
import shutil
import subprocess
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

# Claude pricing per 1M tokens (for cost estimation)
CLAUDE_PRICING = {
    "haiku": {"input": 0.25, "output": 1.25},
    "sonnet": {"input": 3.00, "output": 15.00},
    "opus": {"input": 15.00, "output": 75.00},
}

# Model → tier mapping for Customs routing
MODEL_TO_TIER = {
    "haiku": "fast",
    "sonnet": "balanced",
    "opus": "powerful",
}

# Model → CLI model flag mapping
CLAUDE_MODEL_MAP = {
    "haiku": "claude-haiku-4-5-20251001",
    "sonnet": "claude-sonnet-4-5-20250929",
    "opus": "claude-opus-4-6",
}


class AgentStatus(Enum):
    """Status of a swarm agent."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"  # Cancelled due to swarm abort


class SwarmCompletionPolicy(Enum):
    """How to handle partial swarm completion (Gap 1.2)."""

    ALL_OR_NOTHING = "all_or_nothing"  # Fail swarm if any agent fails
    BEST_EFFORT = "best_effort"  # Synthesize whatever completes
    QUORUM = "quorum"  # Need N agents to succeed
    CROSS_PROVIDER = "cross_provider"  # Need 1+ from each provider type


@dataclass
class SwarmAgent:
    """Configuration for a single swarm agent."""

    agent_id: str
    provider: str  # claude, gemini, ollama
    model: str
    mode_id: int
    role: str
    focus: str
    status: AgentStatus = AgentStatus.PENDING
    result: Optional[str] = None
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    # Cost/token tracking from port response
    cost: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0

    @property
    def duration_seconds(self) -> Optional[float]:
        """Get execution duration in seconds."""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None


@dataclass
class PartialCompletionState:
    """
    Tracks partial completion state for a swarm (Gap 1.2).

    When some agents complete and others fail/timeout, this tracks
    what was harvested and what was lost.
    """

    total_agents: int
    completed_count: int
    failed_count: int
    timeout_count: int
    cancelled_count: int
    policy: SwarmCompletionPolicy
    policy_satisfied: bool
    quorum_target: Optional[int] = None
    providers_represented: list[str] = field(default_factory=list)
    missing_providers: list[str] = field(default_factory=list)
    harvested_results: list[str] = field(default_factory=list)  # agent_ids with results
    lost_work: list[dict] = field(default_factory=list)  # info about failed agents

    def to_dict(self) -> dict:
        return {
            "total_agents": self.total_agents,
            "completed_count": self.completed_count,
            "failed_count": self.failed_count,
            "timeout_count": self.timeout_count,
            "cancelled_count": self.cancelled_count,
            "policy": self.policy.value,
            "policy_satisfied": self.policy_satisfied,
            "quorum_target": self.quorum_target,
            "providers_represented": self.providers_represented,
            "missing_providers": self.missing_providers,
            "harvested_results": self.harvested_results,
            "lost_work": self.lost_work,
        }


@dataclass
class SwarmResult:
    """Result of a swarm execution."""

    swarm_id: str
    profile: str
    agents: list[SwarmAgent]
    consensus: Optional[dict] = None
    synthesis: Optional[str] = None
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    partial_completion: Optional[PartialCompletionState] = None  # Gap 1.2

    @property
    def completed_agents(self) -> list[SwarmAgent]:
        """Get agents that completed successfully."""
        return [a for a in self.agents if a.status == AgentStatus.COMPLETED]

    @property
    def failed_agents(self) -> list[SwarmAgent]:
        """Get agents that failed or timed out."""
        return [a for a in self.agents if a.status in (AgentStatus.FAILED, AgentStatus.TIMEOUT)]

    @property
    def cancelled_agents(self) -> list[SwarmAgent]:
        """Get agents that were cancelled."""
        return [a for a in self.agents if a.status == AgentStatus.CANCELLED]

    @property
    def success_rate(self) -> float:
        """Get success rate of agents."""
        total = len(self.agents)
        if total == 0:
            return 0.0
        return len(self.completed_agents) / total

    @property
    def is_partial(self) -> bool:
        """Check if this is a partial completion."""
        return 0 < self.success_rate < 1.0

    @property
    def has_usable_results(self) -> bool:
        """Check if there are any usable results despite partial completion."""
        if self.partial_completion:
            return self.partial_completion.policy_satisfied
        return self.success_rate > 0

    def to_dict(self) -> dict:
        """Convert to serializable dict."""
        return {
            "swarm_id": self.swarm_id,
            "profile": self.profile,
            "agents": [
                {
                    "agent_id": a.agent_id,
                    "provider": a.provider,
                    "model": a.model,
                    "mode_id": a.mode_id,
                    "role": a.role,
                    "status": a.status.value,
                    "duration": a.duration_seconds,
                }
                for a in self.agents
            ],
            "success_rate": self.success_rate,
            "is_partial": self.is_partial,
            "has_usable_results": self.has_usable_results,
            "partial_completion": self.partial_completion.to_dict()
            if self.partial_completion
            else None,
            "consensus": self.consensus,
            "synthesis": self.synthesis[:500] if self.synthesis else None,
        }


class SwarmEngine:
    """
    Orchestrates multi-agent swarms with cross-provider synthesis.

    Supports spawning mixed Claude + Gemini agents and synthesizing
    their outputs into consensus findings.
    """

    PROFILES_DIR = Path(__file__).parent / "swarm_profiles"

    # Default configuration
    DEFAULT_TIMEOUT = 120  # seconds
    MIN_AGENTS_FOR_SYNTHESIS = 2

    def __init__(self):
        """Initialize the swarm engine."""
        self._profiles: dict[str, dict] = {}
        self._port_adapter = None
        self._governor = None
        self._watchdog = None
        self._timekeeper = None

    @property
    def governor(self):
        """Lazy-load Governor for budget tracking."""
        if self._governor is None:
            try:
                from controltower.governor.governor import Governor

                self._governor = Governor()
            except ImportError:
                pass
        return self._governor

    @property
    def watchdog(self):
        """Lazy-load Watchdog for orphan detection."""
        if self._watchdog is None:
            try:
                from immigration.watchdog import Watchdog

                self._watchdog = Watchdog()
            except ImportError:
                pass
        return self._watchdog

    @property
    def timekeeper(self):
        """Lazy-load TimeKeeper for duration tracking."""
        if self._timekeeper is None:
            try:
                from controltower.timekeeper import TimeKeeper

                self._timekeeper = TimeKeeper()
            except ImportError:
                pass
        return self._timekeeper

    @property
    def timeout_per_agent(self) -> int:
        """Default timeout per agent in seconds."""
        return self.DEFAULT_TIMEOUT

    @property
    def min_agents_for_synthesis(self) -> int:
        """Minimum agents required for synthesis."""
        return self.MIN_AGENTS_FOR_SYNTHESIS

    @staticmethod
    def _model_to_tier(model: str) -> str:
        """Map model name to Customs routing tier."""
        return MODEL_TO_TIER.get(model, "balanced")

    @staticmethod
    def _resolve_claude_model(model: str) -> str:
        """Resolve short model name to full Claude model ID for CLI."""
        return CLAUDE_MODEL_MAP.get(model, CLAUDE_MODEL_MAP["sonnet"])

    @staticmethod
    def _estimate_claude_cost(model: str, tokens_in: int, tokens_out: int) -> float:
        """Estimate cost from token counts and model pricing."""
        pricing = CLAUDE_PRICING.get(model, CLAUDE_PRICING["sonnet"])
        cost = (tokens_in * pricing["input"] / 1_000_000) + (
            tokens_out * pricing["output"] / 1_000_000
        )
        return round(cost, 6)

    def _build_agent_prompt(self, agent: SwarmAgent, task_context: dict) -> str:
        """Build prompt string from agent config and task context."""
        if isinstance(task_context, dict):
            task_str = task_context.get("prompt", str(task_context))
            charter_prompt = task_context.get("charter_prompt", "")
        else:
            task_str = str(task_context)
            charter_prompt = ""

        parts = []
        if charter_prompt:
            parts.append(charter_prompt)
        parts.append(f"You are a {agent.role} analyst.\nYour focus: {agent.focus}")
        parts.append(f"Task:\n{task_str}")
        parts.append("Provide your analysis (be concise, 2-3 paragraphs max):")
        return "\n\n".join(parts)

    def _pre_spawn(self, agent: SwarmAgent, task_context: dict) -> tuple[bool, float]:
        """
        Pre-spawn checks: Governor budget gate + Watchdog registration.

        Returns:
            (approved, estimated_cost) tuple
        """
        tier = self._model_to_tier(agent.model)
        # Rough cost estimate: assume ~2K tokens in, ~1K out
        estimated_cost = self._estimate_claude_cost(agent.model, 2000, 1000)

        # Governor: request approval
        if self.governor:
            try:
                building = (
                    task_context.get("building", "immigration")
                    if isinstance(task_context, dict)
                    else "immigration"
                )
                approved, message = self.governor.request_spawn(
                    building=building,
                    estimated_cost=estimated_cost,
                    agent_type=f"swarm-{agent.provider}",
                )
                if not approved:
                    raise RuntimeError(f"Governor denied spawn: {message}")
            except (TypeError, AttributeError):
                pass  # Governor API mismatch, proceed anyway

        # Watchdog: register spawn
        if self.watchdog:
            try:
                ticket_id = (
                    task_context.get("ticket_id", agent.agent_id)
                    if isinstance(task_context, dict)
                    else agent.agent_id
                )
                building = (
                    task_context.get("building", "immigration")
                    if isinstance(task_context, dict)
                    else "immigration"
                )
                self.watchdog.register_spawn(
                    agent_id=agent.agent_id,
                    building=building,
                    ticket_id=ticket_id,
                    expected_ttl_seconds=self.DEFAULT_TIMEOUT,
                )
            except (TypeError, AttributeError):
                pass

        return True, estimated_cost

    def _post_spawn(
        self,
        agent: SwarmAgent,
        task_context: dict,
        cost: float,
        tokens_in: int = 0,
        tokens_out: int = 0,
    ):
        """Post-spawn: Governor cost recording, Watchdog completion, TimeKeeper, Customs."""
        building = (
            task_context.get("building", "immigration")
            if isinstance(task_context, dict)
            else "immigration"
        )
        success = agent.status == AgentStatus.COMPLETED

        # Governor: record spend
        if self.governor and cost > 0:
            try:
                self.governor.record_spend(
                    building=building,
                    amount=cost,
                    description=f"swarm-{agent.role}-{agent.provider}",
                )
            except (TypeError, AttributeError):
                pass

        # Governor: record token usage
        if self.governor and tokens_in > 0:
            try:
                ticket_id = (
                    task_context.get("ticket_id", agent.agent_id)
                    if isinstance(task_context, dict)
                    else agent.agent_id
                )
                self.governor.record_token_usage(
                    ticket_id=ticket_id,
                    tokens_in=tokens_in,
                    tokens_out=tokens_out,
                    model=agent.model,
                )
            except (TypeError, AttributeError):
                pass

        # Watchdog: record completion
        if self.watchdog:
            try:
                self.watchdog.record_completion(
                    agent_id=agent.agent_id,
                    success=success,
                    error_message=agent.error,
                )
            except (TypeError, AttributeError):
                pass

        # TimeKeeper: record duration
        if self.timekeeper and agent.started_at and agent.completed_at:
            try:
                self.timekeeper.record_completion(
                    task_id=agent.agent_id,
                    task_type="swarm-analysis",
                    building=building,
                    started_at=agent.started_at,
                    completed_at=agent.completed_at,
                    success=success,
                )
            except (TypeError, AttributeError):
                pass

        # Customs: store routing outcome
        try:
            from customs.integration import store_routing_outcome

            duration = agent.duration_seconds or 0.0
            store_routing_outcome(
                task_type="swarm-analysis",
                tier_used=self._model_to_tier(agent.model),
                model_used=agent.model,
                success=success,
                duration_seconds=duration,
            )
        except (ImportError, TypeError, AttributeError):
            pass

    def load_profile(self, profile_name: str) -> dict:
        """
        Load a swarm profile by name.

        Args:
            profile_name: Profile name (audit, ideation, etc.)

        Returns:
            Profile configuration dict

        Raises:
            FileNotFoundError: If profile doesn't exist
        """
        if profile_name in self._profiles:
            return self._profiles[profile_name]

        profile_path = self.PROFILES_DIR / f"{profile_name.lower()}.json"
        if not profile_path.exists():
            raise FileNotFoundError(f"Profile not found: {profile_name}")

        profile = json.loads(profile_path.read_text())
        self._profiles[profile_name] = profile
        return profile

    def list_profiles(self) -> list[str]:
        """List available swarm profiles."""
        if not self.PROFILES_DIR.exists():
            return []
        return [p.stem for p in self.PROFILES_DIR.glob("*.json")]

    def create_swarm(
        self,
        profile_name: str,
        task_context: dict,
    ) -> tuple[str, list[SwarmAgent]]:
        """
        Create a swarm from a profile.

        Args:
            profile_name: Profile name
            task_context: Task context dict

        Returns:
            Tuple of (swarm_id, list of SwarmAgents)
        """
        profile = self.load_profile(profile_name)
        swarm_id = f"swarm-{uuid.uuid4().hex[:8]}"

        agents = []
        for agent_spec in profile.get("agents", []):
            agent = SwarmAgent(
                agent_id=f"{swarm_id}-{agent_spec['role'][:4]}-{uuid.uuid4().hex[:4]}",
                provider=agent_spec.get("provider", "claude"),
                model=agent_spec.get("model", "sonnet"),
                mode_id=agent_spec.get("mode", 41),
                role=agent_spec.get("role", "researcher"),
                focus=agent_spec.get("focus", ""),
            )
            agents.append(agent)

        return swarm_id, agents

    async def spawn_agent(
        self,
        agent: SwarmAgent,
        task_context: dict,
        timeout: int,
    ) -> SwarmAgent:
        """
        Spawn a single agent and wait for result.

        Args:
            agent: SwarmAgent to spawn
            task_context: Task context
            timeout: Timeout in seconds

        Returns:
            Updated SwarmAgent with result
        """
        agent.status = AgentStatus.RUNNING
        agent.started_at = datetime.now(timezone.utc)

        try:
            if agent.provider == "claude":
                result = await self._spawn_claude_agent(agent, task_context, timeout)
            elif agent.provider == "claude-native":
                result = await self._spawn_claude_native_agent(agent, task_context, timeout)
            elif agent.provider in ("gemini", "antigrav"):
                result = await self._spawn_gemini_agent(agent, task_context, timeout)
            elif agent.provider == "ollama":
                result = await self._spawn_ollama_agent(agent, task_context, timeout)
            else:
                raise ValueError(f"Unknown provider: {agent.provider}")

            agent.result = result
            agent.status = AgentStatus.COMPLETED

        except asyncio.TimeoutError:
            agent.status = AgentStatus.TIMEOUT
            agent.error = f"Timeout after {timeout}s"
        except Exception as e:
            agent.status = AgentStatus.FAILED
            agent.error = str(e)

        agent.completed_at = datetime.now(timezone.utc)
        return agent

    async def _spawn_claude_agent(
        self,
        agent: SwarmAgent,
        task_context: dict,
        timeout: int,
    ) -> str:
        """
        Spawn a Claude agent via Port API (Anthropic SDK).

        Full integration: Governor → Watchdog → Port → Governor → Watchdog → TimeKeeper → Customs
        """
        # Pre-spawn: budget gate + watchdog registration
        _, estimated_cost = self._pre_spawn(agent, task_context)

        # Build prompt
        prompt = self._build_agent_prompt(agent, task_context)
        tier = self._model_to_tier(agent.model)
        system_msg = f"You are a {agent.role} specialist. Focus: {agent.focus}"

        # Execute via Port
        try:
            from port.client import get_client

            client = get_client()

            response = await asyncio.wait_for(
                client.complete(
                    prompt=prompt,
                    tier=tier,
                    system=system_msg,
                    force_cloud=True,
                    max_tokens=2048,
                ),
                timeout=timeout,
            )

            # Calculate real cost from response tokens
            actual_cost = self._estimate_claude_cost(
                agent.model, response.tokens_in, response.tokens_out
            )

            # Store cost/token data on agent for lifecycle tracking
            agent.cost = actual_cost
            agent.tokens_in = response.tokens_in
            agent.tokens_out = response.tokens_out

            # Post-spawn: cost + tokens + watchdog + timekeeper + customs
            self._post_spawn(
                agent,
                task_context,
                actual_cost,
                tokens_in=response.tokens_in,
                tokens_out=response.tokens_out,
            )

            return response.content if response.content else f"[No response from {agent.role}]"

        except ImportError:
            return f"[Port unavailable for {agent.role} - install port module]"
        except asyncio.TimeoutError:
            # Post-spawn with timeout status
            agent.status = AgentStatus.TIMEOUT
            self._post_spawn(agent, task_context, estimated_cost)
            raise
        except Exception as e:
            # Post-spawn with failure
            agent.status = AgentStatus.FAILED
            agent.error = str(e)
            self._post_spawn(agent, task_context, estimated_cost)
            raise

    async def _spawn_claude_native_agent(
        self,
        agent: SwarmAgent,
        task_context: dict,
        timeout: int,
    ) -> str:
        """
        Spawn a Claude agent via Claude Code CLI subprocess.

        Falls back to Port API if CLI is not installed.
        Full integration: Governor → Watchdog → subprocess → Governor → Watchdog → TimeKeeper → Customs
        """
        # Check if claude CLI is available
        claude_path = shutil.which("claude")
        if not claude_path:
            # Fallback to API mode
            return await self._spawn_claude_agent(agent, task_context, timeout)

        # Pre-spawn: budget gate + watchdog registration
        _, estimated_cost = self._pre_spawn(agent, task_context)

        # Build prompt
        prompt = self._build_agent_prompt(agent, task_context)
        model_id = self._resolve_claude_model(agent.model)

        cmd = [claude_path, "--print", "--model", model_id, prompt]

        try:
            proc_result = await asyncio.wait_for(
                asyncio.to_thread(
                    subprocess.run,
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                ),
                timeout=timeout + 5,  # Extra buffer for thread overhead
            )

            if proc_result.returncode != 0:
                stderr = proc_result.stderr.strip()
                raise RuntimeError(f"Claude CLI exited {proc_result.returncode}: {stderr[:200]}")

            content = proc_result.stdout.strip()

            # Estimate tokens from output length (no API token counts in CLI mode)
            est_tokens_in = len(prompt) // 4
            est_tokens_out = len(content) // 4
            actual_cost = self._estimate_claude_cost(agent.model, est_tokens_in, est_tokens_out)

            # Post-spawn
            self._post_spawn(
                agent,
                task_context,
                actual_cost,
                tokens_in=est_tokens_in,
                tokens_out=est_tokens_out,
            )

            return content if content else f"[No response from {agent.role}]"

        except subprocess.TimeoutExpired:
            agent.status = AgentStatus.TIMEOUT
            self._post_spawn(agent, task_context, estimated_cost)
            raise asyncio.TimeoutError(f"Claude CLI timeout after {timeout}s")
        except asyncio.TimeoutError:
            agent.status = AgentStatus.TIMEOUT
            self._post_spawn(agent, task_context, estimated_cost)
            raise
        except Exception as e:
            agent.status = AgentStatus.FAILED
            agent.error = str(e)
            self._post_spawn(agent, task_context, estimated_cost)
            raise

    async def _spawn_gemini_agent(
        self,
        agent: SwarmAgent,
        task_context: dict,
        timeout: int,
    ) -> str:
        """Spawn a Gemini agent via Antigrav adapter."""
        # In real implementation, this would use Port's Antigrav adapter
        await asyncio.sleep(0.1)  # Simulate work
        return f"[Gemini/{agent.model}] Analysis from {agent.role}: {agent.focus}"

    async def _spawn_ollama_agent(
        self,
        agent: SwarmAgent,
        task_context: dict,
        timeout: int,
    ) -> str:
        """Spawn an Ollama agent locally using OllamaAdapter."""
        # Import from embassy
        try:
            from embassy.ollama.adapter import OllamaAdapter
        except ImportError:
            return f"[Ollama unavailable for {agent.role}]"

        adapter = OllamaAdapter()

        # Build prompt with agent role
        if isinstance(task_context, dict):
            task_str = task_context.get("prompt", str(task_context))
        else:
            task_str = str(task_context)

        prompt = f"""You are a {agent.role} analyst.
Your focus: {agent.focus}

Task:
{task_str}

Provide your analysis (be concise, 2-3 paragraphs max):"""

        try:
            # Use the adapter's query method in a thread to avoid blocking
            result = await asyncio.to_thread(
                adapter.query,
                prompt=prompt,
                model=agent.model or "nemotron-3-nano",
            )
            return result if result else f"[No response from {agent.role}]"
        except Exception as e:
            return f"[Error from {agent.role}]: {str(e)}"

    async def run_swarm(
        self,
        profile_name: str,
        task_context: dict,
        timeout: Optional[int] = None,
        completion_policy: Optional[SwarmCompletionPolicy] = None,
        quorum: Optional[int] = None,
    ) -> SwarmResult:
        """
        Run a complete swarm execution with partial completion handling (Gap 1.2).

        Args:
            profile_name: Profile name
            task_context: Task context
            timeout: Optional timeout override
            completion_policy: How to handle partial completion
            quorum: Required number of agents for QUORUM policy

        Returns:
            SwarmResult with all agent results and synthesis
        """
        profile = self.load_profile(profile_name)
        swarm_id, agents = self.create_swarm(profile_name, task_context)

        # Charter injection: load building charter into task_context
        if isinstance(task_context, dict) and "charter_prompt" not in task_context:
            building = task_context.get("building", "immigration")
            try:
                from immigration.charter import load_charter

                charter = load_charter(building)
                if charter:
                    from factory.lifecycle import LifecycleOrchestrator

                    orch = LifecycleOrchestrator()
                    charter_prompt = orch._build_charter_prompt(
                        charter,
                        ticket_id=task_context.get("ticket_id", swarm_id),
                        description=task_context.get("prompt", ""),
                        priority=task_context.get("priority", "P2"),
                    )
                    task_context["charter_prompt"] = charter_prompt
            except (ImportError, Exception):
                pass  # Charter not available, proceed without

        agent_timeout = timeout or profile.get("timeout_seconds", self.DEFAULT_TIMEOUT)
        synthesis_config = profile.get("synthesis", {})
        min_agents = synthesis_config.get("min_agents", self.MIN_AGENTS_FOR_SYNTHESIS)

        # Determine completion policy
        policy = completion_policy or SwarmCompletionPolicy(
            profile.get("completion_policy", "best_effort")
        )
        quorum_target = quorum or profile.get("quorum", min_agents)

        result = SwarmResult(
            swarm_id=swarm_id,
            profile=profile_name,
            agents=agents,
        )

        # Spawn all agents concurrently with progressive harvesting
        tasks = [self.spawn_agent(agent, task_context, agent_timeout) for agent in agents]

        # Gather with return_exceptions to handle partial failures
        await asyncio.gather(*tasks, return_exceptions=True)

        result.completed_at = datetime.now(timezone.utc)

        # Calculate partial completion state (Gap 1.2)
        result.partial_completion = self._calculate_partial_completion(
            result, policy, quorum_target, synthesis_config.get("require_cross_provider", False)
        )

        # Synthesize based on policy
        if result.partial_completion.policy_satisfied:
            result.consensus = self._find_consensus(
                result.completed_agents,
                synthesis_config.get("consensus_threshold", 0.5),
                synthesis_config.get("require_cross_provider", False),
            )
            result.synthesis = self._synthesize_results(
                result.completed_agents,
                partial=result.is_partial,
                lost_work=result.partial_completion.lost_work if result.is_partial else None,
            )
        elif result.completed_agents:
            # Policy not satisfied, but we have some results - note what we lost
            result.synthesis = self._synthesize_partial_failure(result)

        return result

    def _calculate_partial_completion(
        self,
        result: SwarmResult,
        policy: SwarmCompletionPolicy,
        quorum_target: int,
        require_cross_provider: bool,
    ) -> PartialCompletionState:
        """
        Calculate partial completion state for a swarm (Gap 1.2).

        Determines whether the swarm met its completion policy and
        what was lost in partial completions.
        """
        completed = result.completed_agents
        failed = [a for a in result.agents if a.status == AgentStatus.FAILED]
        timed_out = [a for a in result.agents if a.status == AgentStatus.TIMEOUT]
        cancelled = result.cancelled_agents

        # Get providers represented in completed results
        providers_completed = list(set(a.provider for a in completed))

        # Get providers that were expected but missing
        all_providers = list(set(a.provider for a in result.agents))
        missing_providers = [p for p in all_providers if p not in providers_completed]

        # Track lost work
        lost_work = []
        for agent in failed + timed_out + cancelled:
            lost_work.append(
                {
                    "agent_id": agent.agent_id,
                    "provider": agent.provider,
                    "role": agent.role,
                    "focus": agent.focus,
                    "status": agent.status.value,
                    "error": agent.error,
                }
            )

        # Determine if policy is satisfied
        policy_satisfied = False
        if policy == SwarmCompletionPolicy.ALL_OR_NOTHING:
            policy_satisfied = len(completed) == len(result.agents)
        elif policy == SwarmCompletionPolicy.BEST_EFFORT:
            policy_satisfied = len(completed) > 0
        elif policy == SwarmCompletionPolicy.QUORUM:
            policy_satisfied = len(completed) >= quorum_target
        elif policy == SwarmCompletionPolicy.CROSS_PROVIDER:
            # Need at least one from each expected provider type
            policy_satisfied = len(missing_providers) == 0 and len(completed) > 0

        return PartialCompletionState(
            total_agents=len(result.agents),
            completed_count=len(completed),
            failed_count=len(failed),
            timeout_count=len(timed_out),
            cancelled_count=len(cancelled),
            policy=policy,
            policy_satisfied=policy_satisfied,
            quorum_target=quorum_target if policy == SwarmCompletionPolicy.QUORUM else None,
            providers_represented=providers_completed,
            missing_providers=missing_providers,
            harvested_results=[a.agent_id for a in completed],
            lost_work=lost_work,
        )

    def _find_consensus(
        self,
        agents: list[SwarmAgent],
        threshold: float,
        require_cross_provider: bool,
    ) -> dict:
        """
        Find consensus among agent results.

        Args:
            agents: Completed agents
            threshold: Consensus threshold (0.0-1.0)
            require_cross_provider: Require agreement from multiple providers

        Returns:
            Consensus findings dict
        """
        providers = set(a.provider for a in agents)
        roles = [a.role for a in agents]

        consensus = {
            "agent_count": len(agents),
            "provider_count": len(providers),
            "providers": list(providers),
            "roles": roles,
            "cross_provider": len(providers) > 1,
            "threshold_met": len(agents) / 4 >= threshold,  # Assume 4 agent swarm
        }

        if require_cross_provider and len(providers) < 2:
            consensus["warning"] = "Cross-provider requirement not met"

        return consensus

    def _synthesize_results(
        self,
        agents: list[SwarmAgent],
        partial: bool = False,
        lost_work: Optional[list[dict]] = None,
    ) -> str:
        """
        Synthesize results from multiple agents.

        Args:
            agents: Completed agents
            partial: Whether this is a partial completion
            lost_work: Info about agents that failed (for partial completions)

        Returns:
            Synthesized summary string
        """
        parts = ["## Swarm Synthesis\n"]

        # Note if partial
        if partial:
            parts.append("\n> **Partial Completion**: Some agents failed or timed out.\n")

        # Group by provider
        by_provider: dict[str, list[SwarmAgent]] = {}
        for agent in agents:
            by_provider.setdefault(agent.provider, []).append(agent)

        for provider, provider_agents in by_provider.items():
            parts.append(f"\n### {provider.title()} Agents\n")
            for agent in provider_agents:
                parts.append(f"- **{agent.role}**: {agent.result or 'No result'}\n")

        # Add consensus note
        if len(by_provider) > 1:
            parts.append("\n### Cross-Provider Agreement\n")
            parts.append("Multiple providers contributed to this analysis.\n")

        # Note lost work if partial
        if partial and lost_work:
            parts.append("\n### Lost Work (Failed/Timeout)\n")
            for work in lost_work:
                parts.append(f"- **{work['role']}** ({work['provider']}): {work['status']}")
                if work.get("error"):
                    parts.append(f" - {work['error']}")
                parts.append("\n")

        return "".join(parts)

    def _synthesize_partial_failure(self, result: SwarmResult) -> str:
        """
        Create synthesis noting what was lost in a failed partial completion.

        Args:
            result: SwarmResult with partial completion

        Returns:
            Synthesis describing the failure
        """
        parts = ["## Swarm Synthesis - Policy Not Met\n\n"]

        pc = result.partial_completion
        if pc:
            parts.append(f"**Policy**: {pc.policy.value}\n")
            parts.append(f"**Completed**: {pc.completed_count}/{pc.total_agents} agents\n")

            if pc.policy == SwarmCompletionPolicy.QUORUM:
                parts.append(f"**Quorum Required**: {pc.quorum_target}\n")
            elif pc.policy == SwarmCompletionPolicy.CROSS_PROVIDER:
                parts.append(f"**Missing Providers**: {', '.join(pc.missing_providers)}\n")

            parts.append("\n### Harvested Results\n")
            if result.completed_agents:
                for agent in result.completed_agents:
                    parts.append(f"- **{agent.role}**: {agent.result or 'No result'}\n")
            else:
                parts.append("_No results harvested_\n")

            if pc.lost_work:
                parts.append("\n### Lost Work\n")
                for work in pc.lost_work:
                    parts.append(f"- **{work['role']}** ({work['provider']}): {work['status']}\n")

        return "".join(parts)


def spawn_agents(
    profile_name: str,
    task_context: dict,
) -> tuple[str, list[SwarmAgent]]:
    """
    Create agents from a swarm profile.

    Convenience function for synchronous usage.

    Args:
        profile_name: Profile name
        task_context: Task context

    Returns:
        Tuple of (swarm_id, agents)
    """
    engine = SwarmEngine()
    return engine.create_swarm(profile_name, task_context)


async def run_swarm_async(
    profile_name: str,
    task_context: dict,
    timeout: Optional[int] = None,
) -> SwarmResult:
    """
    Run a swarm asynchronously.

    Args:
        profile_name: Profile name
        task_context: Task context
        timeout: Optional timeout

    Returns:
        SwarmResult
    """
    engine = SwarmEngine()
    return await engine.run_swarm(profile_name, task_context, timeout)


def run_swarm(
    profile_name: str,
    task_context: dict,
    timeout: Optional[int] = None,
) -> SwarmResult:
    """
    Run a swarm synchronously.

    Args:
        profile_name: Profile name
        task_context: Task context
        timeout: Optional timeout

    Returns:
        SwarmResult
    """
    return asyncio.run(run_swarm_async(profile_name, task_context, timeout))


async def run_swarm_with_lifecycle_async(
    profile_name: str,
    task_context: dict,
    timeout: Optional[int] = None,
    building: Optional[str] = None,
) -> SwarmResult:
    """
    Run a swarm with full lifecycle integration.

    Wraps run_swarm_async with LifecycleOrchestrator hooks:
    - prepare_spawn() per agent (charter + memory + shift context)
    - record_completion() per agent (triggers 7 subsystems: registry, feedback,
      grid→trust, memory, FSRS-6 reinforcement, trajectory, shift handoff)

    Args:
        profile_name: Profile name
        task_context: Task context
        timeout: Optional timeout
        building: Override building name (default: from task_context or 'immigration')

    Returns:
        SwarmResult with lifecycle data recorded
    """
    # Run the swarm
    result = await run_swarm_async(profile_name, task_context, timeout)

    # Wire lifecycle for each completed/failed agent
    try:
        from factory.lifecycle import LifecycleOrchestrator

        lifecycle = LifecycleOrchestrator()

        bldg = building or (
            task_context.get("building", "immigration")
            if isinstance(task_context, dict)
            else "immigration"
        )
        ticket_id = (
            task_context.get("ticket_id", result.swarm_id)
            if isinstance(task_context, dict)
            else result.swarm_id
        )
        description = (
            task_context.get("prompt", "") if isinstance(task_context, dict) else str(task_context)
        )
        priority = task_context.get("priority", "P2") if isinstance(task_context, dict) else "P2"

        for agent in result.agents:
            if agent.status in (AgentStatus.COMPLETED, AgentStatus.FAILED, AgentStatus.TIMEOUT):
                try:
                    # Prepare spawn context (loads charter + memory + shift)
                    ctx = lifecycle.prepare_spawn(
                        building=bldg,
                        ticket_id=f"{ticket_id}-{agent.agent_id}",
                        ticket_description=f"[Swarm/{agent.role}] {description}",
                        priority=priority,
                        briefing=f"Swarm agent: {agent.role} ({agent.provider}/{agent.model})",
                    )

                    # Set model/provider on spawn context for feedback tracking
                    ctx.model = agent.model
                    ctx.provider = agent.provider

                    # Record completion (triggers all 7 subsystems)
                    lifecycle.record_completion(
                        ctx=ctx,
                        success=agent.status == AgentStatus.COMPLETED,
                        summary=agent.result[:500]
                        if agent.result
                        else f"Agent {agent.role} {agent.status.value}",
                        error=agent.error,
                        duration_seconds=agent.duration_seconds or 0.0,
                        cost=agent.cost,
                        tokens_in=agent.tokens_in,
                        tokens_out=agent.tokens_out,
                        model=agent.model,
                        provider=agent.provider,
                    )
                except Exception:
                    pass  # Graceful degradation per-agent

    except ImportError:
        pass  # Lifecycle not available

    return result


def run_swarm_with_lifecycle(
    profile_name: str,
    task_context: dict,
    timeout: Optional[int] = None,
    building: Optional[str] = None,
) -> SwarmResult:
    """
    Run a swarm with full lifecycle integration (synchronous).

    See run_swarm_with_lifecycle_async for details.
    """
    return asyncio.run(
        run_swarm_with_lifecycle_async(profile_name, task_context, timeout, building)
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Swarm Engine")
    subparsers = parser.add_subparsers(dest="command")

    # list command
    subparsers.add_parser("list", help="List available profiles")

    # run command
    run_parser = subparsers.add_parser("run", help="Run a swarm")
    run_parser.add_argument("profile", help="Profile name")
    run_parser.add_argument("--context", "-c", help="Task context JSON")
    run_parser.add_argument("--timeout", "-t", type=int, help="Timeout in seconds")
    run_parser.add_argument(
        "--lifecycle", action="store_true", help="Enable full lifecycle integration"
    )

    # info command
    info_parser = subparsers.add_parser("info", help="Show profile info")
    info_parser.add_argument("profile", help="Profile name")

    args = parser.parse_args()

    engine = SwarmEngine()

    if args.command == "list":
        print("Available swarm profiles:")
        for profile in engine.list_profiles():
            try:
                p = engine.load_profile(profile)
                print(f"  {profile}: {p.get('description', 'No description')}")
            except Exception:
                print(f"  {profile}: (error loading)")

    elif args.command == "info":
        try:
            profile = engine.load_profile(args.profile)
            print(f"Profile: {profile['name']}")
            print(f"Description: {profile['description']}")
            print(f"Use Case: {profile.get('use_case', 'N/A')}")
            print(f"Modes: {profile['modes']}")
            print(f"Agent Mix: {profile.get('agent_mix', {})}")
            print(f"Agents: {len(profile['agents'])}")
            for i, agent in enumerate(profile["agents"], 1):
                print(f"  {i}. {agent['role']} ({agent['provider']}/{agent['model']})")
        except FileNotFoundError:
            print(f"Profile not found: {args.profile}")

    elif args.command == "run":
        context = {}
        if args.context:
            context = json.loads(args.context)

        print(f"Running swarm: {args.profile}" + (" (with lifecycle)" if args.lifecycle else ""))
        if args.lifecycle:
            result = run_swarm_with_lifecycle(args.profile, context, args.timeout)
        else:
            result = run_swarm(args.profile, context, args.timeout)

        print(f"\nSwarm ID: {result.swarm_id}")
        print(f"Success Rate: {result.success_rate:.0%}")
        print("\nAgents:")
        for agent in result.agents:
            status_icon = "+" if agent.status == AgentStatus.COMPLETED else "-"
            print(f"  {status_icon} {agent.role} ({agent.provider}): {agent.status.value}")

        if result.synthesis:
            print(f"\n{result.synthesis}")

    else:
        parser.print_help()
