"""
Grid Event Catalog - Canonical schema registry for all Grid topics.

Every Grid topic and its expected data shape lives here. Use this to
validate events before publish or after receive, and to discover which
buildings care about which topics.

Usage:
    from controltower.grid_catalog import GridEventCatalog

    ok, errors = GridEventCatalog.validate_event(
        "factory.ticket.completed",
        {"ticket_id": "TKT-42", "status": "done", "duration_ms": 1200},
    )
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Schema field descriptor
# ---------------------------------------------------------------------------

class _Field:
    """Lightweight schema field used by the catalog for validation."""

    __slots__ = ("name", "type", "required")

    def __init__(self, name: str, type_: str, required: bool = True) -> None:
        self.name = name
        self.type = type_  # "str", "int", "float", "bool"
        self.required = required

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "type": self.type, "required": self.required}


_TYPE_MAP: Dict[str, type] = {
    "str": str,
    "int": int,
    "float": (int, float),  # type: ignore[assignment]
    "bool": bool,
}


# ---------------------------------------------------------------------------
# Catalog
# ---------------------------------------------------------------------------

class GridEventCatalog:
    """Enumerates every Grid topic with its data schema and subscriber map."""

    # -- Topic schemas -------------------------------------------------------
    # Each entry: topic_name -> list of _Field descriptors
    ALL_TOPICS: Dict[str, List[_Field]] = {
        # Factory
        "factory.ticket.completed": [
            _Field("ticket_id", "str"),
            _Field("status", "str"),
            _Field("duration_ms", "int"),
        ],
        "factory.ticket.created": [
            _Field("ticket_id", "str"),
            _Field("task", "str"),
            _Field("priority", "str"),
        ],

        # Control Tower
        "controltower.trust.updated": [
            _Field("agent_id", "str"),
            _Field("old_level", "int"),
            _Field("new_level", "int"),
        ],
        "controltower.directive.issued": [
            _Field("directive_id", "str"),
            _Field("type", "str"),
            _Field("target_building", "str"),
        ],

        # Immigration
        "immigration.agent.spawned": [
            _Field("agent_id", "str"),
            _Field("building", "str"),
            _Field("charter_version", "str"),
        ],
        "immigration.agent.completed": [
            _Field("agent_id", "str"),
            _Field("building", "str"),
            _Field("status", "str"),
            _Field("duration_ms", "int"),
        ],

        # Postal
        "postal.escalation.created": [
            _Field("escalation_id", "str"),
            _Field("urgency", "str"),
            _Field("source_building", "str"),
        ],
        "postal.approval.resolved": [
            _Field("approval_id", "str"),
            _Field("decision", "str"),
            _Field("responder", "str"),
        ],

        # Memory
        "memory.pattern.detected": [
            _Field("pattern_type", "str"),
            _Field("content", "str"),
            _Field("confidence", "float"),
        ],

        # Street Sweeper
        "streetsweeper.health.checked": [
            _Field("check_name", "str"),
            _Field("status", "str"),
            _Field("details", "str"),
        ],

        # R&D
        "rnd.experiment.started": [
            _Field("experiment_id", "str"),
            _Field("hypothesis", "str"),
            _Field("building", "str"),
        ],
        "rnd.experiment.completed": [
            _Field("experiment_id", "str"),
            _Field("result", "str"),
            _Field("confidence", "float"),
        ],

        # Test Track
        "testtrack.suite.started": [
            _Field("suite_id", "str"),
            _Field("ticket_id", "str"),
            _Field("test_count", "int"),
        ],
        "testtrack.suite.completed": [
            _Field("suite_id", "str"),
            _Field("passed", "int"),
            _Field("failed", "int"),
            _Field("duration_ms", "int"),
        ],

        # Repair Shop
        "repairshop.case.opened": [
            _Field("case_id", "str"),
            _Field("ticket_id", "str"),
            _Field("symptom", "str"),
        ],
        "repairshop.case.resolved": [
            _Field("case_id", "str"),
            _Field("root_cause", "str"),
            _Field("fix_applied", "str"),
        ],

        # Locksmith
        "locksmith.credential.rotated": [
            _Field("credential_id", "str"),
            _Field("credential_type", "str"),
            _Field("status", "str"),
        ],

        # Museum
        "museum.artifact.archived": [
            _Field("artifact_id", "str"),
            _Field("artifact_type", "str"),
            _Field("source_building", "str"),
        ],

        # Port
        "port.shipment.received": [
            _Field("shipment_id", "str"),
            _Field("source", "str"),
            _Field("item_count", "int"),
        ],
        "port.shipment.dispatched": [
            _Field("shipment_id", "str"),
            _Field("destination", "str"),
            _Field("item_count", "int"),
        ],

        # Customs
        "customs.inspection.completed": [
            _Field("inspection_id", "str"),
            _Field("item_id", "str"),
            _Field("verdict", "str"),
        ],

        # Embassy
        "embassy.request.sent": [
            _Field("request_id", "str"),
            _Field("external_service", "str"),
            _Field("request_type", "str"),
        ],
        "embassy.response.received": [
            _Field("request_id", "str"),
            _Field("external_service", "str"),
            _Field("status", "str"),
        ],

        # Infrastructure
        "infrastructure.deployment.started": [
            _Field("deployment_id", "str"),
            _Field("target", "str"),
            _Field("version", "str"),
        ],
        "infrastructure.deployment.completed": [
            _Field("deployment_id", "str"),
            _Field("status", "str"),
            _Field("duration_ms", "int"),
        ],

        # Annex-level events
        "annex.broadcast": [
            _Field("annex", "str"),
            _Field("message", "str"),
            _Field("source_building", "str"),
        ],
        "annex.coordination": [
            _Field("annex", "str"),
            _Field("coordination_type", "str"),
            _Field("buildings_involved", "str"),  # comma-separated
            _Field("payload", "str"),
        ],
        "annex.health": [
            _Field("annex", "str"),
            _Field("status", "str"),
            _Field("building_statuses", "str"),  # JSON string of per-building status
        ],
        "annex.cross": [
            _Field("source_annex", "str"),
            _Field("dest_annex", "str"),
            _Field("reason", "str"),
            _Field("payload", "str"),
        ],

        # Proposals
        "proposal.submitted": [
            _Field("proposal_id", "str"),
            _Field("agent_id", "str"),
            _Field("source_building", "str"),
            _Field("type", "str"),
            _Field("title", "str"),
            _Field("priority", "str"),
        ],
        "proposal.approved": [
            _Field("proposal_id", "str"),
            _Field("directive_id", "str"),
            _Field("reviewed_by", "str"),
        ],
        "proposal.rejected": [
            _Field("proposal_id", "str"),
            _Field("reason", "str"),
            _Field("reviewed_by", "str"),
        ],

        # Radar remediation
        "radar.remediation.executed": [
            _Field("type", "str"),
            _Field("original_id", "str", required=False),
            _Field("new_id", "str", required=False),
            _Field("ticket_id", "str", required=False),
            _Field("retry_count", "int"),
        ],
    }

    # -- Subscriber map ------------------------------------------------------
    # topic -> list of buildings that subscribe to it
    _SUBSCRIBERS: Dict[str, List[str]] = {
        "factory.ticket.completed": [
            "controltower",
            "memory",
            "postal",
        ],
        "factory.ticket.created": [
            "controltower",
            "immigration",
        ],
        "controltower.trust.updated": [
            "factory",
            "immigration",
            "postal",
        ],
        "controltower.directive.issued": [
            "factory",
            "immigration",
        ],
        "immigration.agent.spawned": [
            "controltower",
            "factory",
        ],
        "immigration.agent.completed": [
            "controltower",
            "factory",
            "memory",
        ],
        "postal.escalation.created": [
            "controltower",
        ],
        "postal.approval.resolved": [
            "controltower",
            "factory",
        ],
        "memory.pattern.detected": [
            "controltower",
            "rnd",
        ],
        "streetsweeper.health.checked": [
            "controltower",
            "postal",
        ],
        # R&D
        "rnd.experiment.started": ["controltower", "factory"],
        "rnd.experiment.completed": ["controltower", "factory", "memory"],
        # Test Track
        "testtrack.suite.started": ["controltower", "factory"],
        "testtrack.suite.completed": ["controltower", "factory", "memory"],
        # Repair Shop
        "repairshop.case.opened": ["controltower", "factory"],
        "repairshop.case.resolved": ["controltower", "factory", "memory"],
        # Locksmith
        "locksmith.credential.rotated": ["controltower", "postal"],
        # Museum
        "museum.artifact.archived": ["controltower", "memory"],
        # Port
        "port.shipment.received": ["controltower", "customs"],
        "port.shipment.dispatched": ["controltower"],
        # Customs
        "customs.inspection.completed": ["controltower", "port"],
        # Embassy
        "embassy.request.sent": ["controltower", "port"],
        "embassy.response.received": ["controltower", "port", "factory"],
        # Infrastructure
        "infrastructure.deployment.started": ["controltower", "postal"],
        "infrastructure.deployment.completed": ["controltower", "postal", "memory"],
        # Annex-level events
        "annex.broadcast": ["controltower"],  # + all buildings in target annex (dynamic)
        "annex.coordination": ["controltower"],  # + buildings in target annex (dynamic)
        "annex.health": ["controltower", "streetsweeper"],
        "annex.cross": ["controltower", "postal"],  # Postal intermediates cross-annex
        # Proposals
        "proposal.submitted": ["controltower", "postal"],
        "proposal.approved": ["factory", "controltower", "memory"],
        "proposal.rejected": ["controltower", "memory"],
        # Radar
        "radar.remediation.executed": ["controltower", "memory", "postal"],
    }

    # -- Public API ----------------------------------------------------------

    @classmethod
    def validate_event(cls, topic: str, data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """Validate *data* against the schema registered for *topic*.

        Returns:
            (True, [])  when valid.
            (False, [error, ...])  when invalid.
        """
        fields = cls.ALL_TOPICS.get(topic)
        if fields is None:
            return False, [f"Unknown topic: {topic}"]

        errors: List[str] = []

        for f in fields:
            if f.name not in data:
                if f.required:
                    errors.append(f"Missing required field: {f.name}")
                continue

            value = data[f.name]
            expected = _TYPE_MAP.get(f.type)
            if expected is not None and not isinstance(value, expected):
                errors.append(
                    f"Field '{f.name}' expected {f.type}, got {type(value).__name__}"
                )

        return (len(errors) == 0, errors)

    @classmethod
    def get_subscribers(cls, topic: str) -> List[str]:
        """Return the list of buildings subscribed to *topic*."""
        return list(cls._SUBSCRIBERS.get(topic, []))

    @classmethod
    def get_topic_schema(cls, topic: str) -> Optional[Dict[str, Any]]:
        """Return the schema dict for *topic*, or None if unknown."""
        fields = cls.ALL_TOPICS.get(topic)
        if fields is None:
            return None
        return {
            "topic": topic,
            "fields": [f.to_dict() for f in fields],
        }

    @classmethod
    def list_topics(cls) -> List[str]:
        """Return all registered topic names."""
        return list(cls.ALL_TOPICS.keys())
