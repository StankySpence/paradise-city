#!/usr/bin/env python3
"""
Paradise City R&D - Discovery Module

Optimized improvement discovery with:
- Parallel file scanning
- Single-pass file reading (unified scanner)
- Discovery caching
- Incremental updates
- Auto-create beads from discoveries
- AST-based complexity analysis

USAGE:
    # As library
    from rnd.discovery import DiscoveryEngine, discover, discover_opportunities

    engine = DiscoveryEngine(parallel=True, max_workers=4)
    improvements = engine.discover(project_paths=["/path/to/project"])

    # Discover specific opportunities
    opportunities = discover_opportunities("/path/to/codebase")

    # With beads creation
    improvements = engine.discover(
        project_paths=["/path/to/project"],
        create_beads=True,
        beads_dir=Path("/path/to/.beads")
    )

    # CLI
    python -m rnd.discovery discover --project myproject
    python -m rnd.discovery discover --incremental
    python -m rnd.discovery discover --create-beads
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import secrets
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

# =============================================================================
# Data Classes
# =============================================================================


class ImprovementType(Enum):
    """Types of improvements the Lab can discover."""

    MISSING_DOCS = "missing_docs"
    MISSING_TESTS = "missing_tests"
    MISSING_TRACKING = "missing_tracking"
    CODE_SMELL = "code_smell"
    DEAD_CODE = "dead_code"
    SECURITY = "security"
    PERFORMANCE = "performance"
    DX = "developer_experience"
    INCOMPLETE = "incomplete"
    OUTDATED = "outdated"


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

    @classmethod
    def from_dict(cls, data: dict) -> "Improvement":
        return cls(
            id=data["id"],
            project=data["project"],
            improvement_type=ImprovementType(data["type"]),
            severity=data["severity"],
            title=data["title"],
            description=data["description"],
            file_path=data.get("file_path"),
            line_number=data.get("line_number"),
            suggested_fix=data.get("suggested_fix"),
            discovered_at=datetime.fromisoformat(data["discovered_at"]),
        )

    def __eq__(self, other):
        if not isinstance(other, Improvement):
            return False
        return (
            self.project == other.project
            and self.improvement_type == other.improvement_type
            and self.file_path == other.file_path
            and self.line_number == other.line_number
            and self.title == other.title
        )

    def __hash__(self):
        return hash(
            (
                self.project,
                self.improvement_type,
                self.file_path,
                self.line_number,
                self.title,
            )
        )


# =============================================================================
# Discovery Cache
# =============================================================================


class DiscoveryCache:
    """Cache for discovery results to enable incremental scanning."""

    def __init__(self, cache_dir: Optional[Path] = None):
        self.cache_dir = (
            cache_dir or Path.home() / ".autonomous" / "paradise-city" / "lab" / "cache"
        )
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._hashes: dict[str, str] = {}
        self._results: dict[str, list[Improvement]] = {}
        self._load_cache()

    def _cache_file(self) -> Path:
        return self.cache_dir / "discovery_cache.json"

    def _load_cache(self) -> None:
        """Load cache from disk."""
        cache_file = self._cache_file()
        if cache_file.exists():
            try:
                data = json.loads(cache_file.read_text())
                self._hashes = data.get("hashes", {})
                self._results = {
                    k: [Improvement.from_dict(i) for i in v]
                    for k, v in data.get("results", {}).items()
                }
            except (json.JSONDecodeError, KeyError):
                self._hashes = {}
                self._results = {}

    def _save_cache(self) -> None:
        """Save cache to disk."""
        data = {
            "hashes": self._hashes,
            "results": {k: [i.to_dict() for i in v] for k, v in self._results.items()},
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        tmp = self._cache_file().with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2))
        tmp.rename(self._cache_file())

    def _compute_hash(self, filepath: Path) -> str:
        """Compute file content hash."""
        content = filepath.read_bytes()
        return hashlib.sha256(content).hexdigest()[:16]

    def has_hash(self, filepath: Path) -> bool:
        """Check if file hash is cached."""
        return str(filepath) in self._hashes

    def is_current(self, filepath: Path) -> bool:
        """Check if cached hash matches current file."""
        if not filepath.exists():
            return False
        key = str(filepath)
        if key not in self._hashes:
            return False
        return self._hashes[key] == self._compute_hash(filepath)

    def get_cached_results(self, filepath: Path) -> Optional[list[Improvement]]:
        """Get cached results for a file if current."""
        if self.is_current(filepath):
            return self._results.get(str(filepath), [])
        return None

    def record_scan(self, filepath: Path, results: list[Improvement]) -> None:
        """Record scan results for a file."""
        key = str(filepath)
        self._hashes[key] = self._compute_hash(filepath)
        self._results[key] = results
        self._save_cache()


# =============================================================================
# Unified Scanner (Single-Pass)
# =============================================================================


class UnifiedScanner:
    """Scans files once, applying all pattern checks in single pass."""

    # All patterns to check
    PATTERNS: list[tuple[str, str, ImprovementType, str]] = [
        # (pattern, description, type, severity)
        (r"TODO[:\s](.+?)(?:\n|$)", "TODO comment", ImprovementType.CODE_SMELL, "P3"),
        (r"FIXME[:\s](.+?)(?:\n|$)", "FIXME comment", ImprovementType.CODE_SMELL, "P3"),
        (r"HACK[:\s](.+?)(?:\n|$)", "HACK comment", ImprovementType.CODE_SMELL, "P3"),
        (r"XXX[:\s](.+?)(?:\n|$)", "XXX marker", ImprovementType.CODE_SMELL, "P3"),
        (r"password\s*=\s*['\"]", "Hardcoded password", ImprovementType.SECURITY, "P1"),
        (r"api_key\s*=\s*['\"]", "Hardcoded API key", ImprovementType.SECURITY, "P1"),
        (r"secret\s*=\s*['\"]", "Hardcoded secret", ImprovementType.SECURITY, "P1"),
        (
            r"token\s*=\s*['\"][a-zA-Z0-9]{20,}",
            "Hardcoded token",
            ImprovementType.SECURITY,
            "P1",
        ),
        (r"eval\s*\(", "Use of eval()", ImprovementType.SECURITY, "P1"),
        (r"exec\s*\(", "Use of exec()", ImprovementType.SECURITY, "P1"),
        (
            r"subprocess\..*shell\s*=\s*True",
            "Shell injection risk",
            ImprovementType.SECURITY,
            "P1",
        ),
        (
            r"raise NotImplementedError",
            "NotImplementedError stub",
            ImprovementType.INCOMPLETE,
            "P2",
        ),
        (r"pass\s*#.*stub", "Stub implementation", ImprovementType.INCOMPLETE, "P2"),
        (r"\.\.\..*#.*todo", "Ellipsis placeholder", ImprovementType.INCOMPLETE, "P2"),
        (
            r"return None.*#.*implement",
            "Unimplemented return",
            ImprovementType.INCOMPLETE,
            "P2",
        ),
    ]

    SKIP_PATTERNS = [
        "node_modules",
        ".next",
        ".venv",
        "venv",
        "__pycache__",
        "dist",
        "build",
        ".git",
        "target",
        ".turbo",
        ".cache",
        "coverage",
        ".nyc_output",
    ]

    def __init__(self, cache: Optional[DiscoveryCache] = None):
        self.cache = cache
        self.file_read_count = 0
        self._file_content_cache: dict[str, str] = {}

    def _should_skip(self, filepath: Path) -> bool:
        """Check if path should be skipped."""
        path_str = str(filepath)
        return any(p in path_str for p in self.SKIP_PATTERNS)

    def _generate_id(self) -> str:
        """Generate unique improvement ID."""
        return f"IMP-{secrets.token_hex(4).upper()}"

    def scan_file(self, filepath: Path) -> list[Improvement]:
        """Scan a single file for all improvements in one pass."""
        if self._should_skip(filepath):
            return []

        # Check cache first
        if self.cache:
            cached = self.cache.get_cached_results(filepath)
            if cached is not None:
                return cached

        # Read file (only once)
        key = str(filepath)
        if key in self._file_content_cache:
            content = self._file_content_cache[key]
        else:
            try:
                content = filepath.read_text(errors="ignore")
                self._file_content_cache[key] = content
                self.file_read_count += 1
            except (OSError, UnicodeDecodeError):
                return []

        improvements = []
        project_name = filepath.parent.name

        # Scan all patterns in single pass through lines
        for line_num, line in enumerate(content.split("\n"), 1):
            for pattern, desc, imp_type, severity in self.PATTERNS:
                match = re.search(pattern, line, re.IGNORECASE)
                if match:
                    detail = match.group(1).strip()[:100] if match.lastindex else line.strip()[:80]
                    improvements.append(
                        Improvement(
                            id=self._generate_id(),
                            project=project_name,
                            improvement_type=imp_type,
                            severity=severity,
                            title=f"{desc} found",
                            description=detail,
                            file_path=str(filepath),
                            line_number=line_num,
                        )
                    )

        # Cache results
        if self.cache:
            self.cache.record_scan(filepath, improvements)

        return improvements


# =============================================================================
# Parallel Scanner
# =============================================================================


class ParallelScanner:
    """Parallel directory scanner using thread pool."""

    def __init__(self, max_workers: int = 4, cache: Optional[DiscoveryCache] = None):
        self.max_workers = max_workers
        self.cache = cache

    def scan_directories(
        self,
        directories: list[Path],
        parallel: bool = True,
    ) -> list[Improvement]:
        """Scan multiple directories, optionally in parallel."""
        if not parallel:
            return self._scan_serial(directories)
        return self._scan_parallel(directories)

    def _scan_serial(self, directories: list[Path]) -> list[Improvement]:
        """Serial scanning (for comparison/fallback)."""
        all_results = []
        scanner = UnifiedScanner(cache=self.cache)

        for directory in directories:
            for ext in ["*.py", "*.ts", "*.tsx", "*.js", "*.jsx", "*.rs"]:
                for filepath in directory.rglob(ext):
                    all_results.extend(scanner.scan_file(filepath))

        return all_results

    def _scan_parallel(self, directories: list[Path]) -> list[Improvement]:
        """Parallel scanning using thread pool."""
        all_results = []

        # Collect all files first
        all_files = []
        for directory in directories:
            for ext in ["*.py", "*.ts", "*.tsx", "*.js", "*.jsx", "*.rs"]:
                for filepath in directory.rglob(ext):
                    all_files.append(filepath)

        # Scan in parallel
        scanner = UnifiedScanner(cache=self.cache)

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {executor.submit(scanner.scan_file, f): f for f in all_files}

            for future in as_completed(futures):
                try:
                    results = future.result()
                    all_results.extend(results)
                except Exception:
                    pass  # Skip failed files

        return all_results


# =============================================================================
# Beads Integration
# =============================================================================


def _generate_bead_id() -> str:
    """Generate beads-compatible ID."""
    return secrets.token_hex(3)


def _improvement_to_bead_content(imp: Improvement) -> str:
    """Convert improvement to bead markdown format."""
    return f"""---
id: {imp.project}-{_generate_bead_id()}
title: "{imp.title}"
status: open
priority: {imp.severity}
created: {imp.discovered_at.isoformat()}
source: lab-discovery
---

# {imp.title}

**Type:** {imp.improvement_type.value}
**Severity:** {imp.severity}
**Project:** {imp.project}

## Description

{imp.description}

{f"**File:** `{imp.file_path}`" if imp.file_path else ""}
{f"**Line:** {imp.line_number}" if imp.line_number else ""}

## Suggested Fix

{imp.suggested_fix or "Review and address the issue."}

---
*Auto-generated by Lab Discovery*
"""


def _get_existing_bead_titles(beads_dir: Path) -> set[str]:
    """Get titles of existing beads to avoid duplicates."""
    titles = set()
    for bead_file in beads_dir.glob("*.md"):
        try:
            content = bead_file.read_text()
            for line in content.split("\n"):
                if line.startswith("title:"):
                    # Extract title from YAML
                    title = line.split(":", 1)[1].strip().strip("\"'")
                    titles.add(title)
                    break
        except OSError:
            continue
    return titles


def create_bead_from_improvement(
    improvement: Improvement,
    beads_dir: Path,
) -> Optional[str]:
    """
    Create a bead issue from an improvement.

    Returns bead ID if created, None if duplicate or error.
    """
    if not beads_dir.exists():
        return None

    # Check for duplicates
    existing_titles = _get_existing_bead_titles(beads_dir)
    if improvement.title in existing_titles:
        # Return existing (find it)
        for bead_file in beads_dir.glob("*.md"):
            content = bead_file.read_text()
            if f'title: "{improvement.title}"' in content:
                # Extract ID from filename
                return bead_file.stem
        return None

    # Create new bead
    bead_id = f"{improvement.project}-{_generate_bead_id()}"
    content = _improvement_to_bead_content(improvement)

    bead_file = beads_dir / f"{bead_id}.md"
    bead_file.write_text(content)

    return bead_id


def batch_create_beads(
    improvements: list[Improvement],
    beads_dir: Path,
    severity_filter: Optional[list[str]] = None,
) -> list[str]:
    """
    Create beads for multiple improvements.

    Args:
        improvements: List of improvements
        beads_dir: Directory for beads
        severity_filter: Only create beads for these severities (default: P0, P1, P2)

    Returns:
        List of created bead IDs
    """
    if severity_filter is None:
        severity_filter = ["P0", "P1", "P2"]

    created = []
    for imp in improvements:
        if imp.severity in severity_filter:
            bead_id = create_bead_from_improvement(imp, beads_dir)
            if bead_id:
                created.append(bead_id)

    return created


# =============================================================================
# Discovery Engine (Main API)
# =============================================================================


class DiscoveryEngine:
    """Main discovery engine combining all optimizations."""

    def __init__(
        self,
        cache_dir: Optional[Path] = None,
        parallel: bool = True,
        max_workers: int = 4,
    ):
        self.cache = DiscoveryCache(cache_dir=cache_dir)
        self.parallel = parallel
        self.max_workers = max_workers
        self.files_scanned = 0
        self._last_results: list[Improvement] = []

    def discover(
        self,
        project_paths: list[Path],
        incremental: bool = False,
        create_beads: bool = False,
        beads_dir: Optional[Path] = None,
    ) -> list[Improvement]:
        """
        Run discovery on project paths.

        Args:
            project_paths: List of project directories to scan
            incremental: If True, only scan changed files
            create_beads: If True, create bead issues for findings
            beads_dir: Directory for beads (required if create_beads=True)

        Returns:
            List of discovered improvements
        """
        # Always use cache to enable future incremental scans
        scanner = UnifiedScanner(cache=self.cache)

        all_improvements = []
        all_files = []

        # Collect files
        for project_path in project_paths:
            for ext in ["*.py", "*.ts", "*.tsx", "*.js", "*.jsx", "*.rs"]:
                for filepath in project_path.rglob(ext):
                    if not scanner._should_skip(filepath):
                        all_files.append((filepath, project_path.name))

        # Filter for incremental (only changed files)
        if incremental:
            all_files = [(f, p) for f, p in all_files if not self.cache.is_current(f)]

        # Scan files
        if self.parallel and len(all_files) > 10:
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                futures = {executor.submit(scanner.scan_file, f): (f, p) for f, p in all_files}
                for future in as_completed(futures):
                    filepath, project_name = futures[future]
                    try:
                        results = future.result()
                        # Update project name
                        for r in results:
                            r.project = project_name
                        all_improvements.extend(results)
                    except Exception:
                        pass
        else:
            for filepath, project_name in all_files:
                results = scanner.scan_file(filepath)
                for r in results:
                    r.project = project_name
                all_improvements.extend(results)

        self.files_scanned = scanner.file_read_count

        # If incremental, merge with cached results for unchanged files
        if incremental:
            cached_improvements = []
            for project_path in project_paths:
                for ext in ["*.py", "*.ts", "*.tsx", "*.js", "*.jsx", "*.rs"]:
                    for filepath in project_path.rglob(ext):
                        if self.cache.is_current(filepath):
                            cached = self.cache.get_cached_results(filepath)
                            if cached:
                                cached_improvements.extend(cached)
            all_improvements.extend(cached_improvements)

        # Deduplicate
        all_improvements = list(set(all_improvements))

        # Sort by severity
        severity_order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
        all_improvements.sort(key=lambda i: severity_order.get(i.severity, 4))

        self._last_results = all_improvements

        # Create beads if requested
        if create_beads and beads_dir:
            batch_create_beads(all_improvements, beads_dir)

        return all_improvements


# =============================================================================
# Opportunity Discovery Functions (Wave 3 API)
# =============================================================================

# Directories to skip during scanning
SKIP_DIRS = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".archive",
    "dist",
    "build",
    ".next",
    ".turbo",
    ".cache",
    "coverage",
    ".nyc_output",
}


def _scan_complexity(file_path: str) -> dict:
    """
    Analyze Python file complexity using AST.

    Returns dict with:
        - function_count: Number of functions
        - max_function_length: Longest function in lines
        - class_count: Number of classes
        - import_count: Number of import statements
        - long_functions: List of (name, line_count) for functions >50 lines

    Returns empty dict if file cannot be parsed.
    """
    try:
        content = Path(file_path).read_text(errors="ignore")
        tree = ast.parse(content)
    except (OSError, SyntaxError, UnicodeDecodeError):
        return {}

    function_count = 0
    class_count = 0
    import_count = 0
    max_function_length = 0
    long_functions = []

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            function_count += 1
            # Calculate function length
            if hasattr(node, "end_lineno") and hasattr(node, "lineno"):
                length = node.end_lineno - node.lineno + 1
                max_function_length = max(max_function_length, length)
                if length > 50:
                    long_functions.append((node.name, length))
        elif isinstance(node, ast.ClassDef):
            class_count += 1
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            import_count += 1

    return {
        "function_count": function_count,
        "max_function_length": max_function_length,
        "class_count": class_count,
        "import_count": import_count,
        "long_functions": long_functions,
    }


def _find_todos(codebase_path: str) -> list[dict]:
    """
    Find TODO/FIXME comments in Python files.

    Returns list of dicts with:
        - type: "todo" or "fixme"
        - file: Relative file path
        - line: Line number
        - description: Comment text
    """
    results = []
    base_path = Path(codebase_path)

    if not base_path.exists():
        return results

    # Pattern to match TODO/FIXME comments
    todo_pattern = re.compile(r"#\s*(TODO|FIXME)[:\s]*(.+?)$", re.IGNORECASE)

    for py_file in base_path.rglob("*.py"):
        # Skip excluded directories
        if any(skip in py_file.parts for skip in SKIP_DIRS):
            continue

        try:
            content = py_file.read_text(errors="ignore")
            for line_num, line in enumerate(content.split("\n"), 1):
                match = todo_pattern.search(line)
                if match:
                    marker_type = match.group(1).lower()
                    description = match.group(2).strip()
                    results.append(
                        {
                            "type": marker_type,
                            "file": str(py_file.relative_to(base_path)),
                            "line": line_num,
                            "description": description,
                        }
                    )
        except (OSError, UnicodeDecodeError):
            continue

    return results


def _find_untested(codebase_path: str) -> list[dict]:
    """
    Find source files without corresponding test files.

    Looks for patterns like:
        - src/foo.py → tests/test_foo.py or src/test_foo.py
        - src/bar.py → tests/bar.test.py

    Returns list of dicts with:
        - type: "untested"
        - file: Source file path (relative)
        - description: "No test file found"
    """
    results = []
    base_path = Path(codebase_path)

    if not base_path.exists():
        return results

    # Collect all Python source files
    source_files = []
    for py_file in base_path.rglob("*.py"):
        # Skip test files, excluded dirs, and __init__.py
        if any(skip in py_file.parts for skip in SKIP_DIRS):
            continue
        if py_file.name.startswith("test_") or py_file.name.endswith(".test.py"):
            continue
        if py_file.name == "__init__.py":
            continue
        source_files.append(py_file)

    # Collect all test file names (without path)
    test_files = set()
    for py_file in base_path.rglob("*.py"):
        if py_file.name.startswith("test_") or py_file.name.endswith(".test.py"):
            test_files.add(py_file.name)

    # Check each source file for corresponding test
    for source_file in source_files:
        stem = source_file.stem
        # Expected test file names
        expected_names = [
            f"test_{stem}.py",
            f"{stem}.test.py",
            f"test_{stem.replace('_', '')}.py",
        ]

        # Check if any expected test file exists
        has_test = any(name in test_files for name in expected_names)

        if not has_test:
            results.append(
                {
                    "type": "untested",
                    "file": str(source_file.relative_to(base_path)),
                    "description": "No test file found",
                }
            )

    return results


def discover_opportunities(codebase_path: str) -> list[dict]:
    """
    Scan codebase for improvement opportunities.

    Scans for:
        - TODO/FIXME comments
        - Functions >50 lines
        - Files with no corresponding test file
        - Potential circular imports (basic detection)

    Args:
        codebase_path: Path to codebase root

    Returns:
        Ranked list of dicts with:
            - type: "todo", "fixme", "long_function", "untested", "circular_import"
            - file: File path (relative to codebase_path)
            - line: Line number (if applicable)
            - description: Human-readable description
            - priority: "P0", "P1", "P2", or "P3"
    """
    opportunities = []
    base_path = Path(codebase_path)

    if not base_path.exists():
        return opportunities

    # 1. Find TODO/FIXME comments
    todos = _find_todos(codebase_path)
    for todo in todos:
        opportunities.append(
            {
                "type": todo["type"],
                "file": todo["file"],
                "line": todo["line"],
                "description": todo["description"],
                "priority": "P3" if todo["type"] == "todo" else "P2",
            }
        )

    # 2. Find long functions via complexity analysis
    for py_file in base_path.rglob("*.py"):
        if any(skip in py_file.parts for skip in SKIP_DIRS):
            continue

        complexity = _scan_complexity(str(py_file))
        if complexity and complexity.get("long_functions"):
            for func_name, length in complexity["long_functions"]:
                opportunities.append(
                    {
                        "type": "long_function",
                        "file": str(py_file.relative_to(base_path)),
                        "line": None,
                        "description": f"Function '{func_name}' is {length} lines (>50 line threshold)",
                        "priority": "P2" if length > 100 else "P3",
                    }
                )

    # 3. Find untested files
    untested = _find_untested(codebase_path)
    for item in untested:
        opportunities.append(
            {
                "type": item["type"],
                "file": item["file"],
                "line": None,
                "description": item["description"],
                "priority": "P2",
            }
        )

    # 4. Basic circular import detection (import graph analysis)
    # Scan for files that import each other
    import_graph: dict[str, set[str]] = {}

    for py_file in base_path.rglob("*.py"):
        if any(skip in py_file.parts for skip in SKIP_DIRS):
            continue

        try:
            content = py_file.read_text(errors="ignore")
            tree = ast.parse(content)

            imports = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    if node.module:
                        imports.add(node.module)

            rel_path = str(py_file.relative_to(base_path))
            import_graph[rel_path] = imports
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue

    # Detect simple circular imports (A imports B, B imports A)
    checked = set()
    for file_a, imports_a in import_graph.items():
        for imported_module in imports_a:
            # Convert module path to file path
            module_as_path = imported_module.replace(".", "/") + ".py"

            for file_b in import_graph:
                if module_as_path in file_b:
                    imports_b = import_graph[file_b]
                    # Check if B imports A
                    file_a_as_module = file_a.replace("/", ".").replace(".py", "")

                    if file_a_as_module in imports_b:
                        pair = tuple(sorted([file_a, file_b]))
                        if pair not in checked:
                            checked.add(pair)
                            opportunities.append(
                                {
                                    "type": "circular_import",
                                    "file": file_a,
                                    "line": None,
                                    "description": f"Potential circular import with {file_b}",
                                    "priority": "P1",
                                }
                            )

    # Sort by priority
    priority_order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    opportunities.sort(key=lambda x: priority_order.get(x["priority"], 4))

    return opportunities


# =============================================================================
# Module-Level Functions
# =============================================================================


def _get_project_paths() -> list[Path]:
    """Get project paths from Control Tower registry."""
    try:
        try:
            from controltower.projects import ProjectRegistry
        except ImportError:
            controltower_path = Path(__file__).parent.parent / "controltower"
            if str(controltower_path) not in sys.path:
                sys.path.insert(0, str(controltower_path))
            from projects import ProjectRegistry

        registry = ProjectRegistry()
        return [Path(p.path) for p in registry.list() if Path(p.path).exists()]
    except ImportError:
        return []


def discover(
    project: Optional[str] = None,
    incremental: bool = False,
    create_beads: bool = False,
) -> list[Improvement]:
    """
    Discover improvements (module-level convenience function).

    Args:
        project: Specific project name (optional)
        incremental: Only scan changed files
        create_beads: Create bead issues for findings

    Returns:
        List of improvements
    """
    engine = DiscoveryEngine()

    if project:
        project_paths = [p for p in _get_project_paths() if p.name == project]
    else:
        project_paths = _get_project_paths()

    return engine.discover(
        project_paths=project_paths,
        incremental=incremental,
        create_beads=create_beads,
    )


# =============================================================================
# CLI
# =============================================================================


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Lab Discovery - Optimized improvement scanning",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command")

    # discover command
    discover_parser = subparsers.add_parser("discover", help="Discover improvements")
    discover_parser.add_argument("--project", "-p", help="Specific project")
    discover_parser.add_argument(
        "--incremental", "-i", action="store_true", help="Incremental scan"
    )
    discover_parser.add_argument(
        "--create-beads", action="store_true", help="Create beads from discoveries"
    )
    discover_parser.add_argument("--json", "-j", action="store_true", help="JSON output")

    # summary command
    subparsers.add_parser("summary", help="Show discovery summary")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    if args.command == "discover":
        improvements = discover(
            project=args.project,
            incremental=args.incremental,
            create_beads=args.create_beads,
        )

        if args.json:
            print(json.dumps([i.to_dict() for i in improvements], indent=2))
        else:
            if not improvements:
                print("No improvements found.")
            else:
                print(f"\nDiscovered {len(improvements)} improvements:\n")
                for imp in improvements[:20]:
                    print(f"  [{imp.severity}] {imp.project}: {imp.title}")
                    if imp.file_path:
                        print(f"       {imp.file_path}:{imp.line_number or ''}")
                if len(improvements) > 20:
                    print(f"\n  ... and {len(improvements) - 20} more")

    elif args.command == "summary":
        improvements = discover()
        by_severity: dict[str, int] = {}
        by_type: dict[str, int] = {}

        for imp in improvements:
            by_severity[imp.severity] = by_severity.get(imp.severity, 0) + 1
            by_type[imp.improvement_type.value] = by_type.get(imp.improvement_type.value, 0) + 1

        print(f"\nTotal: {len(improvements)}\n")
        print("By Severity:")
        for sev in ["P0", "P1", "P2", "P3"]:
            if sev in by_severity:
                print(f"  {sev}: {by_severity[sev]}")
        print("\nBy Type:")
        for t, count in sorted(by_type.items(), key=lambda x: -x[1]):
            print(f"  {t}: {count}")


if __name__ == "__main__":
    main()
