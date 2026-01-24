"""Ollama Embassy - Local AI model interface."""

from .adapter import OllamaAdapter, TaskType, Complexity, MODEL_CATALOG

__all__ = ["OllamaAdapter", "TaskType", "Complexity", "MODEL_CATALOG"]
