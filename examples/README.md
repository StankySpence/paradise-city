# Paradise City Building Integration Examples

This directory contains practical, runnable examples demonstrating how Paradise City buildings collaborate to accomplish real-world tasks.

## Quick Start

Run any example directly:

```bash
# Feature request → Working code
python examples/ticket_to_code.py

# Bug alert → Resolution notification
python examples/bug_report_workflow.py

# Project idea → Scaffolded codebase
python examples/project_onboarding.py
```

## Examples Overview

### 1. Ticket to Code (`ticket_to_code.py`)

**Scenario:** A feature request comes in and needs to be turned into working, tested code.

**Buildings Involved:**
- 🏭 **Factory** - Creates ticket and generates code
- 🛂 **Immigration** - Spawns specialized agents
- 📚 **Library** - Researches best practices and patterns
- 🧪 **Test Track** - Validates the generated code
- 🔧 **Repair Shop** - Fixes issues found during testing

**Workflow:**
```
Feature Request → Ticket → Agents Spawned → Research → 
Code Generation → Testing → Fixes → Complete
```

**Key Learning:** Shows how the Factory coordinates the full lifecycle while leveraging specialized buildings for research, testing, and debugging.

---

### 2. Bug Report Workflow (`bug_report_workflow.py`)

**Scenario:** A production bug is detected and needs rapid diagnosis and resolution.

**Buildings Involved:**
- 🔔 **Notifications** - Receives and routes the alert
- 🗼 **Control Tower** - Prioritizes and allocates resources
- 🛂 **Immigration** - Spawns diagnostic swarm
- 🔧 **Repair Shop** - Diagnoses root cause
- 🏭 **Factory** - Implements the fix
- 🧪 **Test Track** - Verifies the fix

**Workflow:**
```
Bug Alert → Prioritization → Swarm Spawned → 
Diagnosis → Fix Implementation → Verification → Resolution Update
```

**Key Learning:** Demonstrates incident response coordination across multiple buildings, from alert intake to stakeholder notification.

---

### 3. Project Onboarding (`project_onboarding.py`)

**Scenario:** A new project needs to be initialized with full scaffolding, tests, and documentation.

**Buildings Involved:**
- 🗼 **Control Tower** - Registers project and allocates resources
- 📚 **Library** - Researches architecture patterns
- 🏭 **Factory** - Scaffolds project structure and code
- 🧪 **Test Track** - Creates test suite
- 🏛️ **Museum** - Generates documentation
- 🔔 **Notifications** - Announces the new project

**Workflow:**
```
Project Spec → Registration → Architecture Research → 
Code Scaffolding → Test Creation → Documentation → Announcement
```

**Key Learning:** Shows end-to-end project initialization with each building contributing its specialty to create a complete, production-ready project.

---

## Architecture

Each example follows a consistent pattern:

1. **Context Object** - Maintains state throughout the workflow
2. **Stage Functions** - Each building interaction is a discrete function
3. **Error Handling** - Graceful fallbacks to mock implementations
4. **Logging** - Clear visibility into what's happening at each step
5. **Summary** - Final report of what was accomplished

### Code Structure

```python
# Example structure
from dataclasses import dataclass

@dataclass
class WorkflowContext:
    # State that flows through the workflow
    ...

def stage_building_action(context: WorkflowContext) -> WorkflowContext:
    """
    Single building interaction.
    
    - Imports the building
    - Performs the action
    - Updates context
    - Returns updated context
    """
    try:
        from building import Building
        # Real implementation
    except ImportError:
        # Mock fallback for demonstration
        ...
    return context

def run_workflow():
    # Run all stages in sequence
    stages = [stage_building_action, ...]
    for stage in stages:
        context = stage(context)
```

---

## Educational Value

### What You'll Learn

1. **Building Interfaces** - How to import and use each building
2. **Coordination Patterns** - How buildings pass work between each other
3. **Error Handling** - Graceful degradation when buildings unavailable
4. **Workflow Design** - How to structure multi-building processes
5. **Context Management** - How to maintain state across building interactions

### Design Patterns Demonstrated

- **Pipeline Pattern** - Work flows sequentially through buildings
- **Context Pattern** - Shared state object carries workflow data
- **Stage Pattern** - Discrete, composable workflow steps
- **Graceful Degradation** - Mock implementations for demonstration

---

## Extending the Examples

### Adding a New Stage

```python
def stage_custom_building(context: WorkflowContext) -> WorkflowContext:
    context.log("Starting custom building stage...")
    
    try:
        from custom_building import CustomBuilding
        building = CustomBuilding()
        result = building.do_work(context.data)
        context.results.append(result)
    except ImportError:
        context.log("  → Using mock implementation")
    
    return context
```

### Creating a New Example

1. Create a new file in `examples/`
2. Follow the established pattern (Context + Stages)
3. Import buildings from parent directory
4. Add error handling with mock fallbacks
5. Include a summary function

---

## Building Reference

### Factory (`factory`)
- **Purpose:** Task orchestration and code generation
- **Key Classes:** `Orchestrator`, `Ticket`, `Priority`
- **Used For:** Creating tickets, generating code, managing lifecycles

### Immigration (`immigration`)
- **Purpose:** Agent lifecycle and swarm management
- **Key Classes:** `AgentBuilder`, `SwarmEngine`, `SkillTree`
- **Used For:** Spawning agents, coordinating swarms, skill assignment

### Library (`library`)
- **Purpose:** Research and knowledge gathering
- **Key Classes:** `Library`, `ResearchBackend`
- **Used For:** Web search, documentation analysis, pattern research

### Test Track (`testtrack`)
- **Purpose:** Validation and testing
- **Key Classes:** `TestRunner`, `FeedbackRecorder`
- **Used For:** Running tests, generating reports, feedback collection

### Repair Shop (`repairshop`)
- **Purpose:** Debugging and fixing
- **Key Classes:** `DiagnosticEngine`, `DiagnosticCase`
- **Used For:** Root cause analysis, fix generation

### Control Tower (`controltower`)
- **Purpose:** Strategic decisions and resource allocation
- **Key Classes:** `ProjectRegistry`, `DecisionEngine`, `Governor`
- **Used For:** Project management, prioritization, budgeting

### Museum (`museum`)
- **Purpose:** Documentation and artifacts
- **Key Classes:** `Guide`, `Curator`, `Archivist`
- **Used For:** Documentation generation, artifact preservation

### Notifications (`notifications`)
- **Purpose:** Alerts and notifications
- **Key Classes:** `NotificationCenter`, `AlertSeverity`
- **Used For:** Alert routing, stakeholder updates

---

## Troubleshooting

### Import Errors

The examples are designed to work even if buildings have import issues. They will fall back to mock implementations and continue running.

### Missing Dependencies

Some buildings may require external dependencies. The examples will mock these interactions for demonstration purposes.

### Running Without Paradise City

You can run the examples from anywhere - they'll use mock implementations if the actual buildings aren't available.

---

## Contributing

When adding new examples:

1. Follow the established code structure
2. Include comprehensive docstrings
3. Add error handling with mock fallbacks
4. Update this README
5. Test that it runs standalone
