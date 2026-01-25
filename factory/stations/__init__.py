"""Factory station workers.

Station workers are specialized processors that handle tickets
assigned to their station type. Each worker:
- Claims tickets from the active queue
- Processes them according to station specialty
- Reports results and releases tickets

Station types (factory terminology):
- builder: Main implementation work
- researcher: Research and discovery
- coordinator: Planning and coordination
- verifier: Testing and verification
- prep_worker: Setup and configuration
- dispatcher: Review and release
"""

from .base import StationWorker, WorkResult
from .builder import BuilderWorker

__all__ = [
    "StationWorker",
    "WorkResult",
    "BuilderWorker",
]
