#!/usr/bin/env python3
"""
Component Tier Routing - Routes components/tasks to appropriate tiers.

Uses component_routing.yaml to determine which tier a building/task should use.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yaml

from customs.models import CommunicationStyle

# Lazy Governor import for budget-aware routing
_governor = None

# Routing log for audit trail and statistics (max 500 recent decisions)
_routing_log: deque = deque(maxlen=500)


def get_governor():
    """Lazily load Governor (graceful if unavailable)."""
    global _governor
    if _governor is None:
        try:
            from controltower.governor import get_governor as _get_gov

            _governor = _get_gov()
        except ImportError:
            _governor = None
    return _governor


def _enforce_sensitivity(tier: str, sensitivity: str) -> bool:
    """
    Enforce sensitivity constraints on tier routing.

    RESTRICTED and CONFIDENTIAL data can only use local tiers (fast).
    Cloud tiers (balanced, powerful) are blocked for sensitive data.

    Args:
        tier: Target tier (fast, balanced, powerful)
        sensitivity: Data sensitivity level (public, internal, confidential, restricted)

    Returns:
        True if routing is allowed, False if blocked
    """
    # Normalize inputs
    tier = tier.lower()
    sensitivity = sensitivity.lower()

    # RESTRICTED: only fast tier allowed (local-only)
    if sensitivity == "restricted":
        return tier == "fast"

    # CONFIDENTIAL: only fast tier allowed (local-only)
    if sensitivity == "confidential":
        return tier == "fast"

    # INTERNAL and PUBLIC: all tiers allowed
    return True


def _log_routing_decision(task: str, tier: str, sensitivity: str, allowed: bool) -> None:
    """
    Log a routing decision to the audit trail.

    Appends to the global _routing_log deque for statistics and debugging.

    Args:
        task: Task description or component name
        tier: Selected tier
        sensitivity: Data sensitivity level
        allowed: Whether the routing was allowed by sensitivity enforcement
    """
    import datetime

    _routing_log.append(
        {
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "task": task,
            "tier": tier,
            "sensitivity": sensitivity,
            "allowed": allowed,
        }
    )


def get_routing_stats() -> dict:
    """
    Get routing statistics from recent decisions.

    Returns tier distribution and sensitivity stats over the last N requests
    (up to 500, limited by deque maxlen).

    Returns:
        Dictionary with tier distribution, sensitivity distribution, and block rate
    """
    if not _routing_log:
        return {
            "total_requests": 0,
            "tier_distribution": {},
            "sensitivity_distribution": {},
            "blocked_count": 0,
            "blocked_percentage": 0.0,
        }

    total = len(_routing_log)
    tier_counts: dict[str, int] = {}
    sensitivity_counts: dict[str, int] = {}
    blocked = 0

    for entry in _routing_log:
        # Count tiers
        tier = entry.get("tier", "unknown")
        tier_counts[tier] = tier_counts.get(tier, 0) + 1

        # Count sensitivities
        sens = entry.get("sensitivity", "unknown")
        sensitivity_counts[sens] = sensitivity_counts.get(sens, 0) + 1

        # Count blocked requests
        if not entry.get("allowed", True):
            blocked += 1

    return {
        "total_requests": total,
        "tier_distribution": tier_counts,
        "sensitivity_distribution": sensitivity_counts,
        "blocked_count": blocked,
        "blocked_percentage": (blocked / total * 100) if total > 0 else 0.0,
    }


@dataclass
class RoutingResult:
    """Result of tier routing."""

    tier: str
    component: str
    task_type: Optional[str]
    reason: str
    budget_adjusted: bool = False  # True if tier was lowered due to budget
    style: Optional[CommunicationStyle] = None  # Communication style
    style_adjusted: bool = False  # True if tier/provider was adjusted for style


class TierRouter:
    """
    Routes components and tasks to capability tiers.

    Uses component_routing.yaml configuration.
    """

    CONFIG_PATH = Path(__file__).parent / "config" / "component_routing.yaml"

    def __init__(self, config_path: Optional[Path] = None):
        """
        Initialize the router.

        Args:
            config_path: Optional path to component_routing.yaml
        """
        self.config_path = Path(config_path) if config_path else self.CONFIG_PATH
        self._config = None

    @property
    def config(self) -> dict:
        """Lazy load config."""
        if self._config is None:
            self._config = yaml.safe_load(self.config_path.read_text())
        return self._config

    def route(
        self,
        component: str,
        task_type: Optional[str] = None,
        sensitivity: str = "public",
        respect_budget: bool = True,
        agent_id: Optional[str] = None,
        style: Optional[CommunicationStyle] = None,
    ) -> RoutingResult:
        """
        Route a component/task to appropriate tier.

        Args:
            component: Building or component name
            task_type: Optional specific task type
            sensitivity: Data sensitivity level
            respect_budget: If True, may downgrade tier based on Governor budget
            agent_id: Optional agent identifier for trust-based routing
            style: Optional communication style for provider preference

        Returns:
            RoutingResult with tier and reasoning
        """
        # Normalize component name (handle aliases)
        component = self._normalize_component(component)

        # Check sensitivity overrides first
        sensitivity_override = self._get_sensitivity_override(sensitivity)
        max_tier = sensitivity_override.get("max_tier") if sensitivity_override else None

        # Get component config
        building_config = self.config.get("buildings", {}).get(component)

        tier = None
        reason = None

        if building_config:
            # Check for task-specific override
            if task_type:
                task_overrides = building_config.get("task_overrides", {})
                if task_type in task_overrides:
                    tier = task_overrides[task_type]
                    tier = self._apply_max_tier(tier, max_tier)
                    reason = f"Task override: {component}.{task_type}"

            # Use building default
            if tier is None:
                tier = building_config.get("default_tier", "balanced")
                tier = self._apply_max_tier(tier, max_tier)
                reason = f"Building default: {component}"

        # Check global task types
        if tier is None and task_type:
            task_types = self.config.get("task_types", {})
            if task_type in task_types:
                tier = task_types[task_type]
                tier = self._apply_max_tier(tier, max_tier)
                reason = f"Task type default: {task_type}"

        # Fallback to balanced
        if tier is None:
            tier = self._apply_max_tier("balanced", max_tier)
            reason = "Default fallback"

        result = RoutingResult(
            tier=tier,
            component=component,
            task_type=task_type,
            reason=reason,
            style=style,
        )

        # Apply style-based tier adjustment
        if style:
            result = self._apply_style_constraint(result)

        # Apply budget-based tier adjustment if enabled
        if respect_budget:
            result = self._apply_budget_constraint(result)

        # Enforce sensitivity constraints
        allowed = _enforce_sensitivity(result.tier, sensitivity)

        # Log routing decision
        task_desc = f"{component}.{task_type}" if task_type else component
        _log_routing_decision(task_desc, result.tier, sensitivity, allowed)

        # If blocked by sensitivity, downgrade to fast tier
        if not allowed:
            result = RoutingResult(
                tier="fast",
                component=result.component,
                task_type=result.task_type,
                reason=f"{result.reason} (downgraded: {sensitivity.upper()} data requires local tier)",
                budget_adjusted=result.budget_adjusted,
                style=result.style,
                style_adjusted=result.style_adjusted,
            )
            # Log the corrected decision
            _log_routing_decision(task_desc, "fast", sensitivity, True)

        return result

    def _normalize_component(self, component: str) -> str:
        """Normalize component names (handle aliases)."""
        aliases = {
            "factory": "factory",  # Factory is now Factory
        }
        return aliases.get(component.lower(), component.lower())

    def _get_sensitivity_override(self, sensitivity: str) -> Optional[dict]:
        """Get sensitivity override config."""
        return self.config.get("sensitivity_overrides", {}).get(sensitivity)

    def _apply_max_tier(self, tier: str, max_tier: Optional[str]) -> str:
        """Apply max_tier constraint."""
        if not max_tier:
            return tier

        tier_order = ["fast", "balanced", "powerful"]
        try:
            tier_idx = tier_order.index(tier)
            max_idx = tier_order.index(max_tier)
            if tier_idx > max_idx:
                return max_tier
        except ValueError:
            pass

        return tier

    def _apply_style_constraint(self, result: RoutingResult) -> RoutingResult:
        """
        Apply communication style-based tier selection.

        Maps styles to tier preferences:
        - COMMUNICATIVE: prefer powerful (Claude is good at explaining)
        - DEEP_FOCUS: prefer fast/local (no interruptions, steady work)
        - RAPID_ITERATION: prefer fast (quick feedback loops)
        - ANALYTICAL: prefer powerful (thorough analysis)
        """
        if not result.style:
            return result

        style = result.style
        current_tier = result.tier
        tier_order = ["fast", "balanced", "powerful"]

        # Style-to-tier preference mapping
        style_preferences = {
            CommunicationStyle.COMMUNICATIVE: "powerful",  # Claude excels at explanation
            CommunicationStyle.DEEP_FOCUS: "fast",  # Local/Ollama for uninterrupted work
            CommunicationStyle.RAPID_ITERATION: "fast",  # Speed over depth
            CommunicationStyle.ANALYTICAL: "powerful",  # Thorough analysis
        }

        preferred_tier = style_preferences.get(style)
        if not preferred_tier or preferred_tier == current_tier:
            return result

        # Only adjust if it makes sense (don't downgrade ANALYTICAL from powerful)
        try:
            current_idx = tier_order.index(current_tier)
            preferred_idx = tier_order.index(preferred_tier)

            # For DEEP_FOCUS and RAPID_ITERATION, allow downgrade to fast
            if style in (CommunicationStyle.DEEP_FOCUS, CommunicationStyle.RAPID_ITERATION):
                if current_idx > preferred_idx:
                    return RoutingResult(
                        tier=preferred_tier,
                        component=result.component,
                        task_type=result.task_type,
                        reason=f"{result.reason} (style: {style.value} → {preferred_tier})",
                        budget_adjusted=result.budget_adjusted,
                        style=style,
                        style_adjusted=True,
                    )

            # For COMMUNICATIVE and ANALYTICAL, allow upgrade to powerful
            if style in (CommunicationStyle.COMMUNICATIVE, CommunicationStyle.ANALYTICAL):
                if current_idx < preferred_idx:
                    return RoutingResult(
                        tier=preferred_tier,
                        component=result.component,
                        task_type=result.task_type,
                        reason=f"{result.reason} (style: {style.value} → {preferred_tier})",
                        budget_adjusted=result.budget_adjusted,
                        style=style,
                        style_adjusted=True,
                    )

        except ValueError:
            pass  # Unknown tier, don't adjust

        return result

    def _apply_budget_constraint(self, result: RoutingResult) -> RoutingResult:
        """
        Apply Governor budget constraints to tier selection.

        Under budget pressure, may downgrade expensive tiers to preserve budget.
        """
        gov = get_governor()
        if gov is None:
            return result  # Governor not available, no constraint

        try:
            status = gov.status()
            pressure = status.get("pressure", "low")

            # Under pressure, downgrade tiers
            if pressure == "critical":
                # Critical: everything goes to fast (Ollama)
                if result.tier != "fast":
                    return RoutingResult(
                        tier="fast",
                        component=result.component,
                        task_type=result.task_type,
                        reason=f"{result.reason} (downgraded: CRITICAL budget pressure)",
                        budget_adjusted=True,
                    )

            elif pressure == "high":
                # High: powerful -> balanced
                if result.tier == "powerful":
                    return RoutingResult(
                        tier="balanced",
                        component=result.component,
                        task_type=result.task_type,
                        reason=f"{result.reason} (downgraded: HIGH budget pressure)",
                        budget_adjusted=True,
                    )

            elif pressure == "medium":
                # Medium: powerful -> balanced for non-essential
                non_essential = ["rnd", "memory", "museum"]
                if result.tier == "powerful" and result.component in non_essential:
                    return RoutingResult(
                        tier="balanced",
                        component=result.component,
                        task_type=result.task_type,
                        reason=f"{result.reason} (downgraded: MEDIUM pressure, non-essential)",
                        budget_adjusted=True,
                    )

        except Exception:
            pass  # Graceful degradation

        return result

    def is_human_facing(self, component: str, task_type: Optional[str] = None) -> bool:
        """Check if output is human-facing and requires review."""
        human_facing = self.config.get("human_facing", {})
        components = human_facing.get("components", [])

        check_key = f"{component}.{task_type}" if task_type else component
        return check_key in components

    def get_human_facing_tier(self) -> str:
        """Get required tier for human-facing output."""
        human_facing = self.config.get("human_facing", {})
        return human_facing.get("require_tier", "powerful")

    def get_tier_for_phase(self, workflow_phase: str) -> str:
        """
        Get the tier for a workflow phase.

        Args:
            workflow_phase: Workflow phase name (planning, execution, validation)

        Returns:
            Tier name for the phase
        """
        workflow_phases = self.config.get("workflow_phases", {})
        phase_config = workflow_phases.get(workflow_phase, {})
        return phase_config.get("tier", "balanced")

    def resolve_model_alias(self, alias: str) -> str:
        """
        Resolve a model alias to full model name.

        Args:
            alias: Model alias (e.g., 'opus', 'sonnet', 'haiku')

        Returns:
            Full model name or original alias if not found
        """
        model_registry = self.config.get("model_registry", {})

        # Check direct mapping
        if alias in model_registry:
            return model_registry[alias]

        # Check aliases section
        aliases = model_registry.get("aliases", {})
        if alias in aliases:
            return aliases[alias]

        # Return as-is if not found
        return alias


# Singleton instance
_router: Optional[TierRouter] = None


def get_router() -> TierRouter:
    """Get or create the singleton TierRouter."""
    global _router
    if _router is None:
        _router = TierRouter()
    return _router


def reset_router() -> None:
    """Reset the singleton router."""
    global _router
    _router = None


def route_task(
    component: str,
    task_type: Optional[str] = None,
    sensitivity: str = "public",
    style: Optional[CommunicationStyle] = None,
) -> str:
    """
    Route a task to appropriate tier.

    Convenience function using the singleton router.

    Args:
        component: Building or component name
        task_type: Optional task type
        sensitivity: Data sensitivity level
        style: Optional communication style for tier preference

    Returns:
        Tier name (fast, balanced, powerful)
    """
    result = get_router().route(component, task_type, sensitivity, style=style)
    return result.tier


def get_routing_result(
    component: str,
    task_type: Optional[str] = None,
    sensitivity: str = "public",
    style: Optional[CommunicationStyle] = None,
) -> RoutingResult:
    """
    Get full routing result with reasoning.

    Args:
        component: Building or component name
        task_type: Optional task type
        sensitivity: Data sensitivity level
        style: Optional communication style for tier preference

    Returns:
        RoutingResult with tier and reasoning
    """
    return get_router().route(component, task_type, sensitivity, style=style)


# Alias for backwards compatibility and intuitive naming
route_to_tier = route_task


def route_with_trust(agent_id: str, task_complexity: str = "balanced") -> str:
    """
    Route based on agent trust level.

    Convenience function that determines tier based on trust alone.

    Args:
        agent_id: Agent identifier
        task_complexity: Hint for fallback (unused when trust available)

    Returns:
        Tier name (fast, balanced, powerful)
    """
    manager, TrustLevel = get_trust_manager()
    if manager is None or TrustLevel is None:
        return "balanced"  # Default when trust unavailable

    try:
        level = manager.get_level(agent_id)
        if level >= TrustLevel.L2:
            return "powerful"
        elif level >= TrustLevel.L1:
            return "balanced"
        return "fast"
    except Exception:
        return "balanced"  # Graceful degradation


def route_with_style(
    component: str,
    style: CommunicationStyle,
    task_type: Optional[str] = None,
    sensitivity: str = "public",
) -> RoutingResult:
    """
    Route with communication style preference.

    Convenience function that routes with style-aware tier selection.

    Args:
        component: Building or component name
        style: Communication style preference
        task_type: Optional task type
        sensitivity: Data sensitivity level

    Returns:
        RoutingResult with style-adjusted tier
    """
    return get_router().route(
        component=component,
        task_type=task_type,
        sensitivity=sensitivity,
        style=style,
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Component Tier Routing")
    parser.add_argument("component", help="Component/building name")
    parser.add_argument("--task", "-t", help="Task type")
    parser.add_argument("--sensitivity", "-s", default="public", help="Sensitivity")
    parser.add_argument(
        "--style",
        choices=["communicative", "deep_focus", "rapid_iteration", "analytical"],
        help="Communication style preference",
    )

    args = parser.parse_args()

    style = CommunicationStyle(args.style) if args.style else None
    result = get_routing_result(args.component, args.task, args.sensitivity, style=style)
    print(f"Component: {result.component}")
    print(f"Task: {result.task_type or 'default'}")
    print(f"Tier: {result.tier}")
    print(f"Reason: {result.reason}")
    if result.style:
        print(f"Style: {result.style.value}")
        print(f"Style adjusted: {result.style_adjusted}")
