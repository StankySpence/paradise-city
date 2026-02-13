#!/usr/bin/env python3
"""
Infrastructure Briefing Room

Assembles context packets for agents before they start work.
Pulls from Factory state, decisions, patterns, and Memory (Cognee).

Usage:
    python briefing.py assemble --agent researcher --building library --max-tokens 500
    python briefing.py assemble --agent implementer --building factory --context '{"task": "add auth"}'
    python briefing.py preview --agent reviewer --building testtrack
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any

# Paths
FACTORY_ROOT = Path.home() / ".autonomous" / "factory"
PARADISE_CITY_ROOT = Path.home() / ".autonomous" / "paradise-city"
TEMPLATES_DIR = Path(__file__).parent / "templates"

# Building to data source mapping (v3 Annexes architecture)
BUILDING_SOURCES = {
    # Command Annex
    "controltower": {
        "state_dir": PARADISE_CITY_ROOT / "controltower",
        "decisions_db": PARADISE_CITY_ROOT / "controltower" / "decisions.db",
        "patterns_db": FACTORY_ROOT / "patterns.db",
    },
    # Port Annex (replaces academy in V3)
    "immigration": {
        "state_dir": PARADISE_CITY_ROOT / "immigration",
        "decisions_db": FACTORY_ROOT / "decisions.db",
        "patterns_db": FACTORY_ROOT / "patterns.db",
    },
    "customs": {
        "state_dir": PARADISE_CITY_ROOT / "customs",
        "decisions_db": FACTORY_ROOT / "decisions.db",
        "patterns_db": FACTORY_ROOT / "patterns.db",
    },
    "port": {
        "state_dir": PARADISE_CITY_ROOT / "port",
        "decisions_db": FACTORY_ROOT / "decisions.db",
        "patterns_db": FACTORY_ROOT / "patterns.db",
    },
    "embassy": {
        "state_dir": PARADISE_CITY_ROOT / "embassy",
        "decisions_db": FACTORY_ROOT / "decisions.db",
        "patterns_db": FACTORY_ROOT / "patterns.db",
    },
    # Factory Annex
    "factory": {
        "state_dir": FACTORY_ROOT,
        "decisions_db": FACTORY_ROOT / "decisions.db",
        "patterns_db": FACTORY_ROOT / "patterns.db",
    },
    "rnd": {
        "state_dir": PARADISE_CITY_ROOT / "rnd",
        "decisions_db": FACTORY_ROOT / "decisions.db",
        "patterns_db": FACTORY_ROOT / "patterns.db",
    },
    # QA Annex
    "testtrack": {
        "state_dir": PARADISE_CITY_ROOT / "testtrack",
        "decisions_db": FACTORY_ROOT / "decisions.db",
        "patterns_db": FACTORY_ROOT / "patterns.db",
    },
    "repairshop": {
        "state_dir": PARADISE_CITY_ROOT / "repairshop",
        "decisions_db": FACTORY_ROOT / "decisions.db",
        "patterns_db": FACTORY_ROOT / "patterns.db",
    },
    # Commons Annex
    "memory": {
        "state_dir": PARADISE_CITY_ROOT / "memory",
        "decisions_db": FACTORY_ROOT / "decisions.db",
        "patterns_db": FACTORY_ROOT / "patterns.db",
    },
    "museum": {
        "state_dir": PARADISE_CITY_ROOT / "museum",
        "decisions_db": FACTORY_ROOT / "decisions.db",
        "patterns_db": FACTORY_ROOT / "patterns.db",
    },
    "postal": {
        "state_dir": PARADISE_CITY_ROOT / "postal",
        "decisions_db": FACTORY_ROOT / "decisions.db",
        "patterns_db": FACTORY_ROOT / "patterns.db",
    },
    "infrastructure": {
        "state_dir": PARADISE_CITY_ROOT / "infrastructure",
        "decisions_db": FACTORY_ROOT / "decisions.db",
        "patterns_db": FACTORY_ROOT / "patterns.db",
    },
    "streetsweeper": {
        "state_dir": PARADISE_CITY_ROOT / "streetsweeper",
        "decisions_db": FACTORY_ROOT / "decisions.db",
        "patterns_db": FACTORY_ROOT / "patterns.db",
    },
}

# Approximate token estimation (rough: 4 chars = 1 token)
CHARS_PER_TOKEN = 4


@dataclass
class BriefingPacket:
    """Context packet for an agent."""

    agent_type: str
    building: str
    context: dict = field(default_factory=dict)
    recent_decisions: list = field(default_factory=list)
    relevant_patterns: list = field(default_factory=list)
    current_state: dict = field(default_factory=dict)
    memory_context: dict = field(default_factory=dict)
    token_count: int = 0
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        """Convert to serializable dict."""
        return {
            "agent_type": self.agent_type,
            "building": self.building,
            "context": self.context,
            "recent_decisions": self.recent_decisions,
            "relevant_patterns": self.relevant_patterns,
            "current_state": self.current_state,
            "memory_context": self.memory_context,
            "token_count": self.token_count,
            "created_at": self.created_at.isoformat(),
        }


class BriefingAssembler:
    """Assembles briefing packets for agents."""

    def __init__(self):
        self.templates_dir = TEMPLATES_DIR
        self._ensure_dirs()

    def _ensure_dirs(self):
        """Create required directories."""
        self.templates_dir.mkdir(parents=True, exist_ok=True)
        (PARADISE_CITY_ROOT / "infrastructure" / "briefing").mkdir(
            parents=True, exist_ok=True
        )

    def _estimate_tokens(self, text: str) -> int:
        """Rough token estimation."""
        return len(text) // CHARS_PER_TOKEN

    def assemble(
        self,
        agent_type: str,
        building: str,
        task_context: Optional[dict] = None,
        max_tokens: int = 500,
    ) -> BriefingPacket:
        """
        Assemble a briefing packet for an agent.

        Args:
            agent_type: Type of agent (researcher, implementer, reviewer, debugger)
            building: Building to get state from (factory, library, testtrack, etc.)
            task_context: Optional task-specific context
            max_tokens: Maximum token budget for the briefing

        Returns:
            BriefingPacket with assembled context
        """
        packet = BriefingPacket(
            agent_type=agent_type,
            building=building,
            context=task_context or {},
        )

        # Budget allocation (percentages)
        state_budget = int(max_tokens * 0.25)
        decisions_budget = int(max_tokens * 0.25)
        patterns_budget = int(max_tokens * 0.25)
        memory_budget = int(max_tokens * 0.25)

        # 1. Get current state from building
        packet.current_state = self._get_building_state(building)
        packet.current_state = self._apply_token_budget(
            packet.current_state, state_budget
        )

        # 2. Get recent decisions (last 5)
        packet.recent_decisions = self._get_recent_decisions(building, limit=5)
        packet.recent_decisions = self._trim_list_to_budget(
            packet.recent_decisions, decisions_budget
        )

        # 3. Get relevant patterns from patterns.py
        packet.relevant_patterns = self._get_relevant_patterns(
            task_context or {}, limit=3
        )
        packet.relevant_patterns = self._trim_list_to_budget(
            packet.relevant_patterns, patterns_budget
        )

        # 4. Get memory context from Memory building
        packet.memory_context = self._get_memory_context(
            agent_type, task_context
        )
        packet.memory_context = self._apply_token_budget(
            packet.memory_context, memory_budget
        )

        # Calculate total token count
        full_text = json.dumps(packet.to_dict())
        packet.token_count = self._estimate_tokens(full_text)

        return packet

    def _get_building_state(self, building: str) -> dict:
        """Get current state from a building."""
        sources = BUILDING_SOURCES.get(building, {})
        state_dir = sources.get("state_dir")

        if not state_dir or not state_dir.exists():
            return {"status": "unknown", "building": building}

        state = {
            "building": building,
            "path": str(state_dir),
        }

        # Check for common state files
        if building == "factory":
            # Factory-specific state
            config_file = state_dir / "config.json"
            if config_file.exists():
                try:
                    state["config"] = json.loads(config_file.read_text())
                except json.JSONDecodeError:
                    state["config"] = {}

            # Check heat levels
            heat_dir = state_dir / "heat"
            if heat_dir.exists():
                activity_log = heat_dir / "activity.jsonl"
                if activity_log.exists():
                    lines = activity_log.read_text().strip().split("\n")
                    if lines and lines[-1]:
                        try:
                            state["last_activity"] = json.loads(lines[-1])
                        except json.JSONDecodeError:
                            pass

            # Count active tickets
            tickets_dir = state_dir / "tickets" / "active"
            if tickets_dir.exists():
                state["active_tickets"] = len(list(tickets_dir.glob("*.json")))

            # Count pending passes
            passes_dir = state_dir / "passes" / "pending"
            if passes_dir.exists():
                state["pending_passes"] = len(list(passes_dir.glob("*.json")))

        else:
            # Generic building state
            for state_file in state_dir.glob("*.json"):
                if state_file.name.startswith("."):
                    continue
                try:
                    state[state_file.stem] = json.loads(state_file.read_text())
                except json.JSONDecodeError:
                    continue
                # Only load first 3 files to avoid bloat
                if len(state) > 5:
                    break

        return state

    def _get_recent_decisions(self, building: str, limit: int = 5) -> list:
        """Get recent decisions."""
        sources = BUILDING_SOURCES.get(building, {})
        db_path = sources.get("decisions_db")

        if not db_path or not db_path.exists():
            return []

        try:
            with sqlite3.connect(db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute(
                    """
                    SELECT id, ticket_id, title, choice, reasoning,
                           context_for_future, created_at
                    FROM decisions
                    WHERE choice != 'PENDING'
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (limit,),
                )

                return [
                    {
                        "id": row["id"],
                        "ticket_id": row["ticket_id"],
                        "title": row["title"],
                        "choice": row["choice"],
                        "reasoning": (row["reasoning"] or "")[:200],
                        "context": row["context_for_future"],
                        "created_at": row["created_at"],
                    }
                    for row in cursor.fetchall()
                ]
        except (sqlite3.Error, KeyError):
            return []

    def _get_relevant_patterns(
        self, task_context: dict, limit: int = 3
    ) -> list:
        """Get patterns relevant to the task."""
        # Build query from task context
        query_parts = []
        if task_context:
            if "task" in task_context:
                query_parts.append(str(task_context["task"]))
            if "keywords" in task_context:
                query_parts.extend(task_context["keywords"])
            if "description" in task_context:
                query_parts.append(str(task_context["description"]))

        query = " ".join(query_parts)
        if not query:
            return []

        # Check patterns database
        patterns_db = FACTORY_ROOT / "patterns.db"
        if not patterns_db.exists():
            return []

        try:
            with sqlite3.connect(patterns_db) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute(
                    """
                    SELECT id, pattern_type, station, keywords, description,
                           solution, occurrences
                    FROM patterns
                    ORDER BY occurrences DESC
                    LIMIT ?
                    """,
                    (limit * 2,),  # Get more to filter
                )

                results = []
                keywords = set(query.lower().split())

                for row in cursor.fetchall():
                    try:
                        row_keywords = set(json.loads(row["keywords"]))
                    except (json.JSONDecodeError, TypeError):
                        row_keywords = set()

                    # Score by keyword overlap
                    score = len(keywords & row_keywords)
                    if score > 0 or len(results) < limit:
                        results.append(
                            {
                                "type": row["pattern_type"],
                                "station": row["station"],
                                "description": (row["description"] or "")[:150],
                                "solution": (row["solution"] or "")[:100],
                                "occurrences": row["occurrences"],
                                "score": score,
                            }
                        )

                # Sort by score and return top results
                results.sort(key=lambda x: (-x["score"], -x["occurrences"]))
                return results[:limit]

        except (sqlite3.Error, KeyError):
            return []

    def _get_memory_context(
        self, agent_type: str, task_context: Optional[dict]
    ) -> dict:
        """Get context from Memory building."""
        context = {}

        try:
            from memory import Memory

            memory = Memory()

            # Get recent learnings
            recent = memory.recent(limit=3)
            if recent:
                context["recent_learnings"] = [
                    {
                        "content": r["content"][:200],
                        "source": r.get("metadata", {}).get("source", "unknown"),
                    }
                    for r in recent
                ]

            # Get stats
            stats = memory.stats()
            context["stats"] = {
                "total_memories": stats.get("total_memories", 0),
                "avg_retrievability": stats.get("avg_retrievability", 0),
            }

        except ImportError:
            # Memory building not available
            context["error"] = "Memory building not installed"
        except Exception as e:
            # Graceful degradation
            context["error"] = str(e)[:100]

        return context

    def _apply_token_budget(self, content: dict, max_tokens: int) -> dict:
        """Trim content to fit token budget."""
        current_tokens = self._estimate_tokens(json.dumps(content))

        if current_tokens <= max_tokens:
            return content

        # Progressively remove or truncate fields
        result = {}
        remaining_budget = max_tokens

        for key, value in content.items():
            value_str = json.dumps(value)
            value_tokens = self._estimate_tokens(value_str)

            if value_tokens <= remaining_budget:
                result[key] = value
                remaining_budget -= value_tokens
            elif remaining_budget > 20:
                # Truncate the value
                if isinstance(value, str):
                    chars_to_keep = remaining_budget * CHARS_PER_TOKEN
                    result[key] = value[:chars_to_keep] + "..."
                elif isinstance(value, dict):
                    # Just keep first key
                    first_key = next(iter(value), None)
                    if first_key:
                        result[key] = {first_key: value[first_key]}
                remaining_budget = 0
            else:
                break

        return result

    def _trim_list_to_budget(self, items: list, max_tokens: int) -> list:
        """Trim a list to fit token budget."""
        result = []
        remaining_budget = max_tokens

        for item in items:
            item_str = json.dumps(item)
            item_tokens = self._estimate_tokens(item_str)

            if item_tokens <= remaining_budget:
                result.append(item)
                remaining_budget -= item_tokens
            else:
                break

        return result

    def get_template(self, building: str) -> Dict[str, Any]:
        """
        Get building-specific briefing template.

        Returns a template dict with building-specific context structure.
        Templates define what fields are included in briefings for each building.

        Args:
            building: Building name (factory, controltower, rnd, etc.)

        Returns:
            Dict with template structure including:
            - fields: list of field names to include
            - context_sources: dict mapping field names to data sources
            - priorities: dict of field priorities for token budgeting
        """
        # Building-specific templates
        templates = {
            "factory": {
                "fields": [
                    "active_ticket_count",
                    "pending_passes",
                    "worker_health",
                    "heat_level",
                    "recent_completions",
                ],
                "context_sources": {
                    "active_ticket_count": "tickets/active/",
                    "pending_passes": "passes/pending/",
                    "worker_health": "health/",
                    "heat_level": "heat/activity.jsonl",
                    "recent_completions": "decisions.db",
                },
                "priorities": {
                    "active_ticket_count": 1.0,
                    "pending_passes": 0.8,
                    "worker_health": 0.6,
                    "heat_level": 0.5,
                    "recent_completions": 0.7,
                },
            },
            "controltower": {
                "fields": [
                    "active_directives",
                    "pending_decisions",
                    "trust_levels",
                    "governor_budget",
                    "radar_alerts",
                ],
                "context_sources": {
                    "active_directives": "directives/",
                    "pending_decisions": "decisions/pending/",
                    "trust_levels": "trust.db",
                    "governor_budget": "governor/budget.json",
                    "radar_alerts": "radar/alerts/",
                },
                "priorities": {
                    "active_directives": 1.0,
                    "pending_decisions": 0.9,
                    "trust_levels": 0.7,
                    "governor_budget": 0.6,
                    "radar_alerts": 0.8,
                },
            },
            "rnd": {
                "fields": [
                    "recent_discoveries",
                    "active_research",
                    "pattern_count",
                    "hypothesis_pipeline",
                    "insight_backlog",
                ],
                "context_sources": {
                    "recent_discoveries": "discoveries/",
                    "active_research": "research/active/",
                    "pattern_count": "patterns.db",
                    "hypothesis_pipeline": "hypotheses/",
                    "insight_backlog": "insights/pending/",
                },
                "priorities": {
                    "recent_discoveries": 1.0,
                    "active_research": 0.9,
                    "pattern_count": 0.5,
                    "hypothesis_pipeline": 0.7,
                    "insight_backlog": 0.6,
                },
            },
            "testtrack": {
                "fields": [
                    "test_suites",
                    "recent_results",
                    "coverage_metrics",
                    "flaky_tests",
                    "regression_alerts",
                ],
                "context_sources": {
                    "test_suites": "suites/",
                    "recent_results": "results/",
                    "coverage_metrics": "coverage.json",
                    "flaky_tests": "flaky.db",
                    "regression_alerts": "alerts/",
                },
                "priorities": {
                    "test_suites": 0.7,
                    "recent_results": 1.0,
                    "coverage_metrics": 0.6,
                    "flaky_tests": 0.8,
                    "regression_alerts": 0.9,
                },
            },
            "repairshop": {
                "fields": [
                    "open_cases",
                    "triage_queue",
                    "recent_fixes",
                    "root_cause_patterns",
                    "tooling_status",
                ],
                "context_sources": {
                    "open_cases": "cases/open/",
                    "triage_queue": "triage/",
                    "recent_fixes": "cases/resolved/",
                    "root_cause_patterns": "patterns.db",
                    "tooling_status": "tools/status.json",
                },
                "priorities": {
                    "open_cases": 1.0,
                    "triage_queue": 0.9,
                    "recent_fixes": 0.7,
                    "root_cause_patterns": 0.8,
                    "tooling_status": 0.5,
                },
            },
            "postal": {
                "fields": [
                    "pending_approvals",
                    "escalation_queue",
                    "slack_activity",
                    "recent_notifications",
                    "routing_rules",
                ],
                "context_sources": {
                    "pending_approvals": "approvals/pending/",
                    "escalation_queue": "escalations/",
                    "slack_activity": "slack/activity.jsonl",
                    "recent_notifications": "notifications/",
                    "routing_rules": "routing.json",
                },
                "priorities": {
                    "pending_approvals": 1.0,
                    "escalation_queue": 0.9,
                    "slack_activity": 0.6,
                    "recent_notifications": 0.7,
                    "routing_rules": 0.5,
                },
            },
            "memory": {
                "fields": [
                    "total_memories",
                    "due_reviews",
                    "recent_learnings",
                    "prospective_intentions",
                    "decay_stats",
                ],
                "context_sources": {
                    "total_memories": "v2/core/",
                    "due_reviews": "v2/decay/",
                    "recent_learnings": "learnings.db",
                    "prospective_intentions": "v2/prospective/",
                    "decay_stats": "v2/decay/stats.json",
                },
                "priorities": {
                    "total_memories": 0.6,
                    "due_reviews": 1.0,
                    "recent_learnings": 0.9,
                    "prospective_intentions": 0.8,
                    "decay_stats": 0.5,
                },
            },
        }

        # Return building-specific template or generic fallback
        return templates.get(
            building,
            {
                "fields": ["state", "recent_activity"],
                "context_sources": {"state": ".", "recent_activity": "activity.jsonl"},
                "priorities": {"state": 1.0, "recent_activity": 0.8},
            },
        )

    def render_briefing(self, building: str, context: Dict[str, Any]) -> str:
        """
        Render a building-specific briefing with provided context.

        Takes building name and context dict, renders a formatted briefing
        using the building's template and actual runtime data.

        Args:
            building: Building name
            context: Context dict with field values (from get_template fields)

        Returns:
            Formatted briefing string ready for agent consumption
        """
        template = self.get_template(building)

        # Build briefing sections
        sections = []

        # Header
        sections.append(f"# {building.upper()} Briefing")
        sections.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        sections.append("")

        # Building-specific context sections
        for field in template["fields"]:
            if field in context:
                value = context[field]
                # Format field name as title
                field_title = field.replace("_", " ").title()
                sections.append(f"## {field_title}")

                # Format value based on type
                if isinstance(value, (dict, list)):
                    sections.append("```json")
                    sections.append(json.dumps(value, indent=2))
                    sections.append("```")
                elif isinstance(value, (int, float)):
                    sections.append(f"**{value}**")
                else:
                    sections.append(str(value))
                sections.append("")

        # Footer
        sections.append("---")
        sections.append(f"*Briefing template: {building}*")

        return "\n".join(sections)

    def to_prompt(self, packet: BriefingPacket) -> str:
        """Convert briefing packet to prompt string."""
        # Load template if available
        template_path = self.templates_dir / f"{packet.agent_type}.md"
        if template_path.exists():
            template = template_path.read_text()
        else:
            template = self._default_template()

        # Substitute variables
        prompt = template.replace("{{agent_type}}", packet.agent_type)
        prompt = prompt.replace("{{building}}", packet.building)
        prompt = prompt.replace(
            "{{task_context}}", json.dumps(packet.context, indent=2)
        )
        prompt = prompt.replace(
            "{{current_state}}", json.dumps(packet.current_state, indent=2)
        )
        prompt = prompt.replace(
            "{{recent_decisions}}", self._format_decisions(packet.recent_decisions)
        )
        prompt = prompt.replace(
            "{{relevant_patterns}}", self._format_patterns(packet.relevant_patterns)
        )
        prompt = prompt.replace(
            "{{memory_context}}",
            json.dumps(packet.memory_context, indent=2),
        )
        prompt = prompt.replace("{{token_count}}", str(packet.token_count))
        prompt = prompt.replace(
            "{{created_at}}", packet.created_at.strftime("%Y-%m-%d %H:%M:%S")
        )

        return prompt

    def _default_template(self) -> str:
        """Default briefing template."""
        return """# Agent Briefing

**Agent Type:** {{agent_type}}
**Building:** {{building}}
**Created:** {{created_at}}
**Token Budget:** {{token_count}}

## Task Context
```json
{{task_context}}
```

## Current State
```json
{{current_state}}
```

## Recent Decisions
{{recent_decisions}}

## Relevant Patterns
{{relevant_patterns}}

## Memory Context
```json
{{memory_context}}
```

---
*Briefing assembled by Paradise City Infrastructure*
"""

    def _format_decisions(self, decisions: list) -> str:
        """Format decisions for prompt."""
        if not decisions:
            return "No recent decisions found."

        lines = []
        for d in decisions:
            lines.append(f"- **{d.get('title', 'Untitled')}**: {d.get('choice', '?')}")
            if d.get("reasoning"):
                lines.append(f"  Reason: {d['reasoning'][:100]}...")
            if d.get("context"):
                lines.append(f"  Context: {d['context'][:100]}...")
        return "\n".join(lines)

    def _format_patterns(self, patterns: list) -> str:
        """Format patterns for prompt."""
        if not patterns:
            return "No relevant patterns found."

        lines = []
        for p in patterns:
            ptype = p.get("type", "unknown")
            icon = "+" if ptype == "success" else "-" if ptype == "failure" else "?"
            lines.append(f"{icon} [{p.get('station', 'any')}] {p.get('description', 'N/A')}")
            if p.get("solution"):
                lines.append(f"  Solution: {p['solution']}")
        return "\n".join(lines)

    def preview(
        self,
        agent_type: str,
        building: str,
        task_context: Optional[dict] = None,
    ) -> str:
        """Preview a briefing without applying token budget."""
        packet = self.assemble(
            agent_type=agent_type,
            building=building,
            task_context=task_context,
            max_tokens=10000,  # Large budget for preview
        )
        return self.to_prompt(packet)


# Alias for backwards compatibility
Briefing = BriefingAssembler


def main():
    parser = argparse.ArgumentParser(
        description="Infrastructure Briefing Room",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python briefing.py assemble --agent researcher --building library
    python briefing.py assemble --agent implementer --building factory --context '{"task": "add auth"}'
    python briefing.py preview --agent reviewer --building testtrack
        """,
    )
    subparsers = parser.add_subparsers(dest="command")

    # assemble command
    assemble_parser = subparsers.add_parser(
        "assemble", help="Assemble a briefing packet"
    )
    assemble_parser.add_argument(
        "--agent", "-a", required=True, help="Agent type (researcher, implementer, reviewer, debugger)"
    )
    assemble_parser.add_argument(
        "--building", "-b", required=True, help="Building to get context from"
    )
    assemble_parser.add_argument(
        "--context", "-c", help="Task context as JSON string"
    )
    assemble_parser.add_argument(
        "--max-tokens", "-t", type=int, default=500, help="Maximum tokens (default: 500)"
    )
    assemble_parser.add_argument(
        "--json", action="store_true", help="Output as JSON instead of prompt"
    )

    # preview command
    preview_parser = subparsers.add_parser(
        "preview", help="Preview a briefing (no token limit)"
    )
    preview_parser.add_argument(
        "--agent", "-a", required=True, help="Agent type"
    )
    preview_parser.add_argument(
        "--building", "-b", required=True, help="Building name"
    )
    preview_parser.add_argument(
        "--context", "-c", help="Task context as JSON string"
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    assembler = BriefingAssembler()

    if args.command == "assemble":
        task_context = None
        if args.context:
            try:
                task_context = json.loads(args.context)
            except json.JSONDecodeError:
                print(f"Error: Invalid JSON in --context: {args.context}")
                return

        packet = assembler.assemble(
            agent_type=args.agent,
            building=args.building,
            task_context=task_context,
            max_tokens=args.max_tokens,
        )

        if args.json:
            print(json.dumps(packet.to_dict(), indent=2))
        else:
            print(assembler.to_prompt(packet))

    elif args.command == "preview":
        task_context = None
        if args.context:
            try:
                task_context = json.loads(args.context)
            except json.JSONDecodeError:
                print(f"Error: Invalid JSON in --context: {args.context}")
                return

        print(assembler.preview(args.agent, args.building, task_context))


if __name__ == "__main__":
    main()
