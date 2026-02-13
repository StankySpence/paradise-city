#!/usr/bin/env python3
"""
Grid - Fast Pub/Sub for Inter-Building Communication

The underground communication network of Paradise City.
Microsecond latency for machine-to-machine messaging.

Usage:
    from controltower.grid import Grid, publish, subscribe

    # Publish an event
    await publish("factory.ticket.created", {"ticket_id": "TKT-001"})

    # Subscribe to events
    @subscribe("factory.ticket.*")
    async def on_ticket_event(event):
        print(f"Ticket event: {event.topic} - {event.data}")

    # Start the grid
    grid = Grid()
    await grid.start()
"""

import asyncio
import fnmatch
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Coroutine, Optional
from collections import defaultdict
import uuid

# Annex definitions — single source of truth for annex→buildings mapping.
# Mirrors the "annex" field in config/buildings.json.
ANNEX_MAP: dict[str, list[str]] = {
    "command": ["controltower"],
    "factory": ["factory", "rnd"],
    "qa": ["testtrack", "repairshop"],
    "port": ["port", "customs", "immigration", "embassy"],
    "commons": ["memory", "museum", "locksmith", "postal", "infrastructure", "streetsweeper"],
}

# Reverse lookup: building → annex
BUILDING_TO_ANNEX: dict[str, str] = {
    building: annex
    for annex, buildings in ANNEX_MAP.items()
    for building in buildings
}

# Grid state directory
GRID_STATE_DIR = Path.home() / ".autonomous" / "paradise-city" / "controltower" / "grid"


@dataclass
class GridEvent:
    """An event on the Grid."""

    topic: str
    data: dict
    timestamp: datetime = field(default_factory=datetime.now)
    event_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    source: Optional[str] = None  # Building that emitted the event

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "event_id": self.event_id,
            "topic": self.topic,
            "data": self.data,
            "timestamp": self.timestamp.isoformat(),
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "GridEvent":
        """Create from dictionary."""
        return cls(
            event_id=d.get("event_id", str(uuid.uuid4())[:8]),
            topic=d["topic"],
            data=d["data"],
            timestamp=datetime.fromisoformat(d["timestamp"]) if "timestamp" in d else datetime.now(),
            source=d.get("source"),
        )


# Type alias for handlers
EventHandler = Callable[[GridEvent], Coroutine[Any, Any, None]]


class Grid:
    """
    Fast pub/sub message bus for Paradise City.

    Supports:
    - Topic-based routing with wildcards (*, #)
    - Async handlers
    - Event persistence (optional)
    - Metrics tracking
    """

    def __init__(self, persist: bool = False):
        """
        Initialize the Grid.

        Args:
            persist: Whether to persist events to disk
        """
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)
        self._persist = persist
        self._running = False
        self._queue: asyncio.Queue[GridEvent] = asyncio.Queue()
        self._metrics = {
            "events_published": 0,
            "events_delivered": 0,
            "handlers_called": 0,
            "errors": 0,
        }

        if persist:
            GRID_STATE_DIR.mkdir(parents=True, exist_ok=True)

    def subscribe(
        self,
        pattern: str,
        handler: Optional[EventHandler] = None,
    ) -> Callable:
        """
        Subscribe to events matching a pattern.

        Patterns support:
        - Exact match: "factory.ticket.created"
        - Single wildcard: "factory.ticket.*" (matches one level)
        - Multi wildcard: "factory.#" (matches any levels)

        Can be used as decorator:
            @grid.subscribe("factory.ticket.*")
            async def handler(event):
                ...

        Or directly:
            grid.subscribe("factory.ticket.*", handler)

        Args:
            pattern: Topic pattern to match
            handler: Optional handler function

        Returns:
            Decorator if handler not provided, else None
        """
        def decorator(fn: EventHandler) -> EventHandler:
            self._handlers[pattern].append(fn)
            return fn

        if handler:
            self._handlers[pattern].append(handler)
            return handler

        return decorator

    def unsubscribe(self, pattern: str, handler: EventHandler) -> bool:
        """
        Unsubscribe a handler from a pattern.

        Args:
            pattern: Topic pattern
            handler: Handler to remove

        Returns:
            True if handler was removed
        """
        if pattern in self._handlers:
            try:
                self._handlers[pattern].remove(handler)
                return True
            except ValueError:
                return False
        return False

    async def publish(
        self,
        topic: str,
        data: dict,
        source: Optional[str] = None,
    ) -> GridEvent:
        """
        Publish an event to the Grid.

        Args:
            topic: Event topic (e.g., "factory.ticket.created")
            data: Event data
            source: Source building

        Returns:
            The published event
        """
        event = GridEvent(topic=topic, data=data, source=source)

        # Persist if enabled
        if self._persist:
            self._persist_event(event)

        # Add to queue for async processing
        await self._queue.put(event)
        self._metrics["events_published"] += 1

        return event

    def publish_sync(
        self,
        topic: str,
        data: dict,
        source: Optional[str] = None,
    ) -> GridEvent:
        """
        Synchronous publish (for non-async contexts).

        Note: Handlers still run async, this just queues the event.
        """
        event = GridEvent(topic=topic, data=data, source=source)

        if self._persist:
            self._persist_event(event)

        try:
            self._queue.put_nowait(event)
        except asyncio.QueueFull:
            # Log but don't fail
            self._metrics["errors"] += 1

        self._metrics["events_published"] += 1
        return event

    async def start(self):
        """Start the Grid event loop."""
        self._running = True
        while self._running:
            try:
                event = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                await self._dispatch(event)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                self._metrics["errors"] += 1
                # Log error but keep running

    async def stop(self):
        """Stop the Grid."""
        self._running = False

    async def _dispatch(self, event: GridEvent):
        """Dispatch an event to matching handlers."""
        matched_handlers = []

        for pattern, handlers in self._handlers.items():
            if self._matches(pattern, event.topic):
                matched_handlers.extend(handlers)

        for handler in matched_handlers:
            try:
                await handler(event)
                self._metrics["handlers_called"] += 1
            except Exception as e:
                self._metrics["errors"] += 1

        if matched_handlers:
            self._metrics["events_delivered"] += 1

    def _matches(self, pattern: str, topic: str) -> bool:
        """
        Check if a topic matches a pattern.

        Args:
            pattern: Pattern with possible wildcards
            topic: Actual topic

        Returns:
            True if matches
        """
        # Convert pattern to regex
        # * matches one level, # matches any levels
        regex = pattern.replace(".", r"\.").replace("*", r"[^.]+").replace("#", r".*")
        return bool(re.fullmatch(regex, topic))

    def _persist_event(self, event: GridEvent):
        """Persist event to disk."""
        date_str = event.timestamp.strftime("%Y-%m-%d")
        log_file = GRID_STATE_DIR / f"events-{date_str}.jsonl"

        with open(log_file, "a") as f:
            f.write(json.dumps(event.to_dict()) + "\n")

    def metrics(self) -> dict:
        """Get Grid metrics."""
        return {
            **self._metrics,
            "handlers_registered": sum(len(h) for h in self._handlers.values()),
            "patterns_registered": len(self._handlers),
            "queue_size": self._queue.qsize(),
        }

    def handlers(self) -> dict[str, int]:
        """Get registered handlers by pattern."""
        return {pattern: len(handlers) for pattern, handlers in self._handlers.items()}

    # -- Annex-aware helpers --------------------------------------------------

    @staticmethod
    def get_annex(building: str) -> str:
        """Return the annex a building belongs to, or 'unknown'."""
        return BUILDING_TO_ANNEX.get(building, "unknown")

    @staticmethod
    def buildings_in_annex(annex: str) -> list[str]:
        """Return all buildings in a given annex."""
        return list(ANNEX_MAP.get(annex, []))

    async def publish_annex(
        self,
        annex: str,
        subtopic: str,
        data: dict,
        source: Optional[str] = None,
    ) -> GridEvent:
        """
        Publish an event scoped to an annex.

        Topic becomes: annex.<annex>.<subtopic>
        All buildings in the annex that subscribed to annex.<annex>.# will receive it.

        Args:
            annex:    Annex name (command, factory, qa, port, commons)
            subtopic: Event subtopic (e.g., "coordination.needed")
            data:     Event payload
            source:   Source building

        Returns:
            The published event
        """
        topic = f"annex.{annex}.{subtopic}"
        return await self.publish(topic, data, source=source)

    def subscribe_annex(
        self,
        annex: str,
        handler: Optional[EventHandler] = None,
    ) -> Callable:
        """
        Subscribe to all events within an annex.

        Equivalent to subscribing to pattern: annex.<annex>.#

        Can be used as decorator:
            @grid.subscribe_annex("factory")
            async def on_factory_annex(event):
                ...
        """
        pattern = f"annex.{annex}.#"
        return self.subscribe(pattern, handler)


# =============================================================================
# Singleton and Convenience Functions
# =============================================================================

_grid: Optional[Grid] = None


def get_grid(persist: bool = False) -> Grid:
    """Get or create singleton Grid."""
    global _grid
    if _grid is None:
        _grid = Grid(persist=persist)
    return _grid


def subscribe(pattern: str) -> Callable:
    """
    Decorator to subscribe to Grid events.

    Usage:
        @subscribe("factory.ticket.*")
        async def on_ticket(event):
            ...
    """
    return get_grid().subscribe(pattern)


async def publish(
    topic: str,
    data: dict,
    source: Optional[str] = None,
) -> GridEvent:
    """Convenience function to publish events."""
    return await get_grid().publish(topic, data, source)


def publish_sync(
    topic: str,
    data: dict,
    source: Optional[str] = None,
) -> GridEvent:
    """Synchronous publish."""
    return get_grid().publish_sync(topic, data, source)


async def publish_annex(
    annex: str,
    subtopic: str,
    data: dict,
    source: Optional[str] = None,
) -> GridEvent:
    """Convenience: publish an annex-scoped event."""
    return await get_grid().publish_annex(annex, subtopic, data, source)


def subscribe_annex(annex: str) -> Callable:
    """Convenience decorator: subscribe to all events in an annex."""
    return get_grid().subscribe_annex(annex)


# =============================================================================
# Standard Topics
# =============================================================================

# Building lifecycle
TOPIC_BUILDING_STARTED = "building.{building}.started"
TOPIC_BUILDING_STOPPED = "building.{building}.stopped"
TOPIC_BUILDING_ERROR = "building.{building}.error"

# Factory events
TOPIC_TICKET_CREATED = "factory.ticket.created"
TOPIC_TICKET_UPDATED = "factory.ticket.updated"
TOPIC_TICKET_COMPLETED = "factory.ticket.completed"

# Control Tower events
TOPIC_DIRECTIVE_ISSUED = "controltower.directive.issued"
TOPIC_DIRECTIVE_COMPLETED = "controltower.directive.completed"
TOPIC_BUDGET_WARNING = "controltower.budget.warning"
TOPIC_BUDGET_EXHAUSTED = "controltower.budget.exhausted"

# Test Track events
TOPIC_TEST_QUEUED = "testtrack.test.queued"
TOPIC_TEST_STARTED = "testtrack.test.started"
TOPIC_TEST_PASSED = "testtrack.test.passed"
TOPIC_TEST_FAILED = "testtrack.test.failed"

# Infrastructure events
TOPIC_DISPATCH_UPDATED = "infrastructure.dispatch.updated"
TOPIC_BRIEFING_READY = "infrastructure.briefing.ready"

# Annex-level events (cross-building coordination within an annex)
TOPIC_ANNEX_BROADCAST = "annex.{annex}.broadcast"        # Broadcast to all buildings in annex
TOPIC_ANNEX_COORDINATION = "annex.{annex}.coordination"  # Coordination request within annex
TOPIC_ANNEX_HEALTH = "annex.{annex}.health"              # Annex-wide health status
TOPIC_CROSS_ANNEX = "annex.cross.{source_annex}.{dest_annex}"  # Cross-annex routing via Postal

# Immigration events
TOPIC_AGENT_SPAWNED = "immigration.agent.spawned"
TOPIC_AGENT_COMPLETED = "immigration.agent.completed"

# Postal events
TOPIC_ESCALATION_CREATED = "postal.escalation.created"
TOPIC_APPROVAL_RESOLVED = "postal.approval.resolved"

# Memory events
TOPIC_PATTERN_DETECTED = "memory.pattern.detected"

# Street Sweeper events
TOPIC_HEALTH_CHECKED = "streetsweeper.health.checked"

# R&D events
TOPIC_EXPERIMENT_STARTED = "rnd.experiment.started"
TOPIC_EXPERIMENT_COMPLETED = "rnd.experiment.completed"

# Repair Shop events
TOPIC_CASE_OPENED = "repairshop.case.opened"
TOPIC_CASE_RESOLVED = "repairshop.case.resolved"

# Locksmith events
TOPIC_CREDENTIAL_ROTATED = "locksmith.credential.rotated"

# Museum events
TOPIC_ARTIFACT_ARCHIVED = "museum.artifact.archived"

# Port events
TOPIC_SHIPMENT_RECEIVED = "port.shipment.received"
TOPIC_SHIPMENT_DISPATCHED = "port.shipment.dispatched"

# Customs events
TOPIC_INSPECTION_COMPLETED = "customs.inspection.completed"

# Embassy events
TOPIC_REQUEST_SENT = "embassy.request.sent"
TOPIC_RESPONSE_RECEIVED = "embassy.response.received"


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Grid Pub/Sub")
    parser.add_argument("command", choices=["status", "publish", "listen"])
    parser.add_argument("--topic", "-t", help="Topic to publish/subscribe")
    parser.add_argument("--data", "-d", help="JSON data to publish")

    args = parser.parse_args()

    async def main():
        grid = get_grid(persist=True)

        if args.command == "status":
            print("Grid Status:")
            for key, value in grid.metrics().items():
                print(f"  {key}: {value}")

        elif args.command == "publish":
            if not args.topic or not args.data:
                print("Error: --topic and --data required")
                return
            data = json.loads(args.data)
            event = await publish(args.topic, data, source="cli")
            print(f"Published: {event.event_id} to {event.topic}")

        elif args.command == "listen":
            pattern = args.topic or "#"

            @subscribe(pattern)
            async def handler(event: GridEvent):
                print(f"[{event.timestamp.isoformat()}] {event.topic}: {event.data}")

            print(f"Listening on {pattern}... (Ctrl+C to stop)")
            await grid.start()

    asyncio.run(main())
