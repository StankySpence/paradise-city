#!/usr/bin/env python3
"""
Governor Rejection Handler

Gap 5.1: When Governor blocks a spawn, this handler provides alternatives:
1. Check if Ollama (free tier) can handle the task
2. If yes, auto-route to Ollama
3. If no, create human decision point

USAGE:
    from core.rejection_handler import GovernorRejectionHandler, RejectionResolution

    handler = GovernorRejectionHandler()
    resolution = handler.handle_rejection(
        building="factory",
        agent_type="worker",
        estimated_cost=0.50,
        rejection_reason="Insufficient budget",
        task_description="Implement auth feature"
    )

    if resolution.fallback_available:
        # Use Ollama instead
        spawn_with_ollama(resolution.fallback_model, resolution.fallback_tier)
    else:
        # Needs human intervention
        notify_human(resolution.human_decision_needed)
"""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional


class ResolutionType(Enum):
    """How the rejection was resolved."""

    OLLAMA_FALLBACK = "ollama_fallback"  # Can use free Ollama model
    QUEUED = "queued"  # Queued for later when budget available
    HUMAN_DECISION = "human_decision"  # Needs human to approve/deny
    DENIED = "denied"  # Cannot proceed, no fallback


@dataclass
class RejectionResolution:
    """Result of handling a Governor rejection."""

    resolution_type: ResolutionType
    original_rejection: str
    fallback_available: bool = False
    fallback_model: Optional[str] = None
    fallback_tier: str = "fast"  # Default to fast tier for Ollama
    human_decision_needed: bool = False
    queued_position: Optional[int] = None
    message: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "resolution_type": self.resolution_type.value,
            "original_rejection": self.original_rejection,
            "fallback_available": self.fallback_available,
            "fallback_model": self.fallback_model,
            "fallback_tier": self.fallback_tier,
            "human_decision_needed": self.human_decision_needed,
            "queued_position": self.queued_position,
            "message": self.message,
            "timestamp": self.timestamp.isoformat(),
        }


# Task complexity mapping - which tasks can use Ollama
OLLAMA_CAPABLE_TASKS = {
    # Task type -> can_use_ollama, recommended_model
    "formatting": (True, "llama3.2:3b"),
    "syntax_fix": (True, "deepseek-r1:1.5b"),
    "simple_query": (True, "llama3.2:3b"),
    "code_review_simple": (True, "codellama:7b"),
    "reasoning": (True, "nemotron-3-nano"),
    "code_generation": (True, "codellama:7b"),
    "complex_reasoning": (True, "nemotron-3-nano"),
    "multi_file_refactor": (False, None),  # Needs Claude
    "architecture_design": (False, None),  # Needs Claude
    "human_facing_output": (False, None),  # Needs powerful tier
}

# Default Ollama model for unknown tasks
DEFAULT_OLLAMA_MODEL = "llama3.2:3b"


class GovernorRejectionHandler:
    """
    Handles Governor spawn rejections with fallback strategies.
    """

    def __init__(
        self,
        queue_dir: Optional[Path] = None,
        logger: Optional[logging.Logger] = None,
    ):
        self.queue_dir = (
            queue_dir or Path.home() / ".autonomous" / "paradise-city" / "governor" / "queue"
        )
        self.logger = logger or logging.getLogger("paradise.rejection_handler")
        self.queue_dir.mkdir(parents=True, exist_ok=True)

    def handle_rejection(
        self,
        building: str,
        agent_type: str,
        estimated_cost: float,
        rejection_reason: str,
        task_description: str = "",
        task_type: Optional[str] = None,
        force_human: bool = False,
    ) -> RejectionResolution:
        """
        Handle a Governor spawn rejection.

        Args:
            building: Building that was rejected
            agent_type: Type of agent requested
            estimated_cost: Estimated cost that triggered rejection
            rejection_reason: Why Governor rejected
            task_description: Description of the task (helps determine Ollama capability)
            task_type: Explicit task type (if known)
            force_human: Force human decision regardless of Ollama availability

        Returns:
            RejectionResolution with fallback strategy
        """
        self.logger.info(f"Handling rejection for {building}/{agent_type}: {rejection_reason}")

        # Step 1: Check if human decision is forced
        if force_human:
            return self._create_human_decision(
                building, agent_type, rejection_reason, task_description
            )

        # Step 2: Determine if Ollama can handle this task
        can_use_ollama, ollama_model = self._check_ollama_capability(
            task_type=task_type,
            task_description=task_description,
            agent_type=agent_type,
        )

        if can_use_ollama:
            # Step 3a: Check if Ollama is actually available
            if self._is_ollama_available(ollama_model):
                return RejectionResolution(
                    resolution_type=ResolutionType.OLLAMA_FALLBACK,
                    original_rejection=rejection_reason,
                    fallback_available=True,
                    fallback_model=ollama_model,
                    fallback_tier="fast",
                    message=f"Falling back to Ollama ({ollama_model}) - free tier",
                )
            else:
                self.logger.warning(f"Ollama model {ollama_model} not available")

        # Step 4: Check if this is a queueable rejection (budget exhausted, not gate closed)
        if "budget" in rejection_reason.lower() or "pressure" in rejection_reason.lower():
            position = self._queue_for_later(building, agent_type, estimated_cost, task_description)
            return RejectionResolution(
                resolution_type=ResolutionType.QUEUED,
                original_rejection=rejection_reason,
                queued_position=position,
                message=f"Queued at position {position} - will retry when budget available",
            )

        # Step 5: Need human decision
        return self._create_human_decision(building, agent_type, rejection_reason, task_description)

    def _check_ollama_capability(
        self,
        task_type: Optional[str],
        task_description: str,
        agent_type: str,
    ) -> tuple[bool, Optional[str]]:
        """Check if Ollama can handle this task."""
        # If explicit task type provided, use mapping
        if task_type and task_type in OLLAMA_CAPABLE_TASKS:
            return OLLAMA_CAPABLE_TASKS[task_type]

        # Infer from task description
        description_lower = task_description.lower()

        # Check for tasks that need Claude
        claude_required_keywords = [
            "multi-file",
            "multifile",
            "architecture",
            "design pattern",
            "complex refactor",
            "user-facing",
            "human-facing",
            "production",
        ]
        if any(kw in description_lower for kw in claude_required_keywords):
            return False, None

        # Check for simple tasks that Ollama handles well
        simple_keywords = [
            "format",
            "lint",
            "syntax",
            "simple",
            "quick",
            "comment",
            "docstring",
            "rename",
            "typo",
        ]
        if any(kw in description_lower for kw in simple_keywords):
            return True, "llama3.2:3b"

        # Check for reasoning tasks
        reasoning_keywords = ["analyze", "reason", "think", "plan", "decide"]
        if any(kw in description_lower for kw in reasoning_keywords):
            return True, "nemotron-3-nano"

        # Check for code tasks
        code_keywords = ["code", "implement", "function", "class", "method"]
        if any(kw in description_lower for kw in code_keywords):
            return True, "codellama:7b"

        # Default: try Ollama with default model
        return True, DEFAULT_OLLAMA_MODEL

    def _is_ollama_available(self, model: str) -> bool:
        """Check if Ollama and the specific model are available."""
        import subprocess

        try:
            result = subprocess.run(
                ["ollama", "list"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode != 0:
                return False

            # Check if model is in list
            return model.split(":")[0] in result.stdout

        except (subprocess.SubprocessError, FileNotFoundError):
            return False

    def _queue_for_later(
        self,
        building: str,
        agent_type: str,
        estimated_cost: float,
        task_description: str,
    ) -> int:
        """Queue the spawn request for later when budget is available."""
        # Find next queue position
        existing = list(self.queue_dir.glob("*.json"))
        position = len(existing) + 1

        queue_item = {
            "position": position,
            "building": building,
            "agent_type": agent_type,
            "estimated_cost": estimated_cost,
            "task_description": task_description,
            "queued_at": datetime.now(timezone.utc).isoformat(),
            "status": "pending",
        }

        queue_file = self.queue_dir / f"{position:04d}_{building}_{agent_type}.json"
        queue_file.write_text(json.dumps(queue_item, indent=2))

        self.logger.info(f"Queued spawn at position {position}")
        return position

    def _create_human_decision(
        self,
        building: str,
        agent_type: str,
        rejection_reason: str,
        task_description: str,
    ) -> RejectionResolution:
        """Create a human decision point."""
        # Write to decisions directory for human review
        decisions_dir = (
            Path.home() / ".autonomous" / "paradise-city" / "controltower" / "decisions" / "pending"
        )
        decisions_dir.mkdir(parents=True, exist_ok=True)

        decision_id = f"spawn_{building}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
        decision = {
            "id": decision_id,
            "type": "spawn_approval",
            "building": building,
            "agent_type": agent_type,
            "rejection_reason": rejection_reason,
            "task_description": task_description,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "status": "pending",
            "options": ["approve_with_budget", "use_ollama", "deny", "defer"],
        }

        decision_file = decisions_dir / f"{decision_id}.json"
        decision_file.write_text(json.dumps(decision, indent=2))

        self.logger.info(f"Created human decision point: {decision_id}")

        return RejectionResolution(
            resolution_type=ResolutionType.HUMAN_DECISION,
            original_rejection=rejection_reason,
            human_decision_needed=True,
            message=f"Human decision required: {decision_id}",
        )

    def process_queue(self, available_budget: float) -> list[dict]:
        """Process queued spawn requests that can now proceed."""
        processed = []

        for queue_file in sorted(self.queue_dir.glob("*.json")):
            try:
                item = json.loads(queue_file.read_text())
                if item.get("status") != "pending":
                    continue

                if item["estimated_cost"] <= available_budget:
                    item["status"] = "ready"
                    item["ready_at"] = datetime.now(timezone.utc).isoformat()
                    queue_file.write_text(json.dumps(item, indent=2))
                    processed.append(item)
                    available_budget -= item["estimated_cost"]

            except Exception as e:
                self.logger.warning(f"Failed to process queue item {queue_file}: {e}")

        return processed
