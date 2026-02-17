"""
Paradise City Core - Unified facade for all buildings.

Provides a single entry point to access all Paradise City buildings.

v0.4.0 Changes:
- Academy replaced by Customs (tier routing) + Embassy (provider adapters)
- Port building removed
- All model routing now through customs.TierRouter

v0.3.0 Changes:
- Library and Lab merged into R&D building
- Governor is inside Control Tower
"""


class ParadiseCity:
    """Unified access to all Paradise City buildings."""

    def __init__(self):
        """Initialize Paradise City with lazy loading of buildings."""
        self._factory = None
        self._postal = None
        self._infrastructure = None
        self._testtrack = None
        self._repairshop = None
        self._customs = None
        self._controltower = None
        self._rnd = None
        self._museum = None
        self._memory = None
        self._streetsweeper = None
        self._library = None
        self._notifications = None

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
    def customs(self):
        """Get Customs (tier routing + model resolution)."""
        if self._customs is None:
            from .customs import TierRouter

            self._customs = TierRouter()
        return self._customs

    @property
    def router(self):
        """Get the model router (alias for customs)."""
        return self.customs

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

    @property
    def library(self):
        """Get the Library (research and knowledge)."""
        if self._library is None:
            from library import Library

            self._library = Library()
        return self._library

    @property
    def notifications(self):
        """Get the Notifications Center (alerts and notifications)."""
        if self._notifications is None:
            from notifications import NotificationCenter

            self._notifications = NotificationCenter()
        return self._notifications

    def status(self) -> dict:
        """Get status of all buildings."""
        return {
            "version": "0.4.0",
            "annexes": {
                "command": ["controltower"],
                "port": ["customs", "embassy", "immigration"],
                "factory": ["factory", "rnd", "library"],
                "qa": ["testtrack", "repairshop"],
                "commons": [
                    "memory",
                    "museum",
                    "locksmith",
                    "postal",
                    "infrastructure",
                    "streetsweeper",
                ],
            },
            "buildings": [
                "controltower",
                "customs",
                "embassy",
                "factory",
                "infrastructure",
                "library",
                "locksmith",
                "memory",
                "museum",
                "notifications",
                "postal",
                "repairshop",
                "rnd",
                "streetsweeper",
                "testtrack",
            ],
        }
