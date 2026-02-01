#!/usr/bin/env python3
"""Generate academy preambles 24-80 from modes.json. Run from project root."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODES_PATH = ROOT / "academy" / "catalog" / "modes.json"
PREAMBLES_DIR = ROOT / "academy" / "preambles"


def snake(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def when_to_use(cluster: str) -> str:
    m = {
        "STRATEGIC": "Strategy sessions, planning, roadmap decisions, prioritization, risk assessment.",
        "TACTICAL": "Execution planning, task breakdown, process design, automation, performance work.",
        "COLLABORATIVE": "Team alignment, meetings, feedback, conflict resolution, knowledge sharing.",
        "REFLECTIVE": "Retrospectives, self-assessment, learning from mistakes, bias checking.",
        "DIAGNOSTIC": "Debugging, incident investigation, root cause analysis, system profiling.",
        "SYNTHESIS": "Integrating information, building frameworks, theory formation, holistic understanding.",
    }
    return m.get(cluster, "When the situation calls for this type of reasoning.")


def example_placeholder(name: str, cluster: str) -> str:
    return f"**Scenario:** Apply {name} to a relevant problem in your domain.\n\n**Steps:** Use the thinking patterns above. Document your objective, approach, and outcome."


def main():
    data = json.loads(MODES_PATH.read_text())
    PREAMBLES_DIR.mkdir(parents=True, exist_ok=True)
    created = 0
    for m in data["modes"]:
        if m["id"] < 24:
            continue
        mid, name = m["id"], m["name"]
        desc = m["description"]
        kws = m["keywords"]
        cluster = m["cluster"]
        # Thinking patterns: 3-4 bullets from keywords + description
        patterns = [
            f"- Use {kws[0]} and {kws[1]} to drive reasoning",
            f"- Consider {kws[2]} and {kws[3] if len(kws) > 3 else kws[0]} in your approach",
            f"- {desc[:80]}{'...' if len(desc) > 80 else ''}",
        ]
        when = when_to_use(cluster)
        ex = example_placeholder(name, cluster)
        body = f"""# {name}

## Objective
{desc}.

## Thinking Patterns
{chr(10).join(patterns)}

## When to Use
{when}

## Example Application
{ex}
"""
        path = PREAMBLES_DIR / f"{mid:02d}_{snake(name)}.md"
        path.write_text(body, encoding="utf-8")
        created += 1
    print(f"Created {created} preambles (24-80) in {PREAMBLES_DIR}")


if __name__ == "__main__":
    main()
