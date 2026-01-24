#!/usr/bin/env python3
"""
Kitchen Daemon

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

The daemon writes to ~/.autonomous/kitchen/daemon.log with timestamps.
"""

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

# Kitchen modules - support both package and standalone usage
try:
    from .orchestrator import Orchestrator, Ticket, TicketStatus, TICKETS_DIR, PLATES_DIR
    from .passes import PassManager, PassStatus
    from .heat import HeatManager
    from .escalation import EscalationEngine, EscalationAction
    from .trust import TrustManager
    from .heartbeat import HeartbeatManager
    from .dashboard import get_full_status
except ImportError:
    from orchestrator import Orchestrator, Ticket, TicketStatus, TICKETS_DIR, PLATES_DIR
    from passes import PassManager, PassStatus
    from heat import HeatManager
    from escalation import EscalationEngine, EscalationAction
    from trust import TrustManager
    from heartbeat import HeartbeatManager
    from dashboard import get_full_status

# Paradise City paths
PARADISE_CITY_ROOT = Path.home() / ".autonomous" / "paradise-city"
POSTAL_INBOX = PARADISE_CITY_ROOT / "postal" / "inbox" / "kitchen"


# Configuration
KITCHEN_ROOT = Path.home() / ".autonomous" / "kitchen"
DAEMON_PID_FILE = KITCHEN_ROOT / "daemon.pid"
DAEMON_LOG_FILE = KITCHEN_ROOT / "daemon.log"
DAEMON_STATUS_FILE = KITCHEN_ROOT / "daemon_status.json"
TICK_INTERVAL = 10  # seconds


def setup_logging() -> logging.Logger:
    """Set up daemon logging."""
    DAEMON_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("kitchen_daemon")
    logger.setLevel(logging.INFO)

    # File handler
    fh = logging.FileHandler(DAEMON_LOG_FILE)
    fh.setLevel(logging.INFO)

    # Console handler (for foreground mode)
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)

    # Formatter
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    fh.setFormatter(formatter)
    ch.setFormatter(formatter)

    logger.addHandler(fh)
    logger.addHandler(ch)

    return logger


class KitchenDaemon:
    """The main Kitchen orchestration daemon."""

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
        }

    def start(self, test_mode: bool = False):
        """Start the daemon loop."""
        self.running = True
        self.start_time = datetime.now()
        self.ticks = 0

        self.logger.info("Kitchen daemon starting...")
        self.logger.info(f"PID: {os.getpid()}")
        self.logger.info(f"Test mode: {test_mode}")

        # Write PID file
        DAEMON_PID_FILE.parent.mkdir(parents=True, exist_ok=True)
        DAEMON_PID_FILE.write_text(str(os.getpid()))

        # Set up signal handlers
        signal.signal(signal.SIGTERM, self._handle_shutdown)
        signal.signal(signal.SIGINT, self._handle_shutdown)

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

            # 8. Update dashboard
            self.update_dashboard()

            elapsed = (datetime.now() - tick_start).total_seconds()
            self.logger.info(
                f"Tick {self.ticks + 1} complete in {elapsed:.2f}s: "
                f"directives={directives_count}, tickets={tickets_count}, passes={passes_count}, "
                f"heartbeats={heartbeat_count}, escalations={escalation_count}, "
                f"trust={trust_count}"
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
                if context.get("source") == "controltower" and context.get("reason") == "directive_issued":
                    directive_id = payload.get("directive_id")
                    directive_type = payload.get("type")
                    description = payload.get("description")
                    priority = payload.get("priority", "P2")

                    self.logger.info(
                        f"Received directive {directive_id}: {directive_type} - {description[:50]}..."
                    )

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

                    # Notify Control Tower that directive was accepted
                    self._accept_directive(directive_id, ticket.id)

                    # Mark the handoff as delivered
                    self._deliver_handoff(data.get("handoff_id"))

                    # Remove the inbox file
                    handoff_file.unlink()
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

                    # Send acceptance back to Control Tower
                    self._accept_execution_plan(plan_id, ticket.id)

                    # Mark the handoff as delivered
                    self._deliver_handoff(data.get("handoff_id"))

                    # Remove the inbox file
                    handoff_file.unlink()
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
            postal_path = Path(__file__).parent.parent / "postal"
            if str(postal_path) not in sys.path:
                sys.path.insert(0, str(postal_path))
            from postal import PostalService

            postal = PostalService()
            postal.send(
                source="kitchen",
                destination="controltower",
                work_item_id=plan_id,
                payload={
                    "type": "plan_accepted",
                    "plan_id": plan_id,
                    "ticket_id": ticket_id,
                    "status": "accepted"
                },
                context={
                    "source": "kitchen",
                    "reason": "execution_plan_accepted"
                },
                priority="normal"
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
            postal_path = Path(__file__).parent.parent / "postal"
            if str(postal_path) not in sys.path:
                sys.path.insert(0, str(postal_path))
            from postal import PostalService

            postal = PostalService()
            postal.deliver(handoff_id)

        except ImportError:
            pass
        except Exception as e:
            self.logger.warning(f"Failed to deliver handoff {handoff_id}: {e}")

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

    def check_passes(self) -> int:
        """Check for timed-out passes, escalate to expeditor."""
        count = 0

        # Check for expired passes
        expired = self.pass_manager.check_timeouts()

        for pass_id in expired:
            self.logger.warning(f"Pass {pass_id} expired, escalating to expeditor")

            # Get pass details for escalation
            pass_obj = self.pass_manager._load_pass(pass_id)
            if pass_obj:
                self.escalation_engine.check_pass_timeout(
                    pass_id,
                    pass_obj.requesting_station,
                    pass_obj.what
                )

                # Create escalation pass for expeditor
                self.pass_manager.escalate_to_expeditor(pass_id, "timeout")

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

            self.logger.warning(
                f"Worker {worker_id} stale for {stale_seconds:.0f}s"
            )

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

        elif action in (EscalationAction.ESCALATE_HUMAN, EscalationAction.HUMAN):
            # Create a human review request
            review_path = KITCHEN_ROOT / "escalations" / "human_review" / f"{ticket_id}.json"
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
            # Reassign to expeditor
            self.pass_manager.need(
                requesting_station="expeditor",
                what=f"reassign-{ticket_id[:8]}",
                context={
                    "ticket_id": ticket_id,
                    "reason": escalation.violation_details,
                },
                timeout_minutes=30,
            )
            self.logger.info(f"Reassigned ticket {ticket_id[:8]} to expeditor")

        elif action == EscalationAction.SPAWN_HELPER:
            # Request additional worker
            helper_path = KITCHEN_ROOT / "escalations" / "helper_requests" / f"{ticket_id}.json"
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
        """Check if any stations qualify for trust promotion."""
        count = 0

        # Sync from plates first
        self.trust_manager.sync_from_plates()

        # Check status for all stations
        status = self.trust_manager.status()

        for station, data in status.items():
            # Check for potential promotion
            if data.get("potential_promotion") is not None:
                current_level = data["level"]
                new_level = data["potential_promotion"]

                if new_level > current_level:
                    from trust import TrustLevel
                    promoted = self.trust_manager.promote(
                        station,
                        TrustLevel(new_level),
                        f"Auto-promotion: met L{new_level} criteria"
                    )
                    if promoted:
                        self.logger.info(
                            f"PROMOTION: {station} L{current_level} -> L{new_level}"
                        )
                        count += 1

            # Log warning for stations with consecutive failures
            if data.get("consecutive_failures", 0) >= 2:
                self.logger.warning(
                    f"Station {station} has {data['consecutive_failures']} consecutive failures"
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
                "uptime_seconds": (datetime.now() - self.start_time).total_seconds() if self.start_time else 0,
                "stats": self.stats,
            }

            DAEMON_STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
            DAEMON_STATUS_FILE.write_text(json.dumps(status, indent=2, default=str))

        except Exception as e:
            self.logger.warning(f"Error updating dashboard: {e}")

    def stop(self):
        """Graceful shutdown."""
        self.logger.info("Kitchen daemon stopping...")
        self.running = False

    def _handle_shutdown(self, signum, frame):
        """Handle shutdown signals."""
        self.logger.info(f"Received signal {signum}, shutting down...")
        self.stop()

    def _cleanup(self):
        """Clean up on exit."""
        # Remove PID file
        if DAEMON_PID_FILE.exists():
            DAEMON_PID_FILE.unlink()

        # Final status update
        self.update_dashboard()

        self.logger.info(f"Kitchen daemon stopped. Stats: {self.stats}")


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
    parser = argparse.ArgumentParser(description="Kitchen Daemon")
    subparsers = parser.add_subparsers(dest="command")

    # start command
    start_parser = subparsers.add_parser("start", help="Start the daemon")
    start_parser.add_argument("--background", "-b", action="store_true",
                             help="Run in background")

    # stop command
    subparsers.add_parser("stop", help="Stop the daemon")

    # status command
    subparsers.add_parser("status", help="Check daemon status")

    # test-mode flag (can be used without subcommand)
    parser.add_argument("--test-mode", action="store_true",
                       help="Run for 60 seconds then exit")

    args = parser.parse_args()

    # Handle test-mode shortcut
    if args.test_mode and not args.command:
        args.command = "start"

    if args.command == "start":
        running, pid = is_daemon_running()
        if running:
            print(f"Daemon already running (PID {pid})")
            sys.exit(1)

        if args.background if hasattr(args, 'background') else False:
            print("Starting daemon in background...")
            daemonize()

        daemon = KitchenDaemon()
        test_mode = args.test_mode if hasattr(args, 'test_mode') else False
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
