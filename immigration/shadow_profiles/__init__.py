"""Shadow worker spawn profiles."""

import json
import random
from pathlib import Path

PROFILES_DIR = Path(__file__).parent


def get_profile(name: str) -> dict:
    """Load a shadow profile by name.

    Args:
        name: Profile name (without .json extension)

    Returns:
        Profile dict with name, description, approach, focus, prompt_modifier, tier

    Raises:
        FileNotFoundError: If profile doesn't exist
        json.JSONDecodeError: If profile is malformed
    """
    profile_path = PROFILES_DIR / f"{name}.json"
    if not profile_path.exists():
        raise FileNotFoundError(f"Shadow profile not found: {name}")

    with open(profile_path, "r") as f:
        return json.load(f)


def list_profiles() -> list[str]:
    """List available shadow profiles.

    Returns:
        List of profile names (without .json extension)
    """
    profiles = []
    for path in PROFILES_DIR.glob("*.json"):
        profiles.append(path.stem)
    return sorted(profiles)


def get_random_profile() -> dict:
    """Get a random shadow profile for variety.

    Returns:
        Random profile dict

    Raises:
        RuntimeError: If no profiles available
    """
    profiles = list_profiles()
    if not profiles:
        raise RuntimeError("No shadow profiles available")

    chosen = random.choice(profiles)
    return get_profile(chosen)
