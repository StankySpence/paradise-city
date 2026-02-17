#!/usr/bin/env python3
"""
Human-Facing Review - Ensures human output goes through POWERFUL tier.

All output destined for human consumption must be reviewed by a powerful
model to ensure quality, clarity, and appropriateness.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yaml


@dataclass
class ReviewResult:
    """Result of human review check."""

    requires_review: bool
    tier: str
    component: str
    task_type: Optional[str]
    reason: str


class HumanReviewer:
    """
    Manages human-facing output review requirements.

    Ensures all human-facing output goes through appropriate quality gates.
    """

    CONFIG_PATH = Path(__file__).parent / "config" / "component_routing.yaml"

    def __init__(self, config_path: Optional[Path] = None):
        """
        Initialize the reviewer.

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

    def check(
        self,
        component: str,
        task_type: Optional[str] = None,
    ) -> ReviewResult:
        """
        Check if output requires human-facing review.

        Args:
            component: Component/building name
            task_type: Optional task type

        Returns:
            ReviewResult with requirements
        """
        human_facing = self.config.get("human_facing", {})
        components = human_facing.get("components", [])
        require_tier = human_facing.get("require_tier", "powerful")

        # Check if this component/task is human-facing
        full_key = f"{component}.{task_type}" if task_type else component
        component_only = component

        is_human_facing = full_key in components or component_only in components

        if is_human_facing:
            return ReviewResult(
                requires_review=True,
                tier=require_tier,
                component=component,
                task_type=task_type,
                reason=f"Human-facing output: {full_key}",
            )

        return ReviewResult(
            requires_review=False,
            tier="balanced",  # Default tier if not human-facing
            component=component,
            task_type=task_type,
            reason="Not human-facing output",
        )

    def get_human_facing_components(self) -> list[str]:
        """Get list of human-facing components."""
        human_facing = self.config.get("human_facing", {})
        return human_facing.get("components", [])

    def get_required_tier(self) -> str:
        """Get required tier for human-facing output."""
        human_facing = self.config.get("human_facing", {})
        return human_facing.get("require_tier", "powerful")


# Singleton instance
_reviewer: Optional[HumanReviewer] = None


def get_reviewer() -> HumanReviewer:
    """Get or create the singleton HumanReviewer."""
    global _reviewer
    if _reviewer is None:
        _reviewer = HumanReviewer()
    return _reviewer


def reset_reviewer() -> None:
    """Reset the singleton reviewer."""
    global _reviewer
    _reviewer = None


def review_for_human(
    component: str,
    task_type: Optional[str] = None,
) -> ReviewResult:
    """
    Check if output requires human-facing review.

    Convenience function using the singleton reviewer.

    Args:
        component: Component name
        task_type: Optional task type

    Returns:
        ReviewResult with requirements
    """
    return get_reviewer().check(component, task_type)


def is_human_facing(
    component: str,
    task_type: Optional[str] = None,
) -> bool:
    """
    Check if component/task produces human-facing output.

    Args:
        component: Component name
        task_type: Optional task type

    Returns:
        True if human-facing
    """
    result = get_reviewer().check(component, task_type)
    return result.requires_review


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Human-Facing Review")
    parser.add_argument("component", help="Component name")
    parser.add_argument("--task", "-t", help="Task type")
    parser.add_argument("--list", "-l", action="store_true", help="List human-facing components")

    args = parser.parse_args()

    reviewer = get_reviewer()

    if args.list:
        print("Human-facing components:")
        for comp in reviewer.get_human_facing_components():
            print(f"  {comp}")
        print(f"\nRequired tier: {reviewer.get_required_tier()}")
    else:
        result = review_for_human(args.component, args.task)
        print(f"Component: {result.component}")
        print(f"Task: {result.task_type or 'default'}")
        print(f"Requires Review: {result.requires_review}")
        print(f"Tier: {result.tier}")
        print(f"Reason: {result.reason}")
