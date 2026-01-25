"""
Paradise City Postal Service - Route Validation

USAGE:
    from routes import is_valid_route, get_destinations, VALID_ROUTES

    # Check if route is valid
    is_valid_route("factory", "testtrack")  # True

    # Get all destinations from a building
    get_destinations("factory")  # ["testtrack", "repairshop", "library", "lab"]
"""

from typing import Optional

# Valid routes between buildings
# Key: source building, Value: list of valid destinations
VALID_ROUTES: dict[str, list[str]] = {
    "factory": ["testtrack", "repairshop", "library", "lab", "controltower"],
    "testtrack": ["factory", "repairshop"],
    "repairshop": ["factory", "testtrack"],
    "library": ["factory", "lab", "controltower"],
    "lab": ["factory", "library"],
    "controltower": ["factory", "library", "academy", "port"],
    "academy": ["controltower", "factory"],
    "port": ["controltower", "factory"],
    "locksmith": ["factory", "controltower"],  # Credential management
    "museum": ["factory", "library"],  # Historical artifacts
    "memory": ["factory", "library", "controltower"],  # Memory building
    "streetsweeper": ["controltower", "factory"],  # Health monitoring
    "rnd": ["factory", "controltower"],  # R&D unified building
}

# Buildings that can send/receive from anywhere (wildcards)
UNIVERSAL_SENDERS = {"controltower"}  # Control Tower can direct any building
UNIVERSAL_RECEIVERS = {"controltower"}  # Anyone can escalate to Control Tower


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

    # Same building is never valid
    if source == dest:
        return False

    # Universal senders can send anywhere
    if source in UNIVERSAL_SENDERS:
        return True

    # Universal receivers can receive from anywhere
    if dest in UNIVERSAL_RECEIVERS:
        return True

    # Check specific routes
    valid_dests = VALID_ROUTES.get(source, [])
    return dest in valid_dests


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
