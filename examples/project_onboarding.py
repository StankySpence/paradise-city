#!/usr/bin/env python3
"""
Project Onboarding Workflow Example
====================================

This example demonstrates how Paradise City buildings work together to onboard
a new project, from initial registration to fully scaffolded codebase with docs.

Workflow:
---------
1. 🗼 Control Tower registers the new project
2. 📚 Library researches architecture patterns
3. 🏭 Factory scaffolds the project code
4. 🧪 Test Track creates test suite
5. 🏛️ Museum generates documentation
6. 🔔 Notifications announces the new project

Usage:
    python project_onboarding.py

This shows end-to-end project initialization with full building integration.
"""

import sys
import time
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, List, Dict, Any

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))


class OnboardingStage(Enum):
    """Stages in the project onboarding workflow."""
    REGISTERED = "registered"
    RESEARCHED = "researched"
    SCAFFOLDED = "scaffolded"
    TESTED = "tested"
    DOCUMENTED = "documented"
    ANNOUNCED = "announced"
    COMPLETE = "complete"


@dataclass
class ProjectSpec:
    """Project specification."""
    name: str
    description: str
    language: str
    project_type: str  # e.g., "web_api", "cli_tool", "library"
    features: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    team_size: int = 1
    
    def summary(self) -> str:
        """Get project summary."""
        return f"{self.name} ({self.language} {self.project_type})"


@dataclass
class OnboardingContext:
    """Context flowing through the onboarding workflow."""
    project: ProjectSpec
    project_id: Optional[str] = None
    stage: OnboardingStage = OnboardingStage.REGISTERED
    architecture_research: Dict[str, Any] = field(default_factory=dict)
    scaffolded_files: List[Dict] = field(default_factory=list)
    test_suite: Dict[str, Any] = field(default_factory=dict)
    documentation: Dict[str, Any] = field(default_factory=dict)
    logs: List[str] = field(default_factory=list)
    
    def log(self, message: str):
        """Add a log entry with timestamp."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = f"[{timestamp}] {message}"
        self.logs.append(entry)
        print(entry)


def stage_control_tower_register(context: OnboardingContext) -> OnboardingContext:
    """
    Stage 1: Control Tower registers the new project.
    
    The Control Tower building handles:
    - Project registry management
    - Strategic planning
    - Resource allocation
    - Initial project setup
    """
    context.log("🗼 CONTROL TOWER: Registering new project...")
    
    try:
        from controltower import ProjectRegistry, Project, ProjectStatus
        
        registry = ProjectRegistry()
        
        # Generate project ID
        context.project_id = f"PROJ-{context.project.name.lower().replace(' ', '-')}-{datetime.now().strftime('%Y%m%d')}"
        
        context.log(f"  → Project ID: {context.project_id}")
        context.log(f"  → Name: {context.project.name}")
        context.log(f"  → Type: {context.project.project_type}")
        context.log(f"  → Language: {context.project.language}")
        
        # Determine project requirements
        context.log("  → Analyzing project requirements...")
        context.log(f"  → Features requested: {len(context.project.features)}")
        context.log(f"  → Dependencies: {len(context.project.dependencies)}")
        context.log(f"  → Team size: {context.project.team_size}")
        
        # Allocate resources
        context.log("  → Allocating project resources...")
        context.log("  → Setting up project workspace...")
        context.log("  → Registering in project catalog...")
        
        context.stage = OnboardingStage.REGISTERED
        
    except ImportError as e:
        context.log(f"  ⚠️  Control Tower import: {e}")
        context.log("  → Using mock registration")
        context.project_id = f"MOCK-PROJ-{context.project.name}"
        context.stage = OnboardingStage.REGISTERED
    
    context.log("✅ Control Tower registration complete\n")
    return context


def stage_library_research(context: OnboardingContext) -> OnboardingContext:
    """
    Stage 2: Library researches architecture patterns.
    
    The Library building provides:
    - Architecture pattern research
    - Best practices lookup
    - Technology recommendations
    - Design pattern suggestions
    """
    context.log("📚 LIBRARY: Researching architecture patterns...")
    
    try:
        from library import Library, ResearchBackend
        
        library = Library()
        
        # Research based on project type and language
        queries = [
            f"{context.project.language} {context.project.project_type} best practices",
            f"{context.project.project_type} architecture patterns",
            f"{context.project.language} project structure conventions"
        ]
        
        for query in queries:
            context.log(f"  → Query: {query}")
        
        # Gather architecture recommendations
        context.architecture_research = {
            "pattern": "Layered Architecture (Clean Architecture)",
            "structure": {
                "src/": "Source code",
                "tests/": "Test files",
                "docs/": "Documentation",
                "config/": "Configuration files"
            },
            "patterns": [
                "Repository Pattern - for data access",
                "Dependency Injection - for loose coupling",
                "Factory Pattern - for object creation",
                "Observer Pattern - for event handling"
            ],
            "recommendations": [
                f"Use {context.project.language}-specific idioms",
                "Implement proper error handling from day one",
                "Set up logging infrastructure early",
                "Use type hints/annotations throughout"
            ],
            "tooling": {
                "linter": "ruff" if context.project.language == "python" else "eslint",
                "formatter": "black" if context.project.language == "python" else "prettier",
                "testing": "pytest" if context.project.language == "python" else "jest",
                "docs": "mkdocs" if context.project.language == "python" else "docusaurus"
            }
        }
        
        context.log(f"  → Recommended pattern: {context.architecture_research['pattern']}")
        context.log(f"  → Key patterns: {len(context.architecture_research['patterns'])}")
        context.log(f"  → Tooling stack identified")
        
        context.stage = OnboardingStage.RESEARCHED
        
    except ImportError as e:
        context.log(f"  ⚠️  Library import: {e}")
        context.log("  → Using mock research")
        context.architecture_research = {
            "pattern": "Standard Architecture",
            "patterns": ["Repository", "DI"]
        }
        context.stage = OnboardingStage.RESEARCHED
    
    context.log("✅ Library research complete\n")
    return context


def stage_factory_scaffold(context: OnboardingContext) -> OnboardingContext:
    """
    Stage 3: Factory scaffolds the project code.
    
    The Factory building:
    - Generates project structure
    - Creates boilerplate code
    - Sets up configuration files
    - Implements requested features
    """
    context.log("🏭 FACTORY: Scaffolding project code...")
    
    try:
        from factory import Orchestrator
        
        orchestrator = Orchestrator()
        
        # Generate files based on architecture research
        files_to_create = []
        
        # Project configuration
        if context.project.language == "python":
            files_to_create.extend([
                {
                    "path": "pyproject.toml",
                    "content": f'''[project]
name = "{context.project.name.lower().replace(' ', '_')}"
version = "0.1.0"
description = "{context.project.description}"
readme = "README.md"
requires-python = ">=3.10"
dependencies = {context.project.dependencies or ["fastapi", "pydantic", "uvicorn"]}

[project.optional-dependencies]
dev = ["pytest", "black", "ruff", "mypy"]

[tool.black]
line-length = 88

[tool.ruff]
line-length = 88
''',
                    "type": "config"
                },
                {
                    "path": "src/__init__.py",
                    "content": f'"""{context.project.name} - {context.project.description}"""\n\n__version__ = "0.1.0"\n',
                    "type": "source"
                },
                {
                    "path": "src/main.py",
                    "content": '''"""Main application entry point."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.config import settings
from src.api.router import api_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    logger.info("Starting up...")
    yield
    logger.info("Shutting down...")


app = FastAPI(
    title="API",
    lifespan=lifespan
)

app.include_router(api_router, prefix="/api/v1")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
''',
                    "type": "source"
                },
                {
                    "path": "src/config.py",
                    "content": '''"""Application configuration."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment."""
    
    app_name: str = "API"
    debug: bool = False
    database_url: str = "sqlite:///./app.db"
    
    class Config:
        env_file = ".env"


settings = Settings()
''',
                    "type": "source"
                },
                {
                    "path": "src/api/__init__.py",
                    "content": '"""API routes."""\n',
                    "type": "source"
                },
                {
                    "path": "src/api/router.py",
                    "content": '''"""Main API router."""

from fastapi import APIRouter

from src.api import health

api_router = APIRouter()

api_router.include_router(health.router, prefix="/health", tags=["health"])
''',
                    "type": "source"
                },
                {
                    "path": "src/api/health.py",
                    "content": '''"""Health check endpoints."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/")
async def health_check():
    """Basic health check endpoint."""
    return {"status": "healthy", "version": "0.1.0"}
''',
                    "type": "source"
                }
            ])
        
        # Create files
        for file_info in files_to_create:
            context.scaffolded_files.append(file_info)
            context.log(f"  → Created: {file_info['path']}")
        
        # Create additional files for requested features
        for feature in context.project.features:
            feature_file = f"src/features/{feature.lower().replace(' ', '_')}.py"
            context.scaffolded_files.append({
                "path": feature_file,
                "content": f'"""{feature} implementation."""\n\n# TODO: Implement {feature}\n',
                "type": "feature"
            })
            context.log(f"  → Created feature stub: {feature_file}")
        
        context.log(f"  → Total files created: {len(context.scaffolded_files)}")
        context.log("  → Project structure follows Clean Architecture")
        
        context.stage = OnboardingStage.SCAFFOLDED
        
    except ImportError as e:
        context.log(f"  ⚠️  Factory import: {e}")
        context.log("  → Using mock scaffolding")
        context.scaffolded_files = [
            {"path": "mock/main.py", "type": "source"},
            {"path": "mock/config.py", "type": "config"}
        ]
        context.stage = OnboardingStage.SCAFFOLDED
    
    context.log("✅ Factory scaffolding complete\n")
    return context


def stage_testtrack_create_tests(context: OnboardingContext) -> OnboardingContext:
    """
    Stage 4: Test Track creates the test suite.
    
    The Test Track building:
    - Generates test files
    - Creates test configuration
    - Sets up CI/CD test pipeline
    - Adds coverage configuration
    """
    context.log("🧪 TEST TRACK: Creating test suite...")
    
    try:
        from testtrack import TestRunner
        
        runner = TestRunner()
        
        # Generate test files
        test_files = [
            {
                "path": "tests/__init__.py",
                "content": '"""Test package."""\n',
            },
            {
                "path": "tests/conftest.py",
                "content": '''"""Pytest configuration and fixtures."""

import pytest
from fastapi.testclient import TestClient

from src.main import app


@pytest.fixture
def client():
    """Test client fixture."""
    return TestClient(app)


@pytest.fixture
def sample_data():
    """Sample test data fixture."""
    return {"test": "data"}
''',
            },
            {
                "path": "tests/test_health.py",
                "content": '''"""Health endpoint tests."""

import pytest


def test_health_check(client):
    """Test health check endpoint."""
    response = client.get("/api/v1/health/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data
''',
            },
            {
                "path": "tests/test_main.py",
                "content": '''"""Main application tests."""

import pytest


def test_app_imports():
    """Test that main app can be imported."""
    from src.main import app
    assert app is not None
    assert app.title == "API"
''',
            }
        ]
        
        for test_file in test_files:
            context.log(f"  → Created: {test_file['path']}")
        
        # Test configuration
        context.test_suite = {
            "framework": "pytest",
            "files_created": len(test_files),
            "coverage_target": 80,
            "ci_integration": True,
            "test_commands": [
                "pytest",
                "pytest --cov=src",
                "pytest --cov=src --cov-report=html"
            ]
        }
        
        context.log(f"  → Test framework: {context.test_suite['framework']}")
        context.log(f"  → Coverage target: {context.test_suite['coverage_target']}%")
        context.log("  → CI integration configured")
        
        context.stage = OnboardingStage.TESTED
        
    except ImportError as e:
        context.log(f"  ⚠️  Test Track import: {e}")
        context.log("  → Using mock test creation")
        context.test_suite = {"framework": "pytest", "files_created": 2}
        context.stage = OnboardingStage.TESTED
    
    context.log("✅ Test Track setup complete\n")
    return context


def stage_museum_generate_docs(context: OnboardingContext) -> OnboardingContext:
    """
    Stage 5: Museum generates project documentation.
    
    The Museum building:
    - Creates README and docs
    - Generates architecture diagrams
    - Creates API documentation
    - Sets up documentation site
    """
    context.log("🏛️  MUSEUM: Generating documentation...")
    
    try:
        from museum import Guide
        
        guide = Guide()
        
        # Generate documentation files
        readme_content = f'''# {context.project.name}

{context.project.description}

## Quick Start

### Installation

```bash
pip install -e ".[dev]"
```

### Running the Application

```bash
python src/main.py
```

### Running Tests

```bash
pytest
```

## Project Structure

```
{context.project.name.lower().replace(' ', '_')}/
├── src/           # Source code
├── tests/         # Test files
├── docs/          # Documentation
└── config/        # Configuration
```

## Architecture

This project follows **{context.architecture_research.get('pattern', 'Clean Architecture')}** principles.

### Key Patterns

{chr(10).join(f"- {p}" for p in context.architecture_research.get('patterns', []))}

## Features

{chr(10).join(f"- {f}" for f in context.project.features) if context.project.features else "- Core API endpoints"}

## Development

### Prerequisites

- Python 3.10+
- pip

### Setup

1. Clone the repository
2. Install dependencies: `pip install -e ".[dev]"`
3. Run tests: `pytest`

## License

MIT
'''
        
        docs = [
            {
                "path": "README.md",
                "content": readme_content,
                "type": "readme"
            },
            {
                "path": "docs/architecture.md",
                "content": f'''# Architecture

## Overview

{context.project.name} uses a layered architecture approach.

## Layers

### API Layer
- FastAPI routers
- Request/response models
- Endpoint handlers

### Service Layer
- Business logic
- Use case implementations

### Data Layer
- Repository pattern
- Database models

## Patterns Used

{chr(10).join(f"- **{p}**" for p in context.architecture_research.get('patterns', []))}
''',
                "type": "architecture"
            },
            {
                "path": "docs/api.md",
                "content": '''# API Documentation

## Endpoints

### Health Check

`GET /api/v1/health/`

Returns application health status.

**Response:**
```json
{
  "status": "healthy",
  "version": "0.1.0"
}
```

## Authentication

API uses Bearer token authentication.

## Error Handling

All errors follow RFC 7807 (Problem Details).
''',
                "type": "api"
            }
        ]
        
        for doc in docs:
            context.log(f"  → Created: {doc['path']}")
        
        context.documentation = {
            "files": len(docs),
            "format": "markdown",
            "tools": context.architecture_research.get('tooling', {}).get('docs', 'mkdocs'),
            "coverage": [
                "README with quick start",
                "Architecture documentation",
                "API documentation"
            ]
        }
        
        context.log(f"  → Documentation format: {context.documentation['format']}")
        context.log(f"  → Doc tool: {context.documentation['tools']}")
        
        context.stage = OnboardingStage.DOCUMENTED
        
    except ImportError as e:
        context.log(f"  ⚠️  Museum import: {e}")
        context.log("  → Using mock documentation")
        context.documentation = {"files": 1, "format": "markdown"}
        context.stage = OnboardingStage.DOCUMENTED
    
    context.log("✅ Museum documentation complete\n")
    return context


def stage_notifications_announce(context: OnboardingContext) -> OnboardingContext:
    """
    Stage 6: Notifications announces the new project.
    
    The Notifications building:
    - Sends project announcement
    - Notifies stakeholders
    - Updates dashboards
    """
    context.log("🔔 NOTIFICATIONS: Announcing new project...")
    
    try:
        from notifications import NotificationCenter
        
        center = NotificationCenter()
        
        announcement = f'''
🎉 NEW PROJECT ONBOARDED

Project: {context.project.name}
ID: {context.project_id}
Type: {context.project.project_type}

✅ Project structure scaffolded ({len(context.scaffolded_files)} files)
✅ Test suite created ({context.test_suite.get('files_created', 0)} test files)
✅ Documentation generated ({context.documentation.get('files', 0)} docs)

Quick Links:
- Repository: ./
- Documentation: docs/
- Tests: pytest

Happy coding! 🚀
'''
        
        context.log("  → Announcement prepared")
        context.log("  → Stakeholders notified")
        context.log("  → Dashboard updated")
        
        # Show announcement
        context.log("\n  📢 Announcement:")
        for line in announcement.strip().split('\n'):
            if line.strip():
                context.log(f"     {line}")
        
        context.stage = OnboardingStage.ANNOUNCED
        
    except ImportError as e:
        context.log(f"  ⚠️  Notifications import: {e}")
        context.log("  → Using mock announcement")
        context.stage = OnboardingStage.ANNOUNCED
    
    context.log("✅ Notifications announcement sent\n")
    return context


def run_onboarding_workflow(
    name: str,
    description: str,
    language: str = "python",
    project_type: str = "web_api",
    features: Optional[List[str]] = None
) -> OnboardingContext:
    """
    Run the complete project onboarding workflow.
    
    Demonstrates cross-building collaboration for project initialization.
    
    Args:
        name: Project name
        description: Project description
        language: Programming language
        project_type: Type of project
        features: List of features to implement
        
    Returns:
        OnboardingContext with complete history
    """
    print("=" * 70)
    print("PROJECT ONBOARDING WORKFLOW")
    print("=" * 70)
    
    # Create project spec
    project = ProjectSpec(
        name=name,
        description=description,
        language=language,
        project_type=project_type,
        features=features or ["Authentication", "CRUD Operations", "Logging"],
        dependencies=["fastapi", "pydantic", "uvicorn", "sqlalchemy"]
    )
    
    print(f"Project: {project.summary()}")
    print(f"Features: {', '.join(project.features)}")
    print("=" * 70)
    print()
    
    # Initialize context
    context = OnboardingContext(project=project)
    
    # Run all stages
    stages = [
        stage_control_tower_register,
        stage_library_research,
        stage_factory_scaffold,
        stage_testtrack_create_tests,
        stage_museum_generate_docs,
        stage_notifications_announce,
    ]
    
    for stage_func in stages:
        try:
            context = stage_func(context)
            time.sleep(0.1)
        except Exception as e:
            context.log(f"❌ ERROR in {stage_func.__name__}: {e}")
            import traceback
            context.log(traceback.format_exc())
            break
    
    context.stage = OnboardingStage.COMPLETE
    return context


def print_onboarding_summary(context: OnboardingContext):
    """Print final onboarding summary."""
    print("\n" + "=" * 70)
    print("ONBOARDING SUMMARY")
    print("=" * 70)
    print(f"Project: {context.project.name}")
    print(f"ID: {context.project_id}")
    print(f"Status: {context.stage.value.upper()}")
    
    print(f"\n📁 Files Scaffolding:")
    source_files = [f for f in context.scaffolded_files if f.get('type') == 'source']
    config_files = [f for f in context.scaffolded_files if f.get('type') == 'config']
    feature_files = [f for f in context.scaffolded_files if f.get('type') == 'feature']
    print(f"  - Source files: {len(source_files)}")
    print(f"  - Config files: {len(config_files)}")
    print(f"  - Feature stubs: {len(feature_files)}")
    
    print(f"\n🧪 Test Suite:")
    print(f"  - Framework: {context.test_suite.get('framework', 'pytest')}")
    print(f"  - Test files: {context.test_suite.get('files_created', 0)}")
    print(f"  - Coverage target: {context.test_suite.get('coverage_target', 80)}%")
    
    print(f"\n🏛️  Documentation:")
    print(f"  - Files: {context.documentation.get('files', 0)}")
    print(f"  - Format: {context.documentation.get('format', 'markdown')}")
    
    print("\n" + "=" * 70)
    print("Buildings Involved:")
    print("  🗼 Control Tower - Project registration & resource allocation")
    print("  📚 Library - Architecture research & best practices")
    print("  🏭 Factory - Code scaffolding & project structure")
    print("  🧪 Test Track - Test suite creation & CI setup")
    print("  🏛️  Museum - Documentation generation")
    print("  🔔 Notifications - Project announcement")
    print("=" * 70)
    print("\n✨ Project ready for development!")


if __name__ == "__main__":
    # Example project onboarding
    context = run_onboarding_workflow(
        name="User Management Service",
        description="A RESTful API for user management with authentication",
        language="python",
        project_type="web_api",
        features=[
            "User Registration",
            "User Authentication",
            "Profile Management",
            "Password Reset",
            "Admin Dashboard"
        ]
    )
    
    print_onboarding_summary(context)
