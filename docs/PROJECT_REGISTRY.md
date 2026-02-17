# Project Registry Documentation

## Overview

The Paradise City Project Registry tracks all external projects (Straincellar, Abledumb, Vitruvian, Borussia, etc.) and their relationship to Factory tickets and Paradise City buildings.

**Key Files:**
- `controltower/projects.py` - Main Project Registry
- `factory/project_integration.py` - Factory ticket integration
- `~/.autonomous/paradise-city/controltower/projects.json` - Data storage

---

## Projects vs Buildings

### Projects
Projects are external codebases that Paradise City manages work for:
- **Straincellar** - Strain management system
- **Abledumb** - Accessibility tools
- **Vitruvian** - Vitruvian engine sandbox
- **Borussia** - Borussia minerals project
- **Gus Runner** - Task runner system
- **Math Research** - Mathematical research tools
- **Paradise City** - The platform itself

### Buildings
Buildings are internal Paradise City components that do the work:
- **controltower** - Command and coordination
- **factory** - Task execution and code generation
- **testtrack** - Validation and testing
- **repairshop** - Debugging and fixes
- **academy** - Agent training and modes
- **rnd** - Research and development
- **immigration** - Agent spawning and staffing
- **library** - Research storage
- **locksmith** - Secrets and credentials
- **memory** - Cross-session knowledge
- **museum** - Documentation
- **postal** - Human-facing output

### Relationship
Each project has:
- **Primary Buildings** - Buildings responsible for the project
- **Active Buildings** - Buildings currently working on the project
- **Tickets** - Factory tickets associated with the project

---

## CLI Commands

### Project Registry Commands

```bash
# Initialize with known projects
python controltower/projects.py init

# List all projects
python controltower/projects.py list

# Get project status
python controltower/projects.py status <name>

# Add a new project
python controltower/projects.py add <name> <repo> --path <local_path>

# Show buildings for a project
python controltower/projects.py buildings <name>

# Show tickets for a project
python controltower/projects.py tickets <name>

# Sync with Factory tickets
python controltower/projects.py sync
```

### Factory Integration Commands

```bash
# Create a ticket for a project
python factory/project_integration.py create <project> "<description>" --priority P1 --building factory

# List tickets for a project
python factory/project_integration.py list <project>

# Show building workload
python factory/project_integration.py workload <building>

# Show work summary
python factory/project_integration.py summary
```

---

## Python API

### Project Registry

```python
from controltower.projects import ProjectRegistry, ProjectStatus

# Initialize registry
registry = ProjectRegistry()

# Register a project
project = registry.register_project(
    name="my-project",
    repo="github.com/user/repo",
    local_path="/path/to/project",
    description="My project description",
    primary_buildings=["factory", "testtrack"],
)

# Get project
project = registry.get_project("my-project")

# List active projects
projects = registry.list_active_projects()

# Update status
registry.update_project_status("my-project", ProjectStatus.PAUSED)

# Get building information
buildings = registry.get_project_buildings("my-project")
# Returns: {"primary": [...], "active": [...], "available": [...]}

# Get building's projects
projects = registry.get_building_projects("factory")
```

### Factory Integration

```python
from factory.project_integration import ProjectTicketIntegration

# Initialize integration
integration = ProjectTicketIntegration()

# Create a project ticket
ticket = integration.create_project_ticket(
    project_name="straincellar",
    description="Implement new feature",
    priority="P1",
    building="factory",
)

# Get project tickets
tickets = integration.get_project_tickets("straincellar")

# Route ticket to building
integration.route_to_building(ticket.id, "testtrack")

# Get building workload
workload = integration.get_building_workload("factory")

# Get work summary
summary = integration.get_work_summary()
```

---

## Data Structure

### projects.json

```json
{
  "version": "2.0",
  "last_updated": "2026-02-17T04:07:10Z",
  "projects": {
    "straincellar": {
      "name": "straincellar",
      "display_name": "Straincellar",
      "repo": "local",
      "local_path": "/Users/gus/DEV/straincellar",
      "project_type": "app",
      "status": "active",
      "description": "Strain management system",
      "tech_stack": [],
      "primary_buildings": ["factory", "testtrack"],
      "active_buildings": ["factory"],
      "tickets": ["STRA-20260217-040829"],
      "registered_at": "2026-02-17T04:07:10Z",
      "last_activity": "2026-02-17T04:08:29Z",
      "priority": "P2",
      "notes": null
    }
  },
  "building_assignments": {
    "factory": ["straincellar", "abledumb", ...],
    "testtrack": ["straincellar", "vitruvian", ...],
    ...
  }
}
```

---

## Factory Ticket with Project Reference

```json
{
  "id": "STRA-20260217-040829",
  "description": "Implement new strain tracking feature",
  "project": "straincellar",
  "building": "factory",
  "priority": "P1",
  "status": "pending",
  "created_at": "2026-02-17T04:08:29Z",
  "metadata": {
    "project": "straincellar",
    "building": "factory"
  }
}
```

---

## Workflows

### Creating Work for a Project

1. Register project (if not exists):
   ```python
   registry.register_project(name="new-project", repo="...")
   ```

2. Create Factory ticket:
   ```python
   ticket = integration.create_project_ticket(
       project_name="new-project",
       description="Implement feature X",
       priority="P1",
   )
   ```

3. Ticket is automatically:
   - Saved to Factory tickets directory
   - Linked to project in registry
   - Building is updated in project active_buildings

### Tracking Building Workload

```python
# Get all work for a building
workload = integration.get_building_workload("factory")
# Returns: {"building": "factory", "total_tickets": 5, "projects": {...}}

# Get full summary
summary = integration.get_work_summary()
# Shows all projects, buildings, and ticket distribution
```

---

## Integration Points

1. **Project Registry** ↔ **Factory**: Tickets reference projects via metadata
2. **Buildings** ↔ **Projects**: Many-to-many relationship tracked in registry
3. **CLI** ↔ **Registry**: All commands use the JSON-backed registry
4. **Factory Orchestrator**: Can query project context for routing decisions
