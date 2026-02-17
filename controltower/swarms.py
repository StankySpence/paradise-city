#!/usr/bin/env python3
"""
Paradise City Swarm Launcher

Launch multi-agent reasoning swarms with different perspectives.

Usage:
    python swarms.py launch AUDIT --input '{"target": "paradise-city/factory"}'
    python swarms.py status --swarm SWARM-001
    python swarms.py list
    python swarms.py list --status running
    python swarms.py aggregate --swarm SWARM-001
    python swarms.py profiles  # List available profiles
"""

import argparse
import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional

# Paths
PARADISE_RUNTIME = Path.home() / ".autonomous" / "paradise-city"
CONTROLTOWER_RUNTIME = PARADISE_RUNTIME / "controltower"
SWARMS_DIR = CONTROLTOWER_RUNTIME / "swarms"
PROFILES_DIR = Path(__file__).parent / "swarms" / "profiles"
SESSIONS_DIR = SWARMS_DIR / "sessions"
HISTORY_DIR = SWARMS_DIR / "history"


class SwarmStatus(Enum):
    PREPARING = "preparing"
    RUNNING = "running"
    AGGREGATING = "aggregating"
    COMPLETE = "complete"
    FAILED = "failed"


@dataclass
class SwarmAgent:
    """A single agent within a swarm."""

    agent_id: str
    mode_id: int
    agent_type: str
    status: str  # pending, running, complete, failed
    result: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Swarm:
    """A multi-agent reasoning swarm."""

    swarm_id: str
    profile: str
    input_context: dict
    agents: list[SwarmAgent]
    status: SwarmStatus
    synthesis: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["status"] = self.status.value
        d["agents"] = [a.to_dict() for a in self.agents]
        d["created_at"] = self.created_at.isoformat() if self.created_at else None
        d["completed_at"] = self.completed_at.isoformat() if self.completed_at else None
        return d


@dataclass
class SwarmProfile:
    """Configuration for a swarm profile."""

    name: str
    description: str
    modes: list[int]
    agent_types: list[str]
    synthesis_prompt: str

    def to_dict(self) -> dict:
        return asdict(self)


class AgentBuilder:
    """Builds agents with specific reasoning modes."""

    def build(self, mode_id: int, agent_type: str, swarm_id: str) -> SwarmAgent:
        """Build a swarm agent with the specified mode."""
        agent_id = f"{swarm_id}-{agent_type}-{mode_id}"
        return SwarmAgent(
            agent_id=agent_id,
            mode_id=mode_id,
            agent_type=agent_type,
            status="pending",
            result=None,
        )


class SwarmLauncher:
    """Launches and manages multi-agent reasoning swarms."""

    def __init__(self):
        self.profiles = self._load_profiles()
        self.agent_builder = AgentBuilder()
        self._ensure_directories()

    def _ensure_directories(self):
        """Ensure runtime directories exist."""
        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
        HISTORY_DIR.mkdir(parents=True, exist_ok=True)

    def _load_profiles(self) -> dict[str, SwarmProfile]:
        """Load all swarm profiles from JSON files."""
        profiles = {}

        if not PROFILES_DIR.exists():
            return profiles

        for f in PROFILES_DIR.glob("*.json"):
            try:
                data = json.loads(f.read_text())
                profile = SwarmProfile(
                    name=data["name"],
                    description=data["description"],
                    modes=data["modes"],
                    agent_types=data["agent_types"],
                    synthesis_prompt=data["synthesis_prompt"],
                )
                profiles[profile.name.upper()] = profile
            except (json.JSONDecodeError, KeyError, OSError) as e:
                print(f"Warning: Failed to load profile {f.name}: {e}")

        return profiles

    def launch(self, profile: str, input_context: dict) -> str:
        """
        Launch a swarm.

        Args:
            profile: Profile name (AUDIT, IDEATION, etc.)
            input_context: Context dict to pass to agents

        Returns:
            swarm_id: Unique identifier for the swarm
        """
        profile_upper = profile.upper()
        if profile_upper not in self.profiles:
            raise ValueError(f"Unknown profile: {profile}. Available: {list(self.profiles.keys())}")

        config = self.profiles[profile_upper]

        # Generate swarm ID
        short_uuid = str(uuid.uuid4())[:8].upper()
        swarm_id = f"SWARM-{short_uuid}"

        # Build agents for each mode in the profile
        agents = []
        for mode_id, agent_type in zip(config.modes, config.agent_types, strict=False):
            agent = self.agent_builder.build(mode_id, agent_type, swarm_id)
            agents.append(agent)

        # Create swarm record
        swarm = Swarm(
            swarm_id=swarm_id,
            profile=profile_upper,
            input_context=input_context,
            agents=agents,
            status=SwarmStatus.PREPARING,
        )

        # Persist swarm
        self._save_swarm(swarm)

        return swarm_id

    def run_agent(self, swarm_id: str, agent_id: str) -> str:
        """
        Run a single swarm agent.

        Args:
            swarm_id: The swarm identifier
            agent_id: The agent identifier

        Returns:
            Result from the agent
        """
        swarm = self._load_swarm(swarm_id)
        if not swarm:
            raise ValueError(f"Swarm not found: {swarm_id}")

        # Find the agent
        agent = None
        for a in swarm.agents:
            if a.agent_id == agent_id:
                agent = a
                break

        if not agent:
            raise ValueError(f"Agent not found: {agent_id}")

        # Update status to running
        agent.status = "running"
        swarm.status = SwarmStatus.RUNNING
        self._save_swarm(swarm)

        # Execute agent reasoning (placeholder - actual execution would invoke AI)
        result = self._execute_agent(agent, swarm.input_context, swarm.profile)

        # Update with result
        agent.status = "complete"
        agent.result = result
        self._save_swarm(swarm)

        return result

    def _execute_agent(self, agent: SwarmAgent, context: dict, profile: str) -> str:
        """
        Execute an agent's reasoning via Port client.

        Routes through Ollama (fast tier) by default. Falls back to
        canned response if Port is unavailable.
        """
        import asyncio

        prompt = self._build_agent_prompt(agent, context, profile)

        try:
            from port.client import complete

            loop = asyncio.new_event_loop()
            try:
                response = loop.run_until_complete(complete(prompt, tier="fast", max_tokens=1024))
                return response.content
            finally:
                loop.close()
        except Exception as e:
            # Graceful degradation — return structured stub if AI unavailable
            return (
                f"[Mode {agent.mode_id}] Analysis of {context.get('target', 'unknown')}: "
                f"Reasoning perspective from {agent.agent_type} agent. "
                f"(AI unavailable: {e})"
            )

    def _build_agent_prompt(self, agent: SwarmAgent, context: dict, profile: str) -> str:
        """Build a reasoning prompt for a swarm agent."""
        target = context.get("target", "unknown")
        detail = context.get("detail", "")
        return (
            f"You are a {agent.agent_type} agent in a multi-perspective swarm "
            f"(profile: {profile}, mode: {agent.mode_id}).\n\n"
            f"Analyze the following target: {target}\n"
            f"{f'Additional context: {detail}' if detail else ''}\n\n"
            f"Provide your analysis from the perspective of a {agent.agent_type}. "
            f"Be specific, concise, and actionable."
        )

    def aggregate(self, swarm_id: str) -> str:
        """
        Aggregate all agent results into a synthesis.

        Args:
            swarm_id: The swarm identifier

        Returns:
            Synthesized result
        """
        swarm = self._load_swarm(swarm_id)
        if not swarm:
            raise ValueError(f"Swarm not found: {swarm_id}")

        # Check all agents are complete
        incomplete = [a for a in swarm.agents if a.status != "complete"]
        if incomplete:
            raise ValueError(
                f"Cannot aggregate - {len(incomplete)} agents still pending: "
                f"{[a.agent_id for a in incomplete]}"
            )

        # Update status
        swarm.status = SwarmStatus.AGGREGATING
        self._save_swarm(swarm)

        # Collect results
        results = [a.result for a in swarm.agents if a.result]

        # Get synthesis prompt from profile
        profile_config = self.profiles.get(swarm.profile)
        if not profile_config:
            synthesis_prompt = "Synthesize the following perspectives:"
        else:
            synthesis_prompt = profile_config.synthesis_prompt

        # Synthesize (placeholder - actual would invoke AI)
        synthesis = self._synthesize(results, synthesis_prompt, swarm.input_context)

        # Update swarm
        swarm.synthesis = synthesis
        swarm.status = SwarmStatus.COMPLETE
        swarm.completed_at = datetime.now()
        self._save_swarm(swarm)

        # Move to history
        self._archive_swarm(swarm)

        return synthesis

    def _synthesize(self, results: list[str], prompt: str, context: dict) -> str:
        """
        Synthesize multiple agent results via AI.

        Falls back to structured concatenation if AI unavailable.
        """
        import asyncio

        target = context.get("target", "unknown")
        numbered = "\n".join(f"{i + 1}. {r}" for i, r in enumerate(results))
        synthesis_input = (
            f"{prompt}\n\n"
            f"Target: {target}\n\n"
            f"Agent perspectives ({len(results)} total):\n{numbered}\n\n"
            f"Provide a unified synthesis that:\n"
            f"- Identifies consensus points\n"
            f"- Highlights key disagreements\n"
            f"- Recommends concrete next steps"
        )

        try:
            from port.client import complete

            loop = asyncio.new_event_loop()
            try:
                response = loop.run_until_complete(
                    complete(synthesis_input, tier="fast", max_tokens=1536)
                )
                return response.content
            finally:
                loop.close()
        except Exception:
            # Structured fallback if AI unavailable
            combined = "\n\n".join(f"- {r}" for r in results)
            return f"Synthesis for {target}:\n\n{prompt}\n\n{combined}"

    def status(self, swarm_id: str) -> Optional[Swarm]:
        """Get swarm status."""
        return self._load_swarm(swarm_id)

    def list_swarms(self, status: Optional[SwarmStatus] = None) -> list[Swarm]:
        """List all swarms, optionally filtered by status."""
        swarms = []

        # Check active sessions
        if SESSIONS_DIR.exists():
            for f in SESSIONS_DIR.glob("*.json"):
                swarm = self._parse_swarm_file(f)
                if swarm:
                    if status is None or swarm.status == status:
                        swarms.append(swarm)

        # Check history for complete/failed
        if status in (None, SwarmStatus.COMPLETE, SwarmStatus.FAILED) and HISTORY_DIR.exists():
            for f in HISTORY_DIR.glob("*.json"):
                swarm = self._parse_swarm_file(f)
                if swarm:
                    if status is None or swarm.status == status:
                        swarms.append(swarm)

        return sorted(swarms, key=lambda s: s.created_at, reverse=True)

    def list_profiles(self) -> list[SwarmProfile]:
        """List all available profiles."""
        return list(self.profiles.values())

    def _save_swarm(self, swarm: Swarm):
        """Save swarm to session file."""
        path = SESSIONS_DIR / f"{swarm.swarm_id}.json"
        tmp_path = path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(swarm.to_dict(), indent=2))
        tmp_path.rename(path)

    def _load_swarm(self, swarm_id: str) -> Optional[Swarm]:
        """Load swarm from session or history."""
        # Check sessions first
        path = SESSIONS_DIR / f"{swarm_id}.json"
        if path.exists():
            return self._parse_swarm_file(path)

        # Check history
        path = HISTORY_DIR / f"{swarm_id}.json"
        if path.exists():
            return self._parse_swarm_file(path)

        return None

    def _parse_swarm_file(self, path: Path) -> Optional[Swarm]:
        """Parse a swarm JSON file."""
        try:
            data = json.loads(path.read_text())
            agents = [
                SwarmAgent(
                    agent_id=a["agent_id"],
                    mode_id=a["mode_id"],
                    agent_type=a["agent_type"],
                    status=a["status"],
                    result=a.get("result"),
                )
                for a in data["agents"]
            ]
            return Swarm(
                swarm_id=data["swarm_id"],
                profile=data["profile"],
                input_context=data["input_context"],
                agents=agents,
                status=SwarmStatus(data["status"]),
                synthesis=data.get("synthesis"),
                created_at=datetime.fromisoformat(data["created_at"])
                if data.get("created_at")
                else datetime.now(),
                completed_at=datetime.fromisoformat(data["completed_at"])
                if data.get("completed_at")
                else None,
            )
        except (json.JSONDecodeError, KeyError, OSError):
            return None

    def _archive_swarm(self, swarm: Swarm):
        """Move completed swarm to history."""
        src = SESSIONS_DIR / f"{swarm.swarm_id}.json"
        dst = HISTORY_DIR / f"{swarm.swarm_id}.json"

        if src.exists():
            # Write to history
            tmp_dst = dst.with_suffix(".tmp")
            tmp_dst.write_text(json.dumps(swarm.to_dict(), indent=2))
            tmp_dst.rename(dst)

            # Remove from sessions
            src.unlink()


def print_swarm_status(swarm: Swarm):
    """Print swarm status in human-readable format."""
    print("\n" + "=" * 60)
    print(f" SWARM: {swarm.swarm_id}")
    print("=" * 60)
    print(f" Profile:    {swarm.profile}")
    print(f" Status:     {swarm.status.value}")
    print(f" Created:    {swarm.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
    if swarm.completed_at:
        print(f" Completed:  {swarm.completed_at.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f" Context:    {json.dumps(swarm.input_context)}")

    print("\n AGENTS")
    print("-" * 40)
    for agent in swarm.agents:
        status_icon = {
            "pending": "o",
            "running": ">",
            "complete": "+",
            "failed": "X",
        }.get(agent.status, "?")
        print(f"  [{status_icon}] {agent.agent_type:<12} Mode {agent.mode_id:<3} - {agent.status}")

    if swarm.synthesis:
        print("\n SYNTHESIS")
        print("-" * 40)
        print(f"  {swarm.synthesis[:200]}...")

    print("=" * 60)


def print_swarm_list(swarms: list[Swarm]):
    """Print swarm list in human-readable format."""
    print("\n" + "=" * 60)
    print(" SWARMS")
    print("=" * 60)

    if not swarms:
        print("  No swarms found")
    else:
        for swarm in swarms:
            status_icon = {
                SwarmStatus.PREPARING: "o",
                SwarmStatus.RUNNING: ">",
                SwarmStatus.AGGREGATING: "~",
                SwarmStatus.COMPLETE: "+",
                SwarmStatus.FAILED: "X",
            }.get(swarm.status, "?")
            print(
                f"  [{status_icon}] {swarm.swarm_id:<16} {swarm.profile:<12} "
                f"{swarm.status.value:<12} {swarm.created_at.strftime('%Y-%m-%d %H:%M')}"
            )

    print("=" * 60)
    print(f" Total: {len(swarms)}")


def print_profiles(profiles: list[SwarmProfile]):
    """Print available profiles."""
    print("\n" + "=" * 60)
    print(" SWARM PROFILES")
    print("=" * 60)

    if not profiles:
        print("  No profiles found")
    else:
        for profile in profiles:
            print(f"\n  {profile.name}")
            print(f"    Description: {profile.description}")
            print(f"    Modes:       {profile.modes}")
            print(f"    Agent Types: {profile.agent_types}")

    print("\n" + "=" * 60)


def main():
    parser = argparse.ArgumentParser(description="Paradise City Swarm Launcher")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Launch command
    launch_parser = subparsers.add_parser("launch", help="Launch a swarm")
    launch_parser.add_argument("profile", help="Profile name (AUDIT, IDEATION, DECISION, etc.)")
    launch_parser.add_argument("--input", "-i", required=True, help="Input context as JSON")
    launch_parser.add_argument("--run", "-r", action="store_true", help="Also run all agents")

    # Status command
    status_parser = subparsers.add_parser("status", help="Get swarm status")
    status_parser.add_argument("--swarm", "-s", required=True, help="Swarm ID")
    status_parser.add_argument("--json", "-j", action="store_true", help="JSON output")

    # List command
    list_parser = subparsers.add_parser("list", help="List swarms")
    list_parser.add_argument("--status", "-s", help="Filter by status")
    list_parser.add_argument("--json", "-j", action="store_true", help="JSON output")

    # Aggregate command
    aggregate_parser = subparsers.add_parser("aggregate", help="Aggregate swarm results")
    aggregate_parser.add_argument("--swarm", "-s", required=True, help="Swarm ID")

    # Profiles command
    subparsers.add_parser("profiles", help="List available profiles")

    # Run-agent command (for individual agent execution)
    run_parser = subparsers.add_parser("run-agent", help="Run a specific agent")
    run_parser.add_argument("--swarm", "-s", required=True, help="Swarm ID")
    run_parser.add_argument("--agent", "-a", required=True, help="Agent ID")

    args = parser.parse_args()

    launcher = SwarmLauncher()

    if args.command == "launch":
        try:
            input_context = json.loads(args.input)
        except json.JSONDecodeError as e:
            print(f"Error: Invalid JSON input: {e}")
            return

        swarm_id = launcher.launch(args.profile, input_context)
        print(f"Swarm launched: {swarm_id}")

        if args.run:
            swarm = launcher.status(swarm_id)
            if swarm:
                print("\nRunning agents...")
                for agent in swarm.agents:
                    result = launcher.run_agent(swarm_id, agent.agent_id)
                    print(f"  {agent.agent_id}: Complete")

                print("\nAggregating results...")
                synthesis = launcher.aggregate(swarm_id)
                print(f"\nSynthesis:\n{synthesis}")

    elif args.command == "status":
        swarm = launcher.status(args.swarm)
        if not swarm:
            print(f"Swarm not found: {args.swarm}")
            return

        if args.json:
            print(json.dumps(swarm.to_dict(), indent=2))
        else:
            print_swarm_status(swarm)

    elif args.command == "list":
        status_filter = None
        if args.status:
            try:
                status_filter = SwarmStatus(args.status)
            except ValueError:
                print(f"Invalid status: {args.status}")
                print(f"Valid statuses: {[s.value for s in SwarmStatus]}")
                return

        swarms = launcher.list_swarms(status_filter)

        if args.json:
            print(json.dumps([s.to_dict() for s in swarms], indent=2))
        else:
            print_swarm_list(swarms)

    elif args.command == "aggregate":
        try:
            synthesis = launcher.aggregate(args.swarm)
            print(f"Synthesis complete:\n\n{synthesis}")
        except ValueError as e:
            print(f"Error: {e}")

    elif args.command == "profiles":
        profiles = launcher.list_profiles()
        print_profiles(profiles)

    elif args.command == "run-agent":
        try:
            result = launcher.run_agent(args.swarm, args.agent)
            print(f"Agent result:\n{result}")
        except ValueError as e:
            print(f"Error: {e}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
