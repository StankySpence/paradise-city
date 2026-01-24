"""
Paradise City Hall - Strategic Decisions & Swarm Coordination

City Hall manages directives, strategic decisions, project registry, and swarm execution.
Can be used standalone or as part of Paradise City.

Usage:
    from paradise_city.controltower import DirectiveIssuer, ProjectRegistry, SwarmLauncher

    directives = DirectiveIssuer()
    directive_id = directives.issue("add logging to postal")

    registry = ProjectRegistry()
    projects = registry.list()

    swarms = SwarmLauncher()
    swarm_id = swarms.launch("AUDIT", input="review code quality")
"""

from .directives import DirectiveIssuer, Directive, DirectiveStatus
from .projects import ProjectRegistry, Project, ProjectStatus
from .swarms import SwarmLauncher, SwarmProfile
from .decisions import DecisionEngine

__version__ = "0.1.0"
__all__ = [
    "DirectiveIssuer",
    "Directive",
    "DirectiveStatus",
    "ProjectRegistry",
    "Project",
    "ProjectStatus",
    "SwarmLauncher",
    "SwarmProfile",
    "DecisionEngine",
]
