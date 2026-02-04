#!/usr/bin/env python3
"""
Component Tier Routing - Routes components/tasks to appropriate tiers.

Uses component_routing.yaml to determine which tier a building/task should use.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yaml

# Lazy Governor import for budget-aware routing
_governor = None

# Lazy TrustManager import for trust-aware routing
_trust_manager = None


def get_trust_manager():
    """Lazily load TrustManager (graceful if unavailable)."""
    global _trust_manager
    if _trust_manager is None:
        try:
            from controltower.trust import TrustLevel, get_trust_manager as _get_tm
            _trust_manager = (_get_tm(), TrustLevel)
        except ImportError:
            _trust_manager = (None, None)
    return _trust_manager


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


@dataclass
class RoutingResult:
    """Result of tier routing."""
    tier: str
    component: str
    task_type: Optional[str]
    reason: str
    budget_adjusted: bool = False  # True if tier was lowered due to budget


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
    ) -> RoutingResult:
        """
        Route a component/task to appropriate tier.

        Args:
            component: Building or component name
            task_type: Optional specific task type
            sensitivity: Data sensitivity level
            respect_budget: If True, may downgrade tier based on Governor budget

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

        if building_config:
            # Check for task-specific override
            if task_type:
                task_overrides = building_config.get("task_overrides", {})
                if task_type in task_overrides:
                    tier = task_overrides[task_type]
                    tier = self._apply_max_tier(tier, max_tier)
                    return RoutingResult(
                        tier=tier,
                        component=component,
                        task_type=task_type,
                        reason=f"Task override: {component}.{task_type}",
                    )

            # Use building default
            tier = building_config.get("default_tier", "balanced")
            tier = self._apply_max_tier(tier, max_tier)
            return RoutingResult(
                tier=tier,
                component=component,
                task_type=task_type,
                reason=f"Building default: {component}",
            )

        # Check global task types
        if task_type:
            task_types = self.config.get("task_types", {})
            if task_type in task_types:
                tier = task_types[task_type]
                tier = self._apply_max_tier(tier, max_tier)
                return RoutingResult(
                    tier=tier,
                    component=component,
                    task_type=task_type,
                    reason=f"Task type default: {task_type}",
                )

        # Fallback to balanced
        tier = self._apply_max_tier("balanced", max_tier)
        result = RoutingResult(
            tier=tier,
            component=component,
            task_type=task_type,
            reason="Default fallback",
        )

        # Apply budget-based tier adjustment if enabled
        if respect_budget:
            result = self._apply_budget_constraint(result)

        # Apply trust-based tier constraint if agent specified
        if agent_id:
            result = self._apply_trust_constraint(result, agent_id)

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

    def _apply_trust_constraint(
        self, result: RoutingResult, agent_id: Optional[str] = None
    ) -> RoutingResult:
        """
        Apply trust-based tier selection.

        Higher trust agents get access to more powerful tiers.
        Lower trust agents are constrained to safer, faster tiers.
        """
        if not agent_id:
            return result  # No agent specified, no trust constraint

        manager, TrustLevel = get_trust_manager()
        if manager is None or TrustLevel is None:
            return result  # TrustManager not available, no constraint

        try:
            level = manager.get_level(agent_id)
            tier_order = ["fast", "balanced", "powerful"]

            # Determine max allowed tier based on trust level
            if level >= TrustLevel.L2:
                max_tier = "powerful"  # High trust: full access
            elif level >= TrustLevel.L1:
                max_tier = "balanced"  # Medium trust: no powerful
            else:
                max_tier = "fast"  # Low trust (L0): fast only

            # Apply constraint if current tier exceeds trust allowance
            try:
                current_idx = tier_order.index(result.tier)
                max_idx = tier_order.index(max_tier)
                if current_idx > max_idx:
                    return RoutingResult(
                        tier=max_tier,
                        component=result.component,
                        task_type=result.task_type,
                        reason=f"{result.reason} (trust-limited: {level.name} → {max_tier})",
                        budget_adjusted=result.budget_adjusted,
                    )
            except ValueError:
                pass  # Unknown tier, don't constrain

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
        Get tier for a workflow phase.

        Args:
            workflow_phase: Phase name (planning, execution, validation, review, other)

        Returns:
            Tier name appropriate for the phase
        """
        # Check workflow_phases in config
        phases = self.config.get("workflow_phases", {})
        phase_config = phases.get(workflow_phase)

        if phase_config:
            return phase_config.get("tier", "balanced")

        # Default mappings for common phases
        default_mappings = {
            "planning": "powerful",
            "execution": "balanced",
            "validation": "fast",
            "review": "balanced",
            "other": "balanced",
        }

        return default_mappings.get(workflow_phase, "balanced")

    def resolve_model_alias(self, alias: str) -> str:
        """
        Resolve a model alias to full model name.

        Args:
            alias: Model alias (e.g., 'opus', 'sonnet', 'haiku')

        Returns:
            Full model name or the alias if not found
        """
        # Check model_registry in config
        registry = self.config.get("model_registry", {})
        if alias in registry:
            return registry[alias]

        # Default model aliases (Claude models)
        default_aliases = {
            "haiku": "claude-3-haiku-20240307",
            "sonnet": "claude-sonnet-4-20250514",
            "opus": "claude-opus-4-20250514",
            # Cerebras
            "cerebras-8b": "llama-3.1-8b",
            "cerebras-70b": "llama-3.3-70b",
            "cerebras-scout": "llama-4-scout-17b-16e-instruct",
            # Gemini
            "gemini-flash": "gemini-1.5-flash",
            "gemini-pro": "gemini-1.5-pro",
            # Ollama
            "ollama-fast": "llama3.2:3b",
            "ollama-balanced": "nemotron-3-nano",
        }

        return default_aliases.get(alias, alias)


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
) -> str:
    """
    Route a task to appropriate tier.

    Convenience function using the singleton router.

    Args:
        component: Building or component name
        task_type: Optional task type
        sensitivity: Data sensitivity level

    Returns:
        Tier name (fast, balanced, powerful)
    """
    result = get_router().route(component, task_type, sensitivity)
    return result.tier


def get_routing_result(
    component: str,
    task_type: Optional[str] = None,
    sensitivity: str = "public",
) -> RoutingResult:
    """
    Get full routing result with reasoning.

    Args:
        component: Building or component name
        task_type: Optional task type
        sensitivity: Data sensitivity level

    Returns:
        RoutingResult with tier and reasoning
    """
    return get_router().route(component, task_type, sensitivity)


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


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Component Tier Routing")
    parser.add_argument("component", help="Component/building name")
    parser.add_argument("--task", "-t", help="Task type")
    parser.add_argument("--sensitivity", "-s", default="public", help="Sensitivity")

    args = parser.parse_args()

    result = get_routing_result(args.component, args.task, args.sensitivity)
    print(f"Component: {result.component}")
    print(f"Task: {result.task_type or 'default'}")
    print(f"Tier: {result.tier}")
    print(f"Reason: {result.reason}")
