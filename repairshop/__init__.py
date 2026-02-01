"""
Paradise Repair Shop - Debugging Workflow Building

The Repair Shop handles diagnostic intake, root cause analysis, and fix generation.
Can be used standalone or as part of Paradise City.

Usage:
    from paradise_repairshop import DiagnosticEngine, DiagnosticCase

    engine = DiagnosticEngine()
    case = engine.intake(error="AssertionError: expected 5, got 4")
    diagnosis = engine.diagnose(case.id)
"""

from .core import DiagnosticEngine, DiagnosticCase, CaseStatus

# Alias for convenience
RepairShop = DiagnosticEngine

__version__ = "0.1.0"
__all__ = [
    "DiagnosticEngine",
    "DiagnosticCase",
    "CaseStatus",
    "RepairShop",
]
