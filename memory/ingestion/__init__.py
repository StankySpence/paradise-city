"""
Memory Ingestion Module - Paradise City Memory v2

Smart ingestion with embedding-based deduplication and similarity scoring.

Usage:
    from memory.ingestion import SmartIngester, IngestAction, embed, cosine_similarity

Components:
    - embed: Generate embeddings via Ollama nomic-embed-text
    - embed_batch: Batch embedding generation
    - cosine_similarity: Calculate similarity between embeddings
    - IngestAction: Enum for ingestion decisions (CREATE, UPDATE, REINFORCE)
    - SmartIngester: Main ingestion class with Prediction Error Gating

Thresholds:
    - similarity > 0.92: REINFORCE (boost existing memory)
    - similarity > 0.75: UPDATE (merge into existing)
    - similarity < 0.75: CREATE (new memory)
"""

from memory.ingestion.embeddings import (
    EmbeddingCache,
    cosine_similarity,
    embed,
    embed_batch,
)
from memory.ingestion.smart_ingest import (
    IngestAction,
    SmartIngester,
)

__all__ = [
    "embed",
    "embed_batch",
    "cosine_similarity",
    "EmbeddingCache",
    "IngestAction",
    "SmartIngester",
]
