"""
Paradise Museum - Documentation, Maps & Artifacts

The Museum stores and curates documentation, generates city maps, and preserves artifacts.
Can be used standalone or as part of Paradise City.

Usage:
    from paradise_museum import Guide, Curator, Archivist

    guide = Guide()
    city_map = guide.city_map()

    curator = Curator()
    artifacts = curator.list()

    archivist = Archivist()
    archivist.preserve(artifact)
"""

from .guide import Guide
from .curator import Curator, Artifact
from .archivist import Archivist

__version__ = "0.1.0"
__all__ = [
    "Guide",
    "Curator",
    "Artifact",
    "Archivist",
]
