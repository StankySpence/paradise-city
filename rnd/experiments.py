#!/usr/bin/env python3
"""
Paradise City Lab - Experiments, Prototypes & Improvement Discovery

The Lab handles experiments and prototypes: sketch -> experiment -> iterate -> artifact.
Ideas are tested here before going to Factory for full implementation.

NEW: The Lab also scans projects to find improvement opportunities automatically.

USAGE:
    # As library
    from rnd.experiments import Lab, Experiment, ExperimentStatus

    lab = Lab()
    exp_id = lab.sketch("auth-approach", "OAuth is simpler", "Try OAuth flow")
    lab.experiment(exp_id)
    lab.iterate(exp_id, "First attempt worked but slow")
    artifact_id = lab.artifact(exp_id, "OAuth implementation pattern")

    # Improvement discovery
    opportunities = lab.discover()  # Find improvements across all projects
    opportunities = lab.discover(project="poolz")  # Specific project
    lab.suggest(project="vitruvian")  # Get AI-generated suggestions

    # CLI
    python lab.py sketch --name "auth-approach" --hypothesis "OAuth is simpler" --approach "Try OAuth flow"
    python lab.py experiment --exp EXP-001
    python lab.py iterate --exp EXP-001 --notes "First attempt worked but slow"
    python lab.py artifact --exp EXP-001 --output "OAuth implementation pattern"
    python lab.py fail --exp EXP-002 --reason "Approach too complex"
    python lab.py active
    python lab.py artifacts
    python lab.py get --exp EXP-001
    python lab.py discover                    # Find all improvement opportunities
    python lab.py discover --project poolz    # Scan specific project
    python lab.py suggest --project vitruvian # Get AI suggestions
"""

from __future__ import annotations

import argparse
import json
import re
import secrets
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Callable, Optional

# =============================================================================
# GOVERNOR INTEGRATION - Lazy Imports for Cost Tracking
# =============================================================================

_governor = None
_work_registry = None


def get_governor():
    """Get Governor instance for cost tracking. Returns None if unavailable."""
    global _governor
    if _governor is None:
        try:
            from controltower.governor import get_governor as _get_gov

            _governor = _get_gov()
        except ImportError:
            _governor = None
    return _governor


def get_work_registry():
    """Get WorkRegistry instance for work tracking. Returns None if unavailable."""
    global _work_registry
    if _work_registry is None:
        try:
            from controltower.registry import get_registry

            _work_registry = get_registry()
        except ImportError:
            _work_registry = None
    return _work_registry


class ExperimentStatus(Enum):
    """Status of an experiment through its lifecycle."""

    SKETCH = "sketch"
    EXPERIMENTING = "experimenting"
    ITERATING = "iterating"
    ARTIFACT = "artifact"
    COMPLETE = "complete"
    FAILED = "failed"


@dataclass
class Experiment:
    """An experiment with its hypothesis, iterations, and results."""

    id: str
    name: str
    hypothesis: str  # What we're testing
    sketch: str  # Initial design/approach
    status: ExperimentStatus
    iterations: list[dict]  # [{attempt, result, notes, timestamp}]
    artifact: Optional[str]  # Final output
    created_at: datetime
    completed_at: Optional[datetime] = None
    failure_reason: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "id": self.id,
            "name": self.name,
            "hypothesis": self.hypothesis,
            "sketch": self.sketch,
            "status": self.status.value,
            "iterations": self.iterations,
            "artifact": self.artifact,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "failure_reason": self.failure_reason,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Experiment":
        """Create from dictionary."""
        return cls(
            id=data["id"],
            name=data["name"],
            hypothesis=data["hypothesis"],
            sketch=data["sketch"],
            status=ExperimentStatus(data["status"]),
            iterations=data.get("iterations", []),
            artifact=data.get("artifact"),
            created_at=datetime.fromisoformat(data["created_at"]),
            completed_at=(
                datetime.fromisoformat(data["completed_at"]) if data.get("completed_at") else None
            ),
            failure_reason=data.get("failure_reason"),
        )


class ImprovementType(Enum):
    """Types of improvements the Lab can discover."""

    MISSING_DOCS = "missing_docs"  # No CLAUDE.md or README
    MISSING_TESTS = "missing_tests"  # No test files
    MISSING_TRACKING = "missing_tracking"  # No .beads
    CODE_SMELL = "code_smell"  # TODO, FIXME, HACK comments
    DEAD_CODE = "dead_code"  # Unused imports, functions
    SECURITY = "security"  # Hardcoded secrets, unsafe patterns
    PERFORMANCE = "performance"  # N+1 queries, missing indexes
    DX = "developer_experience"  # Missing scripts, poor ergonomics
    INCOMPLETE = "incomplete"  # Stub implementations
    OUTDATED = "outdated"  # Old dependencies


@dataclass
class Improvement:
    """A discovered improvement opportunity."""

    id: str
    project: str
    improvement_type: ImprovementType
    severity: str  # P0-P3
    title: str
    description: str
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    suggested_fix: Optional[str] = None
    discovered_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project": self.project,
            "type": self.improvement_type.value,
            "severity": self.severity,
            "title": self.title,
            "description": self.description,
            "file_path": self.file_path,
            "line_number": self.line_number,
            "suggested_fix": self.suggested_fix,
            "discovered_at": self.discovered_at.isoformat(),
        }


class Lab:
    """
    The Lab manages experiments from sketch through artifact.

    Workflow: SKETCH -> EXPERIMENT -> ITERATE -> ARTIFACT
    Failed experiments are preserved for learning.
    """

    DEFAULT_LAB_DIR = Path.home() / ".autonomous" / "paradise-city" / "lab"

    def __init__(self, lab_dir: Optional[Path] = None):
        """
        Initialize the Lab.

        Args:
            lab_dir: Base directory for lab data. Defaults to
                    ~/.autonomous/paradise-city/lab/
        """
        self.lab_dir = Path(lab_dir) if lab_dir else self.DEFAULT_LAB_DIR
        self._ensure_directories()

    def _ensure_directories(self) -> None:
        """Create required directories if they don't exist."""
        dirs = [
            self.lab_dir / "sketches",
            self.lab_dir / "experiments",
            self.lab_dir / "iterations",
            self.lab_dir / "artifacts",
            self.lab_dir / "failed",
        ]

        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)

    def _generate_experiment_id(self) -> str:
        """Generate a unique experiment ID."""
        suffix = secrets.token_hex(4).upper()
        return f"EXP-{suffix}"

    def _get_experiment_path(self, experiment_id: str) -> Optional[Path]:
        """Find the path to an experiment file across all directories."""
        for subdir in ["sketches", "experiments", "iterations", "artifacts", "failed"]:
            path = self.lab_dir / subdir / f"{experiment_id}.json"
            if path.exists():
                return path
        return None

    def _status_to_dir(self, status: ExperimentStatus) -> str:
        """Map status to directory name."""
        mapping = {
            ExperimentStatus.SKETCH: "sketches",
            ExperimentStatus.EXPERIMENTING: "experiments",
            ExperimentStatus.ITERATING: "iterations",
            ExperimentStatus.ARTIFACT: "artifacts",
            ExperimentStatus.COMPLETE: "artifacts",
            ExperimentStatus.FAILED: "failed",
        }
        return mapping[status]

    def _save_experiment(self, exp: Experiment) -> None:
        """Save experiment to the appropriate directory based on status."""
        target_dir = self.lab_dir / self._status_to_dir(exp.status)
        target_path = target_dir / f"{exp.id}.json"

        # Remove from old location if it exists elsewhere
        old_path = self._get_experiment_path(exp.id)
        if old_path and old_path != target_path:
            old_path.unlink()

        # Atomic write
        tmp_path = target_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(exp.to_dict(), indent=2))
        tmp_path.rename(target_path)

    def _load_experiment(self, experiment_id: str) -> Optional[Experiment]:
        """Load an experiment from disk."""
        path = self._get_experiment_path(experiment_id)
        if path is None:
            return None
        data = json.loads(path.read_text())
        return Experiment.from_dict(data)

    def sketch(self, name: str, hypothesis: str, approach: str) -> str:
        """
        Create experiment sketch.

        Args:
            name: Short name for the experiment
            hypothesis: What we're testing
            approach: Initial design/approach

        Returns:
            experiment_id: Unique ID for tracking
        """
        experiment_id = self._generate_experiment_id()

        exp = Experiment(
            id=experiment_id,
            name=name,
            hypothesis=hypothesis,
            sketch=approach,
            status=ExperimentStatus.SKETCH,
            iterations=[],
            artifact=None,
            created_at=datetime.now(timezone.utc),
        )

        self._save_experiment(exp)
        return experiment_id

    def experiment(self, experiment_id: str) -> dict:
        """
        Run the experiment, record results.

        Moves experiment from SKETCH to EXPERIMENTING status.

        Args:
            experiment_id: ID of the experiment to run

        Returns:
            Dict with experiment info and status

        Raises:
            ValueError: If experiment not found or in invalid state
        """
        exp = self._load_experiment(experiment_id)
        if exp is None:
            raise ValueError(f"Experiment not found: {experiment_id}")

        if exp.status not in [ExperimentStatus.SKETCH, ExperimentStatus.EXPERIMENTING]:
            raise ValueError(
                f"Experiment {experiment_id} cannot be run (status: {exp.status.value})"
            )

        exp.status = ExperimentStatus.EXPERIMENTING

        # Add initial iteration if this is first run
        if not exp.iterations:
            exp.iterations.append(
                {
                    "attempt": 1,
                    "result": "started",
                    "notes": f"Running experiment: {exp.hypothesis}",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

        self._save_experiment(exp)

        return {
            "id": exp.id,
            "name": exp.name,
            "status": exp.status.value,
            "hypothesis": exp.hypothesis,
            "approach": exp.sketch,
            "iterations": len(exp.iterations),
        }

    def iterate(self, experiment_id: str, notes: str) -> dict:
        """
        Add an iteration with new attempt.

        Args:
            experiment_id: ID of the experiment
            notes: Notes about this iteration

        Returns:
            Dict with iteration info

        Raises:
            ValueError: If experiment not found or in invalid state
        """
        exp = self._load_experiment(experiment_id)
        if exp is None:
            raise ValueError(f"Experiment not found: {experiment_id}")

        if exp.status not in [
            ExperimentStatus.EXPERIMENTING,
            ExperimentStatus.ITERATING,
        ]:
            raise ValueError(
                f"Experiment {experiment_id} not in iteratable state (status: {exp.status.value})"
            )

        exp.status = ExperimentStatus.ITERATING

        attempt_num = len(exp.iterations) + 1
        iteration = {
            "attempt": attempt_num,
            "result": "pending",
            "notes": notes,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        exp.iterations.append(iteration)

        self._save_experiment(exp)

        return {
            "id": exp.id,
            "name": exp.name,
            "status": exp.status.value,
            "iteration": attempt_num,
            "notes": notes,
            "total_iterations": len(exp.iterations),
        }

    def artifact(self, experiment_id: str, output: str) -> str:
        """
        Package successful experiment as artifact.

        Args:
            experiment_id: ID of the experiment
            output: Final output/artifact content

        Returns:
            artifact_id: Same as experiment_id (artifacts tied to experiments)

        Raises:
            ValueError: If experiment not found or in invalid state
        """
        exp = self._load_experiment(experiment_id)
        if exp is None:
            raise ValueError(f"Experiment not found: {experiment_id}")

        if exp.status not in [
            ExperimentStatus.EXPERIMENTING,
            ExperimentStatus.ITERATING,
        ]:
            raise ValueError(
                f"Experiment {experiment_id} cannot produce artifact (status: {exp.status.value})"
            )

        exp.status = ExperimentStatus.ARTIFACT
        exp.artifact = output
        exp.completed_at = datetime.now(timezone.utc)

        # Mark final iteration as successful
        if exp.iterations:
            exp.iterations[-1]["result"] = "success"

        self._save_experiment(exp)

        # Optionally create handoff to Factory
        self._on_artifact_ready(exp)

        return experiment_id

    def _on_artifact_ready(self, exp: Experiment) -> Optional[str]:
        """
        Handle artifact creation by creating a Postal handoff to Factory.

        Args:
            exp: The experiment with artifact

        Returns:
            Handoff ID if created, None if postal not available
        """
        try:
            # Import postal service - add project root to path
            project_root = Path(__file__).parent.parent
            if str(project_root) not in sys.path:
                sys.path.insert(0, str(project_root))
            from postal import PostalService

            postal = PostalService()

            payload = {
                "experiment_id": exp.id,
                "name": exp.name,
                "hypothesis": exp.hypothesis,
                "approach": exp.sketch,
                "artifact": exp.artifact,
                "iterations": len(exp.iterations),
                "created_at": exp.created_at.isoformat(),
                "completed_at": exp.completed_at.isoformat() if exp.completed_at else None,
            }

            context = {
                "source": "lab",
                "reason": "artifact_ready",
                "status": exp.status.value,
            }

            handoff_id = postal.send(
                source="lab",
                destination="factory",
                work_item_id=exp.id,
                payload=payload,
                context=context,
                priority="normal",
            )

            return handoff_id

        except ImportError:
            # Postal not available - silent fail
            return None
        except Exception as e:
            # Log but don't fail the artifact creation
            print(f"Warning: Failed to create handoff to factory: {e}", file=sys.stderr)
            return None

    def fail(self, experiment_id: str, reason: str) -> None:
        """
        Mark experiment as failed with learnings.

        Args:
            experiment_id: ID of the experiment
            reason: Reason for failure (preserved for learning)

        Raises:
            ValueError: If experiment not found
        """
        exp = self._load_experiment(experiment_id)
        if exp is None:
            raise ValueError(f"Experiment not found: {experiment_id}")

        exp.status = ExperimentStatus.FAILED
        exp.failure_reason = reason
        exp.completed_at = datetime.now(timezone.utc)

        # Mark final iteration as failed
        if exp.iterations:
            exp.iterations[-1]["result"] = "failed"
            exp.iterations[-1]["notes"] += f" | FAILURE: {reason}"

        self._save_experiment(exp)

    def get(self, experiment_id: str) -> Optional[Experiment]:
        """
        Get experiment.

        Args:
            experiment_id: ID of the experiment

        Returns:
            Experiment or None if not found
        """
        return self._load_experiment(experiment_id)

    def active(self) -> list[Experiment]:
        """
        List active experiments.

        Returns:
            List of experiments not yet complete or failed
        """
        experiments = []

        for subdir in ["sketches", "experiments", "iterations"]:
            dir_path = self.lab_dir / subdir
            if dir_path.exists():
                for path in dir_path.glob("*.json"):
                    try:
                        data = json.loads(path.read_text())
                        exp = Experiment.from_dict(data)
                        experiments.append(exp)
                    except (json.JSONDecodeError, KeyError) as e:
                        print(
                            f"Warning: Could not load experiment {path}: {e}",
                            file=sys.stderr,
                        )

        # Sort by created_at (newest first)
        experiments.sort(key=lambda e: e.created_at, reverse=True)
        return experiments

    def artifacts(self) -> list[dict]:
        """
        List all artifacts.

        Returns:
            List of artifact dicts with experiment info
        """
        artifacts = []
        artifacts_dir = self.lab_dir / "artifacts"

        if artifacts_dir.exists():
            for path in artifacts_dir.glob("*.json"):
                try:
                    data = json.loads(path.read_text())
                    exp = Experiment.from_dict(data)
                    artifacts.append(
                        {
                            "id": exp.id,
                            "name": exp.name,
                            "hypothesis": exp.hypothesis,
                            "artifact": exp.artifact,
                            "iterations": len(exp.iterations),
                            "created_at": exp.created_at.isoformat(),
                            "completed_at": exp.completed_at.isoformat()
                            if exp.completed_at
                            else None,
                        }
                    )
                except (json.JSONDecodeError, KeyError) as e:
                    print(f"Warning: Could not load artifact {path}: {e}", file=sys.stderr)

        # Sort by completed_at (newest first)
        artifacts.sort(key=lambda a: a.get("completed_at") or a["created_at"], reverse=True)
        return artifacts

    def failed(self) -> list[Experiment]:
        """
        List failed experiments (for learning).

        Returns:
            List of failed experiments
        """
        experiments = []
        failed_dir = self.lab_dir / "failed"

        if failed_dir.exists():
            for path in failed_dir.glob("*.json"):
                try:
                    data = json.loads(path.read_text())
                    exp = Experiment.from_dict(data)
                    experiments.append(exp)
                except (json.JSONDecodeError, KeyError) as e:
                    print(
                        f"Warning: Could not load failed experiment {path}: {e}",
                        file=sys.stderr,
                    )

        # Sort by completed_at (newest first)
        experiments.sort(key=lambda e: e.completed_at or e.created_at, reverse=True)
        return experiments

    # =========================================================================
    # IMPROVEMENT DISCOVERY
    # =========================================================================

    def _get_project_registry(self):
        """Get the project registry from Control Tower."""
        try:
            try:
                from controltower.projects import ProjectRegistry
            except ImportError:
                controltower_path = Path(__file__).parent.parent / "controltower"
                if str(controltower_path) not in sys.path:
                    sys.path.insert(0, str(controltower_path))
                from projects import ProjectRegistry
            return ProjectRegistry()
        except ImportError:
            return None

    def _generate_improvement_id(self) -> str:
        """Generate unique improvement ID."""
        suffix = secrets.token_hex(4).upper()
        return f"IMP-{suffix}"

    def _should_skip_path(self, filepath: Path) -> bool:
        """Check if path should be skipped (vendored, build artifacts, etc)."""
        skip_patterns = [
            "node_modules",
            ".next",
            ".venv",
            "venv",
            "__pycache__",
            "dist",
            "build",
            ".git",
            "target",  # Rust
            ".turbo",
            ".cache",
            "coverage",
            ".nyc_output",
        ]
        path_str = str(filepath)
        return any(p in path_str for p in skip_patterns)

    def _scan_for_todos(self, project_path: Path) -> list[Improvement]:
        """Scan for TODO, FIXME, HACK comments."""
        improvements = []
        patterns = [
            (r"TODO[:\s](.+?)(?:\n|$)", "TODO comment"),
            (r"FIXME[:\s](.+?)(?:\n|$)", "FIXME comment"),
            (r"HACK[:\s](.+?)(?:\n|$)", "HACK comment"),
            (r"XXX[:\s](.+?)(?:\n|$)", "XXX marker"),
        ]

        for ext in ["*.py", "*.ts", "*.tsx", "*.js", "*.jsx", "*.rs"]:
            for filepath in project_path.rglob(ext):
                if self._should_skip_path(filepath):
                    continue
                try:
                    content = filepath.read_text(errors="ignore")
                    for line_num, line in enumerate(content.split("\n"), 1):
                        for pattern, desc in patterns:
                            match = re.search(pattern, line, re.IGNORECASE)
                            if match:
                                improvements.append(
                                    Improvement(
                                        id=self._generate_improvement_id(),
                                        project=project_path.name,
                                        improvement_type=ImprovementType.CODE_SMELL,
                                        severity="P3",
                                        title=f"{desc} found",
                                        description=match.group(1).strip()[:100],
                                        file_path=str(filepath.relative_to(project_path)),
                                        line_number=line_num,
                                    )
                                )
                except (OSError, UnicodeDecodeError):
                    continue

        return improvements

    def _scan_for_missing_tests(self, project_path: Path) -> list[Improvement]:
        """Check if project has tests."""
        improvements = []

        test_indicators = [
            project_path / "tests",
            project_path / "test",
            project_path / "__tests__",
            project_path / "spec",
        ]

        has_tests = any(d.exists() for d in test_indicators)

        # Also check for test files
        test_files = (
            list(project_path.rglob("*.test.*"))
            + list(project_path.rglob("*.spec.*"))
            + list(project_path.rglob("test_*.py"))
        )

        if not has_tests and not test_files:
            improvements.append(
                Improvement(
                    id=self._generate_improvement_id(),
                    project=project_path.name,
                    improvement_type=ImprovementType.MISSING_TESTS,
                    severity="P2",
                    title="No test files found",
                    description="Project has no tests/ directory or test files. Add tests for reliability.",
                    suggested_fix="Create tests/ directory and add unit tests for core functionality.",
                )
            )

        return improvements

    def _scan_for_incomplete(self, project_path: Path) -> list[Improvement]:
        """Find incomplete/stub implementations."""
        improvements = []
        patterns = [
            (r"raise NotImplementedError", "NotImplementedError stub"),
            (r"pass\s*#.*stub", "Stub implementation"),
            (r"\.\.\..*#.*todo", "Ellipsis placeholder"),
            (r"return None.*#.*implement", "Unimplemented return"),
        ]

        for ext in ["*.py", "*.ts", "*.tsx"]:
            for filepath in project_path.rglob(ext):
                if self._should_skip_path(filepath):
                    continue
                try:
                    content = filepath.read_text(errors="ignore")
                    for line_num, line in enumerate(content.split("\n"), 1):
                        for pattern, desc in patterns:
                            if re.search(pattern, line, re.IGNORECASE):
                                improvements.append(
                                    Improvement(
                                        id=self._generate_improvement_id(),
                                        project=project_path.name,
                                        improvement_type=ImprovementType.INCOMPLETE,
                                        severity="P2",
                                        title=desc,
                                        description=f"Found incomplete code: {line.strip()[:80]}",
                                        file_path=str(filepath.relative_to(project_path)),
                                        line_number=line_num,
                                    )
                                )
                except (OSError, UnicodeDecodeError):
                    continue

        return improvements

    def _scan_for_security(self, project_path: Path) -> list[Improvement]:
        """Find potential security issues."""
        improvements = []
        patterns = [
            (r"password\s*=\s*['\"]", "Hardcoded password"),
            (r"api_key\s*=\s*['\"]", "Hardcoded API key"),
            (r"secret\s*=\s*['\"]", "Hardcoded secret"),
            (r"token\s*=\s*['\"][a-zA-Z0-9]{20,}", "Hardcoded token"),
            (r"eval\s*\(", "Use of eval()"),
            (r"exec\s*\(", "Use of exec()"),
            (r"subprocess\..*shell\s*=\s*True", "Shell injection risk"),
        ]

        for ext in ["*.py", "*.ts", "*.tsx", "*.js"]:
            for filepath in project_path.rglob(ext):
                if self._should_skip_path(filepath) or "test" in str(filepath).lower():
                    continue
                try:
                    content = filepath.read_text(errors="ignore")
                    for line_num, line in enumerate(content.split("\n"), 1):
                        for pattern, desc in patterns:
                            if re.search(pattern, line, re.IGNORECASE):
                                improvements.append(
                                    Improvement(
                                        id=self._generate_improvement_id(),
                                        project=project_path.name,
                                        improvement_type=ImprovementType.SECURITY,
                                        severity="P1",
                                        title=desc,
                                        description=f"Potential security issue in {filepath.name}",
                                        file_path=str(filepath.relative_to(project_path)),
                                        line_number=line_num,
                                        suggested_fix="Use environment variables or secure secret management.",
                                    )
                                )
                except (OSError, UnicodeDecodeError):
                    continue

        return improvements

    def _scan_for_dx_issues(self, project_path: Path) -> list[Improvement]:
        """Find developer experience issues."""
        improvements = []

        # Check for package.json scripts
        pkg_json = project_path / "package.json"
        if pkg_json.exists():
            try:
                pkg = json.loads(pkg_json.read_text())
                scripts = pkg.get("scripts", {})

                required_scripts = ["dev", "build", "test", "lint"]
                missing = [s for s in required_scripts if s not in scripts]

                if missing:
                    improvements.append(
                        Improvement(
                            id=self._generate_improvement_id(),
                            project=project_path.name,
                            improvement_type=ImprovementType.DX,
                            severity="P3",
                            title=f"Missing npm scripts: {', '.join(missing)}",
                            description="Common development scripts are missing from package.json.",
                            file_path="package.json",
                            suggested_fix=f"Add scripts for: {', '.join(missing)}",
                        )
                    )
            except (json.JSONDecodeError, OSError):
                pass

        # Check for pyproject.toml scripts
        pyproject = project_path / "pyproject.toml"
        if pyproject.exists() and not pkg_json.exists():
            try:
                content = pyproject.read_text()
                if "[tool.poetry.scripts]" not in content and "[project.scripts]" not in content:
                    improvements.append(
                        Improvement(
                            id=self._generate_improvement_id(),
                            project=project_path.name,
                            improvement_type=ImprovementType.DX,
                            severity="P3",
                            title="No CLI scripts defined",
                            description="Python project has no entry point scripts.",
                            file_path="pyproject.toml",
                            suggested_fix="Add [project.scripts] section with CLI entry points.",
                        )
                    )
            except OSError:
                pass

        # Check for .gitignore
        if not (project_path / ".gitignore").exists():
            improvements.append(
                Improvement(
                    id=self._generate_improvement_id(),
                    project=project_path.name,
                    improvement_type=ImprovementType.DX,
                    severity="P3",
                    title="Missing .gitignore",
                    description="Project has no .gitignore file.",
                    suggested_fix="Add .gitignore with common exclusions for the tech stack.",
                )
            )

        return improvements

    def discover(self, project: Optional[str] = None) -> list[Improvement]:
        """
        Discover improvement opportunities across projects.

        Args:
            project: Optional project ID to scan. If None, scans all active projects.

        Returns:
            List of discovered improvements sorted by severity.
        """
        improvements = []
        registry = self._get_project_registry()

        if registry is None:
            print("Warning: Project registry not available", file=sys.stderr)
            return improvements

        if project:
            proj = registry.get(project)
            if proj is None:
                raise ValueError(f"Project not found: {project}")
            projects_to_scan = [proj]
        else:
            projects_to_scan = registry.list()

        # Governor integration: request spawn and register work
        gov = get_governor()
        work_reg = get_work_registry()
        work_id = f"LAB-DISCOVER-{secrets.token_hex(4).upper()}"

        # Estimate cost: $0.01 per project scanned (conservative)
        estimated_cost = len(projects_to_scan) * 0.01

        if gov:
            approved, msg = gov.request_spawn("lab", estimated_cost, "experimenter")
            if not approved:
                print(f"Governor: {msg}", file=sys.stderr)
                # Continue anyway - graceful degradation

        if work_reg:
            topics = ["discovery", "improvement-scan"]
            if project:
                topics.append(project)
            work_reg.register_work(
                building="lab",
                work_id=work_id,
                topics=topics,
                estimated_cost=estimated_cost,
                description=f"Scanning {len(projects_to_scan)} project(s) for improvements",
            )

        for proj in projects_to_scan:
            project_path = Path(proj.path)
            if not project_path.exists():
                continue

            # Run all scanners
            improvements.extend(self._scan_for_todos(project_path))
            improvements.extend(self._scan_for_missing_tests(project_path))
            improvements.extend(self._scan_for_incomplete(project_path))
            improvements.extend(self._scan_for_security(project_path))
            improvements.extend(self._scan_for_dx_issues(project_path))

            # Check for missing docs (from registry)
            if not proj.has_claude_md:
                improvements.append(
                    Improvement(
                        id=self._generate_improvement_id(),
                        project=proj.id,
                        improvement_type=ImprovementType.MISSING_DOCS,
                        severity="P2",
                        title="Missing CLAUDE.md",
                        description="Project has no CLAUDE.md for AI assistance.",
                        suggested_fix="Create CLAUDE.md with project context, tech stack, and commands.",
                    )
                )

            # Check for missing tracking
            if not proj.has_beads:
                improvements.append(
                    Improvement(
                        id=self._generate_improvement_id(),
                        project=proj.id,
                        improvement_type=ImprovementType.MISSING_TRACKING,
                        severity="P3",
                        title="Missing issue tracking",
                        description="Project has no .beads directory for issue tracking.",
                        suggested_fix="Initialize beads with: bd init",
                    )
                )

        # Sort by severity (P0 first)
        severity_order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
        improvements.sort(key=lambda i: severity_order.get(i.severity, 4))

        # Save discoveries
        self._save_discoveries(improvements)

        # Governor integration: record spend and complete work
        # Actual cost is lower than estimate (local scanning is cheap)
        actual_cost = len(projects_to_scan) * 0.001  # $0.001 per project
        if gov:
            desc = (
                f"Discovered {len(improvements)} improvements in {len(projects_to_scan)} project(s)"
            )
            gov.record_spend("lab", actual_cost, desc)

        if work_reg:
            work_reg.complete_work(work_id)

        return improvements

    def _save_discoveries(self, improvements: list[Improvement]) -> None:
        """Save discovered improvements to disk."""
        discoveries_dir = self.lab_dir / "discoveries"
        discoveries_dir.mkdir(parents=True, exist_ok=True)

        # Group by project
        by_project: dict[str, list[Improvement]] = {}
        for imp in improvements:
            if imp.project not in by_project:
                by_project[imp.project] = []
            by_project[imp.project].append(imp)

        # Save each project's discoveries
        for project, imps in by_project.items():
            path = discoveries_dir / f"{project}.json"
            data = {
                "project": project,
                "discovered_at": datetime.now(timezone.utc).isoformat(),
                "count": len(imps),
                "improvements": [i.to_dict() for i in imps],
            }
            path.write_text(json.dumps(data, indent=2))

    def discoveries(self, project: Optional[str] = None) -> list[Improvement]:
        """
        Get previously discovered improvements.

        Args:
            project: Optional project to filter by.

        Returns:
            List of improvements from last discovery run.
        """
        discoveries_dir = self.lab_dir / "discoveries"
        if not discoveries_dir.exists():
            return []

        improvements = []

        if project:
            path = discoveries_dir / f"{project}.json"
            if path.exists():
                data = json.loads(path.read_text())
                for imp_data in data.get("improvements", []):
                    improvements.append(
                        Improvement(
                            id=imp_data["id"],
                            project=imp_data["project"],
                            improvement_type=ImprovementType(imp_data["type"]),
                            severity=imp_data["severity"],
                            title=imp_data["title"],
                            description=imp_data["description"],
                            file_path=imp_data.get("file_path"),
                            line_number=imp_data.get("line_number"),
                            suggested_fix=imp_data.get("suggested_fix"),
                            discovered_at=datetime.fromisoformat(imp_data["discovered_at"]),
                        )
                    )
        else:
            for path in discoveries_dir.glob("*.json"):
                data = json.loads(path.read_text())
                for imp_data in data.get("improvements", []):
                    improvements.append(
                        Improvement(
                            id=imp_data["id"],
                            project=imp_data["project"],
                            improvement_type=ImprovementType(imp_data["type"]),
                            severity=imp_data["severity"],
                            title=imp_data["title"],
                            description=imp_data["description"],
                            file_path=imp_data.get("file_path"),
                            line_number=imp_data.get("line_number"),
                            suggested_fix=imp_data.get("suggested_fix"),
                            discovered_at=datetime.fromisoformat(imp_data["discovered_at"]),
                        )
                    )

        return improvements

    def summary(self) -> dict:
        """
        Get summary of all discovered improvements.

        Returns:
            Dict with counts by type, severity, and project.
        """
        improvements = self.discoveries()

        by_type: dict[str, int] = {}
        by_severity: dict[str, int] = {}
        by_project: dict[str, int] = {}

        for imp in improvements:
            t = imp.improvement_type.value
            by_type[t] = by_type.get(t, 0) + 1

            s = imp.severity
            by_severity[s] = by_severity.get(s, 0) + 1

            p = imp.project
            by_project[p] = by_project.get(p, 0) + 1

        return {
            "total": len(improvements),
            "by_type": by_type,
            "by_severity": by_severity,
            "by_project": by_project,
        }


# =============================================================================
# WAVE 3: NEW EXPERIMENT RUNNER FRAMEWORK
# =============================================================================


@dataclass
class WaveExperiment:
    """
    An experiment with baseline, change, and measurement (Wave 3).

    This is the new controlled experiment framework distinct from the legacy
    Lab-based experiment workflow.
    """

    id: str
    hypothesis: str
    method: str
    metrics: dict
    result: Optional[dict] = None
    status: str = "pending"  # pending/running/complete/failed
    created_at: str = ""
    completed_at: Optional[str] = None

    def __post_init__(self):
        """Set created_at if not provided."""
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat()


class ExperimentRunner:
    """
    Framework for running controlled experiments (Wave 3).

    Workflow:
    1. record_baseline() - capture current metrics
    2. apply_change() - run the change function
    3. measure_metrics() - capture post-change metrics
    4. compare() - compare baseline vs post-change
    """

    def __init__(self, storage_dir: Optional[Path] = None):
        """
        Initialize experiment runner.

        Args:
            storage_dir: Directory to store experiments.
                        Defaults to ~/.autonomous/paradise-city/rnd/experiments/
        """
        if storage_dir is None:
            home = Path.home()
            storage_dir = home / ".autonomous" / "paradise-city" / "rnd" / "experiments"
        self.storage_dir = Path(storage_dir)
        self._baselines: dict[str, dict] = {}  # In-memory baseline storage

    def record_baseline(self, experiment_id: str, metrics: dict) -> None:
        """
        Record baseline measurements before applying change.

        Args:
            experiment_id: Unique experiment identifier
            metrics: Dictionary of metric_name -> value
        """
        self._baselines[experiment_id] = {
            "metrics": metrics.copy(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def apply_change(self, experiment_id: str, change_fn: Callable) -> None:
        """
        Apply the experimental change.

        Args:
            experiment_id: Unique experiment identifier
            change_fn: Function that applies the change
        """
        exp = self.load(experiment_id)
        if exp is None:
            raise ValueError(f"Experiment {experiment_id} not found")

        exp.status = "running"
        self.save(exp)

        try:
            change_fn()
        except Exception as e:
            exp.status = "failed"
            exp.result = {"error": str(e)}
            exp.completed_at = datetime.now(timezone.utc).isoformat()
            self.save(exp)
            raise

    def measure_metrics(self, experiment_id: str) -> dict:
        """
        Measure metrics after change has been applied.

        Args:
            experiment_id: Unique experiment identifier

        Returns:
            Dictionary of metric_name -> value
        """
        # This is a hook method - subclasses or callers should override/provide metrics
        # For now, return empty dict as placeholder
        return {}

    def compare(self, experiment_id: str) -> dict:
        """
        Compare baseline vs post-change metrics.

        Args:
            experiment_id: Unique experiment identifier

        Returns:
            Dictionary with comparison results:
            {
                "baseline": {...},
                "post_change": {...},
                "delta": {...},
                "timestamp": "..."
            }
        """
        if experiment_id not in self._baselines:
            raise ValueError(f"No baseline recorded for {experiment_id}")

        baseline = self._baselines[experiment_id]
        post_metrics = self.measure_metrics(experiment_id)

        # Calculate deltas
        delta = {}
        for key in baseline["metrics"]:
            if key in post_metrics:
                baseline_val = baseline["metrics"][key]
                post_val = post_metrics[key]
                try:
                    delta[key] = post_val - baseline_val
                except TypeError:
                    # Non-numeric values
                    delta[key] = {
                        "baseline": baseline_val,
                        "post": post_val,
                        "changed": baseline_val != post_val,
                    }

        comparison = {
            "baseline": baseline["metrics"],
            "post_change": post_metrics,
            "delta": delta,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # Save comparison as result
        exp = self.load(experiment_id)
        if exp:
            exp.result = comparison
            exp.status = "complete"
            exp.completed_at = datetime.now(timezone.utc).isoformat()
            self.save(exp)

        return comparison

    def save(self, experiment: WaveExperiment) -> None:
        """
        Save experiment to disk.

        Args:
            experiment: Experiment to save
        """
        # Create directory if needed
        self.storage_dir.mkdir(parents=True, exist_ok=True)

        file_path = self.storage_dir / f"{experiment.id}.json"
        with open(file_path, "w") as f:
            json.dump(asdict(experiment), f, indent=2)

    def load(self, experiment_id: str) -> Optional[WaveExperiment]:
        """
        Load experiment from disk.

        Args:
            experiment_id: Unique experiment identifier

        Returns:
            WaveExperiment if found, None otherwise
        """
        file_path = self.storage_dir / f"{experiment_id}.json"
        if not file_path.exists():
            return None

        with open(file_path, "r") as f:
            data = json.load(f)

        return WaveExperiment(**data)

    def list_experiments(self) -> list[WaveExperiment]:
        """
        List all saved experiments.

        Returns:
            List of all experiments
        """
        if not self.storage_dir.exists():
            return []

        experiments = []
        for file_path in self.storage_dir.glob("*.json"):
            try:
                with open(file_path, "r") as f:
                    data = json.load(f)
                experiments.append(WaveExperiment(**data))
            except (json.JSONDecodeError, TypeError, KeyError):
                # Skip invalid files
                continue

        return sorted(experiments, key=lambda e: e.created_at, reverse=True)


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Paradise City Lab - Experiments, Prototypes & Improvement Discovery",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s sketch --name "auth-approach" --hypothesis "OAuth is simpler" --approach "Try OAuth flow"
  %(prog)s experiment --exp EXP-001
  %(prog)s iterate --exp EXP-001 --notes "First attempt worked but slow"
  %(prog)s artifact --exp EXP-001 --output "OAuth implementation pattern"
  %(prog)s fail --exp EXP-002 --reason "Approach too complex"
  %(prog)s active
  %(prog)s artifacts
  %(prog)s failed
  %(prog)s get --exp EXP-001
  %(prog)s discover                    # Scan all projects for improvements
  %(prog)s discover --project poolz    # Scan specific project
  %(prog)s discoveries                 # Show last discovered improvements
  %(prog)s summary                     # Show improvement summary
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # sketch command
    sketch_parser = subparsers.add_parser("sketch", help="Create experiment sketch")
    sketch_parser.add_argument("--name", "-n", required=True, help="Short name for the experiment")
    sketch_parser.add_argument("--hypothesis", "-H", required=True, help="What we're testing")
    sketch_parser.add_argument("--approach", "-a", required=True, help="Initial design/approach")

    # experiment command
    experiment_parser = subparsers.add_parser("experiment", help="Run the experiment")
    experiment_parser.add_argument("--exp", "-e", required=True, help="Experiment ID")

    # iterate command
    iterate_parser = subparsers.add_parser("iterate", help="Add an iteration")
    iterate_parser.add_argument("--exp", "-e", required=True, help="Experiment ID")
    iterate_parser.add_argument("--notes", "-n", required=True, help="Notes about this iteration")

    # artifact command
    artifact_parser = subparsers.add_parser("artifact", help="Package as artifact")
    artifact_parser.add_argument("--exp", "-e", required=True, help="Experiment ID")
    artifact_parser.add_argument("--output", "-o", required=True, help="Final artifact output")

    # fail command
    fail_parser = subparsers.add_parser("fail", help="Mark experiment as failed")
    fail_parser.add_argument("--exp", "-e", required=True, help="Experiment ID")
    fail_parser.add_argument("--reason", "-r", required=True, help="Reason for failure")

    # active command
    subparsers.add_parser("active", help="List active experiments")

    # artifacts command
    subparsers.add_parser("artifacts", help="List all artifacts")

    # failed command
    subparsers.add_parser("failed", help="List failed experiments")

    # get command
    get_parser = subparsers.add_parser("get", help="Get experiment details")
    get_parser.add_argument("--exp", "-e", required=True, help="Experiment ID")

    # discover command
    discover_parser = subparsers.add_parser(
        "discover", help="Discover improvements across projects"
    )
    discover_parser.add_argument("--project", "-p", help="Specific project to scan")
    discover_parser.add_argument("--json", "-j", action="store_true", help="JSON output")

    # discoveries command
    discoveries_parser = subparsers.add_parser("discoveries", help="Show discovered improvements")
    discoveries_parser.add_argument("--project", "-p", help="Filter by project")
    discoveries_parser.add_argument("--json", "-j", action="store_true", help="JSON output")

    # summary command
    summary_parser = subparsers.add_parser("summary", help="Show improvement summary")
    summary_parser.add_argument("--json", "-j", action="store_true", help="JSON output")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    lab = Lab()

    try:
        if args.command == "sketch":
            exp_id = lab.sketch(
                name=args.name,
                hypothesis=args.hypothesis,
                approach=args.approach,
            )
            print(f"Created experiment: {exp_id}")
            print(f"  Name: {args.name}")
            print(f"  Hypothesis: {args.hypothesis}")
            print(f"  Approach: {args.approach}")

        elif args.command == "experiment":
            result = lab.experiment(args.exp)
            print(f"Running experiment: {result['id']}")
            print(f"  Name: {result['name']}")
            print(f"  Status: {result['status']}")
            print(f"  Hypothesis: {result['hypothesis']}")
            print(f"  Approach: {result['approach']}")

        elif args.command == "iterate":
            result = lab.iterate(args.exp, args.notes)
            print(f"Added iteration #{result['iteration']} to {result['id']}")
            print(f"  Name: {result['name']}")
            print(f"  Status: {result['status']}")
            print(f"  Notes: {result['notes']}")
            print(f"  Total iterations: {result['total_iterations']}")

        elif args.command == "artifact":
            artifact_id = lab.artifact(args.exp, args.output)
            print(f"Created artifact from: {artifact_id}")
            print(f"  Output: {args.output[:100]}{'...' if len(args.output) > 100 else ''}")

        elif args.command == "fail":
            lab.fail(args.exp, args.reason)
            print(f"Marked experiment {args.exp} as failed")
            print(f"  Reason: {args.reason}")

        elif args.command == "active":
            experiments = lab.active()
            if not experiments:
                print("No active experiments.")
            else:
                print(f"Active experiments ({len(experiments)}):")
                print("-" * 60)
                for exp in experiments:
                    print(f"  {exp.id} [{exp.status.value}] {exp.name}")
                    print(
                        f"    Hypothesis: {exp.hypothesis[:50]}{'...' if len(exp.hypothesis) > 50 else ''}"
                    )
                    print(f"    Iterations: {len(exp.iterations)}")

        elif args.command == "artifacts":
            artifacts = lab.artifacts()
            if not artifacts:
                print("No artifacts yet.")
            else:
                print(f"Artifacts ({len(artifacts)}):")
                print("-" * 60)
                for art in artifacts:
                    print(f"  {art['id']} - {art['name']}")
                    print(
                        f"    Hypothesis: {art['hypothesis'][:50]}{'...' if len(art['hypothesis']) > 50 else ''}"
                    )
                    artifact_preview = art["artifact"][:50] if art["artifact"] else "N/A"
                    print(
                        f"    Artifact: {artifact_preview}{'...' if art['artifact'] and len(art['artifact']) > 50 else ''}"
                    )
                    print(f"    Iterations: {art['iterations']}")

        elif args.command == "failed":
            experiments = lab.failed()
            if not experiments:
                print("No failed experiments.")
            else:
                print(f"Failed experiments ({len(experiments)}):")
                print("-" * 60)
                for exp in experiments:
                    print(f"  {exp.id} - {exp.name}")
                    print(
                        f"    Hypothesis: {exp.hypothesis[:50]}{'...' if len(exp.hypothesis) > 50 else ''}"
                    )
                    print(f"    Reason: {exp.failure_reason}")
                    print(f"    Iterations: {len(exp.iterations)}")

        elif args.command == "get":
            exp = lab.get(args.exp)
            if exp is None:
                print(f"Experiment not found: {args.exp}", file=sys.stderr)
                sys.exit(1)

            print(f"Experiment: {exp.id}")
            print(f"  Name: {exp.name}")
            print(f"  Status: {exp.status.value}")
            print(f"  Hypothesis: {exp.hypothesis}")
            print(f"  Approach: {exp.sketch}")
            print(f"  Created: {exp.created_at.isoformat()}")

            if exp.completed_at:
                print(f"  Completed: {exp.completed_at.isoformat()}")

            if exp.iterations:
                print(f"\n  Iterations ({len(exp.iterations)}):")
                for it in exp.iterations:
                    print(f"    #{it['attempt']} [{it['result']}] {it['notes'][:40]}...")

            if exp.artifact:
                print(
                    f"\n  Artifact: {exp.artifact[:100]}{'...' if len(exp.artifact) > 100 else ''}"
                )

            if exp.failure_reason:
                print(f"\n  Failure Reason: {exp.failure_reason}")

        elif args.command == "discover":
            print("Scanning projects for improvements...")
            improvements = lab.discover(project=args.project)

            if args.json:
                print(json.dumps([i.to_dict() for i in improvements], indent=2))
            else:
                if not improvements:
                    print("No improvements found!")
                else:
                    print(f"\n{'=' * 70}")
                    print(f" DISCOVERED IMPROVEMENTS ({len(improvements)} total)")
                    print(f"{'=' * 70}\n")

                    # Group by severity
                    by_severity: dict[str, list] = {"P0": [], "P1": [], "P2": [], "P3": []}
                    for imp in improvements:
                        by_severity[imp.severity].append(imp)

                    for severity in ["P0", "P1", "P2", "P3"]:
                        items = by_severity[severity]
                        if items:
                            icon = {"P0": "🔴", "P1": "🟠", "P2": "🟡", "P3": "🔵"}[severity]
                            print(f" {icon} {severity} ({len(items)} items)")
                            print("-" * 50)
                            for imp in items[:5]:  # Show top 5 per severity
                                print(f"   [{imp.project}] {imp.title}")
                                if imp.file_path:
                                    print(f"      {imp.file_path}:{imp.line_number or ''}")
                                print(f"      {imp.description[:60]}...")
                            if len(items) > 5:
                                print(f"   ... and {len(items) - 5} more {severity} items")
                            print()

        elif args.command == "discoveries":
            improvements = lab.discoveries(project=args.project)

            if args.json:
                print(json.dumps([i.to_dict() for i in improvements], indent=2))
            else:
                if not improvements:
                    print("No discoveries yet. Run 'lab.py discover' first.")
                else:
                    print(f"Previously discovered improvements ({len(improvements)}):")
                    print("-" * 60)
                    for imp in improvements[:20]:
                        print(f"  [{imp.severity}] {imp.project}: {imp.title}")
                        if imp.suggested_fix:
                            print(f"       Fix: {imp.suggested_fix[:50]}...")
                    if len(improvements) > 20:
                        print(f"  ... and {len(improvements) - 20} more")

        elif args.command == "summary":
            summary = lab.summary()

            if args.json:
                print(json.dumps(summary, indent=2))
            else:
                print("\n" + "=" * 50)
                print(" IMPROVEMENT SUMMARY")
                print("=" * 50)
                print(f"\n Total: {summary['total']} improvements\n")

                if summary["by_severity"]:
                    print(" By Severity:")
                    for sev, count in sorted(summary["by_severity"].items()):
                        bar = "█" * min(count, 20)
                        print(f"   {sev}: {bar} {count}")

                if summary["by_type"]:
                    print("\n By Type:")
                    for t, count in sorted(summary["by_type"].items(), key=lambda x: -x[1]):
                        print(f"   {t}: {count}")

                if summary["by_project"]:
                    print("\n By Project:")
                    for p, count in sorted(summary["by_project"].items(), key=lambda x: -x[1])[:10]:
                        print(f"   {p}: {count}")

                print("\n" + "=" * 50)

    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


# Wave 3: Aliases for backward compatibility
ExperimentFramework = Lab


if __name__ == "__main__":
    main()
