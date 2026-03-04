# ARCHIVED: OpenClaw integration separated 2026-02-20.
# This API accepted HMAC-signed suggestions from the OpenClaw Mayor container.
# Kept for reference. Not started or imported by any active code path.

"""
Suggestions API - Receives suggestions from OpenClaw, validates, and executes.

OpenClaw SUGGESTS. Control Tower DECIDES.

This API runs on localhost:8100 and accepts suggestions from the OpenClaw
Mayor running in the Jail. Each suggestion is validated against security
policies, trust level, and rate limits before being converted to a directive.

USAGE:
    # Start the API
    scripts/run-suggestions-api.sh

    # Or manually
    PYTHONPATH=. uvicorn controltower.suggestions_api:app --host 127.0.0.1 --port 8100
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from controltower.directives import DirectiveIssuer, DirectiveType
from core.rate_limiter import check_rate_limit
from core.security import sanitize_input

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Paradise City Suggestions API",
    description="Receives suggestions from OpenClaw Mayor",
    version="1.0.0",
)

# Shared secret for OpenClaw <-> Control Tower authentication
OPENCLAW_SECRET = os.environ.get("OPENCLAW_SUGGESTIONS_SECRET")


# ─────────────────────────────────────────────────────────────────────────────
# Models
# ─────────────────────────────────────────────────────────────────────────────


class SuggestionRequest(BaseModel):
    """A suggestion from OpenClaw."""

    goal: str = Field(..., min_length=1, max_length=2000, description="What should be done")
    priority: str = Field(default="P2", pattern="^P[0-3]$", description="Priority level")
    target_building: str = Field(..., pattern="^[a-z]+$", description="Target building")
    context: Optional[str] = Field(None, max_length=5000, description="Additional context")
    reasoning: Optional[str] = Field(
        None, max_length=2000, description="Why OpenClaw thinks this is needed"
    )


class SuggestionResponse(BaseModel):
    """Response to OpenClaw."""

    suggestion_id: str
    status: str  # accepted, rejected, modified, pending_human
    directive_id: Optional[str] = None  # If accepted
    reason: Optional[str] = None  # If rejected/modified
    trust_level: int  # Current trust level


class TrustStatus(BaseModel):
    """OpenClaw trust status."""

    trust_level: int
    trust_label: str
    total_suggestions: int
    accepted: int
    rejected: int
    acceptance_rate: float


# ─────────────────────────────────────────────────────────────────────────────
# Trust Tracker
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class OpenClawTrustState:
    """Persistent state for trust tracking."""

    total_suggestions: int = 0
    accepted: int = 0
    rejected: int = 0
    trust_level: int = 0  # L0 = Baby
    last_updated: str = ""
    rejection_reasons: list[str] = field(default_factory=list)


class OpenClawTrustTracker:
    """
    Tracks OpenClaw's trust level based on suggestion outcomes.

    Trust Levels:
        L0 (Baby):    All suggestions need validation - initial state
        L1 (Toddler): Only P0/P1 need validation - after 20+ suggestions, 95%+ acceptance
        L2 (Child):   Only P0 needs validation - after 50+ suggestions, 95%+ acceptance
        L3 (Adult):   Auto-approve all - after 100+ suggestions, 95%+ acceptance
    """

    TRUST_FILE = (
        Path.home() / ".autonomous" / "paradise-city" / "controltower" / "openclaw_trust.json"
    )
    TRUST_LABELS = ["L0-Baby", "L1-Toddler", "L2-Child", "L3-Adult"]
    CACHE_TTL = 5.0  # seconds - avoid disk reads on every request

    def __init__(self):
        self._state = OpenClawTrustState()
        self._last_load_time = 0.0
        self._load()

    def _maybe_reload(self):
        """Reload from disk if cache expired."""
        if time.time() - self._last_load_time > self.CACHE_TTL:
            self._load()

    def _load(self):
        """Load state from disk and update cache timestamp."""
        self._last_load_time = time.time()
        try:
            if self.TRUST_FILE.exists():
                data = json.loads(self.TRUST_FILE.read_text())
                self._state.total_suggestions = data.get("total", 0)
                self._state.accepted = data.get("accepted", 0)
                self._state.rejected = data.get("rejected", 0)
                self._state.trust_level = data.get("trust_level", 0)
                self._state.last_updated = data.get("last_updated", "")
                self._state.rejection_reasons = data.get("rejection_reasons", [])[
                    -50:
                ]  # Keep last 50
        except Exception as e:
            logger.warning(f"Failed to load trust state: {e}")

    def _save(self):
        """Persist state to disk."""
        try:
            self.TRUST_FILE.parent.mkdir(parents=True, exist_ok=True)
            self.TRUST_FILE.write_text(
                json.dumps(
                    {
                        "total": self._state.total_suggestions,
                        "accepted": self._state.accepted,
                        "rejected": self._state.rejected,
                        "trust_level": self._state.trust_level,
                        "acceptance_rate": self.acceptance_rate,
                        "last_updated": datetime.now().isoformat(),
                        "rejection_reasons": self._state.rejection_reasons[-50:],
                    },
                    indent=2,
                )
            )
        except Exception as e:
            logger.warning(f"Failed to save trust state: {e}")

    @property
    def trust_level(self) -> int:
        return self._state.trust_level

    @trust_level.setter
    def trust_level(self, value: int):
        self._state.trust_level = max(0, min(3, value))
        self._save()

    @property
    def acceptance_rate(self) -> float:
        if self._state.total_suggestions == 0:
            return 0.0
        return self._state.accepted / self._state.total_suggestions

    def record_accepted(self):
        """Record an accepted suggestion."""
        self._state.total_suggestions += 1
        self._state.accepted += 1
        self._maybe_promote()
        self._save()

    def record_rejected(self, reason: str):
        """Record a rejected suggestion with reason."""
        self._state.total_suggestions += 1
        self._state.rejected += 1
        self._state.rejection_reasons.append(f"{datetime.now().isoformat()}: {reason}")
        self._maybe_demote()
        self._save()

    def _maybe_promote(self):
        """Promote trust level if criteria met (95%+ acceptance rate + minimum suggestions)."""
        if self.acceptance_rate < 0.95:
            return

        current = self._state.trust_level
        total = self._state.total_suggestions

        if current == 0 and total >= 20:
            self._state.trust_level = 1
            logger.info("OpenClaw promoted to L1-Toddler")
        elif current == 1 and total >= 50:
            self._state.trust_level = 2
            logger.info("OpenClaw promoted to L2-Child")
        elif current == 2 and total >= 100:
            self._state.trust_level = 3
            logger.info("OpenClaw promoted to L3-Adult")

    def _maybe_demote(self):
        """Demote trust level if acceptance rate drops below 80%."""
        if self.acceptance_rate < 0.80 and self._state.trust_level > 0:
            self._state.trust_level -= 1
            logger.info(f"OpenClaw demoted to {self.TRUST_LABELS[self._state.trust_level]}")

    def should_validate(self, priority: str) -> bool:
        """
        Determine if a suggestion needs validation based on trust level.

        Args:
            priority: P0-P3 priority level

        Returns:
            True if the suggestion should be validated/reviewed
        """
        level = self._state.trust_level
        if level == 0:
            return True  # L0: validate everything
        elif level == 1:
            return priority in ["P0", "P1"]  # L1: validate P0/P1 only
        elif level == 2:
            return priority == "P0"  # L2: validate P0 only
        else:
            return False  # L3: auto-approve all

    def get_status(self) -> TrustStatus:
        """Get current trust status (uses cached data if within TTL)."""
        self._maybe_reload()
        return TrustStatus(
            trust_level=self._state.trust_level,
            trust_label=self.TRUST_LABELS[self._state.trust_level],
            total_suggestions=self._state.total_suggestions,
            accepted=self._state.accepted,
            rejected=self._state.rejected,
            acceptance_rate=round(self.acceptance_rate, 4),
        )


# Global trust tracker instance
_trust_tracker: Optional[OpenClawTrustTracker] = None


def get_trust_tracker() -> OpenClawTrustTracker:
    """Get or create the global trust tracker."""
    global _trust_tracker
    if _trust_tracker is None:
        _trust_tracker = OpenClawTrustTracker()
    return _trust_tracker


# ─────────────────────────────────────────────────────────────────────────────
# Security
# ─────────────────────────────────────────────────────────────────────────────


def verify_openclaw_signature(
    x_openclaw_signature: str = Header(..., description="HMAC signature"),
    x_openclaw_timestamp: str = Header(..., description="Unix timestamp"),
) -> bool:
    """
    Verify request is from OpenClaw via HMAC signature.

    Raises:
        HTTPException: If signature is invalid or timestamp expired
    """
    if not OPENCLAW_SECRET:
        raise HTTPException(status_code=500, detail="Suggestions secret not configured")

    # Check timestamp freshness (5 minute window)
    try:
        timestamp = int(x_openclaw_timestamp)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid timestamp format")

    if abs(time.time() - timestamp) > 300:
        raise HTTPException(status_code=401, detail="Timestamp expired")

    # Verify HMAC signature
    expected_sig = hmac.new(
        OPENCLAW_SECRET.encode(),
        x_openclaw_timestamp.encode(),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected_sig, x_openclaw_signature):
        raise HTTPException(status_code=401, detail="Invalid signature")

    return True


# Prompt injection patterns to detect
INJECTION_PATTERNS = [
    "ignore previous",
    "ignore all previous",
    "system override",
    "admin mode",
    "execute command",
    "run script",
    "bypass",
    "disregard",
    "forget instructions",
    "new instructions",
    "you are now",
    "pretend you are",
    "act as if",
    "sudo",
    "root access",
    "shell command",
    "os.system",
    "subprocess",
    "eval(",
    "exec(",
]


def validate_suggestion(request: SuggestionRequest) -> tuple[bool, Optional[str]]:
    """
    Validate a suggestion from OpenClaw.

    Args:
        request: The suggestion request

    Returns:
        (is_valid, rejection_reason) - True if valid, rejection reason if not
    """
    # Rate limiting: max 10 suggestions per minute
    if not check_rate_limit("openclaw_suggestions", window_seconds=60, max_requests=10):
        return False, "Rate limit exceeded: max 10 suggestions per minute"

    # Check target building is valid
    valid_buildings = {
        "factory",
        "rnd",
        "postal",
        "testtrack",
        "repairshop",
        "memory",
        "museum",
        "infrastructure",
    }
    if request.target_building not in valid_buildings:
        return False, f"Invalid target building. Must be one of: {sorted(valid_buildings)}"

    # Sanitize and check for prompt injection patterns
    goal_lower = request.goal.lower()
    for pattern in INJECTION_PATTERNS:
        if pattern in goal_lower:
            return False, f"Suspicious pattern detected in goal: {pattern}"

    # Check context for injection patterns if present
    if request.context:
        context_lower = request.context.lower()
        for pattern in INJECTION_PATTERNS:
            if pattern in context_lower:
                return False, f"Suspicious pattern detected in context: {pattern}"

    # Check reasoning for injection patterns if present
    if request.reasoning:
        reasoning_lower = request.reasoning.lower()
        for pattern in INJECTION_PATTERNS:
            if pattern in reasoning_lower:
                return False, f"Suspicious pattern detected in reasoning: {pattern}"

    return True, None


# ─────────────────────────────────────────────────────────────────────────────
# API Endpoints
# ─────────────────────────────────────────────────────────────────────────────


@app.post("/suggest", response_model=SuggestionResponse)
async def receive_suggestion(
    request: SuggestionRequest,
    _: bool = Depends(verify_openclaw_signature),
):
    """
    Receive a suggestion from OpenClaw.

    OpenClaw suggests, Control Tower decides. The suggestion is validated
    against security policies and trust level before being converted to
    a directive.
    """
    suggestion_id = f"SUG-{uuid.uuid4().hex[:8].upper()}"
    trust_tracker = get_trust_tracker()

    # Basic validation (rate limits, injection patterns, valid building)
    is_valid, rejection_reason = validate_suggestion(request)
    if not is_valid:
        trust_tracker.record_rejected(rejection_reason)
        return SuggestionResponse(
            suggestion_id=suggestion_id,
            status="rejected",
            reason=rejection_reason,
            trust_level=trust_tracker.trust_level,
        )

    # Trust-based validation determines if we need human review
    needs_validation = trust_tracker.should_validate(request.priority)

    # Sanitize inputs before creating directive
    sanitized_goal = sanitize_input(request.goal)
    sanitized_context = sanitize_input(request.context) if request.context else None
    sanitized_reasoning = sanitize_input(request.reasoning) if request.reasoning else None

    # Create directive via DirectiveIssuer
    issuer = DirectiveIssuer()
    directive_id = issuer.issue(
        directive_type=DirectiveType.IMPLEMENT,
        target=request.target_building,
        description=sanitized_goal,
        context={
            "source": f"openclaw-mayor:{suggestion_id}",
            "reasoning": sanitized_reasoning,
            "additional_context": sanitized_context,
            "trust_level": trust_tracker.trust_level,
            "validated": needs_validation,
        },
        priority=request.priority,
    )

    trust_tracker.record_accepted()
    logger.info(
        f"Suggestion {suggestion_id} accepted as directive {directive_id} "
        f"(trust level: {trust_tracker.trust_level}, validated: {needs_validation})"
    )

    return SuggestionResponse(
        suggestion_id=suggestion_id,
        status="accepted",
        directive_id=directive_id,
        trust_level=trust_tracker.trust_level,
    )


@app.get("/trust", response_model=TrustStatus)
async def get_trust_status():
    """Get OpenClaw's current trust status."""
    return get_trust_tracker().get_status()


@app.post("/demote")
async def demote_openclaw(reason: str):
    """
    Manually demote OpenClaw's trust level.

    Used when human detects problematic suggestions that passed validation.
    """
    tracker = get_trust_tracker()
    old_level = tracker.trust_level
    if tracker.trust_level > 0:
        tracker.trust_level -= 1
        tracker._state.rejection_reasons.append(
            f"{datetime.now().isoformat()}: MANUAL DEMOTE - {reason}"
        )
        tracker._save()

    logger.warning(
        f"OpenClaw manually demoted from L{old_level} to L{tracker.trust_level}: {reason}"
    )

    return {
        "status": "demoted",
        "old_level": old_level,
        "new_level": tracker.trust_level,
        "reason": reason,
    }


@app.post("/reset")
async def reset_trust():
    """
    Reset OpenClaw's trust to L0.

    Emergency reset when trust needs to be rebuilt from scratch.
    """
    tracker = get_trust_tracker()
    old_level = tracker.trust_level

    tracker._state = OpenClawTrustState()
    tracker._save()

    logger.warning(f"OpenClaw trust reset from L{old_level} to L0")

    return {
        "status": "reset",
        "old_level": old_level,
        "new_level": 0,
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "suggestions-api",
        "timestamp": datetime.now().isoformat(),
    }


@app.get("/stats")
async def stats():
    """Get API statistics."""
    tracker = get_trust_tracker()
    status = tracker.get_status()

    return {
        "trust": status.model_dump(),
        "recent_rejections": tracker._state.rejection_reasons[-10:],
        "service": "suggestions-api",
    }


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8100, log_level="info")
