"""Paradise City canonical terminology - single source of truth.

All buildings import station names, building names, and deprecated term mappings
from here. Street Sweeper validates against these definitions.

Usage:
    from core.terminology import STATIONS, BUILDINGS, DEPRECATED

    # Check if a term is deprecated
    if term in DEPRECATED:
        new_term = DEPRECATED[term]

    # Get station description
    desc = STATIONS.get("builder", "Unknown station")
"""
from __future__ import annotations

from typing import Dict, List

# =============================================================================
# STATION NAMES (work types)
# =============================================================================
# These are the canonical names for work stations in the Factory building.
# Each station handles a specific type of work.

STATIONS: Dict[str, str] = {
    "builder": "Implementation and coding work",
    "researcher": "Research and analysis",
    "verifier": "Testing and verification",
    "integrator": "Integration and polish",
    "dispatcher": "Escalation and routing",
    "coordinator": "Cross-building coordination",
    "prep_worker": "Preparation and setup tasks",
}

# Station aliases for flexibility
STATION_ALIASES: Dict[str, str] = {
    "impl": "builder",
    "implementation": "builder",
    "research": "researcher",
    "test": "verifier",
    "testing": "verifier",
    "integration": "integrator",
    "escalation": "dispatcher",
    "coordination": "coordinator",
    "prep": "prep_worker",
}

# =============================================================================
# BUILDING NAMES
# =============================================================================
# All buildings in Paradise City (v3 Annexes Architecture)

BUILDINGS: List[str] = [
    # Command Annex
    "controltower",  # Command center: decisions, directives, planning, Governor, Grid, Radar

    # Port Annex
    "port",          # LLM transport layer (Ollama + cloud)
    "customs",       # Tier routing, policy, validation
    "immigration",   # Agent assembly, skill tree, swarm coordination, charters
    "embassy",       # Provider adapters (Claude, Gemini, etc)

    # Factory Annex
    "factory",       # Task execution: tickets, workers, stations, spawner
    "rnd",           # Research & Development: experiments, discovery

    # QA Annex
    "testtrack",     # Testing: execution, benchmarks, quality
    "repairshop",    # Debugging: diagnosis, fixes, verification

    # Commons Annex
    "memory",        # Knowledge: FSRS-6 decay, hybrid retrieval
    "museum",        # Documentation: maps, diagrams, archives
    "locksmith",     # Credential vault (Rust)
    "postal",        # Human-in-the-loop output, Slack bots
    "infrastructure", # Agent briefings, dispatch board
    "streetsweeper", # Health monitoring: checks, sweeps, alerts
    "jail",          # Container isolation for untrusted workloads
]

# Deprecated buildings (migrated or absorbed)
DEPRECATED_BUILDINGS: List[str] = [
    "academy",       # Deprecated: use customs, immigration, embassy instead
]

# Building descriptions for context (v3 Annexes Architecture)
BUILDING_DESCRIPTIONS: Dict[str, str] = {
    # Command Annex
    "controltower": "Command center: decisions, directives, planning, Governor, Grid, Radar, TimeKeeper",

    # Port Annex
    "port": "LLM transport layer for Ollama and cloud providers",
    "customs": "Tier routing, policy enforcement, model validation",
    "immigration": "Agent assembly, skill tree, swarm coordination, charter management",
    "embassy": "Provider adapters for Claude, Gemini, OpenAI, Ollama",

    # Factory Annex
    "factory": "Task execution engine: tickets, workers, stations, spawner",
    "rnd": "Research & Development lab for experiments and discovery",

    # QA Annex
    "testtrack": "Testing circuit for quality verification and benchmarks",
    "repairshop": "Debugging workshop for diagnosis and fixes",

    # Commons Annex
    "memory": "Knowledge persistence with FSRS-6 decay and hybrid retrieval",
    "museum": "Documentation archive with maps and diagrams",
    "locksmith": "Credential vault for secure secret management (Rust)",
    "postal": "Human-in-the-loop output, Slack bots per building",
    "infrastructure": "Agent briefings, dispatch board",
    "streetsweeper": "Health monitoring and system checks (Paradise City only)",
    "jail": "Container isolation for untrusted workloads",
}

# =============================================================================
# DEPRECATED TERMS (for migration)
# =============================================================================
# Maps old kitchen terminology to new factory terminology.
# Used by Street Sweeper to detect violations and by migration scripts.

DEPRECATED: Dict[str, str] = {
    # Class/function names
    "HeadChef": "FactorySupervisor",
    "head_chef": "supervisor",
    "HeadChefReview": "SupervisorReview",
    "get_head_chef": "get_supervisor",
    "SousChef": "Coordinator",
    "sous_chef": "coordinator",

    # Station names (old → new)
    "line_cook": "worker",
    "grill": "builder",
    "saucier": "researcher",
    "garde_manger": "verifier",
    "garde-manger": "verifier",
    "pastry": "integrator",
    "expeditor": "dispatcher",

    # Building names
    "kitchen": "factory",
    "Kitchen": "Factory",

    # Concepts
    "The Pass": "Review Gate",
    "the_pass": "review_gate",
}

# Terms that are OK in specific contexts (don't flag these)
ALLOWED_CONTEXTS: Dict[str, List[str]] = {
    # The terminology checker itself needs to reference deprecated terms
    "terminology.py": list(DEPRECATED.keys()),
    # Test results documenting what was fixed
    "testtrack/results": list(DEPRECATED.keys()),
}

# =============================================================================
# TRUST LEVELS
# =============================================================================
# Agent trust ladder for autonomous operation

TRUST_LEVELS: Dict[str, str] = {
    "L0": "New agent, requires review of everything",
    "L1": "Trusted for low-priority work, review P1+",
    "L2": "Trusted for most work, review P0 only",
    "L3": "Fully autonomous, exceptions only",
}

# =============================================================================
# PRIORITY LEVELS
# =============================================================================

PRIORITIES: Dict[str, str] = {
    "P0": "Critical - System down, immediate action required",
    "P1": "High - Significant impact, address within hours",
    "P2": "Medium - Standard work, address within days",
    "P3": "Low - Nice to have, address when convenient",
}


def is_deprecated(term: str) -> bool:
    """Check if a term is deprecated."""
    return term in DEPRECATED


def get_replacement(term: str) -> str | None:
    """Get the replacement for a deprecated term."""
    return DEPRECATED.get(term)


def is_valid_station(station: str) -> bool:
    """Check if a station name is valid."""
    if station in STATIONS:
        return True
    if station in STATION_ALIASES:
        return True
    return False


def normalize_station(station: str) -> str:
    """Normalize a station name to its canonical form."""
    if station in STATION_ALIASES:
        return STATION_ALIASES[station]
    return station


def is_valid_building(building: str) -> bool:
    """Check if a building name is valid."""
    return building in BUILDINGS
