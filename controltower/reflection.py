#!/usr/bin/env python3
"""
Reflection Runner — Autonomous self-improvement via proposal generation.

Orchestrates reflection swarm runs (modes 51-53), parses agent outputs
into structured proposals, deduplicates against pending proposals, and
submits through the ProposalManager for trust-gated review.

Architecture:
    1. Check cooldown (policy.reflection.cooldown_hours)
    2. Run reflection swarm via SwarmEngine
    3. Parse agent outputs into structured proposal dicts
    4. Deduplicate against existing pending proposals
    5. Submit each via ProposalManager.submit()
    6. Publish proposal.submitted Grid events
    7. Return list of proposal_ids

Usage:
    from controltower.reflection import ReflectionRunner, get_runner

    runner = get_runner()
    result = await runner.run()                  # Full reflection
    result = await runner.run(scope="code")      # Code quality only

CLI:
    python -m controltower.reflection run                    # Full reflection
    python -m controltower.reflection run --scope arch       # Architecture only
    python -m controltower.reflection run --scope health     # Health only
    python -m controltower.reflection run --scope code       # Code quality only
    python -m controltower.reflection run --force            # Bypass cooldown
    python -m controltower.reflection status                 # Last run info
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

POLICY_PATH = Path(__file__).parent / "config" / "policy.json"
STATE_PATH = Path(__file__).parent / ".reflection_state.json"
DEFAULT_PROFILE = "reflection"

# Scope → mode mapping (from reflection.json swarm profile)
SCOPE_MODES = {
    "arch": [51],  # arch-reviewer
    "health": [52],  # health-reviewer
    "code": [53],  # code-reviewer
    "full": [51, 52, 53],
}

SCOPE_ROLES = {
    "arch": ["arch-reviewer"],
    "health": ["health-reviewer"],
    "code": ["code-reviewer"],
    "full": ["arch-reviewer", "health-reviewer", "code-reviewer"],
}


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------


@dataclass
class ReflectionResult:
    """Result of a reflection run."""

    reflection_id: str = ""
    timestamp: str = ""
    scope: str = "full"
    proposal_ids: list = field(default_factory=list)
    raw_proposals: list = field(default_factory=list)
    duplicates_skipped: int = 0
    agent_outputs: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)
    dry_run: bool = False
    # Additional fields for backward compatibility with tests
    synthesis: str = ""
    special_id: str = None
    memories_reviewed: int = 0
    memories_reinforced: int = 0

    @property
    def submitted_count(self) -> int:
        return len(self.proposal_ids)

    def summary(self) -> str:
        lines = [
            f"Reflection: {self.reflection_id}",
            f"Scope: {self.scope}",
            f"Proposals submitted: {self.submitted_count}",
            f"Duplicates skipped: {self.duplicates_skipped}",
            f"Agent outputs: {len(self.agent_outputs)}",
        ]
        if self.errors:
            lines.append(f"Errors: {len(self.errors)}")
        if self.dry_run:
            lines.insert(1, "[DRY RUN]")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Policy loader
# ---------------------------------------------------------------------------


def _load_policy() -> dict:
    """Load reflection policy from config."""
    try:
        full = json.loads(POLICY_PATH.read_text())
        return full.get("reflection", {})
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        logger.warning("Failed to load reflection policy: %s", exc)
        return {
            "max_proposals_per_run": 5,
            "min_confidence_to_propose": 0.7,
            "cooldown_hours": 4,
        }


def _load_state() -> dict:
    """Load last reflection run state."""
    try:
        return json.loads(STATE_PATH.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_state(state: dict) -> None:
    """Save reflection run state."""
    try:
        STATE_PATH.write_text(json.dumps(state, indent=2))
    except Exception as exc:
        logger.warning("Failed to save reflection state: %s", exc)


# ---------------------------------------------------------------------------
# ReflectionRunner
# ---------------------------------------------------------------------------


class ReflectionRunner:
    """
    Orchestrates reflection analysis and submits proposals to Control Tower.

    Bridges three systems:
        - SwarmEngine (immigration) — runs reflection agents
        - ProposalManager (controltower) — stores and reviews proposals
        - Grid (controltower) — publishes events for observability
    """

    def __init__(
        self,
        proposals_mgr=None,
        policy: Optional[dict] = None,
    ):
        if proposals_mgr is None:
            from controltower.proposals import ProposalManager

            proposals_mgr = ProposalManager()

        self.proposals = proposals_mgr
        self.policy = policy or _load_policy()

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------

    async def run(
        self,
        scope: str = "full",
        force: bool = False,
        dry_run: bool = False,
    ) -> ReflectionResult:
        """
        Execute reflection and return result with proposal_ids.

        Args:
            scope: full | arch | health | code
            force: bypass cooldown check
            dry_run: parse but don't submit proposals
        """
        result = ReflectionResult(
            reflection_id=f"REFLECT-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
            timestamp=datetime.now(timezone.utc).isoformat(),
            scope=scope,
            dry_run=dry_run,
        )

        # 1. Check cooldown
        if not force and not dry_run:
            cooldown_hours = self.policy.get("cooldown_hours", 4)
            state = _load_state()
            last_run = state.get("last_run_at")
            if last_run:
                try:
                    last_dt = datetime.fromisoformat(last_run)
                    elapsed = datetime.now(timezone.utc) - last_dt
                    if elapsed < timedelta(hours=cooldown_hours):
                        remaining = timedelta(hours=cooldown_hours) - elapsed
                        result.errors.append(
                            f"Cooldown active: {remaining.seconds // 60}m remaining. "
                            f"Use --force to bypass."
                        )
                        logger.info("Reflection cooldown active, skipping")
                        return result
                except (ValueError, TypeError):
                    pass

        self._publish(
            "reflection.started",
            {
                "reflection_id": result.reflection_id,
                "scope": scope,
            },
        )

        # 2. Run swarm
        try:
            swarm_result = await self._run_swarm(scope)
        except Exception as exc:
            msg = f"Swarm failed: {exc}"
            logger.error(msg)
            result.errors.append(msg)
            self._publish(
                "reflection.failed",
                {
                    "reflection_id": result.reflection_id,
                    "error": str(exc),
                },
            )
            return result

        # 3. Collect agent outputs
        roles = SCOPE_ROLES.get(scope, SCOPE_ROLES["full"])
        for agent in swarm_result.agents:
            if agent.result and agent.role in roles:
                result.agent_outputs[agent.role] = agent.result

        if not result.agent_outputs:
            result.errors.append("No agent outputs received")
            self._publish(
                "reflection.failed",
                {
                    "reflection_id": result.reflection_id,
                    "error": "no_agent_outputs",
                },
            )
            return result

        # 4. Parse proposals from agent outputs
        raw_proposals = []
        for role, output in result.agent_outputs.items():
            parsed = self._parse_agent_output(output, role)
            raw_proposals.extend(parsed)

        # Cap at max_proposals_per_run
        max_proposals = self.policy.get("max_proposals_per_run", 5)
        raw_proposals = raw_proposals[:max_proposals]
        result.raw_proposals = raw_proposals

        if not raw_proposals:
            result.errors.append("No proposals parsed from agent outputs")
            return result

        # 5. Deduplicate against pending
        unique = self._deduplicate(raw_proposals)
        result.duplicates_skipped = len(raw_proposals) - len(unique)

        if dry_run:
            logger.info(
                "[DRY RUN] Would submit %d proposals (%d dupes skipped)",
                len(unique),
                result.duplicates_skipped,
            )
            return result

        # 6. Submit proposals
        for prop in unique:
            try:
                proposal_id = self.proposals.submit(
                    agent_id=f"reflection-{prop.get('role', 'unknown')}",
                    source_building="controltower",
                    type=prop.get("type", "improvement"),
                    title=prop.get("title", "Untitled proposal"),
                    description=prop.get("description", ""),
                    plan=prop.get("implementation_plan"),
                    priority=prop.get("priority", "P2"),
                )
                result.proposal_ids.append(proposal_id)

                # Publish Grid event
                self._publish(
                    "proposal.submitted",
                    {
                        "proposal_id": proposal_id,
                        "agent_id": f"reflection-{prop.get('role', 'unknown')}",
                        "source_building": "controltower",
                        "type": prop.get("type", "improvement"),
                        "title": prop.get("title", "Untitled proposal"),
                        "priority": prop.get("priority", "P2"),
                    },
                )

            except Exception as exc:
                logger.error("Failed to submit proposal '%s': %s", prop.get("title"), exc)
                result.errors.append(f"Submit failed: {prop.get('title')}: {exc}")

        # 7. Update state
        _save_state(
            {
                "last_run_at": result.timestamp,
                "last_reflection_id": result.reflection_id,
                "last_scope": scope,
                "proposals_submitted": len(result.proposal_ids),
            }
        )

        self._publish(
            "reflection.completed",
            {
                "reflection_id": result.reflection_id,
                "proposals_submitted": len(result.proposal_ids),
                "duplicates_skipped": result.duplicates_skipped,
            },
        )

        logger.info(
            "Reflection %s complete: %d proposals submitted, %d dupes skipped",
            result.reflection_id,
            len(result.proposal_ids),
            result.duplicates_skipped,
        )

        return result

    # ------------------------------------------------------------------
    # Swarm execution
    # ------------------------------------------------------------------

    async def _run_swarm(self, scope: str):
        """Run reflection swarm via SwarmEngine."""
        from immigration.swarm_engine import run_swarm_async

        task_context = {
            "prompt": self._build_prompt(scope),
            "building": "controltower",
            "ticket_id": f"REFLECT-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
            "priority": "P3",
        }

        timeout = 180  # from reflection.json timeout_seconds
        return await run_swarm_async(DEFAULT_PROFILE, task_context, timeout=timeout)

    def _build_prompt(self, scope: str) -> str:
        """Build reflection prompt based on scope."""
        sections = ["# Paradise City Reflection Analysis\n"]

        if scope in ("arch", "full"):
            sections.append(
                "## Architecture Review\n"
                "Analyze Paradise City codebase structure. Compare against ARCHITECTURE_PLAN.md "
                "and CLAUDE.md. Identify gaps, dead code, missing integrations, and architectural "
                "inconsistencies. Output structured proposals as JSON.\n"
            )

        if scope in ("health", "full"):
            sections.append(
                "## Health Review\n"
                "Analyze feedback stats, trust levels, recent radar scan results, and operational "
                "health from controltower databases. Identify recurring failures, underperforming "
                "agents, and operational bottlenecks. Output structured proposals as JSON.\n"
            )

        if scope in ("code", "full"):
            sections.append(
                "## Code Quality Review\n"
                "Scan for placeholder code (TODOs, 'Would do X' comments), unused imports, dead "
                "code paths, missing error handling, and incomplete implementations. Output "
                "structured proposals as JSON with exact file:line references.\n"
            )

        sections.append(
            "## Output Format\n"
            "Return a JSON array of proposals. Each proposal must have:\n"
            "```json\n"
            "[\n"
            "  {\n"
            '    "type": "improvement|fix|research|optimization|architecture",\n'
            '    "title": "Short descriptive title",\n'
            '    "description": "Detailed description of the issue and proposed fix",\n'
            '    "priority": "P0|P1|P2|P3",\n'
            '    "target_building": "building name",\n'
            '    "evidence": "file:line references or data points",\n'
            '    "implementation_plan": {"phases": [], "estimated_effort": "hours"}\n'
            "  }\n"
            "]\n"
            "```\n"
        )

        return "\n".join(sections)

    # ------------------------------------------------------------------
    # Output parsing
    # ------------------------------------------------------------------

    def _parse_agent_output(self, output: str, role: str) -> list[dict]:
        """
        Parse agent output into structured proposal dicts.

        Tries JSON extraction first, falls back to heuristic parsing.
        """
        proposals = []

        # Try JSON extraction
        json_proposals = self._extract_json_proposals(output)
        if json_proposals:
            for p in json_proposals:
                p.setdefault("role", role)
                proposals.append(p)
            return proposals

        # Fallback: heuristic parsing
        return self._heuristic_parse(output, role)

    def _extract_json_proposals(self, output: str) -> list[dict]:
        """Extract JSON array of proposals from output text."""
        # Find JSON array in output
        patterns = [
            r"```json\s*(\[.*?\])\s*```",  # fenced code block
            r"```\s*(\[.*?\])\s*```",  # generic code block
            r"(\[\s*\{.*?\}\s*\])",  # bare JSON array
        ]

        for pattern in patterns:
            match = re.search(pattern, output, re.DOTALL)
            if match:
                try:
                    data = json.loads(match.group(1))
                    if isinstance(data, list):
                        valid = []
                        for item in data:
                            if isinstance(item, dict) and "title" in item:
                                valid.append(self._normalize_proposal(item))
                        if valid:
                            return valid
                except (json.JSONDecodeError, TypeError):
                    continue

        return []

    def _heuristic_parse(self, output: str, role: str) -> list[dict]:
        """Fallback heuristic parsing for non-JSON agent output."""
        proposals = []
        current = None

        for line in output.split("\n"):
            stripped = line.strip()

            # Detect proposal headers
            if stripped.startswith("## ") or stripped.startswith("### "):
                if current and current.get("title"):
                    proposals.append(self._normalize_proposal(current))
                current = {
                    "title": stripped.lstrip("#").strip(),
                    "description": "",
                    "role": role,
                }
            elif current is not None:
                # Detect key-value pairs
                lower = stripped.lower()
                if lower.startswith("type:"):
                    current["type"] = stripped.split(":", 1)[1].strip()
                elif lower.startswith("priority:"):
                    current["priority"] = stripped.split(":", 1)[1].strip()
                elif lower.startswith("target:") or lower.startswith("target_building:"):
                    current["target_building"] = stripped.split(":", 1)[1].strip()
                elif lower.startswith("evidence:"):
                    current["evidence"] = stripped.split(":", 1)[1].strip()
                elif stripped:
                    current["description"] += stripped + "\n"

        # Don't forget the last one
        if current and current.get("title"):
            proposals.append(self._normalize_proposal(current))

        return proposals

    @staticmethod
    def _normalize_proposal(raw: dict) -> dict:
        """Normalize a raw proposal dict to expected schema."""
        # Validate type
        valid_types = {"improvement", "fix", "research", "optimization", "architecture"}
        raw_type = str(raw.get("type", "improvement")).lower()
        if raw_type not in valid_types:
            raw_type = "improvement"

        # Validate priority
        valid_priorities = {"P0", "P1", "P2", "P3"}
        raw_priority = str(raw.get("priority", "P2")).upper()
        if raw_priority not in valid_priorities:
            raw_priority = "P2"

        return {
            "type": raw_type,
            "title": str(raw.get("title", "Untitled"))[:200],
            "description": str(raw.get("description", "")).strip()[:2000],
            "priority": raw_priority,
            "target_building": raw.get("target_building", ""),
            "evidence": raw.get("evidence", ""),
            "implementation_plan": raw.get("implementation_plan"),
            "role": raw.get("role", "unknown"),
        }

    # ------------------------------------------------------------------
    # Deduplication
    # ------------------------------------------------------------------

    def _deduplicate(self, proposals: list[dict]) -> list[dict]:
        """Remove proposals that duplicate existing pending proposals."""
        try:
            pending = self.proposals.pending()
        except Exception:
            return proposals  # Can't check, pass them all through

        pending_titles = {p.title.lower().strip() for p in pending}
        unique = []

        for prop in proposals:
            title_key = prop["title"].lower().strip()
            if title_key not in pending_titles:
                unique.append(prop)
                pending_titles.add(title_key)  # Also dedup within batch

        return unique

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------

    def status(self) -> dict:
        """Return current reflection runner status."""
        state = _load_state()
        policy = self.policy
        pending_count = 0
        try:
            pending_count = len(self.proposals.pending())
        except Exception:
            pass

        return {
            "last_run": state,
            "policy": {
                "max_proposals_per_run": policy.get("max_proposals_per_run", 5),
                "min_confidence": policy.get("min_confidence_to_propose", 0.7),
                "cooldown_hours": policy.get("cooldown_hours", 4),
            },
            "pending_proposals": pending_count,
        }

    # ------------------------------------------------------------------
    # Backward Compatibility Methods (for tests)
    # ------------------------------------------------------------------

    def _gather_context(self, topic: str = None) -> dict:
        """Gather context for reflection (backward compatibility)."""
        ctx = {
            "memories": [],
            "due_memories": [],
            "patterns": [],
            "topic": topic,
        }
        # Try to get due memories if memory is available
        if hasattr(self, "_memory") and self._memory:
            try:
                ctx["due_memories"] = (
                    self._memory.get_due() if hasattr(self._memory, "get_due") else []
                )
                ctx["memories"] = (
                    self._memory.search(topic or "reflection")
                    if hasattr(self._memory, "search")
                    else []
                )
            except Exception:
                pass
        # Try to get patterns from factory protocol
        try:
            from factory.protocol import get_top_recipes

            ctx["patterns"] = get_top_recipes(limit=5)
        except Exception:
            pass
        return ctx

    def _build_reflection_prompt(self, ctx: dict, depth: int = 1) -> str:
        """Build reflection prompt (backward compatibility)."""
        lines = ["# Reflection Analysis\n"]

        if ctx.get("topic"):
            lines.append(f"Topic: {ctx['topic']}\n")

        if ctx.get("memories"):
            lines.append("## Memories\n")
            for mem in ctx["memories"]:
                content = mem.get("content", str(mem)) if isinstance(mem, dict) else str(mem)
                lines.append(f"- {content}")
            lines.append("")

        if ctx.get("due_memories"):
            lines.append("## Due Memories\n")
            for mem in ctx["due_memories"]:
                content = mem.get("content", str(mem)) if isinstance(mem, dict) else str(mem)
                lines.append(f"- {content}")
            lines.append("")

        lines.append("## Self Assessment\n")
        lines.append("Analyze current state and identify improvement opportunities.\n")

        if depth >= 3:
            lines.append("## Patterns\n")
            lines.append("Identify recurring patterns from memories.\n")
            lines.append("## Biases\n")
            lines.append("Consider potential cognitive biases.\n")

        if depth >= 4:
            lines.append("## Meta\n")
            lines.append("Reflect on the reflection process itself.\n")

        return "\n".join(lines)

    def _extract_lessons(self, synthesis: str) -> list[str]:
        """Extract lessons from synthesis (backward compatibility)."""
        if not synthesis or synthesis.startswith("["):
            return []

        lessons = []
        for line in synthesis.split("\n"):
            line = line.strip()
            # Match numbered lists
            if re.match(r"^\d+\.", line):
                lesson = re.sub(r"^\d+\.\s*", "", line)
                if len(lesson) > 10:  # Skip short lines
                    lessons.append(lesson)
            # Match bullet points
            elif line.startswith("- ") or line.startswith("* "):
                lesson = line[2:].strip()
                if len(lesson) > 10:
                    lessons.append(lesson)

        return lessons[:20]  # Cap at 20

    def _review_memories(self, due: list[dict]) -> int:
        """Review due memories (backward compatibility)."""
        if not hasattr(self, "_memory") or not self._memory:
            return 0

        reinforced = 0
        for mem in due:
            try:
                mem_id = mem.get("id") if isinstance(mem, dict) else mem
                if mem_id and hasattr(self._memory, "review"):
                    self._memory.review(mem_id)
                    reinforced += 1
            except Exception:
                pass
        return reinforced

    def _store_special(self, result) -> Optional[str]:
        """Store special reflection result (backward compatibility)."""
        if not result or not hasattr(result, "synthesis"):
            return None

        synthesis = result.synthesis
        if not synthesis or synthesis.startswith("[") or "failed" in synthesis.lower():
            return None

        try:
            from factory.protocol import create_special

            return create_special(synthesis)
        except Exception:
            return None

    def _store_lessons(self, lessons: list[str], reflection_id: str) -> None:
        """Store lessons (backward compatibility)."""
        if not hasattr(self, "_memory") or not self._memory:
            return

        for lesson in lessons[:5]:  # Cap at 5
            try:
                if hasattr(self._memory, "add"):
                    self._memory.add(
                        content=lesson,
                        metadata={"source": "reflection", "reflection_id": reflection_id},
                    )
            except Exception:
                pass

    async def _spawn_reflection_swarm(self, ctx: dict, depth: int = 1) -> Any:
        """Spawn reflection swarm (backward compatibility)."""
        from immigration.swarm_engine import run_swarm_async

        prompt = self._build_reflection_prompt(ctx, depth)
        task_context = {
            "prompt": prompt,
            "building": "controltower",
            "ticket_id": f"REFLECT-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
            "priority": "P3",
        }

        return await run_swarm_async(DEFAULT_PROFILE, task_context, timeout=180)

    def _fallback_synthesis(self, outputs: dict) -> str:
        """Create fallback synthesis from agent outputs."""
        if not outputs:
            return "No agent outputs available."

        parts = []
        for role, output in outputs.items():
            if output and not output.startswith("["):
                parts.append(f"## {role}\n{output}")

        return "\n\n".join(parts) if parts else "Reflection completed with no valid outputs."

    async def reflect(
        self, dry_run: bool = False, topic: str = None, depth: int = 1
    ) -> "ReflectionResult":
        """Run reflection cycle (backward compatibility)."""
        result = ReflectionResult(
            reflection_id=f"REFLECT-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
            timestamp=datetime.now(timezone.utc).isoformat(),
            dry_run=dry_run,
        )

        # Publish started event
        self._publish("reflection.started", {"reflection_id": result.reflection_id})

        # Gather context
        ctx = self._gather_context(topic)
        result.memories_reviewed = len(ctx.get("due_memories", []))

        if dry_run:
            result.synthesis = f"[DRY RUN] Would reflect on {len(ctx.get('memories', []))} memories"
            return result

        # Run swarm
        try:
            swarm_result = await self._spawn_reflection_swarm(ctx, depth)

            # Collect agent outputs
            agent_outputs = {}
            if hasattr(swarm_result, "agents"):
                for agent in swarm_result.agents:
                    if hasattr(agent, "result") and hasattr(agent, "role"):
                        agent_outputs[agent.role] = agent.result

            result.agent_outputs = agent_outputs

            # Get synthesis
            if hasattr(swarm_result, "synthesis"):
                result.synthesis = swarm_result.synthesis
            else:
                result.synthesis = self._fallback_synthesis(agent_outputs)

            # Extract and store lessons
            lessons = self._extract_lessons(result.synthesis)
            self._store_lessons(lessons, result.reflection_id)

            # Store special
            result.special_id = self._store_special(result)

            # Review memories
            result.memories_reinforced = self._review_memories(ctx.get("due_memories", []))

            # Publish completed event
            self._publish(
                "reflection.completed",
                {
                    "reflection_id": result.reflection_id,
                    "special_id": result.special_id,
                },
            )

        except Exception as e:
            result.synthesis = f"[Reflection failed: {e}]"
            self._publish(
                "reflection.failed",
                {
                    "reflection_id": result.reflection_id,
                    "error": str(e),
                },
            )

        return result

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _publish(self, topic: str, data: dict) -> None:
        """Publish a Grid event (best-effort)."""
        # Use instance _grid if available (for testing)
        if hasattr(self, "_grid") and self._grid:
            try:
                self._grid.publish_sync(topic, data)
                return
            except Exception:
                pass

        # Fall back to global grid
        try:
            from controltower.grid import get_grid

            grid = get_grid()
            if grid:
                grid.publish_sync(topic, data)
        except Exception as exc:
            logger.debug("Grid publish failed for %s: %s", topic, exc)


# ---------------------------------------------------------------------------
# Singleton
# ---------------------------------------------------------------------------

_runner: Optional[ReflectionRunner] = None


def get_runner() -> ReflectionRunner:
    """Get or create singleton ReflectionRunner."""
    global _runner
    if _runner is None:
        _runner = ReflectionRunner()
    return _runner


def reset_runner() -> None:
    """Reset singleton (for testing)."""
    global _runner
    _runner = None


# Alias for backward compatibility with tests and factory/daemon.py
ReflectionAgent = ReflectionRunner


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _cli():
    """CLI for reflection runner operations."""
    import argparse

    parser = argparse.ArgumentParser(
        prog="reflection",
        description="Paradise City Reflection Runner — autonomous self-improvement",
    )
    sub = parser.add_subparsers(dest="command")

    # run
    run_cmd = sub.add_parser("run", help="Run reflection analysis")
    run_cmd.add_argument(
        "--scope",
        "-s",
        choices=["full", "arch", "health", "code"],
        default="full",
        help="Reflection scope (default: full)",
    )
    run_cmd.add_argument("--force", action="store_true", help="Bypass cooldown")
    run_cmd.add_argument("--dry-run", action="store_true", help="Parse but don't submit")

    # status
    sub.add_parser("status", help="Show reflection runner status")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    runner = get_runner()

    if args.command == "status":
        info = runner.status()
        print("=== Reflection Runner Status ===\n")

        last = info["last_run"]
        if last:
            print(f"  Last run:        {last.get('last_reflection_id', 'N/A')}")
            print(f"  Last run at:     {last.get('last_run_at', 'N/A')}")
            print(f"  Last scope:      {last.get('last_scope', 'N/A')}")
            print(f"  Proposals:       {last.get('proposals_submitted', 0)}")
        else:
            print("  No previous runs.")

        print()
        pol = info["policy"]
        print("Policy:")
        print(f"  Max proposals/run: {pol['max_proposals_per_run']}")
        print(f"  Min confidence:    {pol['min_confidence']}")
        print(f"  Cooldown:          {pol['cooldown_hours']}h")
        print(f"\n  Pending proposals: {info['pending_proposals']}")

    elif args.command == "run":
        result = asyncio.run(
            runner.run(
                scope=args.scope,
                force=args.force,
                dry_run=args.dry_run,
            )
        )

        print(f"\n{'=' * 60}")
        print(result.summary())
        print(f"{'=' * 60}")

        if result.proposal_ids:
            print("\nSubmitted proposals:")
            for pid in result.proposal_ids:
                print(f"  {pid}")

        if result.raw_proposals and args.dry_run:
            print("\nParsed proposals (dry run):")
            for i, p in enumerate(result.raw_proposals, 1):
                print(f"  {i}. [{p['priority']}] {p['title']}")
                if p.get("description"):
                    desc = p["description"][:100]
                    print(f"     {desc}{'...' if len(p['description']) > 100 else ''}")

        if result.errors:
            print("\nErrors:")
            for err in result.errors:
                print(f"  ! {err}")


if __name__ == "__main__":
    _cli()
