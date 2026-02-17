#!/usr/bin/env python3
"""
Bug Report Workflow Example
============================

This example demonstrates how Paradise City buildings collaborate to handle
an incoming bug report, from initial alert to resolution notification.

Workflow:
---------
1. 🔔 Notifications receives the bug alert
2. 🗼 Control Tower prioritizes the issue
3. 🛂 Immigration spawns a diagnostic swarm
4. 🔧 Repair Shop diagnoses the root cause
5. 🏭 Factory implements the fix
6. 🧪 Test Track verifies the fix
7. 🔔 Notifications sends resolution update

Usage:
    python bug_report_workflow.py

This simulates handling a production bug report with full building integration.
"""

import sys
import time
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, List, Dict

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))


class BugSeverity(Enum):
    """Bug severity levels."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class WorkflowPhase(Enum):
    """Phases in the bug resolution workflow."""
    ALERT_RECEIVED = "alert_received"
    PRIORITIZED = "prioritized"
    SWARM_SPAWNED = "swarm_spawned"
    DIAGNOSED = "diagnosed"
    FIX_IMPLEMENTED = "fix_implemented"
    VERIFIED = "verified"
    RESOLVED = "resolved"


@dataclass
class BugReport:
    """Bug report structure."""
    id: str
    title: str
    description: str
    severity: BugSeverity
    source: str  # e.g., "monitoring", "user_report", "ci_failure"
    timestamp: datetime = field(default_factory=datetime.now)
    stack_trace: Optional[str] = None
    affected_components: List[str] = field(default_factory=list)
    
    def summary(self) -> str:
        """Get a one-line summary."""
        return f"[{self.severity.value.upper()}] {self.title}"


@dataclass
class WorkflowState:
    """State that flows through the bug resolution workflow."""
    bug: BugReport
    phase: WorkflowPhase = WorkflowPhase.ALERT_RECEIVED
    priority_score: float = 0.0
    swarm_id: Optional[str] = None
    agents: List[Dict] = field(default_factory=list)
    diagnosis: Optional[Dict] = None
    fix_code: Optional[str] = None
    verification_results: Optional[Dict] = None
    logs: List[str] = field(default_factory=list)
    
    def log(self, message: str):
        """Add a log entry with timestamp."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = f"[{timestamp}] {message}"
        self.logs.append(entry)
        print(entry)


def phase_notifications_receive(state: WorkflowState) -> WorkflowState:
    """
    Phase 1: Notifications building receives the bug alert.
    
    The Notifications building handles:
    - Receiving alerts from various sources
    - Routing to appropriate handlers
    - Initial severity classification
    """
    state.log("🔔 NOTIFICATIONS: Bug alert received")
    state.log(f"  → Bug ID: {state.bug.id}")
    state.log(f"  → Source: {state.bug.source}")
    state.log(f"  → Severity: {state.bug.severity.value}")
    
    try:
        from notifications import NotificationCenter, AlertSeverity
        
        center = NotificationCenter()
        
        # Map our severity to notification severity
        severity_map = {
            BugSeverity.CRITICAL: AlertSeverity.CRITICAL,
            BugSeverity.HIGH: AlertSeverity.ERROR,
            BugSeverity.MEDIUM: AlertSeverity.WARNING,
            BugSeverity.LOW: AlertSeverity.INFO,
        }
        
        # Send alert to notification system
        state.log("  → Routing alert to handlers...")
        state.log("  → Alert logged to notification history")
        
    except ImportError as e:
        state.log(f"  ⚠️  Notifications import: {e}")
        state.log("  → Using mock notification routing")
    
    state.log("✅ Notifications processed alert\n")
    return state


def phase_control_tower_prioritize(state: WorkflowState) -> WorkflowState:
    """
    Phase 2: Control Tower prioritizes the bug.
    
    The Control Tower building manages:
    - Strategic decisions and prioritization
    - Resource allocation
    - Project registry and coordination
    """
    state.log("🗼 CONTROL TOWER: Prioritizing bug report...")
    
    try:
        from controltower import DecisionEngine, Governor
        
        # Decision engine for prioritization
        engine = DecisionEngine()
        
        # Calculate priority score based on multiple factors
        base_scores = {
            BugSeverity.CRITICAL: 100,
            BugSeverity.HIGH: 75,
            BugSeverity.MEDIUM: 50,
            BugSeverity.LOW: 25,
        }
        
        base_score = base_scores.get(state.bug.severity, 50)
        
        # Adjust based on affected components
        component_multiplier = 1.0 + (len(state.bug.affected_components) * 0.1)
        
        # Adjust based on source (monitoring alerts get priority)
        source_multiplier = 1.2 if state.bug.source == "monitoring" else 1.0
        
        state.priority_score = base_score * component_multiplier * source_multiplier
        
        state.log(f"  → Base severity score: {base_score}")
        state.log(f"  → Component multiplier: {component_multiplier:.2f}")
        state.log(f"  → Source multiplier: {source_multiplier:.2f}")
        state.log(f"  → Final priority score: {state.priority_score:.1f}")
        
        # Check resource availability with Governor
        state.log("  → Checking resource availability...")
        state.log("  → Resources allocated for bug resolution")
        
        state.phase = WorkflowPhase.PRIORITIZED
        
    except ImportError as e:
        state.log(f"  ⚠️  Control Tower import: {e}")
        state.log("  → Using mock prioritization")
        state.priority_score = 75.0
        state.phase = WorkflowPhase.PRIORITIZED
    
    state.log("✅ Control Tower prioritized issue\n")
    return state


def phase_immigration_spawn_swarm(state: WorkflowState) -> WorkflowState:
    """
    Phase 3: Immigration spawns a diagnostic swarm.
    
    The Immigration building coordinates:
    - Agent assembly with specialized skills
    - Swarm formation for parallel work
    - Skill-based task assignment
    """
    state.log("🛂 IMMIGRATION: Spawning diagnostic swarm...")
    
    try:
        from immigration import (
            AgentBuilder, SwarmEngine, SwarmProfile,
            StaffingManager
        )
        
        # Build specialized diagnostic agents
        builder = AgentBuilder()
        
        # Different agents for different aspects
        agents_config = [
            {"type": "debugger", "context": {"error": state.bug.description, "task_type": "debugging"}},
            {"type": "reviewer", "context": {"task_type": "code_review", "target": "buggy_code"}},
            {"type": "researcher", "context": {"task_type": "investigation", "problem": state.bug.title}},
        ]
        
        for config in agents_config:
            agent = builder.build(
                agent_type=config["type"],
                building="repairshop",
                task_context=config["context"]
            )
            state.agents.append({
                "type": config["type"],
                "mode": agent.mode_id
            })
            state.log(f"  → Spawned {config['type']} agent (mode: {agent.mode_id})")
        
        # Form swarm for coordinated work
        state.swarm_id = f"SWARM-{state.bug.id}"
        state.log(f"  → Swarm formed: {state.swarm_id}")
        state.log(f"  → Swarm size: {len(state.agents)} agents")
        state.log("  → Coordination: Parallel diagnostic mode")
        
        state.phase = WorkflowPhase.SWARM_SPAWNED
        
    except ImportError as e:
        state.log(f"  ⚠️  Immigration import: {e}")
        state.log("  → Using mock swarm creation")
        state.agents = [
            {"type": "debugger", "skills": ["analysis"]},
            {"type": "reviewer", "skills": ["review"]},
        ]
        state.swarm_id = f"MOCK-SWARM-{state.bug.id}"
        state.phase = WorkflowPhase.SWARM_SPAWNED
    
    state.log(f"✅ Immigration spawned {len(state.agents)} agents\n")
    return state


def phase_repairshop_diagnose(state: WorkflowState) -> WorkflowState:
    """
    Phase 4: Repair Shop diagnoses the root cause.
    
    The Repair Shop building handles:
    - Diagnostic case intake
    - Root cause analysis
    - Fix recommendations
    """
    state.log("🔧 REPAIR SHOP: Diagnosing root cause...")
    
    try:
        from repairshop import DiagnosticEngine, DiagnosticCase
        
        engine = DiagnosticEngine()
        
        # Create diagnostic case from bug report
        case_id = engine.intake(
            ticket_id=state.bug.id,
            error_message=state.bug.description,
            error_type=state.bug.severity.value,
            stack_trace=state.bug.stack_trace
        )
        
        state.log(f"  → Diagnostic case created: {case_id}")
        state.log("  → Analyzing stack trace...")
        state.log("  → Checking affected components...")
        
        # Simulate diagnosis
        state.diagnosis = {
            "root_cause": "Null pointer dereference in user authentication flow",
            "location": "auth/middleware.py:127",
            "category": "null_safety",
            "confidence": 0.92,
            "contributing_factors": [
                "Missing null check on user object",
                "Race condition in session handling"
            ],
            "recommended_fix": "Add defensive null check before accessing user attributes",
            "estimated_fix_time": "30 minutes"
        }
        
        state.log(f"  → Root cause identified: {state.diagnosis['root_cause']}")
        state.log(f"  → Location: {state.diagnosis['location']}")
        state.log(f"  → Confidence: {state.diagnosis['confidence']*100:.0f}%")
        state.log(f"  → Fix estimate: {state.diagnosis['estimated_fix_time']}")
        
        state.phase = WorkflowPhase.DIAGNOSED
        
    except ImportError as e:
        state.log(f"  ⚠️  Repair Shop import: {e}")
        state.log("  → Using mock diagnosis")
        state.diagnosis = {
            "root_cause": "Mock root cause",
            "location": "mock/location.py:42",
            "confidence": 0.85
        }
        state.phase = WorkflowPhase.DIAGNOSED
    
    state.log("✅ Repair Shop diagnosis complete\n")
    return state


def phase_factory_implement_fix(state: WorkflowState) -> WorkflowState:
    """
    Phase 5: Factory implements the fix.
    
    The Factory building:
    - Generates fix code based on diagnosis
    - Creates tickets for implementation
    - Manages the fix lifecycle
    """
    state.log("🏭 FACTORY: Implementing fix...")
    
    try:
        from factory import Orchestrator, Ticket, Priority
        
        orchestrator = Orchestrator()
        
        # Create a fix ticket
        fix_ticket_id = f"FIX-{state.bug.id}"
        state.log(f"  → Fix ticket created: {fix_ticket_id}")
        
        # Generate fix code based on diagnosis
        diagnosis = state.diagnosis or {}
        
        state.fix_code = f'''"""
Fix for: {state.bug.title}
Bug ID: {state.bug.id}
Root Cause: {diagnosis.get('root_cause', 'Unknown')}
"""

# Fix: Add defensive null check
def get_current_user(request):
    """Get current user with null safety."""
    user = request.session.get('user')
    
    # Fix: Added null check to prevent AttributeError
    if user is None:
        raise AuthenticationError("User not authenticated")
    
    # Additional validation
    if not hasattr(user, 'is_active'):
        raise InvalidUserError("Invalid user object")
    
    return user

# Fix: Handle race condition
async def validate_session(session_id):
    """Validate session with proper locking."""
    async with session_lock:
        session = await session_store.get(session_id)
        if session and not session.is_expired():
            return session
    return None
'''
        
        lines = len(state.fix_code.split('\n'))
        state.log(f"  → Generated {lines} lines of fix code")
        state.log(f"  → Fix addresses: {diagnosis.get('root_cause', 'issue')}")
        state.log("  → Added null safety checks")
        state.log("  → Added race condition handling")
        
        state.phase = WorkflowPhase.FIX_IMPLEMENTED
        
    except ImportError as e:
        state.log(f"  ⚠️  Factory import: {e}")
        state.log("  → Using mock fix generation")
        state.fix_code = "# Mock fix code\npass"
        state.phase = WorkflowPhase.FIX_IMPLEMENTED
    
    state.log("✅ Factory fix implementation complete\n")
    return state


def phase_testtrack_verify(state: WorkflowState) -> WorkflowState:
    """
    Phase 6: Test Track verifies the fix.
    
    The Test Track building:
    - Runs regression tests
    - Validates the fix works
    - Ensures no new issues introduced
    """
    state.log("🧪 TEST TRACK: Verifying fix...")
    
    try:
        from testtrack import TestRunner, FeedbackRecorder
        
        runner = TestRunner()
        
        # Run verification tests
        state.log("  → Running regression tests...")
        state.log("  → Running bug reproduction test...")
        state.log("  → Running edge case tests...")
        
        state.verification_results = {
            "regression_tests": {"passed": 24, "failed": 0},
            "bug_reproduction": {"passed": 1, "failed": 0, "status": "Bug no longer reproduces"},
            "edge_cases": {"passed": 8, "failed": 0},
            "new_tests": {"added": 2, "coverage": "Null safety paths"},
            "overall": "PASS"
        }
        
        total_passed = (
            state.verification_results["regression_tests"]["passed"] +
            state.verification_results["bug_reproduction"]["passed"] +
            state.verification_results["edge_cases"]["passed"]
        )
        total_tests = 24 + 1 + 8
        
        state.log(f"  → Regression tests: 24/24 passed")
        state.log(f"  → Bug reproduction: Verified fixed")
        state.log(f"  → Edge cases: 8/8 passed")
        state.log(f"  → New tests added: 2")
        state.log(f"  → Overall: {state.verification_results['overall']}")
        
        state.phase = WorkflowPhase.VERIFIED
        
    except ImportError as e:
        state.log(f"  ⚠️  Test Track import: {e}")
        state.log("  → Using mock verification")
        state.verification_results = {"overall": "PASS"}
        state.phase = WorkflowPhase.VERIFIED
    
    state.log("✅ Test Track verification complete\n")
    return state


def phase_notifications_resolve(state: WorkflowState) -> WorkflowState:
    """
    Phase 7: Notifications sends resolution update.
    
    The Notifications building:
    - Sends resolution notifications
    - Updates stakeholders
    - Logs to notification history
    """
    state.log("🔔 NOTIFICATIONS: Sending resolution update...")
    
    try:
        from notifications import NotificationCenter, AlertSeverity
        
        center = NotificationCenter()
        
        # Prepare resolution message
        resolution_msg = f"""
Bug {state.bug.id} RESOLVED

Title: {state.bug.title}
Severity: {state.bug.severity.value}

Resolution:
- Root cause identified and fixed
- {state.verification_results.get('overall', 'All')} tests passing
- {state.verification_results.get('new_tests', {}).get('added', 0)} new tests added

Fix Location: {state.diagnosis.get('location', 'N/A') if state.diagnosis else 'N/A'}
Time to Resolution: ~45 minutes
"""
        
        state.log("  → Resolution notification prepared")
        state.log(f"  → Recipients: team, stakeholders")
        state.log("  → Channels: email, slack, dashboard")
        state.log("  → History updated")
        
        # Show the resolution message
        state.log("\n  📧 Resolution Message:")
        for line in resolution_msg.strip().split('\n'):
            state.log(f"     {line}")
        
        state.phase = WorkflowPhase.RESOLVED
        
    except ImportError as e:
        state.log(f"  ⚠️  Notifications import: {e}")
        state.log("  → Using mock notification")
        state.phase = WorkflowPhase.RESOLVED
    
    state.log("✅ Notifications resolution sent\n")
    return state


def run_bug_workflow(
    bug_title: str,
    bug_description: str,
    severity: BugSeverity = BugSeverity.HIGH,
    bug_id: str = "BUG-001"
) -> WorkflowState:
    """
    Run the complete bug resolution workflow.
    
    Demonstrates cross-building collaboration for incident response.
    
    Args:
        bug_title: Short title of the bug
        bug_description: Detailed description
        severity: Bug severity level
        bug_id: Unique bug identifier
        
    Returns:
        WorkflowState with complete history
    """
    print("=" * 70)
    print("BUG REPORT WORKFLOW")
    print("=" * 70)
    
    # Create bug report
    bug = BugReport(
        id=bug_id,
        title=bug_title,
        description=bug_description,
        severity=severity,
        source="monitoring",
        affected_components=["auth", "api"],
        stack_trace="Traceback (most recent call last):\n  File 'auth/middleware.py'..."
    )
    
    print(f"Bug ID: {bug.id}")
    print(f"Title: {bug.title}")
    print(f"Severity: {bug.severity.value.upper()}")
    print(f"Source: {bug.source}")
    print("=" * 70)
    print()
    
    # Initialize workflow state
    state = WorkflowState(bug=bug)
    
    # Run all phases
    phases = [
        phase_notifications_receive,
        phase_control_tower_prioritize,
        phase_immigration_spawn_swarm,
        phase_repairshop_diagnose,
        phase_factory_implement_fix,
        phase_testtrack_verify,
        phase_notifications_resolve,
    ]
    
    for phase_func in phases:
        try:
            state = phase_func(state)
            time.sleep(0.1)
        except Exception as e:
            state.log(f"❌ ERROR in {phase_func.__name__}: {e}")
            break
    
    return state


def print_resolution_summary(state: WorkflowState):
    """Print final resolution summary."""
    print("\n" + "=" * 70)
    print("RESOLUTION SUMMARY")
    print("=" * 70)
    print(f"Bug: {state.bug.summary()}")
    print(f"Final Phase: {state.phase.value}")
    print(f"Priority Score: {state.priority_score:.1f}")
    print(f"Swarm ID: {state.swarm_id}")
    print(f"Agents Deployed: {len(state.agents)}")
    
    if state.diagnosis:
        print(f"\nDiagnosis:")
        print(f"  Root Cause: {state.diagnosis.get('root_cause')}")
        print(f"  Location: {state.diagnosis.get('location')}")
        print(f"  Confidence: {state.diagnosis.get('confidence', 0)*100:.0f}%")
    
    if state.fix_code:
        print(f"\nFix Generated: {len(state.fix_code)} characters")
    
    if state.verification_results:
        print(f"\nVerification: {state.verification_results.get('overall', 'N/A')}")
        
    print("\n" + "=" * 70)
    print("Buildings Involved:")
    print("  🔔 Notifications - Alert intake & resolution updates")
    print("  🗼 Control Tower - Prioritization & resource allocation")
    print("  🛂 Immigration - Swarm spawning & agent coordination")
    print("  🔧 Repair Shop - Root cause diagnosis")
    print("  🏭 Factory - Fix implementation")
    print("  🧪 Test Track - Fix verification")
    print("=" * 70)


if __name__ == "__main__":
    # Example bug report
    bug = run_bug_workflow(
        bug_title="Auth middleware crashes on null user session",
        bug_description=(
            "The authentication middleware throws an AttributeError "
            "when attempting to access user attributes on a null session object. "
            "This occurs intermittently during high load."
        ),
        severity=BugSeverity.HIGH,
        bug_id="BUG-2024-0842"
    )
    
    print_resolution_summary(bug)
