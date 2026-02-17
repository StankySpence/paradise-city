#!/usr/bin/env python3
"""
Paradise City Project Health Dashboard

Monitors the health of all projects in the Paradise City ecosystem.
Tracks git status, test status, uncommitted changes, last commit dates, and open issues.
"""

import os
import subprocess
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Optional, List, Dict, Any
from enum import Enum
import fnmatch


class HealthStatus(Enum):
    """Health status levels with color coding"""
    HEALTHY = "healthy"      # Green - all good
    WARNING = "warning"      # Yellow - needs attention
    CRITICAL = "critical"    # Red - immediate action needed
    UNKNOWN = "unknown"      # Gray - couldn't determine


@dataclass
class ProjectHealth:
    """Health metrics for a single project"""
    name: str
    path: str
    status: HealthStatus = None
    git_branch: Optional[str] = None
    git_clean: bool = True
    uncommitted_changes: int = 0
    untracked_files: int = 0
    last_commit_date: Optional[str] = None
    last_commit_message: Optional[str] = None
    days_since_commit: Optional[int] = None
    has_tests: bool = False
    test_status: Optional[str] = None  # "pass", "fail", "error", "skipped"
    test_coverage: Optional[float] = None
    open_issues: Optional[int] = None
    health_score: int = 100
    alerts: List[str] = None
    
    def __post_init__(self):
        if self.alerts is None:
            self.alerts = []
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        data = asdict(self)
        data['status'] = self.status.value if self.status else "unknown"
        return data


class ProjectHealthMonitor:
    """Monitor health of multiple projects"""
    
    DEFAULT_PROJECTS = [
        ("paradise-city", "~/DEV/paradise-city"),
        ("straincellar", "~/DEV/straincellar"),
        ("abledumb", "~/DEV/abledumb"),
        ("vitruvian-engine-sandbox", "~/DEV/vitruvian-engine-sandbox"),
        ("borussia-minerals", "~/DEV/borussia-minerals"),
        ("gus-runner", "~/DEV/gus-runner"),
        ("math-research", "~/DEV/math-research"),
    ]
    
    def __init__(self, projects: Optional[List[tuple]] = None):
        self.projects = projects or self.DEFAULT_PROJECTS
        self.results: List[ProjectHealth] = []
        self.github_cli_available = self._check_github_cli()
        
    def _check_github_cli(self) -> bool:
        """Check if GitHub CLI is available"""
        try:
            result = subprocess.run(
                ["gh", "--version"],
                capture_output=True,
                timeout=5
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return False
    
    def _run_git_command(self, project_path: str, *args) -> tuple:
        """Run a git command and return (stdout, stderr, returncode)"""
        try:
            result = subprocess.run(
                ["git", "-C", project_path] + list(args),
                capture_output=True,
                text=True,
                timeout=30
            )
            return result.stdout.strip(), result.stderr.strip(), result.returncode
        except subprocess.TimeoutExpired:
            return "", "Command timed out", 1
        except Exception as e:
            return "", str(e), 1
    
    def _get_git_branch(self, project_path: str) -> Optional[str]:
        """Get current git branch"""
        stdout, _, code = self._run_git_command(project_path, "branch", "--show-current")
        return stdout if code == 0 else None
    
    def _get_git_status(self, project_path: str) -> tuple:
        """Get git status: (is_clean, uncommitted_count, untracked_count)"""
        stdout, _, code = self._run_git_command(
            project_path, "status", "--porcelain", "--branch"
        )
        
        if code != 0:
            return False, 0, 0
        
        lines = [l for l in stdout.split('\n') if l.strip()]
        
        # Filter out the branch line
        file_lines = [l for l in lines if not l.startswith('##')]
        
        uncommitted = len([l for l in file_lines if not l.startswith('??')])
        untracked = len([l for l in file_lines if l.startswith('??')])
        
        return len(file_lines) == 0, uncommitted, untracked
    
    def _get_last_commit(self, project_path: str) -> tuple:
        """Get last commit info: (date_iso, message, days_ago)"""
        stdout, _, code = self._run_git_command(
            project_path, "log", "-1", "--format=%aI|%s"
        )
        
        if code != 0 or not stdout:
            return None, None, None
        
        try:
            parts = stdout.split('|', 1)
            date_str = parts[0]
            message = parts[1] if len(parts) > 1 else ""
            
            commit_date = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
            days_ago = (datetime.now(commit_date.tzinfo) - commit_date).days
            
            return date_str, message, days_ago
        except Exception:
            return None, None, None
    
    def _check_test_files(self, project_path: str) -> bool:
        """Check if project has test files"""
        test_patterns = [
            "test_*.py", "*_test.py", "tests.py",
            "*.spec.js", "*.test.js",
            "*.spec.ts", "*.test.ts",
            "*_test.go", "*_spec.rb",
        ]
        
        test_dirs = ["tests", "test", "__tests__", "spec"]
        
        for root, dirs, files in os.walk(project_path):
            # Skip hidden directories and common non-test dirs
            dirs[:] = [d for d in dirs if not d.startswith('.') and 
                      d not in ['node_modules', 'venv', '.venv', '__pycache__', 'dist', 'build']]
            
            # Check for test directories
            if any(test_dir in dirs for test_dir in test_dirs):
                return True
            
            # Check for test files
            for pattern in test_patterns:
                if any(fnmatch.fnmatch(f, pattern) for f in files):
                    return True
        
        return False
    
    def _run_tests(self, project_path: str) -> tuple:
        """Run project tests and return (status, coverage)"""
        # Check for package.json first to see if there's a test script
        pkg_json = os.path.join(project_path, "package.json")
        if os.path.exists(pkg_json):
            try:
                with open(pkg_json) as f:
                    pkg = json.load(f)
                # Only run if there's an actual test script that's not the default
                scripts = pkg.get("scripts", {})
                if "test" not in scripts or scripts.get("test") in ["echo \"Error: no test specified\" && exit 1", "exit 0"]:
                    return "no-tests", None
            except Exception:
                pass
        
        # Look for common test commands
        test_commands = []
        
        # Check for package.json (Node.js)
        if os.path.exists(pkg_json):
            test_commands.append(["npm", "test", "--", "--passWithNoTests"])
        
        # Check for requirements.txt or pyproject.toml (Python)
        if os.path.exists(os.path.join(project_path, "requirements.txt")) or \
           os.path.exists(os.path.join(project_path, "pyproject.toml")) or \
           os.path.exists(os.path.join(project_path, "setup.py")):
            test_commands.append(["python", "-m", "pytest", "-x", "-q"])
        
        # Check for Cargo.toml (Rust)
        if os.path.exists(os.path.join(project_path, "Cargo.toml")):
            test_commands.append(["cargo", "test", "--", "--test-threads=1"])
        
        # Check for go.mod (Go)
        if os.path.exists(os.path.join(project_path, "go.mod")):
            test_commands.append(["go", "test", "-short", "./..."])
        
        # Try each test command with short timeout
        for cmd in test_commands:
            try:
                result = subprocess.run(
                    cmd,
                    cwd=project_path,
                    capture_output=True,
                    text=True,
                    timeout=10  # Short timeout for quick check
                )
                
                if result.returncode == 0:
                    return "pass", None
                else:
                    return "fail", None
            except subprocess.TimeoutExpired:
                return "timeout", None
            except (FileNotFoundError, Exception):
                continue
        
        return "no-tests", None
    
    def _get_open_issues(self, project_path: str) -> Optional[int]:
        """Get number of open issues using GitHub CLI"""
        if not self.github_cli_available:
            return None
        
        try:
            result = subprocess.run(
                ["gh", "issue", "list", "--json", "number", "--limit", "100"],
                cwd=project_path,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                issues = json.loads(result.stdout)
                return len(issues)
        except Exception:
            pass
        
        return None
    
    def _calculate_health_score(self, health: ProjectHealth) -> int:
        """Calculate overall health score (0-100)"""
        score = 100
        
        # Deduct for uncommitted changes
        if health.uncommitted_changes > 0:
            score -= min(20, health.uncommitted_changes * 5)
        
        # Deduct for untracked files
        if health.untracked_files > 0:
            score -= min(10, health.untracked_files * 2)
        
        # Deduct for stale commits
        if health.days_since_commit is not None:
            if health.days_since_commit > 30:
                score -= 20
            elif health.days_since_commit > 14:
                score -= 10
            elif health.days_since_commit > 7:
                score -= 5
        
        # Deduct for failing tests
        if health.test_status == "fail":
            score -= 30
        elif health.test_status == "error":
            score -= 20
        
        # Deduct for open issues
        if health.open_issues and health.open_issues > 10:
            score -= min(15, health.open_issues)
        
        return max(0, score)
    
    def _determine_status(self, health: ProjectHealth) -> HealthStatus:
        """Determine overall health status"""
        if health.health_score >= 80:
            return HealthStatus.HEALTHY
        elif health.health_score >= 50:
            return HealthStatus.WARNING
        else:
            return HealthStatus.CRITICAL
    
    def _generate_alerts(self, health: ProjectHealth) -> List[str]:
        """Generate alerts for the project"""
        alerts = []
        
        if health.uncommitted_changes > 5:
            alerts.append(f"{health.uncommitted_changes} uncommitted changes")
        elif health.uncommitted_changes > 0:
            alerts.append(f"{health.uncommitted_changes} uncommitted change(s)")
        
        if health.untracked_files > 10:
            alerts.append(f"{health.untracked_files} untracked files")
        
        if health.days_since_commit is not None:
            if health.days_since_commit > 30:
                alerts.append(f"Last commit {health.days_since_commit} days ago")
            elif health.days_since_commit > 14:
                alerts.append(f"Stale: {health.days_since_commit} days since commit")
        
        if health.test_status == "fail":
            alerts.append("Tests failing")
        elif health.test_status == "error":
            alerts.append("Test execution error")
        
        if health.open_issues and health.open_issues > 20:
            alerts.append(f"{health.open_issues} open issues")
        
        return alerts
    
    def check_project(self, name: str, path: str) -> ProjectHealth:
        """Check health of a single project"""
        expanded_path = os.path.expanduser(path)
        
        # Check if path exists
        if not os.path.exists(expanded_path):
            health = ProjectHealth(
                name=name,
                path=path,
                status=HealthStatus.UNKNOWN,
                alerts=["Project path not found"]
            )
            health.health_score = 0
            return health
        
        # Check if it's a git repo
        git_dir = os.path.join(expanded_path, ".git")
        is_git_repo = os.path.exists(git_dir)
        
        health = ProjectHealth(name=name, path=path)
        
        if is_git_repo:
            health.git_branch = self._get_git_branch(expanded_path)
            health.git_clean, health.uncommitted_changes, health.untracked_files = \
                self._get_git_status(expanded_path)
            health.last_commit_date, health.last_commit_message, health.days_since_commit = \
                self._get_last_commit(expanded_path)
        
        # Check for tests
        health.has_tests = self._check_test_files(expanded_path)
        
        # Run tests if they exist
        if health.has_tests:
            health.test_status, health.test_coverage = self._run_tests(expanded_path)
        
        # Get open issues
        health.open_issues = self._get_open_issues(expanded_path)
        
        # Calculate health score and status
        health.health_score = self._calculate_health_score(health)
        health.status = self._determine_status(health)
        health.alerts = self._generate_alerts(health)
        
        return health
    
    def check_all(self) -> List[ProjectHealth]:
        """Check health of all projects"""
        self.results = []
        for name, path in self.projects:
            health = self.check_project(name, path)
            self.results.append(health)
        return self.results
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary statistics"""
        if not self.results:
            self.check_all()
        
        total = len(self.results)
        healthy = sum(1 for r in self.results if r.status == HealthStatus.HEALTHY)
        warning = sum(1 for r in self.results if r.status == HealthStatus.WARNING)
        critical = sum(1 for r in self.results if r.status == HealthStatus.CRITICAL)
        unknown = sum(1 for r in self.results if r.status == HealthStatus.UNKNOWN)
        
        avg_health = sum(r.health_score for r in self.results) / total if total > 0 else 0
        
        total_uncommitted = sum(r.uncommitted_changes for r in self.results)
        total_untracked = sum(r.untracked_files for r in self.results)
        total_issues = sum(r.open_issues or 0 for r in self.results)
        
        return {
            "total_projects": total,
            "healthy": healthy,
            "warning": warning,
            "critical": critical,
            "unknown": unknown,
            "average_health_score": round(avg_health, 1),
            "total_uncommitted_changes": total_uncommitted,
            "total_untracked_files": total_untracked,
            "total_open_issues": total_issues,
            "timestamp": datetime.now().isoformat(),
        }
    
    def get_unhealthy_projects(self) -> List[ProjectHealth]:
        """Get list of unhealthy projects (warning or critical)"""
        if not self.results:
            self.check_all()
        return [r for r in self.results if r.status in (HealthStatus.WARNING, HealthStatus.CRITICAL)]
    
    def save_snapshot(self, log_dir: str = "~/DEV/paradise-city/logs/health") -> str:
        """Save health snapshot to log file"""
        expanded_dir = os.path.expanduser(log_dir)
        os.makedirs(expanded_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"health_snapshot_{timestamp}.json"
        filepath = os.path.join(expanded_dir, filename)
        
        data = {
            "timestamp": datetime.now().isoformat(),
            "summary": self.get_summary(),
            "projects": [r.to_dict() for r in self.results]
        }
        
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
        
        return filepath
    
    def load_trend(self, days: int = 7, log_dir: str = "~/DEV/paradise-city/logs/health") -> List[Dict]:
        """Load health trend data from recent snapshots"""
        expanded_dir = os.path.expanduser(log_dir)
        
        if not os.path.exists(expanded_dir):
            return []
        
        cutoff = datetime.now() - timedelta(days=days)
        snapshots = []
        
        for filename in sorted(os.listdir(expanded_dir)):
            if filename.startswith("health_snapshot_") and filename.endswith(".json"):
                filepath = os.path.join(expanded_dir, filename)
                try:
                    with open(filepath, 'r') as f:
                        data = json.load(f)
                    
                    snapshot_time = datetime.fromisoformat(data.get('timestamp', ''))
                    if snapshot_time >= cutoff:
                        snapshots.append({
                            "timestamp": data['timestamp'],
                            "average_health": data['summary']['average_health_score'],
                            "healthy_count": data['summary']['healthy'],
                            "critical_count": data['summary']['critical'],
                        })
                except Exception:
                    continue
        
        return snapshots


def format_status(status: HealthStatus) -> str:
    """Format status with ANSI colors"""
    if status is None:
        return "\033[37mUNKNOWN\033[0m"
    colors = {
        HealthStatus.HEALTHY: "\033[32m",    # Green
        HealthStatus.WARNING: "\033[33m",    # Yellow
        HealthStatus.CRITICAL: "\033[31m",   # Red
        HealthStatus.UNKNOWN: "\033[37m",    # Gray
    }
    reset = "\033[0m"
    return f"{colors.get(status, '')}{status.value.upper()}{reset}"


def print_health_table(results: List[ProjectHealth], summary: Dict[str, Any]):
    """Print formatted health table to console"""
    # Print summary
    print("\n" + "=" * 80)
    print("🏙️  PARADISE CITY PROJECT HEALTH DASHBOARD")
    print("=" * 80)
    print(f"\n📊 Summary ({summary['timestamp'][:10]})")
    print(f"   Total Projects: {summary['total_projects']}")
    print(f"   🟢 Healthy:     {summary['healthy']}")
    print(f"   🟡 Warning:     {summary['warning']}")
    print(f"   🔴 Critical:    {summary['critical']}")
    print(f"   ⚪ Unknown:     {summary['unknown']}")
    print(f"   📈 Avg Health:  {summary['average_health_score']}%")
    
    if summary['total_uncommitted_changes'] > 0:
        print(f"   📝 Uncommitted: {summary['total_uncommitted_changes']} changes")
    if summary['total_untracked_files'] > 0:
        print(f"   📁 Untracked:   {summary['total_untracked_files']} files")
    if summary['total_open_issues'] > 0:
        print(f"   🐛 Open Issues: {summary['total_open_issues']}")
    
    print("\n" + "-" * 80)
    print(f"{'Project':<25} {'Status':<12} {'Health':<8} {'Branch':<15} {'Tests':<8} {'Issues':<8}")
    print("-" * 80)
    
    for health in results:
        status_str = format_status(health.status)
        branch = health.git_branch or "N/A"
        branch = branch[:14] if len(branch) > 14 else branch
        tests = health.test_status or "N/A"
        tests = "✓" if tests == "pass" else "✗" if tests == "fail" else tests
        issues = str(health.open_issues) if health.open_issues is not None else "N/A"
        
        print(f"{health.name:<25} {status_str:<20} {health.health_score:>3}%     {branch:<15} {tests:<8} {issues:<8}")
        
        # Print alerts if any
        if health.alerts:
            for alert in health.alerts:
                print(f"   ⚠️  {alert}")
    
    print("-" * 80)
    print()


if __name__ == "__main__":
    monitor = ProjectHealthMonitor()
    results = monitor.check_all()
    summary = monitor.get_summary()
    print_health_table(results, summary)
    
    # Save snapshot
    snapshot_path = monitor.save_snapshot()
    print(f"💾 Snapshot saved: {snapshot_path}")
