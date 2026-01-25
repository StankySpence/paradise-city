"""Tests for Art Studio diagram generators and renderer."""

import pytest

from artstudio.diagrams import (
    city_map_mermaid,
    city_map_ascii,
    self_improvement_mermaid,
    self_improvement_ascii,
    port_routing_mermaid,
    building_connections_mermaid,
)
from artstudio.renderer import render, mermaid_fence


def test_city_map_mermaid():
    out = city_map_mermaid()
    assert "flowchart" in out
    assert "Control Tower" in out
    assert "Factory" in out
    assert "STRATEGIC" in out
    assert "EXEC" in out


def test_city_map_ascii():
    out = city_map_ascii()
    assert "PARADISE CITY" in out
    assert "Control Tower" in out
    assert "Factory" in out
    assert "┌" in out or "─" in out


def test_self_improvement_mermaid():
    out = self_improvement_mermaid()
    assert "flowchart" in out
    assert "Factory" in out
    assert "Test Track" in out
    assert "Repair Shop" in out


def test_self_improvement_ascii():
    out = self_improvement_ascii()
    assert "Control Tower" in out
    assert "Factory" in out
    assert "Test Track" in out
    assert "Repair Shop" in out


def test_port_routing_mermaid():
    out = port_routing_mermaid()
    assert "flowchart" in out
    assert "Ollama" in out
    assert "Port" in out or "Router" in out


def test_building_connections_mermaid():
    out = building_connections_mermaid()
    assert "flowchart" in out
    assert "Factory" in out
    assert "Postal" in out


def test_render_city_map_mermaid():
    out = render("city-map", "mermaid")
    assert "flowchart" in out
    assert "Control Tower" in out


def test_render_city_map_ascii():
    out = render("city-map", "ascii")
    assert "PARADISE CITY" in out


def test_render_self_improvement():
    out = render("self-improvement", "mermaid")
    assert "flowchart" in out


def test_mermaid_fence():
    raw = "flowchart TB\nA --> B"
    fenced = mermaid_fence(raw)
    assert fenced.startswith("```mermaid")
    assert fenced.endswith("```")
    assert "flowchart TB" in fenced
