"""
Street Sweeper Health Checks.

Individual health check modules for different aspects of Paradise City.
"""

from . import buildings
from . import state
from . import budget
from . import orphans
from . import self_health      # Gap 7.3
from . import agent_validation  # Gaps 3.2, 3.3
from . import import_validation  # Import resolution check
from . import terminology       # Kitchen -> Factory term checker
from . import cartography       # Building diagram generation
from . import execution_pipeline  # Phase 6: Factory → Immigration pipeline
from . import data_flow           # Phase 6: Completion → Feedback → Trust → Memory
from . import jail_health         # Jail building health checks
from . import circuit_breakers    # Stream A: Circuit breaker monitoring
from . import token_budget        # Stream A: Token budget tracking
from . import traces              # Stream A: Trace file management
from . import deep                # Deep analysis: circular imports, dead code, credential leaks, deprecated APIs

__all__ = [
    "buildings",
    "state",
    "budget",
    "orphans",
    "self_health",
    "agent_validation",
    "import_validation",
    "terminology",
    "cartography",
    "execution_pipeline",
    "data_flow",
    "jail_health",
    "circuit_breakers",
    "token_budget",
    "traces",
    "deep",
]
