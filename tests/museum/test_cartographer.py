"""
Museum Cartographer Tests

Tests for the Museum's map generation and cartography capabilities.
Includes tests for building scanning, map generation, diagram creation,
and artifact management.
"""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Import the module under test
from museum.cartographer_base import (
    BuildingStructure,
    CartographerBase,
    MapArtifact,
    simple_box,
    simple_tree,
)


class TestBuildingStructure:
    """Tests for BuildingStructure dataclass."""

    def test_structure_creation(self):
        """Test creating a building structure."""
        structure = BuildingStructure(
            name="test_building",
            modules=["module_a", "module_b"],
            files=["main.py", "utils.py"],
            workflows=["build", "test"],
            connections={"module_a": ["module_b"]},
            metadata={"version": "1.0"},
        )
        
        assert structure.name == "test_building"
        assert len(structure.modules) == 2
        assert len(structure.files) == 2

    def test_structure_defaults(self):
        """Test building structure default values."""
        structure = BuildingStructure(name="minimal")
        
        assert structure.name == "minimal"
        assert structure.modules == []
        assert structure.files == []
        assert structure.workflows == []
        assert structure.connections == {}
        assert structure.metadata == {}


class TestMapArtifact:
    """Tests for MapArtifact dataclass."""

    def test_artifact_creation(self):
        """Test creating a map artifact."""
        artifact = MapArtifact(
            building="factory",
            type="map",
            name="architecture",
            content="ASCII art here",
            metadata={"scale": "1:100"},
        )
        
        assert artifact.building == "factory"
        assert artifact.type == "map"
        assert artifact.name == "architecture"

    def test_artifact_to_dict(self):
        """Test converting artifact to dictionary."""
        artifact = MapArtifact(
            building="factory",
            type="diagram",
            name="dataflow",
            content="diagram content",
            metadata={"author": "test"},
        )
        
        data = artifact.to_dict()
        
        assert data["building"] == "factory"
        assert data["type"] == "diagram"
        assert data["metadata"]["author"] == "test"


class TestCartographerBase:
    """Tests for CartographerBase class."""

    class TestCartographer(CartographerBase):
        """Test implementation of CartographerBase."""

        def scan(self):
            return BuildingStructure(
                name=self.building_name,
                modules=self.scan_modules(),
                files=self.scan_python_files(),
            )

        def map(self):
            return "Test Map"

    @pytest.fixture
    def cartographer(self, temp_dir: Path) -> TestCartographer:
        """Create a test cartographer."""
        building_path = temp_dir / "test_building"
        building_path.mkdir()
        
        # Create some test files
        (building_path / "main.py").write_text("# Main module")
        (building_path / "utils.py").write_text("# Utils module")
        
        # Create a module directory
        module_path = building_path / "module_a"
        module_path.mkdir()
        (module_path / "__init__.py").write_text("")
        (module_path / "core.py").write_text("# Core module")
        
        return self.TestCartographer("test_building", building_path)

    def test_cartographer_initialization(self, cartographer: TestCartographer):
        """Test cartographer initialization."""
        assert cartographer.building_name == "test_building"
        assert cartographer.building_path.exists()

    def test_scan_python_files(self, cartographer: TestCartographer):
        """Test scanning Python files."""
        files = cartographer.scan_python_files()
        
        assert len(files) >= 2
        assert any("main.py" in f for f in files)
        assert any("utils.py" in f for f in files)

    def test_scan_modules(self, cartographer: TestCartographer):
        """Test scanning modules (directories with __init__.py)."""
        modules = cartographer.scan_modules()
        
        assert "module_a" in modules

    def test_scan_property(self, cartographer: TestCartographer):
        """Test lazy loading of structure via property."""
        structure = cartographer.structure
        
        assert structure is not None
        assert structure.name == "test_building"

    def test_scan_caching(self, cartographer: TestCartographer):
        """Test that scan result is cached."""
        structure1 = cartographer.structure
        structure2 = cartographer.structure
        
        assert structure1 is structure2  # Same object (cached)

    def test_find_imports(self, cartographer: TestCartographer, temp_dir: Path):
        """Test extracting imports from a Python file."""
        test_file = temp_dir / "test_imports.py"
        test_file.write_text("""
import os
import sys
from pathlib import Path
from typing import List, Dict
import numpy as np
""")
        
        imports = cartographer.find_imports(test_file)
        
        assert "os" in imports
        assert "sys" in imports
        assert "pathlib" in imports
        assert "typing" in imports
        assert "numpy" in imports

    def test_create_artifact(self, cartographer: TestCartographer):
        """Test creating a map artifact."""
        artifact = cartographer.create_artifact(
            type="map",
            name="test",
            content="Test content",
            author="tester",
            version="1.0",
        )
        
        assert artifact.building == "test_building"
        assert artifact.type == "map"
        assert artifact.name == "test"
        assert artifact.metadata["author"] == "tester"

    def test_send_to_museum(self, cartographer: TestCartographer, temp_dir: Path):
        """Test sending artifact to museum."""
        artifact = cartographer.create_artifact(
            type="map",
            name="test_map",
            content="Test map content",
        )
        
        with patch.object(Path, "home", return_value=temp_dir):
            result = cartographer.send_to_museum(artifact)
            
            assert result is True
            
            # Check file was created
            expected_file = temp_dir / ".autonomous" / "paradise-city" / "museum" / "inbox" / "test_building-map-test_map.json"
            assert expected_file.exists()

    def test_diagram_not_implemented(self, cartographer: TestCartographer):
        """Test that unimplemented diagram type raises error."""
        with pytest.raises(NotImplementedError):
            cartographer.diagram("unsupported_type")


class TestSimpleBox:
    """Tests for simple_box utility function."""

    def test_simple_box_creation(self):
        """Test creating a simple box."""
        lines = simple_box("Title", ["Item 1", "Item 2"], width=40)
        
        assert len(lines) > 0
        assert "Title" in lines[0]
        assert "Item 1" in lines[2]
        assert "Item 2" in lines[3]

    def test_simple_box_borders(self):
        """Test box borders are properly formed."""
        lines = simple_box("Test", ["A", "B"])
        
        # First line should start with ┌
        assert lines[0].startswith("┌")
        # Last line should start with └
        assert lines[-1].startswith("└")
        # Middle lines should start with │
        assert lines[2].startswith("│")

    def test_simple_box_width(self):
        """Test box respects width parameter."""
        width = 50
        lines = simple_box("Wide", ["Content"], width=width)
        
        # All lines should be same width
        for line in lines:
            assert len(line) <= width

    def test_simple_box_empty_items(self):
        """Test box with empty items list."""
        lines = simple_box("Empty", [])
        
        assert len(lines) >= 2  # At least top and bottom border
        assert "Empty" in lines[0]

    def test_simple_box_long_title(self):
        """Test box with title longer than width."""
        lines = simple_box("A very long title that exceeds width", ["Item"], width=30)
        
        # Should still create a valid box
        assert lines[0].startswith("┌")
        assert lines[-1].startswith("└")


class TestSimpleTree:
    """Tests for simple_tree utility function."""

    def test_simple_tree_creation(self):
        """Test creating a simple tree."""
        children = {
            "child_a": ["grandchild_1", "grandchild_2"],
            "child_b": ["grandchild_3"],
        }
        
        lines = simple_tree("root", children)
        
        assert len(lines) > 0
        assert "root" in lines[0]

    def test_simple_tree_structure(self):
        """Test tree has proper structure."""
        children = {
            "module_a": ["submodule_1", "submodule_2"],
        }
        
        lines = simple_tree("app", children)
        
        # Check for tree characters
        tree_str = "\n".join(lines)
        assert "app" in tree_str
        assert "module_a" in tree_str or "module a" in tree_str.lower()

    def test_simple_tree_empty_children(self):
        """Test tree with empty children."""
        lines = simple_tree("root", {})
        
        assert len(lines) > 0
        assert "root" in lines[0]

    def test_simple_tree_deep_nesting(self):
        """Test tree with deeply nested structure."""
        children = {
            "level1": ["level2_a", "level2_b"],
        }
        
        lines = simple_tree("root", children)
        
        # Should render multiple levels
        assert len(lines) >= 3  # root + 2 children


class TestCartographerIntegration:
    """Integration tests for cartographer workflows."""

    class FactoryCartographer(CartographerBase):
        """Example factory cartographer implementation."""

        def scan(self):
            return BuildingStructure(
                name="factory",
                modules=self.scan_modules(),
                files=self.scan_python_files(),
                workflows=["build", "test", "deploy"],
                connections={
                    "orchestrator": ["lifecycle", "heartbeat"],
                    "lifecycle": ["spawner"],
                },
            )

        def map(self):
            structure = self.structure
            
            lines = [f"┌{'─' * 38}┐"]
            lines.append(f"│  {structure.name.upper():^34}  │")
            lines.append(f"├{'─' * 38}┤")
            
            for module in structure.modules[:5]:  # Limit to 5
                lines.append(f"│  • {module:<33}│")
            
            lines.append(f"└{'─' * 38}┘")
            
            return "\n".join(lines)

        def diagram(self, diagram_type: str):
            if diagram_type == "dependencies":
                return simple_tree(
                    "factory",
                    self.structure.connections,
                )
            elif diagram_type == "modules":
                return simple_box(
                    "Modules",
                    self.structure.modules[:10],
                )
            raise NotImplementedError(f"Unknown diagram type: {diagram_type}")

    @pytest.fixture
    def factory_cartographer(self, temp_dir: Path) -> FactoryCartographer:
        """Create a factory cartographer."""
        factory_path = temp_dir / "factory"
        factory_path.mkdir()
        
        # Create structure
        (factory_path / "orchestrator.py").write_text("# Orchestrator")
        (factory_path / "lifecycle.py").write_text("# Lifecycle")
        
        module_path = factory_path / "stations"
        module_path.mkdir()
        (module_path / "__init__.py").write_text("")
        (module_path / "station_a.py").write_text("# Station A")
        
        return self.FactoryCartographer("factory", factory_path)

    def test_full_workflow(self, factory_cartographer: FactoryCartographer, temp_dir: Path):
        """Test complete cartographer workflow."""
        # 1. Scan the building
        structure = factory_cartographer.scan()
        assert structure.name == "factory"
        
        # 2. Generate a map
        map_content = factory_cartographer.map()
        assert "FACTORY" in map_content
        
        # 3. Create a dependency diagram
        deps = factory_cartographer.diagram("dependencies")
        assert len(deps) > 0
        
        # 4. Create a modules diagram
        modules = factory_cartographer.diagram("modules")
        assert len(modules) > 0
        
        # 5. Create artifact and send to museum
        artifact = factory_cartographer.create_artifact(
            type="map",
            name="factory_overview",
            content=map_content,
        )
        
        with patch.object(Path, "home", return_value=temp_dir):
            result = factory_cartographer.send_to_museum(artifact)
            assert result is True

    def test_dependency_diagram_generation(self, factory_cartographer: FactoryCartographer):
        """Test generating dependency diagrams."""
        deps = factory_cartographer.diagram("dependencies")
        
        # Should show connections
        deps_str = "\n".join(deps)
        assert "factory" in deps_str

    def test_module_diagram_generation(self, factory_cartographer: FactoryCartographer):
        """Test generating module diagrams."""
        modules = factory_cartographer.diagram("modules")
        
        # Should be a box with modules
        assert len(modules) > 2
        assert modules[0].startswith("┌")


class TestCartographerErrorHandling:
    """Tests for error handling in cartographers."""

    def test_scan_nonexistent_directory(self, temp_dir: Path):
        """Test scanning a non-existent directory."""
        class BadCartographer(CartographerBase):
            def scan(self):
                return BuildingStructure(name="bad")
            def map(self):
                return ""
        
        nonexistent = temp_dir / "does_not_exist"
        cartographer = BadCartographer("bad", nonexistent)
        
        # Should handle gracefully
        files = cartographer.scan_python_files()
        assert files == []

    def test_find_imports_in_nonexistent_file(self, temp_dir: Path):
        """Test finding imports in non-existent file."""
        class TestCartographer(CartographerBase):
            def scan(self):
                return BuildingStructure(name="test")
            def map(self):
                return ""
        
        cartographer = TestCartographer("test", temp_dir)
        imports = cartographer.find_imports(temp_dir / "nonexistent.py")
        
        assert imports == []

    def test_find_imports_in_unreadable_file(self, temp_dir: Path):
        """Test finding imports in unreadable file."""
        class TestCartographer(CartographerBase):
            def scan(self):
                return BuildingStructure(name="test")
            def map(self):
                return ""
        
        cartographer = TestCartographer("test", temp_dir)
        
        # Create a binary file
        binary_file = temp_dir / "binary.py"
        binary_file.write_bytes(b"\x00\x01\x02\x03")
        
        imports = cartographer.find_imports(binary_file)
        
        # Should handle gracefully
        assert imports == []


class TestMuseumIntegration:
    """Tests for Museum integration."""

    class MuseumCartographer(CartographerBase):
        """Test cartographer for museum integration."""

        def scan(self):
            return BuildingStructure(name="museum_test")

        def map(self):
            return "Museum Test Map"

    def test_artifact_json_serialization(self):
        """Test artifact can be serialized to JSON."""
        artifact = MapArtifact(
            building="test",
            type="map",
            name="test_map",
            content="Test content",
            metadata={"key": "value", "number": 42},
        )
        
        data = artifact.to_dict()
        json_str = json.dumps(data)
        
        # Should be valid JSON
        restored = json.loads(json_str)
        assert restored["building"] == "test"
        assert restored["metadata"]["number"] == 42

    def test_grid_notification_on_send(self, temp_dir: Path):
        """Test that Grid notification is sent on artifact submission."""
        cartographer = self.MuseumCartographer("test", temp_dir)
        artifact = cartographer.create_artifact("map", "test", "content")
        
        with patch.object(Path, "home", return_value=temp_dir):
            with patch("museum.cartographer_base.Grid") as mock_grid:
                mock_grid_instance = MagicMock()
                mock_grid.return_value = mock_grid_instance
                
                cartographer.send_to_museum(artifact)
                
                # Should publish to grid
                mock_grid_instance.publish_sync.assert_called_once()

    def test_grid_notification_failure_handling(self, temp_dir: Path):
        """Test that Grid notification failure doesn't break submission."""
        cartographer = self.MuseumCartographer("test", temp_dir)
        artifact = cartographer.create_artifact("map", "test", "content")
        
        with patch.object(Path, "home", return_value=temp_dir):
            with patch("museum.cartographer_base.Grid") as mock_grid:
                mock_grid.side_effect = Exception("Grid unavailable")
                
                # Should still succeed
                result = cartographer.send_to_museum(artifact)
                assert result is True
