"""
Factory Workshops - Task execution stations.

Workshops are specialized execution units within the Factory:
- Assembly: Building and integrating components
- Foundry: Core transformations and processing
- Studio: Creative and design work

These map to Factory stations during the transition.
"""

# Placeholder for workshop implementations
# These will be populated in a future sprint


class Workshop:
    """Base class for factory workshops."""

    def __init__(self, name: str):
        self.name = name

    def execute(self, task: dict) -> dict:
        """Execute a task in this workshop."""
        raise NotImplementedError


class AssemblyWorkshop(Workshop):
    """Assembly workshop - building and integration."""

    def __init__(self):
        super().__init__("assembly")


class FoundryWorkshop(Workshop):
    """Foundry workshop - core processing."""

    def __init__(self):
        super().__init__("foundry")


class StudioWorkshop(Workshop):
    """Studio workshop - creative work."""

    def __init__(self):
        super().__init__("studio")


__all__ = [
    "Workshop",
    "AssemblyWorkshop",
    "FoundryWorkshop",
    "StudioWorkshop",
]
