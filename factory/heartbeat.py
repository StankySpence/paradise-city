#!/usr/bin/env python3
"""
Worker Heartbeat System

Workers send heartbeats to indicate they're alive and making progress.
The health inspector detects stale workers and can terminate them.

Usage:
    # Worker sends heartbeat:
    python heartbeat.py beat worker-123 --ticket abc123

    # Watchdog checks for stale workers:
    python heartbeat.py check

    # Clean up old heartbeats:
    python heartbeat.py cleanup
"""

import json
import os
import signal
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

FACTORY_ROOT = Path.home() / ".autonomous" / "factory"
HEALTH_DIR = FACTORY_ROOT / "health"


class HeartbeatManager:
    """Manages worker heartbeats."""

    def __init__(self, health_dir: Path = HEALTH_DIR):
        self.health_dir = health_dir
        self.health_dir.mkdir(parents=True, exist_ok=True)

    def beat(
        self,
        worker_id: str,
        ticket_id: Optional[str] = None,
        station: Optional[str] = None,
        turn: int = 0,
        status: str = "active"
    ) -> Path:
        """Send a heartbeat from a worker."""
        now = datetime.now()
        data = {
            "worker_id": worker_id,
            "ticket_id": ticket_id,
            "station": station,
            "turn": turn,
            "status": status,
            "pid": os.getpid(),
            "last_beat": now.isoformat(),
            "started_at": None,  # Will be set on first beat
        }

        path = self.health_dir / f"{worker_id}.json"

        # Preserve started_at from existing file
        if path.exists():
            try:
                existing = json.loads(path.read_text())
                data["started_at"] = existing.get("started_at")
            except:
                pass

        if data["started_at"] is None:
            data["started_at"] = now.isoformat()

        path.write_text(json.dumps(data, indent=2))
        return path

    def stop(self, worker_id: str) -> bool:
        """Mark a worker as stopped."""
        path = self.health_dir / f"{worker_id}.json"
        if path.exists():
            try:
                data = json.loads(path.read_text())
                data["status"] = "stopped"
                data["stopped_at"] = datetime.now().isoformat()
                path.write_text(json.dumps(data, indent=2))
                return True
            except:
                pass
        return False

    def check_stale(self, stale_seconds: int = 120) -> list[dict]:
        """Find workers with stale heartbeats."""
        stale = []
        now = datetime.now()
        cutoff = timedelta(seconds=stale_seconds)

        for f in self.health_dir.glob("*.json"):
            try:
                data = json.loads(f.read_text())
                if data.get("status") == "stopped":
                    continue

                last_beat = datetime.fromisoformat(data["last_beat"])
                if now - last_beat > cutoff:
                    data["stale_seconds"] = (now - last_beat).total_seconds()
                    stale.append(data)
            except:
                continue

        return stale

    def get_active(self, stale_seconds: int = 120) -> list[dict]:
        """Get list of active workers."""
        active = []
        now = datetime.now()
        cutoff = timedelta(seconds=stale_seconds)

        for f in self.health_dir.glob("*.json"):
            try:
                data = json.loads(f.read_text())
                if data.get("status") == "stopped":
                    continue

                last_beat = datetime.fromisoformat(data["last_beat"])
                if now - last_beat <= cutoff:
                    data["age_seconds"] = (now - last_beat).total_seconds()
                    active.append(data)
            except:
                continue

        return active

    def terminate_worker(self, worker_id: str, reason: str = "stale") -> bool:
        """Terminate a stale worker by PID."""
        path = self.health_dir / f"{worker_id}.json"
        if not path.exists():
            return False

        try:
            data = json.loads(path.read_text())
            pid = data.get("pid")

            if pid:
                try:
                    os.kill(pid, signal.SIGTERM)
                    print(f"Sent SIGTERM to PID {pid}")
                except ProcessLookupError:
                    print(f"PID {pid} already dead")
                except PermissionError:
                    print(f"No permission to kill PID {pid}")

            # Mark as terminated
            data["status"] = "terminated"
            data["terminated_at"] = datetime.now().isoformat()
            data["termination_reason"] = reason
            path.write_text(json.dumps(data, indent=2))
            return True

        except Exception as e:
            print(f"Error terminating {worker_id}: {e}")
            return False

    def cleanup(self, older_than_hours: int = 24) -> int:
        """Remove old heartbeat files."""
        removed = 0
        now = datetime.now()
        cutoff = timedelta(hours=older_than_hours)

        for f in self.health_dir.glob("*.json"):
            try:
                data = json.loads(f.read_text())

                # Only cleanup stopped/terminated workers
                if data.get("status") not in ("stopped", "terminated"):
                    continue

                last_beat = datetime.fromisoformat(data["last_beat"])
                if now - last_beat > cutoff:
                    f.unlink()
                    removed += 1
            except:
                continue

        return removed

    def get_stats(self) -> dict:
        """Get heartbeat statistics."""
        stats = {
            "total": 0,
            "active": 0,
            "stopped": 0,
            "terminated": 0,
            "stale": 0,
            "by_station": {},
        }

        now = datetime.now()
        stale_cutoff = timedelta(seconds=120)

        for f in self.health_dir.glob("*.json"):
            try:
                data = json.loads(f.read_text())
                stats["total"] += 1

                status = data.get("status", "active")
                if status == "stopped":
                    stats["stopped"] += 1
                elif status == "terminated":
                    stats["terminated"] += 1
                else:
                    last_beat = datetime.fromisoformat(data["last_beat"])
                    if now - last_beat > stale_cutoff:
                        stats["stale"] += 1
                    else:
                        stats["active"] += 1

                        station = data.get("station", "unknown")
                        stats["by_station"][station] = stats["by_station"].get(station, 0) + 1

            except:
                continue

        return stats


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Worker Heartbeat Manager")
    subparsers = parser.add_subparsers(dest="command")

    # Beat command
    beat_parser = subparsers.add_parser("beat", help="Send a heartbeat")
    beat_parser.add_argument("worker_id", help="Worker identifier")
    beat_parser.add_argument("--ticket", help="Current ticket ID")
    beat_parser.add_argument("--station", help="Station name")
    beat_parser.add_argument("--turn", type=int, default=0, help="Current turn")

    # Stop command
    stop_parser = subparsers.add_parser("stop", help="Mark worker as stopped")
    stop_parser.add_argument("worker_id", help="Worker identifier")

    # Check command
    check_parser = subparsers.add_parser("check", help="Check for stale workers")
    check_parser.add_argument("--stale", type=int, default=120, help="Stale threshold (seconds)")
    check_parser.add_argument("--terminate", action="store_true", help="Terminate stale workers")

    # Active command
    subparsers.add_parser("active", help="List active workers")

    # Cleanup command
    cleanup_parser = subparsers.add_parser("cleanup", help="Cleanup old heartbeat files")
    cleanup_parser.add_argument("--hours", type=int, default=24, help="Older than X hours")

    # Stats command
    subparsers.add_parser("stats", help="Show heartbeat statistics")

    args = parser.parse_args()
    manager = HeartbeatManager()

    if args.command == "beat":
        path = manager.beat(
            args.worker_id,
            ticket_id=args.ticket,
            station=args.station,
            turn=args.turn
        )
        print(f"Heartbeat sent: {path}")

    elif args.command == "stop":
        if manager.stop(args.worker_id):
            print(f"Worker {args.worker_id} marked as stopped")
        else:
            print(f"Worker {args.worker_id} not found")

    elif args.command == "check":
        stale = manager.check_stale(args.stale)
        if stale:
            print(f"Found {len(stale)} stale worker(s):")
            for w in stale:
                print(f"  {w['worker_id']}: stale for {w['stale_seconds']:.0f}s")
                if args.terminate:
                    manager.terminate_worker(w['worker_id'], "stale")
        else:
            print("No stale workers")

    elif args.command == "active":
        active = manager.get_active()
        if active:
            print(f"Active workers ({len(active)}):")
            for w in active:
                age = w.get('age_seconds', 0)
                print(f"  {w['worker_id']}: {w.get('station', '?')} (last beat {age:.0f}s ago)")
        else:
            print("No active workers")

    elif args.command == "cleanup":
        removed = manager.cleanup(args.hours)
        print(f"Removed {removed} old heartbeat files")

    elif args.command == "stats":
        stats = manager.get_stats()
        print(json.dumps(stats, indent=2))

    else:
        parser.print_help()
