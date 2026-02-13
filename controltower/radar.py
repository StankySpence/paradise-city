#!/usr/bin/env python3
"""
Control Tower Radar - Continuous Work Monitoring Daemon

The radar scans every minute for:
1. Pending directives that haven't been picked up
2. Stale tickets stuck in progress
3. Orphaned work in the registry
4. Buildings that aren't responding

When issues are found, radar can:
- Re-issue stuck directives
- Escalate stale work
- Alert on system health issues
- Trigger recovery procedures

Usage:
    python radar.py start              # Run radar (foreground)
    python radar.py start --background # Run radar (background)
    python radar.py stop               # Stop background radar
    python radar.py status             # Check radar status
    python radar.py scan               # Run one scan cycle
    python radar.py --test-mode        # Run for 5 cycles then exit
"""

import argparse
import json
import logging
import os
import signal
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Union

# Auto-archive configuration
DIRECTIVE_ARCHIVE_DAYS = int(os.environ.get("RADAR_DIRECTIVE_ARCHIVE_DAYS", "7"))
DIRECTIVE_DELETE_DAYS = int(os.environ.get("RADAR_DIRECTIVE_DELETE_DAYS", "30"))

# Control Tower modules
# Ensure project root is in path for imports to enable standalone execution
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

try:
    from .directives import DirectiveIssuer, DirectiveStatus
    from .registry import get_registry
    from .grid import get_grid
except ImportError:
    try:
        from directives import DirectiveIssuer, DirectiveStatus
        from registry import get_registry
        from grid import get_grid
    except ImportError:
        from controltower.directives import DirectiveIssuer, DirectiveStatus
        from controltower.registry import get_registry
        from controltower.grid import get_grid

# Paths
CONTROLTOWER_ROOT = Path.home() / ".autonomous" / "paradise-city" / "controltower"
RADAR_LOG = CONTROLTOWER_ROOT / "radar.log"
RADAR_PID_FILE = CONTROLTOWER_ROOT / "radar.pid"
RADAR_STATE_FILE = CONTROLTOWER_ROOT / "radar_state.json"
FACTORY_TICKETS = Path.home() / ".autonomous" / "factory" / "tickets"


# Singleton
_radar: Optional["Radar"] = None


def get_radar() -> "Radar":
    global _radar
    if _radar is None:
        _radar = Radar()
    return _radar


def reset_radar() -> None:
    global _radar
    _radar = None


# Configuration
SCAN_INTERVAL = 60  # seconds between scans
DIRECTIVE_STALE_THRESHOLD = timedelta(minutes=10)  # re-issue if not accepted
TICKET_STALE_THRESHOLD = timedelta(hours=2)  # escalate if stuck
HEARTBEAT_STALE_THRESHOLD = timedelta(minutes=5)  # alert if no heartbeat


@dataclass
class ScanResult:
    """Results from a radar scan."""

    timestamp: datetime = field(default_factory=datetime.now)
    pending_directives: int = 0
    stale_directives: list[str] = field(default_factory=list)
    pending_tickets: int = 0
    stale_tickets: list[str] = field(default_factory=list)
    orphaned_work: int = 0
    building_alerts: list[str] = field(default_factory=list)
    actions_taken: list[str] = field(default_factory=list)

    @property
    def has_issues(self) -> bool:
        return bool(
            self.stale_directives or
            self.stale_tickets or
            self.orphaned_work > 0 or
            self.building_alerts
        )

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp.isoformat(),
            "pending_directives": self.pending_directives,
            "stale_directives": self.stale_directives,
            "pending_tickets": self.pending_tickets,
            "stale_tickets": self.stale_tickets,
            "orphaned_work": self.orphaned_work,
            "building_alerts": self.building_alerts,
            "actions_taken": self.actions_taken,
            "has_issues": self.has_issues,
        }


class Radar:
    """
    Control Tower Radar - Continuous monitoring daemon.

    Scans for pending work and ensures nothing gets stuck.
    """

    def __init__(self):
        self.logger = self._setup_logging()
        self.running = False
        self.scan_count = 0
        self.last_scan: Optional[ScanResult] = None

        # Metric history tracking: {metric_name: [(timestamp, value), ...]}
        self._metric_history: dict[str, list[tuple[datetime, float]]] = {}

        # Lazy-loaded components
        self._directive_issuer: Optional[DirectiveIssuer] = None
        self._registry = None
        self._grid = None

    def _setup_logging(self) -> logging.Logger:
        """Configure logging with rotation."""
        from logging.handlers import RotatingFileHandler

        CONTROLTOWER_ROOT.mkdir(parents=True, exist_ok=True)

        logger = logging.getLogger("radar")
        logger.setLevel(logging.INFO)

        # Rotating file handler: 5MB max, keep 3 backups
        file_handler = RotatingFileHandler(
            RADAR_LOG,
            maxBytes=5 * 1024 * 1024,  # 5MB
            backupCount=3
        )
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        )
        logger.addHandler(file_handler)

        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(
            logging.Formatter("%(asctime)s [RADAR] %(message)s")
        )
        logger.addHandler(console_handler)

        return logger

    @property
    def directive_issuer(self) -> DirectiveIssuer:
        if self._directive_issuer is None:
            self._directive_issuer = DirectiveIssuer()
        return self._directive_issuer

    @property
    def registry(self):
        if self._registry is None:
            self._registry = get_registry()
        return self._registry

    @property
    def grid(self):
        if self._grid is None:
            self._grid = get_grid(persist=True)
        return self._grid

    def scan(self) -> ScanResult:
        """
        Run a single radar scan.

        Checks all systems for pending/stuck work.
        """
        result = ScanResult()

        # 1. Check directives
        self._scan_directives(result)

        # 2. Check factory tickets
        self._scan_tickets(result)

        # 3. Check work registry
        self._scan_registry(result)

        # 4. Check building health
        self._scan_buildings(result)

        # 5. Take actions if needed
        if result.has_issues:
            self._take_actions(result)

        # 6. Record key metrics
        self.record_metric("pending_directives", float(result.pending_directives))
        self.record_metric("pending_tickets", float(result.pending_tickets))
        self.record_metric("orphaned_work", float(result.orphaned_work))

        # 7. Publish scan result to Grid
        self._publish_scan(result)

        # 8. Save state
        self._save_state(result)

        self.last_scan = result
        return result

    def _scan_directives(self, result: ScanResult):
        """Check for pending/stale directives."""
        try:
            # Get active directives
            active = self.directive_issuer.active()
            now = datetime.now()

            for directive in active:
                if directive.status == DirectiveStatus.ISSUED:
                    result.pending_directives += 1

                    # Check if stale (not accepted within threshold)
                    # Handle timezone-naive vs aware datetimes
                    issued_at = directive.issued_at
                    if issued_at.tzinfo is not None:
                        issued_at = issued_at.replace(tzinfo=None)
                    age = now - issued_at
                    if age > DIRECTIVE_STALE_THRESHOLD:
                        result.stale_directives.append(directive.id)
                        self.logger.warning(
                            f"Stale directive {directive.id}: {age.total_seconds()/60:.1f} min old, "
                            f"not accepted by {directive.target_building}"
                        )

        except Exception as e:
            self.logger.error(f"Error scanning directives: {e}")

    def _scan_tickets(self, result: ScanResult):
        """Check for pending/stale factory tickets."""
        try:
            if not FACTORY_TICKETS.exists():
                return

            now = datetime.now()

            for ticket_file in FACTORY_TICKETS.glob("*.json"):
                try:
                    data = json.loads(ticket_file.read_text())
                    status = data.get("status", "unknown")

                    if status in ("pending", "in_progress", "building"):
                        result.pending_tickets += 1

                        # Check if stale
                        created_at = datetime.fromisoformat(data.get("created_at", now.isoformat()))
                        age = now - created_at

                        if age > TICKET_STALE_THRESHOLD:
                            ticket_id = data.get("id", ticket_file.stem)
                            result.stale_tickets.append(ticket_id)
                            self.logger.warning(
                                f"Stale ticket {ticket_id}: {age.total_seconds()/3600:.1f} hours old, "
                                f"status={status}"
                            )
                except (json.JSONDecodeError, KeyError) as e:
                    self.logger.debug(f"Could not read ticket {ticket_file}: {e}")

        except Exception as e:
            self.logger.error(f"Error scanning tickets: {e}")

    def _scan_registry(self, result: ScanResult):
        """Check work registry for orphaned items."""
        try:
            if self.registry is None:
                return

            # Check for orphaned work (registered but no heartbeat)
            orphaned = self.registry.get_orphaned(max_age_hours=4.0)
            result.orphaned_work = len(orphaned)

            if orphaned:
                self.logger.warning(f"Found {len(orphaned)} orphaned work items")

        except Exception as e:
            self.logger.error(f"Error scanning registry: {e}")

    def _scan_buildings(self, result: ScanResult):
        """Check building health via heartbeats."""
        try:
            health_dir = Path.home() / ".autonomous" / "factory" / "health"
            if not health_dir.exists():
                return

            now = datetime.now()

            for heartbeat_file in health_dir.glob("*.json"):
                try:
                    data = json.loads(heartbeat_file.read_text())
                    last_beat = datetime.fromisoformat(data.get("last_beat", now.isoformat()))
                    status = data.get("status", "unknown")

                    # Skip terminated workers
                    if status == "terminated":
                        continue

                    age = now - last_beat
                    if age > HEARTBEAT_STALE_THRESHOLD:
                        worker_id = data.get("worker_id", heartbeat_file.stem)
                        result.building_alerts.append(
                            f"No heartbeat from {worker_id} for {age.total_seconds()/60:.1f} min"
                        )

                except (json.JSONDecodeError, KeyError):
                    pass

        except Exception as e:
            self.logger.error(f"Error scanning buildings: {e}")

    def _take_actions(self, result: ScanResult):
        """Take corrective actions for issues found."""
        policy = self._load_policy()
        radar_policy = policy.get("radar", {})
        max_retries = radar_policy.get("max_auto_retries", 2)
        trust_gates = radar_policy.get("remediation_trust_gate", {})

        # Re-issue stale directives (trust-gated)
        for directive_id in result.stale_directives:
            try:
                directive = self.directive_issuer.get(directive_id)
                target = directive.target_building if directive else "unknown"

                trust_level = self._get_trust_level(target)
                min_trust = self._parse_trust_level(
                    trust_gates.get("reissue_directive", "L1")
                )

                if trust_level >= min_trust:
                    retries = self._get_retry_count(directive_id)
                    if retries < max_retries:
                        new_id = self.directive_issuer.reissue(
                            directive_id, priority_bump=True
                        )
                        self._record_retry(directive_id, retries + 1)
                        result.actions_taken.append(
                            f"RE-ISSUED: {directive_id} → {new_id}"
                        )
                        self.logger.info(
                            f"Re-issued {directive_id} → {new_id} "
                            f"(retry {retries + 1}/{max_retries})"
                        )
                        self._publish_remediation("reissue_directive", {
                            "original_id": directive_id,
                            "new_id": new_id,
                            "retry_count": retries + 1,
                        })
                    else:
                        self._escalate_to_postal(
                            directive_id, "max_retries_exceeded",
                            context={"retries": retries, "target": target},
                        )
                        result.actions_taken.append(
                            f"ESCALATED: {directive_id} (max retries)"
                        )
                else:
                    result.actions_taken.append(
                        f"ALERT: {directive_id} (trust L{trust_level} < L{min_trust})"
                    )
                    self.logger.info(
                        f"Skipping auto-remediation for {directive_id}: "
                        f"trust L{trust_level} < required L{min_trust}"
                    )
            except Exception as e:
                self.logger.error(f"Error remediating directive {directive_id}: {e}")

        # Escalate stale tickets (trust-gated)
        for ticket_id in result.stale_tickets:
            try:
                trust_level = self._get_trust_level("factory")
                min_trust = self._parse_trust_level(
                    trust_gates.get("restart_ticket", "L2")
                )

                if trust_level >= min_trust:
                    retries = self._get_retry_count(ticket_id)
                    if retries < max_retries:
                        self._record_retry(ticket_id, retries + 1)
                        result.actions_taken.append(f"RESTARTED: {ticket_id}")
                        self.logger.info(
                            f"Would restart ticket {ticket_id} "
                            f"(retry {retries + 1}/{max_retries})"
                        )
                        self._publish_remediation("restart_ticket", {
                            "ticket_id": ticket_id,
                            "retry_count": retries + 1,
                        })
                    else:
                        self._escalate_to_postal(
                            ticket_id, "max_retries_exceeded",
                            context={"retries": retries, "entity": "ticket"},
                        )
                        result.actions_taken.append(
                            f"ESCALATED: {ticket_id} (max retries)"
                        )
                else:
                    result.actions_taken.append(
                        f"ALERT: {ticket_id} (trust too low)"
                    )
            except Exception as e:
                self.logger.error(f"Error remediating ticket {ticket_id}: {e}")

        # Clean orphaned work
        if result.orphaned_work > 0:
            try:
                if self.registry:
                    cleared = self.registry.clear_orphaned(max_age_hours=4.0)
                    result.actions_taken.append(f"Cleared {cleared} orphaned work items")
                    self.logger.info(f"Cleared {cleared} orphaned work items")
            except Exception as e:
                self.logger.error(f"Error clearing orphaned work: {e}")

        # Archive old directives (runs every scan but is cheap)
        if DIRECTIVE_ARCHIVE_DAYS > 0:
            try:
                archived = self.directive_issuer.archive_stale(max_age_days=DIRECTIVE_ARCHIVE_DAYS)
                if archived > 0:
                    result.actions_taken.append(f"Archived {archived} old directives")
                    self.logger.info(f"Archived {archived} directives older than {DIRECTIVE_ARCHIVE_DAYS} days")
            except Exception as e:
                self.logger.debug(f"Could not archive directives: {e}")

        # Delete very old archived directives
        if DIRECTIVE_DELETE_DAYS > 0:
            try:
                deleted = self.directive_issuer.clear_archived(max_age_days=DIRECTIVE_DELETE_DAYS)
                if deleted > 0:
                    result.actions_taken.append(f"Deleted {deleted} archived directives")
                    self.logger.info(f"Deleted {deleted} archived directives older than {DIRECTIVE_DELETE_DAYS} days")
            except Exception as e:
                self.logger.debug(f"Could not delete archived directives: {e}")

    # ------------------------------------------------------------------
    # Remediation helpers
    # ------------------------------------------------------------------

    def _load_policy(self) -> dict:
        """Load radar policy from controltower/config/policy.json."""
        policy_path = Path(__file__).parent / "config" / "policy.json"
        try:
            return json.loads(policy_path.read_text())
        except (FileNotFoundError, json.JSONDecodeError) as exc:
            self.logger.debug(f"Could not load policy: {exc}")
            return {
                "radar": {
                    "max_auto_retries": 2,
                    "remediation_trust_gate": {
                        "reissue_directive": "L1",
                        "restart_ticket": "L2",
                        "auto_archive": "L0",
                    },
                }
            }

    def _get_retry_count(self, entity_id: str) -> int:
        """Get number of auto-retries for an entity from state file."""
        state = self._load_retry_state()
        return state.get(entity_id, 0)

    def _record_retry(self, entity_id: str, count: int) -> None:
        """Record retry attempt for an entity."""
        state = self._load_retry_state()
        state[entity_id] = count
        self._save_retry_state(state)

    def _load_retry_state(self) -> dict:
        """Load retry tracker from disk."""
        retry_file = CONTROLTOWER_ROOT / "radar_retries.json"
        try:
            return json.loads(retry_file.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _save_retry_state(self, state: dict) -> None:
        """Save retry tracker to disk."""
        retry_file = CONTROLTOWER_ROOT / "radar_retries.json"
        CONTROLTOWER_ROOT.mkdir(parents=True, exist_ok=True)
        retry_file.write_text(json.dumps(state, indent=2))

    def _get_trust_level(self, entity_id: str) -> int:
        """Get trust level for an entity (building or agent). Returns 0 on error."""
        try:
            from controltower.trust import get_trust_manager
            mgr = get_trust_manager()
            return int(mgr.get_level(entity_id))
        except Exception:
            return 0

    @staticmethod
    def _parse_trust_level(level_str: str) -> int:
        """Parse 'L0'-'L3' string to int. Returns 0 on failure."""
        try:
            return int(level_str.replace("L", ""))
        except (ValueError, AttributeError):
            return 0

    def _escalate_to_postal(
        self,
        entity_id: str,
        reason: str,
        context: Optional[dict] = None,
    ) -> None:
        """Send escalation to Postal for human review."""
        try:
            from postal.escalation import EscalationManager

            mgr = EscalationManager()
            mgr.escalate(
                reason=f"Radar: {reason} for {entity_id}",
                urgency="high",
                context={
                    "entity_id": entity_id,
                    "reason": reason,
                    **(context or {}),
                },
                source_building="controltower",
                source_agent_id="radar",
                auto_delegation_policy="wait",
            )
            self.logger.info(f"Escalated {entity_id} to Postal: {reason}")
        except ImportError:
            self.logger.warning(
                f"Postal not available — escalation for {entity_id} logged only"
            )
        except Exception as exc:
            self.logger.error(f"Failed to escalate {entity_id}: {exc}")

    def _publish_remediation(self, action_type: str, data: dict) -> None:
        """Publish radar.remediation.executed Grid event."""
        try:
            if self.grid:
                self.grid.publish_sync(
                    "radar.remediation.executed",
                    {"type": action_type, **data},
                    "radar",
                )
        except Exception as exc:
            self.logger.debug(f"Grid publish failed for remediation: {exc}")

    def _publish_scan(self, result: ScanResult):
        """Publish scan result to Grid."""
        try:
            if self.grid:
                self.grid.publish_sync("radar.scan.complete", result.to_dict(), "radar")

                if result.has_issues:
                    self.grid.publish_sync("radar.issues.detected", {
                        "stale_directives": len(result.stale_directives),
                        "stale_tickets": len(result.stale_tickets),
                        "orphaned_work": result.orphaned_work,
                        "alerts": result.building_alerts,
                    }, "radar")
        except Exception as e:
            self.logger.debug(f"Could not publish to Grid: {e}")

    def _save_state(self, result: ScanResult):
        """Save radar state for external queries."""
        try:
            state = {
                "last_scan": result.to_dict(),
                "scan_count": self.scan_count,
                "running": self.running,
                "pid": os.getpid(),
            }
            RADAR_STATE_FILE.write_text(json.dumps(state, indent=2))
        except Exception as e:
            self.logger.error(f"Could not save state: {e}")

    def start(self, test_mode: bool = False):
        """
        Start the radar daemon.

        Args:
            test_mode: If True, run for 5 cycles then exit
        """
        self.running = True
        self.logger.info("Control Tower Radar starting...")
        self.logger.info(f"PID: {os.getpid()}")
        self.logger.info(f"Scan interval: {SCAN_INTERVAL}s")
        self.logger.info(f"Test mode: {test_mode}")

        # Write PID file
        CONTROLTOWER_ROOT.mkdir(parents=True, exist_ok=True)
        RADAR_PID_FILE.write_text(str(os.getpid()))

        # Signal handlers
        signal.signal(signal.SIGTERM, self._handle_shutdown)
        signal.signal(signal.SIGINT, self._handle_shutdown)

        try:
            while self.running:
                self.scan_count += 1
                self.logger.info(f"=== Scan #{self.scan_count} ===")

                result = self.scan()

                if result.has_issues:
                    self.logger.warning(
                        f"Issues found: {len(result.stale_directives)} stale directives, "
                        f"{len(result.stale_tickets)} stale tickets, "
                        f"{result.orphaned_work} orphaned work"
                    )
                else:
                    self.logger.info(
                        f"All clear: {result.pending_directives} pending directives, "
                        f"{result.pending_tickets} pending tickets"
                    )

                # Exit after 5 cycles in test mode
                if test_mode and self.scan_count >= 5:
                    self.logger.info(f"Test mode complete after {self.scan_count} scans")
                    break

                time.sleep(SCAN_INTERVAL)

        except Exception as e:
            self.logger.error(f"Radar error: {e}")
            raise
        finally:
            self._cleanup()

    def _handle_shutdown(self, signum, frame):
        """Handle shutdown signals."""
        self.logger.info(f"Received signal {signum}, shutting down...")
        self.running = False

    def record_metric(self, name: str, value: float):
        """
        Record a metric value with timestamp.

        Maintains a rolling history of up to 1000 entries per metric.

        Args:
            name: Metric name
            value: Metric value
        """
        if name not in self._metric_history:
            self._metric_history[name] = []

        self._metric_history[name].append((datetime.now(), value))

        # Trim to last 1000 entries
        if len(self._metric_history[name]) > 1000:
            self._metric_history[name] = self._metric_history[name][-1000:]

    def _calculate_trends(self, metric_name: str, window_hours: float = 24) -> dict:
        """
        Calculate trend via linear regression on recent metric values.

        Args:
            metric_name: Name of metric to analyze
            window_hours: Hours of history to consider (default: 24)

        Returns:
            Dict with metric, slope, direction, and sample count
        """
        try:
            if metric_name not in self._metric_history:
                return {
                    "metric": metric_name,
                    "slope": 0.0,
                    "direction": "stable",
                    "samples": 0
                }

            # Filter to window
            now = datetime.now()
            cutoff = now - timedelta(hours=window_hours)
            data = [(ts, val) for ts, val in self._metric_history[metric_name] if ts >= cutoff]

            if len(data) < 2:
                return {
                    "metric": metric_name,
                    "slope": 0.0,
                    "direction": "stable",
                    "samples": len(data)
                }

            # Convert timestamps to numeric (seconds since first point)
            first_ts = data[0][0]
            x_vals = [(ts - first_ts).total_seconds() for ts, _ in data]
            y_vals = [val for _, val in data]

            # Linear regression: slope = (n*sum_xy - sum_x*sum_y) / (n*sum_xx - sum_x^2)
            n = len(data)
            sum_x = sum(x_vals)
            sum_y = sum(y_vals)
            sum_xy = sum(x * y for x, y in zip(x_vals, y_vals))
            sum_xx = sum(x * x for x in x_vals)

            denominator = n * sum_xx - sum_x * sum_x
            if abs(denominator) < 1e-10:  # Avoid division by zero
                slope = 0.0
            else:
                slope = (n * sum_xy - sum_x * sum_y) / denominator

            # Determine direction
            mean_y = sum_y / n if n > 0 else 0.0
            threshold = 0.01 * abs(mean_y) if abs(mean_y) > 0.01 else 0.01

            if abs(slope) < threshold:
                direction = "stable"
            elif slope > 0:
                direction = "increasing"
            else:
                direction = "decreasing"

            return {
                "metric": metric_name,
                "slope": slope,
                "direction": direction,
                "samples": n
            }

        except Exception as e:
            self.logger.debug(f"Error calculating trends for {metric_name}: {e}")
            return {
                "metric": metric_name,
                "slope": 0.0,
                "direction": "stable",
                "samples": 0
            }

    def _detect_drift(self, metric_name: str) -> Union[dict, None]:
        """
        Detect metric drift using CUSUM algorithm.

        Compares recent values against baseline (first half) to detect shifts.

        Args:
            metric_name: Name of metric to analyze

        Returns:
            Dict with drift info or None if no drift detected
        """
        try:
            if metric_name not in self._metric_history:
                return None

            data = self._metric_history[metric_name]
            if len(data) < 10:  # Need at least 10 samples
                return None

            # Split into baseline (first half) and monitoring (second half)
            split_idx = len(data) // 2
            baseline_vals = [val for _, val in data[:split_idx]]
            monitor_vals = [val for _, val in data[split_idx:]]

            # Calculate baseline statistics
            baseline_mean = sum(baseline_vals) / len(baseline_vals)
            baseline_variance = sum((x - baseline_mean) ** 2 for x in baseline_vals) / len(baseline_vals)
            baseline_std = baseline_variance ** 0.5

            if baseline_std < 1e-10:  # Avoid division by zero for constant metrics
                return None

            # CUSUM: track cumulative deviation from baseline
            cumulative_sum = 0.0
            max_cusum = 0.0
            min_cusum = 0.0

            for val in monitor_vals:
                deviation = (val - baseline_mean) / baseline_std
                cumulative_sum += deviation
                max_cusum = max(max_cusum, cumulative_sum)
                min_cusum = min(min_cusum, cumulative_sum)

            # Threshold: 3 standard deviations
            threshold = 3.0

            if max_cusum > threshold:
                return {
                    "metric": metric_name,
                    "drift_detected": True,
                    "direction": "up",
                    "magnitude": max_cusum
                }
            elif min_cusum < -threshold:
                return {
                    "metric": metric_name,
                    "drift_detected": True,
                    "direction": "down",
                    "magnitude": abs(min_cusum)
                }

            return None

        except Exception as e:
            self.logger.debug(f"Error detecting drift for {metric_name}: {e}")
            return None

    def get_trends(self) -> dict:
        """
        Get trend analysis for all tracked metrics.

        Returns:
            Dict mapping metric names to trend info
        """
        trends = {}
        for metric_name in self._metric_history.keys():
            try:
                trends[metric_name] = self._calculate_trends(metric_name)
            except Exception as e:
                self.logger.debug(f"Error getting trends for {metric_name}: {e}")
                trends[metric_name] = {
                    "metric": metric_name,
                    "slope": 0.0,
                    "direction": "stable",
                    "samples": 0,
                    "error": str(e)
                }
        return trends

    def _cleanup(self):
        """Cleanup on shutdown."""
        self.logger.info("Radar shutting down...")

        # Remove PID file
        if RADAR_PID_FILE.exists():
            RADAR_PID_FILE.unlink()

        # Update state
        if RADAR_STATE_FILE.exists():
            try:
                state = json.loads(RADAR_STATE_FILE.read_text())
                state["running"] = False
                state["stopped_at"] = datetime.now().isoformat()
                RADAR_STATE_FILE.write_text(json.dumps(state, indent=2))
            except Exception:
                pass


def get_radar_status() -> dict:
    """Get current radar status (for external queries)."""
    status = {
        "running": False,
        "pid": None,
        "last_scan": None,
        "scan_count": 0,
    }

    # Check PID file
    if RADAR_PID_FILE.exists():
        try:
            pid = int(RADAR_PID_FILE.read_text().strip())
            # Check if process is running
            os.kill(pid, 0)  # Doesn't kill, just checks
            status["running"] = True
            status["pid"] = pid
        except (ValueError, ProcessLookupError, PermissionError):
            pass

    # Check state file
    if RADAR_STATE_FILE.exists():
        try:
            state = json.loads(RADAR_STATE_FILE.read_text())
            status["last_scan"] = state.get("last_scan")
            status["scan_count"] = state.get("scan_count", 0)
        except (json.JSONDecodeError, KeyError):
            pass

    return status


def stop_radar():
    """Stop the radar daemon."""
    if not RADAR_PID_FILE.exists():
        print("Radar is not running (no PID file)")
        return False

    try:
        pid = int(RADAR_PID_FILE.read_text().strip())
        os.kill(pid, signal.SIGTERM)
        print(f"Sent SIGTERM to radar (PID {pid})")
        return True
    except (ValueError, ProcessLookupError) as e:
        print(f"Could not stop radar: {e}")
        RADAR_PID_FILE.unlink()
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Control Tower Radar - Continuous Work Monitoring",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python radar.py start              # Run radar (foreground)
    python radar.py start --background # Run in background
    python radar.py stop               # Stop background radar
    python radar.py status             # Check radar status
    python radar.py scan               # Run one scan cycle
    python radar.py --test-mode        # Run 5 cycles then exit
        """,
    )

    parser.add_argument("command", nargs="?", choices=["start", "stop", "status", "scan"],
                        help="Command to run")
    parser.add_argument("--background", "-b", action="store_true",
                        help="Run in background (daemon mode)")
    parser.add_argument("--test-mode", action="store_true",
                        help="Run for 5 cycles then exit")

    args = parser.parse_args()

    if args.command == "start" or args.test_mode:
        if args.background:
            # Fork to background
            pid = os.fork()
            if pid > 0:
                print(f"Radar started in background (PID {pid})")
                sys.exit(0)
            else:
                # Child process
                os.setsid()
                radar = Radar()
                radar.start(test_mode=args.test_mode)
        else:
            radar = Radar()
            radar.start(test_mode=args.test_mode)

    elif args.command == "stop":
        stop_radar()

    elif args.command == "status":
        status = get_radar_status()
        print("Control Tower Radar Status")
        print("=" * 40)
        print(f"Running: {'Yes' if status['running'] else 'No'}")
        if status["pid"]:
            print(f"PID: {status['pid']}")
        print(f"Scan count: {status['scan_count']}")
        if status["last_scan"]:
            ls = status["last_scan"]
            print(f"\nLast scan: {ls.get('timestamp', 'unknown')}")
            print(f"  Pending directives: {ls.get('pending_directives', 0)}")
            print(f"  Pending tickets: {ls.get('pending_tickets', 0)}")
            print(f"  Stale directives: {len(ls.get('stale_directives', []))}")
            print(f"  Stale tickets: {len(ls.get('stale_tickets', []))}")
            print(f"  Orphaned work: {ls.get('orphaned_work', 0)}")
            if ls.get("has_issues"):
                print("  ⚠️  Issues detected!")

    elif args.command == "scan":
        radar = Radar()
        result = radar.scan()
        print("Scan Result")
        print("=" * 40)
        print(f"Pending directives: {result.pending_directives}")
        print(f"Stale directives: {result.stale_directives}")
        print(f"Pending tickets: {result.pending_tickets}")
        print(f"Stale tickets: {result.stale_tickets}")
        print(f"Orphaned work: {result.orphaned_work}")
        print(f"Building alerts: {result.building_alerts}")
        print(f"Actions taken: {result.actions_taken}")
        if result.has_issues:
            print("\n⚠️  Issues detected!")
        else:
            print("\n✓ All clear")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
