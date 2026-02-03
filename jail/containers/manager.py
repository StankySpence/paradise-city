"""
Jail Container Manager.

Manages Docker container lifecycle for isolated workloads with:
- Security hardening (capabilities, privileges, read-only rootfs)
- Network policy enforcement via pf firewall
- Circuit breaker integration for failure isolation
- Escalation via Postal for incidents

USAGE:
    from jail.containers.manager import JailManager, ContainerConfig

    manager = JailManager()

    # Start an isolated container
    config = ContainerConfig(
        name="agent-sandbox",
        image="python:3.11-slim",
        policy="openclaw",
        command=["python", "-c", "print('hello from jail')"],
    )
    container_id = manager.incarcerate(config)

    # Check status
    status = manager.status("agent-sandbox")
    print(f"State: {status.state.value}")

    # Normal release
    manager.release("agent-sandbox")

    # Emergency quarantine
    manager.quarantine("agent-sandbox", reason="suspicious activity")
"""

import json
import logging
import subprocess
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

from core.security import validate_identifier
from jail.circuit_breaker.breaker import CircuitBreaker, CircuitBreakerOpen
from jail.containers.policies import get_policy
from jail.network.firewall import apply_policy as apply_network_policy
from jail.network.firewall import remove_policy as remove_network_policy

JAIL_STATE_DIR = Path.home() / ".autonomous" / "paradise-city" / "jail" / "containers"
CONTAINER_PREFIX = "jail-"


class ContainerState(Enum):
    """Container lifecycle states."""

    PENDING = "pending"
    RUNNING = "running"
    STOPPED = "stopped"
    QUARANTINED = "quarantined"
    RELEASED = "released"
    ERROR = "error"


@dataclass
class ContainerConfig:
    """Configuration for container creation."""

    name: str
    image: str
    policy: str = "default"
    command: list[str] = field(default_factory=list)
    environment: dict[str, str] = field(default_factory=dict)
    working_dir: str = "/app"
    volumes: list[str] = field(default_factory=list)
    labels: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        self.name = validate_identifier(self.name)


@dataclass
class ContainerStatus:
    """Status of a jailed container."""

    name: str
    container_id: Optional[str]
    state: ContainerState
    policy: str
    image: str
    created_at: datetime
    started_at: Optional[datetime] = None
    stopped_at: Optional[datetime] = None
    quarantine_reason: Optional[str] = None
    exit_code: Optional[int] = None
    error_message: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "container_id": self.container_id,
            "state": self.state.value,
            "policy": self.policy,
            "image": self.image,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "stopped_at": self.stopped_at.isoformat() if self.stopped_at else None,
            "quarantine_reason": self.quarantine_reason,
            "exit_code": self.exit_code,
            "error_message": self.error_message,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ContainerStatus":
        return cls(
            name=data["name"],
            container_id=data.get("container_id"),
            state=ContainerState(data["state"]),
            policy=data["policy"],
            image=data["image"],
            created_at=datetime.fromisoformat(data["created_at"]),
            started_at=datetime.fromisoformat(data["started_at"])
            if data.get("started_at")
            else None,
            stopped_at=datetime.fromisoformat(data["stopped_at"])
            if data.get("stopped_at")
            else None,
            quarantine_reason=data.get("quarantine_reason"),
            exit_code=data.get("exit_code"),
            error_message=data.get("error_message"),
        )


def send_alert(channel: str, message: str, priority: str = "normal") -> None:
    """Send alert via Postal escalation system."""
    try:
        from postal.escalation import EscalationManager

        manager = EscalationManager()
        manager.escalate(
            reason=message,
            urgency=priority,
            source_building="jail",
            context={"channel": channel},
        )
    except ImportError:
        logging.getLogger("jail.manager").warning(
            f"Postal not available, alert not sent: {message}"
        )
    except Exception as e:
        logging.getLogger("jail.manager").error(f"Failed to send alert: {e}")


class JailManager:
    """
    Manages isolated container execution.

    Features:
    - Docker container lifecycle with security hardening
    - Circuit breaker for failure isolation
    - Network policy enforcement
    - Alerting via Postal escalation
    """

    def __init__(
        self,
        state_dir: Optional[Path] = None,
        logger: Optional[logging.Logger] = None,
    ):
        self.state_dir = state_dir or JAIL_STATE_DIR
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logger or logging.getLogger("jail.manager")
        self._lock = threading.Lock()

        self._breaker = CircuitBreaker(
            name="jail-docker",
            failure_threshold=3,
            success_threshold=2,
            timeout_seconds=60,
        )

    def _container_name(self, name: str) -> str:
        """Get full container name with prefix."""
        return f"{CONTAINER_PREFIX}{name}"

    def _state_file(self, name: str) -> Path:
        """Get path to container state file."""
        return self.state_dir / f"{name}.json"

    def _save_status(self, status: ContainerStatus) -> None:
        """Save container status to disk."""
        state_file = self._state_file(status.name)
        tmp_file = state_file.with_suffix(".tmp")
        tmp_file.write_text(json.dumps(status.to_dict(), indent=2))
        tmp_file.rename(state_file)

    def _load_status(self, name: str) -> Optional[ContainerStatus]:
        """Load container status from disk."""
        state_file = self._state_file(name)
        if not state_file.exists():
            return None
        try:
            data = json.loads(state_file.read_text())
            return ContainerStatus.from_dict(data)
        except (json.JSONDecodeError, KeyError) as e:
            self.logger.warning(f"Failed to load status for {name}: {e}")
            return None

    def _run_docker(self, args: list[str], timeout: int = 30) -> subprocess.CompletedProcess:
        """Run docker command with timeout."""
        cmd = ["docker"] + args
        self.logger.debug(f"Running: {' '.join(cmd)}")
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

    def _docker_available(self) -> bool:
        """Check if Docker is available."""
        try:
            result = self._run_docker(["info"], timeout=10)
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return False

    def incarcerate(self, config: ContainerConfig) -> str:
        """
        Start an isolated container.

        Args:
            config: Container configuration

        Returns:
            Container ID

        Raises:
            CircuitBreakerOpen: If too many recent failures
            RuntimeError: If container creation fails
        """
        with self._lock:
            container_name = self._container_name(config.name)
            policy = get_policy(config.policy)

            status = ContainerStatus(
                name=config.name,
                container_id=None,
                state=ContainerState.PENDING,
                policy=config.policy,
                image=config.image,
                created_at=datetime.now(timezone.utc),
            )
            self._save_status(status)

            try:
                with self._breaker:
                    if not self._docker_available():
                        raise RuntimeError("Docker is not available")

                    existing = self._run_docker(["ps", "-aq", "-f", f"name={container_name}"])
                    if existing.stdout.strip():
                        self._run_docker(["rm", "-f", container_name])

                    args = ["run", "-d", "--name", container_name]
                    args.extend(policy.to_docker_args())

                    args.extend(["--network", "none"])

                    for key, value in config.environment.items():
                        if key in policy.env_whitelist or key in ["PATH", "HOME"]:
                            args.extend(["-e", f"{key}={value}"])

                    for volume in config.volumes:
                        parts = volume.split(":")
                        if len(parts) >= 2:
                            host_path = parts[0]
                            if any(host_path.startswith(m) for m in policy.allowed_mounts):
                                args.extend(["-v", volume])

                    args.extend(["-w", config.working_dir])

                    for key, value in config.labels.items():
                        args.extend(["--label", f"{key}={value}"])
                    args.extend(["--label", f"jail.policy={config.policy}"])

                    args.append(config.image)

                    if config.command:
                        args.extend(config.command)

                    result = self._run_docker(args, timeout=60)
                    if result.returncode != 0:
                        raise RuntimeError(f"Docker run failed: {result.stderr}")

                    container_id = result.stdout.strip()[:12]

                    apply_network_policy(container_name, policy.network_policy)

                    status.container_id = container_id
                    status.state = ContainerState.RUNNING
                    status.started_at = datetime.now(timezone.utc)
                    self._save_status(status)

                    self.logger.info(
                        f"Incarcerated {config.name} ({container_id}) with policy {config.policy}"
                    )
                    return container_id

            except CircuitBreakerOpen:
                status.state = ContainerState.ERROR
                status.error_message = "Circuit breaker open - too many recent failures"
                self._save_status(status)
                send_alert(
                    channel="jail-errors",
                    message="Circuit breaker open for jail operations",
                    priority="high",
                )
                raise

            except Exception as e:
                status.state = ContainerState.ERROR
                status.error_message = str(e)
                self._save_status(status)
                send_alert(
                    channel="jail-errors",
                    message=f"Failed to incarcerate {config.name}: {e}",
                    priority="normal",
                )
                raise RuntimeError(f"Incarceration failed: {e}") from e

    def release(self, name: str) -> bool:
        """
        Stop and remove a container normally.

        Args:
            name: Container name (without prefix)

        Returns:
            True if released successfully
        """
        with self._lock:
            container_name = self._container_name(name)
            status = self._load_status(name)

            if status is None:
                self.logger.warning(f"No status found for {name}")
                return False

            if status.state in (ContainerState.RELEASED, ContainerState.QUARANTINED):
                self.logger.info(f"Container {name} already in state {status.state.value}")
                return True

            try:
                remove_network_policy(container_name)

                result = self._run_docker(["stop", "-t", "10", container_name])
                if result.returncode != 0 and "No such container" not in result.stderr:
                    self.logger.warning(f"Stop failed for {name}: {result.stderr}")

                inspect_result = self._run_docker(
                    ["inspect", "--format", "{{.State.ExitCode}}", container_name]
                )
                if inspect_result.returncode == 0:
                    try:
                        status.exit_code = int(inspect_result.stdout.strip())
                    except ValueError:
                        pass

                self._run_docker(["rm", "-f", container_name])

                status.state = ContainerState.RELEASED
                status.stopped_at = datetime.now(timezone.utc)
                self._save_status(status)

                self.logger.info(f"Released {name}")
                return True

            except Exception as e:
                self.logger.error(f"Release failed for {name}: {e}")
                status.state = ContainerState.ERROR
                status.error_message = str(e)
                self._save_status(status)
                return False

    def quarantine(self, name: str, reason: str) -> bool:
        """
        Emergency isolation of a container.

        Immediately pauses the container and preserves state for investigation.

        Args:
            name: Container name (without prefix)
            reason: Reason for quarantine

        Returns:
            True if quarantined successfully
        """
        with self._lock:
            container_name = self._container_name(name)
            status = self._load_status(name)

            if status is None:
                self.logger.warning(f"No status found for {name}")
                return False

            try:
                remove_network_policy(container_name)

                result = self._run_docker(["pause", container_name])
                if result.returncode != 0:
                    self._run_docker(["stop", "-t", "0", container_name])

                status.state = ContainerState.QUARANTINED
                status.quarantine_reason = reason
                status.stopped_at = datetime.now(timezone.utc)
                self._save_status(status)

                send_alert(
                    channel="jail-security",
                    message=f"Container {name} quarantined: {reason}",
                    priority="high",
                )

                self.logger.warning(f"Quarantined {name}: {reason}")
                return True

            except Exception as e:
                self.logger.error(f"Quarantine failed for {name}: {e}")
                send_alert(
                    channel="jail-security",
                    message=f"QUARANTINE FAILED for {name}: {e}",
                    priority="critical",
                )
                return False

    def status(self, name: str) -> Optional[ContainerStatus]:
        """
        Get status of a container.

        Args:
            name: Container name (without prefix)

        Returns:
            ContainerStatus or None if not found
        """
        status = self._load_status(name)
        if status is None:
            return None

        if status.state == ContainerState.RUNNING:
            container_name = self._container_name(name)
            result = self._run_docker(["inspect", "--format", "{{.State.Status}}", container_name])
            if result.returncode == 0:
                docker_state = result.stdout.strip()
                if docker_state == "exited":
                    status.state = ContainerState.STOPPED
                    exit_result = self._run_docker(
                        ["inspect", "--format", "{{.State.ExitCode}}", container_name]
                    )
                    if exit_result.returncode == 0:
                        try:
                            status.exit_code = int(exit_result.stdout.strip())
                        except ValueError:
                            pass
                    self._save_status(status)
            else:
                status.state = ContainerState.STOPPED
                self._save_status(status)

        return status

    def list_containers(self) -> list[ContainerStatus]:
        """List all tracked containers."""
        containers = []
        for state_file in self.state_dir.glob("*.json"):
            try:
                data = json.loads(state_file.read_text())
                containers.append(ContainerStatus.from_dict(data))
            except (json.JSONDecodeError, KeyError):
                continue
        return containers

    def cleanup_released(self, max_age_hours: int = 24) -> int:
        """
        Clean up old released container state files.

        Args:
            max_age_hours: Maximum age in hours before cleanup

        Returns:
            Number of state files removed
        """
        count = 0
        now = datetime.now(timezone.utc)
        for state_file in self.state_dir.glob("*.json"):
            try:
                data = json.loads(state_file.read_text())
                status = ContainerStatus.from_dict(data)
                if status.state == ContainerState.RELEASED and status.stopped_at:
                    age = (now - status.stopped_at).total_seconds() / 3600
                    if age > max_age_hours:
                        state_file.unlink()
                        count += 1
            except (json.JSONDecodeError, KeyError):
                continue
        return count


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Jail Container Manager")
    subparsers = parser.add_subparsers(dest="command", required=True)

    inc_parser = subparsers.add_parser("incarcerate", help="Start isolated container")
    inc_parser.add_argument("--name", required=True, help="Container name")
    inc_parser.add_argument("--image", default="python:3.11-slim", help="Docker image")
    inc_parser.add_argument("--policy", default="default", help="Security policy")
    inc_parser.add_argument("--cmd", nargs="*", help="Command to run")

    rel_parser = subparsers.add_parser("release", help="Release container")
    rel_parser.add_argument("--name", required=True, help="Container name")

    quar_parser = subparsers.add_parser("quarantine", help="Quarantine container")
    quar_parser.add_argument("--name", required=True, help="Container name")
    quar_parser.add_argument("--reason", required=True, help="Quarantine reason")

    stat_parser = subparsers.add_parser("status", help="Get container status")
    stat_parser.add_argument("--name", help="Container name (all if omitted)")

    subparsers.add_parser("list", help="List all containers")

    cleanup_parser = subparsers.add_parser("cleanup", help="Clean up old state")
    cleanup_parser.add_argument("--max-age", type=int, default=24, help="Max age in hours")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    manager = JailManager()

    if args.command == "incarcerate":
        config = ContainerConfig(
            name=args.name,
            image=args.image,
            policy=args.policy,
            command=args.cmd or [],
        )
        try:
            container_id = manager.incarcerate(config)
            print(f"Incarcerated: {container_id}")
        except Exception as e:
            print(f"Failed: {e}")
            exit(1)

    elif args.command == "release":
        if manager.release(args.name):
            print(f"Released: {args.name}")
        else:
            print(f"Release failed for: {args.name}")
            exit(1)

    elif args.command == "quarantine":
        if manager.quarantine(args.name, args.reason):
            print(f"Quarantined: {args.name}")
        else:
            print(f"Quarantine failed for: {args.name}")
            exit(1)

    elif args.command == "status":
        if args.name:
            status = manager.status(args.name)
            if status:
                print(json.dumps(status.to_dict(), indent=2))
            else:
                print(f"No status found for: {args.name}")
                exit(1)
        else:
            containers = manager.list_containers()
            for c in containers:
                state_indicator = {
                    ContainerState.RUNNING: "[RUN]",
                    ContainerState.STOPPED: "[STOP]",
                    ContainerState.QUARANTINED: "[QUAR]",
                    ContainerState.RELEASED: "[REL]",
                    ContainerState.ERROR: "[ERR]",
                    ContainerState.PENDING: "[PEND]",
                }
                print(f"{state_indicator.get(c.state, '[?]')} {c.name} - {c.policy} - {c.image}")

    elif args.command == "list":
        containers = manager.list_containers()
        if containers:
            for c in containers:
                print(f"{c.state.value:12} {c.name:20} {c.policy:12} {c.image}")
        else:
            print("No containers tracked")

    elif args.command == "cleanup":
        count = manager.cleanup_released(args.max_age)
        print(f"Cleaned up {count} old state files")


if __name__ == "__main__":
    main()
