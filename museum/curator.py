"""
Museum Curator

Receives, catalogs, and manages map/diagram artifacts from all buildings.
"""

import json
import hashlib
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import Optional


# Storage paths
MUSEUM_BASE = Path.home() / ".autonomous" / "paradise-city" / "museum"
CATALOG_PATH = MUSEUM_BASE / "catalog"
INBOX_PATH = MUSEUM_BASE / "inbox"


@dataclass
class Artifact:
    """A cataloged map or diagram."""

    id: str
    from_building: str
    artifact_type: str  # 'map', 'diagram', 'flow', 'architecture'
    name: str
    content: str
    received_at: str
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Artifact":
        return cls(**data)


class Curator:
    """
    Receives and catalogs artifacts from other buildings.

    Artifacts are stored in ~/.autonomous/paradise-city/museum/catalog/
    with an index file for fast searching.
    """

    def __init__(self):
        self.catalog_path = CATALOG_PATH
        self.inbox_path = INBOX_PATH
        self._ensure_paths()
        self._index: dict[str, dict] | None = None

    def _ensure_paths(self):
        """Create necessary directories."""
        self.catalog_path.mkdir(parents=True, exist_ok=True)
        self.inbox_path.mkdir(parents=True, exist_ok=True)

    @property
    def index_path(self) -> Path:
        return self.catalog_path / "index.json"

    def _load_index(self) -> dict[str, dict]:
        """Load the artifact index."""
        if self._index is not None:
            return self._index

        if self.index_path.exists():
            self._index = json.loads(self.index_path.read_text())
        else:
            self._index = {"artifacts": {}, "by_building": {}, "by_type": {}}

        return self._index

    def _save_index(self):
        """Save the artifact index."""
        if self._index is not None:
            self.index_path.write_text(json.dumps(self._index, indent=2))

    def _generate_id(self, from_building: str, artifact_type: str, name: str) -> str:
        """Generate unique artifact ID."""
        key = f"{from_building}-{artifact_type}-{name}"
        return hashlib.sha256(key.encode()).hexdigest()[:12]

    def receive(
        self,
        from_building: str,
        artifact_type: str,
        content: str,
        name: Optional[str] = None,
        **metadata,
    ) -> str:
        """
        Receive and catalog a map/diagram.

        Args:
            from_building: Source building key (e.g., 'kitchen')
            artifact_type: Type of artifact ('map', 'diagram', 'flow')
            content: The artifact content (usually ASCII art)
            name: Optional name, defaults to type
            **metadata: Additional metadata to store

        Returns:
            Artifact ID
        """
        if name is None:
            name = artifact_type

        artifact_id = self._generate_id(from_building, artifact_type, name)
        now = datetime.now().isoformat()

        artifact = Artifact(
            id=artifact_id,
            from_building=from_building,
            artifact_type=artifact_type,
            name=name,
            content=content,
            received_at=now,
            metadata=metadata,
        )

        # Store artifact file
        artifact_file = self.catalog_path / f"{artifact_id}.json"
        artifact_file.write_text(json.dumps(artifact.to_dict(), indent=2))

        # Update index
        index = self._load_index()
        index["artifacts"][artifact_id] = {
            "id": artifact_id,
            "from_building": from_building,
            "artifact_type": artifact_type,
            "name": name,
            "received_at": now,
        }

        # Update by_building index
        if from_building not in index["by_building"]:
            index["by_building"][from_building] = []
        if artifact_id not in index["by_building"][from_building]:
            index["by_building"][from_building].append(artifact_id)

        # Update by_type index
        if artifact_type not in index["by_type"]:
            index["by_type"][artifact_type] = []
        if artifact_id not in index["by_type"][artifact_type]:
            index["by_type"][artifact_type].append(artifact_id)

        self._save_index()
        return artifact_id

    def catalog(self) -> list[dict]:
        """
        List all cataloged artifacts.

        Returns:
            List of artifact summaries (without content).
        """
        index = self._load_index()
        return list(index["artifacts"].values())

    def search(self, query: str) -> list[dict]:
        """
        Search artifacts by keyword.

        Searches in name, building, type, and content.

        Args:
            query: Search string

        Returns:
            List of matching artifact summaries.
        """
        query_lower = query.lower()
        results = []

        index = self._load_index()
        for artifact_id, summary in index["artifacts"].items():
            # Check summary fields
            if (
                query_lower in summary.get("name", "").lower()
                or query_lower in summary.get("from_building", "").lower()
                or query_lower in summary.get("artifact_type", "").lower()
            ):
                results.append(summary)
                continue

            # Check content
            artifact = self.get(artifact_id)
            if artifact and query_lower in artifact.get("content", "").lower():
                results.append(summary)

        return results

    def get(self, artifact_id: str) -> Optional[dict]:
        """
        Get specific artifact by ID.

        Args:
            artifact_id: The artifact ID

        Returns:
            Full artifact dict including content, or None if not found.
        """
        artifact_file = self.catalog_path / f"{artifact_id}.json"
        if artifact_file.exists():
            return json.loads(artifact_file.read_text())
        return None

    def get_by_building(self, building: str) -> list[dict]:
        """Get all artifacts from a specific building."""
        index = self._load_index()
        artifact_ids = index["by_building"].get(building, [])
        return [self.get(aid) for aid in artifact_ids if self.get(aid)]

    def get_by_type(self, artifact_type: str) -> list[dict]:
        """Get all artifacts of a specific type."""
        index = self._load_index()
        artifact_ids = index["by_type"].get(artifact_type, [])
        return [self.get(aid) for aid in artifact_ids if self.get(aid)]

    def process_inbox(self) -> list[str]:
        """
        Process artifacts dropped in the inbox.

        Returns:
            List of processed artifact IDs.
        """
        processed = []
        for f in self.inbox_path.glob("*.json"):
            try:
                data = json.loads(f.read_text())
                artifact_id = self.receive(
                    from_building=data.get("building", "unknown"),
                    artifact_type=data.get("type", "unknown"),
                    content=data.get("content", ""),
                    name=data.get("name"),
                    **data.get("metadata", {}),
                )
                processed.append(artifact_id)
                f.unlink()  # Remove from inbox
            except Exception as e:
                print(f"Error processing {f}: {e}")

        return processed


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Museum Curator - Artifact Management")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # receive command
    receive_p = subparsers.add_parser("receive", help="Receive an artifact")
    receive_p.add_argument("--from", dest="from_building", required=True)
    receive_p.add_argument("--type", dest="artifact_type", required=True)
    receive_p.add_argument("--file", help="Read content from file")
    receive_p.add_argument("--name", help="Artifact name")

    # catalog command
    subparsers.add_parser("catalog", help="List all artifacts")

    # search command
    search_p = subparsers.add_parser("search", help="Search artifacts")
    search_p.add_argument("query", help="Search query")

    # get command
    get_p = subparsers.add_parser("get", help="Get specific artifact")
    get_p.add_argument("artifact_id", help="Artifact ID")

    # process-inbox command
    subparsers.add_parser("process-inbox", help="Process inbox artifacts")

    # Common options
    parser.add_argument("--json", action="store_true", help="Output as JSON")

    args = parser.parse_args()
    curator = Curator()

    if args.command == "receive":
        if args.file:
            content = Path(args.file).read_text()
        else:
            import sys

            content = sys.stdin.read()

        artifact_id = curator.receive(
            from_building=args.from_building,
            artifact_type=args.artifact_type,
            content=content,
            name=args.name,
        )
        if args.json:
            print(json.dumps({"artifact_id": artifact_id}))
        else:
            print(f"Received artifact: {artifact_id}")

    elif args.command == "catalog":
        artifacts = curator.catalog()
        if args.json:
            print(json.dumps(artifacts, indent=2))
        else:
            if not artifacts:
                print("No artifacts cataloged.")
            else:
                print(
                    f"{'ID':<14} {'Building':<12} {'Type':<10} {'Name':<20} {'Received':<20}"
                )
                print("-" * 78)
                for a in artifacts:
                    print(
                        f"{a['id']:<14} {a['from_building']:<12} "
                        f"{a['artifact_type']:<10} {a['name']:<20} "
                        f"{a['received_at'][:19]}"
                    )

    elif args.command == "search":
        results = curator.search(args.query)
        if args.json:
            print(json.dumps(results, indent=2))
        else:
            if not results:
                print(f"No artifacts matching '{args.query}'")
            else:
                print(f"Found {len(results)} artifact(s):")
                for r in results:
                    print(f"  [{r['id']}] {r['from_building']}/{r['name']}")

    elif args.command == "get":
        artifact = curator.get(args.artifact_id)
        if artifact:
            if args.json:
                print(json.dumps(artifact, indent=2))
            else:
                print(f"ID: {artifact['id']}")
                print(f"From: {artifact['from_building']}")
                print(f"Type: {artifact['artifact_type']}")
                print(f"Name: {artifact['name']}")
                print(f"Received: {artifact['received_at']}")
                print("\n--- Content ---")
                print(artifact["content"])
        else:
            print(f"Artifact not found: {args.artifact_id}")

    elif args.command == "process-inbox":
        processed = curator.process_inbox()
        if args.json:
            print(json.dumps({"processed": processed}))
        else:
            if processed:
                print(f"Processed {len(processed)} artifact(s):")
                for p in processed:
                    print(f"  - {p}")
            else:
                print("No artifacts in inbox.")


if __name__ == "__main__":
    main()
