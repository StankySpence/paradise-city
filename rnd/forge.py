#!/usr/bin/env python3
"""
Forge - Skill Generator from Detected Patterns.

Takes patterns from PatternRecognizer and generates new skills:
- Analyzes pattern to determine skill structure
- Generates SKILL.md template
- Queues for human approval via Postal
- Registers approved skills in SkillTree

USAGE:
    python -m rnd.forge propose              # Propose new skills from patterns
    python -m rnd.forge generate <pattern>   # Generate skill from specific pattern
    python -m rnd.forge pending              # List skills awaiting approval
    python -m rnd.forge approve <skill_id>   # Approve a pending skill
    python -m rnd.forge reject <skill_id>    # Reject a pending skill
"""

import json
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

from rnd.patterns import DetectedPattern, PatternRecognizer, PatternType, get_recognizer


class SkillStatus(Enum):
    """Status of a generated skill."""

    PROPOSED = "proposed"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    REGISTERED = "registered"


@dataclass
class GeneratedSkill:
    """A skill generated from a detected pattern."""

    id: str
    name: str
    description: str
    source_pattern: DetectedPattern
    skill_template: str  # SKILL.md content
    confidence: float
    status: SkillStatus = SkillStatus.PROPOSED
    requires_review: bool = True  # Human approval needed
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    approved_at: Optional[datetime] = None
    approved_by: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "source_pattern": self.source_pattern.to_dict(),
            "skill_template": self.skill_template,
            "confidence": self.confidence,
            "status": self.status.value,
            "requires_review": self.requires_review,
            "created_at": self.created_at.isoformat(),
            "approved_at": self.approved_at.isoformat() if self.approved_at else None,
            "approved_by": self.approved_by,
        }


class Forge:
    """
    Generates new skills from detected patterns.

    Flow:
    1. PatternRecognizer finds patterns
    2. Forge generates skill templates
    3. Skills queue for human approval (via Postal)
    4. Approved skills register in SkillTree
    """

    DB_PATH = Path.home() / ".autonomous" / "paradise-city" / "rnd" / "forge.db"

    # Skill template for generated skills
    SKILL_TEMPLATE = """---
name: {name}
description: {description}
allowed-tools: [{tools}]
generated: true
source-pattern: {pattern_type}
confidence: {confidence:.0%}
---

# {title}

{description}

## When to Use

{when_to_use}

## Pattern Source

This skill was auto-generated from detected pattern:
- Type: {pattern_type}
- Occurrences: {occurrences}
- Confidence: {confidence:.0%}

## Procedure

{procedure}

## Validation

{validation}
"""

    def __init__(
        self,
        pattern_recognizer: Optional[PatternRecognizer] = None,
        skill_tree=None,
        db_path: Optional[Path] = None,
    ):
        """
        Initialize Forge.

        Args:
            pattern_recognizer: Optional PatternRecognizer instance
            skill_tree: Optional SkillTree instance
            db_path: Optional custom database path
        """
        self._recognizer = pattern_recognizer
        self._skill_tree = skill_tree
        self.db_path = db_path or self.DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @property
    def recognizer(self) -> PatternRecognizer:
        """Lazy load PatternRecognizer."""
        if self._recognizer is None:
            self._recognizer = get_recognizer()
        return self._recognizer

    @property
    def skill_tree(self):
        """Lazy load SkillTree."""
        if self._skill_tree is None:
            try:
                from immigration.skill_tree import SkillTree

                self._skill_tree = SkillTree()
            except ImportError:
                self._skill_tree = None
        return self._skill_tree

    def _init_db(self) -> None:
        """Initialize database schema."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS generated_skills (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    source_pattern_json TEXT NOT NULL,
                    skill_template TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    status TEXT NOT NULL,
                    requires_review INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    approved_at TEXT,
                    approved_by TEXT
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_skills_status
                ON generated_skills(status)
            """)

    def generate_from_pattern(self, pattern: DetectedPattern) -> Optional[GeneratedSkill]:
        """
        Generate a skill from a detected pattern.

        Returns None if pattern doesn't warrant a skill.
        """
        # Determine if pattern warrants a skill
        if pattern.confidence < 0.5 or pattern.occurrences < 3:
            return None

        # Generate skill name from suggested_skill or pattern type
        name = pattern.suggested_skill or f"auto_{pattern.pattern_type.value}"
        name = name.replace(" ", "_").lower()[:30]

        # Generate skill template based on pattern type
        template = self._generate_template(pattern)

        skill = GeneratedSkill(
            id=str(uuid.uuid4())[:8],
            name=name,
            description=pattern.description,
            source_pattern=pattern,
            skill_template=template,
            confidence=pattern.confidence,
            requires_review=True,
        )

        # Save to database
        self._save_skill(skill)

        return skill

    def _generate_template(self, pattern: DetectedPattern) -> str:
        """Generate SKILL.md template from pattern."""
        # Determine tools based on pattern type
        if pattern.pattern_type == PatternType.FAILURE_CLUSTER:
            tools = "Bash, Read, Edit"
            when_to_use = f"When encountering errors similar to: {pattern.error_signature or pattern.description[:50]}"
            procedure = """1. Read the error message and stack trace
2. Identify the root cause based on pattern
3. Apply the known fix
4. Verify the fix works"""
            validation = "Run the failing command and verify it succeeds."

        elif pattern.pattern_type == PatternType.SUCCESS_PATTERN:
            tools = "Bash, Read"
            when_to_use = f"When performing {pattern.task_sequence[0] if pattern.task_sequence else 'similar'} tasks"
            procedure = """1. Follow the established successful pattern
2. Verify each step completes
3. Report results"""
            validation = "Task completes successfully without errors."

        elif pattern.pattern_type == PatternType.MEMORY_GAP:
            tools = "Read, WebSearch"
            when_to_use = f"When researching: {pattern.description[:50]}"
            procedure = """1. Search memory for existing knowledge
2. If not found, research externally
3. Add findings to memory for future reference"""
            validation = "Information found and stored in memory."

        else:  # SKILL_GAP
            tools = "Bash, Read, Edit"
            when_to_use = f"When facing: {pattern.description[:50]}"
            procedure = """1. Analyze the task requirements
2. Apply improved approach
3. Verify results
4. Record successful approach for future"""
            validation = "Task succeeds with improved approach."

        return self.SKILL_TEMPLATE.format(
            name=pattern.suggested_skill or "auto_generated",
            description=pattern.description,
            tools=tools,
            pattern_type=pattern.pattern_type.value,
            confidence=pattern.confidence,
            title=pattern.suggested_skill or pattern.pattern_type.value.replace("_", " ").title(),
            when_to_use=when_to_use,
            occurrences=pattern.occurrences,
            procedure=procedure,
            validation=validation,
        )

    def _save_skill(self, skill: GeneratedSkill) -> None:
        """Save skill to database."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO generated_skills
                (id, name, description, source_pattern_json, skill_template,
                 confidence, status, requires_review, created_at, approved_at, approved_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    skill.id,
                    skill.name,
                    skill.description,
                    json.dumps(skill.source_pattern.to_dict()),
                    skill.skill_template,
                    skill.confidence,
                    skill.status.value,
                    1 if skill.requires_review else 0,
                    skill.created_at.isoformat(),
                    skill.approved_at.isoformat() if skill.approved_at else None,
                    skill.approved_by,
                ),
            )

    def propose_skills(self, limit: int = 5) -> list[GeneratedSkill]:
        """
        Scan patterns and propose new skills.

        Returns list of generated skills awaiting approval.
        """
        patterns = self.recognizer.detect_all(limit=limit * 2)

        proposed = []
        for pattern in patterns:
            # Check if skill already exists for this pattern
            if self._skill_exists(pattern):
                continue

            skill = self.generate_from_pattern(pattern)
            if skill:
                skill.status = SkillStatus.PENDING_APPROVAL
                self._save_skill(skill)
                proposed.append(skill)

                if len(proposed) >= limit:
                    break

        return proposed

    def _skill_exists(self, pattern: DetectedPattern) -> bool:
        """Check if a skill already exists for this pattern."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                SELECT COUNT(*) FROM generated_skills
                WHERE name = ? AND status != 'rejected'
            """,
                (pattern.suggested_skill or f"auto_{pattern.pattern_type.value}",),
            )
            count = cursor.fetchone()[0]
            return count > 0

    def get_pending(self) -> list[GeneratedSkill]:
        """Get skills awaiting approval."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT * FROM generated_skills
                WHERE status = 'pending_approval'
                ORDER BY confidence DESC
            """)

            return [self._row_to_skill(row) for row in cursor.fetchall()]

    def _row_to_skill(self, row) -> GeneratedSkill:
        """Convert database row to GeneratedSkill."""
        pattern_data = json.loads(row["source_pattern_json"])
        pattern = DetectedPattern(
            pattern_type=PatternType(pattern_data["pattern_type"]),
            description=pattern_data["description"],
            occurrences=pattern_data["occurrences"],
            confidence=pattern_data["confidence"],
            source_ids=pattern_data["source_ids"],
            suggested_skill=pattern_data.get("suggested_skill"),
            error_signature=pattern_data.get("error_signature"),
            task_sequence=pattern_data.get("task_sequence"),
        )

        return GeneratedSkill(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            source_pattern=pattern,
            skill_template=row["skill_template"],
            confidence=row["confidence"],
            status=SkillStatus(row["status"]),
            requires_review=bool(row["requires_review"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            approved_at=datetime.fromisoformat(row["approved_at"]) if row["approved_at"] else None,
            approved_by=row["approved_by"],
        )

    def approve(self, skill_id: str, approved_by: str = "human") -> bool:
        """
        Approve a pending skill.

        Returns True if approved, False if not found.
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                UPDATE generated_skills
                SET status = 'approved',
                    approved_at = ?,
                    approved_by = ?
                WHERE id = ? AND status = 'pending_approval'
            """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    approved_by,
                    skill_id,
                ),
            )

            return cursor.rowcount > 0

    def reject(self, skill_id: str, rejected_by: str = "human") -> bool:
        """
        Reject a pending skill.

        Returns True if rejected, False if not found.
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                UPDATE generated_skills
                SET status = 'rejected',
                    approved_at = ?,
                    approved_by = ?
                WHERE id = ? AND status = 'pending_approval'
            """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    f"rejected_by_{rejected_by}",
                    skill_id,
                ),
            )

            return cursor.rowcount > 0

    def register_skill(self, skill_id: str) -> bool:
        """
        Register an approved skill in SkillTree.

        Returns True if registered, False if not approved or failed.
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT * FROM generated_skills
                WHERE id = ? AND status = 'approved'
            """,
                (skill_id,),
            )

            row = cursor.fetchone()
            if not row:
                return False

            skill = self._row_to_skill(row)

            # Write skill file to ~/.claude/skills/
            skill_dir = Path.home() / ".claude" / "skills" / skill.name
            skill_dir.mkdir(parents=True, exist_ok=True)

            skill_file = skill_dir / "SKILL.md"
            skill_file.write_text(skill.skill_template)

            # Update status
            conn.execute(
                """
                UPDATE generated_skills
                SET status = 'registered'
                WHERE id = ?
            """,
                (skill_id,),
            )

            return True

    def get_stats(self) -> dict:
        """Get Forge statistics."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT status, COUNT(*) as count
                FROM generated_skills
                GROUP BY status
            """)

            by_status = dict(cursor.fetchall())

            cursor = conn.execute("""
                SELECT AVG(confidence) FROM generated_skills
            """)
            avg_confidence = cursor.fetchone()[0] or 0

            return {
                "by_status": by_status,
                "total_skills": sum(by_status.values()),
                "avg_confidence": avg_confidence,
                "pending_count": by_status.get("pending_approval", 0),
                "registered_count": by_status.get("registered", 0),
            }


# Singleton instance
_forge: Optional[Forge] = None


def get_forge() -> Forge:
    """Get or create singleton Forge instance."""
    global _forge
    if _forge is None:
        _forge = Forge()
    return _forge


def reset_forge() -> None:
    """Reset singleton instance."""
    global _forge
    _forge = None


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Forge - Skill Generator")
    subparsers = parser.add_subparsers(dest="command")

    # propose command
    propose_parser = subparsers.add_parser("propose", help="Propose new skills from patterns")
    propose_parser.add_argument("--limit", type=int, default=5, help="Max skills to propose")
    propose_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # pending command
    pending_parser = subparsers.add_parser("pending", help="List skills awaiting approval")
    pending_parser.add_argument("--json", action="store_true")

    # approve command
    approve_parser = subparsers.add_parser("approve", help="Approve a pending skill")
    approve_parser.add_argument("skill_id", help="Skill ID to approve")

    # reject command
    reject_parser = subparsers.add_parser("reject", help="Reject a pending skill")
    reject_parser.add_argument("skill_id", help="Skill ID to reject")

    # register command
    register_parser = subparsers.add_parser("register", help="Register an approved skill")
    register_parser.add_argument("skill_id", help="Skill ID to register")

    # stats command
    subparsers.add_parser("stats", help="Show Forge statistics")

    # generate-template command
    template_parser = subparsers.add_parser("generate-template", help="Generate template preview")
    template_parser.add_argument("pattern_name", help="Pattern name to generate from")

    args = parser.parse_args()

    forge = get_forge()

    if args.command == "propose":
        skills = forge.propose_skills(limit=args.limit)
        if args.json:
            print(json.dumps([s.to_dict() for s in skills], indent=2))
        else:
            if not skills:
                print("No new skills to propose.")
            else:
                print(f"\nProposed {len(skills)} new skills:\n")
                for s in skills:
                    print(f"  [{s.id}] {s.name}")
                    print(f"      {s.description[:60]}...")
                    print(f"      Confidence: {s.confidence:.0%}")
                    print()

    elif args.command == "pending":
        skills = forge.get_pending()
        if args.json:
            print(json.dumps([s.to_dict() for s in skills], indent=2))
        else:
            if not skills:
                print("No skills pending approval.")
            else:
                print(f"\n{len(skills)} skills pending approval:\n")
                for s in skills:
                    print(f"  [{s.id}] {s.name}")
                    print(f"      {s.description[:60]}...")
                    print(f"      Confidence: {s.confidence:.0%}")
                    print(f"      Created: {s.created_at.strftime('%Y-%m-%d %H:%M')}")
                    print()

    elif args.command == "approve":
        if forge.approve(args.skill_id):
            print(f"Approved skill: {args.skill_id}")
            print("Run 'python -m rnd.forge register {args.skill_id}' to install it.")
        else:
            print(f"Skill not found or not pending: {args.skill_id}")

    elif args.command == "reject":
        if forge.reject(args.skill_id):
            print(f"Rejected skill: {args.skill_id}")
        else:
            print(f"Skill not found or not pending: {args.skill_id}")

    elif args.command == "register":
        if forge.register_skill(args.skill_id):
            print(f"Registered skill: {args.skill_id}")
            print("Skill is now available in ~/.claude/skills/")
        else:
            print(f"Skill not found or not approved: {args.skill_id}")

    elif args.command == "stats":
        stats = forge.get_stats()
        print("Forge Statistics:")
        print(f"  Total skills: {stats['total_skills']}")
        print(f"  By status: {stats['by_status']}")
        print(f"  Pending: {stats['pending_count']}")
        print(f"  Registered: {stats['registered_count']}")
        print(f"  Avg confidence: {stats['avg_confidence']:.0%}")

    elif args.command == "generate-template":
        # Create a mock pattern for template preview
        from rnd.patterns import DetectedPattern, PatternType

        pattern = DetectedPattern(
            pattern_type=PatternType.SUCCESS_PATTERN,
            description=f"Demo pattern for {args.pattern_name}",
            occurrences=5,
            confidence=0.8,
            source_ids=[],
            suggested_skill=args.pattern_name,
        )
        template = forge._generate_template(pattern)
        print(template)

    else:
        parser.print_help()
