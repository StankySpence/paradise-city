"""
Art Studio — Beautiful diagrams for Paradise City.

Generates Mermaid and enhanced ASCII diagrams for city map, self-improvement flow,
building connections, Port routing, and more. Used by Museum/cartographers and
standalone for docs (README, INTEGRATION_GUIDE).
"""

from artstudio.diagrams import (
    building_connections_mermaid,
    city_map_ascii,
    city_map_mermaid,
    port_routing_mermaid,
    self_improvement_ascii,
    self_improvement_mermaid,
)
from artstudio.renderer import render

__all__ = [
    "render",
    "city_map_mermaid",
    "city_map_ascii",
    "self_improvement_mermaid",
    "self_improvement_ascii",
    "port_routing_mermaid",
    "building_connections_mermaid",
]
