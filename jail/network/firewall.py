"""
macOS pf Firewall Management.

Manages packet filter rules for network isolation of jailed containers.
Uses the 'jail' anchor in pf to scope rules.

USAGE:
    from jail.network.firewall import FirewallManager, apply_policy, remove_policy

    # Apply a network policy to a container
    apply_policy("jail-sandbox", "openclaw")

    # Remove policy when container is released
    remove_policy("jail-sandbox")

    # Or use the manager directly
    manager = FirewallManager()
    manager.apply_policy("jail-sandbox", "openclaw")
    manager.status()

NOTE: Requires sudo for pf operations. In production, use a privileged helper
or configure sudoers for specific pf commands.
"""

import logging
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from jail.network.whitelist import load_blocked, load_whitelist

ANCHOR_NAME = "jail"
RULES_DIR = Path.home() / ".autonomous" / "paradise-city" / "jail" / "firewall"


@dataclass
class FirewallRule:
    """A pf firewall rule."""

    action: str
    direction: str
    protocol: str
    destination: str
    port: Optional[int] = None
    label: str = ""

    def to_pf_rule(self) -> str:
        """Convert to pf rule syntax."""
        parts = [self.action, self.direction, self.protocol, "to", self.destination]
        if self.port:
            parts.extend(["port", str(self.port)])
        if self.label:
            parts.append(f'label "{self.label}"')
        return " ".join(parts)


class FirewallManager:
    """
    Manages pf firewall rules for jail containers.

    Uses a dedicated 'jail' anchor to isolate rules from system configuration.
    Rules are generated from network policies defined in whitelist.py.
    """

    def __init__(
        self,
        rules_dir: Optional[Path] = None,
        logger: Optional[logging.Logger] = None,
    ):
        self.rules_dir = rules_dir or RULES_DIR
        self.rules_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logger or logging.getLogger("jail.firewall")

    def _run_pfctl(self, args: list[str], timeout: int = 10) -> subprocess.CompletedProcess:
        """Run pfctl command."""
        cmd = ["sudo", "pfctl"] + args
        self.logger.debug(f"Running: {' '.join(cmd)}")
        try:
            return subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            self.logger.error(f"pfctl command timed out: {' '.join(args)}")
            return subprocess.CompletedProcess(cmd, 1, "", "timeout")
        except FileNotFoundError:
            self.logger.error("pfctl not found - pf firewall not available")
            return subprocess.CompletedProcess(cmd, 1, "", "pfctl not found")

    def _generate_rules(self, container_name: str, policy_name: str) -> list[str]:
        """Generate pf rules for a policy."""
        rules = []

        blocked = load_blocked(policy_name)
        for pattern in blocked:
            if "/" in pattern:
                rules.append(f'block out quick to {pattern} label "{container_name}-block"')
            else:
                rules.append(f'block out quick to {pattern} label "{container_name}-block"')

        whitelist = load_whitelist(policy_name)
        for entry in whitelist:
            if entry.host.startswith("*."):
                rules.append(
                    f'pass out quick proto tcp to any port {entry.port} label "{container_name}-allow"'
                )
            elif entry.host in ("localhost", "127.0.0.1"):
                rules.append(
                    f'pass out quick proto tcp to {entry.host} port {entry.port} label "{container_name}-allow"'
                )
            else:
                rules.append(
                    f'pass out quick proto tcp to {entry.host} port {entry.port} label "{container_name}-allow"'
                )

        rules.append(f'block out all label "{container_name}-default-deny"')

        return rules

    def apply_policy(self, container_name: str, policy_name: str) -> bool:
        """
        Apply network policy to a container.

        Args:
            container_name: Name of the container (with jail- prefix)
            policy_name: Name of the network policy

        Returns:
            True if policy applied successfully
        """
        rules = self._generate_rules(container_name, policy_name)
        rules_content = "\n".join(rules)

        rules_file = self.rules_dir / f"{container_name}.rules"
        rules_file.write_text(rules_content)
        self.logger.debug(f"Generated rules for {container_name}:\n{rules_content}")

        result = self._run_pfctl(["-a", f"{ANCHOR_NAME}/{container_name}", "-f", str(rules_file)])
        if result.returncode != 0:
            self.logger.error(f"Failed to apply rules: {result.stderr}")
            return False

        self.logger.info(f"Applied {policy_name} policy to {container_name}")
        return True

    def remove_policy(self, container_name: str) -> bool:
        """
        Remove network policy from a container.

        Args:
            container_name: Name of the container

        Returns:
            True if policy removed successfully
        """
        result = self._run_pfctl(["-a", f"{ANCHOR_NAME}/{container_name}", "-F", "all"])
        if result.returncode != 0 and "No ALTQ support" not in result.stderr:
            self.logger.warning(f"Failed to flush rules: {result.stderr}")

        rules_file = self.rules_dir / f"{container_name}.rules"
        if rules_file.exists():
            rules_file.unlink()

        self.logger.info(f"Removed policy from {container_name}")
        return True

    def status(self) -> dict:
        """
        Get firewall status.

        Returns:
            Dictionary with pf status information
        """
        result = self._run_pfctl(["-s", "info"])
        enabled = "Status: Enabled" in result.stdout if result.returncode == 0 else False

        rules_result = self._run_pfctl(["-a", ANCHOR_NAME, "-s", "rules"])
        rule_count = (
            len(rules_result.stdout.strip().split("\n")) if rules_result.stdout.strip() else 0
        )

        active_containers = []
        for rules_file in self.rules_dir.glob("*.rules"):
            active_containers.append(rules_file.stem)

        return {
            "enabled": enabled,
            "anchor": ANCHOR_NAME,
            "rule_count": rule_count,
            "active_containers": active_containers,
        }

    def check_policy(self, container_name: str) -> Optional[str]:
        """
        Check if a container has an active policy.

        Args:
            container_name: Name of the container

        Returns:
            Policy name if active, None otherwise
        """
        rules_file = self.rules_dir / f"{container_name}.rules"
        if rules_file.exists():
            content = rules_file.read_text()
            if "openclaw" in rules_file.name or "openclaw" in content:
                return "openclaw"
            elif "research" in rules_file.name or "research" in content:
                return "research"
            return "default"
        return None

    def list_active(self) -> list[str]:
        """List containers with active firewall policies."""
        return [f.stem for f in self.rules_dir.glob("*.rules")]


_manager: Optional[FirewallManager] = None


def get_manager() -> FirewallManager:
    """Get singleton firewall manager."""
    global _manager
    if _manager is None:
        _manager = FirewallManager()
    return _manager


def apply_policy(container_name: str, policy_name: str) -> bool:
    """Apply network policy to container."""
    return get_manager().apply_policy(container_name, policy_name)


def remove_policy(container_name: str) -> bool:
    """Remove network policy from container."""
    return get_manager().remove_policy(container_name)


def main():
    """CLI entry point."""
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Jail Firewall Manager")
    subparsers = parser.add_subparsers(dest="command", required=True)

    apply_parser = subparsers.add_parser("apply", help="Apply policy to container")
    apply_parser.add_argument("--container", required=True, help="Container name")
    apply_parser.add_argument("--policy", required=True, help="Policy name")

    remove_parser = subparsers.add_parser("remove", help="Remove policy from container")
    remove_parser.add_argument("--container", required=True, help="Container name")

    subparsers.add_parser("status", help="Show firewall status")
    subparsers.add_parser("list", help="List active policies")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    manager = FirewallManager()

    if args.command == "apply":
        if manager.apply_policy(args.container, args.policy):
            print(f"Applied {args.policy} to {args.container}")
        else:
            print("Failed to apply policy")
            exit(1)

    elif args.command == "remove":
        if manager.remove_policy(args.container):
            print(f"Removed policy from {args.container}")
        else:
            print("Failed to remove policy")
            exit(1)

    elif args.command == "status":
        status = manager.status()
        print(json.dumps(status, indent=2))

    elif args.command == "list":
        active = manager.list_active()
        if active:
            for container in active:
                policy = manager.check_policy(container)
                print(f"{container}: {policy}")
        else:
            print("No active firewall policies")


if __name__ == "__main__":
    main()
