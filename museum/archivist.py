"""
Museum Archivist

Handles versioned storage of artifacts with history tracking.
"""

import json
import hashlib
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import Optional


# Storage paths
MUSEUM_BASE = Path.home() / ".autonomous" / "paradise-city" / "museum"
ARCHIVES_PATH = MUSEUM_BASE / "archives"


@dataclass
class ArtifactVersion:
    """A specific version of an artifact."""

    version: str
    content: str
    stored_at: str
    content_hash: str
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "ArtifactVersion":
        return cls(**data)


@dataclass
class ArtifactRecord:
    """Full record of an artifact with all versions."""

    building: str
    name: str
    artifact_type: str
    created_at: str
    versions: list[ArtifactVersion] = field(default_factory=list)
    current_version: str = "1.0.0"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["versions"] = [
            v.to_dict() if isinstance(v, ArtifactVersion) else v for v in self.versions
        ]
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "ArtifactRecord":
        versions = [
            ArtifactVersion.from_dict(v) if isinstance(v, dict) else v
            for v in data.get("versions", [])
        ]
        return cls(
            building=data["building"],
            name=data["name"],
            artifact_type=data.get("artifact_type", "unknown"),
            created_at=data["created_at"],
            versions=versions,
            current_version=data.get("current_version", "1.0.0"),
        )


class Archivist:
    """
    Handles versioned storage and retrieval of artifacts.

    Artifacts are stored per-building in:
    ~/.autonomous/paradise-city/museum/archives/<building>/<name>.json
    """

    def __init__(self):
        self.archives_path = ARCHIVES_PATH
        self._ensure_paths()

    def _ensure_paths(self):
        """Create necessary directories."""
        self.archives_path.mkdir(parents=True, exist_ok=True)

    def _get_record_path(self, building: str, name: str) -> Path:
        """Get path to artifact record file."""
        building_path = self.archives_path / building
        building_path.mkdir(parents=True, exist_ok=True)
        # Sanitize name for filesystem
        safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
        return building_path / f"{safe_name}.json"

    def _content_hash(self, content: str) -> str:
        """Generate hash of content for change detection."""
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    def _increment_version(self, version: str, major: bool = False) -> str:
        """Increment version number."""
        parts = version.split(".")
        if len(parts) != 3:
            parts = ["1", "0", "0"]

        if major:
            return f"{int(parts[0]) + 1}.0.0"
        else:
            return f"{parts[0]}.{parts[1]}.{int(parts[2]) + 1}"

    def _load_record(self, building: str, name: str) -> Optional[ArtifactRecord]:
        """Load artifact record from disk."""
        path = self._get_record_path(building, name)
        if path.exists():
            data = json.loads(path.read_text())
            return ArtifactRecord.from_dict(data)
        return None

    def _save_record(self, record: ArtifactRecord):
        """Save artifact record to disk."""
        path = self._get_record_path(record.building, record.name)
        path.write_text(json.dumps(record.to_dict(), indent=2))

    def store(
        self,
        artifact: dict,
        version: bool = True,
        major_version: bool = False,
    ) -> str:
        """
        Store artifact with optional versioning.

        Args:
            artifact: Dict with 'building', 'name', 'content', and optional 'type'
            version: If True, create a new version. If False, overwrite.
            major_version: If True and versioning, bump major version.

        Returns:
            Version string of stored artifact.
        """
        building = artifact.get("building", "unknown")
        name = artifact.get("name", "unnamed")
        content = artifact.get("content", "")
        artifact_type = artifact.get("type", "unknown")
        metadata = artifact.get("metadata", {})

        now = datetime.now().isoformat()
        content_hash = self._content_hash(content)

        record = self._load_record(building, name)

        if record is None:
            # New artifact
            record = ArtifactRecord(
                building=building,
                name=name,
                artifact_type=artifact_type,
                created_at=now,
                versions=[],
                current_version="0.0.0",
            )

        # Check if content changed
        if record.versions:
            last_version = record.versions[-1]
            if last_version.content_hash == content_hash:
                # No change
                return record.current_version

        # Create new version
        if version:
            new_version = self._increment_version(record.current_version, major_version)
        else:
            new_version = record.current_version

        artifact_version = ArtifactVersion(
            version=new_version,
            content=content,
            stored_at=now,
            content_hash=content_hash,
            metadata=metadata,
        )

        if version:
            record.versions.append(artifact_version)
            record.current_version = new_version
        else:
            # Overwrite: keep only latest
            record.versions = [artifact_version]

        self._save_record(record)
        return new_version

    def retrieve(
        self,
        building: str,
        name: Optional[str] = None,
        version: str = "latest",
    ) -> Optional[dict]:
        """
        Retrieve artifact.

        Args:
            building: Building key
            name: Artifact name (if None, returns building summary)
            version: Version string or 'latest'

        Returns:
            Artifact dict or None if not found.
        """
        if name is None:
            # Return summary of building's artifacts
            building_path = self.archives_path / building
            if not building_path.exists():
                return None

            artifacts = []
            for f in building_path.glob("*.json"):
                record = ArtifactRecord.from_dict(json.loads(f.read_text()))
                artifacts.append(
                    {
                        "name": record.name,
                        "type": record.artifact_type,
                        "current_version": record.current_version,
                        "version_count": len(record.versions),
                    }
                )

            return {"building": building, "artifacts": artifacts}

        record = self._load_record(building, name)
        if record is None:
            return None

        if version == "latest":
            if not record.versions:
                return None
            target_version = record.versions[-1]
        else:
            # Find specific version
            target_version = None
            for v in record.versions:
                if v.version == version:
                    target_version = v
                    break

            if target_version is None:
                return None

        return {
            "building": record.building,
            "name": record.name,
            "type": record.artifact_type,
            "version": target_version.version,
            "content": target_version.content,
            "stored_at": target_version.stored_at,
            "content_hash": target_version.content_hash,
            "metadata": target_version.metadata,
        }

    def history(self, building: str, name: Optional[str] = None) -> list[dict]:
        """
        Get version history for building's artifacts.

        Args:
            building: Building key
            name: Specific artifact name, or None for all

        Returns:
            List of version history entries.
        """
        building_path = self.archives_path / building
        if not building_path.exists():
            return []

        results = []

        if name:
            # Specific artifact
            record = self._load_record(building, name)
            if record:
                for v in record.versions:
                    results.append(
                        {
                            "building": record.building,
                            "name": record.name,
                            "version": v.version,
                            "stored_at": v.stored_at,
                            "content_hash": v.content_hash,
                        }
                    )
        else:
            # All artifacts in building
            for f in building_path.glob("*.json"):
                record = ArtifactRecord.from_dict(json.loads(f.read_text()))
                for v in record.versions:
                    results.append(
                        {
                            "building": record.building,
                            "name": record.name,
                            "version": v.version,
                            "stored_at": v.stored_at,
                            "content_hash": v.content_hash,
                        }
                    )

        # Sort by timestamp
        results.sort(key=lambda x: x["stored_at"], reverse=True)
        return results

    def list_buildings(self) -> list[str]:
        """List all buildings with archived artifacts."""
        if not self.archives_path.exists():
            return []
        return [d.name for d in self.archives_path.iterdir() if d.is_dir()]

    def diff(
        self,
        building: str,
        name: str,
        version1: str,
        version2: str = "latest",
    ) -> Optional[dict]:
        """
        Compare two versions of an artifact.

        Returns basic diff info (not full content diff).
        """
        record = self._load_record(building, name)
        if record is None:
            return None

        v1 = None
        v2 = None

        for v in record.versions:
            if v.version == version1:
                v1 = v
            if v.version == version2 or (
                version2 == "latest" and v == record.versions[-1]
            ):
                v2 = v

        if v1 is None or v2 is None:
            return None

        return {
            "building": building,
            "name": name,
            "version1": {
                "version": v1.version,
                "stored_at": v1.stored_at,
                "hash": v1.content_hash,
            },
            "version2": {
                "version": v2.version,
                "stored_at": v2.stored_at,
                "hash": v2.content_hash,
            },
            "changed": v1.content_hash != v2.content_hash,
            "size_v1": len(v1.content),
            "size_v2": len(v2.content),
        }


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Museum Archivist - Versioned Storage")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # store command
    store_p = subparsers.add_parser("store", help="Store an artifact")
    store_p.add_argument("--file", required=True, help="File to store")
    store_p.add_argument("--building", required=True, help="Building key")
    store_p.add_argument("--name", help="Artifact name (defaults to filename)")
    store_p.add_argument("--type", default="unknown", help="Artifact type")
    store_p.add_argument(
        "--version", action="store_true", default=True, help="Enable versioning"
    )
    store_p.add_argument(
        "--no-version", action="store_true", help="Overwrite instead of version"
    )
    store_p.add_argument("--major", action="store_true", help="Bump major version")

    # retrieve command
    retrieve_p = subparsers.add_parser("retrieve", help="Retrieve an artifact")
    retrieve_p.add_argument("--building", required=True, help="Building key")
    retrieve_p.add_argument("--name", help="Artifact name")
    retrieve_p.add_argument(
        "--version", default="latest", help="Version (default: latest)"
    )

    # history command
    history_p = subparsers.add_parser("history", help="Get version history")
    history_p.add_argument("--building", required=True, help="Building key")
    history_p.add_argument("--name", help="Artifact name (optional)")

    # list command
    subparsers.add_parser("list", help="List all buildings with archives")

    # diff command
    diff_p = subparsers.add_parser("diff", help="Compare versions")
    diff_p.add_argument("--building", required=True)
    diff_p.add_argument("--name", required=True)
    diff_p.add_argument("--v1", required=True, help="First version")
    diff_p.add_argument(
        "--v2", default="latest", help="Second version (default: latest)"
    )

    # Common options
    parser.add_argument("--json", action="store_true", help="Output as JSON")

    args = parser.parse_args()
    archivist = Archivist()

    if args.command == "store":
        file_path = Path(args.file)
        if not file_path.exists():
            print(f"File not found: {args.file}")
            return

        content = file_path.read_text()
        name = args.name or file_path.stem

        artifact = {
            "building": args.building,
            "name": name,
            "content": content,
            "type": args.type,
        }

        version_str = archivist.store(
            artifact,
            version=not args.no_version,
            major_version=args.major,
        )

        if args.json:
            print(
                json.dumps(
                    {"version": version_str, "building": args.building, "name": name}
                )
            )
        else:
            print(f"Stored: {args.building}/{name} @ v{version_str}")

    elif args.command == "retrieve":
        result = archivist.retrieve(args.building, args.name, args.version)
        if result:
            if args.json:
                print(json.dumps(result, indent=2))
            elif args.name:
                print(f"Building: {result['building']}")
                print(f"Name: {result['name']}")
                print(f"Type: {result['type']}")
                print(f"Version: {result['version']}")
                print(f"Stored: {result['stored_at']}")
                print("\n--- Content ---")
                print(result["content"])
            else:
                print(f"Building: {result['building']}")
                print(f"Artifacts: {len(result['artifacts'])}")
                for a in result["artifacts"]:
                    print(
                        f"  - {a['name']} (v{a['current_version']}, {a['version_count']} versions)"
                    )
        else:
            print(
                f"Not found: {args.building}" + (f"/{args.name}" if args.name else "")
            )

    elif args.command == "history":
        history = archivist.history(args.building, args.name)
        if args.json:
            print(json.dumps(history, indent=2))
        else:
            if not history:
                print("No history found.")
            else:
                print(f"{'Version':<10} {'Name':<20} {'Stored At':<25} {'Hash':<18}")
                print("-" * 75)
                for h in history:
                    print(
                        f"v{h['version']:<9} {h['name']:<20} "
                        f"{h['stored_at'][:19]:<25} {h['content_hash']}"
                    )

    elif args.command == "list":
        buildings = archivist.list_buildings()
        if args.json:
            print(json.dumps(buildings))
        else:
            if buildings:
                print("Buildings with archives:")
                for b in buildings:
                    print(f"  - {b}")
            else:
                print("No archives found.")

    elif args.command == "diff":
        result = archivist.diff(args.building, args.name, args.v1, args.v2)
        if result:
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print(f"Comparing {result['building']}/{result['name']}")
                print(
                    f"  v{result['version1']['version']} ({result['size_v1']} bytes) @ {result['version1']['stored_at'][:19]}"
                )
                print(
                    f"  v{result['version2']['version']} ({result['size_v2']} bytes) @ {result['version2']['stored_at'][:19]}"
                )
                print(f"  Changed: {'Yes' if result['changed'] else 'No'}")
        else:
            print("Could not compare versions (not found)")


if __name__ == "__main__":
    main()
