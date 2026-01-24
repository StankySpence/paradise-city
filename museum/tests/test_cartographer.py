"""Tests for Museum cartographers."""

import pytest

from museum.cartographers import (
    PostalCartographer,
    TestTrackCartographer,
    RepairShopCartographer,
    LibraryCartographer,
    LabCartographer,
    AcademyCartographer,
    PortCartographer,
)
from museum.cartographer_base import BuildingStructure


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
    return request.param


def test_cartographer_scan(cartographer_cls):
    c = cartographer_cls()
    s = c.scan()
    assert isinstance(s, BuildingStructure)
    assert s.name
    assert isinstance(s.files, list)
    assert isinstance(s.modules, list)
    assert isinstance(s.workflows, list)


def test_cartographer_map(cartographer_cls):
    c = cartographer_cls()
    m = c.map()
    assert isinstance(m, str)
    assert len(m) > 0


def test_postal_cartographer():
    c = PostalCartographer()
    s = c.scan()
    assert "postal" in s.name.lower() or "Postal" in s.name
    assert any("postal" in f or "routes" in f for f in s.files)


def test_lab_cartographer():
    c = LabCartographer()
    s = c.scan()
    assert "lab" in s.name.lower() or "Lab" in s.name


def test_port_cartographer():
    c = PortCartographer()
    s = c.scan()
    assert "port" in s.name.lower() or "Port" in s.name
    assert "embassies" in s.workflows or "route" in s.workflows
