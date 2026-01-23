"""
Kitchen Protocol - Restaurant Detector

Detects project type ("cuisine") and maps to kitchen workflow.

Cuisine Mapping:
- nextjs/react → Asian Fusion (modern, full-stack)
- python/fastapi → Italian (backend-focused, hearty)
- rust → French (precise, efficient)
- node/express → American (versatile)
- monorepo → Fusion (multi-cuisine)
"""

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class Restaurant:
    """A project (restaurant) profile."""
    path: str
    name: str
    cuisine: str  # Tech stack type
    framework: Optional[str] = None
    package_manager: Optional[str] = None
    has_tests: bool = False
    has_ci: bool = False
    has_docker: bool = False
    stations_available: list[str] = None

    def __post_init__(self):
        if self.stations_available is None:
            self.stations_available = self._detect_stations()

    def _detect_stations(self) -> list[str]:
        stations = ["grill"]  # Always have main implementation
        if self.has_tests:
            stations.append("dishwasher")
        if self.has_ci:
            stations.append("garde_manger")
        return stations


CUISINE_MAP = {
    "nextjs": "Asian Fusion",
    "nextjs-app-router": "Asian Fusion",
    "nextjs-pages-router": "Asian Fusion",
    "react": "Mexican",
    "vue": "Korean",
    "python": "Italian",
    "fastapi": "Italian",
    "django": "Italian",
    "flask": "Italian",
    "rust": "French",
    "node": "American",
    "express": "American",
    "monorepo": "Fusion",
}

PACKAGE_MANAGERS = {
    "pnpm-lock.yaml": "pnpm",
    "yarn.lock": "yarn",
    "package-lock.json": "npm",
    "bun.lockb": "bun",
    "uv.lock": "uv",
    "Cargo.lock": "cargo",
}


def detect_restaurant(project_path: str) -> Restaurant:
    """
    Detect project type and return Restaurant profile.
    
    Args:
        project_path: Path to the project directory
        
    Returns:
        Restaurant profile with cuisine and available stations
    """
    path = Path(project_path)
    name = path.name
    cuisine = "unknown"
    framework = None
    package_manager = None
    has_tests = False
    has_ci = False
    has_docker = False

    # Check for Docker
    has_docker = (
        (path / "Dockerfile").exists() or
        (path / "docker-compose.yml").exists() or
        (path / "docker-compose.yaml").exists()
    )

    # Check for CI
    has_ci = (
        (path / ".github" / "workflows").exists() or
        (path / ".gitlab-ci.yml").exists() or
        (path / ".circleci").exists()
    )

    # Check for tests
    has_tests = (
        (path / "tests").exists() or
        (path / "test").exists() or
        (path / "__tests__").exists() or
        (path / "spec").exists()
    )

    # Detect package manager
    for lockfile, pm in PACKAGE_MANAGERS.items():
        if (path / lockfile).exists():
            package_manager = pm
            break

    # Rust project
    if (path / "Cargo.toml").exists():
        cuisine = "French"
        framework = "rust"
        package_manager = "cargo"
        return Restaurant(
            path=str(path),
            name=name,
            cuisine=cuisine,
            framework=framework,
            package_manager=package_manager,
            has_tests=has_tests,
            has_ci=has_ci,
            has_docker=has_docker,
        )

    # Python project
    if (path / "pyproject.toml").exists() or (path / "requirements.txt").exists():
        cuisine = "Italian"
        package_manager = package_manager or "uv"
        
        # Detect framework
        pyproject = path / "pyproject.toml"
        requirements = path / "requirements.txt"
        
        content = ""
        if pyproject.exists():
            content = pyproject.read_text()
        elif requirements.exists():
            content = requirements.read_text()
            
        if "fastapi" in content:
            framework = "fastapi"
        elif "django" in content:
            framework = "django"
        elif "flask" in content:
            framework = "flask"
        else:
            framework = "python"
            
        return Restaurant(
            path=str(path),
            name=name,
            cuisine=cuisine,
            framework=framework,
            package_manager=package_manager,
            has_tests=has_tests,
            has_ci=has_ci,
            has_docker=has_docker,
        )

    # Node.js/JavaScript projects
    if (path / "package.json").exists():
        try:
            pkg = json.loads((path / "package.json").read_text())
            deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
            
            # Check for monorepo
            is_monorepo = (
                (path / "pnpm-workspace.yaml").exists() or
                (path / "lerna.json").exists() or
                (path / "nx.json").exists() or
                pkg.get("workspaces") is not None
            )
            
            if is_monorepo:
                cuisine = "Fusion"
                framework = "monorepo"
            elif "next" in deps:
                cuisine = "Asian Fusion"
                # Check for app router vs pages router
                if (path / "app").exists() or (path / "src" / "app").exists():
                    framework = "nextjs-app-router"
                else:
                    framework = "nextjs-pages-router"
            elif "react" in deps:
                cuisine = "Mexican"
                framework = "react"
            elif "vue" in deps:
                cuisine = "Korean"
                framework = "vue"
            elif "express" in deps:
                cuisine = "American"
                framework = "express"
            else:
                cuisine = "American"
                framework = "node"
                
            package_manager = package_manager or "pnpm"
            
            # Check for test script
            if pkg.get("scripts", {}).get("test"):
                has_tests = True
                
        except (json.JSONDecodeError, IOError):
            cuisine = "American"
            framework = "node"
            
        return Restaurant(
            path=str(path),
            name=name,
            cuisine=cuisine,
            framework=framework,
            package_manager=package_manager,
            has_tests=has_tests,
            has_ci=has_ci,
            has_docker=has_docker,
        )

    # Unknown project
    return Restaurant(
        path=str(path),
        name=name,
        cuisine="unknown",
        has_tests=has_tests,
        has_ci=has_ci,
        has_docker=has_docker,
    )


def get_test_command(restaurant: Restaurant) -> str:
    """Get the appropriate test command for a restaurant."""
    if restaurant.cuisine == "French":
        return "cargo test"
    if restaurant.cuisine == "Italian":
        return "uv run pytest"
    if restaurant.package_manager:
        return f"{restaurant.package_manager} test"
    return "npm test"


def get_lint_command(restaurant: Restaurant) -> str:
    """Get the appropriate lint command for a restaurant."""
    if restaurant.cuisine == "French":
        return "cargo clippy"
    if restaurant.cuisine == "Italian":
        return "uv run ruff check ."
    if restaurant.package_manager:
        return f"{restaurant.package_manager} lint"
    return "npm run lint"


if __name__ == "__main__":
    import sys
    
    path = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    restaurant = detect_restaurant(path)
    
    print(f"Restaurant: {restaurant.name}")
    print(f"Cuisine: {restaurant.cuisine}")
    print(f"Framework: {restaurant.framework}")
    print(f"Package Manager: {restaurant.package_manager}")
    print(f"Stations: {restaurant.stations_available}")
    print(f"Test Command: {get_test_command(restaurant)}")
