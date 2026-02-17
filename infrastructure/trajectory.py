"""
Trajectory Narratives - Task execution storytelling.

Captures HOW work was done, not just WHAT was learned.
Structured as chapters with events, decisions, and retrospectives.

Storage: ~/.autonomous/paradise-city/trajectories/

Usage:
    from infrastructure.trajectory import TrajectoryRecorder, get_recorder

    recorder = get_recorder()
    traj_id = recorder.start(ticket_id="TKT-123")
    recorder.add_chapter(traj_id, "Investigation")
    recorder.add_event(traj_id, "read_file", "Read config.py", "Found issue")
    recorder.add_chapter(traj_id, "Implementation")
    recorder.add_event(traj_id, "edit", "Fixed validation bug")
    recorder.complete(traj_id, retrospective="Key insight: validation order matters")
"""

import argparse
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

TRAJECTORY_ROOT = Path.home() / ".autonomous" / "paradise-city" / "trajectories"


@dataclass
class TrajectoryEvent:
    """A single event in a trajectory."""

    timestamp: str
    action: str  # e.g., "read_file", "search", "edit", "decision"
    description: str
    outcome: Optional[str] = None
    confidence: float = 1.0

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "action": self.action,
            "description": self.description,
            "outcome": self.outcome,
            "confidence": self.confidence,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TrajectoryEvent":
        return cls(
            timestamp=data["timestamp"],
            action=data["action"],
            description=data["description"],
            outcome=data.get("outcome"),
            confidence=data.get("confidence", 1.0),
        )


@dataclass
class TrajectoryChapter:
    """A chapter in the trajectory narrative."""

    title: str  # e.g., "Investigation", "Implementation", "Debugging"
    events: list[TrajectoryEvent] = field(default_factory=list)
    summary: Optional[str] = None
    started_at: str = field(default_factory=lambda: datetime.now().isoformat())
    ended_at: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "events": [e.to_dict() for e in self.events],
            "summary": self.summary,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TrajectoryChapter":
        return cls(
            title=data["title"],
            events=[TrajectoryEvent.from_dict(e) for e in data.get("events", [])],
            summary=data.get("summary"),
            started_at=data.get("started_at", datetime.now().isoformat()),
            ended_at=data.get("ended_at"),
        )

    def add_event(
        self, action: str, description: str, outcome: str = None, confidence: float = 1.0
    ) -> TrajectoryEvent:
        """Add an event to this chapter."""
        event = TrajectoryEvent(
            timestamp=datetime.now().isoformat(),
            action=action,
            description=description,
            outcome=outcome,
            confidence=confidence,
        )
        self.events.append(event)
        return event

    def close(self, summary: Optional[str] = None):
        """Close this chapter."""
        self.ended_at = datetime.now().isoformat()
        if summary:
            self.summary = summary


@dataclass
class Trajectory:
    """Complete trajectory for a ticket."""

    trajectory_id: str
    ticket_id: str
    chapters: list[TrajectoryChapter] = field(default_factory=list)
    retrospective: Optional[str] = None
    key_learnings: list[str] = field(default_factory=list)
    confidence: float = 1.0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    completed_at: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "trajectory_id": self.trajectory_id,
            "ticket_id": self.ticket_id,
            "chapters": [c.to_dict() for c in self.chapters],
            "retrospective": self.retrospective,
            "key_learnings": self.key_learnings,
            "confidence": self.confidence,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Trajectory":
        return cls(
            trajectory_id=data["trajectory_id"],
            ticket_id=data["ticket_id"],
            chapters=[TrajectoryChapter.from_dict(c) for c in data.get("chapters", [])],
            retrospective=data.get("retrospective"),
            key_learnings=data.get("key_learnings", []),
            confidence=data.get("confidence", 1.0),
            created_at=data.get("created_at", datetime.now().isoformat()),
            completed_at=data.get("completed_at"),
        )

    def current_chapter(self) -> Optional[TrajectoryChapter]:
        """Get the current (last unclosed) chapter."""
        if not self.chapters:
            return None
        last = self.chapters[-1]
        return last if last.ended_at is None else None

    def total_events(self) -> int:
        """Count total events across all chapters."""
        return sum(len(c.events) for c in self.chapters)

    def duration_seconds(self) -> Optional[float]:
        """Calculate trajectory duration in seconds."""
        if not self.completed_at:
            return None
        start = datetime.fromisoformat(self.created_at)
        end = datetime.fromisoformat(self.completed_at)
        return (end - start).total_seconds()


class TrajectoryRecorder:
    """Records and manages trajectories."""

    def __init__(self):
        TRAJECTORY_ROOT.mkdir(parents=True, exist_ok=True)
        self.active: dict[str, Trajectory] = {}
        self._index_path = TRAJECTORY_ROOT / "index.json"
        self._load_index()

    def _load_index(self):
        """Load trajectory index mapping ticket_id -> trajectory_id."""
        if self._index_path.exists():
            self._index = json.loads(self._index_path.read_text())
        else:
            self._index = {"by_ticket": {}, "recent": []}

    def _save_index(self):
        """Persist the index."""
        self._index_path.write_text(json.dumps(self._index, indent=2))

    def _trajectory_path(self, trajectory_id: str) -> Path:
        """Get file path for a trajectory."""
        return TRAJECTORY_ROOT / f"{trajectory_id}.json"

    def _save_trajectory(self, trajectory: Trajectory):
        """Persist trajectory to disk."""
        path = self._trajectory_path(trajectory.trajectory_id)
        path.write_text(json.dumps(trajectory.to_dict(), indent=2))

    def _load_trajectory(self, trajectory_id: str) -> Optional[Trajectory]:
        """Load trajectory from disk."""
        path = self._trajectory_path(trajectory_id)
        if not path.exists():
            return None
        data = json.loads(path.read_text())
        return Trajectory.from_dict(data)

    def start(self, ticket_id: str) -> str:
        """Start recording a trajectory. Returns trajectory_id."""
        trajectory_id = f"TRAJ-{uuid.uuid4().hex[:8]}"
        trajectory = Trajectory(
            trajectory_id=trajectory_id,
            ticket_id=ticket_id,
        )
        self.active[trajectory_id] = trajectory
        self._index["by_ticket"][ticket_id] = trajectory_id
        self._save_trajectory(trajectory)
        self._save_index()
        return trajectory_id

    def add_chapter(
        self, trajectory_id: str, title: str, summary: Optional[str] = None
    ) -> TrajectoryChapter:
        """Add a new chapter to the trajectory."""
        trajectory = self._get_active(trajectory_id)
        if not trajectory:
            raise ValueError(f"Trajectory {trajectory_id} not found or not active")

        # Close previous chapter if open
        current = trajectory.current_chapter()
        if current:
            current.close()

        chapter = TrajectoryChapter(title=title, summary=summary)
        trajectory.chapters.append(chapter)
        self._save_trajectory(trajectory)
        return chapter

    def add_event(
        self,
        trajectory_id: str,
        action: str,
        description: str,
        outcome: str = None,
        confidence: float = 1.0,
    ) -> TrajectoryEvent:
        """Add event to current chapter."""
        trajectory = self._get_active(trajectory_id)
        if not trajectory:
            raise ValueError(f"Trajectory {trajectory_id} not found or not active")

        chapter = trajectory.current_chapter()
        if not chapter:
            # Auto-create a chapter if none exists
            chapter = self.add_chapter(trajectory_id, "Execution")

        event = chapter.add_event(action, description, outcome, confidence)
        self._save_trajectory(trajectory)
        return event

    def complete(
        self,
        trajectory_id: str,
        retrospective: str,
        key_learnings: list[str] = None,
        confidence: float = 1.0,
    ):
        """Complete the trajectory with retrospective."""
        trajectory = self._get_active(trajectory_id)
        if not trajectory:
            raise ValueError(f"Trajectory {trajectory_id} not found or not active")

        # Close current chapter
        current = trajectory.current_chapter()
        if current:
            current.close()

        trajectory.retrospective = retrospective
        trajectory.key_learnings = key_learnings or []
        trajectory.confidence = confidence
        trajectory.completed_at = datetime.now().isoformat()

        # Update index
        if trajectory_id not in self._index["recent"]:
            self._index["recent"].insert(0, trajectory_id)
            self._index["recent"] = self._index["recent"][:100]  # Keep last 100

        # Save and remove from active
        self._save_trajectory(trajectory)
        self._save_index()
        del self.active[trajectory_id]

        # Index learnings to Memory v2 if available
        self._index_to_memory(trajectory)

    def _index_to_memory(self, trajectory: Trajectory):
        """Index key learnings to Memory v2 if available."""
        try:
            from memory.v2 import MemorySystem, get_memory

            memory = get_memory()
            for learning in trajectory.key_learnings:
                memory.add(
                    content=learning,
                    source=f"trajectory:{trajectory.trajectory_id}",
                    tags=["learning", "trajectory", trajectory.ticket_id],
                )
        except ImportError:
            pass  # Memory v2 not available
        except Exception:
            pass  # Don't fail trajectory completion on memory errors

    def _get_active(self, trajectory_id: str) -> Optional[Trajectory]:
        """Get an active trajectory, loading from disk if needed."""
        if trajectory_id in self.active:
            return self.active[trajectory_id]

        # Try loading from disk
        trajectory = self._load_trajectory(trajectory_id)
        if trajectory and trajectory.completed_at is None:
            self.active[trajectory_id] = trajectory
            return trajectory
        return None

    def get(self, trajectory_id: str) -> Optional[Trajectory]:
        """Get trajectory by ID."""
        if trajectory_id in self.active:
            return self.active[trajectory_id]
        return self._load_trajectory(trajectory_id)

    def get_by_ticket(self, ticket_id: str) -> Optional[Trajectory]:
        """Get trajectory by ticket ID."""
        trajectory_id = self._index.get("by_ticket", {}).get(ticket_id)
        if not trajectory_id:
            return None
        return self.get(trajectory_id)

    def list_recent(self, limit: int = 10) -> list[Trajectory]:
        """List recent trajectories."""
        trajectories = []
        for traj_id in self._index.get("recent", [])[:limit]:
            traj = self.get(traj_id)
            if traj:
                trajectories.append(traj)
        return trajectories

    def list_active(self) -> list[Trajectory]:
        """List currently active (incomplete) trajectories."""
        return list(self.active.values())

    def stats(self) -> dict:
        """Get statistics about trajectories."""
        total = len(list(TRAJECTORY_ROOT.glob("TRAJ-*.json")))
        active = len(self.active)

        # Sample recent for avg stats
        recent = self.list_recent(20)
        completed = [t for t in recent if t.completed_at]

        avg_chapters = 0
        avg_events = 0
        avg_learnings = 0
        if completed:
            avg_chapters = sum(len(t.chapters) for t in completed) / len(completed)
            avg_events = sum(t.total_events() for t in completed) / len(completed)
            avg_learnings = sum(len(t.key_learnings) for t in completed) / len(completed)

        return {
            "total": total,
            "active": active,
            "completed": total - active,
            "avg_chapters": round(avg_chapters, 1),
            "avg_events": round(avg_events, 1),
            "avg_learnings": round(avg_learnings, 1),
        }


# Global instance
_recorder: Optional[TrajectoryRecorder] = None


def get_recorder() -> TrajectoryRecorder:
    """Get the global TrajectoryRecorder instance."""
    global _recorder
    if _recorder is None:
        _recorder = TrajectoryRecorder()
    return _recorder


def _format_trajectory(traj: Trajectory, verbose: bool = False) -> str:
    """Format a trajectory for display."""
    lines = []
    status = "ACTIVE" if traj.completed_at is None else "COMPLETE"
    lines.append(f"[{status}] {traj.trajectory_id} -> {traj.ticket_id}")
    lines.append(f"  Created: {traj.created_at[:19]}")

    if traj.completed_at:
        duration = traj.duration_seconds()
        if duration:
            if duration < 60:
                dur_str = f"{duration:.0f}s"
            elif duration < 3600:
                dur_str = f"{duration / 60:.1f}m"
            else:
                dur_str = f"{duration / 3600:.1f}h"
            lines.append(f"  Duration: {dur_str}")

    lines.append(f"  Chapters: {len(traj.chapters)}, Events: {traj.total_events()}")

    if verbose:
        lines.append("")
        for i, chapter in enumerate(traj.chapters, 1):
            status = "closed" if chapter.ended_at else "open"
            lines.append(f"  Chapter {i}: {chapter.title} [{status}]")
            if chapter.summary:
                lines.append(f"    Summary: {chapter.summary}")
            for event in chapter.events:
                outcome_str = f" -> {event.outcome}" if event.outcome else ""
                lines.append(f"    [{event.action}] {event.description}{outcome_str}")

        if traj.retrospective:
            lines.append("")
            lines.append(f"  Retrospective: {traj.retrospective}")

        if traj.key_learnings:
            lines.append("  Key Learnings:")
            for learning in traj.key_learnings:
                lines.append(f"    - {learning}")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Trajectory Narratives - Task execution storytelling"
    )
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # show command
    show_parser = subparsers.add_parser("show", help="Show trajectory details")
    show_parser.add_argument("id", help="Trajectory ID or Ticket ID")
    show_parser.add_argument("-v", "--verbose", action="store_true", help="Show all events")

    # list command
    list_parser = subparsers.add_parser("list", help="List recent trajectories")
    list_parser.add_argument("-n", "--limit", type=int, default=10, help="Number to show")
    list_parser.add_argument("--active", action="store_true", help="Show only active")

    # stats command
    subparsers.add_parser("stats", help="Show trajectory statistics")

    args = parser.parse_args()
    recorder = get_recorder()

    if args.command == "show":
        # Try as trajectory ID first, then ticket ID
        traj = recorder.get(args.id)
        if not traj:
            traj = recorder.get_by_ticket(args.id)

        if not traj:
            print(f"Trajectory not found: {args.id}")
            return 1

        print(_format_trajectory(traj, verbose=args.verbose))

    elif args.command == "list":
        if args.active:
            trajectories = recorder.list_active()
            print(f"Active trajectories ({len(trajectories)}):\n")
        else:
            trajectories = recorder.list_recent(args.limit)
            print(f"Recent trajectories (showing {len(trajectories)}):\n")

        for traj in trajectories:
            print(_format_trajectory(traj))
            print()

    elif args.command == "stats":
        stats = recorder.stats()
        print("Trajectory Statistics")
        print("=" * 30)
        print(f"Total trajectories: {stats['total']}")
        print(f"Active: {stats['active']}")
        print(f"Completed: {stats['completed']}")
        print()
        print("Averages (from recent):")
        print(f"  Chapters per trajectory: {stats['avg_chapters']}")
        print(f"  Events per trajectory: {stats['avg_events']}")
        print(f"  Learnings per trajectory: {stats['avg_learnings']}")

    else:
        parser.print_help()
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
