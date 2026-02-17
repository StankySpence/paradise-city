#!/usr/bin/env python3
"""
Tier Escalation - Handles tier upgrades when quality is insufficient.

Manages the escalation chain: fast -> balanced -> powerful
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import yaml


@dataclass
class EscalationResult:
    """Result of an escalation attempt."""

    original_tier: str
    new_tier: Optional[str]
    escalated: bool
    reason: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class Escalator:
    """
    Manages tier escalation based on quality checks.

    When a lower tier produces insufficient quality output,
    escalate to the next tier in the chain.
    """

    CONFIG_PATH = Path(__file__).parent / "config" / "model_tiers.yaml"

    # Default escalation chain
    ESCALATION_CHAIN = ["fast", "balanced", "powerful"]

    def __init__(self, config_path: Optional[Path] = None):
        """
        Initialize the escalator.

        Args:
            config_path: Optional path to model_tiers.yaml
        """
        self.config_path = Path(config_path) if config_path else self.CONFIG_PATH
        self._config = None

    @property
    def config(self) -> dict:
        """Lazy load config."""
        if self._config is None:
            self._config = yaml.safe_load(self.config_path.read_text())
        return self._config

    def get_next_tier(self, current_tier: str) -> Optional[str]:
        """
        Get the next tier in the escalation chain.

        Args:
            current_tier: Current tier

        Returns:
            Next tier or None if already at maximum
        """
        escalation_config = self.config.get("escalation", {})

        # Check config for explicit next tier
        tier_config = escalation_config.get(current_tier, {})
        next_tier = tier_config.get("next_tier")

        if next_tier is not None:
            return next_tier if next_tier else None

        # Fallback to default chain
        try:
            idx = self.ESCALATION_CHAIN.index(current_tier)
            if idx < len(self.ESCALATION_CHAIN) - 1:
                return self.ESCALATION_CHAIN[idx + 1]
        except ValueError:
            pass

        return None

    def should_escalate(
        self,
        current_tier: str,
        quality_score: Optional[float] = None,
        retry_count: int = 0,
    ) -> bool:
        """
        Determine if escalation is needed.

        Args:
            current_tier: Current tier
            quality_score: Output quality score (0.0-1.0)
            retry_count: Number of retries attempted

        Returns:
            True if should escalate
        """
        escalation_config = self.config.get("escalation", {})
        tier_config = escalation_config.get(current_tier, {})
        conditions = tier_config.get("trigger_conditions", [])

        for condition in conditions:
            if "quality_score_below" in condition and quality_score is not None:
                if quality_score < condition["quality_score_below"]:
                    return True
            if "retry_count_above" in condition:
                if retry_count > condition["retry_count_above"]:
                    return True

        return False

    def escalate(
        self,
        current_tier: str,
        quality_score: Optional[float] = None,
        retry_count: int = 0,
        reason: str = "",
    ) -> EscalationResult:
        """
        Attempt to escalate to a higher tier.

        Args:
            current_tier: Current tier
            quality_score: Optional quality score
            retry_count: Number of retries
            reason: Reason for escalation attempt

        Returns:
            EscalationResult with new tier or None
        """
        if not self.should_escalate(current_tier, quality_score, retry_count):
            return EscalationResult(
                original_tier=current_tier,
                new_tier=None,
                escalated=False,
                reason="Escalation conditions not met",
            )

        next_tier = self.get_next_tier(current_tier)

        if next_tier is None:
            return EscalationResult(
                original_tier=current_tier,
                new_tier=None,
                escalated=False,
                reason=f"Already at maximum tier: {current_tier}",
            )

        escalation_reason = reason or self._build_reason(quality_score, retry_count)

        return EscalationResult(
            original_tier=current_tier,
            new_tier=next_tier,
            escalated=True,
            reason=escalation_reason,
        )

    def _build_reason(
        self,
        quality_score: Optional[float],
        retry_count: int,
    ) -> str:
        """Build escalation reason string."""
        parts = []
        if quality_score is not None:
            parts.append(f"quality={quality_score:.2f}")
        if retry_count > 0:
            parts.append(f"retries={retry_count}")
        return f"Escalating: {', '.join(parts)}" if parts else "Escalating"

    def get_escalation_chain(self, start_tier: str) -> list[str]:
        """
        Get the full escalation chain from a starting tier.

        Args:
            start_tier: Starting tier

        Returns:
            List of tiers in escalation order
        """
        chain = [start_tier]
        current = start_tier

        while True:
            next_tier = self.get_next_tier(current)
            if next_tier is None:
                break
            chain.append(next_tier)
            current = next_tier

        return chain


# Singleton instance
_escalator: Optional[Escalator] = None


def get_escalator() -> Escalator:
    """Get or create the singleton Escalator."""
    global _escalator
    if _escalator is None:
        _escalator = Escalator()
    return _escalator


def reset_escalator() -> None:
    """Reset the singleton escalator."""
    global _escalator
    _escalator = None


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Tier Escalation")
    parser.add_argument("tier", help="Current tier")
    parser.add_argument("--quality", "-q", type=float, help="Quality score (0.0-1.0)")
    parser.add_argument("--retries", "-r", type=int, default=0, help="Retry count")
    parser.add_argument("--chain", "-c", action="store_true", help="Show escalation chain")

    args = parser.parse_args()

    escalator = get_escalator()

    if args.chain:
        chain = escalator.get_escalation_chain(args.tier)
        print(f"Escalation chain from '{args.tier}':")
        print(" -> ".join(chain))
    else:
        result = escalator.escalate(args.tier, args.quality, args.retries)
        print(f"Original: {result.original_tier}")
        print(f"New: {result.new_tier or 'N/A'}")
        print(f"Escalated: {result.escalated}")
        print(f"Reason: {result.reason}")
