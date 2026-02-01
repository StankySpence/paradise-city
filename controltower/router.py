#!/usr/bin/env python3
"""
Control Tower Router

Routes work to appropriate buildings and stations based on:
- Work description analysis
- Priority detection
- Dependency analysis
- Station capabilities

Extracted from Factory orchestrator to centralize routing decisions.
"""

import hashlib
import json
import re
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional

# Import performance profiling
try:
    from .performance import profile_function
except ImportError:
    # Fallback if performance module not available
    def profile_function(name=None):
        def decorator(func):
            return func
        return decorator


# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

CONTROLTOWER_ROOT = Path.home() / ".autonomous" / "controltower"
CONFIG_DIR = CONTROLTOWER_ROOT / "config"
FACTORY_CONFIG_DIR = Path.home() / ".autonomous" / "factory" / "config"

# Cache configuration
CACHE_TTL_SECONDS = 300  # 5 minutes
MAX_CACHE_SIZE = 1000  # Maximum number of cached entries


class Priority(Enum):
    """Work priority levels."""
    P0 = 0  # FIRE - Drop everything
    P1 = 1  # Urgent - Next in queue
    P2 = 2  # Normal - Standard FIFO
    P3 = 3  # Background - Only when idle


@dataclass
class RoutingDecision:
    """Result of routing analysis."""
    primary_building: str           # "factory", "testtrack", "repairshop", etc.
    primary_station: Optional[str]  # For factory: "builder", "researcher", etc.
    supporting_buildings: list[str] # Buildings that may be needed
    routing_reason: str             # Why this routing
    priority: Priority              # P0-P3
    estimated_complexity: str       # "simple", "medium", "complex"
    dependencies: list[str]         # Other work items needed
    confidence: float               # 0.0-1.0 routing confidence

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "primary_building": self.primary_building,
            "primary_station": self.primary_station,
            "supporting_buildings": self.supporting_buildings,
            "routing_reason": self.routing_reason,
            "priority": self.priority.name,
            "estimated_complexity": self.estimated_complexity,
            "dependencies": self.dependencies,
            "confidence": self.confidence,
        }


# ─────────────────────────────────────────────────────────────────────────────
# WORK ROUTER
# ─────────────────────────────────────────────────────────────────────────────

class WorkRouter:
    """Routes work to appropriate buildings and stations."""

    def __init__(self):
        """Initialize router with configuration."""
        self.buildings = self._load_buildings()
        self.routing_rules = self._load_routing_rules()
        self.priorities_config = self._load_priorities()
        self.stations_config = self._load_stations()
        
        # Routing decision cache: {cache_key: (decision, timestamp)}
        self._routing_cache: dict[str, tuple[RoutingDecision, float]] = {}
        self._cache_hits = 0
        self._cache_misses = 0

    def _load_buildings(self) -> dict:
        """Load building capabilities configuration."""
        path = CONFIG_DIR / "buildings.json"
        if path.exists():
            return json.loads(path.read_text())
        
        # Default building configuration
        return {
            "factory": {
                "capabilities": ["implement", "build", "create", "add", "modify"],
                "stations": ["builder", "researcher", "verifier", "integrator"],
                "max_concurrent_tickets": 10,
                "cost_per_hour": 5.0,
                "accepts_execution_plans": True
            },
            "testtrack": {
                "capabilities": ["test", "verify", "validate", "check"],
                "max_concurrent_tests": 5,
                "cost_per_hour": 2.0,
                "accepts_execution_plans": False
            },
            "repairshop": {
                "capabilities": ["fix", "debug", "repair", "diagnose"],
                "max_concurrent_cases": 3,
                "cost_per_hour": 3.0,
                "accepts_execution_plans": False
            }
        }

    def _load_routing_rules(self) -> dict:
        """Load routing rules configuration."""
        path = CONFIG_DIR / "routing_rules.json"
        if path.exists():
            return json.loads(path.read_text())
        
        # Default routing rules
        return {
            "patterns": [
                {
                    "pattern": "implement|add|create|build",
                    "building": "factory",
                    "confidence": 0.9,
                    "keywords": ["feature", "functionality", "component"]
                },
                {
                    "pattern": "test|verify|validate",
                    "building": "testtrack",
                    "confidence": 0.9,
                    "keywords": ["test", "spec", "validation"]
                },
                {
                    "pattern": "fix|debug|repair",
                    "building": "repairshop",
                    "confidence": 0.9,
                    "keywords": ["bug", "error", "issue"]
                },
                {
                    "pattern": "research|learn|document",
                    "building": "library",
                    "confidence": 0.8,
                    "keywords": ["research", "documentation", "learning"]
                }
            ],
            "default_building": "factory",
            "multi_building_keywords": ["integrate", "end-to-end", "full-stack"]
        }

    def _load_priorities(self) -> dict:
        """Load priority configuration."""
        # Try Control Tower config first, fall back to Factory config
        path = CONFIG_DIR / "priorities.json"
        if not path.exists():
            path = FACTORY_CONFIG_DIR / "priorities.json"
        
        if path.exists():
            return json.loads(path.read_text())
        
        # Default priorities
        return {
            "levels": {
                "P0": {"name": "FIRE"},
                "P1": {"name": "Urgent"},
                "P2": {"name": "Normal"},
                "P3": {"name": "Background"}
            },
            "default": "P2",
            "keywords": {
                "P0": ["fire", "emergency", "critical", "broken", "down"],
                "P1": ["urgent", "asap", "blocking", "today"],
                "P3": ["whenever", "low priority", "nice to have", "backlog"]
            }
        }

    def _load_stations(self) -> dict:
        """Load station configuration from Factory."""
        path = FACTORY_CONFIG_DIR / "stations.json"
        if path.exists():
            return json.loads(path.read_text())
        
        # Default stations
        return {
            "stations": {},
            "routing_rules": []
        }

    def _generate_cache_key(self, description: str, context: Optional[dict]) -> str:
        """Generate a cache key for routing decisions."""
        # Create a stable hash from description and relevant context
        # Use the full description (not lowercased) to ensure uniqueness
        context_str = ""
        if context:
            # Only include context fields that affect routing
            relevant_keys = ["priority", "dependencies"]
            relevant_context = {k: v for k, v in context.items() if k in relevant_keys}
            context_str = json.dumps(relevant_context, sort_keys=True)
        
        # Use full description to ensure different descriptions get different cache keys
        cache_input = f"{description}:{context_str}"
        return hashlib.md5(cache_input.encode()).hexdigest()
    
    def _get_cached_decision(self, cache_key: str) -> Optional[RoutingDecision]:
        """Get a cached routing decision if still valid."""
        if cache_key in self._routing_cache:
            decision, timestamp = self._routing_cache[cache_key]
            age = time.time() - timestamp
            
            if age < CACHE_TTL_SECONDS:
                self._cache_hits += 1
                return decision
            else:
                # Expired, remove from cache
                del self._routing_cache[cache_key]
        
        self._cache_misses += 1
        return None
    
    def _cache_decision(self, cache_key: str, decision: RoutingDecision) -> None:
        """Cache a routing decision."""
        # Implement simple LRU by removing oldest entries if cache is full
        if len(self._routing_cache) >= MAX_CACHE_SIZE:
            # Remove oldest 10% of entries
            sorted_entries = sorted(self._routing_cache.items(), key=lambda x: x[1][1])
            entries_to_remove = int(MAX_CACHE_SIZE * 0.1)
            for key, _ in sorted_entries[:entries_to_remove]:
                del self._routing_cache[key]
        
        self._routing_cache[cache_key] = (decision, time.time())
    
    def get_cache_stats(self) -> dict:
        """Get cache statistics."""
        total_requests = self._cache_hits + self._cache_misses
        hit_rate = self._cache_hits / total_requests if total_requests > 0 else 0.0
        
        return {
            "cache_size": len(self._routing_cache),
            "cache_hits": self._cache_hits,
            "cache_misses": self._cache_misses,
            "hit_rate": hit_rate,
            "ttl_seconds": CACHE_TTL_SECONDS,
            "max_size": MAX_CACHE_SIZE,
        }
    
    def clear_cache(self) -> None:
        """Clear the routing cache."""
        self._routing_cache.clear()
        self._cache_hits = 0
        self._cache_misses = 0

    @profile_function("router.route_work")
    def route_work(self, description: str, context: Optional[dict] = None) -> RoutingDecision:
        """
        Route work to appropriate building and station.
        
        Args:
            description: Work description
            context: Optional context (priority hint, dependencies, etc.)
        
        Returns:
            RoutingDecision with routing details
        """
        context = context or {}
        
        # Check cache first
        cache_key = self._generate_cache_key(description, context)
        cached_decision = self._get_cached_decision(cache_key)
        if cached_decision:
            return cached_decision
        
        # Cache miss - compute routing decision
        desc_lower = description.lower()
        
        # Detect priority
        priority = self.detect_priority(description, context.get("priority"))
        
        # Route to building
        building, confidence, reason = self._route_to_building(desc_lower)
        
        # Route to station (if factory)
        station = None
        if building == "factory":
            station = self.route_to_factory_station(description)
        
        # Analyze dependencies
        dependencies = self.analyze_dependencies(description, context)
        
        # Determine supporting buildings
        supporting = self._determine_supporting_buildings(desc_lower, building)
        
        # Estimate complexity
        complexity = self._estimate_complexity(description, dependencies)
        
        decision = RoutingDecision(
            primary_building=building,
            primary_station=station,
            supporting_buildings=supporting,
            routing_reason=reason,
            priority=priority,
            estimated_complexity=complexity,
            dependencies=dependencies,
            confidence=confidence
        )
        
        # Cache the decision
        self._cache_decision(cache_key, decision)
        
        return decision

    @profile_function("router.route_to_building")
    def _route_to_building(self, description: str) -> tuple[str, float, str]:
        """
        Determine which building should handle the work.
        
        Returns:
            (building_name, confidence, reason)
        """
        # Check routing patterns
        for pattern_rule in self.routing_rules.get("patterns", []):
            if re.search(pattern_rule["pattern"], description):
                building = pattern_rule["building"]
                confidence = pattern_rule.get("confidence", 0.8)
                reason = f"Matched pattern: {pattern_rule['pattern']}"
                return building, confidence, reason
        
        # Default to factory
        default = self.routing_rules.get("default_building", "factory")
        return default, 0.5, "Default routing (no pattern match)"

    def route_to_factory_station(self, description: str) -> str:
        """
        Route work to appropriate Factory station.
        
        Args:
            description: Work description
        
        Returns:
            Station name (e.g., "builder", "researcher")
        """
        desc_lower = description.lower()
        
        # Check station routing rules
        for rule in self.stations_config.get("routing_rules", []):
            if re.search(rule["pattern"], desc_lower):
                return rule["station"]
        
        # Default to builder station
        return "builder"

    @profile_function("router.detect_priority")
    def detect_priority(self, description: str, priority_hint: Optional[str] = None) -> Priority:
        """
        Detect work priority from description and hints.
        
        Args:
            description: Work description
            priority_hint: Optional explicit priority (P0-P3)
        
        Returns:
            Priority enum value
        """
        # Use explicit priority if provided
        if priority_hint:
            try:
                return Priority[priority_hint]
            except KeyError:
                pass
        
        # Detect from keywords
        desc_lower = description.lower()
        for level, keywords in self.priorities_config.get("keywords", {}).items():
            for keyword in keywords:
                if keyword in desc_lower:
                    return Priority[level]
        
        # Default priority
        default = self.priorities_config.get("default", "P2")
        return Priority[default]

    def analyze_dependencies(self, description: str, context: dict) -> list[str]:
        """
        Analyze work dependencies.
        
        Args:
            description: Work description
            context: Additional context
        
        Returns:
            List of dependency identifiers
        """
        dependencies = []
        
        # Explicit dependencies from context
        if "dependencies" in context:
            dependencies.extend(context["dependencies"])
        
        # Detect implicit dependencies from description
        desc_lower = description.lower()
        
        # Research dependency
        if any(kw in desc_lower for kw in ["research", "investigate", "find out"]):
            dependencies.append("research")
        
        # Integration dependency
        if any(kw in desc_lower for kw in ["integrate", "connect", "wire"]):
            dependencies.append("integration")
        
        # Testing dependency
        if any(kw in desc_lower for kw in ["test", "verify", "validate"]):
            dependencies.append("testing")
        
        return dependencies

    def _determine_supporting_buildings(self, description: str, primary: str) -> list[str]:
        """Determine which supporting buildings may be needed."""
        supporting = []
        
        # Check for multi-building keywords
        multi_keywords = self.routing_rules.get("multi_building_keywords", [])
        if any(kw in description for kw in multi_keywords):
            # May need multiple buildings
            if primary != "factory":
                supporting.append("factory")
            if primary != "testtrack" and any(kw in description for kw in ["test", "verify"]):
                supporting.append("testtrack")
        
        return supporting

    def _estimate_complexity(self, description: str, dependencies: list[str]) -> str:
        """Estimate work complexity."""
        # Simple heuristics
        word_count = len(description.split())
        dep_count = len(dependencies)
        
        # Check for complexity indicators
        complexity_keywords = ["comprehensive", "system", "multiple", "integrate", "oauth", "role-based"]
        has_complex_keywords = any(kw in description.lower() for kw in complexity_keywords)
        
        if word_count < 5 and dep_count == 0:
            return "simple"
        elif word_count > 20 or dep_count > 2 or has_complex_keywords:
            return "complex"
        elif word_count > 8 or dep_count > 0:
            return "medium"
        else:
            return "simple"


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Control Tower Router")
    parser.add_argument("description", help="Work description to route")
    parser.add_argument("--priority", "-p", choices=["P0", "P1", "P2", "P3"],
                       help="Explicit priority")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    
    args = parser.parse_args()
    
    router = WorkRouter()
    context = {}
    if args.priority:
        context["priority"] = args.priority
    
    decision = router.route_work(args.description, context)
    
    if args.json:
        print(json.dumps(decision.to_dict(), indent=2))
    else:
        print(f"Building: {decision.primary_building}")
        if decision.primary_station:
            print(f"Station: {decision.primary_station}")
        print(f"Priority: {decision.priority.name}")
        print(f"Complexity: {decision.estimated_complexity}")
        print(f"Confidence: {decision.confidence:.2f}")
        print(f"Reason: {decision.routing_reason}")
        if decision.dependencies:
            print(f"Dependencies: {', '.join(decision.dependencies)}")
        if decision.supporting_buildings:
            print(f"Supporting: {', '.join(decision.supporting_buildings)}")
