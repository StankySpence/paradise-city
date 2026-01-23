"""
Paradise Lab - Experiments, Prototypes & Improvement Discovery

The Lab handles experiments (sketch -> experiment -> iterate -> artifact) and
automatically discovers improvement opportunities across projects.
Can be used standalone or as part of Paradise City.

Usage:
    from paradise_lab import Lab, Experiment, Improvement

    lab = Lab()

    # Experiments
    exp_id = lab.sketch("auth-approach", "OAuth is simpler", "Try OAuth flow")
    lab.experiment(exp_id)
    lab.iterate(exp_id, "First attempt worked but slow")
    artifact = lab.artifact(exp_id, "OAuth implementation pattern")

    # Improvement discovery
    improvements = lab.discover()  # All projects
    improvements = lab.discover(project="poolz")  # Specific project
    summary = lab.summary()
"""

from .lab import Lab, Experiment, ExperimentStatus, Improvement, ImprovementType

__version__ = "0.1.0"
__all__ = [
    "Lab",
    "Experiment",
    "ExperimentStatus",
    "Improvement",
    "ImprovementType",
]
