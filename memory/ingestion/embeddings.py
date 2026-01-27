"""
Embedding Generation for Memory v2

Uses Ollama with nomic-embed-text model (768 dimensions) for local-first embeddings.
Includes caching to avoid recomputation of embeddings.

Usage:
    from memory.ingestion.embeddings import embed, embed_batch, cosine_similarity

    # Single embedding
    vec = embed("hello world")
    print(f"Dimensions: {len(vec)}")  # 768

    # Batch embeddings
    vecs = embed_batch(["hello", "world", "test"])

    # Similarity
    sim = cosine_similarity(vec1, vec2)  # 0.0 to 1.0
"""

import hashlib
import json
import math
import sqlite3
from pathlib import Path
from typing import Optional

import requests

# Ollama endpoint for embeddings
OLLAMA_URL = "http://localhost:11434/api/embeddings"
EMBEDDING_MODEL = "nomic-embed-text"
EMBEDDING_DIMENSIONS = 768

# Cache location
CACHE_DIR = Path.home() / ".autonomous" / "paradise-city" / "memory"
CACHE_DB = CACHE_DIR / "embedding_cache.db"


class EmbeddingCache:
    """
    SQLite-backed cache for embeddings to avoid recomputation.

    Stores content hash -> embedding vector mapping.
    """

    def __init__(self, db_path: Optional[Path] = None):
        """Initialize the cache with SQLite backend."""
        self.db_path = db_path or CACHE_DB
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        """Create cache table if it doesn't exist."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS embedding_cache (
                    content_hash TEXT PRIMARY KEY,
                    embedding TEXT NOT NULL,
                    model TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_cache_model
                ON embedding_cache(model)
            """)
            conn.commit()

    def _hash_content(self, content: str) -> str:
        """Generate a hash for content."""
        return hashlib.sha256(content.encode()).hexdigest()[:32]

    def get(self, content: str, model: str = EMBEDDING_MODEL) -> Optional[list[float]]:
        """
        Get cached embedding for content.

        Args:
            content: The text content
            model: The embedding model used

        Returns:
            Embedding vector if cached, None otherwise
        """
        content_hash = self._hash_content(content)
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT embedding FROM embedding_cache WHERE content_hash = ? AND model = ?",
                (content_hash, model),
            )
            row = cursor.fetchone()
            if row:
                return json.loads(row[0])
        return None

    def set(
        self, content: str, embedding: list[float], model: str = EMBEDDING_MODEL
    ) -> None:
        """
        Cache an embedding for content.

        Args:
            content: The text content
            embedding: The embedding vector
            model: The embedding model used
        """
        content_hash = self._hash_content(content)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO embedding_cache (content_hash, embedding, model)
                VALUES (?, ?, ?)
                """,
                (content_hash, json.dumps(embedding), model),
            )
            conn.commit()

    def stats(self) -> dict:
        """Get cache statistics."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT COUNT(*) FROM embedding_cache")
            total = cursor.fetchone()[0]
            cursor = conn.execute(
                "SELECT model, COUNT(*) FROM embedding_cache GROUP BY model"
            )
            by_model = {row[0]: row[1] for row in cursor.fetchall()}
        return {"total_cached": total, "by_model": by_model}


# Global cache instance
_cache: Optional[EmbeddingCache] = None


def _get_cache() -> EmbeddingCache:
    """Get or create global cache instance."""
    global _cache
    if _cache is None:
        _cache = EmbeddingCache()
    return _cache


def embed(
    text: str,
    model: str = EMBEDDING_MODEL,
    use_cache: bool = True,
) -> list[float]:
    """
    Generate embedding for text using Ollama.

    Args:
        text: Text to embed
        model: Ollama embedding model (default: nomic-embed-text)
        use_cache: Whether to use embedding cache

    Returns:
        Embedding vector (768 dimensions for nomic-embed-text)

    Raises:
        ConnectionError: If Ollama is not running
        ValueError: If embedding generation fails
    """
    # Check cache first
    if use_cache:
        cache = _get_cache()
        cached = cache.get(text, model)
        if cached is not None:
            return cached

    # Request embedding from Ollama
    try:
        response = requests.post(
            OLLAMA_URL,
            json={"model": model, "prompt": text},
            timeout=30,
        )
        response.raise_for_status()
    except requests.exceptions.ConnectionError as e:
        raise ConnectionError(
            "Ollama not running. Start with: ollama serve"
        ) from e
    except requests.exceptions.Timeout as e:
        raise ConnectionError("Ollama embedding request timed out") from e

    data = response.json()
    if "embedding" not in data:
        raise ValueError(f"No embedding in response: {data}")

    embedding = data["embedding"]

    # Cache result
    if use_cache:
        cache = _get_cache()
        cache.set(text, embedding, model)

    return embedding


def embed_batch(
    texts: list[str],
    model: str = EMBEDDING_MODEL,
    use_cache: bool = True,
) -> list[list[float]]:
    """
    Generate embeddings for multiple texts.

    Note: Ollama doesn't have native batch embedding, so this calls
    embed() for each text. Caching makes repeated calls fast.

    Args:
        texts: List of texts to embed
        model: Ollama embedding model
        use_cache: Whether to use embedding cache

    Returns:
        List of embedding vectors
    """
    return [embed(text, model, use_cache) for text in texts]


def cosine_similarity(vec1: list[float], vec2: list[float]) -> float:
    """
    Calculate cosine similarity between two vectors.

    Args:
        vec1: First embedding vector
        vec2: Second embedding vector

    Returns:
        Cosine similarity (0.0 to 1.0 for normalized embeddings)
    """
    if len(vec1) != len(vec2):
        raise ValueError(
            f"Vector dimensions must match: {len(vec1)} vs {len(vec2)}"
        )

    # Calculate dot product and magnitudes
    dot_product = sum(a * b for a, b in zip(vec1, vec2))
    magnitude1 = math.sqrt(sum(a * a for a in vec1))
    magnitude2 = math.sqrt(sum(b * b for b in vec2))

    if magnitude1 == 0 or magnitude2 == 0:
        return 0.0

    return dot_product / (magnitude1 * magnitude2)


def normalize(vec: list[float]) -> list[float]:
    """
    Normalize a vector to unit length.

    Args:
        vec: Input vector

    Returns:
        Unit vector (magnitude = 1)
    """
    magnitude = math.sqrt(sum(v * v for v in vec))
    if magnitude == 0:
        return vec
    return [v / magnitude for v in vec]
