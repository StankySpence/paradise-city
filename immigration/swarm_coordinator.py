"""Swarm coordinator for multi-wave parallel execution."""

from __future__ import annotations

from collections import defaultdict
from typing import List, Optional


class SwarmCoordinator:
    """
    Partition swarm tasks into conflict-free waves based on file locks.

    Two tasks conflict when they share any file lock. The wave planner
    greedily assigns each task to the first wave where it has no conflicts.
    """

    def __init__(self) -> None:
        pass

    def plan_waves(
        self,
        tasks: List[dict],
        file_locks: Optional[dict] = None,
    ) -> List[List[dict]]:
        """
        Partition tasks into conflict-free waves.

        Args:
            tasks: List of task dicts, each with 'name' and 'file_locks' list.
            file_locks: Optional override mapping task names to file lock lists.
                        If provided, these override the task's own 'file_locks'.

        Returns:
            List of waves. Each wave is a list of task dicts that can run
            in parallel without file lock conflicts.
        """
        if not tasks:
            return []

        # Build effective file locks per task
        lock_map: dict[str, set[str]] = {}
        for task in tasks:
            name = task["name"]
            if file_locks and name in file_locks:
                lock_map[name] = set(file_locks[name])
            else:
                lock_map[name] = set(task.get("file_locks", []))

        # Build conflict graph: for each task, which other tasks conflict
        conflicts: dict[str, set[str]] = defaultdict(set)
        task_names = [t["name"] for t in tasks]
        for i, name_a in enumerate(task_names):
            for name_b in task_names[i + 1 :]:
                shared = lock_map[name_a] & lock_map[name_b]
                if shared:
                    conflicts[name_a].add(name_b)
                    conflicts[name_b].add(name_a)

        # Greedy wave assignment
        waves: List[List[dict]] = []
        assigned: set[str] = set()

        for task in tasks:
            name = task["name"]
            if name in assigned:
                continue

            placed = False
            for wave in waves:
                wave_names = {t["name"] for t in wave}
                if not conflicts[name] & wave_names:
                    wave.append(task)
                    placed = True
                    break

            if not placed:
                waves.append([task])

            assigned.add(name)

        return waves

    def validate_wave_results(self, wave: List[dict]) -> dict:
        """
        Validate results of a completed wave.

        Args:
            wave: List of task dicts, each expected to have a 'status' field.

        Returns:
            Dict with passed, failed, total, and all_passed counts.
        """
        total = len(wave)
        passed = sum(1 for t in wave if t.get("status") == "completed")
        failed = total - passed

        return {
            "passed": passed,
            "failed": failed,
            "total": total,
            "all_passed": failed == 0,
        }

    def get_wave_summary(self, waves: List[List[dict]]) -> dict:
        """
        Summarize wave structure.

        Args:
            waves: List of waves from plan_waves().

        Returns:
            Dict with total_waves, total_tasks, and tasks_per_wave.
        """
        return {
            "total_waves": len(waves),
            "total_tasks": sum(len(w) for w in waves),
            "tasks_per_wave": [len(w) for w in waves],
        }

    def detect_conflicts(self, tasks: List[dict]) -> List[dict]:
        """
        Detect all file lock conflicts between tasks.

        Args:
            tasks: List of task dicts, each with 'name' and 'file_locks' list.

        Returns:
            List of conflict dicts with task_a, task_b, and shared_files.
        """
        conflicts: List[dict] = []
        for i, task_a in enumerate(tasks):
            locks_a = set(task_a.get("file_locks", []))
            for task_b in tasks[i + 1 :]:
                locks_b = set(task_b.get("file_locks", []))
                shared = locks_a & locks_b
                if shared:
                    conflicts.append(
                        {
                            "task_a": task_a["name"],
                            "task_b": task_b["name"],
                            "shared_files": sorted(shared),
                        }
                    )

        return conflicts
