"""
Observability tracer for Paradise City.

Provides distributed tracing capabilities with spans, events, and attributes.
"""

import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Iterator


@dataclass
class Span:
    """Represents a single span in a distributed trace."""

    span_id: str
    trace_id: str
    parent_id: Optional[str]
    name: str
    start_time: float
    end_time: Optional[float] = None
    status: str = "ok"  # "ok" or "error"
    attributes: Dict[str, Any] = field(default_factory=dict)
    events: List[Dict[str, Any]] = field(default_factory=list)

    def end(self, status: str = "ok") -> None:
        """End the span with a final status."""
        self.end_time = time.time()
        self.status = status

    def add_event(self, name: str, attributes: Optional[Dict[str, Any]] = None) -> None:
        """Add an event to the span."""
        event = {
            "name": name,
            "timestamp": time.time(),
            "attributes": attributes or {}
        }
        self.events.append(event)

    def set_attribute(self, key: str, value: Any) -> None:
        """Set an attribute on the span."""
        self.attributes[key] = value

    def to_dict(self) -> Dict[str, Any]:
        """Convert span to dictionary representation."""
        return {
            "span_id": self.span_id,
            "trace_id": self.trace_id,
            "parent_id": self.parent_id,
            "name": self.name,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "status": self.status,
            "attributes": self.attributes,
            "events": self.events,
            "duration_ms": (self.end_time - self.start_time) * 1000 if self.end_time else None
        }


class Tracer:
    """Tracer for creating and managing distributed traces."""

    def __init__(self):
        self._spans: List[Span] = []
        self._current_trace_id: Optional[str] = None
        self._span_stack: List[str] = []  # Stack of active span IDs

    def start_trace(self) -> str:
        """Start a new trace and return its ID."""
        self._current_trace_id = str(uuid.uuid4())
        return self._current_trace_id

    @contextmanager
    def span(self, name: str, attributes: Optional[Dict[str, Any]] = None) -> Iterator[Span]:
        """
        Context manager for creating a span.

        Usage:
            with tracer.span("operation_name", {"key": "value"}) as span:
                # Do work
                span.add_event("checkpoint")
        """
        # Generate span ID
        span_id = str(uuid.uuid4())

        # Determine parent
        parent_id = self._span_stack[-1] if self._span_stack else None

        # Use current trace or start new one
        trace_id = self._current_trace_id or self.start_trace()

        # Create span
        span_obj = Span(
            span_id=span_id,
            trace_id=trace_id,
            parent_id=parent_id,
            name=name,
            start_time=time.time(),
            attributes=attributes or {}
        )

        # Push to stack
        self._span_stack.append(span_id)
        self._spans.append(span_obj)

        try:
            yield span_obj
            span_obj.end(status="ok")
        except Exception as e:
            span_obj.end(status="error")
            span_obj.set_attribute("error.type", type(e).__name__)
            span_obj.set_attribute("error.message", str(e))
            raise
        finally:
            # Pop from stack
            self._span_stack.pop()

    def get_spans(self, trace_id: Optional[str] = None) -> List[Span]:
        """
        Get all recorded spans, optionally filtered by trace_id.

        Args:
            trace_id: If provided, only return spans from this trace

        Returns:
            List of Span objects
        """
        if trace_id:
            return [s for s in self._spans if s.trace_id == trace_id]
        return self._spans.copy()

    def clear(self) -> None:
        """Clear all recorded spans and reset state."""
        self._spans.clear()
        self._current_trace_id = None
        self._span_stack.clear()


# Singleton instance
_tracer_instance: Optional[Tracer] = None


def get_tracer() -> Tracer:
    """Get the singleton tracer instance."""
    global _tracer_instance
    if _tracer_instance is None:
        _tracer_instance = Tracer()
    return _tracer_instance
