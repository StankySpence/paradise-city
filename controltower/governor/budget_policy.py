"""
BudgetPolicy - Per-building budget management.

Manages absolute dollar limits per building, tracks spending,
and supports redistribution of unused budget between buildings.

Complements the Governor's percentage-based quota system with
explicit per-building caps and spending history.

Usage:
    from controltower.governor.budget_policy import BudgetPolicy

    policy = BudgetPolicy(default_limit=10.0)
    policy.set_building_limit("factory", 15.0)
    result = policy.record_spending("factory", 2.50, "agent spawn")
    report = policy.get_spending_report("daily")
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional


@dataclass
class SpendingRecord:
    """A single spending event."""

    building: str
    amount: float
    description: str
    timestamp: str


@dataclass
class BuildingBudget:
    """Budget state for a single building."""

    limit: float
    spent: float = 0.0
    is_emergency: bool = False
    records: List[SpendingRecord] = field(default_factory=list)

    @property
    def remaining(self) -> float:
        return max(0.0, self.limit - self.spent)


class BudgetPolicy:
    """
    Per-building budget management with absolute dollar limits.

    Each building gets a default limit that can be overridden.
    Tracks spending history and supports budget redistribution.
    """

    def __init__(self, default_limit: float = 10.0) -> None:
        self._default_limit = default_limit
        self._buildings: Dict[str, BuildingBudget] = {}

    def _ensure_building(self, building: str) -> BuildingBudget:
        """Get or create a BuildingBudget entry."""
        if building not in self._buildings:
            self._buildings[building] = BuildingBudget(limit=self._default_limit)
        return self._buildings[building]

    def get_building_budget(self, building: str) -> dict:
        """
        Get current budget state for a building.

        Args:
            building: Building name.

        Returns:
            Dict with building, limit, spent, remaining.
        """
        entry = self._ensure_building(building)
        return {
            "building": building,
            "limit": entry.limit,
            "spent": entry.spent,
            "remaining": entry.remaining,
        }

    def set_building_limit(self, building: str, limit: float) -> None:
        """
        Set a custom budget limit for a building.

        Args:
            building: Building name.
            limit: New limit in dollars (must be non-negative).

        Raises:
            ValueError: If limit is negative.
        """
        if limit < 0:
            raise ValueError(f"Budget limit cannot be negative: {limit}")
        entry = self._ensure_building(building)
        entry.limit = limit

    def record_spending(
        self,
        building: str,
        amount: float,
        description: str = "",
    ) -> dict:
        """
        Record a spending event for a building.

        Args:
            building: Building that spent.
            amount: Amount spent in dollars (must be positive).
            description: What the spending was for.

        Returns:
            Updated budget dict for the building.

        Raises:
            ValueError: If amount is not positive.
        """
        if amount <= 0:
            raise ValueError(f"Spending amount must be positive: {amount}")

        entry = self._ensure_building(building)
        entry.spent += amount
        entry.records.append(
            SpendingRecord(
                building=building,
                amount=amount,
                description=description,
                timestamp=datetime.now().isoformat(),
            )
        )
        return self.get_building_budget(building)

    def redistribute_unused(
        self,
        from_building: str,
        to_building: str,
        amount: float,
    ) -> dict:
        """
        Move unused budget from one building to another.

        Args:
            from_building: Source building.
            to_building: Destination building.
            amount: Amount to transfer (must be positive).

        Returns:
            Dict with from_budget and to_budget dicts.

        Raises:
            ValueError: If amount exceeds available unused budget or is not positive.
        """
        if amount <= 0:
            raise ValueError(f"Transfer amount must be positive: {amount}")

        source = self._ensure_building(from_building)
        if amount > source.remaining:
            raise ValueError(
                f"Cannot transfer ${amount:.2f} from {from_building}: "
                f"only ${source.remaining:.2f} unused"
            )

        dest = self._ensure_building(to_building)
        source.limit -= amount
        dest.limit += amount

        return {
            "from_budget": self.get_building_budget(from_building),
            "to_budget": self.get_building_budget(to_building),
        }

    def get_spending_report(self, period: str = "daily") -> dict:
        """
        Generate a spending report across all buildings.

        Args:
            period: Report period label (e.g. "daily", "weekly").
                    Currently used as metadata; all tracked spending
                    is included regardless of period.

        Returns:
            Dict with period, buildings (name -> spent), total_spent, total_budget.
        """
        buildings_spent: Dict[str, float] = {}
        total_spent = 0.0
        total_budget = 0.0

        for name, entry in self._buildings.items():
            buildings_spent[name] = entry.spent
            total_spent += entry.spent
            total_budget += entry.limit

        return {
            "period": period,
            "buildings": buildings_spent,
            "total_spent": total_spent,
            "total_budget": total_budget,
        }

    def set_emergency_budget(self, building: str, amount: float) -> dict:
        """
        Override a building's limit for critical work.

        Marks the building as having an emergency override and sets
        the new limit regardless of prior value.

        Args:
            building: Building name.
            amount: New emergency limit (must be positive).

        Returns:
            Updated budget dict for the building.

        Raises:
            ValueError: If amount is not positive.
        """
        if amount <= 0:
            raise ValueError(f"Emergency budget must be positive: {amount}")

        entry = self._ensure_building(building)
        entry.limit = amount
        entry.is_emergency = True
        return self.get_building_budget(building)

    def is_over_budget(self, building: str) -> bool:
        """
        Check if a building has exceeded its limit.

        Args:
            building: Building name.

        Returns:
            True if spent exceeds limit.
        """
        entry = self._ensure_building(building)
        return entry.spent > entry.limit
