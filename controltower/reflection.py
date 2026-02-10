#!/usr/bin/env python3
"""
Reflection Agent - Autonomous self-improvement for Paradise City.

Spawns REFLECTIVE cluster agents (modes 51-60) to analyze memories,
extract lessons, and store synthesized insights as factory specials.

Architecture:
    1. Pull: due memories + recent patterns/pitfalls from Memory v2
    2. Spawn: swarm of reflection agents via SwarmEngine
    3. Synthesize: combine agent outputs into reflection special
    4. Store: save special via factory protocol, review memories via FSRS-6
    5. Publish: grid events for observability

Usage:
    from controltower.reflection import ReflectionAgent

    agent = ReflectionAgent()
    result = await agent.reflect()           # Full reflection cycle
    result = await agent.reflect_on(topic)   # Focused reflection

CLI:
    python -m controltower.reflection                    # Full reflection
    python -m controltower.reflection --topic "auth"     # Focused
    python -m controltower.reflection --dry-run          # Preview only
"""

import asyncio
import json
import logging
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Reflection modes from immigration/catalog/modes.json
REFLECTIVE_MODES = {
    51: "Self Assessment",
    52: "Lesson Extraction",
    53: "Mistake Analysis",
    54: "Success Replication",
    55: "Bias Recognition",
    56: "Growth Mindset",
    57: "Retrospective Facilitation",
    58: "Pattern Breaking",
    59: "Wisdom Integration",
    60: "Metacognition",
}

# Tier groupings for progressive depth
TIER_1_MODES = [51, 52]   # Basic: assess + extract
TIER_2_MODES = [53, 54]   # Deeper: mistakes + successes
TIER_3_MODES = [55, 56, 57]  # Advanced: bias + growth + retro
TIER_4_MODES = [58, 59, 60]  # Expert: patterns + wisdom + meta

DEFAULT_PROFILE = "reflection"
MAX_MEMORIES_PER_REFLECTION = 20
MAX_DUE_MEMORIES = 10


@dataclass
class ReflectionResult:
    """Result of a reflection cycle."""
    reflection_id: str = ""
    timestamp: str = ""
    memories_reviewed: int = 0
    memories_reinforced: int = 0
    lessons_extracted: list = field(default_factory=list)
    special_id: Optional[str] = None
    agent_outputs: dict = field(default_factory=dict)
    synthesis: str = ""
    topic: Optional[str] = None
    dry_run: bool = False


class ReflectionAgent:
    """Autonomous reflection agent for Paradise City."""

    def __init__(self):
        self._memory = None
        self._grid = None

    @property
    def memory(self):
        if self._memory is None:
            try:
                from memory.v2 import Memory
                self._memory = Memory()
            except ImportError:
                logger.warning("Memory v2 not available, reflection will be limited")
        return self._memory

    @property
    def grid(self):
        if self._grid is None:
            try:
                from controltower.grid import get_grid
                self._grid = get_grid()
            except (ImportError, Exception):
                pass
        return self._grid

    def _publish(self, event_type: str, data: dict) -> None:
        """Publish grid event if available."""
        if self.grid:
            try:
                self.grid.publish_sync(event_type, data)
            except Exception:
                pass

    async def reflect(
        self,
        topic: Optional[str] = None,
        depth: int = 1,
        dry_run: bool = False,
    ) -> ReflectionResult:
        """
        Run a full reflection cycle.

        Args:
            topic: Optional focus topic (e.g. "auth", "testing")
            depth: 1=basic, 2=deeper, 3=advanced, 4=expert
            dry_run: If True, gather context but don't spawn agents

        Returns:
            ReflectionResult with synthesis and actions taken
        """
        result = ReflectionResult(
            reflection_id=f"REFLECT-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
            timestamp=datetime.now(timezone.utc).isoformat(),
            topic=topic,
            dry_run=dry_run,
        )

        self._publish("reflection.started", {
            "reflection_id": result.reflection_id,
            "topic": topic,
            "depth": depth,
        })

        # Step 1: Gather memory context
        context = self._gather_context(topic)

        if dry_run:
            result.synthesis = f"[DRY RUN] Would reflect on {len(context['memories'])} memories"
            result.memories_reviewed = len(context["memories"])
            return result

        # Step 2: Spawn reflection swarm
        try:
            swarm_result = await self._spawn_reflection_swarm(context, depth)
            result.agent_outputs = {
                a.role: a.result for a in swarm_result.agents
                if a.result
            }
            result.synthesis = swarm_result.synthesis or self._fallback_synthesis(result.agent_outputs)
        except Exception as e:
            logger.error(f"Reflection swarm failed: {e}")
            result.synthesis = f"[Reflection failed: {e}]"
            self._publish("reflection.failed", {
                "reflection_id": result.reflection_id,
                "error": str(e),
            })
            return result

        # Step 3: Extract lessons from synthesis
        result.lessons_extracted = self._extract_lessons(result.synthesis)

        # Step 4: Store reflection as factory special
        result.special_id = self._store_special(result)

        # Step 5: Review memories via FSRS-6
        reinforced = self._review_memories(context["due_memories"])
        result.memories_reinforced = reinforced
        result.memories_reviewed = len(context["memories"])

        # Step 6: Store lessons as new memories
        self._store_lessons(result.lessons_extracted, result.reflection_id)

        self._publish("reflection.completed", {
            "reflection_id": result.reflection_id,
            "memories_reviewed": result.memories_reviewed,
            "memories_reinforced": result.memories_reinforced,
            "lessons_count": len(result.lessons_extracted),
            "special_id": result.special_id,
        })

        return result

    async def reflect_on(self, topic: str, depth: int = 2) -> ReflectionResult:
        """Convenience: focused reflection on a topic."""
        return await self.reflect(topic=topic, depth=depth)

    def _gather_context(self, topic: Optional[str] = None) -> dict:
        """Gather memory context for reflection."""
        context = {
            "memories": [],
            "due_memories": [],
            "patterns": [],
            "topic": topic,
        }

        if not self.memory:
            return context

        try:
            # Get memories due for review
            context["due_memories"] = self.memory.get_due(limit=MAX_DUE_MEMORIES)

            # Search for relevant memories
            query = topic or "recent patterns lessons mistakes successes"
            context["memories"] = self.memory.search(
                query,
                limit=MAX_MEMORIES_PER_REFLECTION,
                include_dormant=True,
            )

            # Get high-importance patterns from protocol
            try:
                from factory.protocol import get_top_recipes
                context["patterns"] = get_top_recipes(min_importance=7, limit=10)
            except (ImportError, Exception):
                pass

        except Exception as e:
            logger.warning(f"Failed to gather memory context: {e}")

        return context

    async def _spawn_reflection_swarm(self, context: dict, depth: int):
        """Spawn reflection agents via SwarmEngine."""
        from immigration.swarm_engine import SwarmEngine

        engine = SwarmEngine()

        # Build the reflection prompt from gathered context
        prompt = self._build_reflection_prompt(context, depth)

        task_context = {
            "prompt": prompt,
            "building": "controltower",
            "ticket_id": f"REFLECT-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
            "priority": "P3",
        }

        return await engine.run_swarm(DEFAULT_PROFILE, task_context, timeout=120)

    def _build_reflection_prompt(self, context: dict, depth: int) -> str:
        """Build a reflection prompt from gathered context."""
        sections = []
        sections.append("# Reflection Analysis Request\n")

        if context["topic"]:
            sections.append(f"## Focus: {context['topic']}\n")

        # Include due memories
        if context["due_memories"]:
            sections.append("## Memories Due for Review")
            for mem in context["due_memories"][:5]:
                sections.append(f"- [{mem.get('id', '?')[:8]}] {mem.get('content', '')[:200]}")
            sections.append("")

        # Include recent memories
        if context["memories"]:
            sections.append("## Recent Memory Context")
            for mem in context["memories"][:10]:
                content = mem.get("content", "")[:200]
                score = mem.get("score", 0)
                sections.append(f"- (score={score:.2f}) {content}")
            sections.append("")

        # Include patterns
        if context["patterns"]:
            sections.append("## Known Patterns (High Importance)")
            for pat in context["patterns"][:5]:
                sections.append(f"- [{pat.get('cuisine', 'general')}] {pat.get('content', '')[:200]}")
            sections.append("")

        # Reflection instructions
        sections.append("## Your Task")
        sections.append("Analyze the above context and provide:")
        sections.append("1. **Self Assessment**: How are we performing? What's working?")
        sections.append("2. **Lessons**: What concrete lessons can be extracted?")
        sections.append("3. **Mistakes**: Any recurring mistakes to address?")
        sections.append("4. **Actions**: Specific improvements to implement next.")

        if depth >= 2:
            sections.append("5. **Patterns**: What patterns keep repeating (good or bad)?")
        if depth >= 3:
            sections.append("6. **Biases**: Any cognitive biases affecting decisions?")
        if depth >= 4:
            sections.append("7. **Meta**: What should we change about how we reflect?")

        return "\n".join(sections)

    def _extract_lessons(self, synthesis: str) -> list:
        """Extract discrete lessons from synthesis text."""
        lessons = []
        for line in synthesis.split("\n"):
            line = line.strip()
            # Look for numbered items or bullet points
            if line and (
                line[0].isdigit()
                or line.startswith("-")
                or line.startswith("*")
                or line.startswith("•")
            ):
                cleaned = line.lstrip("0123456789.-*• ").strip()
                if len(cleaned) > 10:  # Skip trivial lines
                    lessons.append(cleaned)
        return lessons[:20]  # Cap at 20 lessons

    def _store_special(self, result: ReflectionResult) -> Optional[str]:
        """Store reflection synthesis as a factory special."""
        if not result.synthesis or result.synthesis.startswith("["):
            return None

        try:
            from factory.protocol import create_special
            recipe_ids = []  # No source recipes for autonomous reflection
            special_id = create_special(
                synthesis=result.synthesis,
                recipe_ids=recipe_ids,
                trigger="autonomous_reflection",
            )
            return special_id
        except (ImportError, Exception) as e:
            logger.warning(f"Failed to store reflection special: {e}")
            return None

    def _review_memories(self, due_memories: list) -> int:
        """Review due memories via FSRS-6."""
        if not self.memory or not due_memories:
            return 0

        reinforced = 0
        for mem in due_memories:
            try:
                # Rate as "Good" (3) — reflection reviewed them
                self.memory.review(mem["id"], rating=3)
                reinforced += 1
            except Exception:
                continue
        return reinforced

    def _store_lessons(self, lessons: list, reflection_id: str) -> None:
        """Store extracted lessons as new memories."""
        if not self.memory or not lessons:
            return

        for lesson in lessons[:5]:  # Cap at 5 new memories per reflection
            try:
                self.memory.add(
                    content=lesson,
                    metadata={
                        "source": "reflection",
                        "reflection_id": reflection_id,
                        "type": "lesson",
                    },
                )
            except Exception:
                continue

    def _fallback_synthesis(self, agent_outputs: dict) -> str:
        """Build synthesis from individual agent outputs when swarm synthesis fails."""
        if not agent_outputs:
            return "[No agent outputs to synthesize]"

        parts = []
        for role, output in agent_outputs.items():
            if output and not output.startswith("["):
                parts.append(f"## {role}\n{output}")

        return "\n\n".join(parts) if parts else "[All agents returned empty results]"


# =============================================================================
# CLI
# =============================================================================

def main():
    import argparse

    parser = argparse.ArgumentParser(description="Paradise City Reflection Agent")
    parser.add_argument("--topic", "-t", help="Focus topic for reflection")
    parser.add_argument("--depth", "-d", type=int, default=1, choices=[1, 2, 3, 4],
                        help="Reflection depth (1=basic, 4=expert)")
    parser.add_argument("--dry-run", action="store_true", help="Preview only, don't spawn agents")
    args = parser.parse_args()

    agent = ReflectionAgent()
    result = asyncio.run(agent.reflect(
        topic=args.topic,
        depth=args.depth,
        dry_run=args.dry_run,
    ))

    print(f"\n{'='*60}")
    print(f"Reflection: {result.reflection_id}")
    print(f"{'='*60}")
    if result.topic:
        print(f"Topic: {result.topic}")
    print(f"Memories reviewed: {result.memories_reviewed}")
    print(f"Memories reinforced: {result.memories_reinforced}")
    print(f"Lessons extracted: {len(result.lessons_extracted)}")
    if result.special_id:
        print(f"Special ID: {result.special_id}")
    print(f"\n{result.synthesis}")


if __name__ == "__main__":
    main()
