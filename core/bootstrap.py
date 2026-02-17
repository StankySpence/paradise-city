#!/usr/bin/env python3
"""
Paradise City Bootstrap Sequence

Defines the cold-start sequence for initializing Paradise City.
Addresses Gap 6.1: First Agent Bootstrap

The bootstrap sequence:
1. Create core state directories
2. Initialize Control Tower Director (hardcoded, no external routing)
3. Director initializes Immigration, Factory, then other buildings
4. After bootstrap, normal spawning resumes

USAGE:
    # CLI
    python -m core.bootstrap init
    python -m core.bootstrap status
    python -m core.bootstrap reset

    # Programmatic
    from core.bootstrap import Bootstrap, BootstrapPhase
    bs = Bootstrap()
    bs.run()
"""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

# Bootstrap state location
STATE_ROOT = Path.home() / ".autonomous" / "paradise-city"
BOOTSTRAP_STATE_FILE = STATE_ROOT / "bootstrap_state.json"

# Required directories for Paradise City operation (V3 Architecture)
REQUIRED_DIRECTORIES = [
    STATE_ROOT / "controltower" / "decisions",
    STATE_ROOT / "controltower" / "directives",
    STATE_ROOT / "factory" / "tickets",
    STATE_ROOT / "factory" / "health",
    STATE_ROOT / "immigration" / "agents",
    STATE_ROOT / "immigration" / "charters",
    STATE_ROOT / "customs" / "routing",
    STATE_ROOT / "postal" / "inbox",
    STATE_ROOT / "postal" / "outbox",
    STATE_ROOT / "memory",
    STATE_ROOT / "streetsweeper" / "reports",
    STATE_ROOT / "rnd" / "research",
    STATE_ROOT / "schemas",
]

# Buildings to initialize in order (dependencies matter) - V3 Architecture
BUILDING_INIT_ORDER = [
    "controltower",  # Must be first - manages everything
    "governor",  # Budget management
    "immigration",  # Agent assembly (replaces academy)
    "customs",  # Tier routing
    "factory",  # Work execution
    "memory",  # Knowledge storage
    "postal",  # Communication
    "streetsweeper",  # Health monitoring
    "rnd",  # Research & Discovery
]


class BootstrapPhase(Enum):
    """Bootstrap phases."""

    NOT_STARTED = "not_started"
    DIRECTORIES_CREATED = "directories_created"
    CONTROL_TOWER_READY = "control_tower_ready"
    IMMIGRATION_READY = "immigration_ready"  # V3: replaces academy_ready
    FACTORY_READY = "factory_ready"
    ALL_BUILDINGS_READY = "all_buildings_ready"
    COMPLETE = "complete"


@dataclass
class BootstrapState:
    """Persistent bootstrap state."""

    phase: BootstrapPhase = BootstrapPhase.NOT_STARTED
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    buildings_initialized: list[str] = field(default_factory=list)
    errors: list[dict] = field(default_factory=list)
    version: str = "1.0.0"

    def to_dict(self) -> dict:
        return {
            "phase": self.phase.value,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "buildings_initialized": self.buildings_initialized,
            "errors": self.errors,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "BootstrapState":
        return cls(
            phase=BootstrapPhase(data.get("phase", "not_started")),
            started_at=datetime.fromisoformat(data["started_at"])
            if data.get("started_at")
            else None,
            completed_at=datetime.fromisoformat(data["completed_at"])
            if data.get("completed_at")
            else None,
            buildings_initialized=data.get("buildings_initialized", []),
            errors=data.get("errors", []),
            version=data.get("version", "1.0.0"),
        )


class Bootstrap:
    """
    Paradise City bootstrap manager.

    Handles cold-start initialization when no state exists.
    """

    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger("paradise.bootstrap")
        self.state = self._load_state()

    def _load_state(self) -> BootstrapState:
        """Load bootstrap state from disk."""
        if BOOTSTRAP_STATE_FILE.exists():
            try:
                data = json.loads(BOOTSTRAP_STATE_FILE.read_text())
                return BootstrapState.from_dict(data)
            except Exception as e:
                self.logger.warning(f"Failed to load bootstrap state: {e}")
        return BootstrapState()

    def _save_state(self):
        """Persist bootstrap state to disk."""
        BOOTSTRAP_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        BOOTSTRAP_STATE_FILE.write_text(json.dumps(self.state.to_dict(), indent=2))

    def is_complete(self) -> bool:
        """Check if bootstrap has completed."""
        return self.state.phase == BootstrapPhase.COMPLETE

    def needs_bootstrap(self) -> bool:
        """Check if bootstrap is needed."""
        # Bootstrap needed if:
        # 1. State file doesn't exist
        # 2. Phase is not COMPLETE
        # 3. Critical directories are missing
        if not BOOTSTRAP_STATE_FILE.exists():
            return True
        if self.state.phase != BootstrapPhase.COMPLETE:
            return True
        # Verify critical directories exist
        for d in REQUIRED_DIRECTORIES[:4]:  # Check first 4 critical ones
            if not d.exists():
                return True
        return False

    def run(self, force: bool = False) -> bool:
        """
        Run the bootstrap sequence.

        Args:
            force: If True, re-run even if already complete

        Returns:
            True if bootstrap completed successfully
        """
        if self.is_complete() and not force:
            self.logger.info("Bootstrap already complete. Use force=True to re-run.")
            return True

        self.state.started_at = datetime.now(timezone.utc)
        self.state.errors = []
        self._save_state()

        try:
            # Phase 1: Create directories
            self._create_directories()
            self.state.phase = BootstrapPhase.DIRECTORIES_CREATED
            self._save_state()

            # Phase 2: Initialize Control Tower
            self._init_control_tower()
            self.state.phase = BootstrapPhase.CONTROL_TOWER_READY
            self.state.buildings_initialized.append("controltower")
            self._save_state()

            # Phase 3: Initialize Immigration (V3: replaces Academy)
            self._init_immigration()
            self.state.phase = BootstrapPhase.IMMIGRATION_READY
            self.state.buildings_initialized.append("immigration")
            self._save_state()

            # Phase 4: Initialize Factory
            self._init_factory()
            self.state.phase = BootstrapPhase.FACTORY_READY
            self.state.buildings_initialized.append("factory")
            self._save_state()

            # Phase 5: Initialize remaining buildings
            remaining = [
                b for b in BUILDING_INIT_ORDER if b not in self.state.buildings_initialized
            ]
            for building in remaining:
                self._init_building(building)
                self.state.buildings_initialized.append(building)
                self._save_state()

            self.state.phase = BootstrapPhase.ALL_BUILDINGS_READY
            self._save_state()

            # Phase 6: Final verification
            self._verify_bootstrap()
            self.state.phase = BootstrapPhase.COMPLETE
            self.state.completed_at = datetime.now(timezone.utc)
            self._save_state()

            self.logger.info("Bootstrap complete!")
            return True

        except Exception as e:
            self.logger.error(f"Bootstrap failed: {e}")
            self.state.errors.append(
                {
                    "phase": self.state.phase.value,
                    "error": str(e),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
            self._save_state()
            return False

    def _create_directories(self):
        """Create all required directories."""
        self.logger.info("Creating directories...")
        for directory in REQUIRED_DIRECTORIES:
            directory.mkdir(parents=True, exist_ok=True)
            self.logger.debug(f"Created: {directory}")

    def _init_control_tower(self):
        """Initialize Control Tower - the first building."""
        self.logger.info("Initializing Control Tower...")

        # Create Control Tower state
        ct_root = STATE_ROOT / "controltower"

        # Initialize projects database
        projects_db = ct_root / "projects.db"
        if not projects_db.exists():
            self._init_sqlite_db(projects_db, "projects")

        # Initialize decisions database
        decisions_db = ct_root / "decisions.db"
        if not decisions_db.exists():
            self._init_sqlite_db(decisions_db, "decisions")

        # Initialize feedback database
        feedback_db = ct_root / "feedback.db"
        if not feedback_db.exists():
            self._init_sqlite_db(feedback_db, "feedback")

        # Initialize trust database
        trust_db = ct_root / "trust.db"
        if not trust_db.exists():
            self._init_sqlite_db(trust_db, "trust")

        self.logger.info("Control Tower ready.")

    def _init_immigration(self):
        """Initialize Immigration for agent assembly (V3: replaces Academy)."""
        self.logger.info("Initializing Immigration...")

        immigration_root = STATE_ROOT / "immigration"

        # Initialize agent registry database
        registry_db = immigration_root / "agent_registry.db"
        if not registry_db.exists():
            self._init_sqlite_db(registry_db, "agent_registry")

        # Create agents and charters directories
        (immigration_root / "agents").mkdir(parents=True, exist_ok=True)
        (immigration_root / "charters").mkdir(parents=True, exist_ok=True)

        self.logger.info("Immigration ready.")

    def _init_factory(self):
        """Initialize Factory for work execution."""
        self.logger.info("Initializing Factory...")

        factory_root = STATE_ROOT / "factory"

        # Create stations
        stations_dir = factory_root / "stations"
        stations_dir.mkdir(parents=True, exist_ok=True)

        # Create plates directory
        plates_dir = factory_root / "plates"
        plates_dir.mkdir(parents=True, exist_ok=True)

        # Initialize patterns database
        patterns_db = factory_root / "patterns.db"
        if not patterns_db.exists():
            self._init_sqlite_db(patterns_db, "patterns")

        self.logger.info("Factory ready.")

    def _init_building(self, building: str):
        """Initialize a generic building."""
        self.logger.info(f"Initializing {building}...")

        building_root = STATE_ROOT / building
        building_root.mkdir(parents=True, exist_ok=True)

        # Each building may have specific initialization
        if building == "governor":
            self._init_governor(building_root)
        elif building == "customs":
            self._init_customs(building_root)
        elif building == "memory":
            self._init_memory(building_root)
        elif building == "postal":
            self._init_postal(building_root)
        elif building == "streetsweeper":
            self._init_streetsweeper(building_root)
        elif building == "rnd":
            self._init_rnd(building_root)

        self.logger.info(f"{building} ready.")

    def _init_governor(self, root: Path):
        """Initialize Governor budget management."""
        # Create budget state file
        budget_file = root / "budget_state.json"
        if not budget_file.exists():
            budget_file.write_text(
                json.dumps(
                    {
                        "daily_budget": 10.0,
                        "spent_today": 0.0,
                        "budget_reset_hour": 0,
                        "last_reset": datetime.now(timezone.utc).isoformat(),
                    },
                    indent=2,
                )
            )

    def _init_customs(self, root: Path):
        """Initialize Customs for tier routing."""
        # Create routing config
        (root / "routing").mkdir(parents=True, exist_ok=True)

    def _init_memory(self, root: Path):
        """Initialize Memory (Cognee) storage."""
        # Memory uses Cognee, minimal init needed
        pass

    def _init_postal(self, root: Path):
        """Initialize Postal communication."""
        # Create routes config
        routes_dir = root / "routes"
        routes_dir.mkdir(parents=True, exist_ok=True)

        routes_file = routes_dir / "routes.json"
        if not routes_file.exists():
            routes_file.write_text(
                json.dumps(
                    {
                        "routes": [
                            {"from": "factory", "to": "controltower", "type": "report"},
                            {"from": "factory", "to": "repairshop", "type": "escalation"},
                            {"from": "immigration", "to": "factory", "type": "agent"},
                            {"from": "rnd", "to": "factory", "type": "research"},
                            {"from": "streetsweeper", "to": "controltower", "type": "health"},
                        ]
                    },
                    indent=2,
                )
            )

    def _init_streetsweeper(self, root: Path):
        """Initialize Street Sweeper health monitoring."""
        # Create reports directory
        reports_dir = root / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)

    def _init_rnd(self, root: Path):
        """Initialize R&D research building."""
        # Create research and discovery directories
        (root / "research").mkdir(parents=True, exist_ok=True)
        (root / "discovery").mkdir(parents=True, exist_ok=True)

    def _init_sqlite_db(self, db_path: Path, db_type: str):
        """Initialize a SQLite database with basic schema."""
        import sqlite3

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        # Create a simple metadata table for all DBs
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS _metadata (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TEXT
            )
        """)
        cursor.execute(
            """
            INSERT OR REPLACE INTO _metadata (key, value, updated_at)
            VALUES ('db_type', ?, ?)
        """,
            (db_type, datetime.now(timezone.utc).isoformat()),
        )
        cursor.execute(
            """
            INSERT OR REPLACE INTO _metadata (key, value, updated_at)
            VALUES ('created_at', ?, ?)
        """,
            (datetime.now(timezone.utc).isoformat(), datetime.now(timezone.utc).isoformat()),
        )

        conn.commit()
        conn.close()

    def _verify_bootstrap(self):
        """Verify bootstrap completed successfully."""
        self.logger.info("Verifying bootstrap...")

        # Check all directories exist
        missing_dirs = [d for d in REQUIRED_DIRECTORIES if not d.exists()]
        if missing_dirs:
            raise RuntimeError(f"Missing directories: {missing_dirs}")

        # Check all buildings initialized
        missing_buildings = [
            b for b in BUILDING_INIT_ORDER if b not in self.state.buildings_initialized
        ]
        if missing_buildings:
            raise RuntimeError(f"Missing buildings: {missing_buildings}")

        self.logger.info("Bootstrap verification passed.")

    def reset(self):
        """Reset bootstrap state (for testing)."""
        self.state = BootstrapState()
        if BOOTSTRAP_STATE_FILE.exists():
            BOOTSTRAP_STATE_FILE.unlink()
        self.logger.info("Bootstrap state reset.")

    def status(self) -> dict:
        """Get current bootstrap status."""
        return {
            "phase": self.state.phase.value,
            "is_complete": self.is_complete(),
            "needs_bootstrap": self.needs_bootstrap(),
            "buildings_initialized": self.state.buildings_initialized,
            "started_at": self.state.started_at.isoformat() if self.state.started_at else None,
            "completed_at": self.state.completed_at.isoformat()
            if self.state.completed_at
            else None,
            "errors": self.state.errors,
        }


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Paradise City Bootstrap")
    parser.add_argument("command", choices=["init", "status", "reset"], help="Bootstrap command")
    parser.add_argument("--force", action="store_true", help="Force re-run even if complete")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")

    args = parser.parse_args()

    # Setup logging
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    bootstrap = Bootstrap()

    if args.command == "init":
        success = bootstrap.run(force=args.force)
        exit(0 if success else 1)

    elif args.command == "status":
        status = bootstrap.status()
        print(json.dumps(status, indent=2))

    elif args.command == "reset":
        bootstrap.reset()
        print("Bootstrap state reset.")


if __name__ == "__main__":
    main()
