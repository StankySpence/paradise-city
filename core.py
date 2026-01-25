"""
Paradise City Core - Unified facade for all buildings.

Provides a single entry point to access all Paradise City buildings.

v0.2.0 Changes:
- Port absorbed into Academy (use academy.router for model routing)
- Added Memory building (Cognee-based knowledge persistence)
- Added Governor building (dam-model resource allocation)
"""

from pathlib import Path


class ParadiseCity:
    """Unified access to all Paradise City buildings."""

    def __init__(self):
        """Initialize Paradise City with lazy loading of buildings."""
        self._factory = None
        self._postal = None
        self._infrastructure = None
        self._testtrack = None
        self._repairshop = None
        self._academy = None
        self._controltower = None
        self._library = None
        self._lab = None
        self._museum = None
        self._memory = None
        self._governor = None

    @property
    def factory(self):
        """Get the Factory (task orchestration)."""
        if self._factory is None:
            from .factory import Orchestrator
            self._factory = Orchestrator()
        return self._factory

    @property
    def postal(self):
        """Get the Postal Service (cross-building routing)."""
        if self._postal is None:
            from .postal import PostalService
            self._postal = PostalService()
        return self._postal

    @property
    def dispatch(self):
        """Get the Dispatch Board (agent briefings)."""
        if self._infrastructure is None:
            from .infrastructure import DispatchBoard
            self._infrastructure = DispatchBoard()
        return self._infrastructure

    @property
    def testtrack(self):
        """Get the Test Track (test execution)."""
        if self._testtrack is None:
            from .testtrack import TestRunner
            self._testtrack = TestRunner()
        return self._testtrack

    @property
    def repairshop(self):
        """Get the Repair Shop (debugging workflows)."""
        if self._repairshop is None:
            from .repairshop import RepairShop
            self._repairshop = RepairShop()
        return self._repairshop

    @property
    def academy(self):
        """Get the Academy (reasoning modes + model routing)."""
        if self._academy is None:
            from .academy import AcademyRouter
            self._academy = AcademyRouter()
        return self._academy

    @property
    def router(self):
        """Get the model router (alias for academy.router)."""
        return self.academy

    @property
    def controltower(self):
        """Get the Control Tower (directives, planning)."""
        if self._controltower is None:
            from .controltower import DirectiveIssuer
            self._controltower = DirectiveIssuer()
        return self._controltower

    @property
    def library(self):
        """Get the Library (research workflows)."""
        if self._library is None:
            from .library import Library
            self._library = Library()
        return self._library

    @property
    def lab(self):
        """Get the Lab (experiments, discovery)."""
        if self._lab is None:
            from .lab import Lab
            self._lab = Lab()
        return self._lab

    @property
    def museum(self):
        """Get the Museum (documentation, maps)."""
        if self._museum is None:
            from .museum import Guide
            self._museum = Guide()
        return self._museum

    @property
    def memory(self):
        """Get Memory (Cognee-based knowledge persistence)."""
        if self._memory is None:
            from .memory import CogneeMemory
            self._memory = CogneeMemory()
        return self._memory

    @property
    def governor(self):
        """Get the Governor (dam-model resource allocation)."""
        if self._governor is None:
            from .governor import Governor
            self._governor = Governor()
        return self._governor

    # Backwards compatibility
    @property
    def port(self):
        """DEPRECATED: Use academy or router instead. Port absorbed into Academy."""
        import warnings
        warnings.warn(
            "port is deprecated, use academy or router instead",
            DeprecationWarning,
            stacklevel=2
        )
        return self.academy

    def status(self) -> dict:
        """Get status of all buildings."""
        return {
            "version": "0.2.0",
            "buildings": [
                "academy",        # Includes former Port functionality
                "controltower",
                "governor",       # NEW: Resource allocation
                "infrastructure",
                "factory",
                "lab",
                "library",
                "locksmith",
                "memory",         # NEW: Cognee-based knowledge
                "museum",
                "postal",
                "repairshop",
                "testtrack",
            ],
            "deprecated": ["port"],  # Absorbed into Academy
        }
