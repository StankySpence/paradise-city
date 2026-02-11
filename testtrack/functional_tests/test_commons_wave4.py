"""
Commons Annex - Wave 4 Functional Tests

Tests for:
- Memory v2 (core + FSRS + hybrid + prospective)
- Museum (guide + curator)
- Locksmith (rotation + audit) - SKIPPED: not implemented yet

Author: Paradise City Test Track
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest


# ============================================================================
# Memory v2 - Core
# ============================================================================


def test_memory_instantiation():
    """Memory can be instantiated with optional db_path."""
    from memory.v2 import Memory

    mem = Memory()
    assert mem is not None


def test_memory_add_method_exists():
    """Memory has an add() method."""
    from memory.v2 import Memory

    mem = Memory()
    assert hasattr(mem, "add")
    assert callable(mem.add)


def test_memory_search_method_exists():
    """Memory has a search() method."""
    from memory.v2 import Memory

    mem = Memory()
    assert hasattr(mem, "search")
    assert callable(mem.search)


def test_memory_intend_method_exists():
    """Memory has an intend() method for prospective memory."""
    from memory.v2 import Memory

    mem = Memory()
    assert hasattr(mem, "intend")
    assert callable(mem.intend)


def test_memory_get_due_method_exists():
    """Memory has a get_due() method for FSRS review scheduling."""
    from memory.v2 import Memory

    mem = Memory()
    assert hasattr(mem, "get_due")
    assert callable(mem.get_due)


# ============================================================================
# Memory v2 - FSRS Scheduler
# ============================================================================


def test_fsrs_instantiation():
    """FSRS scheduler can be instantiated."""
    from memory.decay.fsrs import FSRS

    scheduler = FSRS()
    assert scheduler is not None


def test_fsrs_get_retention_stats_exists():
    """FSRS has get_retention_stats() method."""
    from memory.decay.fsrs import FSRS

    scheduler = FSRS()
    assert hasattr(scheduler, "get_retention_stats")
    assert callable(scheduler.get_retention_stats)


def test_fsrs_initial_state_exists():
    """FSRS can create initial state for new memories."""
    from memory.decay.fsrs import FSRS

    scheduler = FSRS()
    assert hasattr(scheduler, "initial_state")
    assert callable(scheduler.initial_state)


def test_fsrs_update_method_exists():
    """FSRS has update() method for review responses."""
    from memory.decay.fsrs import FSRS

    scheduler = FSRS()
    assert hasattr(scheduler, "update")
    assert callable(scheduler.update)


# ============================================================================
# Memory v2 - Hybrid Retrieval
# ============================================================================


def test_hybrid_search_instantiation():
    """HybridSearch can be instantiated."""
    from memory.retrieval.hybrid import HybridSearch

    retriever = HybridSearch()
    assert retriever is not None


def test_hybrid_search_search_method_exists():
    """HybridSearch has search() method."""
    from memory.retrieval.hybrid import HybridSearch

    retriever = HybridSearch()
    assert hasattr(retriever, "search")
    assert callable(retriever.search)


def test_hybrid_search_bm25_method_exists():
    """HybridSearch has bm25() method for keyword search."""
    from memory.retrieval.hybrid import HybridSearch

    retriever = HybridSearch()
    assert hasattr(retriever, "bm25")
    assert callable(retriever.bm25)


def test_hybrid_search_semantic_method_exists():
    """HybridSearch has semantic() method for vector search."""
    from memory.retrieval.hybrid import HybridSearch

    retriever = HybridSearch()
    assert hasattr(retriever, "semantic")
    assert callable(retriever.semantic)


# ============================================================================
# Memory v2 - Prospective Memory
# ============================================================================


def test_intentions_instantiation():
    """Intentions can be instantiated."""
    from memory.prospective.intentions import Intentions

    intentions = Intentions()
    assert intentions is not None


def test_intentions_set_method_exists():
    """Intentions has set() method to add new intentions."""
    from memory.prospective.intentions import Intentions

    intentions = Intentions()
    assert hasattr(intentions, "set")
    assert callable(intentions.set)


def test_intentions_list_method_exists():
    """Intentions has list() method to retrieve active intentions."""
    from memory.prospective.intentions import Intentions

    intentions = Intentions()
    assert hasattr(intentions, "list")
    assert callable(intentions.list)


# ============================================================================
# Museum - Guide
# ============================================================================


def test_guide_instantiation():
    """Museum Guide can be instantiated."""
    from museum.guide import Guide

    guide = Guide()
    assert guide is not None


def test_guide_city_map_returns_string():
    """Guide.city_map() returns a formatted map string."""
    from museum.guide import Guide

    guide = Guide()
    result = guide.city_map()
    assert isinstance(result, str)
    # The map uses spaced-out letters for title
    assert "P A R A D I S E" in result or "FACTORY" in result


def test_guide_building_status_exists():
    """Guide has building_status() method."""
    from museum.guide import Guide

    guide = Guide()
    assert hasattr(guide, "building_status")
    assert callable(guide.building_status)


def test_guide_locate_exists():
    """Guide has locate() method to find files."""
    from museum.guide import Guide

    guide = Guide()
    assert hasattr(guide, "locate")
    assert callable(guide.locate)


# ============================================================================
# Museum - Curator
# ============================================================================


def test_curator_instantiation():
    """Museum Curator can be instantiated."""
    from museum.curator import Curator

    curator = Curator()
    assert curator is not None


def test_curator_receive_exists():
    """Curator has receive() method to accept new artifacts."""
    from museum.curator import Curator

    curator = Curator()
    assert hasattr(curator, "receive")
    assert callable(curator.receive)


def test_curator_catalog_exists():
    """Curator has catalog() method to list artifacts."""
    from museum.curator import Curator

    curator = Curator()
    assert hasattr(curator, "catalog")
    assert callable(curator.catalog)


def test_curator_search_exists():
    """Curator has search() method to find artifacts."""
    from museum.curator import Curator

    curator = Curator()
    assert hasattr(curator, "search")
    assert callable(curator.search)


# ============================================================================
# Locksmith - SKIPPED (not implemented)
# ============================================================================


@pytest.mark.skip(reason="Locksmith not implemented yet")
def test_locksmith_rotation_placeholder():
    """Locksmith rotation features are planned but not yet implemented."""
    pass


@pytest.mark.skip(reason="Locksmith not implemented yet")
def test_locksmith_audit_placeholder():
    """Locksmith audit features are planned but not yet implemented."""
    pass
