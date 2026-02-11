"""
City Dashboard - Aggregates city-wide health data across all buildings.

Provides a unified view of building health, governor budget, trust
distribution, memory stats, and postal queue depth. All methods return
safe defaults so callers never crash on missing data.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional

BUILDINGS: List[str] = [
    "controltower",
    "factory",
    "port",
    "customs",
    "immigration",
    "embassy",
    "rnd",
    "testtrack",
    "repairshop",
    "memory",
    "museum",
    "locksmith",
    "postal",
    "infrastructure",
    "streetsweeper",
]


@dataclass
class BuildingHealth:
    """Health snapshot for a single building."""

    building: str
    status: str = "unknown"
    agent_count: int = 0
    success_rate: float = 0.0
    last_activity: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "building": self.building,
            "status": self.status,
            "agent_count": self.agent_count,
            "success_rate": self.success_rate,
            "last_activity": self.last_activity,
        }


class CityDashboard:
    """Aggregates city-wide health data from all Paradise City buildings."""

    def __init__(self) -> None:
        self._buildings = list(BUILDINGS)

    def get_building_health(self, building: str) -> dict:
        """Return health detail for a single building.

        Returns a dict with keys: building, status, agent_count,
        success_rate, last_activity. Falls back to safe defaults
        if real data is unavailable.
        """
        health = BuildingHealth(building=building)

        if building in self._buildings:
            health.status = "idle"

        return health.to_dict()

    def get_all_buildings(self) -> List[str]:
        """Return the list of all known building names."""
        return list(self._buildings)

    def get_governor_status(self) -> dict:
        """Return governor budget snapshot.

        Keys: budget_total, budget_used, budget_remaining.
        """
        try:
            from controltower.governor.governor import Governor

            gov = Governor()
            state = gov.get_state()
            total = getattr(state, "budget_total", 0.0)
            used = getattr(state, "budget_used", 0.0)
            return {
                "budget_total": float(total),
                "budget_used": float(used),
                "budget_remaining": float(total - used),
            }
        except Exception:
            return {
                "budget_total": 0.0,
                "budget_used": 0.0,
                "budget_remaining": 0.0,
            }

    def get_trust_distribution(self) -> Dict[str, int]:
        """Return a mapping of trust levels (L0-L3) to agent counts."""
        distribution: Dict[str, int] = {
            "L0": 0,
            "L1": 0,
            "L2": 0,
            "L3": 0,
        }

        try:
            from controltower.trust import TrustManager

            mgr = TrustManager()
            records = mgr.get_all_records()
            for record in records:
                level = getattr(record, "trust_level", 0)
                key = "L%d" % min(level, 3)
                distribution[key] = distribution.get(key, 0) + 1
        except Exception:
            pass

        return distribution

    def get_memory_stats(self) -> dict:
        """Return memory subsystem statistics.

        Keys: total_memories, due_for_review, avg_stability.
        """
        return {
            "total_memories": 0,
            "due_for_review": 0,
            "avg_stability": 0.0,
        }

    def get_postal_pending(self) -> dict:
        """Return postal queue depth.

        Keys: pending_escalations, pending_approvals.
        """
        return {
            "pending_escalations": 0,
            "pending_approvals": 0,
        }

    def to_json(self) -> str:
        """Return full dashboard state as formatted JSON."""
        data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "buildings": [
                self.get_building_health(b) for b in self._buildings
            ],
            "governor": self.get_governor_status(),
            "trust": self.get_trust_distribution(),
            "memory": self.get_memory_stats(),
            "postal": self.get_postal_pending(),
        }
        return json.dumps(data, indent=2)

    def to_text(self) -> str:
        """Return a human-readable text dashboard."""
        lines: List[str] = []
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        lines.append("Paradise City Dashboard  (%s)" % now)
        lines.append("=" * 60)

        # Buildings
        lines.append("")
        lines.append("Buildings")
        lines.append("-" * 40)
        for name in self._buildings:
            health = self.get_building_health(name)
            lines.append(
                "  %-20s  status=%-8s agents=%d  rate=%.0f%%"
                % (
                    health["building"],
                    health["status"],
                    health["agent_count"],
                    health["success_rate"] * 100,
                )
            )

        # Governor
        gov = self.get_governor_status()
        lines.append("")
        lines.append("Governor Budget")
        lines.append("-" * 40)
        lines.append("  Total:     $%.2f" % gov["budget_total"])
        lines.append("  Used:      $%.2f" % gov["budget_used"])
        lines.append("  Remaining: $%.2f" % gov["budget_remaining"])

        # Trust
        trust = self.get_trust_distribution()
        lines.append("")
        lines.append("Trust Distribution")
        lines.append("-" * 40)
        for level in ("L0", "L1", "L2", "L3"):
            lines.append("  %s: %d agents" % (level, trust[level]))

        # Memory
        mem = self.get_memory_stats()
        lines.append("")
        lines.append("Memory")
        lines.append("-" * 40)
        lines.append("  Total:        %d" % mem["total_memories"])
        lines.append("  Due review:   %d" % mem["due_for_review"])
        lines.append("  Avg stability: %.2f" % mem["avg_stability"])

        # Postal
        postal = self.get_postal_pending()
        lines.append("")
        lines.append("Postal")
        lines.append("-" * 40)
        lines.append(
            "  Pending escalations: %d" % postal["pending_escalations"]
        )
        lines.append(
            "  Pending approvals:   %d" % postal["pending_approvals"]
        )

        return "\n".join(lines)
