#!/usr/bin/env python3
"""
Self-Improvement Orchestrator - Wires together the improvement pipeline.

Coordinates:
1. Discovery scans for code improvements
2. PatternRecognizer finds cross-session patterns
3. Forge generates skills from patterns
4. Skills queue for human approval
5. Feedback adjusts routing based on outcomes
6. Memory reinforces successful patterns

USAGE:
    python -m rnd.improve status             # Show improvement pipeline status
    python -m rnd.improve cycle              # Run one improvement cycle
    python -m rnd.improve cycle --dry-run    # Preview what would happen
    python -m rnd.improve daemon             # Run continuous improvement
    python -m rnd.improve daemon --test-mode # 60s test run
"""

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


class CyclePhase(Enum):
    """Phases of an improvement cycle."""

    DISCOVERY = "discovery"
    PATTERN_RECOGNITION = "pattern_recognition"
    SKILL_GENERATION = "skill_generation"
    FEEDBACK_ANALYSIS = "feedback_analysis"
    MEMORY_REINFORCEMENT = "memory_reinforcement"
    COMPLETE = "complete"


@dataclass
class ImprovementReport:
    """Report from a single improvement cycle."""

    cycle_id: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    phase: CyclePhase = CyclePhase.DISCOVERY
    dry_run: bool = False

    # Discovery results
    improvements_found: int = 0
    beads_created: int = 0

    # Pattern results
    patterns_detected: int = 0
    failure_clusters: int = 0
    success_patterns: int = 0
    skill_gaps: int = 0

    # Forge results
    skills_proposed: int = 0
    skills_pending: int = 0

    # Feedback results
    routing_adjustments: int = 0
    success_rate: float = 0.0

    # Memory results
    memories_reinforced: int = 0

    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "cycle_id": self.cycle_id,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "phase": self.phase.value,
            "dry_run": self.dry_run,
            "improvements_found": self.improvements_found,
            "beads_created": self.beads_created,
            "patterns_detected": self.patterns_detected,
            "failure_clusters": self.failure_clusters,
            "success_patterns": self.success_patterns,
            "skill_gaps": self.skill_gaps,
            "skills_proposed": self.skills_proposed,
            "skills_pending": self.skills_pending,
            "routing_adjustments": self.routing_adjustments,
            "success_rate": self.success_rate,
            "memories_reinforced": self.memories_reinforced,
            "errors": self.errors,
        }


class SelfImprover:
    """
    Orchestrates the self-improvement pipeline.

    Connects:
    - DiscoveryEngine (code improvements)
    - PatternRecognizer (cross-session patterns)
    - Forge (skill generation)
    - Feedback (routing optimization)
    - Memory (knowledge reinforcement)
    """

    # Cycle interval in seconds
    CYCLE_INTERVAL = 3600  # 1 hour

    def __init__(self):
        """Initialize SelfImprover with lazy-loaded components."""
        self._discovery = None
        self._patterns = None
        self._forge = None
        self._feedback = None
        self._memory = None
        self._cycle_count = 0

    @property
    def discovery(self):
        """Lazy load DiscoveryEngine."""
        if self._discovery is None:
            try:
                from rnd.discovery import DiscoveryEngine

                self._discovery = DiscoveryEngine()
            except ImportError:
                self._discovery = None
        return self._discovery

    @property
    def patterns(self):
        """Lazy load PatternRecognizer."""
        if self._patterns is None:
            try:
                from rnd.patterns import get_recognizer

                self._patterns = get_recognizer()
            except ImportError:
                self._patterns = None
        return self._patterns

    @property
    def forge(self):
        """Lazy load Forge."""
        if self._forge is None:
            try:
                from rnd.forge import get_forge

                self._forge = get_forge()
            except ImportError:
                self._forge = None
        return self._forge

    @property
    def feedback(self):
        """Lazy load Feedback."""
        if self._feedback is None:
            try:
                from controltower.feedback import get_feedback

                self._feedback = get_feedback()
            except ImportError:
                self._feedback = None
        return self._feedback

    @property
    def memory(self):
        """Lazy load Memory."""
        if self._memory is None:
            try:
                from memory import Memory

                self._memory = Memory()
            except ImportError:
                self._memory = None
        return self._memory

    def run_cycle(self, dry_run: bool = False) -> ImprovementReport:
        """
        Run one improvement cycle.

        Phases:
        1. Discovery - Scan for code improvements
        2. Pattern Recognition - Find cross-session patterns
        3. Skill Generation - Create skills from patterns
        4. Feedback Analysis - Check routing effectiveness
        5. Memory Reinforcement - Reinforce successful patterns

        Args:
            dry_run: If True, preview without making changes

        Returns:
            ImprovementReport with results
        """
        self._cycle_count += 1
        report = ImprovementReport(
            cycle_id=f"cycle-{self._cycle_count:04d}",
            started_at=datetime.now(timezone.utc),
            dry_run=dry_run,
        )

        # Phase 1: Discovery
        report.phase = CyclePhase.DISCOVERY
        try:
            if self.discovery:
                from pathlib import Path

                # Scan current project directory
                project_paths = [Path.cwd()]
                improvements = self.discovery.discover(project_paths=project_paths)
                report.improvements_found = len(improvements)

                if not dry_run:
                    # Create beads for high-priority improvements
                    for imp in improvements:
                        if imp.priority in ("P0", "P1"):
                            try:
                                self.discovery.create_bead_from_improvement(imp)
                                report.beads_created += 1
                            except Exception:
                                pass
        except Exception as e:
            report.errors.append(f"Discovery error: {e}")

        # Phase 2: Pattern Recognition
        report.phase = CyclePhase.PATTERN_RECOGNITION
        try:
            if self.patterns:
                all_patterns = self.patterns.detect_all(limit=50)
                report.patterns_detected = len(all_patterns)

                from rnd.patterns import PatternType

                for p in all_patterns:
                    if p.pattern_type == PatternType.FAILURE_CLUSTER:
                        report.failure_clusters += 1
                    elif p.pattern_type == PatternType.SUCCESS_PATTERN:
                        report.success_patterns += 1
                    elif p.pattern_type == PatternType.SKILL_GAP:
                        report.skill_gaps += 1
        except Exception as e:
            report.errors.append(f"Pattern recognition error: {e}")

        # Phase 3: Skill Generation
        report.phase = CyclePhase.SKILL_GENERATION
        try:
            if self.forge:
                if not dry_run:
                    proposed = self.forge.propose_skills(limit=3)
                    report.skills_proposed = len(proposed)

                pending = self.forge.get_pending()
                report.skills_pending = len(pending)
        except Exception as e:
            report.errors.append(f"Skill generation error: {e}")

        # Phase 4: Feedback Analysis
        report.phase = CyclePhase.FEEDBACK_ANALYSIS
        try:
            if self.feedback:
                stats = self.feedback.get_stats()
                report.success_rate = stats.get("success_rate", 0)

                adjustments = self.feedback.get_recommended_adjustments()
                report.routing_adjustments = len(adjustments)
        except Exception as e:
            report.errors.append(f"Feedback analysis error: {e}")

        # Phase 5: Memory Reinforcement
        report.phase = CyclePhase.MEMORY_REINFORCEMENT
        try:
            if self.memory and not dry_run:
                # Update memory decay
                updated = self.memory.update_decay()
                report.memories_reinforced = updated

                # Check and complete any triggered intentions
                triggered = self.memory.check_intentions()
                for intent in triggered:
                    # Log triggered intentions for visibility
                    pass
        except Exception as e:
            report.errors.append(f"Memory reinforcement error: {e}")

        # Complete
        report.phase = CyclePhase.COMPLETE
        report.completed_at = datetime.now(timezone.utc)

        return report

    def run_daemon(self, interval: Optional[int] = None, test_mode: bool = False) -> None:
        """
        Run continuous improvement daemon.

        Args:
            interval: Seconds between cycles (default: CYCLE_INTERVAL)
            test_mode: If True, run for 60 seconds then exit
        """
        interval = interval or self.CYCLE_INTERVAL
        start_time = time.time()
        test_duration = 60  # seconds

        print(f"Starting self-improvement daemon (interval: {interval}s)")
        if test_mode:
            print(f"Test mode: will run for {test_duration}s")

        try:
            while True:
                # Run a cycle
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Running improvement cycle...")
                report = self.run_cycle(dry_run=False)

                # Print summary
                print(f"  Improvements found: {report.improvements_found}")
                print(f"  Patterns detected: {report.patterns_detected}")
                print(f"  Skills proposed: {report.skills_proposed}")
                print(f"  Success rate: {report.success_rate:.0%}")

                if report.errors:
                    print(f"  Errors: {len(report.errors)}")
                    for err in report.errors[:3]:
                        print(f"    - {err}")

                # Check test mode exit
                if test_mode and (time.time() - start_time) >= test_duration:
                    print(f"\nTest mode complete after {test_duration}s")
                    break

                # Wait for next cycle
                print(f"Next cycle in {interval}s...")
                time.sleep(interval)

        except KeyboardInterrupt:
            print("\nDaemon stopped by user")

    def get_status(self) -> dict:
        """
        Get current improvement pipeline status.

        Returns comprehensive status of all components.
        """
        status = {
            "components": {},
            "health": "healthy",
            "issues": [],
        }

        # Check Discovery
        if self.discovery:
            status["components"]["discovery"] = "available"
        else:
            status["components"]["discovery"] = "unavailable"
            status["issues"].append("DiscoveryEngine not available")

        # Check Patterns
        if self.patterns:
            try:
                stats = self.patterns.get_stats()
                status["components"]["patterns"] = {
                    "status": "available",
                    "total_patterns": stats["total_patterns"],
                }
            except Exception:
                status["components"]["patterns"] = "error"
        else:
            status["components"]["patterns"] = "unavailable"
            status["issues"].append("PatternRecognizer not available")

        # Check Forge
        if self.forge:
            try:
                stats = self.forge.get_stats()
                status["components"]["forge"] = {
                    "status": "available",
                    "pending_skills": stats["pending_count"],
                    "registered_skills": stats["registered_count"],
                }
            except Exception:
                status["components"]["forge"] = "error"
        else:
            status["components"]["forge"] = "unavailable"
            status["issues"].append("Forge not available")

        # Check Feedback
        if self.feedback:
            try:
                stats = self.feedback.get_stats()
                status["components"]["feedback"] = {
                    "status": "available",
                    "total_tasks": stats["total_tasks"],
                    "success_rate": stats["success_rate"],
                }
            except Exception:
                status["components"]["feedback"] = "error"
        else:
            status["components"]["feedback"] = "unavailable"
            status["issues"].append("Feedback not available")

        # Check Memory
        if self.memory:
            try:
                stats = self.memory.stats()
                status["components"]["memory"] = {
                    "status": "available",
                    "total_memories": stats["total_memories"],
                    "due_for_review": stats["due_for_review"],
                }
            except Exception:
                status["components"]["memory"] = "error"
        else:
            status["components"]["memory"] = "unavailable"
            status["issues"].append("Memory not available")

        # Determine overall health
        if len(status["issues"]) >= 3:
            status["health"] = "degraded"
        elif status["issues"]:
            status["health"] = "partial"

        status["cycles_run"] = self._cycle_count

        return status


# Singleton instance
_improver: Optional[SelfImprover] = None


def get_improver() -> SelfImprover:
    """Get or create singleton SelfImprover instance."""
    global _improver
    if _improver is None:
        _improver = SelfImprover()
    return _improver


def reset_improver() -> None:
    """Reset singleton instance."""
    global _improver
    _improver = None


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Self-Improvement Orchestrator")
    subparsers = parser.add_subparsers(dest="command")

    # status command
    status_parser = subparsers.add_parser("status", help="Show pipeline status")
    status_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # cycle command
    cycle_parser = subparsers.add_parser("cycle", help="Run one improvement cycle")
    cycle_parser.add_argument("--dry-run", action="store_true", help="Preview without changes")
    cycle_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # daemon command
    daemon_parser = subparsers.add_parser("daemon", help="Run continuous improvement")
    daemon_parser.add_argument("--interval", type=int, help="Seconds between cycles")
    daemon_parser.add_argument("--test-mode", action="store_true", help="60s test run")

    args = parser.parse_args()

    improver = get_improver()

    if args.command == "status":
        status = improver.get_status()
        if args.json:
            print(json.dumps(status, indent=2))
        else:
            print("\nSelf-Improvement Pipeline Status")
            print("=" * 40)
            print(f"Health: {status['health']}")
            print(f"Cycles run: {status['cycles_run']}")
            print("\nComponents:")
            for name, info in status["components"].items():
                if isinstance(info, dict):
                    print(f"  {name}: {info.get('status', 'unknown')}")
                    for k, v in info.items():
                        if k != "status":
                            print(f"    {k}: {v}")
                else:
                    print(f"  {name}: {info}")

            if status["issues"]:
                print("\nIssues:")
                for issue in status["issues"]:
                    print(f"  - {issue}")

    elif args.command == "cycle":
        print("Running improvement cycle...")
        report = improver.run_cycle(dry_run=args.dry_run)

        if args.json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            print("\nImprovement Cycle Report")
            print("=" * 40)
            print(f"Cycle ID: {report.cycle_id}")
            print(f"Dry run: {report.dry_run}")
            print(f"Duration: {(report.completed_at - report.started_at).total_seconds():.1f}s")
            print()
            print("Discovery:")
            print(f"  Improvements found: {report.improvements_found}")
            print(f"  Beads created: {report.beads_created}")
            print()
            print("Patterns:")
            print(f"  Total detected: {report.patterns_detected}")
            print(f"  Failure clusters: {report.failure_clusters}")
            print(f"  Success patterns: {report.success_patterns}")
            print(f"  Skill gaps: {report.skill_gaps}")
            print()
            print("Skills:")
            print(f"  Proposed: {report.skills_proposed}")
            print(f"  Pending approval: {report.skills_pending}")
            print()
            print("Feedback:")
            print(f"  Success rate: {report.success_rate:.0%}")
            print(f"  Routing adjustments: {report.routing_adjustments}")
            print()
            print("Memory:")
            print(f"  Reinforced: {report.memories_reinforced}")

            if report.errors:
                print()
                print("Errors:")
                for err in report.errors:
                    print(f"  - {err}")

    elif args.command == "daemon":
        improver.run_daemon(
            interval=args.interval,
            test_mode=args.test_mode,
        )

    else:
        parser.print_help()
