# Memory Injection Implementation Spec

**Companion to:** `MEMORY_INJECTION_DESIGN.md`  
**Status:** Ready for Implementation  
**Estimated Effort:** 2-3 days  

---

## Quick Start: 3-Step Integration

### Step 1: Add Memory Query Module

Create `/Users/dru/DEV/paradise-city/factory/memory_query.py`:

```python
#!/usr/bin/env python3
"""
Memory Query Builder - Converts tickets to memory searches.

Integrates Memory v2 into the spawn pipeline.
"""

from dataclasses import dataclass
from typing import Optional
from pathlib import Path

# Import Memory v2
from memory import Memory


@dataclass
class MemorySearchResult:
    """A single search result from memory."""
    memory_id: str
    content: str
    retrievability: float  # FSRS-6 score: 0.0-1.0
    metadata: dict
    source: str


class MemoryQueryBuilder:
    """Builds memory search queries from ticket context."""
    
    def __init__(self):
        self.memory = Memory()
    
    def query_for_ticket(self, ticket: dict, limit: int = 10) -> list[MemorySearchResult]:
        """
        Query Memory v2 for relevant learnings.
        
        Args:
            ticket: Ticket dict with description, project, domain, station
            limit: Max results to return
        
        Returns:
            List of search results ranked by retrievability
        
        Raises:
            Returns empty list if Memory unavailable (graceful degradation)
        """
        try:
            # Extract searchable context from ticket
            search_term = self._extract_keywords(ticket.get("description", ""))
            context = self._build_context(ticket)
            
            # Search Memory v2
            results = self.memory.search(
                query=search_term,
                context=context,
                limit=limit,
                include_dormant=True,
                mode="hybrid"
            )
            
            # Convert to MemorySearchResult
            return [
                MemorySearchResult(
                    memory_id=r.get("id"),
                    content=r.get("content"),
                    retrievability=r.get("retrievability", 0.5),
                    metadata=r.get("metadata", {}),
                    source=r.get("metadata", {}).get("source", "unknown")
                )
                for r in results
            ]
        
        except Exception as e:
            # Graceful degradation - memory unavailable
            print(f"Warning: Memory query failed: {e}")
            return []
    
    def _extract_keywords(self, description: str, max_words: int = 20) -> str:
        """Extract searchable keywords from ticket description."""
        words = description.split()[:max_words]
        return " ".join(words)
    
    def _build_context(self, ticket: dict) -> dict:
        """Build encoding specificity context for Memory search."""
        context = {}
        
        if project := ticket.get("project"):
            context["project"] = project
        
        if domain := ticket.get("domain"):
            context["domain"] = domain
        
        if station := ticket.get("station"):
            context["station"] = station
        
        # Detect language from description
        if language := self._detect_language(ticket.get("description", "")):
            context["language"] = language
        
        return context
    
    def _detect_language(self, description: str) -> Optional[str]:
        """Detect programming language from description."""
        description_lower = description.lower()
        
        language_patterns = {
            "python": ["fastapi", "django", "flask", "pytest", "asyncio"],
            "typescript": ["typescript", "react", "next.js", "express", "node"],
            "rust": ["rust", "cargo", "tokio"],
            "sql": ["database", "postgres", "mysql", "schema", "sql"],
            "go": ["golang", "go", "grpc"],
        }
        
        for language, keywords in language_patterns.items():
            if any(kw in description_lower for kw in keywords):
                return language
        
        return None
```

### Step 2: Add Briefing Formatter

Create `/Users/dru/DEV/paradise-city/factory/memory_briefing.py`:

```python
#!/usr/bin/env python3
"""
Working Memory Formatter - Makes memories agent-readable.
"""

from dataclasses import dataclass
from typing import List, Optional


@dataclass
class MemoryBrief:
    """Formatted memory for agent briefing."""
    priority: str  # critical, high, medium, low
    memory: str    # The insight
    source: str    # Where it came from
    reason: str    # Why it matters
    confidence: float  # FSRS-6 score


class WorkingMemoryFormatter:
    """Formats memory search results for agent consumption."""
    
    def format_search_results(
        self,
        search_results: list,
        station: Optional[str] = None
    ) -> List[MemoryBrief]:
        """
        Convert memory search results to briefing format.
        
        Args:
            search_results: From memory.search()
            station: Optional station for additional filtering
        
        Returns:
            List of MemoryBrief objects, sorted by priority
        """
        briefs = []
        
        for rank, result in enumerate(search_results):
            retrievability = result.retrievability if hasattr(result, 'retrievability') else 0.5
            
            brief = MemoryBrief(
                priority=self._rank_priority(rank, retrievability),
                memory=result.content if hasattr(result, 'content') else str(result),
                source=result.source if hasattr(result, 'source') else "unknown",
                reason=self._explain_relevance(result),
                confidence=retrievability
            )
            briefs.append(brief)
        
        # Sort by priority (critical first)
        priority_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        briefs.sort(key=lambda b: priority_order.get(b.priority, 99))
        
        return briefs
    
    def _rank_priority(self, rank: int, retrievability: float) -> str:
        """Determine priority based on rank and retrievability."""
        if rank < 3 and retrievability > 0.8:
            return "critical"
        elif rank < 5 and retrievability > 0.7:
            return "high"
        elif retrievability > 0.6:
            return "medium"
        else:
            return "low"
    
    def _explain_relevance(self, result) -> str:
        """Explain why this memory is relevant."""
        metadata = result.metadata if hasattr(result, 'metadata') else {}
        success = metadata.get("success")
        
        if success is True:
            return "Pattern that led to success in similar work"
        elif success is False:
            return "Common failure pattern to avoid"
        
        source = metadata.get("source", "")
        if "escalation" in source:
            return "Previously triggered escalation - handle carefully"
        
        return "Related pattern from past work"
    
    def format_system_message(self, briefs: List[MemoryBrief]) -> str:
        """Format briefs into system message for agent."""
        if not briefs:
            return ""
        
        sections = []
        
        # Critical patterns (highest priority)
        critical = [b for b in briefs if b.priority == "critical"]
        if critical:
            sections.append("## Critical Patterns (High Confidence)\n")
            for b in critical:
                sections.append(f"- **{b.memory}** (confidence: {b.confidence:.0%})")
                sections.append(f"  Reason: {b.reason}\n")
        
        # High priority insights
        high = [b for b in briefs if b.priority == "high"]
        if high:
            sections.append("\n## Important Insights\n")
            for b in high:
                sections.append(f"- {b.memory}")
                sections.append(f"  ({b.reason})\n")
        
        # Failure patterns
        failures = [b for b in briefs if "failure" in b.reason.lower()]
        if failures:
            sections.append("\n## Failure Patterns to Avoid\n")
            for b in failures:
                sections.append(f"- ⚠️ {b.memory}")
                sections.append(f"  (Source: {b.source})\n")
        
        return "".join(sections)


def inject_memory_into_briefing(briefing: dict, briefs: List[MemoryBrief]) -> dict:
    """Inject working memory into a briefing dict."""
    if not briefs:
        return briefing
    
    formatter = WorkingMemoryFormatter()
    
    # Add memory section
    briefing["working_memory"] = [
        {
            "priority": b.priority,
            "memory": b.memory,
            "reason": b.reason,
            "confidence": b.confidence,
            "source": b.source
        }
        for b in briefs
    ]
    
    # Add system message
    system_message = formatter.format_system_message(briefs)
    if system_message:
        briefing["memory_system_message"] = system_message
        briefing["memory_injection_enabled"] = True
    
    return briefing
```

### Step 3: Update Agent Spawn Function

Update `/Users/dru/DEV/paradise-city/factory/orchestrator.py`:

```python
# In the spawn() or equivalent function:

def spawn_agent_with_memory(self, ticket: dict, briefing: dict) -> "AgentProcess":
    """
    Spawn an agent with memory injection.
    
    New flow:
    1. Build standard briefing
    2. Query memory for relevant patterns
    3. Format memories for briefing
    4. Inject into briefing
    5. Spawn agent (unchanged)
    """
    
    # Step 1: Standard briefing (unchanged)
    if not briefing:
        briefing = self._build_briefing(ticket)
    
    # Step 2: Query memory
    try:
        from factory.memory_query import MemoryQueryBuilder
        from factory.memory_briefing import WorkingMemoryFormatter, inject_memory_into_briefing
        
        query_builder = MemoryQueryBuilder()
        search_results = query_builder.query_for_ticket(ticket, limit=10)
        
        if search_results:
            # Step 3: Format for briefing
            formatter = WorkingMemoryFormatter()
            briefs = formatter.format_search_results(search_results, ticket.get("station"))
            
            # Step 4: Inject into briefing
            briefing = inject_memory_into_briefing(briefing, briefs)
            
            # Log injection for observability
            print(f"[Memory Injection] Injected {len(briefs)} memories into {ticket.get('id')}")
    
    except Exception as e:
        # Graceful degradation - spawn proceeds without memory
        print(f"Warning: Memory injection failed: {e}")
        briefing["memory_injection_enabled"] = False
    
    # Step 5: Spawn agent (existing code)
    return self.spawn(ticket, briefing)


# Alternatively, create a wrapper:
async def spawn_with_context_and_memory(self, ticket: dict) -> "AgentProcess":
    """High-level spawn that handles all context + memory."""
    briefing = {}
    
    # Add context
    briefing["ticket_id"] = ticket.get("id")
    briefing["description"] = ticket.get("description")
    briefing["success_criteria"] = ticket.get("success_criteria", [])
    briefing["assigned_station"] = ticket.get("station")
    
    # Add memory
    return self.spawn_agent_with_memory(ticket, briefing)
```

---

## Wiring It Together: End-to-End

### Full Integration Example

```python
# factory/lifecycle.py (updated)

from factory.memory_query import MemoryQueryBuilder
from factory.memory_briefing import WorkingMemoryFormatter, inject_memory_into_briefing
from memory import Memory


class TicketLifecycle:
    """Manages ticket from spawn to completion."""
    
    def __init__(self):
        self.memory = Memory()
    
    async def execute_ticket(self, ticket: dict) -> dict:
        """Execute a ticket with full lifecycle."""
        
        # 1. Build briefing with memory injection
        briefing = await self._build_briefing_with_memory(ticket)
        
        # 2. Spawn agent with briefing
        agent = await self.factory.spawn_agent_with_memory(ticket, briefing)
        
        # 3. Wait for completion
        result = await agent.wait_for_completion()
        
        # 4. Persist outcome
        from factory.memory_integration import persist_outcome
        persist_outcome(ticket, result, success=True)
        
        # 5. REINFORCE consulted memories
        await self._reinforce_memories(ticket, briefing, success=True)
        
        return result
    
    async def _build_briefing_with_memory(self, ticket: dict) -> dict:
        """Build briefing and inject relevant memories."""
        briefing = self._standard_briefing(ticket)
        
        try:
            # Query memory
            query_builder = MemoryQueryBuilder()
            search_results = query_builder.query_for_ticket(ticket, limit=10)
            
            if search_results:
                # Format and inject
                formatter = WorkingMemoryFormatter()
                briefs = formatter.format_search_results(search_results)
                briefing = inject_memory_into_briefing(briefing, briefs)
                
                # Store for later reinforcement
                ticket["_injected_memories"] = [
                    {"id": r.memory_id, "priority": b.priority}
                    for r, b in zip(search_results, briefs)
                ]
        
        except Exception as e:
            print(f"Memory injection failed: {e}")
            briefing["memory_injection_enabled"] = False
        
        return briefing
    
    async def _reinforce_memories(self, ticket: dict, briefing: dict, success: bool):
        """Reinforce memories that were consulted."""
        injected_memories = ticket.get("_injected_memories", [])
        
        if not injected_memories:
            return
        
        for memory_info in injected_memories:
            memory_id = memory_info.get("id")
            priority = memory_info.get("priority")
            
            # Rating based on success and priority
            if success:
                rating = 4 if priority == "critical" else 3
            else:
                rating = 2 if priority == "critical" else 3
            
            try:
                self.memory.review(memory_id, rating=rating)
                print(f"Reinforced memory {memory_id} with rating {rating}")
            
            except Exception as e:
                print(f"Failed to reinforce memory {memory_id}: {e}")
    
    def _standard_briefing(self, ticket: dict) -> dict:
        """Build standard briefing dict."""
        return {
            "ticket_id": ticket.get("id"),
            "description": ticket.get("description"),
            "project": ticket.get("project"),
            "domain": ticket.get("domain"),
            "station": ticket.get("station"),
            "success_criteria": ticket.get("success_criteria", []),
            "priority": ticket.get("priority", "normal"),
        }
```

---

## Testing Strategy

### Unit Tests

```python
# factory/tests/test_memory_query.py

import pytest
from factory.memory_query import MemoryQueryBuilder


def test_query_extracts_keywords():
    """Test keyword extraction from ticket description."""
    builder = MemoryQueryBuilder()
    
    description = "Implement OAuth authentication for admin users"
    keywords = builder._extract_keywords(description)
    
    assert "OAuth" in keywords
    assert "authentication" in keywords


def test_query_detects_language():
    """Test language detection."""
    builder = MemoryQueryBuilder()
    
    description = "Create FastAPI endpoint for user registration"
    language = builder._detect_language(description)
    
    assert language == "python"


def test_query_builds_context():
    """Test context building for encoding specificity."""
    builder = MemoryQueryBuilder()
    
    ticket = {
        "project": "weed-app",
        "domain": "auth",
        "station": "builder",
        "description": "FastAPI OAuth setup"
    }
    
    context = builder._build_context(ticket)
    
    assert context["project"] == "weed-app"
    assert context["domain"] == "auth"
    assert context["language"] == "python"


# factory/tests/test_memory_briefing.py

import pytest
from factory.memory_briefing import WorkingMemoryFormatter, MemoryBrief


def test_format_ranks_by_retrievability():
    """Test memory ranking by retrievability score."""
    formatter = WorkingMemoryFormatter()
    
    briefs = formatter._rank_priority(rank=0, retrievability=0.95)
    assert briefs == "critical"
    
    briefs = formatter._rank_priority(rank=2, retrievability=0.75)
    assert briefs == "high"
    
    briefs = formatter._rank_priority(rank=10, retrievability=0.35)
    assert briefs == "low"


def test_format_explains_relevance():
    """Test relevance explanation."""
    formatter = WorkingMemoryFormatter()
    
    result_success = {
        "metadata": {"success": True}
    }
    reason = formatter._explain_relevance(result_success)
    assert "success" in reason.lower()
    
    result_failure = {
        "metadata": {"success": False}
    }
    reason = formatter._explain_relevance(result_failure)
    assert "failure" in reason.lower()


def test_system_message_format():
    """Test system message formatting."""
    formatter = WorkingMemoryFormatter()
    
    briefs = [
        MemoryBrief(
            priority="critical",
            memory="Routes must be ordered: static before dynamic",
            source="ticket-042",
            reason="Pattern from success",
            confidence=0.95
        ),
        MemoryBrief(
            priority="high",
            memory="OAuth requires 3 phases",
            source="ticket-038",
            reason="Related to current work",
            confidence=0.85
        )
    ]
    
    message = formatter.format_system_message(briefs)
    
    assert "Critical" in message
    assert "Routes must be ordered" in message
    assert "95%" in message
```

### Integration Tests

```python
# factory/tests/test_memory_injection_e2e.py

import pytest
import asyncio
from factory.lifecycle import TicketLifecycle


@pytest.mark.asyncio
async def test_end_to_end_memory_injection():
    """Test full spawn-to-completion cycle with memory."""
    
    lifecycle = TicketLifecycle()
    
    # Ticket 1: OAuth implementation
    ticket1 = {
        "id": "TICKET-001",
        "description": "Implement OAuth authentication",
        "project": "weed-app",
        "domain": "auth",
        "station": "builder",
        "success_criteria": ["Tokens validate", "Expiration works"],
    }
    
    # Execute (this writes memory)
    result1 = await lifecycle.execute_ticket(ticket1)
    assert result1["status"] == "completed"
    
    # Memory should be written
    from memory import Memory
    m = Memory()
    recent = m.recent(limit=1)
    assert len(recent) > 0
    assert "OAuth" in recent[0]["content"]
    
    # Ticket 2: Similar OAuth work
    ticket2 = {
        "id": "TICKET-002",
        "description": "Add OAuth to admin panel",
        "project": "weed-app",
        "domain": "auth",
        "station": "builder",
    }
    
    # Build briefing for ticket 2
    briefing2 = await lifecycle._build_briefing_with_memory(ticket2)
    
    # Should have memory injection enabled
    assert briefing2.get("memory_injection_enabled") == True
    
    # Should contain memories from ticket 1
    working_memory = briefing2.get("working_memory", [])
    assert len(working_memory) > 0
    
    # First memory should be high-priority (recent, relevant)
    assert working_memory[0]["priority"] in ("critical", "high")
```

---

## Monitoring & Metrics

Create `/Users/dru/DEV/paradise-city/factory/memory_metrics.py`:

```python
#!/usr/bin/env python3
"""
Memory Injection Metrics - Observability for the memory system.
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional
import json


@dataclass
class MemoryInjectionMetrics:
    """Metrics for memory injection performance."""
    
    timestamp: datetime = field(default_factory=datetime.now)
    
    # Query metrics
    queries_attempted: int = 0
    queries_successful: int = 0
    queries_failed: int = 0
    query_latency_ms: list[float] = field(default_factory=list)
    
    # Injection metrics
    tickets_injected: int = 0
    avg_memories_injected: float = 0.0
    critical_memories_injected: int = 0
    
    # Reinforcement metrics
    memories_reinforced: int = 0
    reinforcement_ratings: dict[int, int] = field(default_factory=lambda: {1: 0, 2: 0, 3: 0, 4: 0})
    
    # Effectiveness metrics
    first_try_success_rate: float = 0.0  # % of tickets succeeding without retry
    cost_reduction_pct: float = 0.0      # % cost savings vs baseline
    turns_reduction_pct: float = 0.0     # % turn reduction vs baseline


class MetricsCollector:
    """Collects memory injection metrics."""
    
    def __init__(self, data_dir: Optional[Path] = None):
        if data_dir is None:
            data_dir = Path.home() / ".autonomous" / "paradise-city" / "factory" / "metrics"
        
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.metrics = MemoryInjectionMetrics()
    
    def record_query(self, latency_ms: float, success: bool):
        """Record a memory query."""
        self.metrics.queries_attempted += 1
        self.metrics.query_latency_ms.append(latency_ms)
        
        if success:
            self.metrics.queries_successful += 1
        else:
            self.metrics.queries_failed += 1
    
    def record_injection(self, num_memories: int, num_critical: int):
        """Record memory injection into briefing."""
        self.metrics.tickets_injected += 1
        self.metrics.critical_memories_injected += num_critical
        
        # Update average
        total = self.metrics.critical_memories_injected
        count = self.metrics.tickets_injected
        self.metrics.avg_memories_injected = total / count if count > 0 else 0
    
    def record_reinforcement(self, rating: int):
        """Record memory reinforcement."""
        self.metrics.memories_reinforced += 1
        self.metrics.reinforcement_ratings[rating] = \
            self.metrics.reinforcement_ratings.get(rating, 0) + 1
    
    def save(self) -> Path:
        """Save metrics to disk."""
        timestamp = datetime.now().isoformat().replace(":", "-")
        path = self.data_dir / f"metrics-{timestamp}.json"
        
        data = {
            "timestamp": self.metrics.timestamp.isoformat(),
            "queries": {
                "attempted": self.metrics.queries_attempted,
                "successful": self.metrics.queries_successful,
                "failed": self.metrics.queries_failed,
                "latency_p95_ms": sorted(self.metrics.query_latency_ms)[-int(len(self.metrics.query_latency_ms) * 0.05)]
                    if self.metrics.query_latency_ms else 0,
            },
            "injection": {
                "tickets_injected": self.metrics.tickets_injected,
                "avg_memories_per_ticket": self.metrics.avg_memories_injected,
                "critical_total": self.metrics.critical_memories_injected,
            },
            "reinforcement": {
                "total_reinforced": self.metrics.memories_reinforced,
                "by_rating": self.metrics.reinforcement_ratings,
            }
        }
        
        path.write_text(json.dumps(data, indent=2))
        print(f"Metrics saved to {path}")
        return path


# Global metrics collector
_metrics = None

def get_metrics_collector() -> MetricsCollector:
    """Get or create global metrics collector."""
    global _metrics
    if _metrics is None:
        _metrics = MetricsCollector()
    return _metrics


def print_metrics_summary():
    """Print summary of current metrics."""
    m = get_metrics_collector()
    
    print(f"""
Memory Injection Metrics
========================

Queries:
  Attempted: {m.metrics.queries_attempted}
  Successful: {m.metrics.queries_successful}
  Failed: {m.metrics.queries_failed}
  Success Rate: {m.metrics.queries_successful / max(m.metrics.queries_attempted, 1) * 100:.1f}%
  Latency (ms): {sum(m.metrics.query_latency_ms) / len(m.metrics.query_latency_ms):.1f} avg

Injection:
  Tickets Injected: {m.metrics.tickets_injected}
  Avg Memories/Ticket: {m.metrics.avg_memories_injected:.1f}
  Critical Memories: {m.metrics.critical_memories_injected}

Reinforcement:
  Total Reinforced: {m.metrics.memories_reinforced}
  By Rating: {m.metrics.reinforcement_ratings}
""")
```

---

## Configuration File

Create `/Users/dru/DEV/paradise-city/factory/config/memory_injection.json`:

```json
{
  "enabled": true,
  "search": {
    "limit": 10,
    "include_dormant": true,
    "mode": "hybrid",
    "context_boost": 1.5,
    "timeout_ms": 1000
  },
  "briefing": {
    "max_memories": 5,
    "min_retrievability": 0.40,
    "priority_thresholds": {
      "critical": 0.85,
      "high": 0.70,
      "medium": 0.55,
      "low": 0.40
    }
  },
  "reinforcement": {
    "enabled": true,
    "success_rating": 4,
    "partial_success_rating": 3,
    "failure_rating": 2,
    "critical_failure_rating": 1
  },
  "observability": {
    "log_searches": true,
    "log_injections": true,
    "log_reinforcement": true,
    "metrics_dir": "~/.autonomous/paradise-city/factory/metrics"
  }
}
```

---

## Checklist for Integration

- [ ] Create `factory/memory_query.py`
- [ ] Create `factory/memory_briefing.py`
- [ ] Update `factory/orchestrator.py` with `spawn_agent_with_memory()`
- [ ] Update `factory/lifecycle.py` with reinforcement loop
- [ ] Create `factory/memory_metrics.py`
- [ ] Create `factory/config/memory_injection.json`
- [ ] Add unit tests to `factory/tests/test_memory_*.py`
- [ ] Add integration test to `factory/tests/test_memory_injection_e2e.py`
- [ ] Update `factory/PROTOCOL.md` with memory injection section
- [ ] Test end-to-end with 3 sequential tickets
- [ ] Verify metrics collection
- [ ] Deploy to production

---

## Success Validation

Run this after integration:

```bash
# 1. Unit tests
pytest factory/tests/test_memory_query.py -v
pytest factory/tests/test_memory_briefing.py -v

# 2. Integration test
pytest factory/tests/test_memory_injection_e2e.py -v

# 3. Metrics check
python -c "from factory.memory_metrics import print_metrics_summary; print_metrics_summary()"

# 4. Manual test: Spawn ticket with memory
python factory/orchestrator.py spawn TICKET-TEST-001 "Implement OAuth" --memory-injection
```

Expected output:
```
Memory Injection Metrics
========================

Queries:
  Attempted: 3
  Successful: 3
  Failed: 0
  Success Rate: 100.0%
  Latency (ms): 45.2 avg

Injection:
  Tickets Injected: 3
  Avg Memories/Ticket: 5.0
  Critical Memories: 6

Reinforcement:
  Total Reinforced: 15
  By Rating: {1: 0, 2: 0, 3: 5, 4: 10}
```

This indicates:
✅ Memory queries working
✅ Injection successful (5 memories per ticket)
✅ Reinforcement loop active (ratings recorded)
✅ Ready for production

