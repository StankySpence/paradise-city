"""
Charter Manager - Manages building charters (PROTOCOL.md files).

Charters define each building's purpose, interfaces, and protocols.
The CharterManager provides access, forking, and merging of charters
for experimentation and evolution.
"""

import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class Charter:
    """Represents a building's charter."""

    building: str
    purpose: str
    status: str
    content: str
    path: Path
    last_updated: Optional[datetime] = None

    @classmethod
    def from_file(cls, path: Path, building: str) -> "Charter":
        """Parse a charter file into a Charter object."""
        content = path.read_text()

        # Extract metadata from PROTOCOL.md format
        purpose_match = re.search(r"\*\*Purpose:\*\*\s*(.+)", content)
        status_match = re.search(r"\*\*Status:\*\*\s*(\w+)", content)
        updated_match = re.search(r"\*\*Last Updated:\*\*\s*([\d-]+)", content)

        purpose = purpose_match.group(1) if purpose_match else "Unknown"
        status = status_match.group(1) if status_match else "Unknown"

        last_updated = None
        if updated_match:
            try:
                last_updated = datetime.strptime(updated_match.group(1), "%Y-%m-%d")
            except ValueError:
                pass

        return cls(
            building=building,
            purpose=purpose,
            status=status,
            content=content,
            path=path,
            last_updated=last_updated,
        )


class CharterManager:
    """
    Manages building charters (PROTOCOL.md files).

    Provides:
    - Listing all available charters
    - Reading charter content
    - Forking charters for experimentation
    - Merging experimental changes back
    - Discarding failed experiments
    """

    def __init__(
        self,
        charters_dir: Optional[Path] = None,
        forks_dir: Optional[Path] = None,
    ):
        """
        Initialize CharterManager.

        Args:
            charters_dir: Directory containing charter symlinks.
                         Defaults to museum/charters/
            forks_dir: Directory for experimental forks.
                      Defaults to ~/.autonomous/paradise-city/museum/charter_forks/
        """
        if charters_dir is None:
            charters_dir = Path(__file__).parent / "charters"
        self.charters_dir = charters_dir

        if forks_dir is None:
            forks_dir = Path.home() / ".autonomous" / "paradise-city" / "museum" / "charter_forks"
        self.forks_dir = forks_dir

    def list_charters(self) -> list[str]:
        """
        List all available building charters.

        Returns:
            List of building names that have charters.
        """
        if not self.charters_dir.exists():
            return []

        charters = []
        for charter_file in sorted(self.charters_dir.glob("*_charter.md")):
            # Extract building name from filename (e.g., factory_charter.md -> factory)
            building = charter_file.stem.replace("_charter", "")
            charters.append(building)

        return charters

    def get_charter(self, building: str) -> Optional[Charter]:
        """
        Get a building's charter.

        Args:
            building: Building name (e.g., "factory", "postal")

        Returns:
            Charter object if found, None otherwise.
        """
        charter_path = self.charters_dir / f"{building}_charter.md"

        if not charter_path.exists():
            return None

        # Resolve symlink to actual PROTOCOL.md
        resolved_path = charter_path.resolve()
        if not resolved_path.exists():
            return None

        return Charter.from_file(resolved_path, building)

    def fork_charter(self, building: str, experiment_name: str) -> Path:
        """
        Fork a charter for experimentation.

        Creates a copy of the charter that can be modified without
        affecting the original. Use merge_charter() to apply changes
        or discard_fork() to abandon them.

        Args:
            building: Building name to fork charter from
            experiment_name: Name for this experimental branch

        Returns:
            Path to the forked charter file.

        Raises:
            FileNotFoundError: If building charter doesn't exist.
            FileExistsError: If fork already exists.
        """
        charter = self.get_charter(building)
        if charter is None:
            raise FileNotFoundError(f"No charter found for building: {building}")

        # Create forks directory structure
        fork_dir = self.forks_dir / building
        fork_dir.mkdir(parents=True, exist_ok=True)

        fork_path = fork_dir / f"{experiment_name}.md"
        if fork_path.exists():
            raise FileExistsError(f"Fork already exists: {experiment_name} for {building}")

        # Copy current charter content to fork
        fork_path.write_text(charter.content)

        return fork_path

    def merge_charter(self, experiment_name: str, building: str) -> bool:
        """
        Merge an experimental fork back to the main charter.

        Replaces the building's PROTOCOL.md with the forked content.

        Args:
            experiment_name: Name of the experimental fork
            building: Building to merge into

        Returns:
            True if merge successful, False otherwise.
        """
        fork_path = self.forks_dir / building / f"{experiment_name}.md"
        if not fork_path.exists():
            return False

        charter = self.get_charter(building)
        if charter is None:
            return False

        # Get the actual PROTOCOL.md path (resolve symlink)
        protocol_path = charter.path

        # Backup original
        backup_path = protocol_path.with_suffix(".md.bak")
        shutil.copy2(protocol_path, backup_path)

        try:
            # Write forked content to original
            fork_content = fork_path.read_text()
            protocol_path.write_text(fork_content)

            # Remove fork after successful merge
            fork_path.unlink()

            # Clean up empty fork directories
            fork_dir = self.forks_dir / building
            if fork_dir.exists() and not any(fork_dir.iterdir()):
                fork_dir.rmdir()

            return True
        except Exception:
            # Restore from backup on failure
            if backup_path.exists():
                shutil.copy2(backup_path, protocol_path)
            return False

    def discard_fork(self, building: str, experiment_name: str) -> bool:
        """
        Discard an experimental fork without merging.

        Args:
            building: Building name
            experiment_name: Name of the fork to discard

        Returns:
            True if fork was discarded, False if it didn't exist.
        """
        fork_path = self.forks_dir / building / f"{experiment_name}.md"
        if not fork_path.exists():
            return False

        fork_path.unlink()

        # Clean up empty fork directories
        fork_dir = self.forks_dir / building
        if fork_dir.exists() and not any(fork_dir.iterdir()):
            fork_dir.rmdir()

        return True

    def list_forks(self, building: Optional[str] = None) -> list[tuple[str, str]]:
        """
        List all experimental forks.

        Args:
            building: Optional filter by building name

        Returns:
            List of (building, experiment_name) tuples.
        """
        if not self.forks_dir.exists():
            return []

        forks = []
        buildings_to_check = [building] if building else [d.name for d in self.forks_dir.iterdir()]

        for bldg in buildings_to_check:
            fork_dir = self.forks_dir / bldg
            if fork_dir.exists() and fork_dir.is_dir():
                for fork_file in fork_dir.glob("*.md"):
                    experiment_name = fork_file.stem
                    forks.append((bldg, experiment_name))

        return sorted(forks)


# CLI for manual testing
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Charter Manager CLI")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # list command
    list_parser = subparsers.add_parser("list", help="List all charters")

    # get command
    get_parser = subparsers.add_parser("get", help="Get a charter")
    get_parser.add_argument("building", help="Building name")

    # fork command
    fork_parser = subparsers.add_parser("fork", help="Fork a charter")
    fork_parser.add_argument("building", help="Building name")
    fork_parser.add_argument("experiment", help="Experiment name")

    # merge command
    merge_parser = subparsers.add_parser("merge", help="Merge a fork")
    merge_parser.add_argument("building", help="Building name")
    merge_parser.add_argument("experiment", help="Experiment name")

    # discard command
    discard_parser = subparsers.add_parser("discard", help="Discard a fork")
    discard_parser.add_argument("building", help="Building name")
    discard_parser.add_argument("experiment", help="Experiment name")

    # forks command
    forks_parser = subparsers.add_parser("forks", help="List all forks")
    forks_parser.add_argument("--building", help="Filter by building")

    args = parser.parse_args()
    cm = CharterManager()

    if args.command == "list":
        charters = cm.list_charters()
        print(f"Found {len(charters)} charters:")
        for name in charters:
            charter = cm.get_charter(name)
            status = charter.status if charter else "?"
            print(f"  {name}: {status}")

    elif args.command == "get":
        charter = cm.get_charter(args.building)
        if charter:
            print(f"Building: {charter.building}")
            print(f"Purpose: {charter.purpose}")
            print(f"Status: {charter.status}")
            print(f"Path: {charter.path}")
            if charter.last_updated:
                print(f"Last Updated: {charter.last_updated.date()}")
        else:
            print(f"No charter found for: {args.building}")

    elif args.command == "fork":
        try:
            path = cm.fork_charter(args.building, args.experiment)
            print(f"Created fork: {path}")
        except (FileNotFoundError, FileExistsError) as e:
            print(f"Error: {e}")

    elif args.command == "merge":
        if cm.merge_charter(args.experiment, args.building):
            print(f"Merged {args.experiment} into {args.building}")
        else:
            print(f"Failed to merge {args.experiment} into {args.building}")

    elif args.command == "discard":
        if cm.discard_fork(args.building, args.experiment):
            print(f"Discarded fork: {args.building}/{args.experiment}")
        else:
            print(f"Fork not found: {args.building}/{args.experiment}")

    elif args.command == "forks":
        forks = cm.list_forks(args.building)
        if forks:
            print(f"Found {len(forks)} forks:")
            for bldg, exp in forks:
                print(f"  {bldg}/{exp}")
        else:
            print("No forks found")

    else:
        parser.print_help()
