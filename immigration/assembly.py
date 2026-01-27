#!/usr/bin/env python3
"""
Immigration Agent Assembly

Assembles agents by combining: context + reasoning mode + model + building assignment.
Produces ready-to-spawn agent configurations for Claude Code Task tool.

Moved from Academy to Immigration as part of the building reorganization.

Usage:
    python -m immigration.assembly build --type researcher --building library
    python -m immigration.assembly build --type implementer --building factory --mode 47
    python -m immigration.assembly build --type debugger --building repairshop --context '{"error": "..."}'
    python -m immigration.assembly swarm --profile AUDIT --context '{"target": "paradise-city"}'
    python -m immigration.assembly prompt --type researcher --building library
"""

import argparse
import json
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

# Add infrastructure to path for BriefingAssembler
sys.path.insert(0, str(Path(__file__).parent.parent / "infrastructure"))
try:
    from briefing import BriefingAssembler, BriefingPacket
except ImportError:
    # Fallback if running standalone
    BriefingAssembler = None
    BriefingPacket = None

# Import tier routing components from customs (Phase 2 location)
try:
    from customs.availability import check_availability, is_model_available
    from customs.human_review import get_reviewer, is_human_facing
    from customs.models import ModelSpec, get_model
    from customs.quality import check_quality, should_escalate
    from customs.routing import get_routing_result, route_task
    from customs.tier_escalation import get_escalator
    TIER_ROUTING_AVAILABLE = True
except ImportError:
    # Try legacy academy location
    try:
        from academy.availability import check_availability, is_model_available
        from academy.human_review import get_reviewer, is_human_facing
        from academy.models import ModelSpec, get_model
        from academy.quality import check_quality, should_escalate
        from academy.tier_escalation import get_escalator
        from academy.tier_routing import get_routing_result, route_task
        TIER_ROUTING_AVAILABLE = True
    except ImportError:
        TIER_ROUTING_AVAILABLE = False

# Paths
IMMIGRATION_ROOT = Path.home() / ".autonomous" / "paradise-city" / "immigration"
CATALOG_DIR = IMMIGRATION_ROOT / "catalog"
PREAMBLES_DIR = IMMIGRATION_ROOT / "preambles"
ROSTER_DIR = IMMIGRATION_ROOT / "roster"
# Charters directory (symlinks to each building's PROTOCOL.md)
CHARTERS_DIR = Path(__file__).parent / "charters"

# Swarm profiles from ARCHITECTURE.md
SWARM_PROFILES = {
    "AUDIT": {
        "description": "What's wrong with this?",
        "modes": [79, 41, 43, 80],  # Adversarial, Diagnostic, Systems, Debiasing
        "agents": [
            {"type": "researcher", "model": "sonnet", "mode": 79},  # Adversarial
            {"type": "researcher", "model": "sonnet", "mode": 41},  # Diagnostic
            {"type": "researcher", "model": "sonnet", "mode": 43},  # Systems
            {"type": "researcher", "model": "sonnet", "mode": 80},  # Debiasing
        ],
    },
    "IDEATION": {
        "description": "What features should we add?",
        "modes": [14, 13, 17, 59],  # Analogical, Abductive, Simplicity, Dialectical
        "agents": [
            {"type": "researcher", "model": "sonnet", "mode": 14},
            {"type": "researcher", "model": "sonnet", "mode": 13},
            {"type": "researcher", "model": "haiku", "mode": 17},
            {"type": "researcher", "model": "sonnet", "mode": 59},
        ],
    },
    "DECISION": {
        "description": "Should we do X or Y?",
        "modes": [45, 11, 49, 46],  # Decision-theoretic, Bayesian, Robust, Utility
        "agents": [
            {"type": "researcher", "model": "sonnet", "mode": 45},
            {"type": "researcher", "model": "sonnet", "mode": 11},
            {"type": "researcher", "model": "sonnet", "mode": 49},
            {"type": "reviewer", "model": "haiku", "mode": 46},
        ],
    },
    "POSTMORTEM": {
        "description": "Why did this fail?",
        "modes": [39, 37, 40, 73],  # Counterfactual, Causal, Mechanistic, Temporal
        "agents": [
            {"type": "debugger", "model": "sonnet", "mode": 39},
            {"type": "debugger", "model": "sonnet", "mode": 37},
            {"type": "researcher", "model": "sonnet", "mode": 40},
            {"type": "researcher", "model": "haiku", "mode": 73},
        ],
    },
    "STRATEGY": {
        "description": "What's our competitive move?",
        "modes": [55, 43, 42, 63],  # Game-theoretic, Systems, Model-based, Sensemaking
        "agents": [
            {"type": "researcher", "model": "opus", "mode": 55},
            {"type": "researcher", "model": "sonnet", "mode": 43},
            {"type": "researcher", "model": "sonnet", "mode": 42},
            {"type": "reviewer", "model": "haiku", "mode": 63},
        ],
    },
    "RISK": {
        "description": "What could go wrong?",
        "modes": [79, 49, 20, 50],  # Adversarial, Robust, Proportional, Prudential
        "agents": [
            {"type": "researcher", "model": "sonnet", "mode": 79},
            {"type": "researcher", "model": "sonnet", "mode": 49},
            {"type": "reviewer", "model": "haiku", "mode": 20},
            {"type": "reviewer", "model": "haiku", "mode": 50},
        ],
    },
}

# Mode clusters from ARCHITECTURE.md
MODE_CLUSTERS = {
    "DIAGNOSTIC": {
        "description": "Find what's wrong",
        "modes": [13, 37, 39, 40, 41],
    },
    "CRITICAL": {
        "description": "Stress test ideas",
        "modes": [35, 49, 79, 80],
    },
    "GENERATIVE": {
        "description": "Create new ideas",
        "modes": [9, 14, 15, 17],
    },
    "PREDICTIVE": {
        "description": "Forecast outcomes",
        "modes": [10, 11, 18, 19],
    },
    "SYSTEMIC": {
        "description": "See big picture",
        "modes": [29, 42, 43],
    },
    "STRATEGIC": {
        "description": "Plan actions",
        "modes": [45, 46, 47, 55, 57],
    },
    "NORMATIVE": {
        "description": "Evaluate values",
        "modes": [35, 65, 72, 77],
    },
    "META": {
        "description": "Reason about reasoning",
        "modes": [59, 63, 75, 76],
    },
}


@dataclass
class ReasoningMode:
    """A reasoning mode from the 80-mode NTM taxonomy."""

    mode_id: int
    name: str
    cluster: str
    preamble: str
    tier: int  # 1-4 complexity tier
    keywords: list = field(default_factory=list)


class SkillTree:
    """Manages the catalog of 80 reasoning modes."""

    def __init__(self):
        self.modes: dict[int, ReasoningMode] = {}
        self._load_modes()

    def _load_modes(self):
        """Load modes from catalog or use built-in defaults."""
        modes_file = CATALOG_DIR / "modes.json"
        if modes_file.exists():
            try:
                data = json.loads(modes_file.read_text())
                for mode_data in data.get("modes", []):
                    mode = ReasoningMode(
                        mode_id=mode_data["id"],
                        name=mode_data["name"],
                        cluster=mode_data.get("cluster", "META"),
                        preamble=mode_data.get("preamble", ""),
                        tier=mode_data.get("tier", 2),
                        keywords=mode_data.get("keywords", []),
                    )
                    self.modes[mode.mode_id] = mode
            except (json.JSONDecodeError, KeyError):
                self._load_defaults()
        else:
            self._load_defaults()

    def _load_defaults(self):
        """Load essential default modes."""
        defaults = [
            # DIAGNOSTIC cluster
            (9, "Inductive", "GENERATIVE", 2, ["patterns", "generalization"]),
            (10, "Statistical", "PREDICTIVE", 2, ["data", "probability"]),
            (11, "Bayesian", "PREDICTIVE", 3, ["probability", "updating"]),
            (13, "Abductive", "DIAGNOSTIC", 3, ["hypothesis", "inference"]),
            (14, "Analogical", "GENERATIVE", 2, ["similarity", "transfer"]),
            (15, "Case-based", "GENERATIVE", 2, ["precedent", "examples"]),
            (17, "Simplicity", "GENERATIVE", 1, ["parsimony", "elegance"]),
            (18, "Reference-class", "PREDICTIVE", 2, ["base-rate", "outside-view"]),
            (19, "Fermi", "PREDICTIVE", 2, ["estimation", "decomposition"]),
            (20, "Proportional", "STRATEGIC", 1, ["balance", "appropriate"]),
            (29, "Qualitative", "SYSTEMIC", 2, ["dynamics", "feedback"]),
            (35, "Argumentation", "CRITICAL", 2, ["debate", "positions"]),
            (37, "Causal", "DIAGNOSTIC", 3, ["cause", "effect", "mechanism"]),
            (39, "Counterfactual", "DIAGNOSTIC", 3, ["alternative", "what-if"]),
            (40, "Mechanistic", "DIAGNOSTIC", 3, ["how", "process"]),
            (41, "Diagnostic", "DIAGNOSTIC", 2, ["symptoms", "root-cause"]),
            (42, "Model-based", "SYSTEMIC", 3, ["simulation", "abstraction"]),
            (43, "Systems", "SYSTEMIC", 3, ["holistic", "interconnected"]),
            (45, "Decision-theoretic", "STRATEGIC", 3, ["utility", "choice"]),
            (46, "Utility", "STRATEGIC", 2, ["value", "preference"]),
            (47, "Planning", "STRATEGIC", 2, ["sequence", "strategy"]),
            (49, "Robust", "CRITICAL", 3, ["resilient", "failure-tolerant"]),
            (50, "Prudential", "STRATEGIC", 2, ["caution", "risk-aware"]),
            (55, "Game-theoretic", "STRATEGIC", 4, ["competition", "equilibrium"]),
            (57, "Strategic", "STRATEGIC", 3, ["advantage", "positioning"]),
            (59, "Dialectical", "META", 3, ["thesis", "synthesis"]),
            (63, "Sensemaking", "META", 2, ["interpretation", "meaning"]),
            (65, "Deontic", "NORMATIVE", 2, ["obligation", "permission"]),
            (72, "Ethical", "NORMATIVE", 3, ["values", "principles"]),
            (73, "Temporal", "DIAGNOSTIC", 2, ["time", "sequence", "history"]),
            (75, "Meta-reasoning", "META", 4, ["reasoning-about-reasoning"]),
            (76, "Calibration", "META", 3, ["confidence", "accuracy"]),
            (77, "Reflective", "NORMATIVE", 3, ["self-aware", "introspection"]),
            (79, "Adversarial", "CRITICAL", 3, ["attack", "weakness"]),
            (80, "Debiasing", "CRITICAL", 3, ["blind-spots", "assumptions"]),
        ]

        for mode_id, name, cluster, tier, keywords in defaults:
            preamble = self._generate_preamble(mode_id, name, cluster)
            self.modes[mode_id] = ReasoningMode(
                mode_id=mode_id,
                name=name,
                cluster=cluster,
                preamble=preamble,
                tier=tier,
                keywords=keywords,
            )

    def _generate_preamble(self, mode_id: int, name: str, cluster: str) -> str:
        """Generate a preamble for a reasoning mode."""
        preamble_file = PREAMBLES_DIR / f"mode_{mode_id}.md"
        if preamble_file.exists():
            return preamble_file.read_text()

        # Generate default preamble based on mode type
        cluster_desc = MODE_CLUSTERS.get(cluster, {}).get("description", "analyze")
        return f"""You are operating in **{name} Reasoning Mode** (Mode #{mode_id}).

Your primary objective is to {cluster_desc.lower()}.

In this mode:
- Focus on {name.lower()} analysis and thinking patterns
- Apply the principles of {cluster.lower()} reasoning
- Be thorough but concise in your analysis

Think step by step using {name.lower()} reasoning."""

    def get(self, mode_id: int) -> Optional[ReasoningMode]:
        """Get a mode by ID."""
        return self.modes.get(mode_id)

    def suggest_mode(self, agent_type: str, task_context: dict) -> int:
        """Suggest the best mode for a given agent type and task."""
        # Default modes by agent type
        defaults = {
            "researcher": 41,  # Diagnostic
            "implementer": 47,  # Planning
            "reviewer": 35,  # Argumentation
            "debugger": 37,  # Causal
        }

        # Check task context for keywords that match modes
        if task_context:
            task_str = json.dumps(task_context).lower()

            # Keyword matching
            keyword_modes = [
                (["error", "bug", "fail", "crash"], 41),  # Diagnostic
                (["why", "cause", "reason"], 37),  # Causal
                (["what if", "alternative", "instead"], 39),  # Counterfactual
                (["attack", "weakness", "break"], 79),  # Adversarial
                (["predict", "forecast", "will"], 11),  # Bayesian
                (["plan", "implement", "build"], 47),  # Planning
                (["decide", "choice", "option"], 45),  # Decision-theoretic
                (["system", "architecture", "design"], 43),  # Systems
                (["risk", "danger", "fail"], 49),  # Robust
                (["compare", "similar", "like"], 14),  # Analogical
            ]

            for keywords, mode_id in keyword_modes:
                if any(kw in task_str for kw in keywords):
                    return mode_id

        return defaults.get(agent_type, 41)

    def modes_for_cluster(self, cluster: str) -> list[ReasoningMode]:
        """Get all modes in a cluster."""
        return [m for m in self.modes.values() if m.cluster == cluster]


@dataclass
class AgentConfig:
    """Complete configuration for spawning an agent."""

    agent_id: str
    agent_type: str  # researcher, implementer, reviewer, debugger
    building: str
    mode_id: int
    mode_preamble: str
    model: str  # haiku, sonnet, opus
    context: dict
    briefing: str  # From infrastructure/briefing.py
    building_charter: str = ""  # The building's PROTOCOL.md content
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        """Convert to serializable dict."""
        return {
            "agent_id": self.agent_id,
            "agent_type": self.agent_type,
            "building": self.building,
            "mode_id": self.mode_id,
            "mode_preamble": self.mode_preamble,
            "model": self.model,
            "context": self.context,
            "briefing": self.briefing,
            "building_charter": self.building_charter,
            "created_at": self.created_at.isoformat(),
        }


class AgentBuilder:
    """Builds complete agent configurations for spawning."""

    # Model selection matrix: agent_type -> (tier_1_2_model, tier_3_4_model)
    # Used as fallback when tier routing is unavailable
    MODEL_MATRIX = {
        "researcher": ("haiku", "sonnet"),
        "implementer": ("sonnet", "sonnet"),
        "reviewer": ("haiku", "haiku"),
        "debugger": ("sonnet", "opus"),
    }

    # Map tier names to Claude Code model names
    TIER_TO_MODEL = {
        "fast": "haiku",
        "balanced": "sonnet",
        "powerful": "opus",
    }

    def __init__(self, use_tier_routing: bool = True):
        """
        Initialize the agent builder.

        Args:
            use_tier_routing: Whether to use tier-based routing (default True)
        """
        self.skill_tree = SkillTree()
        self._briefing_assembler = None
        self.use_tier_routing = use_tier_routing and TIER_ROUTING_AVAILABLE

    @property
    def briefing_assembler(self):
        """Lazy load briefing assembler."""
        if self._briefing_assembler is None and BriefingAssembler is not None:
            self._briefing_assembler = BriefingAssembler()
        return self._briefing_assembler

    def _load_charter(self, building: str) -> str:
        """
        Load the charter (PROTOCOL.md) for a building.

        Charters define the "way of life" for each building:
        - Operating principles
        - Quality standards
        - Expert patterns
        - Decision trees

        Args:
            building: Building name (e.g., "factory", "controltower")

        Returns:
            Charter content or empty string if not found
        """
        charter_path = CHARTERS_DIR / f"{building}_charter.md"
        if charter_path.exists():
            try:
                return charter_path.read_text()
            except Exception:
                return ""
        return ""

    def build(
        self,
        agent_type: str,
        building: str,
        task_context: Optional[dict] = None,
        mode_id: Optional[int] = None,
        model: Optional[str] = None,
    ) -> AgentConfig:
        """
        Build a complete agent configuration.

        1. If mode_id not specified, suggest best mode for task
        2. If model not specified, choose based on task complexity
        3. Get briefing from BriefingAssembler
        4. Combine into AgentConfig
        """
        # 1. Select reasoning mode
        if mode_id is None:
            mode_id = self.skill_tree.suggest_mode(agent_type, task_context or {})

        mode = self.skill_tree.get(mode_id)
        if mode is None:
            # Fallback to default mode
            mode = ReasoningMode(
                mode_id=mode_id,
                name="Custom",
                cluster="META",
                preamble=f"You are operating in reasoning mode #{mode_id}.",
                tier=2,
            )

        # 2. Select model based on tier routing or agent type/mode tier
        if model is None:
            # Extract task_type from context if available
            task_type = None
            if task_context and "task_type" in task_context:
                task_type = task_context["task_type"]

            # Get sensitivity from context or default to public
            sensitivity = task_context.get("sensitivity", "public") if task_context else "public"

            model = self._select_model(
                agent_type=agent_type,
                mode_tier=mode.tier,
                building=building,
                task_type=task_type,
                sensitivity=sensitivity,
            )

        # 3. Get briefing from infrastructure
        briefing = ""
        if self.briefing_assembler is not None:
            try:
                packet = self.briefing_assembler.assemble(
                    agent_type=agent_type,
                    building=building,
                    task_context=task_context,
                    max_tokens=500,
                )
                briefing = self.briefing_assembler.to_prompt(packet)
            except Exception:
                briefing = self._default_briefing(agent_type, building, task_context)
        else:
            briefing = self._default_briefing(agent_type, building, task_context)

        # 4. Load building charter (PROTOCOL.md)
        building_charter = self._load_charter(building)

        # 5. Build config
        return AgentConfig(
            agent_id=f"{agent_type[:3]}-{building[:3]}-{uuid.uuid4().hex[:8]}",
            agent_type=agent_type,
            building=building,
            mode_id=mode.mode_id,
            mode_preamble=mode.preamble,
            model=model,
            context=task_context or {},
            briefing=briefing,
            building_charter=building_charter,
        )

    def build_swarm(
        self, swarm_profile: str, task_context: dict
    ) -> list[AgentConfig]:
        """Build multiple agents for a swarm profile."""
        profile = SWARM_PROFILES.get(swarm_profile.upper())
        if profile is None:
            raise ValueError(
                f"Unknown swarm profile: {swarm_profile}. "
                f"Available: {', '.join(SWARM_PROFILES.keys())}"
            )

        configs = []
        for agent_spec in profile["agents"]:
            config = self.build(
                agent_type=agent_spec["type"],
                building="controltower",  # Swarms are coordinated from City Hall
                task_context={
                    **task_context,
                    "swarm_profile": swarm_profile,
                    "swarm_description": profile["description"],
                },
                mode_id=agent_spec["mode"],
                model=agent_spec.get("model"),
            )
            configs.append(config)

        return configs

    def _select_model(
        self,
        agent_type: str,
        mode_tier: int,
        building: Optional[str] = None,
        task_type: Optional[str] = None,
        sensitivity: str = "public",
    ) -> str:
        """
        Select model based on tier routing or fallback to legacy matrix.

        Args:
            agent_type: Agent type (researcher, implementer, etc.)
            mode_tier: Reasoning mode complexity tier (1-4)
            building: Building name for tier routing
            task_type: Optional task type for routing
            sensitivity: Data sensitivity level

        Returns:
            Model name (haiku, sonnet, opus)
        """
        # Use tier routing if available
        if self.use_tier_routing and building:
            try:
                # Get tier from routing config
                routing_result = get_routing_result(building, task_type, sensitivity)
                tier = routing_result.tier

                # Check human-facing requirement
                if is_human_facing(building, task_type):
                    tier = get_reviewer().get_required_tier()

                # Resolve tier to model
                model_spec = get_model(tier, check_availability=True, sensitivity=sensitivity)

                # Map tier to Claude Code model name
                return self.TIER_TO_MODEL.get(tier, "sonnet")

            except (ValueError, FileNotFoundError):
                # Fall through to legacy selection
                pass

        # Legacy fallback: use MODEL_MATRIX
        matrix = self.MODEL_MATRIX.get(agent_type, ("haiku", "sonnet"))

        if mode_tier <= 2:
            return matrix[0]  # Lower complexity: use cheaper model
        else:
            return matrix[1]  # Higher complexity: use more capable model

    def _default_briefing(
        self, agent_type: str, building: str, task_context: Optional[dict]
    ) -> str:
        """Generate default briefing when BriefingAssembler unavailable."""
        ctx_str = json.dumps(task_context, indent=2) if task_context else "{}"
        return f"""# Agent Briefing

**Agent Type:** {agent_type}
**Building:** {building}
**Created:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## Task Context
```json
{ctx_str}
```

---
*Briefing assembled by Paradise City Immigration*
"""

    def _generate_prompt(self, config: AgentConfig) -> str:
        """Generate the full prompt for spawning."""
        prompt_parts = [
            config.mode_preamble,
            "",
            "---",
            "",
            config.briefing,
        ]

        if config.context:
            prompt_parts.extend([
                "",
                "## Additional Context",
                "",
                "```json",
                json.dumps(config.context, indent=2),
                "```",
            ])

        return "\n".join(prompt_parts)

    def to_task_args(self, config: AgentConfig) -> dict:
        """Convert to arguments for Claude Code Task tool."""
        prompt = self._generate_prompt(config)

        # Map our model names to Claude Code model identifiers
        model_mapping = {
            "haiku": "haiku",
            "sonnet": "sonnet",
            "opus": "opus",
        }

        return {
            "subagent_type": self._map_agent_type(config.agent_type),
            "prompt": prompt,
            "model": model_mapping.get(config.model, "sonnet"),
        }

    def _map_agent_type(self, agent_type: str) -> str:
        """Map our agent types to Claude Code subagent types."""
        mapping = {
            "researcher": "research-agent",
            "implementer": "general-purpose",
            "reviewer": "general-purpose",
            "debugger": "general-purpose",
        }
        return mapping.get(agent_type, "general-purpose")

    def spawn_with_fallback(
        self,
        agent_type: str,
        building: str,
        task_context: Optional[dict] = None,
        mode_id: Optional[int] = None,
        model: Optional[str] = None,
        max_retries: int = 3,
    ) -> tuple[AgentConfig, str]:
        """
        Spawn an agent with retry and fallback logic.

        Gap 1.1: Academy Spawn Failure Handling

        Fallback chain:
        1. Try primary persona/model
        2. On failure, try generic building persona
        3. On failure, try automation mode (Ollama)
        4. On failure, return error with context

        Args:
            agent_type: Type of agent to spawn
            building: Building assignment
            task_context: Optional task context
            mode_id: Optional reasoning mode ID
            model: Optional model override
            max_retries: Maximum retry attempts

        Returns:
            (AgentConfig, status_message) tuple
        """
        errors = []

        # Attempt 1: Primary configuration
        for attempt in range(max_retries):
            try:
                config = self.build(
                    agent_type=agent_type,
                    building=building,
                    task_context=task_context,
                    mode_id=mode_id,
                    model=model,
                )
                return config, "success"
            except Exception as e:
                errors.append(f"Attempt {attempt + 1}: {str(e)}")
                # Brief delay before retry
                import time
                time.sleep(0.5 * (attempt + 1))

        # Attempt 2: Generic building persona (no specific mode)
        try:
            config = self.build(
                agent_type=agent_type,
                building=building,
                task_context=task_context,
                mode_id=None,  # Let system choose
                model="haiku",  # Use cheapest model
            )
            return config, f"fallback_generic: {'; '.join(errors)}"
        except Exception as e:
            errors.append(f"Generic fallback: {str(e)}")

        # Attempt 3: Automation mode (Ollama via haiku - free local model)
        try:
            # Create minimal config for Ollama automation
            config = AgentConfig(
                agent_id=f"auto-{building[:3]}-{uuid.uuid4().hex[:8]}",
                agent_type="automation",
                building=building,
                mode_id=1,  # Basic mode
                mode_preamble="You are in automation mode. Complete the task efficiently.",
                model="haiku",  # Will route to Ollama if available
                context=task_context or {},
                briefing=self._default_briefing("automation", building, task_context),
            )
            return config, f"fallback_automation: {'; '.join(errors)}"
        except Exception as e:
            errors.append(f"Automation fallback: {str(e)}")

        # All attempts failed
        # Return a "null" config that signals failure to caller
        error_config = AgentConfig(
            agent_id=f"err-{building[:3]}-{uuid.uuid4().hex[:8]}",
            agent_type="error",
            building=building,
            mode_id=0,
            mode_preamble="",
            model="none",
            context={"errors": errors, "task_context": task_context},
            briefing="",
        )
        return error_config, f"spawn_failed: {'; '.join(errors)}"

    def notify_spawn_failure(
        self,
        building: str,
        agent_type: str,
        errors: list[str],
        task_context: Optional[dict] = None,
    ):
        """
        Notify Control Tower of spawn failure.

        Creates an alert in the Control Tower decisions queue.
        """
        import json
        from datetime import datetime, timezone
        from pathlib import Path

        decisions_dir = Path.home() / ".autonomous" / "paradise-city" / "controltower" / "decisions" / "pending"
        decisions_dir.mkdir(parents=True, exist_ok=True)

        alert_id = f"spawn_fail_{building}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
        alert = {
            "id": alert_id,
            "type": "spawn_failure",
            "severity": "high",
            "building": building,
            "agent_type": agent_type,
            "errors": errors,
            "task_context": task_context,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "status": "pending",
        }

        alert_file = decisions_dir / f"{alert_id}.json"
        alert_file.write_text(json.dumps(alert, indent=2))


def main():
    parser = argparse.ArgumentParser(
        description="Immigration Agent Assembly",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python -m immigration.assembly build --type researcher --building library
    python -m immigration.assembly build --type implementer --building factory --mode 47
    python -m immigration.assembly build --type debugger --building repairshop --context '{"error": "..."}'
    python -m immigration.assembly swarm --profile AUDIT --context '{"target": "paradise-city"}'
    python -m immigration.assembly prompt --type researcher --building library
    python -m immigration.assembly modes                    # List available modes
    python -m immigration.assembly profiles                 # List swarm profiles
        """,
    )
    subparsers = parser.add_subparsers(dest="command")

    # build command
    build_parser = subparsers.add_parser("build", help="Build an agent configuration")
    build_parser.add_argument(
        "--type", "-t", required=True,
        choices=["researcher", "implementer", "reviewer", "debugger"],
        help="Agent type"
    )
    build_parser.add_argument(
        "--building", "-b", required=True,
        help="Building assignment (factory, library, testtrack, repairshop, etc.)"
    )
    build_parser.add_argument(
        "--mode", "-m", type=int,
        help="Reasoning mode ID (1-80). If not specified, best mode is suggested."
    )
    build_parser.add_argument(
        "--model",
        choices=["haiku", "sonnet", "opus"],
        help="Model to use. If not specified, selected based on task complexity."
    )
    build_parser.add_argument(
        "--context", "-c",
        help="Task context as JSON string"
    )
    build_parser.add_argument(
        "--json", action="store_true",
        help="Output as JSON"
    )

    # swarm command
    swarm_parser = subparsers.add_parser("swarm", help="Build a swarm of agents")
    swarm_parser.add_argument(
        "--profile", "-p", required=True,
        choices=list(SWARM_PROFILES.keys()),
        help="Swarm profile (AUDIT, IDEATION, DECISION, POSTMORTEM, STRATEGY, RISK)"
    )
    swarm_parser.add_argument(
        "--context", "-c",
        help="Task context as JSON string"
    )
    swarm_parser.add_argument(
        "--json", action="store_true",
        help="Output as JSON"
    )

    # prompt command
    prompt_parser = subparsers.add_parser("prompt", help="Show generated prompt")
    prompt_parser.add_argument(
        "--type", "-t", required=True,
        choices=["researcher", "implementer", "reviewer", "debugger"],
        help="Agent type"
    )
    prompt_parser.add_argument(
        "--building", "-b", required=True,
        help="Building assignment"
    )
    prompt_parser.add_argument(
        "--mode", "-m", type=int,
        help="Reasoning mode ID"
    )
    prompt_parser.add_argument(
        "--context", "-c",
        help="Task context as JSON string"
    )

    # modes command
    subparsers.add_parser("modes", help="List available reasoning modes")

    # profiles command
    subparsers.add_parser("profiles", help="List swarm profiles")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    builder = AgentBuilder()

    if args.command == "build":
        task_context = None
        if args.context:
            try:
                task_context = json.loads(args.context)
            except json.JSONDecodeError:
                print(f"Error: Invalid JSON in --context: {args.context}")
                return

        config = builder.build(
            agent_type=args.type,
            building=args.building,
            task_context=task_context,
            mode_id=args.mode,
            model=args.model,
        )

        if args.json:
            print(json.dumps(config.to_dict(), indent=2))
        else:
            print(f"Agent ID: {config.agent_id}")
            print(f"Type: {config.agent_type}")
            print(f"Building: {config.building}")
            print(f"Mode: #{config.mode_id}")
            print(f"Model: {config.model}")
            print()
            print("Task Arguments (for Claude Code):")
            task_args = builder.to_task_args(config)
            print(json.dumps(task_args, indent=2))

    elif args.command == "swarm":
        task_context = {}
        if args.context:
            try:
                task_context = json.loads(args.context)
            except json.JSONDecodeError:
                print(f"Error: Invalid JSON in --context: {args.context}")
                return

        profile = SWARM_PROFILES[args.profile]
        print(f"Swarm Profile: {args.profile}")
        print(f"Description: {profile['description']}")
        print(f"Modes: {profile['modes']}")
        print()

        configs = builder.build_swarm(args.profile, task_context)

        if args.json:
            print(json.dumps([c.to_dict() for c in configs], indent=2))
        else:
            print(f"Agents ({len(configs)}):")
            for i, config in enumerate(configs, 1):
                mode = builder.skill_tree.get(config.mode_id)
                mode_name = mode.name if mode else f"Mode #{config.mode_id}"
                print(f"  {i}. {config.agent_type} @ {mode_name} ({config.model})")

    elif args.command == "prompt":
        task_context = None
        if args.context:
            try:
                task_context = json.loads(args.context)
            except json.JSONDecodeError:
                print(f"Error: Invalid JSON in --context: {args.context}")
                return

        config = builder.build(
            agent_type=args.type,
            building=args.building,
            task_context=task_context,
            mode_id=args.mode,
        )

        prompt = builder._generate_prompt(config)
        print(prompt)

    elif args.command == "modes":
        print("Available Reasoning Modes:")
        print()
        for cluster, info in MODE_CLUSTERS.items():
            print(f"{cluster}: {info['description']}")
            for mode_id in info["modes"]:
                mode = builder.skill_tree.get(mode_id)
                if mode:
                    print(f"  #{mode_id:2d} {mode.name} (tier {mode.tier})")
            print()

    elif args.command == "profiles":
        print("Available Swarm Profiles:")
        print()
        for name, profile in SWARM_PROFILES.items():
            print(f"{name}: {profile['description']}")
            print(f"  Modes: {profile['modes']}")
            agent_types = [a["type"] for a in profile["agents"]]
            print(f"  Agents: {len(profile['agents'])} ({', '.join(set(agent_types))})")
            print()


# =============================================================================
# Convenience Functions
# =============================================================================

def assemble_agent(
    task: str,
    agent_type: str = "researcher",
    building: str = "factory",
    reasoning_mode: Optional[str] = None,
    model: Optional[str] = None,
) -> AgentConfig:
    """
    Convenience function to assemble an agent for a task.

    This is the simple API for creating agents. For more control,
    use AgentBuilder directly.

    Args:
        task: Description of what the agent should do
        agent_type: Type of agent (researcher, implementer, reviewer, debugger)
        building: Target building for the agent
        reasoning_mode: Optional reasoning mode name (analytical, creative, etc.)
        model: Optional model override (haiku, sonnet, opus)

    Returns:
        AgentConfig ready for spawning

    Example:
        config = assemble_agent(
            task="Research best practices for caching",
            agent_type="researcher",
            building="rnd",
        )
    """
    builder = AgentBuilder()

    # Map reasoning mode name to mode ID if provided
    mode_id = None
    if reasoning_mode:
        # Search for mode by name
        for mid in range(1, 48):
            mode = builder.skill_tree.get(mid)
            if mode and mode.name.lower() == reasoning_mode.lower():
                mode_id = mid
                break

    return builder.build(
        agent_type=agent_type,
        building=building,
        task_context={"task": task, "description": task},
        mode_id=mode_id,
        model=model,
    )


if __name__ == "__main__":
    main()
