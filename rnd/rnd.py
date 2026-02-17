#!/usr/bin/env python3
"""
R&D - Unified Research and Development Building.

Combines Library (research) and Lab (experiments) into a unified workflow.
Provides a seamless pipeline from research question to implemented artifact.
"""

import argparse
import json
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

from .experiments import Experiment, Improvement, Lab

# Import from local modules (formerly library and lab buildings)
from .research import Library, ResearchProject, ResearchStatus


class PipelineStage(Enum):
    """Stages in the R&D pipeline."""

    QUESTION = "question"  # Initial research question
    RESEARCHING = "researching"  # Gathering information
    NOTES = "notes"  # Collected notes
    SYNTHESIS = "synthesis"  # Research synthesized
    SKETCH = "sketch"  # Experiment planned
    EXPERIMENTING = "experimenting"  # Running experiment
    ITERATING = "iterating"  # Refining approach
    ARTIFACT = "artifact"  # Complete output
    COMPLETE = "complete"  # Fully done


@dataclass
class Pipeline:
    """A complete R&D pipeline from question to artifact."""

    id: str
    research_id: Optional[str] = None
    experiment_id: Optional[str] = None
    stage: PipelineStage = PipelineStage.QUESTION
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "research_id": self.research_id,
            "experiment_id": self.experiment_id,
            "stage": self.stage.value,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Pipeline":
        return cls(
            id=data["id"],
            research_id=data.get("research_id"),
            experiment_id=data.get("experiment_id"),
            stage=PipelineStage(data.get("stage", "question")),
            created_at=datetime.fromisoformat(data["created_at"])
            if data.get("created_at")
            else datetime.now(timezone.utc),
            completed_at=datetime.fromisoformat(data["completed_at"])
            if data.get("completed_at")
            else None,
            metadata=data.get("metadata", {}),
        )


class RnD:
    """
    R&D - Unified Research and Development Building.

    Combines Library (research) and Lab (experiments) into a single interface.
    Supports full pipeline from question through artifact.
    """

    DEFAULT_DIR = Path.home() / ".autonomous" / "paradise-city" / "rnd"

    def __init__(self, data_dir: Optional[Path] = None):
        """
        Initialize R&D building.

        Args:
            data_dir: Base directory for R&D data.
        """
        self.data_dir = Path(data_dir) if data_dir else self.DEFAULT_DIR
        self.pipelines_dir = self.data_dir / "pipelines"
        self.pipelines_dir.mkdir(parents=True, exist_ok=True)

        # Initialize underlying buildings
        self._library = Library()
        self._lab = Lab()

    def _generate_pipeline_id(self) -> str:
        """Generate unique pipeline ID."""
        suffix = uuid.uuid4().hex[:8].upper()
        return f"RND-{suffix}"

    def _load_pipeline(self, pipeline_id: str) -> Optional[Pipeline]:
        """Load a pipeline from disk."""
        path = self.pipelines_dir / f"{pipeline_id}.json"
        if not path.exists():
            return None
        return Pipeline.from_dict(json.loads(path.read_text()))

    def _save_pipeline(self, pipeline: Pipeline) -> None:
        """Save a pipeline to disk."""
        path = self.pipelines_dir / f"{pipeline.id}.json"
        tmp_path = path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(pipeline.to_dict(), indent=2))
        tmp_path.rename(path)

    # =========================================================================
    # RESEARCH METHODS (delegating to Library)
    # =========================================================================

    def question(self, query: str, context: Optional[dict] = None, pipeline: bool = True) -> str:
        """
        Create a research question.

        Args:
            query: The research question
            context: Optional context
            pipeline: Whether to create a pipeline (default True)

        Returns:
            project_id (or pipeline_id if pipeline=True)
        """
        project_id = self._library.question(query, context)

        if pipeline:
            pipe = Pipeline(
                id=self._generate_pipeline_id(),
                research_id=project_id,
                stage=PipelineStage.QUESTION,
                metadata={"query": query},
            )
            self._save_pipeline(pipe)
            return pipe.id

        return project_id

    def research(self, id: str, sources: Optional[list[str]] = None) -> list[dict]:
        """
        Execute research.

        Args:
            id: Pipeline ID or project ID
            sources: Optional sources to research

        Returns:
            List of notes gathered
        """
        # Check if it's a pipeline
        pipeline = self._load_pipeline(id)
        if pipeline:
            project_id = pipeline.research_id
            result = self._library.research(project_id, sources)
            pipeline.stage = PipelineStage.RESEARCHING
            self._save_pipeline(pipeline)
            return result

        return self._library.research(id, sources)

    def add_note(self, id: str, source: str, content: str) -> dict:
        """Add a research note."""
        pipeline = self._load_pipeline(id)
        project_id = pipeline.research_id if pipeline else id

        note = self._library.add_note(project_id, source, content)

        if pipeline:
            pipeline.stage = PipelineStage.NOTES
            self._save_pipeline(pipeline)

        return note

    def synthesize(self, id: str, manual_synthesis: Optional[str] = None) -> str:
        """Synthesize research notes."""
        pipeline = self._load_pipeline(id)
        project_id = pipeline.research_id if pipeline else id

        synthesis = self._library.synthesize(project_id, manual_synthesis)

        if pipeline:
            pipeline.stage = PipelineStage.SYNTHESIS
            self._save_pipeline(pipeline)

        return synthesis

    def get_research(self, id: str) -> Optional[ResearchProject]:
        """Get research project."""
        pipeline = self._load_pipeline(id)
        project_id = pipeline.research_id if pipeline else id
        return self._library.get(project_id)

    def search_notes(self, query: str) -> list[dict]:
        """Search across all notes."""
        return self._library.search_notes(query)

    # =========================================================================
    # EXPERIMENT METHODS (delegating to Lab)
    # =========================================================================

    def sketch(
        self, name: str, hypothesis: str, approach: str, pipeline_id: Optional[str] = None
    ) -> str:
        """
        Create experiment sketch.

        Args:
            name: Experiment name
            hypothesis: What we're testing
            approach: Initial approach
            pipeline_id: Optional pipeline to link to

        Returns:
            experiment_id
        """
        exp_id = self._lab.sketch(name, hypothesis, approach)

        if pipeline_id:
            pipeline = self._load_pipeline(pipeline_id)
            if pipeline:
                pipeline.experiment_id = exp_id
                pipeline.stage = PipelineStage.SKETCH
                self._save_pipeline(pipeline)

        return exp_id

    def experiment(self, id: str) -> dict:
        """Run experiment."""
        pipeline = self._load_pipeline(id)
        if pipeline:
            exp_id = pipeline.experiment_id
            if not exp_id:
                raise ValueError(
                    f"Pipeline {id} has no experiment. Create one with sketch() first."
                )
            result = self._lab.experiment(exp_id)
            pipeline.stage = PipelineStage.EXPERIMENTING
            self._save_pipeline(pipeline)
            return result

        return self._lab.experiment(id)

    def iterate(self, id: str, notes: str) -> dict:
        """Add iteration to experiment."""
        pipeline = self._load_pipeline(id)
        exp_id = pipeline.experiment_id if pipeline else id

        result = self._lab.iterate(exp_id, notes)

        if pipeline:
            pipeline.stage = PipelineStage.ITERATING
            self._save_pipeline(pipeline)

        return result

    def artifact(self, id: str, output: str) -> str:
        """Package experiment as artifact."""
        pipeline = self._load_pipeline(id)
        exp_id = pipeline.experiment_id if pipeline else id

        artifact_id = self._lab.artifact(exp_id, output)

        if pipeline:
            pipeline.stage = PipelineStage.ARTIFACT
            pipeline.completed_at = datetime.now(timezone.utc)
            self._save_pipeline(pipeline)

        return artifact_id

    def fail(self, id: str, reason: str) -> None:
        """Mark experiment as failed."""
        pipeline = self._load_pipeline(id)
        exp_id = pipeline.experiment_id if pipeline else id
        self._lab.fail(exp_id, reason)

    def get_experiment(self, id: str) -> Optional[Experiment]:
        """Get experiment."""
        pipeline = self._load_pipeline(id)
        exp_id = pipeline.experiment_id if pipeline else id
        return self._lab.get(exp_id)

    # =========================================================================
    # PIPELINE METHODS
    # =========================================================================

    def research_to_experiment(self, id: str) -> str:
        """
        Convert completed research into an experiment.

        Args:
            id: Pipeline ID or research project ID

        Returns:
            experiment_id
        """
        pipeline = self._load_pipeline(id)
        if pipeline:
            project_id = pipeline.research_id
        else:
            project_id = id
            # Create a pipeline for standalone research
            pipeline = Pipeline(
                id=self._generate_pipeline_id(),
                research_id=project_id,
                stage=PipelineStage.SYNTHESIS,
            )

        # Get research
        project = self._library.get(project_id)
        if not project:
            raise ValueError(f"Research project not found: {project_id}")

        if project.status not in (ResearchStatus.SYNTHESIS, ResearchStatus.COMPLETE):
            raise ValueError(
                f"Research must be synthesized first (current: {project.status.value})"
            )

        # Create experiment from research
        exp_id = self._lab.sketch(
            name=f"impl-{project.id}",
            hypothesis=f"Implement findings from research: {project.question[:50]}",
            approach=project.synthesis[:500] if project.synthesis else "Based on research notes",
        )

        pipeline.experiment_id = exp_id
        pipeline.stage = PipelineStage.SKETCH
        self._save_pipeline(pipeline)

        return exp_id

    def get_pipeline(self, pipeline_id: str) -> Optional[Pipeline]:
        """Get a pipeline."""
        return self._load_pipeline(pipeline_id)

    def list_pipelines(self, stage: Optional[str] = None) -> list[Pipeline]:
        """List all pipelines, optionally filtered by stage."""
        pipelines = []
        for path in self.pipelines_dir.glob("*.json"):
            try:
                pipeline = Pipeline.from_dict(json.loads(path.read_text()))
                if stage is None or pipeline.stage.value == stage:
                    pipelines.append(pipeline)
            except (json.JSONDecodeError, KeyError):
                continue

        pipelines.sort(key=lambda p: p.created_at, reverse=True)
        return pipelines

    # =========================================================================
    # DISCOVERY METHODS (delegating to Lab)
    # =========================================================================

    def discover(self, project: Optional[str] = None) -> list[Improvement]:
        """Discover improvement opportunities."""
        return self._lab.discover(project)

    def discoveries(self, project: Optional[str] = None) -> list[Improvement]:
        """Get previously discovered improvements."""
        return self._lab.discoveries(project)

    def discovery_summary(self) -> dict:
        """Get summary of discoveries."""
        return self._lab.summary()

    # =========================================================================
    # STATUS
    # =========================================================================

    def status(self) -> dict:
        """Get R&D status."""
        pipelines = self.list_pipelines()
        active_research = self._library.active()
        active_experiments = self._lab.active()

        by_stage = {}
        for p in pipelines:
            stage = p.stage.value
            by_stage[stage] = by_stage.get(stage, 0) + 1

        return {
            "pipelines": {
                "total": len(pipelines),
                "by_stage": by_stage,
            },
            "research": {
                "active": len(active_research),
            },
            "experiments": {
                "active": len(active_experiments),
                "artifacts": len(self._lab.artifacts()),
                "failed": len(self._lab.failed()),
            },
            "discoveries": self._lab.summary(),
        }


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="R&D - Research and Development Building",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Research workflow
  %(prog)s question "best practices for auth"
  %(prog)s research --id RND-12345678
  %(prog)s note --id RND-12345678 --source "docs.python.org" --content "use keyring"
  %(prog)s synthesize --id RND-12345678

  # Experiment workflow
  %(prog)s sketch --name "auth-test" --hypothesis "OAuth simpler" --approach "Try OAuth"
  %(prog)s experiment --id EXP-12345678
  %(prog)s iterate --id EXP-12345678 --notes "first attempt worked"
  %(prog)s artifact --id EXP-12345678 --output "OAuth pattern"

  # Pipeline
  %(prog)s convert --id RND-12345678  # Research -> Experiment
  %(prog)s pipelines                   # List pipelines

  # Discovery
  %(prog)s discover                   # Scan for improvements
  %(prog)s status                     # Show R&D status
        """,
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # question
    q_parser = subparsers.add_parser("question", help="Create research question")
    q_parser.add_argument("query", help="Research question")
    q_parser.add_argument("--no-pipeline", action="store_true", help="Don't create pipeline")

    # research
    r_parser = subparsers.add_parser("research", help="Execute research")
    r_parser.add_argument("--id", "-i", required=True, help="Pipeline or project ID")

    # note
    n_parser = subparsers.add_parser("note", help="Add research note")
    n_parser.add_argument("--id", "-i", required=True, help="Pipeline or project ID")
    n_parser.add_argument("--source", "-s", required=True, help="Source")
    n_parser.add_argument("--content", "-c", required=True, help="Content")

    # synthesize
    syn_parser = subparsers.add_parser("synthesize", help="Synthesize research")
    syn_parser.add_argument("--id", "-i", required=True, help="Pipeline or project ID")

    # sketch
    sk_parser = subparsers.add_parser("sketch", help="Create experiment sketch")
    sk_parser.add_argument("--name", "-n", required=True, help="Name")
    sk_parser.add_argument("--hypothesis", "-H", required=True, help="Hypothesis")
    sk_parser.add_argument("--approach", "-a", required=True, help="Approach")
    sk_parser.add_argument("--pipeline", "-p", help="Pipeline to link")

    # experiment
    exp_parser = subparsers.add_parser("experiment", help="Run experiment")
    exp_parser.add_argument("--id", "-i", required=True, help="Pipeline or experiment ID")

    # iterate
    it_parser = subparsers.add_parser("iterate", help="Add iteration")
    it_parser.add_argument("--id", "-i", required=True, help="Pipeline or experiment ID")
    it_parser.add_argument("--notes", "-n", required=True, help="Notes")

    # artifact
    art_parser = subparsers.add_parser("artifact", help="Package artifact")
    art_parser.add_argument("--id", "-i", required=True, help="Pipeline or experiment ID")
    art_parser.add_argument("--output", "-o", required=True, help="Output")

    # convert (research -> experiment)
    conv_parser = subparsers.add_parser("convert", help="Convert research to experiment")
    conv_parser.add_argument("--id", "-i", required=True, help="Pipeline or research ID")

    # pipelines
    subparsers.add_parser("pipelines", help="List pipelines")

    # discover
    disc_parser = subparsers.add_parser("discover", help="Discover improvements")
    disc_parser.add_argument("--project", "-p", help="Specific project")
    disc_parser.add_argument("--json", "-j", action="store_true", help="JSON output")

    # status
    stat_parser = subparsers.add_parser("status", help="Show R&D status")
    stat_parser.add_argument("--json", "-j", action="store_true", help="JSON output")

    args = parser.parse_args()
    rd = RnD()

    try:
        if args.command == "question":
            id = rd.question(args.query, pipeline=not args.no_pipeline)
            print(f"Created: {id}")
            print(f"  Question: {args.query}")

        elif args.command == "research":
            notes = rd.research(args.id)
            print(f"Research started for {args.id}")
            print(f"  Notes: {len(notes)}")

        elif args.command == "note":
            rd.add_note(args.id, args.source, args.content)
            print(f"Note added to {args.id}")

        elif args.command == "synthesize":
            synthesis = rd.synthesize(args.id)
            print(f"Synthesis for {args.id}:")
            print("-" * 40)
            print(synthesis[:500] + ("..." if len(synthesis) > 500 else ""))

        elif args.command == "sketch":
            exp_id = rd.sketch(args.name, args.hypothesis, args.approach, args.pipeline)
            print(f"Created experiment: {exp_id}")

        elif args.command == "experiment":
            result = rd.experiment(args.id)
            print(f"Running: {result['id']}")
            print(f"  Status: {result['status']}")

        elif args.command == "iterate":
            result = rd.iterate(args.id, args.notes)
            print(f"Iteration #{result['iteration']} added")

        elif args.command == "artifact":
            art_id = rd.artifact(args.id, args.output)
            print(f"Artifact created: {art_id}")

        elif args.command == "convert":
            exp_id = rd.research_to_experiment(args.id)
            print(f"Created experiment from research: {exp_id}")

        elif args.command == "pipelines":
            pipelines = rd.list_pipelines()
            if not pipelines:
                print("No pipelines")
            else:
                print(f"Pipelines ({len(pipelines)}):")
                for p in pipelines[:10]:
                    print(f"  {p.id} [{p.stage.value}]")
                    if p.research_id:
                        print(f"    Research: {p.research_id}")
                    if p.experiment_id:
                        print(f"    Experiment: {p.experiment_id}")

        elif args.command == "discover":
            improvements = rd.discover(args.project)
            if args.json:
                print(json.dumps([i.to_dict() for i in improvements], indent=2))
            else:
                print(f"Found {len(improvements)} improvements")
                for imp in improvements[:10]:
                    print(f"  [{imp.severity}] {imp.project}: {imp.title}")

        elif args.command == "status":
            status = rd.status()
            if args.json:
                print(json.dumps(status, indent=2))
            else:
                print("\n=== R&D Status ===")
                print(f"\nPipelines: {status['pipelines']['total']}")
                for stage, count in status["pipelines"]["by_stage"].items():
                    print(f"  {stage}: {count}")
                print(f"\nResearch: {status['research']['active']} active")
                print(
                    f"Experiments: {status['experiments']['active']} active, "
                    f"{status['experiments']['artifacts']} artifacts, "
                    f"{status['experiments']['failed']} failed"
                )
                print(f"Discoveries: {status['discoveries']['total']} total")

    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
