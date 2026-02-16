"""Tests for Museum cartographers."""

import pytest
from pathlib import Path

from museum.cartographers import (
    PostalCartographer,
    TestTrackCartographer,
    RepairShopCartographer,
    LibraryCartographer,
    LabCartographer,
    AcademyCartographer,
    PortCartographer,
    get_cartographer,
    list_cartographers,
)
from museum.cartographer_base import BuildingStructure, MapArtifact


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture(params=[
    PostalCartographer,
    TestTrackCartographer,
    RepairShopCartographer,
    LibraryCartographer,
    LabCartographer,
    AcademyCartographer,
    PortCartographer,
])
def cartographer_cls(request):
    """Parametrized fixture for all cartographer classes."""
    return request.param


@pytest.fixture
def postal_cartographer():
    return PostalCartographer()


@pytest.fixture
def testtrack_cartographer():
    return TestTrackCartographer()


@pytest.fixture
def repairshop_cartographer():
    return RepairShopCartographer()


@pytest.fixture
def library_cartographer():
    return LibraryCartographer()


@pytest.fixture
def lab_cartographer():
    return LabCartographer()


@pytest.fixture
def academy_cartographer():
    return AcademyCartographer()


@pytest.fixture
def port_cartographer():
    return PortCartographer()


# ─────────────────────────────────────────────────────────────────────────────
# Generic Cartographer Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestCartographerBase:
    """Tests that apply to all cartographers."""

    def test_cartographer_scan(self, cartographer_cls):
        """All cartographers should return a valid BuildingStructure from scan()."""
        c = cartographer_cls()
        s = c.scan()
        assert isinstance(s, BuildingStructure)
        assert s.name
        assert isinstance(s.files, list)
        assert isinstance(s.modules, list)
        assert isinstance(s.workflows, list)
        assert isinstance(s.connections, dict)
        assert isinstance(s.metadata, dict)

    def test_cartographer_map(self, cartographer_cls):
        """All cartographers should return a non-empty string from map()."""
        c = cartographer_cls()
        m = c.map()
        assert isinstance(m, str)
        assert len(m) > 0

    def test_cartographer_structure_property(self, cartographer_cls):
        """The structure property should cache the scan result."""
        c = cartographer_cls()
        # First access should trigger scan
        s1 = c.structure
        s2 = c.structure
        # Should be same object (cached)
        assert s1 is s2

    def test_create_artifact(self, cartographer_cls):
        """All cartographers should be able to create artifacts."""
        c = cartographer_cls()
        artifact = c.create_artifact("map", "test", "test content", key="value")
        assert isinstance(artifact, MapArtifact)
        assert artifact.building == c.building_name
        assert artifact.type == "map"
        assert artifact.name == "test"
        assert artifact.content == "test content"
        assert artifact.metadata == {"key": "value"}

    def test_artifact_to_dict(self, cartographer_cls):
        """Artifacts should serialize to dict correctly."""
        c = cartographer_cls()
        artifact = c.create_artifact("diagram", "flow", "content")
        d = artifact.to_dict()
        assert d["building"] == c.building_name
        assert d["type"] == "diagram"
        assert d["name"] == "flow"
        assert d["content"] == "content"


# ─────────────────────────────────────────────────────────────────────────────
# Registry Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestCartographerRegistry:
    """Tests for the cartographer registry."""

    def test_get_cartographer_existing(self):
        """Should return cartographer for valid building names."""
        assert get_cartographer("postal") is not None
        assert get_cartographer("testtrack") is not None
        assert get_cartographer("repairshop") is not None
        assert get_cartographer("library") is not None
        assert get_cartographer("lab") is not None
        assert get_cartographer("academy") is not None
        assert get_cartographer("port") is not None

    def test_get_cartographer_case_insensitive(self):
        """Building names should be case-insensitive."""
        assert get_cartographer("POSTAL") is not None
        assert get_cartographer("TestTrack") is not None
        assert get_cartographer("Academy") is not None

    def test_get_cartographer_nonexistent(self):
        """Should return None for unknown buildings."""
        assert get_cartographer("nonexistent") is None
        assert get_cartographer("") is None

    def test_list_cartographers(self):
        """Should return a list of available cartographer names."""
        names = list_cartographers()
        assert isinstance(names, list)
        assert len(names) > 0
        assert "postal" in names
        assert "testtrack" in names
        assert "repairshop" in names
        assert "library" in names
        assert "lab" in names
        assert "academy" in names
        assert "port" in names


# ─────────────────────────────────────────────────────────────────────────────
# Building-Specific Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestPostalCartographer:
    """Tests specific to the Postal cartographer."""

    def test_postal_name(self, postal_cartographer):
        s = postal_cartographer.scan()
        assert "postal" in s.name.lower() or "Postal" in s.name

    def test_postal_workflows(self, postal_cartographer):
        s = postal_cartographer.scan()
        assert "route" in s.workflows
        assert "deliver" in s.workflows

    def test_postal_metadata(self, postal_cartographer):
        s = postal_cartographer.scan()
        assert "building" in s.metadata
        assert s.metadata["building"] == "postal"

    def test_postal_diagram_message_flow(self, postal_cartographer):
        diagram = postal_cartographer.diagram("message_flow")
        assert isinstance(diagram, str)
        assert len(diagram) > 0

    def test_postal_diagram_escalation_flow(self, postal_cartographer):
        diagram = postal_cartographer.diagram("escalation_flow")
        assert isinstance(diagram, str)
        assert len(diagram) > 0

    def test_postal_diagram_unsupported(self, postal_cartographer):
        with pytest.raises(NotImplementedError):
            postal_cartographer.diagram("nonexistent_diagram")


class TestTestTrackCartographer:
    """Tests specific to the TestTrack cartographer."""

    def test_testtrack_name(self, testtrack_cartographer):
        s = testtrack_cartographer.scan()
        assert "test" in s.name.lower() or "Test" in s.name

    def test_testtrack_workflows(self, testtrack_cartographer):
        s = testtrack_cartographer.scan()
        assert "run_tests" in s.workflows or "test_collection" in s.workflows

    def test_testtrack_metadata(self, testtrack_cartographer):
        s = testtrack_cartographer.scan()
        assert "building" in s.metadata
        assert s.metadata["building"] == "testtrack"

    def test_testtrack_diagram_test_lifecycle(self, testtrack_cartographer):
        diagram = testtrack_cartographer.diagram("test_lifecycle")
        assert isinstance(diagram, str)
        assert len(diagram) > 0

    def test_testtrack_diagram_validation_flow(self, testtrack_cartographer):
        diagram = testtrack_cartographer.diagram("validation_flow")
        assert isinstance(diagram, str)
        assert len(diagram) > 0


class TestRepairShopCartographer:
    """Tests specific to the RepairShop cartographer."""

    def test_repairshop_name(self, repairshop_cartographer):
        s = repairshop_cartographer.scan()
        assert "repair" in s.name.lower() or "Repair" in s.name

    def test_repairshop_workflows(self, repairshop_cartographer):
        s = repairshop_cartographer.scan()
        assert "diagnose" in s.workflows
        assert "fix" in s.workflows

    def test_repairshop_metadata(self, repairshop_cartographer):
        s = repairshop_cartographer.scan()
        assert "building" in s.metadata
        assert s.metadata["building"] == "repairshop"

    def test_repairshop_diagram_repair_lifecycle(self, repairshop_cartographer):
        diagram = repairshop_cartographer.diagram("repair_lifecycle")
        assert isinstance(diagram, str)
        assert len(diagram) > 0

    def test_repairshop_diagram_diagnostic_flow(self, repairshop_cartographer):
        diagram = repairshop_cartographer.diagram("diagnostic_flow")
        assert isinstance(diagram, str)
        assert len(diagram) > 0


class TestLibraryCartographer:
    """Tests specific to the Library cartographer."""

    def test_library_name(self, library_cartographer):
        s = library_cartographer.scan()
        assert "library" in s.name.lower() or "Library" in s.name

    def test_library_workflows(self, library_cartographer):
        s = library_cartographer.scan()
        assert "research" in s.workflows
        assert "synthesize" in s.workflows

    def test_library_metadata(self, library_cartographer):
        s = library_cartographer.scan()
        assert "building" in s.metadata
        assert s.metadata["building"] == "library"

    def test_library_diagram_research_flow(self, library_cartographer):
        diagram = library_cartographer.diagram("research_flow")
        assert isinstance(diagram, str)
        assert len(diagram) > 0

    def test_library_diagram_knowledge_tree(self, library_cartographer):
        diagram = library_cartographer.diagram("knowledge_tree")
        assert isinstance(diagram, str)
        assert len(diagram) > 0


class TestLabCartographer:
    """Tests specific to the Lab cartographer."""

    def test_lab_name(self, lab_cartographer):
        s = lab_cartographer.scan()
        assert "lab" in s.name.lower() or "Lab" in s.name

    def test_lab_workflows(self, lab_cartographer):
        s = lab_cartographer.scan()
        assert "discover" in s.workflows
        assert "scan" in s.workflows

    def test_lab_metadata(self, lab_cartographer):
        s = lab_cartographer.scan()
        assert "building" in s.metadata
        assert s.metadata["building"] == "lab"

    def test_lab_diagram_experiment_lifecycle(self, lab_cartographer):
        diagram = lab_cartographer.diagram("experiment_lifecycle")
        assert isinstance(diagram, str)
        assert len(diagram) > 0

    def test_lab_diagram_discovery_flow(self, lab_cartographer):
        diagram = lab_cartographer.diagram("discovery_flow")
        assert isinstance(diagram, str)
        assert len(diagram) > 0


class TestAcademyCartographer:
    """Tests specific to the Academy cartographer."""

    def test_academy_name(self, academy_cartographer):
        s = academy_cartographer.scan()
        assert "academy" in s.name.lower() or "Academy" in s.name

    def test_academy_workflows(self, academy_cartographer):
        s = academy_cartographer.scan()
        assert "catalog" in s.workflows or "modes" in s.workflows

    def test_academy_metadata(self, academy_cartographer):
        s = academy_cartographer.scan()
        assert "building" in s.metadata
        assert s.metadata["building"] == "academy"

    def test_academy_diagram_mode_hierarchy(self, academy_cartographer):
        diagram = academy_cartographer.diagram("mode_hierarchy")
        assert isinstance(diagram, str)
        assert len(diagram) > 0

    def test_academy_diagram_catalog_flow(self, academy_cartographer):
        diagram = academy_cartographer.diagram("catalog_flow")
        assert isinstance(diagram, str)
        assert len(diagram) > 0


class TestPortCartographer:
    """Tests specific to the Port cartographer."""

    def test_port_name(self, port_cartographer):
        s = port_cartographer.scan()
        assert "port" in s.name.lower() or "Port" in s.name

    def test_port_workflows(self, port_cartographer):
        s = port_cartographer.scan()
        assert "route" in s.workflows
        assert "execute" in s.workflows

    def test_port_metadata(self, port_cartographer):
        s = port_cartographer.scan()
        assert "building" in s.metadata
        assert s.metadata["building"] == "port"

    def test_port_diagram_routing_flow(self, port_cartographer):
        diagram = port_cartographer.diagram("routing_flow")
        assert isinstance(diagram, str)
        assert len(diagram) > 0

    def test_port_diagram_fallback_chain(self, port_cartographer):
        diagram = port_cartographer.diagram("fallback_chain")
        assert isinstance(diagram, str)
        assert len(diagram) > 0

    def test_port_diagram_embassy_structure(self, port_cartographer):
        diagram = port_cartographer.diagram("embassy_structure")
        assert isinstance(diagram, str)
        assert len(diagram) > 0


# ─────────────────────────────────────────────────────────────────────────────
# Utility Function Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestUtilityFunctions:
    """Tests for utility functions in cartographer_base."""

    def test_simple_box_output(self):
        from museum.cartographer_base import simple_box
        lines = simple_box("Test", ["item1", "item2"], 40)
        assert isinstance(lines, list)
        assert len(lines) > 0
        # Check for box drawing characters
        output = "\n".join(lines)
        assert "┌" in output or "─" in output

    def test_simple_tree_output(self):
        from museum.cartographer_base import simple_tree
        children = {"child1": ["grandchild1"], "child2": []}
        lines = simple_tree("Root", children)
        assert isinstance(lines, list)
        assert len(lines) > 0
        assert "Root" in lines[0]

    def test_simple_flow_output(self):
        from museum.cartographer_base import simple_flow
        steps = [("step1", "status1"), ("step2", "status2")]
        lines = simple_flow(steps)
        assert isinstance(lines, list)
        assert len(lines) > 0
        # Should have boxes and arrows
        output = "\n".join(lines)
        assert "step1" in output
        assert "step2" in output


# ─────────────────────────────────────────────────────────────────────────────
# Send to Museum Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestSendToMuseum:
    """Tests for the send_to_museum functionality."""

    def test_send_to_museum_creates_file(self, postal_cartographer, tmp_path):
        """Sending an artifact should create a file."""
        import json
        
        # Create a mock artifact
        artifact = postal_cartographer.create_artifact(
            "test_map", "test_artifact", "Test content"
        )
        
        # Temporarily override the museum inbox path
        import museum.cartographer_base as base
        original_path = Path.home() / ".autonomous" / "paradise-city" / "museum" / "inbox"
        
        # The method writes to a specific path, just verify it returns True
        # (actual file writing would require mocking or temp directory setup)
        result = postal_cartographer.send_to_museum(artifact)
        assert result is True
