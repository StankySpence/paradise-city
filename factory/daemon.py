#!/usr/bin/env python3
"""
Factory Daemon

The continuously running daemon that orchestrates everything:
- Polls for pending tickets
- Checks pass timeouts
- Monitors heartbeats
- Runs escalation checks
- Updates heat levels
- Checks trust promotions
- Updates dashboard
- Processes directives from City Hall

Usage:
    python daemon.py start                  # Run daemon (foreground)
    python daemon.py start --background     # Run daemon (background, writes PID)
    python daemon.py stop                   # Stop background daemon
    python daemon.py status                 # Check if daemon running
    python daemon.py --test-mode            # Run for 60 seconds then exit

The daemon writes to ~/.autonomous/factory/daemon.log with timestamps.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import signal
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

# Security validation
try:
    from core.schemas import DirectivePayload
except ImportError:
    from ..core.schemas import DirectivePayload

# Factory modules - support both package and standalone usage
try:
    from .dashboard import get_full_status
    from .heartbeat import HeartbeatManager
    from .heat import HeatManager
    from .orchestrator import PLATES_DIR, TICKETS_DIR, Orchestrator, Ticket, TicketStatus
    from .passes import PassManager, PassStatus
except ImportError:
    from heartbeat import HeartbeatManager
    from heat import HeatManager
    from orchestrator import TICKETS_DIR, Orchestrator, Ticket, TicketStatus
    from passes import PassManager

    from dashboard import get_full_status

# Escalation and Trust from Control Tower (canonical location)
try:
    from controltower.escalation import EscalationAction, EscalationEngine
    from controltower.trust import TrustManager
except ImportError:
    EscalationAction = None
    EscalationEngine = None
    TrustManager = None

# Control Tower integration (lazy load)
_ct_trust_manager = None
_work_registry = None
_memory_instance = None
_reflection_agent = None


def get_ct_trust_manager():
    """Get Control Tower's TrustManager for trust level enforcement."""
    global _ct_trust_manager
    if _ct_trust_manager is None:
        try:
            from controltower.trust import get_trust_manager

            _ct_trust_manager = get_trust_manager()
        except ImportError:
            _ct_trust_manager = None
    return _ct_trust_manager


def get_work_registry():
    """Get WorkRegistry for conflict detection."""
    global _work_registry
    if _work_registry is None:
        try:
            from controltower.registry import get_registry

            _work_registry = get_registry()
        except ImportError:
            _work_registry = None
    return _work_registry


def get_memory():
    """Get Memory v2 for FSRS-6 review."""
    global _memory_instance
    if _memory_instance is None:
        try:
            from memory.v2 import Memory

            _memory_instance = Memory()
        except ImportError:
            _memory_instance = None
    return _memory_instance


def get_reflection_agent():
    """Get ReflectionAgent for periodic self-improvement."""
    global _reflection_agent
    if _reflection_agent is None:
        try:
            from controltower.reflection import ReflectionAgent

            _reflection_agent = ReflectionAgent()
        except ImportError:
            _reflection_agent = None
    return _reflection_agent


# Paradise City paths
PARADISE_CITY_ROOT = Path.home() / ".autonomous" / "paradise-city"
POSTAL_INBOX = PARADISE_CITY_ROOT / "postal" / "inbox" / "factory"

# Grid integration (lazy load)
_grid = None


def get_grid():
    """Lazily load Grid for pub/sub (graceful if unavailable)."""
    global _grid
    if _grid is None:
        try:
            from controltower.grid import get_grid as _get_grid

            _grid = _get_grid(persist=True)
        except ImportError:
            _grid = None
    return _grid


# Immigration spawn interface (lazy load)
_spawn_manager = None


def get_spawn_manager():
    """Lazily load SpawnManager from Immigration for agent spawning."""
    global _spawn_manager
    if _spawn_manager is None:
        try:
            from immigration.spawn_interface import get_spawn_manager as _get_spawn_manager

            _spawn_manager = _get_spawn_manager()
        except ImportError as e:
            logging.getLogger(__name__).warning(f"Immigration spawn interface unavailable: {e}")
            _spawn_manager = None
    return _spawn_manager


def publish_event(topic: str, data: dict, source: str = "factory"):
    """Publish event to Grid (fire-and-forget)."""
    grid = get_grid()
    if grid:
        try:
            grid.publish_sync(topic, data, source)
        except Exception:
            pass  # Graceful degradation


# Configuration
FACTORY_ROOT = Path.home() / ".autonomous" / "factory"
DAEMON_PID_FILE = FACTORY_ROOT / "daemon.pid"
DAEMON_LOG_FILE = FACTORY_ROOT / "daemon.log"
DAEMON_STATUS_FILE = FACTORY_ROOT / "daemon_status.json"
DAEMON_CHECKPOINT_FILE = FACTORY_ROOT / "checkpoint.json"
TICK_INTERVAL = 10  # seconds
REFLECTION_INTERVAL = 360  # ticks (~1 hour at 10s/tick)
MEMORY_REVIEW_BATCH = 5  # Max memories to review per tick
MIN_DUE_FOR_REFLECTION = 3  # Minimum due memories to trigger reflection
SHUTDOWN_WORKER_WAIT_SECONDS = 60  # Max time to wait for workers during shutdown


def setup_logging() -> logging.Logger:
    """Set up daemon logging with rotation."""
    from logging.handlers import RotatingFileHandler

    DAEMON_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("factory_daemon")
    logger.setLevel(logging.INFO)

    # Rotating file handler: 5MB max, keep 3 backups
    fh = RotatingFileHandler(
        DAEMON_LOG_FILE,
        maxBytes=5 * 1024 * 1024,  # 5MB
        backupCount=3,
    )
    fh.setLevel(logging.INFO)

    # Console handler (for foreground mode)
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)

    # Formatter
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )
    fh.setFormatter(formatter)
    ch.setFormatter(formatter)

    logger.addHandler(fh)
    logger.addHandler(ch)

    return logger


class FactoryDaemon:
    """The main Factory orchestration daemon."""

    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or setup_logging()

        # Initialize all managers
        self.orchestrator = Orchestrator()
        self.pass_manager = PassManager()
        self.heat_manager = HeatManager()
        self.escalation_engine = EscalationEngine()
        self.trust_manager = TrustManager()
        self.heartbeat_manager = HeartbeatManager()

        # State
        self.running = False
        self._shutdown_flag = False
        self.ticks = 0
        self.start_time: Optional[datetime] = None

        # Stats for current run
        self.stats = {
            "tickets_processed": 0,
            "escalations_triggered": 0,
            "passes_expired": 0,
            "workers_terminated": 0,
            "trust_changes": 0,
            "directives_processed": 0,
            "memories_reviewed": 0,
            "reflections_triggered": 0,
        }

    def start(self, test_mode: bool = False):
        """Start the daemon loop."""
        self.running = True
        self._shutdown_flag = False
        self.start_time = datetime.now()
        self.ticks = 0

        self.logger.info("Factory daemon starting...")
        self.logger.info(f"PID: {os.getpid()}")
        self.logger.info(f"Test mode: {test_mode}")

        # Write PID file
        DAEMON_PID_FILE.parent.mkdir(parents=True, exist_ok=True)
        DAEMON_PID_FILE.write_text(str(os.getpid()))

        # Set up signal handlers
        signal.signal(signal.SIGTERM, self._handle_shutdown)
        signal.signal(signal.SIGINT, self._handle_shutdown)

        # Subscribe Trust to Grid completion events
        try:
            from controltower.trust import subscribe_to_grid

            subscribe_to_grid()
            self.logger.info("Trust subscribed to Grid events")
        except Exception as e:
            self.logger.warning(f"Failed to subscribe Trust to Grid: {e}")

        # Restore checkpoint from previous run if available
        restored = self._restore_checkpoint()
        if restored:
            self.logger.info("Restored daemon state from checkpoint")

        # Resume any suspended tickets from previous shutdown (Gap 7.2)
        resumed = self._resume_suspended_tickets()
        if resumed > 0:
            self.logger.info(f"Resumed {resumed} suspended tickets from previous shutdown")

        try:
            while self.running:
                self.tick()
                self.ticks += 1

                # Exit after 6 ticks (60 seconds) in test mode
                if test_mode and self.ticks >= 6:
                    self.logger.info(f"Test mode complete after {self.ticks} ticks")
                    break

                time.sleep(TICK_INTERVAL)

        except Exception as e:
            self.logger.error(f"Daemon error: {e}")
            raise
        finally:
            self._cleanup()

    def tick(self):
        """One iteration of the daemon loop."""
        tick_start = datetime.now()
        self.logger.info(f"Tick {self.ticks + 1} starting...")

        try:
            # 1. Process directives from City Hall
            directives_count = self.process_directives()

            # 2. Process pending tickets
            tickets_count = self.process_tickets()

            # 3. Check pass timeouts
            passes_count = self.check_passes()

            # 4. Monitor heartbeats
            heartbeat_count = self.check_heartbeats()

            # 5. Run escalation checks
            escalation_count = self.run_escalations()

            # 6. Update heat levels
            self.update_heat()

            # 7. Check trust promotions
            trust_count = self.check_trust()

            # 8. Review due memories (FSRS-6)
            memory_count = self.review_memories()

            # 9. Check if reflection is due
            reflection_count = self.check_reflection()

            # 10. Update dashboard
            self.update_dashboard()

            elapsed = (datetime.now() - tick_start).total_seconds()
            self.logger.info(
                f"Tick {self.ticks + 1} complete in {elapsed:.2f}s: "
                f"directives={directives_count}, tickets={tickets_count}, passes={passes_count}, "
                f"heartbeats={heartbeat_count}, escalations={escalation_count}, "
                f"trust={trust_count}, memories={memory_count}, reflections={reflection_count}"
            )

        except Exception as e:
            self.logger.error(f"Error in tick {self.ticks + 1}: {e}")

    def process_directives(self) -> int:
        """Process directives from City Hall via Postal inbox."""
        count = 0

        if not POSTAL_INBOX.exists():
            return count

        for handoff_file in POSTAL_INBOX.glob("*.json"):
            try:
                data = json.loads(handoff_file.read_text())
                payload = data.get("payload", {})
                context = data.get("context", {})
                message_type = payload.get("type")

                # Handle directive from Control Tower
                if (
                    context.get("source") == "controltower"
                    and context.get("reason") == "directive_issued"
                ):
                    directive_id = payload.get("directive_id")
                    directive_type = payload.get("type")
                    description = payload.get("description")
                    priority = payload.get("priority", "P2")
                    topics = payload.get("topics", [])  # For conflict detection

                    # SECURITY: Validate directive payload before processing
                    try:
                        validated_directive = DirectivePayload(
                            id=directive_id or "",
                            title=directive_type or "",
                            content=description or "",
                            priority=priority,
                            source=context.get("source", "unknown"),
                        )
                        # Use sanitized content
                        description = validated_directive.content
                    except ValueError as e:
                        self.logger.error(f"Invalid directive rejected: {e}")
                        try:
                            handoff_file.unlink()
                        except FileNotFoundError:
                            pass
                        continue

                    self.logger.info(
                        f"Received directive {directive_id}: {directive_type} - {description[:50]}..."
                    )

                    # Check for conflicts before creating ticket (WorkRegistry)
                    registry = get_work_registry()
                    if registry and topics:
                        conflicts = registry.check_conflicts(topics)
                        if conflicts:
                            conflict = conflicts[0]
                            self.logger.warning(
                                f"CONFLICT: Directive {directive_id} blocked - "
                                f"{conflict.building} already working on {conflict.topics}"
                            )
                            # Skip this directive - don't create duplicate work
                            try:
                                handoff_file.unlink()
                            except FileNotFoundError:
                                pass
                            continue

                    # Check agent trust level for P0 tasks (Trust Ladder enforcement)
                    agent_id = context.get("agent_id")
                    if priority == "P0" and agent_id:
                        trust_mgr = get_ct_trust_manager()
                        if trust_mgr and trust_mgr.requires_review(agent_id, priority=0):
                            self.logger.info(
                                f"Trust check: P0 directive {directive_id} from {agent_id} requires review"
                            )
                            # Create human review request
                            review_path = (
                                FACTORY_ROOT
                                / "escalations"
                                / "trust_review"
                                / f"{directive_id}.json"
                            )
                            review_path.parent.mkdir(parents=True, exist_ok=True)
                            review_path.write_text(
                                json.dumps(
                                    {
                                        "directive_id": directive_id,
                                        "agent_id": agent_id,
                                        "priority": priority,
                                        "description": description,
                                        "reason": "Trust level requires P0 review",
                                        "created_at": datetime.now().isoformat(),
                                    },
                                    indent=2,
                                )
                            )
                            # Still proceed but flagged for review

                    # Create a ticket from the directive
                    ticket = self.orchestrator.create_ticket(
                        description=description,
                        priority=priority,
                    )

                    # Route the ticket
                    station = self.orchestrator.route_ticket(ticket)

                    self.logger.info(
                        f"Created ticket {ticket.id} from directive {directive_id}, routed to {station}"
                    )

                    # Register work in WorkRegistry for conflict detection
                    if registry and topics:
                        registry.register_work(
                            building="factory",
                            work_id=ticket.id,
                            topics=topics,
                            description=description[:100],
                        )

                    # Publish Grid event
                    publish_event(
                        "factory.ticket.created",
                        {
                            "ticket_id": ticket.id,
                            "directive_id": directive_id,
                            "station": station,
                            "priority": priority,
                        },
                    )

                    # Notify Control Tower that directive was accepted
                    self._accept_directive(directive_id, ticket.id)

                    # Mark the handoff as delivered
                    self._deliver_handoff(data.get("handoff_id"))

                    # Remove the inbox file (handle race condition)
                    try:
                        handoff_file.unlink()
                    except FileNotFoundError:
                        pass  # Already deleted
                    count += 1

                # Handle execution_plan from Control Tower
                elif message_type == "execution_plan":
                    plan_id = payload.get("plan", {}).get("plan_id")
                    directive_id = payload.get("plan", {}).get("directive_id")
                    goal = payload.get("plan", {}).get("goal", "")
                    priority = payload.get("plan", {}).get("priority", "P2")

                    self.logger.info(
                        f"Received execution plan {plan_id} for directive {directive_id}: {goal[:50]}..."
                    )

                    # Create a ticket from the execution plan
                    ticket = self.orchestrator.create_ticket(
                        description=goal,
                        priority=priority,
                    )

                    # Route the ticket
                    station = self.orchestrator.route_ticket(ticket)

                    self.logger.info(
                        f"Created ticket {ticket.id} from execution plan {plan_id}, routed to {station}"
                    )

                    # Publish Grid event
                    publish_event(
                        "factory.ticket.created",
                        {
                            "ticket_id": ticket.id,
                            "plan_id": plan_id,
                            "directive_id": directive_id,
                            "station": station,
                            "priority": priority,
                        },
                    )

                    # Send acceptance back to Control Tower
                    self._accept_execution_plan(plan_id, ticket.id)

                    # Mark the handoff as delivered
                    self._deliver_handoff(data.get("handoff_id"))

                    # Remove the inbox file (handle race condition)
                    try:
                        handoff_file.unlink()
                    except FileNotFoundError:
                        pass  # Already deleted
                    count += 1

                # Handle fix_verified from Repair Shop - CLOSED LOOP INTEGRATION
                elif (
                    context.get("source") == "repairshop"
                    and context.get("reason") == "fix_verified"
                ):
                    case_id = payload.get("case_id")
                    ticket_id = payload.get("ticket_id")
                    status = context.get("status")

                    self.logger.info(
                        f"Received fix verification from RepairShop: case={case_id}, ticket={ticket_id}, status={status}"
                    )

                    if status == "resolved":
                        # Fix was successful - mark ticket as completed
                        self._complete_ticket_from_fix(ticket_id, case_id, payload)
                    else:
                        # Fix failed or was escalated - may need re-queuing
                        self.logger.warning(
                            f"Fix for ticket {ticket_id} was not resolved (status={status})"
                        )

                    # Publish Grid event
                    publish_event(
                        "factory.ticket.fix_verified",
                        {
                            "ticket_id": ticket_id,
                            "case_id": case_id,
                            "status": status,
                        },
                    )

                    # Mark the handoff as delivered and remove file
                    self._deliver_handoff(data.get("handoff_id"))
                    try:
                        handoff_file.unlink()
                    except FileNotFoundError:
                        pass
                    count += 1

            except (json.JSONDecodeError, KeyError) as e:
                self.logger.warning(f"Error processing handoff {handoff_file}: {e}")

        self.stats["directives_processed"] += count
        return count

    def _accept_directive(self, directive_id: str, ticket_id: str) -> None:
        """Notify Control Tower that a directive was accepted."""
        try:
            # Import directive issuer from controltower
            controltower_path = Path(__file__).parent.parent / "controltower"
            if str(controltower_path) not in sys.path:
                sys.path.insert(0, str(controltower_path))
            from directives import DirectiveIssuer

            issuer = DirectiveIssuer()
            issuer.accept(directive_id, ticket_id)
            self.logger.info(f"Accepted directive {directive_id} with ticket {ticket_id}")

        except ImportError:
            self.logger.warning("Could not import DirectiveIssuer")
        except Exception as e:
            self.logger.warning(f"Failed to accept directive {directive_id}: {e}")

    def _accept_execution_plan(self, plan_id: str, ticket_id: str) -> None:
        """Notify Control Tower that an execution plan was accepted."""
        try:
            # Send acceptance message back to Control Tower via Postal
            # Add project root to path, not postal dir itself
            project_root = Path(__file__).parent.parent
            if str(project_root) not in sys.path:
                sys.path.insert(0, str(project_root))
            from postal import PostalService

            postal = PostalService()
            postal.send(
                source="factory",
                destination="controltower",
                work_item_id=plan_id,
                payload={
                    "type": "plan_accepted",
                    "plan_id": plan_id,
                    "ticket_id": ticket_id,
                    "status": "accepted",
                },
                context={"source": "factory", "reason": "execution_plan_accepted"},
                priority="normal",
            )
            self.logger.info(f"Accepted execution plan {plan_id} with ticket {ticket_id}")

        except ImportError:
            self.logger.warning("Could not import PostalService")
        except Exception as e:
            self.logger.warning(f"Failed to accept execution plan {plan_id}: {e}")

    def _deliver_handoff(self, handoff_id: str) -> None:
        """Mark a postal handoff as delivered."""
        if not handoff_id:
            return

        try:
            # Add project root to path, not postal dir itself
            project_root = Path(__file__).parent.parent
            if str(project_root) not in sys.path:
                sys.path.insert(0, str(project_root))
            from postal import PostalService

            postal = PostalService()
            postal.deliver(handoff_id)

        except ImportError:
            pass
        except Exception as e:
            self.logger.warning(f"Failed to deliver handoff {handoff_id}: {e}")

    def _complete_ticket_from_fix(self, ticket_id: str, case_id: str, fix_data: dict) -> None:
        """
        Complete a ticket after RepairShop verified the fix.

        This closes the Test→Repair→Factory loop:
        1. TestTrack runs test → fails → sends to RepairShop
        2. RepairShop diagnoses → recommends fix → fix applied → sends back to TestTrack
        3. TestTrack verifies → passes → RepairShop sends fix_verified to Factory
        4. Factory marks ticket as completed (THIS METHOD)
        """
        try:
            # Find the ticket in active directory
            ticket_file = TICKETS_DIR / "active" / f"{ticket_id}.json"
            if not ticket_file.exists():
                # Try other locations
                for subdir in ["pending", "blocked"]:
                    alt_file = TICKETS_DIR / subdir / f"{ticket_id}.json"
                    if alt_file.exists():
                        ticket_file = alt_file
                        break

            if not ticket_file.exists():
                self.logger.warning(f"Ticket {ticket_id} not found for fix completion")
                return

            # Load and update ticket
            ticket = Ticket.from_file(ticket_file)
            ticket.status = TicketStatus.COMPLETED
            ticket.completed_at = datetime.now()
            ticket.metadata["repair_case_id"] = case_id
            ticket.metadata["fix_verified_at"] = datetime.now().isoformat()

            # Save to completed directory
            completed_dir = TICKETS_DIR / "completed"
            completed_dir.mkdir(parents=True, exist_ok=True)
            completed_file = completed_dir / f"{ticket_id}.json"
            completed_file.write_text(json.dumps(ticket.to_dict(), indent=2))

            # Remove from previous location
            if ticket_file.exists():
                ticket_file.unlink()

            self.logger.info(
                f"Ticket {ticket_id} completed after fix verification (case={case_id})"
            )

            # Complete work in WorkRegistry (removes from active tracking)
            registry = get_work_registry()
            if registry:
                registry.complete_work(ticket_id)

            # Record success for trust tracking
            agent_id = ticket.metadata.get("agent_id")
            if agent_id:
                trust_mgr = get_ct_trust_manager()
                if trust_mgr:
                    trust_mgr.record_outcome(agent_id, "success")
                    self.logger.debug(f"Recorded success for agent {agent_id}")

            # Publish completion event
            publish_event(
                "factory.ticket.completed",
                {
                    "ticket_id": ticket_id,
                    "case_id": case_id,
                    "via": "repair_shop_fix",
                },
            )

        except Exception as e:
            self.logger.error(f"Failed to complete ticket {ticket_id} from fix: {e}")

    def process_tickets(self) -> int:
        """Route pending tickets, check active ones."""
        count = 0
        pending_dir = TICKETS_DIR / "pending"

        if pending_dir.exists():
            for ticket_file in pending_dir.glob("*.json"):
                try:
                    data = json.loads(ticket_file.read_text())
                    ticket = Ticket.from_dict(data)

                    # Route if not yet routed
                    if ticket.status == TicketStatus.PENDING and not ticket.station:
                        station = self.orchestrator.route_ticket(ticket)
                        self.logger.info(f"Routed ticket {ticket.id[:8]} to {station}")

                        # Spawn agent to execute the ticket
                        spawn_result = self._spawn_agent_for_ticket(ticket, station)
                        if spawn_result:
                            self.logger.info(
                                f"Spawned worker {spawn_result} for ticket {ticket.id[:8]}"
                            )
                        else:
                            self.logger.warning(
                                f"Failed to spawn worker for ticket {ticket.id[:8]}"
                            )

                        count += 1

                except (json.JSONDecodeError, KeyError) as e:
                    self.logger.warning(f"Error processing {ticket_file}: {e}")

        # Check active tickets for threshold violations
        active_dir = TICKETS_DIR / "active"
        if active_dir.exists():
            for ticket_file in active_dir.glob("*.json"):
                try:
                    data = json.loads(ticket_file.read_text())
                    violations = self.orchestrator.check_thresholds(Ticket.from_dict(data))

                    for v in violations:
                        if "EXCEEDED" in v:
                            ticket = Ticket.from_dict(data)
                            self.orchestrator.abort_ticket(ticket, v)
                            self.logger.warning(f"Aborted ticket {data['id'][:8]}: {v}")
                            count += 1
                            break

                except (json.JSONDecodeError, KeyError) as e:
                    self.logger.warning(f"Error checking {ticket_file}: {e}")

        self.stats["tickets_processed"] += count
        return count

    def _spawn_agent_for_ticket(self, ticket: Ticket, station: str) -> Optional[str]:
        """
        Spawn an agent via Immigration to execute a ticket.

        Args:
            ticket: The ticket to execute
            station: The station (building) the ticket was routed to

        Returns:
            Worker ID if spawn successful, None otherwise
        """
        spawn_manager = get_spawn_manager()
        if not spawn_manager:
            self.logger.warning("Immigration spawn manager not available")
            return None

        try:
            # Import here to avoid circular imports
            from immigration.spawn_interface import SpawnRequest, request_spawn_sync

            request = SpawnRequest(
                ticket_id=ticket.id,
                description=ticket.description,
                building=station,
                priority=ticket.priority.value
                if hasattr(ticket.priority, "value")
                else str(ticket.priority),
                model="sonnet",  # Default model, could be configurable
                context=ticket.metadata or {},
                requestor="factory",
            )

            result = request_spawn_sync(request)

            if result.success:
                # Shadow Worker Integration: spawn parallel shadow for P0/P1 tickets
                self._maybe_spawn_shadow(ticket, station, result.worker_id)
                # Update ticket with worker info
                ticket.metadata = ticket.metadata or {}
                ticket.metadata["worker_id"] = result.worker_id
                ticket.metadata["process_id"] = result.process_id
                ticket.metadata["spawn_time"] = datetime.now().isoformat()

                # Save updated ticket
                active_dir = TICKETS_DIR / "active"
                active_path = active_dir / f"{ticket.id}.json"
                if active_path.exists():
                    active_path.write_text(json.dumps(ticket.to_dict(), indent=2))

                # Publish spawn event
                publish_event(
                    "factory.ticket.spawned",
                    {
                        "ticket_id": ticket.id,
                        "worker_id": result.worker_id,
                        "building": station,
                    },
                )

                return result.worker_id
            else:
                self.logger.error(f"Spawn failed for ticket {ticket.id}: {result.error}")
                return None

        except Exception as e:
            self.logger.error(f"Error spawning agent for ticket {ticket.id}: {e}")
            return None

    def _maybe_spawn_shadow(self, ticket: Ticket, station: str, primary_worker_id: str):
        """
        Spawn shadow worker if ticket qualifies for parallel verification.

        Shadow workers run the same task independently to catch lazy implementations.
        Triggered for: P0 always, P1 always, P2 20% sample.
        """
        try:
            from testtrack.shadow import get_shadow_manager

            shadow_mgr = get_shadow_manager()
            # Pass ticket as dict for should_shadow (expects dict with 'priority' key)
            ticket_dict = (
                ticket.to_dict()
                if hasattr(ticket, "to_dict")
                else {"priority": str(ticket.priority)}
            )
            if not shadow_mgr.should_shadow(ticket_dict):
                return  # Not selected for shadowing

            # Assign and start shadow
            shadow_id = shadow_mgr.assign_shadow(
                ticket_id=ticket.id,
                primary_worker_id=primary_worker_id,
                building=station,
            )

            if shadow_id:
                shadow_mgr.start_shadow(shadow_id)
                self.logger.info(f"Shadow worker {shadow_id} spawned for ticket {ticket.id}")

        except ImportError:
            pass  # Shadow module not available
        except Exception as e:
            self.logger.warning(f"Shadow spawn failed for {ticket.id}: {e}")
            # Non-blocking: primary continues even if shadow fails

    def check_passes(self) -> int:
        """Check for timed-out passes, escalate to dispatcher."""
        count = 0

        # Check for expired passes
        expired = self.pass_manager.check_timeouts()

        for pass_id in expired:
            self.logger.warning(f"Pass {pass_id} expired, escalating to dispatcher")

            # Get pass details for escalation
            pass_obj = self.pass_manager._load_pass(pass_id)
            if pass_obj:
                self.escalation_engine.check_pass_timeout(
                    pass_id, pass_obj.requesting_station, pass_obj.what
                )

                # Create escalation pass for dispatcher
                self.pass_manager.escalate_to_dispatcher(pass_id, "timeout")

            count += 1

        self.stats["passes_expired"] += count
        return count

    def check_heartbeats(self) -> int:
        """Find stale workers, terminate if needed."""
        count = 0

        stale_workers = self.heartbeat_manager.check_stale()

        for worker in stale_workers:
            worker_id = worker.get("worker_id", "unknown")
            ticket_id = worker.get("ticket_id")
            stale_seconds = worker.get("stale_seconds", 0)

            self.logger.warning(f"Worker {worker_id} stale for {stale_seconds:.0f}s")

            # Create escalation
            self.escalation_engine.check_stale_worker(worker_id, ticket_id, stale_seconds)

            # Terminate the worker
            if self.heartbeat_manager.terminate_worker(worker_id, "stale"):
                self.logger.info(f"Terminated stale worker {worker_id}")
                count += 1

        self.stats["workers_terminated"] += count
        return count

    def run_escalations(self) -> int:
        """Check all active tickets against escalation rules."""
        count = 0

        # Check active tickets
        active_dir = TICKETS_DIR / "active"
        if active_dir.exists():
            for ticket_file in active_dir.glob("*.json"):
                try:
                    data = json.loads(ticket_file.read_text())
                    escalations = self.escalation_engine.check_ticket(data)

                    for esc in escalations:
                        self.logger.warning(
                            f"Escalation {esc.escalation_type.value} for ticket {data['id'][:8]}: "
                            f"{esc.violation_details}"
                        )

                        # Handle action
                        self._handle_escalation_action(esc, data)
                        count += 1

                except (json.JSONDecodeError, KeyError) as e:
                    self.logger.warning(f"Error checking escalations for {ticket_file}: {e}")

        # Check blocked tickets
        blocked_dir = TICKETS_DIR / "blocked"
        if blocked_dir.exists():
            for ticket_file in blocked_dir.glob("*.json"):
                try:
                    data = json.loads(ticket_file.read_text())
                    escalations = self.escalation_engine.check_ticket(data)

                    for esc in escalations:
                        self.logger.warning(
                            f"Escalation {esc.escalation_type.value} for blocked ticket {data['id'][:8]}: "
                            f"{esc.violation_details}"
                        )
                        self._handle_escalation_action(esc, data)
                        count += 1

                except (json.JSONDecodeError, KeyError) as e:
                    self.logger.warning(f"Error checking escalations for {ticket_file}: {e}")

        # Check for deadlocks
        deadlocks = self.orchestrator.detect_deadlocks()
        for cycle in deadlocks:
            esc = self.escalation_engine.check_deadlock(cycle)
            self.logger.error(f"DEADLOCK detected: {cycle[0]} <-> {cycle[1]}")
            count += 1

        self.stats["escalations_triggered"] += count
        return count

    def _handle_escalation_action(self, escalation, ticket_data: dict):
        """Handle the action from an escalation."""
        action = escalation.action
        ticket_id = ticket_data.get("id", "unknown")

        if action == EscalationAction.ABORT:
            # Abort the ticket
            ticket = Ticket.from_dict(ticket_data)
            self.orchestrator.abort_ticket(ticket, escalation.violation_details)
            self.logger.info(f"Aborted ticket {ticket_id[:8]} due to escalation")

            # Complete work in registry (removes from active tracking)
            registry = get_work_registry()
            if registry:
                registry.complete_work(ticket_id)

            # Record failure for trust tracking
            agent_id = ticket_data.get("metadata", {}).get("agent_id")
            if agent_id:
                trust_mgr = get_ct_trust_manager()
                if trust_mgr:
                    new_level = trust_mgr.record_outcome(agent_id, "failure")
                    self.logger.info(
                        f"Recorded failure for agent {agent_id}, now at L{new_level.value}"
                    )

        elif action in (EscalationAction.ESCALATE_HUMAN, EscalationAction.HUMAN):
            # Create a human review request
            review_path = FACTORY_ROOT / "escalations" / "human_review" / f"{ticket_id}.json"
            review_path.parent.mkdir(parents=True, exist_ok=True)
            review_data = {
                "ticket_id": ticket_id,
                "escalation": escalation.to_dict(),
                "ticket_data": ticket_data,
                "created_at": datetime.now().isoformat(),
            }
            review_path.write_text(json.dumps(review_data, indent=2))
            self.logger.info(f"Created human review request for {ticket_id[:8]}")

        elif action in (EscalationAction.REASSIGN, EscalationAction.EXPEDITE):
            # Reassign to dispatcher
            self.pass_manager.need(
                requesting_station="dispatcher",
                what=f"reassign-{ticket_id[:8]}",
                context={
                    "ticket_id": ticket_id,
                    "reason": escalation.violation_details,
                },
                timeout_minutes=30,
            )
            self.logger.info(f"Reassigned ticket {ticket_id[:8]} to dispatcher")

        elif action == EscalationAction.SPAWN_HELPER:
            # Request additional worker
            helper_path = FACTORY_ROOT / "escalations" / "helper_requests" / f"{ticket_id}.json"
            helper_path.parent.mkdir(parents=True, exist_ok=True)
            helper_data = {
                "ticket_id": ticket_id,
                "station": ticket_data.get("station"),
                "reason": escalation.violation_details,
                "created_at": datetime.now().isoformat(),
            }
            helper_path.write_text(json.dumps(helper_data, indent=2))
            self.logger.info(f"Requested helper for ticket {ticket_id[:8]}")

        elif action in (EscalationAction.NOTIFY, EscalationAction.ALERT):
            # Just log (already done)
            pass

    def update_heat(self):
        """Recalculate heat levels for all stations."""
        status = self.heat_manager.status()

        for station, data in status.items():
            heat = data["heat"]

            # Log if any station is critical
            if heat == "critical":
                self.logger.warning(f"Station {station} at CRITICAL heat: {data['score']:.0%}")

    def check_trust(self) -> int:
        """Check if any entities qualify for trust promotion."""
        count = 0

        # Get all trust records
        try:
            records = self.trust_manager.get_all_records()
        except Exception as e:
            self.logger.warning(f"Failed to get trust records: {e}")
            return 0

        for record in records:
            # Check for potential promotion based on success rate
            if record.total_tasks >= self.trust_manager.MIN_TASKS_FOR_UPGRADE:
                success_rate = (
                    record.successes / record.total_tasks if record.total_tasks > 0 else 0
                )
                current_level = record.level

                # Check if eligible for upgrade
                if success_rate >= self.trust_manager.UPGRADE_THRESHOLD:
                    next_level = current_level + 1
                    if next_level <= 3:  # Max is L3
                        from controltower.trust import TrustLevel

                        self.trust_manager.set_level(
                            record.entity_id,
                            TrustLevel(next_level),
                        )
                        self.logger.info(
                            f"PROMOTION: {record.entity_id} L{current_level} -> L{next_level}"
                        )
                        count += 1

            # Log warning for entities with consecutive failures
            if record.consecutive_failures >= 2:
                self.logger.warning(
                    f"Entity {record.entity_id} has {record.consecutive_failures} consecutive failures"
                )

        self.stats["trust_changes"] += count
        return count

    def update_dashboard(self):
        """Write status to dashboard file for display."""
        try:
            status = get_full_status()

            # Add daemon stats
            status["daemon"] = {
                "pid": os.getpid(),
                "ticks": self.ticks,
                "start_time": self.start_time.isoformat() if self.start_time else None,
                "uptime_seconds": (datetime.now() - self.start_time).total_seconds()
                if self.start_time
                else 0,
                "stats": self.stats,
            }

            DAEMON_STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
            DAEMON_STATUS_FILE.write_text(json.dumps(status, indent=2, default=str))

        except Exception as e:
            self.logger.warning(f"Error updating dashboard: {e}")

    def review_memories(self) -> int:
        """Review FSRS-6 due memories — lightweight, runs every tick."""
        memory = get_memory()
        if not memory:
            return 0

        try:
            due = memory.get_due(limit=MEMORY_REVIEW_BATCH)
            if not due:
                return 0

            reviewed = 0
            for mem in due:
                try:
                    memory.review(mem["id"], rating=3)  # Good = reinforce
                    reviewed += 1
                except Exception:
                    pass

            if reviewed > 0:
                self.stats["memories_reviewed"] += reviewed
                self.logger.debug(f"Reviewed {reviewed} due memories")

            return reviewed

        except Exception as e:
            self.logger.warning(f"Memory review error: {e}")
            return 0

    def check_reflection(self) -> int:
        """Trigger periodic reflection — expensive, runs every REFLECTION_INTERVAL ticks."""
        # Only check on interval boundary
        if self.ticks == 0 or (self.ticks + 1) % REFLECTION_INTERVAL != 0:
            return 0

        agent = get_reflection_agent()
        if not agent:
            return 0

        try:
            # Check if there's enough context to make reflection worthwhile
            memory = get_memory()
            due_count = 0
            if memory:
                try:
                    due = memory.get_due(limit=50)
                    due_count = len(due) if due else 0
                except Exception:
                    pass

            if due_count < MIN_DUE_FOR_REFLECTION:
                self.logger.debug(
                    f"Skipping reflection: only {due_count} due memories "
                    f"(need {MIN_DUE_FOR_REFLECTION})"
                )
                return 0

            # Run reflection asynchronously
            import asyncio

            self.logger.info(f"Triggering periodic reflection ({due_count} due memories)")

            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # Already in async context — schedule as task
                    asyncio.ensure_future(agent.reflect(depth=1))
                else:
                    loop.run_until_complete(agent.reflect(depth=1))
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(agent.reflect(depth=1))

            self.stats["reflections_triggered"] += 1
            return 1

        except Exception as e:
            self.logger.warning(f"Reflection trigger error: {e}")
            return 0

    def stop(self):
        """Graceful shutdown."""
        self.logger.info("Factory daemon stopping...")
        self.running = False

    def _handle_shutdown(self, signum, frame):
        """
        Handle shutdown signals (SIGTERM/SIGINT).

        Sets shutdown flag, waits for active workers (max 60s),
        saves state, and publishes shutdown event to Grid.
        """
        self.logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        self._shutdown_flag = True
        self.stop()

        # Wait for active workers to complete (max SHUTDOWN_WORKER_WAIT_SECONDS)
        wait_start = time.time()
        active_workers = self._count_active_workers()

        if active_workers > 0:
            self.logger.info(
                f"Waiting for {active_workers} active workers (max {SHUTDOWN_WORKER_WAIT_SECONDS}s)..."
            )

            while time.time() - wait_start < SHUTDOWN_WORKER_WAIT_SECONDS:
                active_workers = self._count_active_workers()
                if active_workers == 0:
                    self.logger.info("All workers completed")
                    break
                time.sleep(2)

            if active_workers > 0:
                self.logger.warning(f"Shutdown timeout: {active_workers} workers still active")

        # Save checkpoint
        self._save_checkpoint()

        # Publish shutdown event to Grid
        try:
            grid = get_grid()
            if grid:
                grid.publish_sync(
                    "factory.daemon.shutdown",
                    {
                        "pid": os.getpid(),
                        "graceful": True,
                        "active_workers": active_workers,
                        "ticks_completed": self.ticks,
                    },
                    source="factory",
                )
                self.logger.info("Published shutdown event to Grid")
        except Exception as e:
            self.logger.warning(f"Failed to publish shutdown event: {e}")

    def _count_active_workers(self) -> int:
        """Count currently active workers from heartbeat files."""
        count = 0
        heartbeat_dir = FACTORY_ROOT / "health"

        if not heartbeat_dir.exists():
            return 0

        try:
            for hb_file in heartbeat_dir.glob("*.json"):
                try:
                    data = json.loads(hb_file.read_text())
                    # Check if heartbeat is recent (within 30s)
                    timestamp = data.get("timestamp")
                    if timestamp:
                        hb_time = datetime.fromisoformat(timestamp)
                        age = (datetime.now() - hb_time).total_seconds()
                        if age < 30:
                            count += 1
                except (json.JSONDecodeError, ValueError):
                    pass
        except Exception as e:
            self.logger.warning(f"Error counting active workers: {e}")

        return count

    def _save_checkpoint(self) -> None:
        """
        Save current daemon state to checkpoint file for resume on restart.

        Checkpoint includes:
        - Active tickets (in-flight work)
        - Pending queue (not yet started)
        - Current tick count and stats
        - Timestamp for staleness detection
        """
        try:
            checkpoint_data = {
                "timestamp": datetime.now().isoformat(),
                "ticks": self.ticks,
                "stats": self.stats,
                "active_tickets": [],
                "pending_tickets": [],
            }

            # Collect active tickets
            active_dir = TICKETS_DIR / "active"
            if active_dir.exists():
                for ticket_file in active_dir.glob("*.json"):
                    try:
                        data = json.loads(ticket_file.read_text())
                        checkpoint_data["active_tickets"].append(
                            {
                                "id": data.get("id"),
                                "station": data.get("station"),
                                "priority": data.get("priority"),
                                "description": data.get("description", "")[:100],
                            }
                        )
                    except (json.JSONDecodeError, KeyError):
                        pass

            # Collect pending tickets
            pending_dir = TICKETS_DIR / "pending"
            if pending_dir.exists():
                for ticket_file in pending_dir.glob("*.json"):
                    try:
                        data = json.loads(ticket_file.read_text())
                        checkpoint_data["pending_tickets"].append(
                            {
                                "id": data.get("id"),
                                "priority": data.get("priority"),
                                "description": data.get("description", "")[:100],
                            }
                        )
                    except (json.JSONDecodeError, KeyError):
                        pass

            # Write checkpoint
            DAEMON_CHECKPOINT_FILE.parent.mkdir(parents=True, exist_ok=True)
            DAEMON_CHECKPOINT_FILE.write_text(json.dumps(checkpoint_data, indent=2))

            self.logger.info(
                f"Saved checkpoint: {len(checkpoint_data['active_tickets'])} active, "
                f"{len(checkpoint_data['pending_tickets'])} pending"
            )

        except Exception as e:
            self.logger.error(f"Failed to save checkpoint: {e}")

    def _restore_checkpoint(self) -> bool:
        """
        Restore daemon state from checkpoint file if it exists.

        Returns:
            True if checkpoint was restored, False otherwise
        """
        if not DAEMON_CHECKPOINT_FILE.exists():
            return False

        try:
            checkpoint_data = json.loads(DAEMON_CHECKPOINT_FILE.read_text())

            # Check checkpoint age (skip if older than 1 hour)
            timestamp = checkpoint_data.get("timestamp")
            if timestamp:
                checkpoint_time = datetime.fromisoformat(timestamp)
                age_seconds = (datetime.now() - checkpoint_time).total_seconds()
                if age_seconds > 3600:  # 1 hour
                    self.logger.info(f"Checkpoint is {age_seconds:.0f}s old, skipping restore")
                    DAEMON_CHECKPOINT_FILE.unlink()
                    return False

            # Restore stats (cumulative across runs)
            saved_stats = checkpoint_data.get("stats", {})
            for key, value in saved_stats.items():
                if key in self.stats:
                    self.stats[key] = value

            active_count = len(checkpoint_data.get("active_tickets", []))
            pending_count = len(checkpoint_data.get("pending_tickets", []))

            self.logger.info(
                f"Restored checkpoint from {timestamp}: "
                f"{active_count} active, {pending_count} pending"
            )

            # Delete checkpoint after successful restore
            DAEMON_CHECKPOINT_FILE.unlink()
            return True

        except (json.JSONDecodeError, KeyError, ValueError) as e:
            self.logger.warning(f"Failed to restore checkpoint: {e}")
            # Delete corrupt checkpoint
            try:
                DAEMON_CHECKPOINT_FILE.unlink()
            except Exception:
                pass
            return False

    def _cleanup(self):
        """
        Graceful shutdown - preserve state for resume on restart.

        Gap 7.2: Session End State Preservation
        - Marks active tickets as SUSPENDED (not BLOCKED)
        - Saves current agent states to disk
        - On restart, resumes from suspended state
        """
        self.logger.info("Starting graceful shutdown...")

        # 1. Suspend all active tickets
        suspended_count = self._suspend_active_tickets()
        self.logger.info(f"Suspended {suspended_count} active tickets")

        # 2. Save agent states
        self._save_agent_states()

        # 3. Write shutdown state for resume
        self._write_shutdown_state()

        # 4. Save checkpoint (duplicate of earlier save, but ensures final state)
        self._save_checkpoint()

        # 5. Remove PID file
        if DAEMON_PID_FILE.exists():
            DAEMON_PID_FILE.unlink()

        # 6. Final status update
        self.update_dashboard()

        self.logger.info(f"Factory daemon stopped gracefully. Stats: {self.stats}")

    def _suspend_active_tickets(self) -> int:
        """Mark all active/routed tickets as SUSPENDED for later resume."""
        count = 0

        # Check all station directories for active work
        for station_dir in (FACTORY_ROOT / "tickets").glob("*"):
            if not station_dir.is_dir():
                continue

            for ticket_file in station_dir.glob("*.json"):
                try:
                    ticket = Ticket.from_file(ticket_file)
                    if ticket.status in (TicketStatus.ACTIVE, TicketStatus.ROUTED):
                        # Mark as suspended with reason
                        ticket.status = TicketStatus.SUSPENDED
                        if not hasattr(ticket, "metadata") or ticket.metadata is None:
                            ticket.metadata = {}
                        ticket.metadata["suspended_at"] = datetime.now().isoformat()
                        ticket.metadata["suspended_reason"] = "daemon_shutdown"
                        ticket.metadata["resume_station"] = ticket.station
                        ticket.save()
                        count += 1
                        self.logger.debug(f"Suspended ticket {ticket.id}")
                except Exception as e:
                    self.logger.warning(f"Failed to suspend ticket {ticket_file}: {e}")

        return count

    def _save_agent_states(self):
        """Save current agent states for resume."""
        agent_states_file = FACTORY_ROOT / "agent_states.json"

        # Collect heartbeat data as proxy for agent states
        states = {}
        heartbeat_dir = FACTORY_ROOT / "health"
        if heartbeat_dir.exists():
            for hb_file in heartbeat_dir.glob("*.json"):
                try:
                    data = json.loads(hb_file.read_text())
                    agent_id = hb_file.stem
                    states[agent_id] = {
                        "last_heartbeat": data.get("timestamp"),
                        "ticket_id": data.get("ticket_id"),
                        "station": data.get("station"),
                        "turns": data.get("turns", 0),
                    }
                except Exception as e:
                    self.logger.warning(f"Failed to read agent state {hb_file}: {e}")

        agent_states_file.write_text(
            json.dumps(
                {
                    "shutdown_at": datetime.now().isoformat(),
                    "agents": states,
                },
                indent=2,
            )
        )
        self.logger.info(f"Saved {len(states)} agent states")

    def _write_shutdown_state(self):
        """Write shutdown state for resume detection."""
        shutdown_file = FACTORY_ROOT / "last_shutdown.json"
        shutdown_file.write_text(
            json.dumps(
                {
                    "timestamp": datetime.now().isoformat(),
                    "graceful": True,
                    "ticks_completed": self.ticks,
                    "stats": self.stats,
                },
                indent=2,
            )
        )

    def _resume_suspended_tickets(self) -> int:
        """Resume any tickets suspended from previous shutdown."""
        count = 0
        suspended_dir = FACTORY_ROOT / "tickets" / "suspended"

        if not suspended_dir.exists():
            # Also check for suspended tickets in station directories
            for station_dir in (FACTORY_ROOT / "tickets").glob("*"):
                if not station_dir.is_dir():
                    continue
                for ticket_file in station_dir.glob("*.json"):
                    try:
                        ticket = Ticket.from_file(ticket_file)
                        if ticket.status == TicketStatus.SUSPENDED:
                            # Resume the ticket
                            resume_station = ticket.metadata.get("resume_station", ticket.station)
                            ticket.status = TicketStatus.ROUTED
                            ticket.station = resume_station
                            if "suspended_at" in ticket.metadata:
                                del ticket.metadata["suspended_at"]
                            if "suspended_reason" in ticket.metadata:
                                del ticket.metadata["suspended_reason"]
                            ticket.save()
                            count += 1
                            self.logger.info(
                                f"Resumed ticket {ticket.id} to station {resume_station}"
                            )
                    except Exception as e:
                        self.logger.warning(f"Failed to resume ticket {ticket_file}: {e}")

        return count


def is_daemon_running() -> tuple[bool, Optional[int]]:
    """Check if daemon is running. Returns (running, pid)."""
    if not DAEMON_PID_FILE.exists():
        return False, None

    try:
        pid = int(DAEMON_PID_FILE.read_text().strip())

        # Check if process exists
        os.kill(pid, 0)
        return True, pid

    except (ValueError, ProcessLookupError, PermissionError):
        # PID file exists but process is dead
        DAEMON_PID_FILE.unlink()
        return False, None


def stop_daemon() -> bool:
    """Stop the running daemon."""
    running, pid = is_daemon_running()

    if not running:
        print("Daemon is not running")
        return False

    try:
        os.kill(pid, signal.SIGTERM)
        print(f"Sent SIGTERM to daemon (PID {pid})")

        # Wait for it to die
        for _ in range(10):
            time.sleep(0.5)
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                print("Daemon stopped")
                return True

        # Force kill
        os.kill(pid, signal.SIGKILL)
        print("Daemon force killed")
        return True

    except ProcessLookupError:
        print("Daemon already stopped")
        return True
    except PermissionError:
        print(f"No permission to kill PID {pid}")
        return False


def daemonize():
    """Daemonize the process."""
    # First fork
    try:
        pid = os.fork()
        if pid > 0:
            # Parent exits
            sys.exit(0)
    except OSError as e:
        sys.stderr.write(f"Fork #1 failed: {e}\n")
        sys.exit(1)

    # Decouple from parent environment
    os.chdir("/")
    os.setsid()
    os.umask(0)

    # Second fork
    try:
        pid = os.fork()
        if pid > 0:
            sys.exit(0)
    except OSError as e:
        sys.stderr.write(f"Fork #2 failed: {e}\n")
        sys.exit(1)

    # Redirect standard file descriptors
    sys.stdout.flush()
    sys.stderr.flush()

    with open("/dev/null", "r") as devnull:
        os.dup2(devnull.fileno(), sys.stdin.fileno())

    log_file = open(DAEMON_LOG_FILE, "a")
    os.dup2(log_file.fileno(), sys.stdout.fileno())
    os.dup2(log_file.fileno(), sys.stderr.fileno())


def main():
    parser = argparse.ArgumentParser(description="Factory Daemon")
    subparsers = parser.add_subparsers(dest="command")

    # start command
    start_parser = subparsers.add_parser("start", help="Start the daemon")
    start_parser.add_argument("--background", "-b", action="store_true", help="Run in background")

    # stop command
    subparsers.add_parser("stop", help="Stop the daemon")

    # status command
    subparsers.add_parser("status", help="Check daemon status")

    # test-mode flag (can be used without subcommand)
    parser.add_argument("--test-mode", action="store_true", help="Run for 60 seconds then exit")

    args = parser.parse_args()

    # Handle test-mode shortcut
    if args.test_mode and not args.command:
        args.command = "start"

    if args.command == "start":
        running, pid = is_daemon_running()
        if running:
            print(f"Daemon already running (PID {pid})")
            sys.exit(1)

        if args.background if hasattr(args, "background") else False:
            print("Starting daemon in background...")
            daemonize()

        daemon = FactoryDaemon()
        test_mode = args.test_mode if hasattr(args, "test_mode") else False
        daemon.start(test_mode=test_mode)

    elif args.command == "stop":
        stop_daemon()

    elif args.command == "status":
        running, pid = is_daemon_running()

        if running:
            print(f"Daemon is RUNNING (PID {pid})")

            # Show more details if status file exists
            if DAEMON_STATUS_FILE.exists():
                try:
                    status = json.loads(DAEMON_STATUS_FILE.read_text())
                    daemon_info = status.get("daemon", {})
                    print(f"  Ticks: {daemon_info.get('ticks', 0)}")
                    print(f"  Uptime: {daemon_info.get('uptime_seconds', 0):.0f}s")
                    print(f"  Stats: {daemon_info.get('stats', {})}")
                except (json.JSONDecodeError, KeyError):
                    pass
        else:
            print("Daemon is NOT RUNNING")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
