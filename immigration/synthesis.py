#!/usr/bin/env python3
"""
Synthesis Module - Cross-provider consensus detection and result merging.

Finds claims agreed upon by multiple providers and synthesizes coherent output.

Moved from Academy to Immigration as part of the building reorganization.
"""

import re
from collections import Counter
from dataclasses import dataclass, field


@dataclass
class Claim:
    """A claim extracted from agent output."""

    text: str
    provider: str
    agent_id: str
    confidence: float = 0.5
    keywords: list[str] = field(default_factory=list)


@dataclass
class ConsensusItem:
    """A consensus finding from multiple agents."""

    claim: str
    supporting_agents: list[str]
    supporting_providers: set[str]
    agreement_score: float
    is_cross_provider: bool

    @property
    def strength(self) -> str:
        """Get consensus strength label."""
        if self.agreement_score >= 0.8:
            return "strong"
        elif self.agreement_score >= 0.6:
            return "moderate"
        elif self.agreement_score >= 0.4:
            return "weak"
        return "minority"


@dataclass
class SynthesisResult:
    """Result of synthesis operation."""

    consensus_items: list[ConsensusItem]
    disagreements: list[str]
    summary: str
    agent_count: int
    provider_count: int


class Synthesizer:
    """
    Synthesizes results from multiple agents across providers.

    Finds consensus claims and identifies disagreements.
    """

    # Keywords that indicate key findings
    FINDING_KEYWORDS = [
        "issue",
        "problem",
        "risk",
        "concern",
        "weakness",
        "should",
        "recommend",
        "suggest",
        "consider",
        "found",
        "identified",
        "noticed",
        "observed",
        "important",
        "critical",
        "significant",
    ]

    def __init__(self, consensus_threshold: float = 0.5):
        """
        Initialize the synthesizer.

        Args:
            consensus_threshold: Minimum agreement ratio for consensus (0.0-1.0)
        """
        self.consensus_threshold = consensus_threshold

    def extract_claims(
        self,
        text: str,
        provider: str,
        agent_id: str,
    ) -> list[Claim]:
        """
        Extract claims from agent output.

        Args:
            text: Agent output text
            provider: Provider name
            agent_id: Agent ID

        Returns:
            List of extracted claims
        """
        claims = []

        # Split into sentences
        sentences = re.split(r"[.!?]\s+", text)

        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) < 10:
                continue

            # Check for finding keywords
            keywords_found = [kw for kw in self.FINDING_KEYWORDS if kw.lower() in sentence.lower()]

            if keywords_found:
                # Higher confidence for keyword matches
                confidence = min(0.3 + 0.1 * len(keywords_found), 0.9)
            else:
                confidence = 0.3

            claims.append(
                Claim(
                    text=sentence,
                    provider=provider,
                    agent_id=agent_id,
                    confidence=confidence,
                    keywords=keywords_found,
                )
            )

        return claims

    def find_similar_claims(
        self,
        claims: list[Claim],
        similarity_threshold: float = 0.3,
    ) -> list[list[Claim]]:
        """
        Group similar claims together.

        Args:
            claims: All claims
            similarity_threshold: Keyword overlap threshold

        Returns:
            Groups of similar claims
        """
        # Simple keyword-based grouping
        groups: list[list[Claim]] = []
        used = set()

        for i, claim in enumerate(claims):
            if i in used:
                continue

            group = [claim]
            claim_words = set(claim.text.lower().split())

            for j, other in enumerate(claims[i + 1 :], i + 1):
                if j in used:
                    continue

                other_words = set(other.text.lower().split())

                # Calculate Jaccard similarity
                intersection = len(claim_words & other_words)
                union = len(claim_words | other_words)
                similarity = intersection / union if union > 0 else 0

                if similarity >= similarity_threshold:
                    group.append(other)
                    used.add(j)

            if len(group) > 0:
                groups.append(group)
                used.add(i)

        return groups

    def find_consensus(
        self,
        agent_results: list[tuple[str, str, str]],  # (agent_id, provider, result)
        require_cross_provider: bool = False,
    ) -> list[ConsensusItem]:
        """
        Find consensus among agent results.

        Args:
            agent_results: List of (agent_id, provider, result_text) tuples
            require_cross_provider: Only include cross-provider consensus

        Returns:
            List of ConsensusItems
        """
        # Extract all claims
        all_claims = []
        for agent_id, provider, result in agent_results:
            claims = self.extract_claims(result, provider, agent_id)
            all_claims.extend(claims)

        if not all_claims:
            return []

        # Group similar claims
        groups = self.find_similar_claims(all_claims)

        # Calculate consensus for each group
        consensus_items = []
        total_agents = len(agent_results)

        for group in groups:
            if len(group) < 2:
                continue

            # Get supporting agents and providers
            agents = list(set(c.agent_id for c in group))
            providers = set(c.provider for c in group)

            agreement_score = len(agents) / total_agents
            is_cross_provider = len(providers) > 1

            # Skip if below threshold or cross-provider required but not met
            if agreement_score < self.consensus_threshold:
                continue
            if require_cross_provider and not is_cross_provider:
                continue

            # Use the claim with highest confidence as representative
            best_claim = max(group, key=lambda c: c.confidence)

            consensus_items.append(
                ConsensusItem(
                    claim=best_claim.text,
                    supporting_agents=agents,
                    supporting_providers=providers,
                    agreement_score=agreement_score,
                    is_cross_provider=is_cross_provider,
                )
            )

        # Sort by agreement score
        consensus_items.sort(key=lambda x: x.agreement_score, reverse=True)

        return consensus_items

    def find_disagreements(
        self,
        agent_results: list[tuple[str, str, str]],
    ) -> list[str]:
        """
        Find areas of disagreement between agents.

        Args:
            agent_results: List of (agent_id, provider, result_text) tuples

        Returns:
            List of disagreement descriptions
        """
        # Track keyword mentions by provider
        keyword_by_provider: dict[str, Counter] = {}

        for agent_id, provider, result in agent_results:
            if provider not in keyword_by_provider:
                keyword_by_provider[provider] = Counter()

            words = result.lower().split()
            for kw in self.FINDING_KEYWORDS:
                if kw in words:
                    keyword_by_provider[provider][kw] += 1

        # Find keywords mentioned by one provider but not others
        disagreements = []
        all_providers = list(keyword_by_provider.keys())

        if len(all_providers) < 2:
            return []

        for provider in all_providers:
            for kw in keyword_by_provider[provider]:
                # Check if other providers mention this keyword
                others_mention = any(
                    kw in keyword_by_provider[other] for other in all_providers if other != provider
                )
                if not others_mention:
                    disagreements.append(f"{provider} emphasized '{kw}' but others did not")

        return disagreements[:5]  # Limit to top 5

    def synthesize(
        self,
        agent_results: list[tuple[str, str, str]],
        require_cross_provider: bool = False,
    ) -> SynthesisResult:
        """
        Synthesize results from multiple agents.

        Args:
            agent_results: List of (agent_id, provider, result_text) tuples
            require_cross_provider: Only include cross-provider consensus

        Returns:
            SynthesisResult with consensus and disagreements
        """
        consensus = self.find_consensus(agent_results, require_cross_provider)
        disagreements = self.find_disagreements(agent_results)

        providers = set(r[1] for r in agent_results)

        # Build summary
        summary_parts = []

        if consensus:
            summary_parts.append(f"Found {len(consensus)} consensus items:")
            for item in consensus[:3]:
                strength = item.strength
                cross = " (cross-provider)" if item.is_cross_provider else ""
                summary_parts.append(f"  - [{strength}]{cross} {item.claim[:80]}...")
        else:
            summary_parts.append("No strong consensus found.")

        if disagreements:
            summary_parts.append(f"\n{len(disagreements)} areas of disagreement noted.")

        return SynthesisResult(
            consensus_items=consensus,
            disagreements=disagreements,
            summary="\n".join(summary_parts),
            agent_count=len(agent_results),
            provider_count=len(providers),
        )


# Convenience functions
def find_consensus(
    agent_results: list[tuple[str, str, str]],
    threshold: float = 0.5,
    require_cross_provider: bool = False,
) -> list[ConsensusItem]:
    """
    Find consensus among agent results.

    Args:
        agent_results: List of (agent_id, provider, result_text) tuples
        threshold: Consensus threshold
        require_cross_provider: Require cross-provider agreement

    Returns:
        List of ConsensusItems
    """
    synthesizer = Synthesizer(consensus_threshold=threshold)
    return synthesizer.find_consensus(agent_results, require_cross_provider)


def synthesize_results(
    agent_results: list[tuple[str, str, str]],
    threshold: float = 0.5,
) -> SynthesisResult:
    """
    Synthesize results from multiple agents.

    Args:
        agent_results: List of (agent_id, provider, result_text) tuples
        threshold: Consensus threshold

    Returns:
        SynthesisResult
    """
    synthesizer = Synthesizer(consensus_threshold=threshold)
    return synthesizer.synthesize(agent_results)


if __name__ == "__main__":
    # Demo with sample results
    sample_results = [
        (
            "agent-1",
            "claude",
            "I found a critical issue with the authentication flow. The session handling should be improved.",
        ),
        (
            "agent-2",
            "gemini",
            "There's a significant concern with authentication. I recommend reviewing the session management.",
        ),
        ("agent-3", "claude", "The database queries could be optimized for better performance."),
        (
            "agent-4",
            "gemini",
            "I noticed the authentication system has some weaknesses. Also found database optimization opportunities.",
        ),
    ]

    print("Synthesizing sample results...")
    result = synthesize_results(sample_results, threshold=0.4)

    print(f"\nAgents: {result.agent_count}")
    print(f"Providers: {result.provider_count}")
    print(f"\nConsensus Items: {len(result.consensus_items)}")

    for item in result.consensus_items:
        print(f"\n  [{item.strength}] {item.claim}")
        print(f"    Agents: {len(item.supporting_agents)}")
        print(f"    Providers: {item.supporting_providers}")
        print(f"    Cross-provider: {item.is_cross_provider}")

    if result.disagreements:
        print("\nDisagreements:")
        for d in result.disagreements:
            print(f"  - {d}")

    print(f"\n--- Summary ---\n{result.summary}")
