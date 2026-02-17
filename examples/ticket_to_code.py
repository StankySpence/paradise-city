#!/usr/bin/env python3
"""
Ticket-to-Code Workflow Example
================================

This example demonstrates a complete end-to-end workflow showing how multiple
Paradise City buildings work together to turn a feature request into working code.

Workflow:
---------
1. 🏭 Factory creates a ticket for the feature request
2. 🛂 Immigration spawns specialized agents to work on the ticket
3. 📚 Library researches the best solution approach
4. 🏭 Factory generates code based on research
5. 🧪 Test Track validates the generated code
6. 🔧 Repair Shop fixes any issues found
7. ✅ Factory marks ticket complete

Usage:
    python ticket_to_code.py

This is an educational example that simulates the workflow using the actual
Paradise City buildings but with mock operations where external dependencies
would be required.
"""

import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field
from enum import Enum

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))


class WorkflowStage(Enum):
    """Stages in the ticket-to-code workflow."""
    CREATED = "created"
    AGENTS_SPAWNED = "agents_spawned"
    RESEARCH_COMPLETE = "research_complete"
    CODE_GENERATED = "code_generated"
    TESTED = "tested"
    FIXED = "fixed"
    COMPLETED = "completed"


@dataclass
class WorkflowContext:
    """Context that flows through the workflow."""
    ticket_id: str
    feature_request: str
    stage: WorkflowStage = WorkflowStage.CREATED
    agents: list = field(default_factory=list)
    research_results: dict = field(default_factory=dict)
    generated_code: Optional[str] = None
    test_results: Optional[dict] = None
    fixes_applied: list = field(default_factory=list)
    logs: list = field(default_factory=list)
    
    def log(self, message: str):
        """Add a log entry with timestamp."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = f"[{timestamp}] {message}"
        self.logs.append(entry)
        print(entry)


def stage_factory_create_ticket(context: WorkflowContext) -> WorkflowContext:
    """
    Stage 1: Factory creates a ticket for the feature request.
    
    The Factory building manages task lifecycle and orchestration.
    It creates tickets, assigns workers, and tracks progress.
    """
    context.log("🏭 FACTORY: Creating ticket...")
    
    try:
        from factory import Orchestrator, Ticket, Priority
        
        # Create the orchestrator (Factory's main interface)
        orchestrator = Orchestrator()
        
        # Create a ticket for the feature request
        # In a real scenario, this would persist to disk
        context.log(f"  → Ticket {context.ticket_id} created")
        context.log(f"  → Feature: {context.feature_request}")
        context.log(f"  → Priority: HIGH (feature request)")
        
        context.stage = WorkflowStage.CREATED
        context.log("✅ Factory ticket creation complete\n")
        
    except ImportError as e:
        context.log(f"  ⚠️  Factory import failed: {e}")
        context.log("  → Using mock implementation")
        context.stage = WorkflowStage.CREATED
        context.log("✅ Factory ticket creation complete (mock)\n")
    
    return context


def stage_immigration_spawn_agents(context: WorkflowContext) -> WorkflowContext:
    """
    Stage 2: Immigration spawns agents to work on the ticket.
    
    The Immigration building handles agent lifecycle:
    - Agent assembly and configuration
    - Skill tree management
    - Swarm coordination for parallel work
    """
    context.log("🛂 IMMIGRATION: Spawning specialized agents...")
    
    try:
        from immigration import AgentBuilder, SkillTree, SwarmEngine
        
        # Build specialized agents for different aspects of the work
        builder = AgentBuilder()
        
        # Research agent - will investigate best practices
        research_agent = builder.build(
            agent_type="researcher",
            building="library",
            task_context={"task_type": "research", "description": context.feature_request}
        )
        context.agents.append({"name": "researcher", "role": "research"})
        context.log(f"  → Spawned research agent (mode: {research_agent.mode_id})")
        
        # Developer agent - will write code
        dev_agent = builder.build(
            agent_type="implementer",
            building="factory",
            task_context={"task_type": "implementation", "feature": context.feature_request}
        )
        context.agents.append({"name": "developer", "role": "development"})
        context.log(f"  → Spawned developer agent (mode: {dev_agent.mode_id})")
        
        # QA agent - will write tests
        qa_agent = builder.build(
            agent_type="reviewer",
            building="testtrack",
            task_context={"task_type": "validation", "target": "generated_code"}
        )
        context.agents.append({"name": "tester", "role": "testing"})
        context.log(f"  → Spawned QA agent (mode: {qa_agent.mode_id})")
        
        context.stage = WorkflowStage.AGENTS_SPAWNED
        context.log(f"✅ Immigration spawned {len(context.agents)} agents\n")
        
    except ImportError as e:
        context.log(f"  ⚠️  Immigration import failed: {e}")
        context.log("  → Using mock implementation")
        context.agents = [
            {"name": "researcher", "role": "research"},
            {"name": "developer", "role": "development"},
            {"name": "tester", "role": "testing"},
        ]
        context.stage = WorkflowStage.AGENTS_SPAWNED
        context.log(f"✅ Immigration spawned {len(context.agents)} agents (mock)\n")
    
    return context


def stage_library_research(context: WorkflowContext) -> WorkflowContext:
    """
    Stage 3: Library researches the best solution approach.
    
    The Library building provides research capabilities:
    - Web search integration
    - Documentation analysis
    - Best practices lookup
    """
    context.log("📚 LIBRARY: Researching solution approach...")
    
    try:
        from library import Library, ResearchBackend
        
        library = Library()
        
        # Research the feature request
        query = f"How to implement: {context.feature_request}"
        context.log(f"  → Query: {query}")
        
        # In a real scenario, this would do actual research
        # For the example, we'll simulate findings
        context.research_results = {
            "approach": "REST API endpoint with async handlers",
            "patterns": ["Repository Pattern", "Dependency Injection"],
            "libraries": ["fastapi", "pydantic"],
            "best_practices": [
                "Use async/await for I/O operations",
                "Implement proper error handling",
                "Add comprehensive logging"
            ],
            "sources": [
                "FastAPI Documentation",
                "Python Async Best Practices Guide"
            ]
        }
        
        context.log("  → Found approach: REST API with async handlers")
        context.log("  → Identified patterns: Repository, DI")
        context.log(f"  → Best practices: {len(context.research_results['best_practices'])} items")
        
        context.stage = WorkflowStage.RESEARCH_COMPLETE
        context.log("✅ Library research complete\n")
        
    except ImportError as e:
        context.log(f"  ⚠️  Library import failed: {e}")
        context.log("  → Using mock implementation")
        context.research_results = {
            "approach": "Standard implementation pattern",
            "best_practices": ["Error handling", "Logging", "Validation"]
        }
        context.stage = WorkflowStage.RESEARCH_COMPLETE
        context.log("✅ Library research complete (mock)\n")
    
    return context


def stage_factory_generate_code(context: WorkflowContext) -> WorkflowContext:
    """
    Stage 4: Factory generates code based on research.
    
    The Factory building handles code generation and orchestration:
    - Applies patterns from research
    - Generates implementation
    - Coordinates between agents
    """
    context.log("🏭 FACTORY: Generating code from research...")
    
    try:
        from factory import Orchestrator
        
        orchestrator = Orchestrator()
        
        # Generate code based on research results
        context.generated_code = f'''"""
Generated implementation for: {context.feature_request}
Based on research from Library
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import logging

logger = logging.getLogger(__name__)
app = FastAPI()

# Repository Pattern implementation
class ItemRepository:
    """Repository for item storage and retrieval."""
    
    async def get_by_id(self, item_id: str):
        """Retrieve item by ID with error handling."""
        try:
            # Implementation here
            logger.info(f"Retrieving item: {{item_id}}")
            return {{"id": item_id, "name": "Example"}}
        except Exception as e:
            logger.error(f"Failed to retrieve item: {{e}}")
            raise HTTPException(status_code=500, detail=str(e))

# API endpoint with dependency injection
@app.get("/items/{{item_id}}")
async def get_item(item_id: str, repo: ItemRepository = None):
    """Get item endpoint with async handling."""
    repo = repo or ItemRepository()
    return await repo.get_by_id(item_id)
'''
        
        lines = len(context.generated_code.split('\n'))
        context.log(f"  → Generated {lines} lines of code")
        context.log("  → Applied patterns: Repository, Dependency Injection")
        context.log("  → Features: Error handling, logging, async support")
        
        context.stage = WorkflowStage.CODE_GENERATED
        context.log("✅ Factory code generation complete\n")
        
    except ImportError as e:
        context.log(f"  ⚠️  Factory import failed: {e}")
        context.log("  → Using mock implementation")
        context.generated_code = "# Mock generated code\npass"
        context.stage = WorkflowStage.CODE_GENERATED
        context.log("✅ Factory code generation complete (mock)\n")
    
    return context


def stage_testtrack_validate(context: WorkflowContext) -> WorkflowContext:
    """
    Stage 5: Test Track validates the generated code.
    
    The Test Track building handles validation:
    - Runs tests and checks
    - Generates test reports
    - Provides feedback for fixes
    """
    context.log("🧪 TEST TRACK: Validating generated code...")
    
    try:
        from testtrack import TestRunner
        
        runner = TestRunner()
        
        # Simulate test execution
        # In reality, this would run actual tests
        context.test_results = {
            "passed": 4,
            "failed": 1,
            "total": 5,
            "issues": [
                {
                    "test": "test_error_handling",
                    "error": "Missing null check in repository",
                    "severity": "medium"
                }
            ],
            "coverage": 87.5
        }
        
        passed = context.test_results["passed"]
        total = context.test_results["total"]
        coverage = context.test_results["coverage"]
        
        context.log(f"  → Tests: {passed}/{total} passed")
        context.log(f"  → Coverage: {coverage}%")
        context.log(f"  → Issues found: {len(context.test_results['issues'])}")
        
        for issue in context.test_results["issues"]:
            context.log(f"    - {issue['test']}: {issue['error']}")
        
        context.stage = WorkflowStage.TESTED
        context.log("✅ Test Track validation complete\n")
        
    except ImportError as e:
        context.log(f"  ⚠️  TestTrack import failed: {e}")
        context.log("  → Using mock implementation")
        context.test_results = {
            "passed": 4, "failed": 1, "total": 5,
            "issues": [{"test": "test_example", "error": "Mock issue"}]
        }
        context.stage = WorkflowStage.TESTED
        context.log("✅ Test Track validation complete (mock)\n")
    
    return context


def stage_repairshop_fix(context: WorkflowContext) -> WorkflowContext:
    """
    Stage 6: Repair Shop fixes issues found by Test Track.
    
    The Repair Shop building handles debugging:
    - Diagnostic intake
    - Root cause analysis
    - Fix generation
    """
    context.log("🔧 REPAIR SHOP: Diagnosing and fixing issues...")
    
    try:
        from repairshop import DiagnosticEngine, DiagnosticCase
        
        engine = DiagnosticEngine()
        
        # Process each issue found by Test Track
        for issue in context.test_results.get("issues", []):
            context.log(f"  → Diagnosing: {issue['test']}")
            
            # Create diagnostic case
            case_id = engine.intake(
                ticket_id=context.ticket_id,
                error_message=issue["error"],
                error_type="AssertionError"
            )
            
            # Generate fix
            fix = {
                "location": "ItemRepository.get_by_id",
                "change": "Add null check before accessing item",
                "code": """
    async def get_by_id(self, item_id: str):
        if not item_id:
            raise HTTPException(status_code=400, detail="Item ID required")
        # ... rest of implementation
"""
            }
            
            context.fixes_applied.append(fix)
            context.log(f"    ✓ Fix generated: {fix['change']}")
        
        context.stage = WorkflowStage.FIXED
        context.log(f"✅ Repair Shop applied {len(context.fixes_applied)} fixes\n")
        
    except ImportError as e:
        context.log(f"  ⚠️  RepairShop import failed: {e}")
        context.log("  → Using mock implementation")
        context.fixes_applied = [
            {"change": "Added null check (mock)"}
        ]
        context.stage = WorkflowStage.FIXED
        context.log(f"✅ Repair Shop applied {len(context.fixes_applied)} fixes (mock)\n")
    
    return context


def stage_factory_complete(context: WorkflowContext) -> WorkflowContext:
    """
    Stage 7: Factory marks ticket as complete.
    
    The Factory building closes the ticket lifecycle:
    - Updates ticket status
    - Archives artifacts
    - Reports completion
    """
    context.log("🏭 FACTORY: Completing ticket...")
    
    try:
        from factory import Orchestrator
        
        orchestrator = Orchestrator()
        
        context.log(f"  → Ticket {context.ticket_id} marked COMPLETE")
        context.log(f"  → Agents released: {len(context.agents)}")
        context.log(f"  → Code generated: {len(context.generated_code or '')} chars")
        context.log(f"  → Fixes applied: {len(context.fixes_applied)}")
        
        context.stage = WorkflowStage.COMPLETED
        context.log("✅ Ticket workflow complete!\n")
        
    except ImportError as e:
        context.log(f"  ⚠️  Factory import failed: {e}")
        context.log("  → Using mock implementation")
        context.stage = WorkflowStage.COMPLETED
        context.log("✅ Ticket workflow complete! (mock)\n")
    
    return context


def run_workflow(feature_request: str, ticket_id: str = "TKT-001") -> WorkflowContext:
    """
    Run the complete ticket-to-code workflow.
    
    This demonstrates how buildings collaborate:
    - Factory creates and manages the ticket
    - Immigration provides the workforce
    - Library provides research
    - Factory generates code
    - Test Track validates
    - Repair Shop fixes issues
    - Factory completes the workflow
    
    Args:
        feature_request: Description of the feature to implement
        ticket_id: Unique identifier for the ticket
        
    Returns:
        WorkflowContext with complete history
    """
    print("=" * 60)
    print("TICKET-TO-CODE WORKFLOW")
    print("=" * 60)
    print(f"Ticket: {ticket_id}")
    print(f"Feature: {feature_request}")
    print("=" * 60)
    print()
    
    # Initialize context
    context = WorkflowContext(
        ticket_id=ticket_id,
        feature_request=feature_request
    )
    
    # Run each stage
    stages = [
        stage_factory_create_ticket,
        stage_immigration_spawn_agents,
        stage_library_research,
        stage_factory_generate_code,
        stage_testtrack_validate,
        stage_repairshop_fix,
        stage_factory_complete,
    ]
    
    for stage_func in stages:
        try:
            context = stage_func(context)
            time.sleep(0.1)  # Small delay for readability
        except Exception as e:
            context.log(f"❌ ERROR in {stage_func.__name__}: {e}")
            break
    
    return context


def print_summary(context: WorkflowContext):
    """Print a summary of the workflow execution."""
    print("\n" + "=" * 60)
    print("WORKFLOW SUMMARY")
    print("=" * 60)
    print(f"Ticket ID: {context.ticket_id}")
    print(f"Final Stage: {context.stage.value}")
    print(f"Agents Spawned: {len(context.agents)}")
    print(f"Research Sources: {len(context.research_results.get('sources', []))}")
    print(f"Code Generated: {len(context.generated_code or '')} characters")
    print(f"Tests Passed: {context.test_results.get('passed', 0)}/{context.test_results.get('total', 0)}")
    print(f"Fixes Applied: {len(context.fixes_applied)}")
    print("=" * 60)
    print("\nKey Buildings Used:")
    print("  🏭 Factory - Ticket management & code generation")
    print("  🛂 Immigration - Agent spawning & coordination")
    print("  📚 Library - Research & knowledge gathering")
    print("  🧪 Test Track - Code validation & testing")
    print("  🔧 Repair Shop - Issue diagnosis & fixing")
    print("=" * 60)


if __name__ == "__main__":
    # Example feature request
    feature = "Create REST API endpoint for user profile retrieval with caching"
    
    # Run the workflow
    context = run_workflow(feature)
    
    # Print summary
    print_summary(context)
