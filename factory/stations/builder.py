#!/usr/bin/env python3
"""Builder Station - Handles implementation work."""

from pathlib import Path

from .base import StationWorker, WorkResult


class BuilderWorker(StationWorker):
    """
    Builder station worker - handles implementation tasks.

    The builder is the primary implementation station, responsible
    for creating code, features, and changes based on execution plans.
    """

    def __init__(self, worker_id: str = "builder-001"):
        """Initialize builder worker."""
        super().__init__("builder", worker_id)

    def process(self, ticket_data: dict) -> WorkResult:
        """
        Process an implementation ticket.

        Creates a handoff document for the implementation task.

        Args:
            ticket_data: The ticket data to process

        Returns:
            WorkResult with handoff document path
        """
        ticket_id = ticket_data["id"]
        description = ticket_data.get("description", "")
        execution_plan = ticket_data.get("execution_plan", {})
        phases = execution_plan.get("phases", [])

        # Create handoff document
        handoff_dir = Path.home() / ".autonomous" / "thoughts" / "handoffs"
        handoff_dir.mkdir(parents=True, exist_ok=True)
        handoff_path = handoff_dir / f"HANDOFF-{ticket_id}.md"

        content = f"""# Implementation Handoff: {ticket_id}

## Goal
{description}

## Execution Plan
"""
        if phases:
            content += f"\n### Phases ({len(phases)} total)\n"
            for i, phase in enumerate(phases, 1):
                content += f"""
#### Phase {i}: {phase.get("name", "Unnamed")}
- **Station:** {phase.get("station", "builder")}
- **Description:** {phase.get("description", "")}
- **Time Estimate:** {phase.get("estimated_time_minutes", 0)} minutes
- **Cost Estimate:** ${phase.get("estimated_cost_dollars", 0):.2f}
- **Dependencies:** {", ".join(phase.get("dependencies", [])) or "None"}
- **Success Criteria:**
"""
                for criterion in phase.get("success_criteria", []):
                    content += f"  - {criterion}\n"
        else:
            content += "\nNo structured phases - implement based on goal description.\n"

        content += f"""
## Instructions
1. Review each phase above
2. Implement in order, respecting dependencies
3. Verify success criteria before moving to next phase
4. Report blockers immediately
5. Create a completion report when done

## Tracking
- **Ticket ID:** {ticket_id}
- **Priority:** {ticket_data.get("priority", "P2")}
- **Station:** builder

## Status Checklist
"""
        for i, phase in enumerate(phases, 1):
            content += f"- [ ] Phase {i}: {phase.get('name', 'Unnamed')}\n"
        content += "- [ ] Final verification\n"

        handoff_path.write_text(content)

        return WorkResult(
            success=True,
            output=f"Created handoff document at {handoff_path}",
            artifacts=[str(handoff_path)],
            cost_dollars=0.01,
        )


if __name__ == "__main__":
    import sys

    # Run as standalone worker
    worker = BuilderWorker()

    if len(sys.argv) > 1 and sys.argv[1] == "--once":
        did_work = worker.run_once()
        print(f"Did work: {did_work}")
    else:
        worker.run(interval=5)
