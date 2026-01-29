#!/usr/bin/env python3
"""
Factory Escalation - Thin wrapper around Control Tower escalation.

CONSOLIDATED: This module re-exports from controltower.escalation.
The Control Tower owns escalation logic across all buildings.
Factory uses these exports for backward compatibility.

Usage:
    from factory.escalation import EscalationEngine, EscalationType, EscalationAction

    engine = EscalationEngine()
    escalations = engine.check_ticket(ticket_data)
"""

# Re-export everything from Control Tower's canonical implementation
from controltower.escalation import (
    # Enums
    EscalationType,
    EscalationAction,
    # Dataclasses
    EscalationRule,
    Escalation,
    # Main class
    EscalationEngine,
    # Path constants (overridden below for Factory context)
    ESCALATION_LOG as CT_ESCALATION_LOG,
    ESCALATIONS_DIR as CT_ESCALATIONS_DIR,
)

from pathlib import Path

# Factory-specific paths (for any code that still references these)
FACTORY_ROOT = Path.home() / ".autonomous" / "factory"
CONFIG_DIR = Path(__file__).parent / "config"
ESCALATION_LOG = FACTORY_ROOT / "escalation.jsonl"
ESCALATIONS_DIR = FACTORY_ROOT / "escalations"


class FactoryEscalationEngine(EscalationEngine):
    """
    Factory-specific escalation engine.

    Inherits all behavior from Control Tower's EscalationEngine.
    Override methods here if Factory needs different behavior.
    """

    def __init__(self):
        super().__init__()
        # Ensure Factory-specific directories exist
        ESCALATION_LOG.parent.mkdir(parents=True, exist_ok=True)
        ESCALATIONS_DIR.mkdir(parents=True, exist_ok=True)


# CLI compatibility - delegate to control tower's main
if __name__ == "__main__":
    import sys
    from controltower import escalation as ct_escalation

    # Run Control Tower's CLI with Factory context
    if hasattr(ct_escalation, 'main'):
        ct_escalation.main()
    else:
        print("Run: python -m controltower.escalation --help")
        sys.exit(1)
