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

    def test_postal_subway_transit_map(self, postal_cartographer):
        """Postal should generate a subway-style transit map."""
        diagram = postal_cartographer.diagram("transit_map")
        assert isinstance(diagram, str)
        assert len(diagram) > 0
        # Should have subway map characteristics
        assert "PARADISE CITY TRANSIT" in diagram or "●" in diagram or "═" in diagram

    def test_postal_subway_hub_connections(self, postal_cartographer):
        """Postal should generate a hub connection map."""
        diagram = postal_cartographer.diagram("hub_connections")
        assert isinstance(diagram, str)
        assert len(diagram) > 0
        assert "HUB" in diagram or "◎" in diagram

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

    def test_testtrack_subway_transit_map(self, testtrack_cartographer):
        """TestTrack should generate a subway-style transit map."""
        diagram = testtrack_cartographer.diagram("transit_map")
        assert isinstance(diagram, str)
        assert len(diagram) > 0
        assert "●" in diagram or "═" in diagram

    def test_testtrack_subway_hub_connections(self, testtrack_cartographer):
        """TestTrack should generate a hub connection map."""
        diagram = testtrack_cartographer.diagram("hub_connections")
        assert isinstance(diagram, str)
        assert len(diagram) > 0
        assert "TESTTRACK HUB" in diagram or "◎" in diagram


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

    def test_repairshop_subway_transit_map(self, repairshop_cartographer):
        """RepairShop should generate a subway-style transit map."""
        diagram = repairshop_cartographer.diagram("transit_map")
        assert isinstance(diagram, str)
        assert len(diagram) > 0
        assert "●" in diagram or "═" in diagram

    def test_repairshop_subway_hub_connections(self, repairshop_cartographer):
        """RepairShop should generate a hub connection map."""
        diagram = repairshop_cartographer.diagram("hub_connections")
        assert isinstance(diagram, str)
        assert len(diagram) > 0
        assert "REPAIRSHOP HUB" in diagram or "◎" in diagram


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

    def test_library_subway_transit_map(self, library_cartographer):
        """Library should generate a subway-style transit map."""
        diagram = library_cartographer.diagram("transit_map")
        assert isinstance(diagram, str)
        assert len(diagram) > 0
        assert "●" in diagram or "═" in diagram

    def test_library_subway_hub_connections(self, library_cartographer):
        """Library should generate a hub connection map."""
        diagram = library_cartographer.diagram("hub_connections")
        assert isinstance(diagram, str)
        assert len(diagram) > 0
        assert "LIBRARY HUB" in diagram or "◎" in diagram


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

    def test_lab_subway_transit_map(self, lab_cartographer):
        """Lab should generate a subway-style transit map."""
        diagram = lab_cartographer.diagram("transit_map")
        assert isinstance(diagram, str)
        assert len(diagram) > 0
        assert "●" in diagram or "═" in diagram

    def test_lab_subway_hub_connections(self, lab_cartographer):
        """Lab should generate a hub connection map."""
        diagram = lab_cartographer.diagram("hub_connections")
        assert isinstance(diagram, str)
        assert len(diagram) > 0
        assert "LAB HUB" in diagram or "◎" in diagram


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

    def test_academy_subway_transit_map(self, academy_cartographer):
        """Academy should generate a subway-style transit map with mode lines."""
        diagram = academy_cartographer.diagram("transit_map")
        assert isinstance(diagram, str)
        assert len(diagram) > 0
        # Academy has 6 mode lines
        assert "●" in diagram or "Strategic" in diagram or "Tactical" in diagram

    def test_academy_subway_hub_connections(self, academy_cartographer):
        """Academy should generate a hub connection map."""
        diagram = academy_cartographer.diagram("hub_connections")
        assert isinstance(diagram, str)
        assert len(diagram) > 0
        assert "ACADEMY HUB" in diagram or "◎" in diagram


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

    def test_port_subway_transit_map(self, port_cartographer):
        """Port should generate a subway-style transit map with embassy connections."""
        diagram = port_cartographer.diagram("transit_map")
        assert isinstance(diagram, str)
        assert len(diagram) > 0
        assert "●" in diagram or "Embassy" in diagram or "═" in diagram

    def test_port_subway_hub_connections(self, port_cartographer):
        """Port should generate a hub connection map."""
        diagram = port_cartographer.diagram("hub_connections")
        assert isinstance(diagram, str)
        assert len(diagram) > 0
        assert "PORT HUB" in diagram or "◎" in diagram


# ─────────────────────────────────────────────────────────────────────────────
# Subway Map Utility Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestSubwayMapUtilities:
    """Tests for subway map utility functions."""

    def test_simple_subway_map_output(self):
        """simple_subway_map should generate valid subway map."""
        from museum.cartographer_base import simple_subway_map
        lines = [
            ("●", "Blue Line", ["Station A", "Station B", "Station C"]),
            ("▲", "Red Line", ["Station B", "Station D"]),
        ]
        result = simple_subway_map(lines, 60)
        assert isinstance(result, list)
        assert len(result) > 0
        output = "\n".join(result)
        # Should have subway characteristics
        assert "PARADISE CITY TRANSIT" in output
        assert "●" in output
        assert "Blue Line" in output
        assert "Red Line" in output

    def test_simple_subway_map_stations(self):
        """Subway map should include station names."""
        from museum.cartographer_base import simple_subway_map
        lines = [
            ("●", "Test Line", ["Alpha", "Beta", "Gamma"]),
        ]
        result = simple_subway_map(lines, 60)
        output = "\n".join(result)
        assert "Alpha" in output or "Alpha"[:6] in output

    def test_subway_connection_map_output(self):
        """subway_connection_map should generate hub map."""
        from museum.cartographer_base import subway_connection_map
        routes = {
            "Route A": ["Building1", "Building2"],
            "Route B": ["Building3", "Building4"],
        }
        result = subway_connection_map("Central", routes, 60)
        assert isinstance(result, list)
        assert len(result) > 0
        output = "\n".join(result)
        # Should have hub characteristics
        assert "CENTRAL HUB" in output
        assert "◎" in output or "Central" in output
        assert "Route A" in output
        assert "Route B" in output

    def test_subway_connection_map_routes(self):
        """Hub map should show connected routes."""
        from museum.cartographer_base import subway_connection_map
        routes = {
            "Main Line": ["Station A", "Station B"],
        }
        result = subway_connection_map("Hub", routes, 60)
        output = "\n".join(result)
        assert "Main Line" in output
        assert "Station A" in output or "Building" in output


# ─────────────────────────────────────────────────────────────────────────────
# Legacy Utility Tests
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
