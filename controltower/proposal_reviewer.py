"""
Proposal Reviewer — Trust-gated review engine for agent proposals.

Subscribes to proposal.submitted Grid events, applies policy rules
against agent trust levels, and either auto-approves or escalates
to human review via Postal.

FLOW:
    proposal.submitted (Grid)
        → ProposalReviewer.on_proposal_submitted()
            → load proposal from DB
            → get agent trust level
            → check policy auto-approve rules
            → auto-approve → create directive → publish proposal.approved
            → needs review → escalate to Postal → publish proposal.reviewing

USAGE:
    from controltower.proposal_reviewer import subscribe_to_grid

    # Call once at startup
    subscribe_to_grid()

CLI:
    python -m controltower.proposal_reviewer status
    python -m controltower.proposal_reviewer review-pending
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Policy loader
# ---------------------------------------------------------------------------

POLICY_PATH = Path(__file__).parent / "config" / "policy.json"


def _load_policy() -> dict:
    """Load proposal review policy from config."""
    try:
        return json.loads(POLICY_PATH.read_text())
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        logger.warning("Failed to load policy from %s: %s", POLICY_PATH, exc)
        return {
            "proposals": {
                "auto_approve_rules": {"L3": ["P2", "P3"], "L2": ["P3"]},
                "always_human_review": ["P0", "P1"],
                "review_timeout_hours": 24,
                "auto_reject_on_timeout": False,
            }
        }


# ---------------------------------------------------------------------------
# ProposalReviewer
# ---------------------------------------------------------------------------


class ProposalReviewer:
    """
    Reviews agent proposals against policy and trust levels.

    Bridges three systems:
        - ProposalManager (proposals.db)
        - TrustManager (trust.db)
        - EscalationManager (postal)

    Decisions flow out as Grid events and, optionally, as new Directives.
    """

    def __init__(
        self,
        proposals_mgr=None,
        trust_mgr=None,
        policy: Optional[dict] = None,
    ):
        # Lazy imports to avoid circular dependency at module level
        if proposals_mgr is None:
            from controltower.proposals import ProposalManager

            proposals_mgr = ProposalManager()
        if trust_mgr is None:
            from controltower.trust import get_trust_manager

            trust_mgr = get_trust_manager()

        self.proposals = proposals_mgr
        self.trust = trust_mgr
        self.policy = (policy or _load_policy()).get("proposals", {})

    # ------------------------------------------------------------------
    # Grid event handler
    # ------------------------------------------------------------------

    async def on_proposal_submitted(self, event) -> None:
        """
        Handle a proposal.submitted Grid event.

        Expected event.data keys:
            proposal_id (str): ID of the submitted proposal
            agent_id (str): Agent that submitted it
        """
        data = event.data
        proposal_id = data.get("proposal_id")
        agent_id = data.get("agent_id")

        if not proposal_id:
            logger.error("proposal.submitted event missing proposal_id")
            return

        # 1. Load proposal from DB
        proposal = self.proposals.get(proposal_id)
        if proposal is None:
            logger.error("Proposal %s not found in DB", proposal_id)
            return

        # 2. Get agent trust level
        trust_level = self.trust.get_level(agent_id or proposal.agent_id)

        # 3. Check auto-approve eligibility
        can_auto = self._can_auto_approve(int(trust_level), proposal.priority)

        if can_auto:
            self._auto_approve(proposal, trust_level)
        else:
            self._escalate_for_review(proposal, trust_level)

    # ------------------------------------------------------------------
    # Auto-approve path
    # ------------------------------------------------------------------

    def _auto_approve(self, proposal, trust_level) -> None:
        """Auto-approve a proposal and optionally issue a directive."""
        notes = f"Auto-approved: trust L{int(trust_level)}, priority {proposal.priority}"
        self.proposals.approve(
            proposal.id,
            reviewer="proposal_reviewer",
            notes=notes,
        )
        logger.info(
            "Auto-approved %s (agent=%s, trust=L%d, priority=%s)",
            proposal.id,
            proposal.agent_id,
            int(trust_level),
            proposal.priority,
        )

        # Publish Grid event
        self._publish(
            "proposal.approved",
            {
                "proposal_id": proposal.id,
                "agent_id": proposal.agent_id,
                "priority": proposal.priority,
                "auto_approved": True,
                "trust_level": int(trust_level),
            },
        )

        # Create directive for approved proposals
        self._create_directive_from_proposal(proposal)

    # ------------------------------------------------------------------
    # Escalation path
    # ------------------------------------------------------------------

    def _escalate_for_review(self, proposal, trust_level) -> None:
        """Escalate proposal to human review via Postal."""
        # Mark as reviewing
        self.proposals.review(proposal.id, reviewer="proposal_reviewer")

        logger.info(
            "Escalating %s for human review (agent=%s, trust=L%d, priority=%s)",
            proposal.id,
            proposal.agent_id,
            int(trust_level),
            proposal.priority,
        )

        # Publish reviewing event
        self._publish(
            "proposal.reviewing",
            {
                "proposal_id": proposal.id,
                "agent_id": proposal.agent_id,
                "priority": proposal.priority,
                "trust_level": int(trust_level),
                "reason": "Requires human review per policy",
            },
        )

        # Escalate via Postal
        try:
            from postal.escalation import EscalationManager

            mgr = EscalationManager()
            timeout = self.policy.get("review_timeout_hours", 24) * 3600

            mgr.escalate(
                reason=f"Proposal {proposal.id} requires human review",
                urgency=self._priority_to_urgency(proposal.priority),
                context={
                    "proposal_id": proposal.id,
                    "agent_id": proposal.agent_id,
                    "type": proposal.type.value
                    if hasattr(proposal.type, "value")
                    else str(proposal.type),
                    "priority": proposal.priority,
                    "description": proposal.description,
                    "trust_level": int(trust_level),
                    "target_building": proposal.target_building,
                },
                source_building="controltower",
                source_agent_id="proposal_reviewer",
                auto_delegation_policy="wait",
                timeout_override=timeout,
            )
        except ImportError:
            logger.warning("Postal not available — escalation logged but not delivered")
        except Exception as exc:
            logger.error("Failed to escalate proposal %s: %s", proposal.id, exc)

    # ------------------------------------------------------------------
    # Policy check
    # ------------------------------------------------------------------

    def _can_auto_approve(self, trust_level: int, priority: str) -> bool:
        """
        Check if a proposal can be auto-approved per policy.

        Rules:
            - Priorities in always_human_review → always False
            - Trust level key (L0-L3) maps to list of allowed priorities
            - If priority is in the allowed list → True
        """
        always_human = self.policy.get("always_human_review", ["P0", "P1"])
        if priority in always_human:
            return False

        rules = self.policy.get("auto_approve_rules", {})
        level_key = f"L{trust_level}"
        allowed = rules.get(level_key, [])
        return priority in allowed

    # ------------------------------------------------------------------
    # Directive creation
    # ------------------------------------------------------------------

    def _create_directive_from_proposal(self, proposal) -> Optional[str]:
        """
        Create a Directive from an approved proposal.

        Maps ProposalType → DirectiveType and delegates to DirectiveIssuer.
        Returns the directive_id or None on failure.
        """
        try:
            from controltower.directives import DirectiveIssuer, DirectiveType

            type_map = {
                "improvement": DirectiveType.IMPLEMENT,
                "fix": DirectiveType.FIX,
                "research": DirectiveType.RESEARCH,
                "optimization": DirectiveType.IMPLEMENT,
                "architecture": DirectiveType.IMPLEMENT,
            }

            proposal_type_str = (
                proposal.type.value if hasattr(proposal.type, "value") else str(proposal.type)
            ).lower()

            directive_type = type_map.get(proposal_type_str, DirectiveType.IMPLEMENT)

            issuer = DirectiveIssuer()
            directive_id = issuer.issue(
                directive_type=directive_type,
                target=proposal.target_building or "controltower",
                description=proposal.description,
                context={
                    "source": "proposal",
                    "proposal_id": proposal.id,
                    "agent_id": proposal.agent_id,
                    "evidence": proposal.evidence,
                },
                priority=proposal.priority,
            )

            logger.info(
                "Created directive %s from proposal %s",
                directive_id,
                proposal.id,
            )

            # Mark proposal as implementing
            self.proposals.mark_implementing(
                proposal.id,
                directive_id=directive_id,
            )

            return directive_id

        except ImportError:
            logger.warning("DirectiveIssuer not available — skipping directive creation")
            return None
        except Exception as exc:
            logger.error(
                "Failed to create directive from proposal %s: %s",
                proposal.id,
                exc,
            )
            return None

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _priority_to_urgency(priority: str) -> str:
        """Map proposal priority to Postal urgency."""
        return {
            "P0": "critical",
            "P1": "high",
            "P2": "normal",
            "P3": "low",
        }.get(priority, "normal")

    @staticmethod
    def _publish(topic: str, data: dict) -> None:
        """Publish a Grid event (best-effort)."""
        try:
            from controltower.grid import get_grid

            grid = get_grid()
            if grid:
                grid.publish_sync(topic, data)
        except Exception as exc:
            logger.debug("Grid publish failed for %s: %s", topic, exc)

    # ------------------------------------------------------------------
    # Batch review (CLI helper)
    # ------------------------------------------------------------------

    def review_pending(self) -> list[dict]:
        """
        Run review on all pending proposals.

        Returns list of decisions taken: [{proposal_id, action, reason}]
        """
        pending = self.proposals.pending()
        decisions = []

        for proposal in pending:
            trust_level = self.trust.get_level(proposal.agent_id)
            can_auto = self._can_auto_approve(int(trust_level), proposal.priority)

            if can_auto:
                self._auto_approve(proposal, trust_level)
                decisions.append(
                    {
                        "proposal_id": proposal.id,
                        "action": "auto_approved",
                        "reason": f"Trust L{int(trust_level)}, priority {proposal.priority}",
                    }
                )
            else:
                self._escalate_for_review(proposal, trust_level)
                decisions.append(
                    {
                        "proposal_id": proposal.id,
                        "action": "escalated",
                        "reason": f"Trust L{int(trust_level)}, priority {proposal.priority} requires human review",
                    }
                )

        return decisions

    def status(self) -> dict:
        """Return current reviewer status."""
        stats = self.proposals.stats()
        policy = self.policy
        return {
            "proposal_stats": stats,
            "policy": {
                "auto_approve_rules": policy.get("auto_approve_rules", {}),
                "always_human_review": policy.get("always_human_review", []),
                "review_timeout_hours": policy.get("review_timeout_hours", 24),
            },
        }


# ---------------------------------------------------------------------------
# Singleton + Grid subscription (follows trust.py pattern)
# ---------------------------------------------------------------------------

_reviewer: Optional[ProposalReviewer] = None
_subscribed: bool = False


def get_reviewer() -> ProposalReviewer:
    """Get or create singleton ProposalReviewer."""
    global _reviewer
    if _reviewer is None:
        _reviewer = ProposalReviewer()
    return _reviewer


def subscribe_to_grid() -> None:
    """
    Subscribe ProposalReviewer to Grid proposal events.

    Call once during startup to wire the reviewer into the event system.
    Listens for proposal.submitted events.
    """
    global _subscribed
    if _subscribed:
        return

    try:
        from controltower.grid import get_grid

        grid = get_grid()
        if not grid:
            return

        reviewer = get_reviewer()

        grid.subscribe("proposal.submitted", reviewer.on_proposal_submitted)
        _subscribed = True
        logger.info("ProposalReviewer subscribed to Grid proposal events")

    except ImportError:
        logger.warning("Grid not available for ProposalReviewer subscription")


def reset_reviewer() -> None:
    """Reset singleton (for testing)."""
    global _reviewer, _subscribed
    _reviewer = None
    _subscribed = False


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _cli():
    """CLI for proposal reviewer operations."""
    import argparse

    parser = argparse.ArgumentParser(
        prog="proposal_reviewer",
        description="Trust-gated proposal review engine",
    )
    sub = parser.add_subparsers(dest="command")

    # status
    sub.add_parser("status", help="Show reviewer status and policy")

    # review-pending
    rp = sub.add_parser("review-pending", help="Review all pending proposals")
    rp.add_argument("--dry-run", action="store_true", help="Show what would happen")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    reviewer = get_reviewer()

    if args.command == "status":
        info = reviewer.status()
        print("=== Proposal Reviewer Status ===\n")
        stats = info["proposal_stats"]
        print(f"  Total proposals: {stats.get('total', 0)}")
        print(f"  Pending:         {stats.get('by_status', {}).get('submitted', 0)}")
        print(f"  Reviewing:       {stats.get('by_status', {}).get('reviewing', 0)}")
        print(f"  Approved:        {stats.get('by_status', {}).get('approved', 0)}")
        print(f"  Rejected:        {stats.get('by_status', {}).get('rejected', 0)}")
        print()
        print("Policy:")
        pol = info["policy"]
        for level, priorities in pol.get("auto_approve_rules", {}).items():
            print(f"  {level}: auto-approve {priorities or 'nothing'}")
        print(f"  Always human review: {pol.get('always_human_review', [])}")
        print(f"  Review timeout: {pol.get('review_timeout_hours', 24)}h")

    elif args.command == "review-pending":
        if args.dry_run:
            pending = reviewer.proposals.pending()
            if not pending:
                print("No pending proposals.")
                return
            for p in pending:
                trust_level = reviewer.trust.get_level(p.agent_id)
                can_auto = reviewer._can_auto_approve(int(trust_level), p.priority)
                action = "AUTO-APPROVE" if can_auto else "ESCALATE"
                print(f"  {p.id}  {action}  (trust=L{int(trust_level)}, priority={p.priority})")
        else:
            decisions = reviewer.review_pending()
            if not decisions:
                print("No pending proposals to review.")
                return
            for d in decisions:
                print(f"  {d['proposal_id']}  {d['action']}  — {d['reason']}")


if __name__ == "__main__":
    _cli()
