"""
Museum Cartographers - Building-specific map generators.

Each cartographer scans a building and produces ASCII maps for the Museum.
"""

from __future__ import annotations

from typing import Optional

from museum.cartographer_base import (
    BuildingStructure,
    MapArtifact,
    CartographerBase,
    simple_box,
    simple_tree,
    simple_flow,
    simple_subway_map,
    subway_connection_map,
)

# Core buildings
from museum.cartographers.controltower_cartographer import ControlTowerCartographer
from museum.cartographers.factory_cartographer import FactoryCartographer
from museum.cartographers.rnd_cartographer import RnDCartographer
from museum.cartographers.testtrack_cartographer import ValidationTrackCartographer
from museum.cartographers.repairshop_cartographer import RepairShopCartographer

# Commons buildings
from museum.cartographers.memory_cartographer import MemoryCartographer
from museum.cartographers.museum_cartographer import MuseumCartographer
from museum.cartographers.postal_cartographer import PostalCartographer
from museum.cartographers.infrastructure_cartographer import InfrastructureCartographer
from museum.cartographers.streetsweeper_cartographer import StreetSweeperCartographer
from museum.cartographers.port_cartographer import PortCartographer

# Port Annex buildings
from museum.cartographers.customs_cartographer import CustomsCartographer
from museum.cartographers.immigration_cartographer import ImmigrationCartographer
from museum.cartographers.embassy_cartographer import EmbassyCartographer

# Deprecated cartographers (kept for backwards compatibility)
from museum.cartographers.library_cartographer import LibraryCartographer
from museum.cartographers.lab_cartographer import LabCartographer

# Wave 2A: Academy cartographer
from museum.cartographers.academy_cartographer import AcademyCartographer

# Backwards compatibility aliases
TestTrackCartographer = ValidationTrackCartographer

# ─────────────────────────────────────────────────────────────────────────────
# Cartographer Registry
# ─────────────────────────────────────────────────────────────────────────────

_CARTOGRAPHER_MAP: dict[str, type[CartographerBase]] = {
    # Core buildings
    "controltower": ControlTowerCartographer,
    "factory": FactoryCartographer,
    "rnd": RnDCartographer,
    "testtrack": ValidationTrackCartographer,
    "validation_track": ValidationTrackCartographer,
    "repairshop": RepairShopCartographer,
    # Commons buildings
    "memory": MemoryCartographer,
    "museum": MuseumCartographer,
    "postal": PostalCartographer,
    "infrastructure": InfrastructureCartographer,
    "streetsweeper": StreetSweeperCartographer,
    "port": PortCartographer,
    # Port Annex buildings
    "customs": CustomsCartographer,
    "immigration": ImmigrationCartographer,
    "embassy": EmbassyCartographer,
    # Wave 2A: Academy cartographer
    "academy": AcademyCartographer,
    # Deprecated (but still accessible)
    "library": LibraryCartographer,
    "lab": LabCartographer,
}


def get_cartographer(building: str) -> Optional[CartographerBase]:
    """
    Get a cartographer instance for a building by name.

    Args:
        building: Building name (e.g., 'factory', 'controltower', 'memory')

    Returns:
        Cartographer instance if found, None otherwise.

    Example:
        >>> from museum.cartographers import get_cartographer
        >>> c = get_cartographer('factory')
        >>> print(c.map())
    """
    cartographer_cls = _CARTOGRAPHER_MAP.get(building.lower())
    if cartographer_cls:
        return cartographer_cls()
    return None


def list_cartographers() -> list[str]:
    """
    List all available cartographer building names.

    Returns:
        List of building names that have cartographers.
    """
    return list(_CARTOGRAPHER_MAP.keys())


__all__ = [
    # Base classes
    "BuildingStructure",
    "MapArtifact",
    "CartographerBase",
    "simple_box",
    "simple_tree",
    "simple_flow",
    "simple_subway_map",
    "subway_connection_map",
    # Core buildings
    "ControlTowerCartographer",
    "FactoryCartographer",
    "RnDCartographer",
    "ValidationTrackCartographer",
    "TestTrackCartographer",  # Alias
    "RepairShopCartographer",
    # Commons buildings
    "MemoryCartographer",
    "MuseumCartographer",
    "PostalCartographer",
    "InfrastructureCartographer",
    "StreetSweeperCartographer",
    "PortCartographer",
    # Port Annex buildings
    "CustomsCartographer",
    "ImmigrationCartographer",
    "EmbassyCartographer",
    # Wave 2A: Academy cartographer
    "AcademyCartographer",
    # Deprecated
    "LibraryCartographer",
    "LabCartographer",
    # Registry functions
    "get_cartographer",
    "list_cartographers",
]
