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

# Re-export from local modules (formerly Library and Lab buildings)
from .research import (
    Library,
    ResearchProject,
    ResearchStatus,
)

from .experiments import (
    Lab,
    Experiment,
    ExperimentStatus,
    Improvement,
    ImprovementType,
)

from .discovery import (
    DiscoveryEngine,
    discover,
)

from .patterns import (
    PatternRecognizer,
    DetectedPattern,
    PatternType,
    get_recognizer,
)

from .forge import (
    Forge,
    GeneratedSkill,
    SkillStatus,
    get_forge,
)

from .improve import (
    SelfImprover,
    ImprovementReport,
    CyclePhase,
    get_improver,
)

__all__ = [
    # Primary interface
    "RnD",
    "Pipeline",
    "PipelineStage",
    # Research types (from research.py, formerly library)
    "Library",
    "ResearchProject",
    "ResearchStatus",
    # Experiment types (from experiments.py, formerly lab)
    "Lab",
    "Experiment",
    "ExperimentStatus",
    "Improvement",
    "ImprovementType",
    # Discovery types (from discovery.py, formerly lab/discovery)
    "DiscoveryEngine",
    "discover",
    # Pattern Recognition (from patterns.py)
    "PatternRecognizer",
    "DetectedPattern",
    "PatternType",
    "get_recognizer",
    # Forge - Skill Generation (from forge.py)
    "Forge",
    "GeneratedSkill",
    "SkillStatus",
    "get_forge",
    # Self-Improvement Orchestrator (from improve.py)
    "SelfImprover",
    "ImprovementReport",
    "CyclePhase",
    "get_improver",
]

__version__ = "1.0.0"
