"""
Checkpoint Manager - Graceful State Preservation.

Ensures we never leave code in a broken state:
- Checkpoint after each phase
- Rollback to last stable state
- Track what can be shipped at each point
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional
import json


@dataclass
class Checkpoint:
    """A stable checkpoint in execution."""
    id: str
    phase: str
    description: str
    created_at: str
    spent: float
    remaining: float
    can_ship: bool = True
    files_changed: list = field(default_factory=list)
    tests_passing: bool = True
    notes: str = ""


class CheckpointManager:
    """
    Manages checkpoints for graceful degradation.

    Key principle: Never leave code broken.
    Always have a shippable state to fall back to.
    """

    def __init__(self, data_dir: Optional[Path] = None):
        """Initialize checkpoint manager."""
        self.data_dir = data_dir or Path.home() / ".autonomous/paradise-city/governor/checkpoints"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.checkpoints: list[Checkpoint] = []
        self._load()

    def _load(self) -> None:
        """Load checkpoints from disk."""
        checkpoint_file = self.data_dir / "checkpoints.json"
        if checkpoint_file.exists():
            try:
                data = json.loads(checkpoint_file.read_text())
                self.checkpoints = [
                    Checkpoint(**cp) for cp in data.get("checkpoints", [])
                ]
            except (json.JSONDecodeError, TypeError):
                self.checkpoints = []

    def _save(self) -> None:
        """Save checkpoints to disk."""
        checkpoint_file = self.data_dir / "checkpoints.json"
        data = {
            "checkpoints": [
                {
                    "id": cp.id,
                    "phase": cp.phase,
                    "description": cp.description,
                    "created_at": cp.created_at,
                    "spent": cp.spent,
                    "remaining": cp.remaining,
                    "can_ship": cp.can_ship,
                    "files_changed": cp.files_changed,
                    "tests_passing": cp.tests_passing,
                    "notes": cp.notes,
                }
                for cp in self.checkpoints
            ],
            "updated_at": datetime.now().isoformat(),
        }
        checkpoint_file.write_text(json.dumps(data, indent=2))

    def create(
        self,
        phase: str,
        description: str,
        spent: float,
        remaining: float,
        files_changed: Optional[list] = None,
        tests_passing: bool = True,
        can_ship: bool = True,
        notes: str = "",
    ) -> Checkpoint:
        """
        Create a new checkpoint.

        Args:
            phase: Phase name
            description: What was completed
            spent: Budget spent at this point
            remaining: Budget remaining
            files_changed: List of files modified
            tests_passing: Whether tests pass
            can_ship: Whether this state is shippable
            notes: Additional notes

        Returns:
            The created checkpoint
        """
        checkpoint = Checkpoint(
            id=f"CP-{len(self.checkpoints) + 1:03d}",
            phase=phase,
            description=description,
            created_at=datetime.now().isoformat(),
            spent=spent,
            remaining=remaining,
            files_changed=files_changed or [],
            tests_passing=tests_passing,
            can_ship=can_ship,
            notes=notes,
        )
        self.checkpoints.append(checkpoint)
        self._save()
        return checkpoint

    def last_shippable(self) -> Optional[Checkpoint]:
        """Get the last shippable checkpoint."""
        for cp in reversed(self.checkpoints):
            if cp.can_ship and cp.tests_passing:
                return cp
        return None

    def get(self, checkpoint_id: str) -> Optional[Checkpoint]:
        """Get a checkpoint by ID."""
        for cp in self.checkpoints:
            if cp.id == checkpoint_id:
                return cp
        return None

    def summary(self) -> dict:
        """Get checkpoint summary."""
        shippable = [cp for cp in self.checkpoints if cp.can_ship]
        return {
            "total_checkpoints": len(self.checkpoints),
            "shippable_checkpoints": len(shippable),
            "last_checkpoint": self.checkpoints[-1].id if self.checkpoints else None,
            "last_shippable": self.last_shippable().id if self.last_shippable() else None,
            "phases_completed": [cp.phase for cp in self.checkpoints],
        }

    def clear(self) -> None:
        """Clear all checkpoints (new project/session)."""
        self.checkpoints = []
        self._save()
