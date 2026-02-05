#!/usr/bin/env python3
"""
Model Resolution Module - Maps tiers to concrete models.

Resolves abstract capability tiers (fast, balanced, powerful) to specific
provider/model combinations based on config and availability.
"""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional
import yaml


class CommunicationStyle(str, Enum):
    """Agent communication style for task matching."""
    COMMUNICATIVE = "communicative"    # Good for coordination, interruptible
    DEEP_FOCUS = "deep_focus"          # Heads-down implementation
    RAPID_ITERATION = "rapid_iteration"  # Fast feedback loops
    ANALYTICAL = "analytical"          # Careful analysis, thorough


@dataclass
class ModelSpec:
    """Resolved model specification."""
    provider: str
    model: str
    tier: str
    is_fallback: bool = False
    style: Optional[CommunicationStyle] = None  # Communication style hint


class ModelResolver:
    """
    Resolves capability tiers to concrete models.

    Uses model_tiers.yaml configuration with fallback chains.
    """

    CONFIG_PATH = Path(__file__).parent / "config" / "model_tiers.yaml"

    def __init__(self, config_path: Optional[Path] = None):
        """
        Initialize the resolver.

        Args:
            config_path: Optional path to model_tiers.yaml
        """
        self.config_path = Path(config_path) if config_path else self.CONFIG_PATH
        self._config = None
        self._availability_checker = None

    @property
    def config(self) -> dict:
        """Lazy load config."""
        if self._config is None:
            self._config = yaml.safe_load(self.config_path.read_text())
        return self._config

    def get_tiers(self) -> list[str]:
        """Get list of available tiers."""
        return list(self.config.get("tiers", {}).keys())

    def get_tier_config(self, tier: str) -> Optional[dict]:
        """Get configuration for a specific tier."""
        return self.config.get("tiers", {}).get(tier)

    def resolve(
        self,
        tier: str,
        check_availability: bool = True,
        sensitivity: str = "public",
    ) -> ModelSpec:
        """
        Resolve a tier to a specific model.

        Args:
            tier: Capability tier (fast, balanced, powerful, embedding)
            check_availability: Whether to check model availability
            sensitivity: Data sensitivity level

        Returns:
            ModelSpec with provider and model

        Raises:
            ValueError: If tier is unknown or no model available
        """
        tier_config = self.get_tier_config(tier)
        if tier_config is None:
            raise ValueError(f"Unknown tier: {tier}. Valid tiers: {self.get_tiers()}")

        # Check privacy constraints
        privacy = self.config.get("privacy_constraints", {}).get(sensitivity, {})
        allowed_tiers = privacy.get("allowed_tiers", self.get_tiers())
        require_local = privacy.get("require_local", False)

        if tier not in allowed_tiers:
            raise ValueError(
                f"Tier '{tier}' not allowed for sensitivity '{sensitivity}'. "
                f"Allowed: {allowed_tiers}"
            )

        # Try primary model
        primary = tier_config.get("models", {}).get("primary", {})
        if primary:
            provider = primary.get("provider")
            model = primary.get("model")

            # Check local requirement
            if require_local and provider not in ("ollama", "antigrav"):
                pass  # Skip to fallback
            elif not check_availability or self._is_available(provider, model):
                return ModelSpec(
                    provider=provider,
                    model=model,
                    tier=tier,
                    is_fallback=False,
                )

        # Try fallbacks
        fallbacks = tier_config.get("models", {}).get("fallback", [])
        for fallback in fallbacks:
            provider = fallback.get("provider")
            model = fallback.get("model")

            # Check local requirement
            if require_local and provider not in ("ollama", "antigrav"):
                continue

            if not check_availability or self._is_available(provider, model):
                return ModelSpec(
                    provider=provider,
                    model=model,
                    tier=tier,
                    is_fallback=True,
                )

        raise ValueError(f"No available model for tier '{tier}'")

    def _is_available(self, provider: str, model: str) -> bool:
        """Check if a model is available."""
        if self._availability_checker:
            return self._availability_checker(provider, model)

        # Default: assume available unless we have a checker
        # In real usage, set_availability_checker should be called
        return True

    def set_availability_checker(self, checker) -> None:
        """
        Set a function to check model availability.

        Args:
            checker: Function(provider, model) -> bool
        """
        self._availability_checker = checker


# Singleton instance
_resolver: Optional[ModelResolver] = None


def get_resolver() -> ModelResolver:
    """Get or create the singleton ModelResolver."""
    global _resolver
    if _resolver is None:
        _resolver = ModelResolver()
    return _resolver


def reset_resolver() -> None:
    """Reset the singleton resolver."""
    global _resolver
    _resolver = None


def get_model(
    tier: str,
    check_availability: bool = True,
    sensitivity: str = "public",
) -> ModelSpec:
    """
    Resolve a tier to a model.

    Convenience function using the singleton resolver.

    Args:
        tier: Capability tier
        check_availability: Whether to check availability
        sensitivity: Data sensitivity level

    Returns:
        ModelSpec with provider and model
    """
    return get_resolver().resolve(tier, check_availability, sensitivity)


def list_tiers() -> list[str]:
    """List available tiers."""
    return get_resolver().get_tiers()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Model Resolution")
    parser.add_argument("tier", nargs="?", help="Tier to resolve")
    parser.add_argument("--list", "-l", action="store_true", help="List tiers")
    parser.add_argument("--sensitivity", "-s", default="public", help="Sensitivity level")

    args = parser.parse_args()

    if args.list:
        print("Available tiers:")
        for tier in list_tiers():
            print(f"  {tier}")
    elif args.tier:
        try:
            spec = get_model(args.tier, sensitivity=args.sensitivity)
            print(f"Tier: {spec.tier}")
            print(f"Provider: {spec.provider}")
            print(f"Model: {spec.model}")
            print(f"Fallback: {spec.is_fallback}")
        except ValueError as e:
            print(f"Error: {e}")
    else:
        parser.print_help()
