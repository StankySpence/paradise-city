#!/usr/bin/env python3
"""
Phase Generator - Creates task phases from directive descriptions.

Uses factory terminology (builder, researcher, coordinator, etc.)
NOT kitchen terminology.

This module generates executable phases for directives based on:
- Keyword extraction from the directive description
- Entity extraction (dependencies, endpoints, components)
- Complexity estimation

Each phase includes:
- Name and description
- Station assignment (builder, researcher, coordinator, verifier, prep_worker)
- Time and cost estimates
- Success criteria
- Dependencies on other phases
"""

import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class PhaseTemplate:
    """Template for generating a phase."""

    name: str
    description_template: str
    station: str
    base_time_minutes: int
    base_cost_dollars: float
    success_criteria_template: list[str]
    keywords: list[str]


# Phase templates with factory terminology
PHASE_TEMPLATES = {
    "setup": PhaseTemplate(
        name="Setup Dependencies",
        description_template="Install and configure required dependencies: {deps}",
        station="prep_worker",
        base_time_minutes=5,
        base_cost_dollars=0.05,
        success_criteria_template=["Dependencies installed", "Configuration validated"],
        keywords=[
            "install",
            "setup",
            "configure",
            "add dependency",
            "npm",
            "pip",
            "pnpm",
            "uv add",
        ],
    ),
    "research": PhaseTemplate(
        name="Research Patterns",
        description_template="Research existing patterns and best practices for {topic}",
        station="researcher",
        base_time_minutes=10,
        base_cost_dollars=0.10,
        success_criteria_template=["Patterns documented", "Approach selected"],
        keywords=["research", "investigate", "explore", "find", "understand", "learn"],
    ),
    "api": PhaseTemplate(
        name="Implement API",
        description_template="Create API endpoint: {endpoint}",
        station="builder",
        base_time_minutes=15,
        base_cost_dollars=0.15,
        success_criteria_template=["Endpoint responds correctly", "Error handling in place"],
        keywords=["api", "endpoint", "route", "handler", "controller", "rest", "graphql"],
    ),
    "component": PhaseTemplate(
        name="Create Component",
        description_template="Build UI component: {component}",
        station="builder",
        base_time_minutes=15,
        base_cost_dollars=0.15,
        success_criteria_template=["Component renders", "Props typed correctly"],
        keywords=["component", "ui", "page", "view", "form", "button", "dialog", "modal"],
    ),
    "integration": PhaseTemplate(
        name="Wire Integration",
        description_template="Connect {source} to {target}",
        station="builder",
        base_time_minutes=10,
        base_cost_dollars=0.10,
        success_criteria_template=["Data flows correctly", "Errors handled"],
        keywords=["connect", "wire", "integrate", "hook up", "link", "combine"],
    ),
    "types": PhaseTemplate(
        name="Define Types",
        description_template="Create TypeScript types for {domain}",
        station="prep_worker",
        base_time_minutes=5,
        base_cost_dollars=0.05,
        success_criteria_template=["Types compile", "Coverage complete"],
        keywords=["type", "interface", "schema", "model", "definition", "typedef"],
    ),
    "test": PhaseTemplate(
        name="Write Tests",
        description_template="Create tests for {target}",
        station="verifier",
        base_time_minutes=10,
        base_cost_dollars=0.10,
        success_criteria_template=["Tests pass", "Coverage adequate"],
        keywords=["test", "spec", "verify", "validate", "check", "assert"],
    ),
    "implement": PhaseTemplate(
        name="Implement Feature",
        description_template="Implement: {feature}",
        station="builder",
        base_time_minutes=20,
        base_cost_dollars=0.20,
        success_criteria_template=["Feature works", "Code reviewed"],
        keywords=["implement", "build", "create", "add", "make", "develop"],
    ),
    "fix": PhaseTemplate(
        name="Fix Bug",
        description_template="Fix: {bug}",
        station="builder",
        base_time_minutes=15,
        base_cost_dollars=0.15,
        success_criteria_template=["Bug fixed", "No regressions"],
        keywords=["fix", "bug", "error", "issue", "problem", "broken"],
    ),
    "refactor": PhaseTemplate(
        name="Refactor Code",
        description_template="Refactor: {target}",
        station="builder",
        base_time_minutes=20,
        base_cost_dollars=0.20,
        success_criteria_template=["Code improved", "Tests still pass"],
        keywords=["refactor", "clean", "improve", "optimize", "restructure"],
    ),
}


def extract_keywords(text: str) -> list[str]:
    """Extract relevant template keywords from text."""
    text_lower = text.lower()
    found = []
    for template_name, template in PHASE_TEMPLATES.items():
        for keyword in template.keywords:
            if keyword in text_lower:
                found.append(template_name)
                break
    return list(set(found))


def extract_entities(text: str) -> dict:
    """Extract named entities from directive text."""
    entities = {
        "deps": [],
        "endpoints": [],
        "components": [],
        "features": [],
    }
    text_lower = text.lower()

    # Dependency patterns
    dep_patterns = [
        r"install\s+(\w+(?:\s+\w+)?)",
        r"add\s+(\w+)\s+(?:sdk|package|library)",
        r"(@\w+/\w+|\w+-\w+)\s+(?:package|sdk)",
        r"pnpm\s+add\s+(\S+)",
        r"uv\s+add\s+(\S+)",
        r"npm\s+install\s+(\S+)",
    ]
    for pattern in dep_patterns:
        matches = re.findall(pattern, text_lower)
        entities["deps"].extend(matches)

    # Endpoint patterns
    endpoint_patterns = [
        r"/api/\w+(?:/\w+)*",
        r"(\w+)\s+endpoint",
        r"(\w+)\s+api",
        r"POST\s+(\S+)",
        r"GET\s+(\S+)",
    ]
    for pattern in endpoint_patterns:
        matches = re.findall(pattern, text_lower)
        entities["endpoints"].extend(matches)

    # Component patterns
    component_patterns = [
        r"(\w+)\s+component",
        r"(\w+)\s+page",
        r"(\w+)\s+form",
        r"(\w+)\s+dialog",
        r"(\w+)\s+modal",
    ]
    for pattern in component_patterns:
        matches = re.findall(pattern, text_lower)
        entities["components"].extend(matches)

    return entities


def generate_phases(
    directive: str,
    context: Optional[dict] = None,
    complexity: str = "medium",
) -> list[dict]:
    """
    Generate task phases from directive description.

    Args:
        directive: The directive description
        context: Optional context (project info, tech stack)
        complexity: "simple", "medium", or "complex"

    Returns:
        List of phase dictionaries ready for ExecutionPlan
    """
    context = context or {}
    phases = []

    keywords = extract_keywords(directive)
    entities = extract_entities(directive)

    # Phase count limits by complexity
    phase_limits = {
        "simple": (2, 3),
        "medium": (4, 6),
        "complex": (7, 12),
    }
    min_phases, max_phases = phase_limits.get(complexity, (4, 6))

    # Track dependencies
    last_phase_name = None

    # Setup phase if dependencies mentioned
    if "setup" in keywords or entities["deps"]:
        deps_str = ", ".join(entities["deps"][:3]) if entities["deps"] else "required packages"
        phase = {
            "name": "Setup Dependencies",
            "description": f"Install and configure: {deps_str}",
            "station": "prep_worker",
            "estimated_time_minutes": 5,
            "estimated_cost_dollars": 0.05,
            "success_criteria": ["Dependencies installed", "No version conflicts"],
            "dependencies": [],
        }
        phases.append(phase)
        last_phase_name = phase["name"]

    # Research phase for complex tasks
    if complexity == "complex" or "research" in keywords:
        topic = directive[:50] if len(directive) > 50 else directive
        phase = {
            "name": "Research Patterns",
            "description": f"Research best practices for: {topic}",
            "station": "researcher",
            "estimated_time_minutes": 10,
            "estimated_cost_dollars": 0.10,
            "success_criteria": ["Approach documented", "Patterns identified"],
            "dependencies": [last_phase_name] if last_phase_name else [],
        }
        phases.append(phase)
        last_phase_name = phase["name"]

    # Types phase for TypeScript projects
    tech_stack = context.get("tech_stack", "")
    if "typescript" in tech_stack.lower() or "types" in keywords:
        phase = {
            "name": "Define Types",
            "description": "Create TypeScript interfaces and types",
            "station": "prep_worker",
            "estimated_time_minutes": 5,
            "estimated_cost_dollars": 0.05,
            "success_criteria": ["Types compile", "Exports clean"],
            "dependencies": [last_phase_name] if last_phase_name else [],
        }
        phases.append(phase)
        last_phase_name = phase["name"]

    # API phase if endpoints mentioned
    if "api" in keywords or entities["endpoints"]:
        endpoint_str = entities["endpoints"][0] if entities["endpoints"] else "API endpoint"
        phase = {
            "name": "Implement API",
            "description": f"Create API route: {endpoint_str}",
            "station": "builder",
            "estimated_time_minutes": 15,
            "estimated_cost_dollars": 0.15,
            "success_criteria": ["Endpoint responds", "Validation works"],
            "dependencies": [last_phase_name] if last_phase_name else [],
        }
        phases.append(phase)
        last_phase_name = phase["name"]

    # Component phase if UI work mentioned
    if "component" in keywords or entities["components"]:
        component_str = entities["components"][0] if entities["components"] else "UI component"
        phase = {
            "name": "Create Component",
            "description": f"Build component: {component_str}",
            "station": "builder",
            "estimated_time_minutes": 15,
            "estimated_cost_dollars": 0.15,
            "success_criteria": ["Component renders", "Props typed"],
            "dependencies": [last_phase_name] if last_phase_name else [],
        }
        phases.append(phase)
        last_phase_name = phase["name"]

    # Fix phase if bug mentioned
    if "fix" in keywords:
        phase = {
            "name": "Fix Bug",
            "description": directive[:100],
            "station": "builder",
            "estimated_time_minutes": 15,
            "estimated_cost_dollars": 0.15,
            "success_criteria": ["Bug fixed", "Tests pass"],
            "dependencies": [last_phase_name] if last_phase_name else [],
        }
        phases.append(phase)
        last_phase_name = phase["name"]

    # Refactor phase if mentioned
    if "refactor" in keywords:
        phase = {
            "name": "Refactor Code",
            "description": directive[:100],
            "station": "builder",
            "estimated_time_minutes": 20,
            "estimated_cost_dollars": 0.20,
            "success_criteria": ["Code improved", "Tests pass"],
            "dependencies": [last_phase_name] if last_phase_name else [],
        }
        phases.append(phase)
        last_phase_name = phase["name"]

    # Main implementation phase if needed
    if "implement" in keywords or len(phases) < min_phases:
        phase = {
            "name": "Implement Core Logic",
            "description": directive[:100],
            "station": "builder",
            "estimated_time_minutes": 20,
            "estimated_cost_dollars": 0.20,
            "success_criteria": ["Feature works", "No regressions"],
            "dependencies": [last_phase_name] if last_phase_name else [],
        }
        phases.append(phase)
        last_phase_name = phase["name"]

    # Integration phase for medium/complex
    if complexity in ("medium", "complex") and "integration" in keywords:
        phase = {
            "name": "Wire Integration",
            "description": "Connect components and ensure data flow",
            "station": "builder",
            "estimated_time_minutes": 10,
            "estimated_cost_dollars": 0.10,
            "success_criteria": ["Integration works", "Errors handled"],
            "dependencies": [last_phase_name] if last_phase_name else [],
        }
        phases.append(phase)
        last_phase_name = phase["name"]

    # Test phase if mentioned or for complex tasks
    if "test" in keywords or complexity == "complex":
        phase = {
            "name": "Write Tests",
            "description": "Create tests for implemented features",
            "station": "verifier",
            "estimated_time_minutes": 10,
            "estimated_cost_dollars": 0.10,
            "success_criteria": ["Tests pass", "Coverage adequate"],
            "dependencies": [last_phase_name] if last_phase_name else [],
        }
        phases.append(phase)
        last_phase_name = phase["name"]

    # Always end with verification
    phases.append(
        {
            "name": "Verify Implementation",
            "description": "Test and verify the implementation",
            "station": "verifier",
            "estimated_time_minutes": 10,
            "estimated_cost_dollars": 0.10,
            "success_criteria": ["Tests pass", "Manual verification complete"],
            "dependencies": [last_phase_name] if last_phase_name else [],
        }
    )

    # Trim to max phases (keep first and last)
    if len(phases) > max_phases:
        phases = phases[: max_phases - 1] + [phases[-1]]

    # Pad to min phases
    while len(phases) < min_phases:
        insert_idx = len(phases) - 1  # Before verification
        phase = {
            "name": f"Implementation Step {insert_idx + 1}",
            "description": "Additional implementation work",
            "station": "builder",
            "estimated_time_minutes": 10,
            "estimated_cost_dollars": 0.10,
            "success_criteria": ["Step complete"],
            "dependencies": [phases[insert_idx - 1]["name"]] if insert_idx > 0 else [],
        }
        phases.insert(insert_idx, phase)

    return phases


def phases_summary(phases: list[dict]) -> dict:
    """Get summary statistics for generated phases."""
    total_time = sum(p.get("estimated_time_minutes", 0) for p in phases)
    total_cost = sum(p.get("estimated_cost_dollars", 0) for p in phases)
    stations = list(set(p.get("station", "builder") for p in phases))

    return {
        "count": len(phases),
        "total_time_minutes": total_time,
        "total_cost_dollars": round(total_cost, 2),
        "stations_needed": stations,
    }


if __name__ == "__main__":
    # Test the phase generator
    test_directive = """
    Implement Phase 1: AI Recipe Extraction for cookbook project -
    install Anthropic SDK, create extraction types, URL scraper,
    Claude Vision integration, extraction API endpoint,
    image upload component, and add recipe page
    """

    phases = generate_phases(
        directive=test_directive,
        context={"tech_stack": "nextjs,typescript,tailwind"},
        complexity="complex",
    )

    print(f"Generated {len(phases)} phases:")
    for i, phase in enumerate(phases, 1):
        print(f"\n{i}. {phase['name']}")
        print(f"   Station: {phase['station']}")
        print(f"   Time: {phase['estimated_time_minutes']}min")
        print(f"   Dependencies: {phase['dependencies']}")

    summary = phases_summary(phases)
    print(f"\nSummary: {summary}")
