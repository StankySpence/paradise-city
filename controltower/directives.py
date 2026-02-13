#!/usr/bin/env python3
"""
City Hall Directive Issuer - Autonomous Self-Improvement for Paradise City

Issues directives to buildings for implementation. Enables Paradise City
to improve itself by orchestrating the full development flow:
DECISION -> RESEARCH -> PROTOTYPE -> IMPLEMENT -> TEST -> FIX -> COMPLETE

USAGE:
    # As library
    from directives import DirectiveIssuer, DirectiveType, Directive

    issuer = DirectiveIssuer()
    directive_id = issuer.issue(
        DirectiveType.IMPLEMENT,
        "factory",
        "Add verbose logging to postal.py"
    )
    status = issuer.status(directive_id)

    # Self-improvement (full autonomous flow)
    directive_id = issuer.self_improve("Add verbose logging to postal.py")

    # CLI
    python directives.py issue --type implement --target factory --desc "Add feature X"
    python directives.py self-improve "Add logging to postal.py"
    python directives.py status --directive DIR-001
    python directives.py active
    python directives.py complete --directive DIR-001
"""

import argparse
import json
import secrets
import sqlite3
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

from controltower.projects import ProjectRegistry


class DirectiveType(Enum):
    """Types of directives City Hall can issue."""

    IMPLEMENT = "implement"  # Build something
    FIX = "fix"  # Fix a bug
    RESEARCH = "research"  # Research a topic
    EXPERIMENT = "experiment"  # Run an experiment
    AUDIT = "audit"  # Audit something


class DirectiveStatus(Enum):
    """Status of a directive through its lifecycle."""

    ISSUED = "issued"  # Created, sent to target
    ACCEPTED = "accepted"  # Target acknowledged
    IN_PROGRESS = "in_progress"  # Work underway
    TESTING = "testing"  # In Test Track
    FIXING = "fixing"  # In Repair Shop
    COMPLETE = "complete"  # Successfully done
    FAILED = "failed"  # Could not complete


@dataclass
class Directive:
    """A directive issued by City Hall."""

    id: str
    type: DirectiveType
    target_building: str
    description: str
    context: dict
    priority: str  # P0-P3
    status: DirectiveStatus
    issued_at: datetime
    accepted_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    ticket_id: Optional[str] = None  # Factory ticket if created
    swarm_id: Optional[str] = None  # Decision swarm if launched
    research_id: Optional[str] = None  # Library project if research needed
    experiment_id: Optional[str] = None  # Lab experiment if prototyping
    plan_id: Optional[str] = None  # Execution plan if created
    test_ids: list[str] = None  # Test Track tests
    case_ids: list[str] = None  # Repair Shop cases
    error_message: Optional[str] = None
    project_id: Optional[str] = None  # Linked project from registry

    def __post_init__(self):
        if self.test_ids is None:
            self.test_ids = []
        if self.case_ids is None:
            self.case_ids = []

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "type": self.type.value,
            "target_building": self.target_building,
            "description": self.description,
            "context": self.context,
            "priority": self.priority,
            "status": self.status.value,
            "issued_at": self.issued_at.isoformat(),
            "accepted_at": self.accepted_at.isoformat() if self.accepted_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "ticket_id": self.ticket_id,
            "swarm_id": self.swarm_id,
            "research_id": self.research_id,
            "experiment_id": self.experiment_id,
            "plan_id": self.plan_id,
            "test_ids": self.test_ids,
            "case_ids": self.case_ids,
            "error_message": self.error_message,
            "project_id": self.project_id,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Directive":
        """Create from dictionary."""
        return cls(
            id=data["id"],
            type=DirectiveType(data["type"]),
            target_building=data["target_building"],
            description=data["description"],
            context=data.get("context", {}),
            priority=data.get("priority", "P2"),
            status=DirectiveStatus(data["status"]),
            issued_at=datetime.fromisoformat(data["issued_at"]),
            accepted_at=(
                datetime.fromisoformat(data["accepted_at"])
                if data.get("accepted_at")
                else None
            ),
            completed_at=(
                datetime.fromisoformat(data["completed_at"])
                if data.get("completed_at")
                else None
            ),
            ticket_id=data.get("ticket_id"),
            swarm_id=data.get("swarm_id"),
            research_id=data.get("research_id"),
            experiment_id=data.get("experiment_id"),
            plan_id=data.get("plan_id"),
            test_ids=data.get("test_ids", []),
            case_ids=data.get("case_ids", []),
            error_message=data.get("error_message"),
            project_id=data.get("project_id"),
        )

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Directive":
        """Create from SQLite row."""
        return cls(
            id=row["directive_id"],
            type=DirectiveType(row["type"]),
            target_building=row["target_building"],
            description=row["description"],
            context=json.loads(row["context"]) if row["context"] else {},
            priority=row["priority"],
            status=DirectiveStatus(row["status"]),
            issued_at=datetime.fromisoformat(row["issued_at"]),
            accepted_at=(
                datetime.fromisoformat(row["accepted_at"])
                if row["accepted_at"]
                else None
            ),
            completed_at=(
                datetime.fromisoformat(row["completed_at"])
                if row["completed_at"]
                else None
            ),
            ticket_id=row["ticket_id"],
            swarm_id=row["swarm_id"],
            research_id=row["research_id"],
            experiment_id=row["experiment_id"],
            plan_id=row["plan_id"] if "plan_id" in row.keys() else None,
            test_ids=json.loads(row["test_ids"]) if row["test_ids"] else [],
            case_ids=json.loads(row["case_ids"]) if row["case_ids"] else [],
            error_message=row["error_message"],
            project_id=row["project_id"] if "project_id" in row.keys() else None,
        )


class DirectiveIssuer:
    """
    City Hall Directive Issuer.

    Issues directives to Paradise City buildings for implementation.
    Tracks directive lifecycle and enables autonomous self-improvement.
    """

    DEFAULT_DB_PATH = (
        Path.home() / ".autonomous" / "paradise-city" / "controltower" / "directives.db"
    )

    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize the directive issuer.

        Args:
            db_path: Path to SQLite database. Defaults to
                    ~/.autonomous/paradise-city/controltower/directives.db
        """
        self.db_path = Path(db_path) if db_path else self.DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self._slack_channel = None

    @property
    def postal_enabled(self) -> bool:
        """Check if Postal/Slack integration is available for notifications."""
        try:
            if self._slack_channel is None:
                from postal import SlackChannel
                self._slack_channel = SlackChannel()
            return self._slack_channel.enabled
        except Exception:
            return False

    def _notify_directive_created(self, directive_id: str, title: str, target: str, priority: str) -> None:
        """Send notification when a directive is created."""
        if not self.postal_enabled:
            return

        try:
            from postal import CONTROL_CHANNEL

            message = f"New directive: *{title[:100]}*"
            blocks = [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f":control_knobs: *New Directive Created*\n\n*{title[:100]}*",
                    },
                },
                {
                    "type": "context",
                    "elements": [
                        {
                            "type": "mrkdwn",
                            "text": f"*ID:* `{directive_id}` | *Target:* {target} | *Priority:* {priority}",
                        }
                    ],
                },
            ]

            self._slack_channel.send_message(
                channel=CONTROL_CHANNEL,
                text=message,
                blocks=blocks,
            )
        except Exception as e:
            # Log but don't fail directive creation
            print(f"Warning: Could not send creation notification: {e}", file=sys.stderr)

    def _notify_directive_completed(self, directive_id: str, title: str) -> None:
        """Send notification when a directive is completed."""
        if not self.postal_enabled:
            return

        try:
            from postal import CONTROL_CHANNEL

            message = f"Directive completed: *{title[:100]}*"
            blocks = [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f":white_check_mark: *Directive Completed*\n\n*{title[:100]}*",
                    },
                },
                {
                    "type": "context",
                    "elements": [
                        {
                            "type": "mrkdwn",
                            "text": f"*ID:* `{directive_id}`",
                        }
                    ],
                },
            ]

            self._slack_channel.send_message(
                channel=CONTROL_CHANNEL,
                text=message,
                blocks=blocks,
            )
        except Exception as e:
            # Log but don't fail directive completion
            print(f"Warning: Could not send completion notification: {e}", file=sys.stderr)

    def _init_db(self) -> None:
        """Initialize the SQLite database."""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS directives (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    directive_id TEXT UNIQUE NOT NULL,
                    type TEXT NOT NULL,
                    target_building TEXT NOT NULL,
                    description TEXT NOT NULL,
                    context TEXT,
                    priority TEXT DEFAULT 'P2',
                    status TEXT NOT NULL DEFAULT 'issued',
                    issued_at TEXT NOT NULL,
                    accepted_at TEXT,
                    completed_at TEXT,
                    ticket_id TEXT,
                    swarm_id TEXT,
                    research_id TEXT,
                    experiment_id TEXT,
                    plan_id TEXT,
                    test_ids TEXT,
                    case_ids TEXT,
                    error_message TEXT,
                    project_id TEXT
                );

                -- Primary indexes for common queries
                CREATE INDEX IF NOT EXISTS idx_directives_status
                    ON directives(status);
                CREATE INDEX IF NOT EXISTS idx_directives_target
                    ON directives(target_building);
                CREATE INDEX IF NOT EXISTS idx_directives_issued_at
                    ON directives(issued_at);
                
                -- Additional indexes for optimization
                CREATE INDEX IF NOT EXISTS idx_directives_priority
                    ON directives(priority);
                CREATE INDEX IF NOT EXISTS idx_directives_type
                    ON directives(type);
                CREATE INDEX IF NOT EXISTS idx_directives_ticket_id
                    ON directives(ticket_id) WHERE ticket_id IS NOT NULL;
                CREATE INDEX IF NOT EXISTS idx_directives_plan_id
                    ON directives(plan_id) WHERE plan_id IS NOT NULL;
                
                -- Composite indexes for common query patterns
                CREATE INDEX IF NOT EXISTS idx_directives_status_priority
                    ON directives(status, priority);
                CREATE INDEX IF NOT EXISTS idx_directives_target_status
                    ON directives(target_building, status);
                CREATE INDEX IF NOT EXISTS idx_directives_issued_status
                    ON directives(issued_at DESC, status);

            """
            )

            # Add plan_id column if it doesn't exist (migration)
            try:
                conn.execute("SELECT plan_id FROM directives LIMIT 1")
            except sqlite3.OperationalError:
                conn.execute("ALTER TABLE directives ADD COLUMN plan_id TEXT")

            # Add project_id column if it doesn't exist (migration)
            try:
                conn.execute("SELECT project_id FROM directives LIMIT 1")
            except sqlite3.OperationalError:
                conn.execute("ALTER TABLE directives ADD COLUMN project_id TEXT")

            # Project tracking index (created after migration to ensure column exists)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_directives_project_id
                    ON directives(project_id) WHERE project_id IS NOT NULL
            """)

    def _generate_directive_id(self) -> str:
        """Generate a unique directive ID."""
        now = datetime.now(timezone.utc)
        suffix = secrets.token_hex(4).upper()
        return f"DIR-{now.strftime('%Y%m%d')}-{suffix}"

    def _get_postal(self):
        """Get PostalService instance."""
        # Add the project root (parent of postal/) to path, not postal dir itself
        project_root = Path(__file__).parent.parent
        if str(project_root) not in sys.path:
            sys.path.insert(0, str(project_root))
        from postal import PostalService

        return PostalService()

    def _get_swarm_launcher(self):
        """Get SwarmLauncher instance."""
        from swarms import SwarmLauncher

        return SwarmLauncher()

    def _get_library(self):
        """Get Library instance from R&D building."""
        from rnd import Library
        return Library()

    def _get_lab(self):
        """Get Lab instance from R&D building."""
        from rnd import Lab
        return Lab()

    def issue(
        self,
        directive_type: DirectiveType,
        target: str,
        description: str,
        context: Optional[dict] = None,
        priority: str = "P2",
    ) -> str:
        """
        Issue a directive to a building.

        Args:
            directive_type: Type of directive (IMPLEMENT, FIX, etc.)
            target: Target building name
            description: What needs to be done
            context: Additional context for the directive
            priority: Priority level (P0-P3)

        Returns:
            directive_id: Unique ID for tracking

        Raises:
            ValueError: If target building is invalid or priority is invalid
        """
        # Validate priority
        if priority not in ("P0", "P1", "P2", "P3"):
            raise ValueError(f"Invalid priority: {priority}. Must be P0-P3.")

        # Validate target is a known building (v3 Annexes architecture)
        valid_targets = {
            # Command Annex
            "controltower",
            # Port Annex
            "port",
            "customs",
            "immigration",
            "embassy",
            # Factory Annex
            "factory",
            "rnd",
            # QA Annex
            "testtrack",
            "repairshop",
            # Commons Annex
            "memory",
            "museum",
            "locksmith",
            "postal",
            "infrastructure",
            "streetsweeper",
            "jail",
            # Meta-target for self-improvement
            "paradise-city",
        }
        if target.lower() not in valid_targets:
            raise ValueError(f"Unknown building: {target}. Valid: {valid_targets}")

        directive_id = self._generate_directive_id()
        now = datetime.now(timezone.utc)

        # Resolve project_id from context
        project_id = None
        if context:
            # Try explicit project_id first
            project_id = context.get("project_id") or context.get("project")
            if project_id:
                # Normalize to slug format
                project_id = project_id.lower().replace(" ", "-").replace("_", "-")

        # Update project last_activity if we have a project
        if project_id:
            try:
                registry = ProjectRegistry()
                with sqlite3.connect(registry.db_path) as pconn:
                    pconn.execute(
                        "UPDATE projects SET last_activity = ? WHERE project_id = ?",
                        (now.isoformat(), project_id),
                    )
            except Exception as e:
                print(f"Warning: Could not update project activity: {e}", file=sys.stderr)

        # Create directive record
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO directives (
                    directive_id, type, target_building, description,
                    context, priority, status, issued_at, project_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    directive_id,
                    directive_type.value,
                    target.lower(),
                    description,
                    json.dumps(context or {}),
                    priority,
                    DirectiveStatus.ISSUED.value,
                    now.isoformat(),
                    project_id,
                ),
            )

        # Use router to determine routing (if not explicitly specified)
        routing_context = context.copy() if context else {}
        routing_context["priority"] = priority
        
        try:
            try:
                from .router import WorkRouter
            except ImportError:
                from router import WorkRouter
            router = WorkRouter()
            routing_decision = router.route_work(description, routing_context)
            
            # Override target if router suggests different building
            # (but respect explicit target parameter)
            if target == "factory" and routing_decision.primary_building != "factory":
                print(f"Note: Router suggests {routing_decision.primary_building}, "
                      f"but using explicit target: {target}", file=sys.stderr)
        except Exception as e:
            print(f"Warning: Router failed: {e}", file=sys.stderr)
            routing_decision = None

        # For Factory directives, create execution plan via planner
        plan_id = None
        if target.lower() == "factory":
            try:
                try:
                    from .planner import create_plan, review_plan
                    from .coordinator import Coordinator
                except ImportError:
                    from planner import create_plan, review_plan
                    from coordinator import Coordinator
                
                # Create initial plan
                plan = create_plan(
                    directive=description,
                    restaurant=context.get("project", "paradise-city") if context else "paradise-city",
                    cuisine=context.get("tech_stack", "python") if context else "python",
                )
                
                # Set plan goal and initial structure
                plan.goal = description
                plan.constraints = context.get("constraints", []) if context else []

                # Generate phases using phase generator
                try:
                    from .phase_generator import generate_phases, phases_summary
                except ImportError:
                    from phase_generator import generate_phases, phases_summary

                complexity = "medium"
                if routing_decision:
                    complexity = routing_decision.estimated_complexity
                    if routing_decision.primary_station:
                        plan.stations_needed = [routing_decision.primary_station]
                    plan.constraints.append(f"Priority: {routing_decision.priority.name}")
                    plan.constraints.append(f"Complexity: {complexity}")

                # Generate phases from directive description
                plan.phases = generate_phases(
                    directive=description,
                    context=context,
                    complexity=complexity,
                )

                # Extract stations needed from generated phases
                plan.stations_needed = list(set(
                    phase.get("station", "builder") for phase in plan.phases
                ))

                # Add phase summary to constraints
                summary = phases_summary(plan.phases)
                plan.constraints.append(f"Phases: {summary['count']}")
                plan.constraints.append(f"Est. time: {summary['total_time_minutes']}min")
                
                # Planning loop: 3-5 iterations
                coordinator = Coordinator()
                iteration_count = 0
                max_iterations = 5
                
                while iteration_count < max_iterations:
                    iteration_count += 1
                    
                    # Add iteration
                    changes = [f"Iteration {iteration_count}: Refining plan"]
                    if iteration_count == 1:
                        changes.append("Initial plan structure created")
                    
                    plan.add_iteration(changes)
                    
                    # Review plan
                    review_result = review_plan(plan)
                    
                    # If approved or reached minimum iterations, break
                    if review_result.get("approved") or (iteration_count >= 3 and not review_result.get("needs_changes")):
                        break
                
                # Save plan
                plan.save()
                plan_id = plan.id
                
                # Store plan ID in directive
                self._update_directive(directive_id, plan_id=plan_id)
                
                # Send execution plan to Factory
                handoff_id = plan.send_to_factory()
                if handoff_id:
                    print(f"Execution plan {plan_id} sent to Factory via handoff {handoff_id}", file=sys.stderr)
                
            except Exception as e:
                print(f"Warning: Planning failed: {e}", file=sys.stderr)
                # Fall back to simple postal send
                plan_id = None

        # If no execution plan created, send simple directive via Postal
        if not plan_id:
            try:
                postal = self._get_postal()
                postal.send(
                    source="controltower",
                    destination=target.lower(),
                    work_item_id=directive_id,
                    payload={
                        "directive_id": directive_id,
                        "type": directive_type.value,
                        "description": description,
                        "context": context or {},
                        "priority": priority,
                    },
                    context={
                        "source": "controltower",
                        "reason": "directive_issued",
                        "directive_type": directive_type.value,
                    },
                    priority="urgent" if priority == "P0" else "normal",
                )
            except Exception as e:
                # Log but don't fail - directive is recorded
                print(f"Warning: Could not send postal notification: {e}", file=sys.stderr)

        # Send notification about new directive via Slack
        self._notify_directive_created(directive_id, description, target, priority)

        return directive_id

    def self_improve(self, description: str, prototype: bool = False) -> str:
        """
        Special directive for Paradise City to improve itself.

        Orchestrates the full self-improvement flow:
        1. Launch DECISION swarm to assess approach
        2. Have Library research best patterns
        3. Have Lab prototype if needed
        4. Use planner to create execution plan (3-5 iterations)
        5. Use router to determine optimal routing
        6. Issue IMPLEMENT directive to Factory with execution plan
        7. Test Track verifies
        8. Repair Shop fixes if needed

        Args:
            description: What improvement to make
            prototype: Whether to prototype in Lab first (default: False)

        Returns:
            directive_id: Master directive ID for tracking
        """
        # Create the master directive using the enhanced issue() method
        # which now includes planner and router integration
        directive_id = self.issue(
            directive_type=DirectiveType.IMPLEMENT,
            target="factory",
            description=description,
            context={
                "self_improvement": True,
                "prototype_requested": prototype,
                "target_project": "paradise-city",
            },
            priority="P2",
        )

        # Step 1: Launch DECISION swarm to assess approach
        try:
            launcher = self._get_swarm_launcher()
            swarm_id = launcher.launch(
                "DECISION",
                {
                    "target": "paradise-city",
                    "description": description,
                    "question": f"What is the best approach to: {description}?",
                },
            )

            # Run all agents and aggregate
            swarm = launcher.status(swarm_id)
            if swarm:
                for agent in swarm.agents:
                    launcher.run_agent(swarm_id, agent.agent_id)
                launcher.aggregate(swarm_id)

            # Update directive with swarm ID
            self._update_directive(directive_id, swarm_id=swarm_id)

        except Exception as e:
            print(f"Warning: Swarm launch failed: {e}", file=sys.stderr)

        # Step 2: Have Library research patterns
        try:
            library = self._get_library()
            research_id = library.question(
                f"Best practices for: {description}",
                context={
                    "directive_id": directive_id,
                    "domain": "paradise-city",
                    "destination": "factory",
                },
            )
            library.research(research_id)
            self._update_directive(directive_id, research_id=research_id)

        except Exception as e:
            print(f"Warning: Library research failed: {e}", file=sys.stderr)

        # Step 3: Prototype in Lab if requested
        if prototype:
            try:
                lab = self._get_lab()
                experiment_id = lab.sketch(
                    name=f"prototype-{directive_id}",
                    hypothesis=f"Implementing {description} will work",
                    approach=f"Prototype the implementation of: {description}",
                )
                lab.experiment(experiment_id)
                self._update_directive(directive_id, experiment_id=experiment_id)

            except Exception as e:
                print(f"Warning: Lab prototype failed: {e}", file=sys.stderr)

        # The Factory will handle the actual implementation via the execution plan
        # that was already created in issue() method
        # Test Track will verify, Repair Shop will fix if needed
        # Updates flow back to directives via postal handoffs

        return directive_id

    def _update_directive(
        self,
        directive_id: str,
        status: Optional[DirectiveStatus] = None,
        ticket_id: Optional[str] = None,
        swarm_id: Optional[str] = None,
        research_id: Optional[str] = None,
        experiment_id: Optional[str] = None,
        plan_id: Optional[str] = None,
        test_id: Optional[str] = None,
        case_id: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> None:
        """Update directive fields in the database."""
        updates = []
        params = []

        if status is not None:
            updates.append("status = ?")
            params.append(status.value)
            if status == DirectiveStatus.ACCEPTED:
                updates.append("accepted_at = ?")
                params.append(datetime.now(timezone.utc).isoformat())
            elif status in (DirectiveStatus.COMPLETE, DirectiveStatus.FAILED):
                updates.append("completed_at = ?")
                params.append(datetime.now(timezone.utc).isoformat())

        if ticket_id is not None:
            updates.append("ticket_id = ?")
            params.append(ticket_id)

        if swarm_id is not None:
            updates.append("swarm_id = ?")
            params.append(swarm_id)

        if research_id is not None:
            updates.append("research_id = ?")
            params.append(research_id)

        if experiment_id is not None:
            updates.append("experiment_id = ?")
            params.append(experiment_id)

        if plan_id is not None:
            updates.append("plan_id = ?")
            params.append(plan_id)

        if error_message is not None:
            updates.append("error_message = ?")
            params.append(error_message)

        if not updates:
            return

        params.append(directive_id)

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                f"UPDATE directives SET {', '.join(updates)} WHERE directive_id = ?",
                params,
            )

            # Handle list fields separately (append)
            if test_id is not None:
                conn.row_factory = sqlite3.Row
                row = conn.execute(
                    "SELECT test_ids FROM directives WHERE directive_id = ?",
                    (directive_id,),
                ).fetchone()
                current = json.loads(row["test_ids"]) if row["test_ids"] else []
                current.append(test_id)
                conn.execute(
                    "UPDATE directives SET test_ids = ? WHERE directive_id = ?",
                    (json.dumps(current), directive_id),
                )

            if case_id is not None:
                conn.row_factory = sqlite3.Row
                row = conn.execute(
                    "SELECT case_ids FROM directives WHERE directive_id = ?",
                    (directive_id,),
                ).fetchone()
                current = json.loads(row["case_ids"]) if row["case_ids"] else []
                current.append(case_id)
                conn.execute(
                    "UPDATE directives SET case_ids = ? WHERE directive_id = ?",
                    (json.dumps(current), directive_id),
                )

    def accept(self, directive_id: str, ticket_id: str) -> Directive:
        """
        Mark directive as accepted (called by target building).

        Args:
            directive_id: ID of the directive
            ticket_id: ID of the ticket created by the building

        Returns:
            Updated Directive object
        """
        self._update_directive(
            directive_id,
            status=DirectiveStatus.ACCEPTED,
            ticket_id=ticket_id,
        )
        return self.status(directive_id)

    def mark_in_progress(self, directive_id: str) -> Directive:
        """Mark directive as in progress."""
        self._update_directive(directive_id, status=DirectiveStatus.IN_PROGRESS)
        return self.status(directive_id)

    def mark_testing(self, directive_id: str, test_id: str) -> Directive:
        """Mark directive as being tested."""
        self._update_directive(
            directive_id, status=DirectiveStatus.TESTING, test_id=test_id
        )
        return self.status(directive_id)

    def mark_fixing(self, directive_id: str, case_id: str) -> Directive:
        """Mark directive as being fixed."""
        self._update_directive(
            directive_id, status=DirectiveStatus.FIXING, case_id=case_id
        )
        return self.status(directive_id)

    def complete(self, directive_id: str) -> Directive:
        """
        Mark directive as complete.

        Args:
            directive_id: ID of the directive

        Returns:
            Updated Directive object
        """
        # Get directive info before updating for notification
        directive = self.status(directive_id)
        description = directive.description if directive else directive_id

        self._update_directive(directive_id, status=DirectiveStatus.COMPLETE)

        # Send notification about completed directive via Slack
        self._notify_directive_completed(directive_id, description)

        return self.status(directive_id)

    def fail(self, directive_id: str, error: str) -> Directive:
        """
        Mark directive as failed.

        Args:
            directive_id: ID of the directive
            error: Error message

        Returns:
            Updated Directive object
        """
        self._update_directive(
            directive_id, status=DirectiveStatus.FAILED, error_message=error
        )
        return self.status(directive_id)

    def status(self, directive_id: str) -> Optional[Directive]:
        """
        Get directive status.

        Args:
            directive_id: ID of the directive

        Returns:
            Directive object or None if not found
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM directives WHERE directive_id = ?",
                (directive_id,),
            )
            row = cursor.fetchone()
            if row:
                return Directive.from_row(row)
            return None

    def active(self) -> list[Directive]:
        """
        List active directives.

        Returns:
            List of Directive objects not yet complete or failed
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT * FROM directives
                WHERE status NOT IN (?, ?)
                ORDER BY
                    CASE priority WHEN 'P0' THEN 0 WHEN 'P1' THEN 1
                                  WHEN 'P2' THEN 2 ELSE 3 END,
                    issued_at DESC
            """,
                (DirectiveStatus.COMPLETE.value, DirectiveStatus.FAILED.value),
            )

            return [Directive.from_row(row) for row in cursor.fetchall()]

    def history(self, limit: int = 20) -> list[Directive]:
        """
        Get directive history.

        Args:
            limit: Maximum number of directives to return

        Returns:
            List of Directive objects, most recent first
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT * FROM directives
                ORDER BY issued_at DESC
                LIMIT ?
            """,
                (limit,),
            )

            return [Directive.from_row(row) for row in cursor.fetchall()]

    def by_project(self, project_id: str, limit: int = 50) -> list[Directive]:
        """
        Get directives for a specific project.

        Args:
            project_id: The project ID to filter by
            limit: Maximum number of directives to return

        Returns:
            List of Directive objects for the project
        """
        normalized = project_id.lower().replace(" ", "-").replace("_", "-")
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT * FROM directives
                WHERE project_id = ?
                ORDER BY issued_at DESC
                LIMIT ?
            """,
                (normalized, limit),
            )

            return [Directive.from_row(row) for row in cursor.fetchall()]

    def project_stats(self) -> dict[str, dict]:
        """
        Get directive statistics grouped by project.

        Returns:
            Dict of project_id -> {total, completed, failed, active, success_rate}
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT
                    project_id,
                    COUNT(*) as total,
                    SUM(CASE WHEN status = 'complete' THEN 1 ELSE 0 END) as completed,
                    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed,
                    SUM(CASE WHEN status NOT IN ('complete', 'failed') THEN 1 ELSE 0 END) as active
                FROM directives
                WHERE project_id IS NOT NULL
                GROUP BY project_id
                ORDER BY total DESC
            """
            )

            stats = {}
            for row in cursor.fetchall():
                pid = row["project_id"]
                total = row["total"]
                completed = row["completed"]
                stats[pid] = {
                    "total": total,
                    "completed": completed,
                    "failed": row["failed"],
                    "active": row["active"],
                    "success_rate": completed / total if total > 0 else 0.0,
                }

            return stats

    def reissue(self, directive_id: str, priority_bump: bool = False) -> str:
        """
        Re-issue a stale directive with optional priority bump.

        Archives the original directive (marks as FAILED with reissue note),
        then creates a new directive with the same description and context.

        Args:
            directive_id: ID of the stale directive to re-issue
            priority_bump: If True, bump priority one level (P3→P2, P2→P1, etc.)

        Returns:
            New directive ID

        Raises:
            ValueError: If original directive not found
        """
        original = self.get(directive_id)
        if original is None:
            raise ValueError(f"Directive {directive_id} not found")

        # Determine new priority
        new_priority = original.priority
        if priority_bump:
            bump_map = {"P3": "P2", "P2": "P1", "P1": "P0", "P0": "P0"}
            new_priority = bump_map.get(original.priority, original.priority)

        # Mark original as failed with reissue note
        try:
            self.update_status(
                directive_id,
                DirectiveStatus.FAILED,
                error_message=f"Stale — re-issued as new directive (priority_bump={priority_bump})",
            )
        except Exception:
            pass  # Best-effort — original may already be in terminal state

        # Build context for the new directive
        reissue_context = dict(original.context or {})
        reissue_context["reissued_from"] = directive_id
        reissue_context["reissue_priority_bumped"] = priority_bump

        # Issue replacement
        new_id = self.issue(
            directive_type=original.type,
            target=original.target_building,
            description=original.description,
            context=reissue_context,
            priority=new_priority,
        )

        self.logger.info(
            "Re-issued %s → %s (priority %s → %s)",
            directive_id, new_id, original.priority, new_priority,
        )
        return new_id

    def archive_stale(self, max_age_days: int = 7) -> int:
        """
        Archive directives older than max_age_days that are complete/failed.

        Moves old directives to archived_directives table.

        Args:
            max_age_days: Maximum age in days before archiving

        Returns:
            Number of directives archived
        """
        from datetime import timedelta

        cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
        cutoff_str = cutoff.isoformat()

        with sqlite3.connect(self.db_path) as conn:
            # Create archive table if not exists
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS archived_directives (
                    id TEXT PRIMARY KEY,
                    data TEXT,
                    archived_at TEXT
                )
            """
            )

            # Find directives to archive
            cursor = conn.execute(
                """
                SELECT * FROM directives
                WHERE status IN ('complete', 'failed')
                AND issued_at < ?
            """,
                (cutoff_str,),
            )
            conn.row_factory = sqlite3.Row
            rows = cursor.fetchall()

            if not rows:
                return 0

            # Archive each directive
            archived = 0
            for row in rows:
                directive_id = row["id"] if isinstance(row, sqlite3.Row) else row[0]
                data = json.dumps(dict(row)) if isinstance(row, sqlite3.Row) else json.dumps(row)
                try:
                    conn.execute(
                        "INSERT OR REPLACE INTO archived_directives (id, data, archived_at) VALUES (?, ?, ?)",
                        (directive_id, data, datetime.now(timezone.utc).isoformat()),
                    )
                    conn.execute("DELETE FROM directives WHERE id = ?", (directive_id,))
                    archived += 1
                except sqlite3.Error:
                    continue

            conn.commit()
            return archived

    def clear_archived(self, max_age_days: int = 30) -> int:
        """
        Permanently delete archived directives older than max_age_days.

        Args:
            max_age_days: Maximum archive age in days before deletion

        Returns:
            Number of directives deleted
        """
        from datetime import timedelta

        cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
        cutoff_str = cutoff.isoformat()

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "DELETE FROM archived_directives WHERE archived_at < ?",
                (cutoff_str,),
            )
            return cursor.rowcount


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="City Hall Directive Issuer - Autonomous Self-Improvement",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s issue --type implement --target factory --desc "Add feature X"
  %(prog)s self-improve "Add verbose logging to postal.py"
  %(prog)s self-improve "Add verbose logging" --prototype
  %(prog)s status --directive DIR-20260123-ABCD1234
  %(prog)s active
  %(prog)s complete --directive DIR-20260123-ABCD1234
  %(prog)s history
        """,
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # issue command
    issue_parser = subparsers.add_parser("issue", help="Issue a directive")
    issue_parser.add_argument(
        "--type",
        "-t",
        required=True,
        choices=["implement", "fix", "research", "experiment", "audit"],
        help="Directive type",
    )
    issue_parser.add_argument(
        "--target", "-T", required=True, help="Target building"
    )
    issue_parser.add_argument(
        "--desc", "-d", required=True, help="Description of what to do"
    )
    issue_parser.add_argument(
        "--context", "-c", default="{}", help="JSON context object"
    )
    issue_parser.add_argument(
        "--priority",
        "-p",
        default="P2",
        choices=["P0", "P1", "P2", "P3"],
        help="Priority level",
    )

    # self-improve command
    improve_parser = subparsers.add_parser(
        "self-improve", help="Issue self-improvement directive"
    )
    improve_parser.add_argument("description", help="What to improve")
    improve_parser.add_argument(
        "--prototype", action="store_true", help="Run Lab prototype first"
    )

    # status command
    status_parser = subparsers.add_parser("status", help="Get directive status")
    status_parser.add_argument("--directive", "-d", required=True, help="Directive ID")

    # active command
    subparsers.add_parser("active", help="List active directives")

    # complete command
    complete_parser = subparsers.add_parser("complete", help="Mark directive complete")
    complete_parser.add_argument("--directive", "-d", required=True, help="Directive ID")

    # fail command
    fail_parser = subparsers.add_parser("fail", help="Mark directive failed")
    fail_parser.add_argument("--directive", "-d", required=True, help="Directive ID")
    fail_parser.add_argument("--error", "-e", required=True, help="Error message")

    # history command
    history_parser = subparsers.add_parser("history", help="Show directive history")
    history_parser.add_argument(
        "--limit", "-n", type=int, default=20, help="Number of directives to show"
    )

    args = parser.parse_args()
    issuer = DirectiveIssuer()

    if args.command == "issue":
        try:
            context = json.loads(args.context)
            directive_id = issuer.issue(
                directive_type=DirectiveType(args.type),
                target=args.target,
                description=args.desc,
                context=context,
                priority=args.priority,
            )
            print(f"Directive issued: {directive_id}")
            print(f"  Type: {args.type}")
            print(f"  Target: {args.target}")
            print(f"  Priority: {args.priority}")
            print(f"  Description: {args.desc}")
        except (json.JSONDecodeError, ValueError) as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "self-improve":
        directive_id = issuer.self_improve(
            args.description,
            prototype=args.prototype,
        )
        print(f"Self-improvement directive issued: {directive_id}")
        print(f"  Description: {args.description}")
        print(f"  Prototype: {args.prototype}")
        directive = issuer.status(directive_id)
        if directive:
            if directive.swarm_id:
                print(f"  Swarm: {directive.swarm_id}")
            if directive.research_id:
                print(f"  Research: {directive.research_id}")
            if directive.experiment_id:
                print(f"  Experiment: {directive.experiment_id}")

    elif args.command == "status":
        directive = issuer.status(args.directive)
        if directive:
            print(json.dumps(directive.to_dict(), indent=2))
        else:
            print(f"Directive not found: {args.directive}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "active":
        directives = issuer.active()
        if directives:
            print(f"Active directives ({len(directives)}):\n")
            for d in directives:
                print(f"  [{d.priority}] {d.id}: {d.description[:50]}...")
                print(f"       Target: {d.target_building}")
                print(f"       Type: {d.type.value}")
                print(f"       Status: {d.status.value}")
                if d.ticket_id:
                    print(f"       Ticket: {d.ticket_id}")
                print()
        else:
            print("No active directives")

    elif args.command == "complete":
        directive = issuer.complete(args.directive)
        print(f"Directive completed: {args.directive}")
        print(f"  Status: {directive.status.value}")
        print(f"  Completed at: {directive.completed_at.isoformat()}")

    elif args.command == "fail":
        directive = issuer.fail(args.directive, args.error)
        print(f"Directive failed: {args.directive}")
        print(f"  Status: {directive.status.value}")
        print(f"  Error: {args.error}")

    elif args.command == "history":
        directives = issuer.history(args.limit)
        if directives:
            print(f"Directive history (last {len(directives)}):\n")
            for d in directives:
                status_marker = {
                    DirectiveStatus.ISSUED: "[ISSUED]",
                    DirectiveStatus.ACCEPTED: "[ACCEPTED]",
                    DirectiveStatus.IN_PROGRESS: "[WORKING]",
                    DirectiveStatus.TESTING: "[TESTING]",
                    DirectiveStatus.FIXING: "[FIXING]",
                    DirectiveStatus.COMPLETE: "[DONE]",
                    DirectiveStatus.FAILED: "[FAILED]",
                }.get(d.status, d.status.value)
                print(f"  {d.id} {status_marker}: {d.description[:40]}...")
                print(f"       Target: {d.target_building}, Type: {d.type.value}")
                print(f"       Issued: {d.issued_at.strftime('%Y-%m-%d %H:%M')}")
                print()
        else:
            print("No directive history")


if __name__ == "__main__":
    main()
