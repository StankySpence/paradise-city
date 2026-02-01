"""Charter loader for Paradise City building isolation."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
import yaml
import re

@dataclass
class BuildingCharter:
    """Parsed building charter."""
    building: str
    purpose: str
    expertise: str
    version: str = "1.0.0"
    responsibilities: list[str] = field(default_factory=list)
    allowed_integrations: list[str] = field(default_factory=list)
    allowed_tools: list[str] = field(default_factory=list)
    anti_patterns: list[str] = field(default_factory=list)
    quality_standards: list[str] = field(default_factory=list)

    @classmethod
    def empty(cls, building: str) -> "BuildingCharter":
        """Create empty charter for building without CHARTER.md."""
        return cls(
            building=building,
            purpose=f"{building} operations",
            expertise=building,
        )

def _parse_yaml_frontmatter(content: str) -> tuple[dict, str]:
    """Extract YAML frontmatter from markdown."""
    if not content.startswith("---"):
        return {}, content

    parts = content.split("---", 2)
    if len(parts) < 3:
        return {}, content

    try:
        frontmatter = yaml.safe_load(parts[1])
        return frontmatter or {}, parts[2]
    except yaml.YAMLError:
        return {}, content

def _extract_list_section(content: str, header: str) -> list[str]:
    """Extract bullet list items from a markdown section."""
    pattern = rf"#+\s*{re.escape(header)}.*?\n((?:[-*]\s+.+\n?)+)"
    match = re.search(pattern, content, re.IGNORECASE)
    if not match:
        return []

    items = []
    for line in match.group(1).split("\n"):
        line = line.strip()
        if line.startswith(("-", "*")):
            items.append(line[1:].strip())
    return items

def load_charter(building: str) -> BuildingCharter:
    """
    Load charter for a building.

    Args:
        building: Building name (e.g., "factory", "controltower")

    Returns:
        BuildingCharter with parsed content, or empty charter if not found
    """
    # Find charter file
    base = Path(__file__).parent.parent
    charter_path = base / building / "CHARTER.md"

    if not charter_path.exists():
        return BuildingCharter.empty(building)

    content = charter_path.read_text()
    frontmatter, body = _parse_yaml_frontmatter(content)

    return BuildingCharter(
        building=frontmatter.get("building", building),
        purpose=frontmatter.get("purpose", f"{building} operations"),
        expertise=frontmatter.get("expertise", building),
        version=frontmatter.get("version", "1.0.0"),
        responsibilities=_extract_list_section(body, "Responsibilities"),
        allowed_integrations=_extract_list_section(body, "Allowed Integrations"),
        allowed_tools=frontmatter.get("allowed_tools", []),
        anti_patterns=_extract_list_section(body, "Forbidden") or _extract_list_section(body, "Anti-Patterns"),
        quality_standards=_extract_list_section(body, "Quality Standards"),
    )

def get_all_charters() -> dict[str, BuildingCharter]:
    """Load charters for all buildings that have them."""
    base = Path(__file__).parent.parent
    charters = {}

    for charter_file in base.glob("*/CHARTER.md"):
        building = charter_file.parent.name
        charters[building] = load_charter(building)

    return charters
