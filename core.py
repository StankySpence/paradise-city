"""
Paradise City Core - Unified facade for all buildings.

Provides a single entry point to access all Paradise City buildings.

v0.3.0 Changes:
- Library and Lab merged into R&D building
- Port deleted (use academy.router for model routing)
- Governor is inside Control Tower
- Removed deprecated building references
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
        self._rnd = None
        self._museum = None
        self._memory = None
        self._streetsweeper = None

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
        """Get the Control Tower (directives, planning, governor)."""
        if self._controltower is None:
            from .controltower import DirectiveIssuer
            self._controltower = DirectiveIssuer()
        return self._controltower

    @property
    def rnd(self):
        """Get R&D (unified research + experiments)."""
        if self._rnd is None:
            from .rnd import RnD
            self._rnd = RnD()
        return self._rnd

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
    def streetsweeper(self):
        """Get Street Sweeper (health monitoring)."""
        if self._streetsweeper is None:
            from .streetsweeper import StreetSweeper
            self._streetsweeper = StreetSweeper()
        return self._streetsweeper

    @property
    def governor(self):
        """Get the Governor (inside Control Tower)."""
        from .controltower import get_governor
        return get_governor()

    def status(self) -> dict:
        """Get status of all buildings."""
        return {
            "version": "0.3.0",
            "annexes": {
                "command": ["controltower", "academy"],
                "factory": ["factory", "rnd"],
                "qa": ["testtrack", "repairshop"],
                "commons": ["memory", "museum", "locksmith", "postal", "infrastructure", "streetsweeper"],
            },
            "buildings": [
                "academy",
                "controltower",
                "factory",
                "infrastructure",
                "locksmith",
                "memory",
                "museum",
                "postal",
                "repairshop",
                "rnd",
                "streetsweeper",
                "testtrack",
            ],
        }
