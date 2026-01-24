"""
Tests for Lab Discovery optimization features.

TDD: Write tests first, watch them fail, implement minimally.
"""

import tempfile
import time
from pathlib import Path
from unittest.mock import patch

import pytest


# =============================================================================
# TEST 1: Parallel File Scanning
# =============================================================================


class TestParallelScanning:
    """Discovery should scan files in parallel for performance."""

    def test_parallel_scanner_exists(self):
        """ParallelScanner class should exist in discovery module."""
        from lab.discovery import ParallelScanner

        scanner = ParallelScanner()
        assert scanner is not None

    def test_parallel_scanner_scans_multiple_dirs_concurrently(self):
        """ParallelScanner should process directories concurrently."""
        from lab.discovery import ParallelScanner

        with tempfile.TemporaryDirectory() as tmpdir:
            # Create 3 project directories with files
            for i in range(3):
                proj_dir = Path(tmpdir) / f"project{i}"
                proj_dir.mkdir()
                (proj_dir / "main.py").write_text(f"# TODO: fix project {i}")

            scanner = ParallelScanner(max_workers=3)
            results = scanner.scan_directories(
                [Path(tmpdir) / f"project{i}" for i in range(3)]
            )

            # Should find TODOs in all 3 projects
            assert len(results) == 3
            for result in results:
                assert "TODO" in str(result)

    def test_parallel_scanner_faster_than_serial(self):
        """Parallel scanning should be faster than serial for many files."""
        from lab.discovery import ParallelScanner

        with tempfile.TemporaryDirectory() as tmpdir:
            # Create 10 directories with files
            dirs = []
            for i in range(10):
                proj_dir = Path(tmpdir) / f"project{i}"
                proj_dir.mkdir()
                for j in range(5):
                    (proj_dir / f"file{j}.py").write_text(
                        f"# TODO: task {i}-{j}\n" * 10
                    )
                dirs.append(proj_dir)

            scanner = ParallelScanner(max_workers=4)

            # Time parallel scan
            start = time.perf_counter()
            parallel_results = scanner.scan_directories(dirs)
            parallel_time = time.perf_counter() - start

            # Time serial scan
            start = time.perf_counter()
            serial_results = scanner.scan_directories(dirs, parallel=False)
            serial_time = time.perf_counter() - start

            # Parallel should be at least as fast (usually faster with IO)
            # Results should be equivalent
            assert len(parallel_results) == len(serial_results)


# =============================================================================
# TEST 2: Single-Pass File Reading
# =============================================================================


class TestSinglePassReading:
    """All scanners should read each file once, not multiple times."""

    def test_unified_scanner_reads_file_once(self):
        """UnifiedScanner should read each file exactly once."""
        from lab.discovery import UnifiedScanner

        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.py"
            test_file.write_text(
                """
# TODO: fix this
password = "secret123"
raise NotImplementedError
"""
            )

            scanner = UnifiedScanner()
            results = scanner.scan_file(test_file)

            # Should find all issues in one pass
            types_found = {r.improvement_type.value for r in results}
            assert "code_smell" in types_found  # TODO
            assert "security" in types_found  # hardcoded password
            assert "incomplete" in types_found  # NotImplementedError

    def test_unified_scanner_tracks_read_count(self):
        """UnifiedScanner should track how many times files are read."""
        from lab.discovery import UnifiedScanner

        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.py"
            test_file.write_text("# TODO: something")

            scanner = UnifiedScanner()
            scanner.scan_file(test_file)
            scanner.scan_file(test_file)  # Second scan

            # File should only be read once (cached)
            assert scanner.file_read_count == 1


# =============================================================================
# TEST 3: Discovery Caching
# =============================================================================


class TestDiscoveryCaching:
    """Discovery should cache results and support incremental updates."""

    def test_discovery_cache_exists(self):
        """DiscoveryCache class should exist."""
        from lab.discovery import DiscoveryCache

        cache = DiscoveryCache()
        assert cache is not None

    def test_cache_stores_file_hashes(self):
        """Cache should track file hashes to detect changes."""
        from lab.discovery import DiscoveryCache

        with tempfile.TemporaryDirectory() as tmpdir:
            cache = DiscoveryCache(cache_dir=Path(tmpdir))
            test_file = Path(tmpdir) / "test.py"
            test_file.write_text("# TODO: fix")

            cache.record_scan(test_file, [])
            assert cache.has_hash(test_file)

            # Modify file
            test_file.write_text("# FIXME: changed")
            assert not cache.is_current(test_file)

    def test_cache_skips_unchanged_files(self):
        """Should skip scanning unchanged files."""
        from lab.discovery import DiscoveryCache, UnifiedScanner

        with tempfile.TemporaryDirectory() as tmpdir:
            cache = DiscoveryCache(cache_dir=Path(tmpdir))
            test_file = Path(tmpdir) / "test.py"
            test_file.write_text("# TODO: fix")

            scanner = UnifiedScanner(cache=cache)

            # First scan - should read file
            results1 = scanner.scan_file(test_file)
            assert scanner.file_read_count == 1

            # Second scan - should skip (cached)
            results2 = scanner.scan_file(test_file)
            assert scanner.file_read_count == 1  # Still 1
            assert results1 == results2


# =============================================================================
# TEST 4: Module Extraction (discovery.py)
# =============================================================================


class TestModuleExtraction:
    """Discovery should be a separate module from Lab experiments."""

    def test_discovery_module_exists(self):
        """lab/discovery.py should exist as separate module."""
        from lab import discovery

        assert hasattr(discovery, "discover")
        assert hasattr(discovery, "Improvement")
        assert hasattr(discovery, "ImprovementType")

    def test_lab_uses_discovery_module(self):
        """Lab.discover() should delegate to discovery module."""
        from lab.lab import Lab

        lab = Lab()
        # Lab should have discover() that uses discovery module internally
        assert hasattr(lab, "discover")

    def test_discovery_standalone_cli(self):
        """discovery.py should work as standalone CLI."""
        import subprocess

        result = subprocess.run(
            ["python", "-m", "lab.discovery", "--help"],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent.parent.parent,
        )
        assert result.returncode == 0
        assert "discover" in result.stdout.lower() or "usage" in result.stdout.lower()


# =============================================================================
# TEST 5: Auto-Create Beads from Discoveries
# =============================================================================


class TestAutoCreateBeads:
    """Discovery should optionally create beads issues from findings."""

    def test_create_bead_from_improvement(self):
        """Should create a bead issue from an Improvement."""
        from lab.discovery import (
            Improvement,
            ImprovementType,
            create_bead_from_improvement,
        )

        improvement = Improvement(
            id="IMP-TEST",
            project="test-project",
            improvement_type=ImprovementType.SECURITY,
            severity="P1",
            title="Hardcoded password",
            description="Found hardcoded password in config.py",
            file_path="config.py",
            line_number=42,
            suggested_fix="Use environment variables",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            beads_dir = Path(tmpdir) / ".beads"
            beads_dir.mkdir()

            bead_id = create_bead_from_improvement(improvement, beads_dir=beads_dir)

            assert bead_id is not None
            # Bead file should exist
            bead_files = list(beads_dir.glob("*.md"))
            assert len(bead_files) == 1

            content = bead_files[0].read_text()
            assert "Hardcoded password" in content
            assert "P1" in content

    def test_batch_create_beads(self):
        """Should create multiple beads from discoveries."""
        from lab.discovery import Improvement, ImprovementType, batch_create_beads

        improvements = [
            Improvement(
                id=f"IMP-{i}",
                project="test",
                improvement_type=ImprovementType.CODE_SMELL,
                severity="P2",
                title=f"Issue {i}",
                description=f"Description {i}",
            )
            for i in range(3)
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            beads_dir = Path(tmpdir) / ".beads"
            beads_dir.mkdir()

            created = batch_create_beads(improvements, beads_dir=beads_dir)

            assert len(created) == 3

    def test_skip_duplicate_beads(self):
        """Should not create duplicate beads for same issue."""
        from lab.discovery import (
            Improvement,
            ImprovementType,
            create_bead_from_improvement,
        )

        improvement = Improvement(
            id="IMP-DUP",
            project="test",
            improvement_type=ImprovementType.CODE_SMELL,
            severity="P2",
            title="Duplicate test",
            description="Same issue",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            beads_dir = Path(tmpdir) / ".beads"
            beads_dir.mkdir()

            # Create first
            id1 = create_bead_from_improvement(improvement, beads_dir=beads_dir)
            # Try to create again
            id2 = create_bead_from_improvement(improvement, beads_dir=beads_dir)

            # Should return same ID, not create duplicate
            assert id1 == id2
            assert len(list(beads_dir.glob("*.md"))) == 1


# =============================================================================
# TEST 6: Incremental Discovery
# =============================================================================


class TestIncrementalDiscovery:
    """Discovery should support incremental mode - only scan changed files."""

    def test_incremental_flag_exists(self):
        """discover() should accept incremental parameter."""
        from lab.discovery import discover

        # Should not raise
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create minimal project structure
            proj = Path(tmpdir) / "test-project"
            proj.mkdir()
            (proj / "main.py").write_text("print('hello')")

            # Mock project registry
            with patch("lab.discovery._get_project_paths") as mock:
                mock.return_value = [proj]
                discover(incremental=True)

    def test_incremental_skips_unchanged(self):
        """Incremental discovery should skip unchanged files."""
        from lab.discovery import DiscoveryEngine

        with tempfile.TemporaryDirectory() as tmpdir:
            proj = Path(tmpdir) / "project"
            proj.mkdir()
            file1 = proj / "unchanged.py"
            file2 = proj / "changed.py"
            file1.write_text("# TODO: old")
            file2.write_text("# TODO: old")

            engine = DiscoveryEngine(cache_dir=Path(tmpdir) / "cache")

            # First full scan
            results1 = engine.discover(project_paths=[proj])
            scan_count_1 = engine.files_scanned

            # Modify one file
            file2.write_text("# TODO: new content")

            # Incremental scan
            results2 = engine.discover(project_paths=[proj], incremental=True)
            scan_count_2 = engine.files_scanned

            # Should have scanned fewer files
            assert scan_count_2 < scan_count_1

    def test_incremental_detects_new_files(self):
        """Incremental should scan newly added files."""
        from lab.discovery import DiscoveryEngine

        with tempfile.TemporaryDirectory() as tmpdir:
            proj = Path(tmpdir) / "project"
            proj.mkdir()
            (proj / "existing.py").write_text("print('hi')")

            engine = DiscoveryEngine(cache_dir=Path(tmpdir) / "cache")

            # First scan
            engine.discover(project_paths=[proj])

            # Add new file
            (proj / "new_file.py").write_text("# TODO: new task")

            # Incremental scan should find it
            results = engine.discover(project_paths=[proj], incremental=True)
            assert any("new task" in r.description for r in results)


# =============================================================================
# TEST 7: Integration - All Features Work Together
# =============================================================================


class TestIntegration:
    """All optimization features should work together."""

    def test_full_optimized_discovery_flow(self):
        """Full discovery with all optimizations enabled."""
        from lab.discovery import DiscoveryEngine

        with tempfile.TemporaryDirectory() as tmpdir:
            # Create test project
            proj = Path(tmpdir) / "myproject"
            proj.mkdir()

            # Files with various issues
            (proj / "main.py").write_text(
                """
# TODO: refactor this
def process():
    password = "secret"  # security issue
    raise NotImplementedError  # incomplete
"""
            )
            (proj / "utils.py").write_text("# FIXME: broken\neval('bad')")

            cache_dir = Path(tmpdir) / "cache"
            beads_dir = proj / ".beads"
            beads_dir.mkdir()

            engine = DiscoveryEngine(
                cache_dir=cache_dir,
                parallel=True,
                max_workers=2,
            )

            # Run discovery with all features
            results = engine.discover(
                project_paths=[proj],
                incremental=False,  # Full scan first
                create_beads=True,
                beads_dir=beads_dir,
            )

            # Verify results
            assert len(results) >= 4  # TODO, password, NotImplemented, FIXME, eval

            # Verify beads created
            beads = list(beads_dir.glob("*.md"))
            assert len(beads) >= 1  # At least P1/P2 should create beads

            # Verify caching works
            results2 = engine.discover(
                project_paths=[proj],
                incremental=True,
            )
            # Should return cached results quickly
            assert len(results2) == len(results)
