#!/usr/bin/env python3
"""
Swarm Engine - Multi-agent orchestration with cross-provider synthesis.

Spawns mixed Claude + Gemini agents, collects results, and synthesizes consensus.
"""

import asyncio
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional


class AgentStatus(Enum):
    """Status of a swarm agent."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"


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

    @property
    def duration_seconds(self) -> Optional[float]:
        """Get execution duration in seconds."""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None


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

    @property
    def completed_agents(self) -> list[SwarmAgent]:
        """Get agents that completed successfully."""
        return [a for a in self.agents if a.status == AgentStatus.COMPLETED]

    @property
    def failed_agents(self) -> list[SwarmAgent]:
        """Get agents that failed or timed out."""
        return [a for a in self.agents if a.status in (AgentStatus.FAILED, AgentStatus.TIMEOUT)]

    @property
    def success_rate(self) -> float:
        """Get success rate of agents."""
        total = len(self.agents)
        if total == 0:
            return 0.0
        return len(self.completed_agents) / total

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

    @property
    def timeout_per_agent(self) -> int:
        """Default timeout per agent in seconds."""
        return self.DEFAULT_TIMEOUT

    @property
    def min_agents_for_synthesis(self) -> int:
        """Minimum agents required for synthesis."""
        return self.MIN_AGENTS_FOR_SYNTHESIS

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
        """Spawn a Claude agent via Task tool."""
        # In real implementation, this would use Claude Code Task tool
        # For now, return a placeholder
        await asyncio.sleep(0.1)  # Simulate work
        return f"[Claude/{agent.model}] Analysis from {agent.role}: {agent.focus}"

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
        """Spawn an Ollama agent locally."""
        # In real implementation, this would use Port's Ollama adapter
        await asyncio.sleep(0.1)  # Simulate work
        return f"[Ollama/{agent.model}] Analysis from {agent.role}: {agent.focus}"

    async def run_swarm(
        self,
        profile_name: str,
        task_context: dict,
        timeout: Optional[int] = None,
    ) -> SwarmResult:
        """
        Run a complete swarm execution.

        Args:
            profile_name: Profile name
            task_context: Task context
            timeout: Optional timeout override

        Returns:
            SwarmResult with all agent results and synthesis
        """
        profile = self.load_profile(profile_name)
        swarm_id, agents = self.create_swarm(profile_name, task_context)

        agent_timeout = timeout or profile.get("timeout_seconds", self.DEFAULT_TIMEOUT)
        synthesis_config = profile.get("synthesis", {})
        min_agents = synthesis_config.get("min_agents", self.MIN_AGENTS_FOR_SYNTHESIS)

        result = SwarmResult(
            swarm_id=swarm_id,
            profile=profile_name,
            agents=agents,
        )

        # Spawn all agents concurrently
        tasks = [
            self.spawn_agent(agent, task_context, agent_timeout)
            for agent in agents
        ]

        await asyncio.gather(*tasks, return_exceptions=True)

        result.completed_at = datetime.now(timezone.utc)

        # Synthesize if enough agents completed
        if len(result.completed_agents) >= min_agents:
            result.consensus = self._find_consensus(
                result.completed_agents,
                synthesis_config.get("consensus_threshold", 0.5),
                synthesis_config.get("require_cross_provider", False),
            )
            result.synthesis = self._synthesize_results(result.completed_agents)

        return result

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

    def _synthesize_results(self, agents: list[SwarmAgent]) -> str:
        """
        Synthesize results from multiple agents.

        Args:
            agents: Completed agents

        Returns:
            Synthesized summary string
        """
        parts = ["## Swarm Synthesis\n"]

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

        print(f"Running swarm: {args.profile}")
        result = run_swarm(args.profile, context, args.timeout)

        print(f"\nSwarm ID: {result.swarm_id}")
        print(f"Success Rate: {result.success_rate:.0%}")
        print(f"\nAgents:")
        for agent in result.agents:
            status_icon = "✓" if agent.status == AgentStatus.COMPLETED else "✗"
            print(f"  {status_icon} {agent.role} ({agent.provider}): {agent.status.value}")

        if result.synthesis:
            print(f"\n{result.synthesis}")

    else:
        parser.print_help()
