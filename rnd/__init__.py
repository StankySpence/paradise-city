"""
R&D - Research and Development Building for Paradise City.

Unified building combining:
- Research (Library): Question -> Research -> Notes -> Synthesis
- Experiments (Lab): Sketch -> Experiment -> Iterate -> Artifact
- Discovery: Automatic improvement scanning

This is the combined R&D function, replacing separate Library and Lab buildings.

Usage:
    from rnd import RnD

    rd = RnD()

    # Research workflow
    project_id = rd.question("best practices for X")
    rd.research(project_id)
    rd.add_note(project_id, "source", "content")
    synthesis = rd.synthesize(project_id)

    # Experiment workflow
    exp_id = rd.sketch("auth-test", "OAuth simpler", "Try OAuth")
    rd.experiment(exp_id)
    rd.iterate(exp_id, "first attempt worked")
    rd.artifact(exp_id, "OAuth pattern")

    # Combined pipeline
    rd.research_to_experiment(project_id)  # Create experiment from research

    # Discovery
    improvements = rd.discover()
"""

from .rnd import (
    RnD,
    Pipeline,
    PipelineStage,
)

# Re-export from Library
from library import (
    Library,
    ResearchProject,
    ResearchStatus,
)

# Re-export from Lab
from lab import (
    Lab,
    Experiment,
    ExperimentStatus,
    Improvement,
    ImprovementType,
)

__all__ = [
    # Primary interface
    "RnD",
    "Pipeline",
    "PipelineStage",
    # Research types
    "Library",
    "ResearchProject",
    "ResearchStatus",
    # Experiment types
    "Lab",
    "Experiment",
    "ExperimentStatus",
    "Improvement",
    "ImprovementType",
]

__version__ = "1.0.0"
