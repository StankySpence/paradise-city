"""
Paradise City Postal Service - Route Validation

USAGE:
    from routes import is_valid_route, get_destinations, VALID_ROUTES

    # Check if route is valid
    is_valid_route("kitchen", "testtrack")  # True

    # Get all destinations from a building
    get_destinations("kitchen")  # ["testtrack", "repairshop", "library", "lab"]
"""

from typing import Optional

# Valid routes between buildings
# Key: source building, Value: list of valid destinations
# NOTE: "factory" is an alias for "kitchen" during v3 transition
VALID_ROUTES: dict[str, list[str]] = {
    "kitchen": ["testtrack", "repairshop", "library", "lab", "controltower", "factory"],
    "factory": ["testtrack", "repairshop", "library", "lab", "controltower", "kitchen"],  # v3 alias
    "testtrack": ["kitchen", "repairshop", "factory"],
    "repairshop": ["kitchen", "testtrack", "factory"],
    "library": ["kitchen", "lab", "controltower", "factory"],
    "lab": ["kitchen", "library", "factory"],
    "controltower": ["kitchen", "library", "academy", "port", "factory"],
    "academy": ["controltower", "kitchen", "factory"],
    "port": ["controltower", "kitchen", "factory"],
    "locksmith": ["kitchen", "controltower", "factory"],  # Credential management
    "museum": ["kitchen", "library", "factory"],  # Historical artifacts
    "memory": ["kitchen", "library", "controltower", "factory"],  # Memory building
}

# Aliases for building names (v3 transition)
BUILDING_ALIASES = {
    "factory": "kitchen",  # factory -> kitchen during transition
}

# Buildings that can send/receive from anywhere (wildcards)
UNIVERSAL_SENDERS = {"controltower"}  # Control Tower can direct any building
UNIVERSAL_RECEIVERS = {"controltower"}  # Anyone can escalate to Control Tower


def resolve_alias(building: str) -> str:
    """Resolve building alias to canonical name."""
    return BUILDING_ALIASES.get(building.lower(), building.lower())


def is_valid_route(source: str, dest: str) -> bool:
    """
    Check if a route between two buildings is valid.

    Args:
        source: Source building name (lowercase)
        dest: Destination building name (lowercase)

    Returns:
        True if the route is valid
    """
    source = source.lower()
    dest = dest.lower()

    # Resolve aliases (factory -> kitchen, etc.)
    source_resolved = resolve_alias(source)
    dest_resolved = resolve_alias(dest)

    # Same building is never valid (including aliases)
    if source_resolved == dest_resolved:
        return False

    # Universal senders can send anywhere
    if source_resolved in UNIVERSAL_SENDERS or source in UNIVERSAL_SENDERS:
        return True

    # Universal receivers can receive from anywhere
    if dest_resolved in UNIVERSAL_RECEIVERS or dest in UNIVERSAL_RECEIVERS:
        return True

    # Check specific routes (try both original and resolved)
    valid_dests = VALID_ROUTES.get(source, []) + VALID_ROUTES.get(source_resolved, [])
    return dest in valid_dests or dest_resolved in valid_dests


def get_destinations(source: str) -> list[str]:
    """
    Get all valid destinations from a source building.

    Args:
        source: Source building name (lowercase)

    Returns:
        List of valid destination building names
    """
    source = source.lower()
    destinations = list(VALID_ROUTES.get(source, []))

    # Add universal receivers if not already present
    for receiver in UNIVERSAL_RECEIVERS:
        if receiver not in destinations and receiver != source:
            destinations.append(receiver)

    return destinations


def get_all_buildings() -> list[str]:
    """Get list of all known buildings."""
    buildings = set(VALID_ROUTES.keys())
    for dests in VALID_ROUTES.values():
        buildings.update(dests)
    return sorted(buildings)


def get_route_info(source: str, dest: str) -> Optional[dict]:
    """
    Get information about a specific route.

    Returns:
        Dict with route info or None if invalid
    """
    if not is_valid_route(source, dest):
        return None

    return {
        "source": source.lower(),
        "destination": dest.lower(),
        "is_universal_sender": source.lower() in UNIVERSAL_SENDERS,
        "is_universal_receiver": dest.lower() in UNIVERSAL_RECEIVERS,
    }
