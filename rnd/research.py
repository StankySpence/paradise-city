#!/usr/bin/env python3
"""
Paradise City Library - Research Workflow Manager

The Library handles research workflows: question intake -> research -> notes -> synthesis.
It's where agents go to learn before implementing.

USAGE:
    # As library
    from rnd.research import Library, ResearchStatus, ResearchProject

    lib = Library()
    project_id = lib.question("best practices for credential management")
    notes = lib.research(project_id)
    lib.add_note(project_id, "docs.python.org", "keyring module recommended...")
    synthesis = lib.synthesize(project_id)

    # CLI
    python library.py question "best practices for credential management"
    python library.py research --project PROJ-001
    python library.py note --project PROJ-001 --source "docs.python.org" --content "..."
    python library.py synthesize --project PROJ-001
    python library.py search "authentication"
    python library.py active
    python library.py get --project PROJ-001
    python library.py archive --project PROJ-001
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# =============================================================================
# Lazy Governor and WorkRegistry integration (graceful degradation if unavailable)
# =============================================================================
_governor = None
_work_registry = None


def get_governor():
    """Get Governor instance (lazy load, returns None if unavailable)."""
    global _governor
    if _governor is None:
        try:
            sys.path.insert(0, str(Path(__file__).parent.parent))
            from controltower.governor import get_governor as _get_gov

            _governor = _get_gov()
        except ImportError:
            _governor = None
    return _governor


def get_work_registry():
    """Get WorkRegistry instance (lazy load, returns None if unavailable)."""
    global _work_registry
    if _work_registry is None:
        try:
            sys.path.insert(0, str(Path(__file__).parent.parent))
            from controltower.registry import get_registry

            _work_registry = get_registry()
        except ImportError:
            _work_registry = None
    return _work_registry


class ResearchStatus(Enum):
    """Status of a research project."""

    QUESTION = "question"
    RESEARCHING = "researching"
    NOTES = "notes"
    SYNTHESIS = "synthesis"
    COMPLETE = "complete"


@dataclass
class ResearchProject:
    """A research project tracking questions through synthesis."""

    id: str
    question: str
    status: ResearchStatus
    notes: List[dict]  # [{source, content, timestamp}]
    synthesis: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime] = None
    context: dict = field(default_factory=dict)  # Additional context for the question
    sources_requested: List[str] = field(default_factory=list)  # Sources to research

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "id": self.id,
            "question": self.question,
            "status": self.status.value,
            "notes": self.notes,
            "synthesis": self.synthesis,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "context": self.context,
            "sources_requested": self.sources_requested,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ResearchProject":
        """Create from dictionary."""
        return cls(
            id=data["id"],
            question=data["question"],
            status=ResearchStatus(data["status"]),
            notes=data.get("notes", []),
            synthesis=data.get("synthesis"),
            created_at=datetime.fromisoformat(data["created_at"]),
            completed_at=(
                datetime.fromisoformat(data["completed_at"]) if data.get("completed_at") else None
            ),
            context=data.get("context", {}),
            sources_requested=data.get("sources_requested", []),
        )


class Library:
    """
    Paradise City Library - Research Workflow Manager.

    Manages research projects from question through synthesis,
    coordinating with other buildings via Postal.
    """

    DEFAULT_LIBRARY_DIR = Path.home() / ".autonomous" / "paradise-city" / "library"

    def __init__(self, library_dir: Optional[Path] = None):
        """
        Initialize the Library.

        Args:
            library_dir: Base directory for library data.
                        Defaults to ~/.autonomous/paradise-city/library/
        """
        self.library_dir = Path(library_dir) if library_dir else self.DEFAULT_LIBRARY_DIR
        self._ensure_directories()

        # Caching for LLM results
        self._cache: Dict[str, Tuple[dict, float]] = {}  # {cache_key: (result, timestamp)}
        self._cache_ttl: float = 300.0  # 5 minutes default TTL

    def _ensure_directories(self) -> None:
        """Create required directories if they don't exist."""
        dirs = [
            self.library_dir / "questions",
            self.library_dir / "research",
            self.library_dir / "notes",
            self.library_dir / "synthesis",
            self.library_dir / "archive",
            self.library_dir / "config",
        ]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)

    def _generate_project_id(self) -> str:
        """Generate a unique project ID."""
        now = datetime.now(timezone.utc)
        suffix = uuid.uuid4().hex[:8].upper()
        return f"PROJ-{now.strftime('%Y%m%d')}-{suffix}"

    def _get_project_path(self, project_id: str, location: str) -> Path:
        """Get the path to a project file in a specific location."""
        return self.library_dir / location / f"{project_id}.json"

    def _find_project_file(self, project_id: str) -> Optional[Path]:
        """Find the file for a project across all directories."""
        for location in ["questions", "research", "notes", "synthesis", "archive"]:
            path = self._get_project_path(project_id, location)
            if path.exists():
                return path
        return None

    def _load_project(self, project_id: str) -> Optional[ResearchProject]:
        """Load a project from disk."""
        path = self._find_project_file(project_id)
        if path is None:
            return None
        data = json.loads(path.read_text())
        return ResearchProject.from_dict(data)

    def _save_project(self, project: ResearchProject) -> None:
        """Save a project to the appropriate directory based on status."""
        status_to_dir = {
            ResearchStatus.QUESTION: "questions",
            ResearchStatus.RESEARCHING: "research",
            ResearchStatus.NOTES: "notes",
            ResearchStatus.SYNTHESIS: "synthesis",
            ResearchStatus.COMPLETE: "synthesis",  # Keep completed in synthesis
        }

        target_dir = status_to_dir[project.status]
        target_path = self._get_project_path(project.id, target_dir)

        # Remove from old location if it exists elsewhere
        old_path = self._find_project_file(project.id)
        if old_path and old_path != target_path:
            old_path.unlink()

        # Atomic write
        tmp_path = target_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(project.to_dict(), indent=2))
        tmp_path.rename(target_path)

    def question(self, query: str, context: Optional[dict] = None) -> str:
        """
        Create a research question.

        Args:
            query: The research question
            context: Optional context for the question (domain, urgency, etc.)

        Returns:
            project_id: Unique ID for tracking
        """
        project_id = self._generate_project_id()

        project = ResearchProject(
            id=project_id,
            question=query,
            status=ResearchStatus.QUESTION,
            notes=[],
            synthesis=None,
            created_at=datetime.now(timezone.utc),
            context=context or {},
        )

        self._save_project(project)
        return project_id

    def research(self, project_id: str, sources: Optional[list[str]] = None) -> list[dict]:
        """
        Execute research, gather notes from sources.

        Integrates with /research skill when available.
        Now with Governor cost tracking for budget management.

        Args:
            project_id: The project to research
            sources: Optional list of sources to research

        Returns:
            List of notes gathered (empty if just starting)

        Raises:
            ValueError: If project not found
        """
        project = self._load_project(project_id)
        if project is None:
            raise ValueError(f"Project not found: {project_id}")

        if project.status == ResearchStatus.COMPLETE:
            raise ValueError(f"Project {project_id} is already complete")

        # Governor integration: request spawn approval
        estimated_cost = 0.10  # Base research cost estimate
        gov = get_governor()
        registry = get_work_registry()

        if gov is not None:
            approved, msg = gov.request_spawn("library", estimated_cost, "researcher")
            if not approved:
                # Log but don't block - graceful degradation
                print(f"Governor: {msg}", file=sys.stderr)

        # Register work if registry available
        if registry is not None:
            registry.register_work(
                building="library",
                work_id=project_id,
                topics=["research", project.question[:50]],
                estimated_cost=estimated_cost,
                description=f"Research: {project.question[:100]}",
            )

        # Update status and sources
        project.status = ResearchStatus.RESEARCHING
        if sources:
            project.sources_requested = list(set(project.sources_requested + sources))

        self._save_project(project)

        # Try to invoke /research skill integration
        gathered_notes = self._invoke_research_skill(project)

        # Record actual spend with Governor
        actual_cost = 0.05  # Placeholder - would be actual API cost
        if gov is not None and gathered_notes:
            gov.record_spend("library", actual_cost, f"Research for {project_id}")

        # Complete work registration
        if registry is not None:
            registry.complete_work(project_id)

        return gathered_notes or project.notes

    def _has_mcp_tools(self) -> bool:
        """Check if MCP research tools (Perplexity, Nia, Firecrawl) are available."""
        if os.environ.get("LIBRARY_MCP_RESEARCH") == "1":
            return True
        try:
            # Optional: try importing MCP research integration if present
            import importlib.util

            for name in ("perplexity", "nia", "firecrawl"):
                if importlib.util.find_spec(name) is not None:
                    return True
        except Exception:
            pass
        return False

    def _research_via_mcp(self, project: ResearchProject, depth: str = "standard") -> list[dict]:
        """Execute research via MCP tools or Port client AI. Returns list of note dicts."""
        # Test mock path
        if os.environ.get("LIBRARY_MCP_MOCK_NOTES") == "1":
            note = {
                "source": "mcp-mock",
                "content": f"MCP research placeholder for: {project.question}",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            return [note]

        # MCP tools available (Perplexity/Nia/Firecrawl)
        if self._has_mcp_tools():
            return []  # Would call actual MCP tools here

        # Fallback: use Port client for AI-assisted research
        try:
            import asyncio

            sys.path.insert(0, str(Path(__file__).parent.parent))
            from port.client import complete

            prompt = (
                f"Research the following question and provide key findings:\n\n"
                f"Question: {project.question}\n\n"
                f"Context: {json.dumps(project.context, default=str)}\n\n"
                f"Provide factual, actionable findings with clear recommendations."
            )

            loop = asyncio.new_event_loop()
            try:
                response = loop.run_until_complete(complete(prompt, tier="fast", max_tokens=1024))
                note = {
                    "source": f"port-ai ({response.model})",
                    "content": response.content,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                return [note]
            finally:
                loop.close()
        except Exception:
            return []

    def _add_research_note(self, project_id: str, source: str, content: str) -> dict:
        """Internal helper to add a research note (e.g. from MCP results). Delegates to add_note."""
        return self.add_note(project_id, source, content)

    def _has_llm_access(self) -> bool:
        """Check if LLM access (Customs router) is available for synthesis."""
        try:
            from customs.router import ModelRouter

            r = ModelRouter(prefer_local=True)
            providers = r.get_available_providers()
            return len(providers) > 0
        except Exception:
            return False

    def _llm_synthesize(self, project_id: str) -> str:
        """Synthesize project notes using Customs LLM. Falls back to _generate_synthesis if unavailable."""
        project = self._load_project(project_id)
        if project is None or not project.notes:
            raise ValueError(f"Project {project_id} not found or has no notes")
        try:
            from customs.router import ModelRouter

            r = ModelRouter(prefer_local=True)
            prompt = (
                f"Synthesize these research notes into a concise summary.\n\n"
                f"Question: {project.question}\n\n"
                f"Notes:\n"
            )
            for i, n in enumerate(project.notes, 1):
                prompt += f"\n--- Source {i}: {n['source']} ---\n{n['content']}\n"
            prompt += "\nProvide a clear summary with key findings and actionable insights."
            out = r.execute(prompt, sensitivity="internal")
            return out.strip() if isinstance(out, str) else str(out).strip()
        except Exception:
            return self._generate_synthesis(project)

    def _invoke_research_skill(self, project: ResearchProject) -> Optional[list[dict]]:
        """
        Attempt to invoke external research tooling.

        Uses _has_mcp_tools / _research_via_mcp when available.
        Returns gathered notes if successful, None otherwise.
        """
        if not self._has_mcp_tools():
            return None
        notes = self._research_via_mcp(project, "standard")
        if not notes:
            return None
        for n in notes:
            self._add_research_note(project.id, n["source"], n["content"])
        return notes

    def add_note(self, project_id: str, source: str, content: str) -> dict:
        """
        Add a research note.

        Args:
            project_id: The project to add note to
            source: Source of the note (URL, document, etc.)
            content: The note content

        Returns:
            The created note dict

        Raises:
            ValueError: If project not found
        """
        project = self._load_project(project_id)
        if project is None:
            raise ValueError(f"Project not found: {project_id}")

        if project.status == ResearchStatus.COMPLETE:
            raise ValueError(f"Project {project_id} is already complete")

        note = {
            "source": source,
            "content": content,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        project.notes.append(note)

        # Update status to notes if we have any
        if project.status in [ResearchStatus.QUESTION, ResearchStatus.RESEARCHING]:
            project.status = ResearchStatus.NOTES

        self._save_project(project)
        return note

    def synthesize(self, project_id: str, manual_synthesis: Optional[str] = None) -> str:
        """
        Synthesize notes into conclusion.

        Now with Governor cost tracking for budget management.

        Args:
            project_id: The project to synthesize
            manual_synthesis: Optional manual synthesis text (otherwise auto-generated)

        Returns:
            The synthesis text

        Raises:
            ValueError: If project not found or has no notes
        """
        project = self._load_project(project_id)
        if project is None:
            raise ValueError(f"Project not found: {project_id}")

        if not project.notes:
            raise ValueError(f"Project {project_id} has no notes to synthesize")

        # Governor integration: request spawn for synthesis work
        # LLM synthesis costs more than manual/fallback
        uses_llm = not manual_synthesis and self._has_llm_access()
        estimated_cost = 0.15 if uses_llm else 0.0
        gov = get_governor()
        registry = get_work_registry()

        if gov is not None and estimated_cost > 0:
            approved, msg = gov.request_spawn("library", estimated_cost, "synthesizer")
            if not approved:
                print(f"Governor: {msg}", file=sys.stderr)

        # Register synthesis work
        synthesis_work_id = f"{project_id}-synthesis"
        if registry is not None:
            registry.register_work(
                building="library",
                work_id=synthesis_work_id,
                topics=["synthesis", project.question[:50]],
                estimated_cost=estimated_cost,
                description=f"Synthesis for {project_id}",
            )

        if manual_synthesis:
            synthesis = manual_synthesis
        elif uses_llm:
            synthesis = self._llm_synthesize(project_id)
        else:
            synthesis = self._generate_synthesis(project)

        project.synthesis = synthesis
        project.status = ResearchStatus.SYNTHESIS

        self._save_project(project)

        # Record spend with Governor
        actual_cost = 0.10 if uses_llm else 0.0
        if gov is not None and actual_cost > 0:
            gov.record_spend("library", actual_cost, f"Synthesis for {project_id}")

        # Complete work registration
        if registry is not None:
            registry.complete_work(synthesis_work_id)

        # Notify Factory that research is complete
        self._on_synthesis_complete(project)

        return synthesis

    def _generate_synthesis(self, project: ResearchProject) -> str:
        """
        Generate a synthesis from project notes.

        This is a simple concatenation - in full integration,
        this would use an LLM to synthesize insights.
        """
        lines = [
            f"# Research Synthesis: {project.question}",
            "",
            f"**Project ID:** {project.id}",
            f"**Created:** {project.created_at.isoformat()}",
            f"**Notes gathered:** {len(project.notes)}",
            "",
            "## Key Findings",
            "",
        ]

        for i, note in enumerate(project.notes, 1):
            lines.append(f"### Source {i}: {note['source']}")
            lines.append("")
            lines.append(note["content"])
            lines.append("")

        lines.extend(
            [
                "## Summary",
                "",
                f"Research gathered {len(project.notes)} source(s) addressing: {project.question}",
                "",
                "Review the findings above for actionable insights.",
            ]
        )

        return "\n".join(lines)

    def _research_via_port(self, question: str, tier: str = "fast") -> str:
        """
        Execute research via Port client with tiered model selection.

        Args:
            question: Research question to analyze
            tier: Model tier ("fast", "balanced", "powerful")

        Returns:
            LLM response text, or stub response if Port unavailable
        """
        try:
            # Lazy import to avoid circular dependencies
            import asyncio

            sys.path.insert(0, str(Path(__file__).parent.parent))
            from port.client import PortClient

            client = PortClient()

            # Run async complete in sync context
            loop = asyncio.new_event_loop()
            try:
                response = loop.run_until_complete(
                    client.complete(
                        prompt=question,
                        tier=tier,
                        max_tokens=1024,
                    )
                )
                return response.get("content", "") if isinstance(response, dict) else str(response)
            finally:
                loop.close()

        except ImportError:
            return f"[Port unavailable] Research question: {question}"
        except Exception as e:
            return f"[LLM error: {e}] Research question: {question}"

    def _get_cache_key(self, path: str, question: str) -> str:
        """Generate cache key for codebase research."""
        return f"{path}::{question}"

    def _get_cached_result(self, cache_key: str) -> Optional[dict]:
        """Get cached result if still valid (within TTL)."""
        if cache_key in self._cache:
            result, timestamp = self._cache[cache_key]
            if time.time() - timestamp < self._cache_ttl:
                return result
            # Expired - remove
            del self._cache[cache_key]
        return None

    def _cache_result(self, cache_key: str, result: dict) -> None:
        """Cache a result with current timestamp."""
        self._cache[cache_key] = (result, time.time())

    def research_codebase(
        self,
        path: str,
        question: str,
        tier: str = "balanced",
    ) -> dict:
        """
        Research a codebase by combining file reading with LLM analysis.

        Workflow:
        1. Read relevant files from the path
        2. Summarize file contents
        3. Send to LLM for analysis at specified tier
        4. Return analysis with sources, tier used, and cache status

        Args:
            path: Path to codebase directory or file
            question: Research question about the codebase
            tier: Model tier for analysis ("fast", "balanced", "powerful")
                  - "fast": Quick summaries
                  - "balanced": Standard analysis (default)
                  - "powerful": Deep synthesis

        Returns:
            Dict with keys:
                - answer: LLM analysis result
                - sources: List of file paths analyzed
                - tier_used: Model tier used
                - cached: Whether result was from cache
        """
        # Check cache first
        cache_key = self._get_cache_key(path, question)
        cached = self._get_cached_result(cache_key)
        if cached:
            cached["cached"] = True
            return cached

        # Read files from path
        sources: List[str] = []
        file_contents: List[str] = []

        path_obj = Path(path)
        if path_obj.is_file():
            sources.append(str(path_obj))
            try:
                file_contents.append(f"File: {path_obj}\n{path_obj.read_text()[:2000]}")
            except Exception as e:
                file_contents.append(f"File: {path_obj}\n[Error reading: {e}]")
        elif path_obj.is_dir():
            # Read Python files (limit to avoid token overflow)
            for py_file in list(path_obj.rglob("*.py"))[:10]:
                sources.append(str(py_file))
                try:
                    content = py_file.read_text()[:2000]
                    file_contents.append(f"File: {py_file}\n{content}")
                except Exception as e:
                    file_contents.append(f"File: {py_file}\n[Error reading: {e}]")
        else:
            # Path doesn't exist
            return {
                "answer": f"Path not found: {path}",
                "sources": [],
                "tier_used": tier,
                "cached": False,
            }

        # Summarize files
        summary = "\n\n".join(file_contents) if file_contents else "[No files found]"

        # Build prompt for LLM
        prompt = f"""Research Question: {question}

Codebase Analysis:
{summary}

Please analyze the codebase and answer the research question with specific references to the code."""

        # Send to LLM
        answer = self._research_via_port(prompt, tier=tier)

        # Build result
        result = {
            "answer": answer,
            "sources": sources,
            "tier_used": tier,
            "cached": False,
        }

        # Cache the result
        self._cache_result(cache_key, result)

        return result

    def _on_synthesis_complete(self, project: ResearchProject) -> Optional[str]:
        """
        Handle synthesis completion by creating a Postal handoff.

        Args:
            project: The completed research project

        Returns:
            Handoff ID if created, None if postal not available
        """
        try:
            # Import postal service - add project root to path
            project_root = Path(__file__).parent.parent
            if str(project_root) not in sys.path:
                sys.path.insert(0, str(project_root))
            from postal import PostalService

            postal = PostalService()

            payload = {
                "project_id": project.id,
                "question": project.question,
                "notes_count": len(project.notes),
                "synthesis": project.synthesis,
                "sources": [n["source"] for n in project.notes],
                "context": project.context,
            }

            context = {
                "source": "library",
                "reason": "synthesis_complete",
                "status": project.status.value,
            }

            # Determine destination based on context
            destination = project.context.get("destination", "factory")

            handoff_id = postal.send(
                source="library",
                destination=destination,
                work_item_id=project.id,
                payload=payload,
                context=context,
                priority=project.context.get("priority", "normal"),
            )

            return handoff_id

        except ImportError:
            return None
        except Exception as e:
            print(f"Warning: Failed to create handoff: {e}", file=sys.stderr)
            return None

    def complete(self, project_id: str) -> ResearchProject:
        """
        Mark a project as complete.

        Args:
            project_id: The project to complete

        Returns:
            The updated project

        Raises:
            ValueError: If project not found or not synthesized
        """
        project = self._load_project(project_id)
        if project is None:
            raise ValueError(f"Project not found: {project_id}")

        if project.status not in [ResearchStatus.SYNTHESIS, ResearchStatus.NOTES]:
            raise ValueError(f"Project {project_id} must be synthesized before completing")

        project.status = ResearchStatus.COMPLETE
        project.completed_at = datetime.now(timezone.utc)

        self._save_project(project)
        return project

    def get(self, project_id: str) -> Optional[ResearchProject]:
        """
        Get research project.

        Args:
            project_id: The project to retrieve

        Returns:
            The research project or None if not found
        """
        return self._load_project(project_id)

    def search_notes(self, query: str) -> list[dict]:
        """
        Search across all notes.

        Args:
            query: Search term (case-insensitive substring match)

        Returns:
            List of matching notes with project context
        """
        results = []
        query_lower = query.lower()

        # Search all projects in all directories
        for location in ["questions", "research", "notes", "synthesis", "archive"]:
            dir_path = self.library_dir / location
            if not dir_path.exists():
                continue

            for path in dir_path.glob("*.json"):
                try:
                    data = json.loads(path.read_text())
                    project = ResearchProject.from_dict(data)

                    # Search in question
                    if query_lower in project.question.lower():
                        results.append(
                            {
                                "project_id": project.id,
                                "question": project.question,
                                "match_type": "question",
                                "content": project.question,
                                "status": project.status.value,
                            }
                        )

                    # Search in notes
                    for note in project.notes:
                        if (
                            query_lower in note["content"].lower()
                            or query_lower in note["source"].lower()
                        ):
                            results.append(
                                {
                                    "project_id": project.id,
                                    "question": project.question,
                                    "match_type": "note",
                                    "source": note["source"],
                                    "content": note["content"][:200]
                                    + ("..." if len(note["content"]) > 200 else ""),
                                    "status": project.status.value,
                                }
                            )

                    # Search in synthesis
                    if project.synthesis and query_lower in project.synthesis.lower():
                        results.append(
                            {
                                "project_id": project.id,
                                "question": project.question,
                                "match_type": "synthesis",
                                "content": project.synthesis[:200]
                                + ("..." if len(project.synthesis) > 200 else ""),
                                "status": project.status.value,
                            }
                        )

                except (json.JSONDecodeError, KeyError) as e:
                    print(f"Warning: Could not load project {path}: {e}", file=sys.stderr)

        return results

    def search(self, query: str) -> list[dict]:
        """
        Search across all research artifacts.

        Alias for search_notes() - searches questions, notes, and syntheses.

        Args:
            query: Search term (case-insensitive substring match)

        Returns:
            List of matching results with project context
        """
        return self.search_notes(query)

    def active(self) -> list[ResearchProject]:
        """
        List active research projects.

        Returns:
            List of projects not yet complete or archived
        """
        projects = []

        for location in ["questions", "research", "notes", "synthesis"]:
            dir_path = self.library_dir / location
            if not dir_path.exists():
                continue

            for path in dir_path.glob("*.json"):
                try:
                    data = json.loads(path.read_text())
                    project = ResearchProject.from_dict(data)
                    if project.status != ResearchStatus.COMPLETE:
                        projects.append(project)
                except (json.JSONDecodeError, KeyError) as e:
                    print(f"Warning: Could not load project {path}: {e}", file=sys.stderr)

        # Sort by created_at (newest first)
        projects.sort(key=lambda p: p.created_at, reverse=True)
        return projects

    def archive(self, project_id: str) -> None:
        """
        Archive completed research.

        Args:
            project_id: The project to archive

        Raises:
            ValueError: If project not found
        """
        project = self._load_project(project_id)
        if project is None:
            raise ValueError(f"Project not found: {project_id}")

        # Move to archive
        old_path = self._find_project_file(project_id)
        archive_path = self.library_dir / "archive" / f"{project_id}.json"

        # Update completion time if not set
        if project.completed_at is None:
            project.completed_at = datetime.now(timezone.utc)

        project.status = ResearchStatus.COMPLETE

        # Write to archive
        tmp_path = archive_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(project.to_dict(), indent=2))
        tmp_path.rename(archive_path)

        # Remove old file
        if old_path and old_path != archive_path:
            old_path.unlink()


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Paradise City Library - Research Workflow Manager",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s question "best practices for credential management"
  %(prog)s research --project PROJ-20260123-A1B2C3D4
  %(prog)s note --project PROJ-001 --source "docs.python.org" --content "keyring is recommended"
  %(prog)s synthesize --project PROJ-001
  %(prog)s search "authentication"
  %(prog)s active
  %(prog)s get --project PROJ-001
  %(prog)s archive --project PROJ-001
        """,
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # question command
    question_parser = subparsers.add_parser("question", help="Create a research question")
    question_parser.add_argument("query", help="The research question")
    question_parser.add_argument("--context", help="JSON context dict")

    # research command
    research_parser = subparsers.add_parser("research", help="Start/continue research")
    research_parser.add_argument("--project", "-p", required=True, help="Project ID")
    research_parser.add_argument("--sources", "-s", nargs="*", help="Sources to research")

    # note command
    note_parser = subparsers.add_parser("note", help="Add a research note")
    note_parser.add_argument("--project", "-p", required=True, help="Project ID")
    note_parser.add_argument("--source", "-s", required=True, help="Source of the note")
    note_parser.add_argument("--content", "-c", required=True, help="Note content")

    # synthesize command
    synthesize_parser = subparsers.add_parser("synthesize", help="Synthesize research")
    synthesize_parser.add_argument("--project", "-p", required=True, help="Project ID")
    synthesize_parser.add_argument("--text", "-t", help="Manual synthesis text")

    # complete command
    complete_parser = subparsers.add_parser("complete", help="Mark project complete")
    complete_parser.add_argument("--project", "-p", required=True, help="Project ID")

    # search command
    search_parser = subparsers.add_parser("search", help="Search notes")
    search_parser.add_argument("query", help="Search term")

    # active command
    subparsers.add_parser("active", help="List active projects")

    # get command
    get_parser = subparsers.add_parser("get", help="Get project details")
    get_parser.add_argument("--project", "-p", required=True, help="Project ID")

    # archive command
    archive_parser = subparsers.add_parser("archive", help="Archive a project")
    archive_parser.add_argument("--project", "-p", required=True, help="Project ID")

    args = parser.parse_args()
    library = Library()

    try:
        if args.command == "question":
            context = json.loads(args.context) if args.context else None
            project_id = library.question(args.query, context)
            print(f"Created research project: {project_id}")
            print(f"  Question: {args.query}")

        elif args.command == "research":
            notes = library.research(args.project, args.sources)
            print(f"Research started for {args.project}")
            if notes:
                print(f"  Notes gathered: {len(notes)}")
                for i, note in enumerate(notes, 1):
                    print(f"    {i}. {note['source']}: {note['content'][:50]}...")
            else:
                print("  No notes yet - add notes manually or wait for /research skill")

        elif args.command == "note":
            note = library.add_note(args.project, args.source, args.content)
            print(f"Note added to {args.project}")
            print(f"  Source: {args.source}")
            print(f"  Content: {args.content[:100]}{'...' if len(args.content) > 100 else ''}")

        elif args.command == "synthesize":
            synthesis = library.synthesize(args.project, args.text)
            print(f"Synthesis complete for {args.project}")
            print("-" * 40)
            print(synthesis)

        elif args.command == "complete":
            project = library.complete(args.project)
            print(f"Project {args.project} marked complete")
            print(f"  Completed at: {project.completed_at.isoformat()}")

        elif args.command == "search":
            results = library.search_notes(args.query)
            if results:
                print(f"Found {len(results)} match(es) for '{args.query}':")
                print("-" * 40)
                for r in results:
                    print(f"  [{r['status']}] {r['project_id']}: {r['question'][:50]}...")
                    print(f"    Match in: {r['match_type']}")
                    if r["match_type"] == "note":
                        print(f"    Source: {r['source']}")
                    print(f"    Content: {r['content'][:80]}...")
                    print()
            else:
                print(f"No matches found for '{args.query}'")

        elif args.command == "active":
            projects = library.active()
            if projects:
                print(f"Active projects ({len(projects)}):")
                print("-" * 60)
                for p in projects:
                    notes_count = len(p.notes)
                    print(f"  {p.id} [{p.status.value}]")
                    print(f"    Question: {p.question[:50]}{'...' if len(p.question) > 50 else ''}")
                    print(
                        f"    Notes: {notes_count}, Created: {p.created_at.strftime('%Y-%m-%d %H:%M')}"
                    )
                    print()
            else:
                print("No active projects")

        elif args.command == "get":
            project = library.get(args.project)
            if project:
                print(json.dumps(project.to_dict(), indent=2))
            else:
                print(f"Project not found: {args.project}", file=sys.stderr)
                sys.exit(1)

        elif args.command == "archive":
            library.archive(args.project)
            print(f"Project {args.project} archived")

    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
