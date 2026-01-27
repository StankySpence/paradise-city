"""
Museum Cartographers - Building-specific map generators.

Each cartographer scans a building and produces ASCII maps for the Museum.
"""

from museum.cartographer_base import (
    BuildingStructure,
    MapArtifact,
    CartographerBase,
    simple_box,
    simple_tree,
    simple_flow,
)

# Core buildings
from museum.cartographers.controltower_cartographer import ControlTowerCartographer
from museum.cartographers.factory_cartographer import FactoryCartographer
from museum.cartographers.academy_cartographer import AcademyCartographer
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

# Backwards compatibility aliases
TestTrackCartographer = ValidationTrackCartographer

__all__ = [
    # Base classes
    "BuildingStructure",
    "MapArtifact",
    "CartographerBase",
    "simple_box",
    "simple_tree",
    "simple_flow",
    # Core buildings
    "ControlTowerCartographer",
    "FactoryCartographer",
    "AcademyCartographer",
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
    # Deprecated
    "LibraryCartographer",
    "LabCartographer",
]
