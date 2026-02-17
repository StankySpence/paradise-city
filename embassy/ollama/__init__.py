"""Ollama Embassy - Local AI model interface."""

from .adapter import MODEL_CATALOG, Complexity, OllamaAdapter, TaskType

__all__ = ["OllamaAdapter", "TaskType", "Complexity", "MODEL_CATALOG"]
