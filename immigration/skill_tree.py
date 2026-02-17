#!/usr/bin/env python3
"""
Immigration Skill Tree - Mode Catalog System

Manages 80 reasoning modes organized as an RPG-style skill tree.
Modes unlock through usage and success tracking.

Moved from Academy to Immigration as part of the building reorganization.

Usage:
    python -m immigration.skill_tree tree --show
    python -m immigration.skill_tree tree --cluster DIAGNOSTIC
    python -m immigration.skill_tree suggest --task "debug auth failure"
    python -m immigration.skill_tree mode --id 41
    python -m immigration.skill_tree unlock --mode 41 --reason "manual"
    python -m immigration.skill_tree record --mode 13 --success
    python -m immigration.skill_tree progress
"""

import argparse
import json
import sqlite3
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional


class ModeTier(Enum):
    BASIC = 1  # Unlocked by default
    INTERMEDIATE = 2  # Unlock at 5 uses of prereq
    ADVANCED = 3  # Unlock at 10 uses + 80% success
    EXPERT = 4  # Unlock at 20 uses + 90% success


@dataclass
class ReasoningMode:
    id: int
    name: str
    cluster: str
    tier: ModeTier
    description: str
    preamble: str
    prerequisites: list[int] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    unlocked: bool = False
    usage_count: int = 0
    success_count: int = 0

    @property
    def success_rate(self) -> float:
        """Calculate success rate."""
        if self.usage_count == 0:
            return 0.0
        return self.success_count / self.usage_count

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "cluster": self.cluster,
            "tier": self.tier.value,
            "description": self.description,
            "preamble": self.preamble,
            "prerequisites": self.prerequisites,
            "keywords": self.keywords,
            "unlocked": self.unlocked,
            "usage_count": self.usage_count,
            "success_count": self.success_count,
            "success_rate": round(self.success_rate, 2),
        }


# Default paths
IMMIGRATION_ROOT = Path(__file__).parent
CATALOG_DIR = IMMIGRATION_ROOT / "catalog"
MODES_FILE = CATALOG_DIR / "modes.json"
TREE_FILE = CATALOG_DIR / "skill_tree.json"
AUTONOMOUS_ROOT = Path.home() / ".autonomous" / "paradise-city" / "immigration"
DB_PATH = AUTONOMOUS_ROOT / "catalog.db"


class SkillTree:
    """Manages reasoning mode catalog with SQLite-backed progression tracking."""

    def __init__(self, db_path: Path = None):
        self.db_path = db_path or DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        # Load static definitions
        self.modes_data = self._load_modes()
        self.tree_data = self._load_tree()

        # Initialize database
        self._init_db()

        # Load mode state from DB
        self._load_state()

    def _load_modes(self) -> dict:
        """Load modes from JSON file."""
        if MODES_FILE.exists():
            return json.loads(MODES_FILE.read_text())
        return {"modes": []}

    def _load_tree(self) -> dict:
        """Load skill tree from JSON file."""
        if TREE_FILE.exists():
            return json.loads(TREE_FILE.read_text())
        return {"clusters": {}, "mode_definitions": {}, "unlock_requirements": {}}

    def _init_db(self):
        """Initialize SQLite database."""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS mode_state (
                    mode_id INTEGER PRIMARY KEY,
                    unlocked BOOLEAN DEFAULT FALSE,
                    unlock_reason TEXT,
                    unlock_date TEXT,
                    usage_count INTEGER DEFAULT 0,
                    success_count INTEGER DEFAULT 0,
                    last_used TEXT
                );

                CREATE TABLE IF NOT EXISTS mode_usage (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    mode_id INTEGER NOT NULL,
                    success BOOLEAN,
                    task_description TEXT,
                    used_at TEXT DEFAULT (datetime('now')),
                    FOREIGN KEY (mode_id) REFERENCES mode_state(mode_id)
                );

                CREATE TABLE IF NOT EXISTS unlock_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    mode_id INTEGER NOT NULL,
                    reason TEXT NOT NULL,
                    unlocked_at TEXT DEFAULT (datetime('now')),
                    FOREIGN KEY (mode_id) REFERENCES mode_state(mode_id)
                );

                CREATE INDEX IF NOT EXISTS idx_usage_mode ON mode_usage(mode_id);
                CREATE INDEX IF NOT EXISTS idx_usage_date ON mode_usage(used_at);
            """)

            # Initialize BASIC tier modes as unlocked
            for mode in self.modes_data.get("modes", []):
                if mode.get("tier") == 1:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO mode_state (mode_id, unlocked, unlock_reason, unlock_date)
                        VALUES (?, TRUE, 'basic_tier', datetime('now'))
                    """,
                        (mode["id"],),
                    )

    def _load_state(self):
        """Load mode state from database."""
        self.modes: dict[int, ReasoningMode] = {}

        # First load from JSON definitions
        for mode in self.modes_data.get("modes", []):
            self.modes[mode["id"]] = ReasoningMode(
                id=mode["id"],
                name=mode["name"],
                cluster=mode["cluster"],
                tier=ModeTier(mode.get("tier", 1)),
                description=mode["description"],
                preamble=mode["preamble"],
                keywords=mode.get("keywords", []),
                prerequisites=[],
                unlocked=mode.get("tier", 1) == 1,  # BASIC tier auto-unlocked
            )

        # Load higher tier modes from skill_tree.json
        for cluster_id, cluster_data in self.tree_data.get("clusters", {}).items():
            for path_mode in cluster_data.get("progression", []) + cluster_data.get(
                "alt_paths", []
            ):
                mode_id = path_mode.get("mode_id")
                if mode_id and mode_id not in self.modes:
                    # Check for definition in mode_definitions
                    mode_def = self.tree_data.get("mode_definitions", {}).get(str(mode_id), {})
                    self.modes[mode_id] = ReasoningMode(
                        id=mode_id,
                        name=path_mode.get("name", mode_def.get("name", f"Mode {mode_id}")),
                        cluster=cluster_id,
                        tier=ModeTier(path_mode.get("tier", 1)),
                        description=mode_def.get("description", ""),
                        preamble=mode_def.get("preamble", ""),
                        keywords=mode_def.get("keywords", []),
                        prerequisites=path_mode.get("prereqs", []),
                        unlocked=False,
                    )

        # Update from database state
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT mode_id, unlocked, usage_count, success_count
                FROM mode_state
            """)
            for row in cursor.fetchall():
                mode_id = row["mode_id"]
                if mode_id in self.modes:
                    self.modes[mode_id].unlocked = bool(row["unlocked"])
                    self.modes[mode_id].usage_count = row["usage_count"]
                    self.modes[mode_id].success_count = row["success_count"]

    def get_mode(self, mode_id: int) -> Optional[ReasoningMode]:
        """Get a mode by ID."""
        return self.modes.get(mode_id)

    def suggest(self, task_description: str, max_tier: ModeTier = None) -> list[ReasoningMode]:
        """Suggest modes for a task based on keywords."""
        task_lower = task_description.lower()
        task_words = set(task_lower.split())

        scored_modes = []
        for mode in self.modes.values():
            if not mode.unlocked:
                continue
            if max_tier and mode.tier.value > max_tier.value:
                continue

            # Score by keyword match
            score = 0
            for keyword in mode.keywords:
                if keyword in task_lower:
                    score += 2
                elif any(keyword in word for word in task_words):
                    score += 1

            # Bonus for higher tier modes (more powerful)
            score += (mode.tier.value - 1) * 0.5

            if score > 0:
                scored_modes.append((score, mode))

        # Sort by score descending
        scored_modes.sort(key=lambda x: -x[0])
        return [mode for _, mode in scored_modes[:5]]

    def record_usage(self, mode_id: int, success: bool, task_description: str = None):
        """Record mode usage and check for unlocks."""
        mode = self.get_mode(mode_id)
        if not mode:
            raise ValueError(f"Mode {mode_id} not found")

        with sqlite3.connect(self.db_path) as conn:
            # Ensure mode_state exists
            conn.execute(
                """
                INSERT OR IGNORE INTO mode_state (mode_id, unlocked, usage_count, success_count)
                VALUES (?, ?, 0, 0)
            """,
                (mode_id, mode.unlocked),
            )

            # Update usage counts
            if success:
                conn.execute(
                    """
                    UPDATE mode_state
                    SET usage_count = usage_count + 1,
                        success_count = success_count + 1,
                        last_used = datetime('now')
                    WHERE mode_id = ?
                """,
                    (mode_id,),
                )
            else:
                conn.execute(
                    """
                    UPDATE mode_state
                    SET usage_count = usage_count + 1,
                        last_used = datetime('now')
                    WHERE mode_id = ?
                """,
                    (mode_id,),
                )

            # Log usage
            conn.execute(
                """
                INSERT INTO mode_usage (mode_id, success, task_description)
                VALUES (?, ?, ?)
            """,
                (mode_id, success, task_description),
            )

        # Update in-memory state
        mode.usage_count += 1
        if success:
            mode.success_count += 1

        # Check for unlocks that this mode enables
        unlocked = self._check_unlocks()
        return unlocked

    def _check_unlocks(self) -> list[int]:
        """Check if any modes should be unlocked based on current state."""
        unlocked = []
        requirements = self.tree_data.get("unlock_requirements", {})

        for mode in self.modes.values():
            if mode.unlocked:
                continue

            # Check prerequisites
            if not mode.prerequisites:
                continue

            prereq_met = True
            for prereq_id in mode.prerequisites:
                prereq = self.get_mode(prereq_id)
                if not prereq or not prereq.unlocked:
                    prereq_met = False
                    break

                # Check tier-specific requirements
                tier_name = mode.tier.name
                req = requirements.get(tier_name, {})

                min_uses = req.get("prereq_uses", 0)
                min_rate = req.get("prereq_success_rate")

                if prereq.usage_count < min_uses:
                    prereq_met = False
                    break

                if min_rate and prereq.success_rate < min_rate:
                    prereq_met = False
                    break

            if prereq_met:
                self.unlock(mode.id, "progression")
                unlocked.append(mode.id)

        return unlocked

    def check_unlock(self, mode_id: int) -> bool:
        """Check if prerequisites are met for unlock."""
        mode = self.get_mode(mode_id)
        if not mode:
            return False
        if mode.unlocked:
            return True

        requirements = self.tree_data.get("unlock_requirements", {})

        for prereq_id in mode.prerequisites:
            prereq = self.get_mode(prereq_id)
            if not prereq or not prereq.unlocked:
                return False

            tier_name = mode.tier.name
            req = requirements.get(tier_name, {})

            min_uses = req.get("prereq_uses", 0)
            min_rate = req.get("prereq_success_rate")

            if prereq.usage_count < min_uses:
                return False
            if min_rate and prereq.success_rate < min_rate:
                return False

        return True

    def unlock(self, mode_id: int, reason: str) -> bool:
        """Manually unlock a mode."""
        mode = self.get_mode(mode_id)
        if not mode:
            return False

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO mode_state (mode_id, unlocked, unlock_reason, unlock_date)
                VALUES (?, TRUE, ?, datetime('now'))
                ON CONFLICT(mode_id) DO UPDATE SET
                    unlocked = TRUE,
                    unlock_reason = excluded.unlock_reason,
                    unlock_date = excluded.unlock_date
            """,
                (mode_id, reason),
            )

            conn.execute(
                """
                INSERT INTO unlock_log (mode_id, reason) VALUES (?, ?)
            """,
                (mode_id, reason),
            )

        mode.unlocked = True
        return True

    def tree(self, cluster: str = None) -> dict:
        """Get skill tree visualization data."""
        result = {}

        clusters_data = self.tree_data.get("clusters", {})
        for cluster_id, cluster_info in clusters_data.items():
            if cluster and cluster.upper() != cluster_id:
                continue

            cluster_tree = {
                "name": cluster_info["name"],
                "description": cluster_info["description"],
                "progression": [],
                "alt_paths": [],
            }

            for path_mode in cluster_info.get("progression", []):
                mode_id = path_mode.get("mode_id")
                mode = self.get_mode(mode_id) if mode_id else None
                cluster_tree["progression"].append(
                    {
                        "tier": path_mode["tier"],
                        "mode_id": mode_id,
                        "name": path_mode["name"],
                        "unlocked": mode.unlocked if mode else False,
                        "usage_count": mode.usage_count if mode else 0,
                        "success_rate": mode.success_rate if mode else 0,
                        "type": path_mode.get("type"),
                    }
                )

            for alt_mode in cluster_info.get("alt_paths", []):
                mode_id = alt_mode.get("mode_id")
                mode = self.get_mode(mode_id) if mode_id else None
                cluster_tree["alt_paths"].append(
                    {
                        "tier": alt_mode["tier"],
                        "mode_id": mode_id,
                        "name": alt_mode["name"],
                        "unlocked": mode.unlocked if mode else False,
                        "usage_count": mode.usage_count if mode else 0,
                    }
                )

            result[cluster_id] = cluster_tree

        return result

    def progress(self) -> dict:
        """Get overall progress stats."""
        total = len(self.modes)
        unlocked = sum(1 for m in self.modes.values() if m.unlocked)
        total_uses = sum(m.usage_count for m in self.modes.values())
        total_successes = sum(m.success_count for m in self.modes.values())

        by_tier = {}
        for tier in ModeTier:
            tier_modes = [m for m in self.modes.values() if m.tier == tier]
            tier_unlocked = [m for m in tier_modes if m.unlocked]
            by_tier[tier.name] = {
                "total": len(tier_modes),
                "unlocked": len(tier_unlocked),
            }

        by_cluster = {}
        for cluster_id in self.tree_data.get("clusters", {}).keys():
            cluster_modes = [m for m in self.modes.values() if m.cluster == cluster_id]
            cluster_unlocked = [m for m in cluster_modes if m.unlocked]
            by_cluster[cluster_id] = {
                "total": len(cluster_modes),
                "unlocked": len(cluster_unlocked),
            }

        return {
            "total_modes": total,
            "unlocked": unlocked,
            "locked": total - unlocked,
            "percentage": round(unlocked / total * 100, 1) if total > 0 else 0,
            "total_uses": total_uses,
            "total_successes": total_successes,
            "overall_success_rate": round(total_successes / total_uses * 100, 1)
            if total_uses > 0
            else 0,
            "by_tier": by_tier,
            "by_cluster": by_cluster,
        }


# Backwards compatibility alias
ModeCatalog = SkillTree


def print_ascii_tree(tree_data: dict, cluster: str = None):
    """Print ASCII visualization of skill tree."""
    tier_labels = {1: "BASIC", 2: "INTERMEDIATE", 3: "ADVANCED", 4: "EXPERT"}

    for cluster_id, cluster_info in tree_data.items():
        print(f"\n{'=' * 60}")
        print(f"  {cluster_info['name'].upper()}")
        print(f"  {cluster_info['description']}")
        print("=" * 60)

        # Main progression
        print("\nMain Progression:")
        for i, mode in enumerate(cluster_info["progression"]):
            status = "[X]" if mode["unlocked"] else "[ ]"
            tier_label = tier_labels.get(mode["tier"], "?")

            if mode.get("type") == "combo":
                name = f"(COMBO) {mode['name']}"
            else:
                name = mode["name"]

            arrow = " --> " if i < len(cluster_info["progression"]) - 1 else ""
            usage = f"({mode['usage_count']} uses)" if mode["usage_count"] > 0 else ""

            print(f"  {status} T{mode['tier']}: {name} {usage}{arrow}")

        # Alt paths
        if cluster_info["alt_paths"]:
            print("\nAlternate Paths:")
            for mode in cluster_info["alt_paths"]:
                status = "[X]" if mode["unlocked"] else "[ ]"
                usage = f"({mode['usage_count']} uses)" if mode["usage_count"] > 0 else ""
                print(f"  {status} T{mode['tier']}: {mode['name']} {usage}")

    print()


def main():
    parser = argparse.ArgumentParser(description="Immigration Skill Tree - Mode Catalog System")
    subparsers = parser.add_subparsers(dest="command")

    # tree command
    tree_parser = subparsers.add_parser("tree", help="Show skill tree")
    tree_parser.add_argument("--show", action="store_true", help="Show ASCII tree")
    tree_parser.add_argument("--cluster", help="Filter by cluster (DIAGNOSTIC, CRITICAL, etc)")
    tree_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # suggest command
    suggest_parser = subparsers.add_parser("suggest", help="Suggest modes for a task")
    suggest_parser.add_argument("--task", required=True, help="Task description")
    suggest_parser.add_argument(
        "--max-tier", type=int, choices=[1, 2, 3, 4], help="Max tier to suggest"
    )

    # mode command
    mode_parser = subparsers.add_parser("mode", help="Show mode details")
    mode_parser.add_argument("--id", type=int, required=True, help="Mode ID")

    # unlock command
    unlock_parser = subparsers.add_parser("unlock", help="Manually unlock a mode")
    unlock_parser.add_argument("--mode", type=int, required=True, help="Mode ID")
    unlock_parser.add_argument("--reason", required=True, help="Unlock reason")

    # record command
    record_parser = subparsers.add_parser("record", help="Record mode usage")
    record_parser.add_argument("--mode", type=int, required=True, help="Mode ID")
    record_parser.add_argument("--success", action="store_true", help="Mark as successful")
    record_parser.add_argument("--fail", action="store_true", help="Mark as failed")
    record_parser.add_argument("--task", help="Task description")

    # progress command
    subparsers.add_parser("progress", help="Show overall progress")

    # list command
    list_parser = subparsers.add_parser("list", help="List modes")
    list_parser.add_argument("--unlocked", action="store_true", help="Only unlocked")
    list_parser.add_argument("--locked", action="store_true", help="Only locked")
    list_parser.add_argument("--cluster", help="Filter by cluster")
    list_parser.add_argument("--tier", type=int, choices=[1, 2, 3, 4], help="Filter by tier")

    args = parser.parse_args()
    skill_tree = SkillTree()

    if args.command == "tree":
        tree_data = skill_tree.tree(cluster=args.cluster)
        if args.json:
            print(json.dumps(tree_data, indent=2))
        else:
            print_ascii_tree(tree_data)

    elif args.command == "suggest":
        max_tier = ModeTier(args.max_tier) if args.max_tier else None
        suggestions = skill_tree.suggest(args.task, max_tier=max_tier)
        if suggestions:
            print(f"\nSuggested modes for: '{args.task}'")
            print("-" * 50)
            for mode in suggestions:
                print(f"  [{mode.cluster}] {mode.name} (T{mode.tier.value})")
                print(f"    {mode.description}")
                print()
        else:
            print("No matching modes found. Try different keywords.")

    elif args.command == "mode":
        mode = skill_tree.get_mode(args.id)
        if mode:
            print(f"\nMode #{mode.id}: {mode.name}")
            print("=" * 50)
            print(f"Cluster: {mode.cluster}")
            print(f"Tier: {mode.tier.name} (T{mode.tier.value})")
            print(f"Status: {'UNLOCKED' if mode.unlocked else 'LOCKED'}")
            print(
                f"Usage: {mode.usage_count} uses, {mode.success_count} successes ({mode.success_rate:.0%})"
            )
            print(f"\nDescription: {mode.description}")
            print(f"\nPreamble:\n{mode.preamble}")
            if mode.prerequisites:
                prereqs = [skill_tree.get_mode(p) for p in mode.prerequisites]
                prereq_names = [
                    p.name if p else f"Mode {pid}" for pid, p in zip(mode.prerequisites, prereqs)
                ]
                print(f"\nPrerequisites: {', '.join(prereq_names)}")
            print(f"\nKeywords: {', '.join(mode.keywords)}")
        else:
            print(f"Mode {args.id} not found")

    elif args.command == "unlock":
        if skill_tree.unlock(args.mode, args.reason):
            mode = skill_tree.get_mode(args.mode)
            print(f"Unlocked: {mode.name} (reason: {args.reason})")
        else:
            print(f"Failed to unlock mode {args.mode}")

    elif args.command == "record":
        success = args.success or not args.fail  # Default to success if neither specified
        try:
            unlocked = skill_tree.record_usage(args.mode, success, args.task)
            mode = skill_tree.get_mode(args.mode)
            status = "success" if success else "failure"
            print(f"Recorded {status} for {mode.name}")
            print(f"  Usage: {mode.usage_count}, Success rate: {mode.success_rate:.0%}")
            if unlocked:
                for mode_id in unlocked:
                    unlocked_mode = skill_tree.get_mode(mode_id)
                    print(f"  NEW UNLOCK: {unlocked_mode.name}!")
        except ValueError as e:
            print(f"Error: {e}")

    elif args.command == "progress":
        progress = skill_tree.progress()
        print(
            f"\nImmigration Skill Tree Progress: {progress['unlocked']}/{progress['total_modes']} ({progress['percentage']}%)"
        )
        print("=" * 50)
        print(f"Total uses: {progress['total_uses']}")
        print(f"Overall success rate: {progress['overall_success_rate']}%")
        print("\nBy Tier:")
        for tier, stats in progress["by_tier"].items():
            bar = "#" * stats["unlocked"] + "-" * (stats["total"] - stats["unlocked"])
            print(f"  {tier:12}: [{bar}] {stats['unlocked']}/{stats['total']}")
        print("\nBy Cluster:")
        for cluster, stats in progress["by_cluster"].items():
            bar = "#" * stats["unlocked"] + "-" * (stats["total"] - stats["unlocked"])
            print(f"  {cluster:12}: [{bar}] {stats['unlocked']}/{stats['total']}")

    elif args.command == "list":
        modes = list(skill_tree.modes.values())
        if args.unlocked:
            modes = [m for m in modes if m.unlocked]
        if args.locked:
            modes = [m for m in modes if not m.unlocked]
        if args.cluster:
            modes = [m for m in modes if m.cluster == args.cluster.upper()]
        if args.tier:
            modes = [m for m in modes if m.tier.value == args.tier]

        if modes:
            print(f"\n{'ID':>4}  {'Status':8}  {'Tier':12}  {'Cluster':12}  Name")
            print("-" * 70)
            for mode in sorted(modes, key=lambda m: (m.cluster, m.tier.value, m.id)):
                status = "UNLOCKED" if mode.unlocked else "LOCKED"
                print(
                    f"{mode.id:4}  {status:8}  {mode.tier.name:12}  {mode.cluster:12}  {mode.name}"
                )
        else:
            print("No modes match the filter criteria")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
