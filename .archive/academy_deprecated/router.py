#!/usr/bin/env python3
"""
Academy Router - Unified Mode + Model Selection.

Combines Port's model routing with Academy's mode selection into a single
intelligence layer. Academy now owns the full agent lifecycle:
- Reasoning mode selection (80 modes)
- Model/provider selection (Ollama, Gemini, Claude, Antigrav, Kiro)
- Sensitivity-based routing
- Cost optimization

USAGE:
    python router.py route --task "debug auth failure" --sensitivity internal
    python router.py execute --task "what is python"
    python router.py status

The Port building has been absorbed into Academy.
"""

import argparse
import json
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional, Dict, Any, List

# Add parent paths for imports
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import adapters with graceful fallback (from embassy building)
try:
    from embassy.ollama import OllamaAdapter
except ImportError:
    try:
        from embassies.ollama.adapter import OllamaAdapter  # Legacy path
    except ImportError:
        OllamaAdapter = None

try:
    from embassy.gemini import GeminiAdapter
except ImportError:
    try:
        from embassies.gemini.adapter import GeminiAdapter  # Legacy path
    except ImportError:
        GeminiAdapter = None

try:
    from embassy.claude import ClaudeAdapter
except ImportError:
    try:
        from embassies.claude.adapter import ClaudeAdapter  # Legacy path
    except ImportError:
        ClaudeAdapter = None

try:
    from embassy.antigrav import AntigravAdapter
except ImportError:
    try:
        from embassies.antigrav.adapter import AntigravAdapter  # Legacy path
    except ImportError:
        AntigravAdapter = None

try:
    from embassy.kiro import KiroAdapter
except ImportError:
    try:
        from embassies.kiro.adapter import KiroAdapter  # Legacy path
    except ImportError:
        KiroAdapter = None

try:
    from cost_tracker import CostTracker
except ImportError:
    CostTracker = None

# Import from immigration building (was assembly in Academy)
try:
    from immigration import SkillTree, AgentBuilder, SWARM_PROFILES
except ImportError:
    try:
        from assembly import SkillTree, AgentBuilder, SWARM_PROFILES  # Legacy path
    except ImportError:
        SkillTree = None
        AgentBuilder = None
        SWARM_PROFILES = {}


def audit_log(event: str, details: dict, level: str = "INFO"):
    """Simple audit logging."""
    pass  # Implement via security module if needed


class ModelProvider(Enum):
    """Available model providers."""
    OLLAMA = "ollama"
    GEMINI = "gemini"
    CLAUDE = "claude"
    ANTIGRAV = "antigrav"
    KIRO = "kiro"


class SensitivityLevel(Enum):
    """Data sensitivity levels for routing decisions."""
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"


class ComplexityLevel(Enum):
    """Task complexity levels."""
    TRIVIAL = "trivial"
    SIMPLE = "simple"
    MEDIUM = "medium"
    COMPLEX = "complex"


@dataclass
class ProviderConfig:
    """Configuration for a model provider."""
    provider: ModelProvider
    models: dict[str, dict]
    max_tokens: int
    supports_streaming: bool
    privacy_safe: bool
    enabled: bool = True
    endpoint: Optional[str] = None
    api_key_env: Optional[str] = None


@dataclass
class RoutingResult:
    """Result of unified routing."""
    provider: ModelProvider
    model: str
    mode_id: Optional[int]
    mode_preamble: Optional[str]
    complexity: ComplexityLevel
    estimated_cost: float
    is_local: bool


# Complexity indicators in prompts
COMPLEXITY_INDICATORS = {
    "complex": [
        "architect", "design system", "complex", "multiple systems", "integrate",
        "strategy", "comprehensive", "full implementation", "refactor entire",
        "multi-file", "architecture",
    ],
    "medium": [
        "analyze", "explain", "implement", "review", "compare", "debug",
        "feature", "add", "update", "modify",
    ],
    "simple": [
        "fix", "typo", "rename", "format", "lint", "single file",
    ],
    "trivial": [
        "what is", "define", "simple", "quick", "brief", "config",
    ],
}

# Default provider configurations
DEFAULT_PROVIDER_CONFIGS = {
    ModelProvider.OLLAMA: ProviderConfig(
        provider=ModelProvider.OLLAMA,
        models={
            "nemotron-3-nano": {"cost_per_1k": 0.0, "speed": "medium", "best_for": ["reasoning", "architecture"]},
            "llama3.2:3b": {"cost_per_1k": 0.0, "speed": "fast", "best_for": ["quick", "general"]},
            "codellama:7b": {"cost_per_1k": 0.0, "speed": "medium", "best_for": ["code", "implementation"]},
            "deepseek-r1:1.5b": {"cost_per_1k": 0.0, "speed": "fast", "best_for": ["syntax", "formatting"]},
        },
        max_tokens=8192,
        supports_streaming=True,
        privacy_safe=True,
    ),
    ModelProvider.GEMINI: ProviderConfig(
        provider=ModelProvider.GEMINI,
        models={
            "gemini-flash": {"cost_per_1k": 0.0001, "speed": "fast", "best_for": ["quick", "high_volume"]},
            "gemini-pro": {"cost_per_1k": 0.0005, "speed": "medium", "best_for": ["balanced"]},
        },
        max_tokens=32768,
        supports_streaming=True,
        privacy_safe=False,
        api_key_env="GEMINI_API_KEY",
    ),
    ModelProvider.CLAUDE: ProviderConfig(
        provider=ModelProvider.CLAUDE,
        models={
            "claude-haiku": {"cost_per_1k": 0.00025, "speed": "fast", "best_for": ["quick", "simple"]},
            "claude-sonnet": {"cost_per_1k": 0.003, "speed": "medium", "best_for": ["reasoning", "code"]},
            "claude-opus": {"cost_per_1k": 0.015, "speed": "slow", "best_for": ["critical", "architecture"]},
        },
        max_tokens=200000,
        supports_streaming=True,
        privacy_safe=False,
        api_key_env="ANTHROPIC_API_KEY",
    ),
    ModelProvider.ANTIGRAV: ProviderConfig(
        provider=ModelProvider.ANTIGRAV,
        models={"antigrav-default": {"cost_per_1k": 0.0, "speed": "medium"}},
        max_tokens=8192,
        supports_streaming=False,
        privacy_safe=True,
        enabled=False,
        endpoint="http://localhost:8080",
    ),
    ModelProvider.KIRO: ProviderConfig(
        provider=ModelProvider.KIRO,
        models={"kiro-default": {"cost_per_1k": 0.0, "speed": "medium"}},
        max_tokens=8192,
        supports_streaming=False,
        privacy_safe=True,
        enabled=False,
        endpoint="http://localhost:9000",
    ),
}


class AcademyRouter:
    """
    Unified routing for Paradise City.

    Combines:
    - Mode selection (80 reasoning modes from Academy)
    - Model selection (5 providers from Port)
    - Sensitivity-based routing
    - Cost optimization
    - Complexity assessment
    """

    def __init__(self, prefer_local: bool = True, config_path: Path = None):
        """Initialize the unified router."""
        self.prefer_local = prefer_local
        self.config_path = config_path or Path(__file__).parent / "config" / "providers.json"

        # Initialize components
        self.adapters: Dict[ModelProvider, Any] = {}
        self.cost_tracker: Optional[CostTracker] = None
        self.skill_tree = SkillTree() if SkillTree else None
        self.agent_builder = AgentBuilder() if AgentBuilder else None

        # Load configuration
        self.provider_configs = self._load_provider_configs()
        self._init_providers()

    def _load_provider_configs(self) -> Dict[ModelProvider, ProviderConfig]:
        """Load provider configurations."""
        configs = dict(DEFAULT_PROVIDER_CONFIGS)

        if self.config_path.exists():
            try:
                with open(self.config_path) as f:
                    data = json.load(f)

                for name, pconfig in data.get("providers", {}).items():
                    try:
                        provider = ModelProvider(name)
                        configs[provider] = ProviderConfig(
                            provider=provider,
                            models=pconfig.get("models", {}),
                            max_tokens=max(
                                m.get("max_context", 8192)
                                for m in pconfig.get("models", {}).values()
                            ) if pconfig.get("models") else 8192,
                            supports_streaming="streaming" in pconfig.get("capabilities", []),
                            privacy_safe=pconfig.get("privacy_safe", False),
                            enabled=pconfig.get("enabled", True),
                            endpoint=pconfig.get("config", {}).get("endpoint"),
                            api_key_env=pconfig.get("config", {}).get("api_key_env"),
                        )
                    except ValueError:
                        pass
            except (json.JSONDecodeError, IOError):
                pass

        return configs

    def _init_providers(self):
        """Initialize available providers."""
        # Initialize Ollama
        if OllamaAdapter and self._is_enabled(ModelProvider.OLLAMA):
            try:
                adapter = OllamaAdapter()
                health = adapter.health()
                if health.get("available"):
                    self.adapters[ModelProvider.OLLAMA] = adapter
            except Exception:
                pass

        # Initialize Gemini
        if GeminiAdapter and self._is_enabled(ModelProvider.GEMINI):
            try:
                adapter = GeminiAdapter()
                if adapter.health_check():
                    self.adapters[ModelProvider.GEMINI] = adapter
            except Exception:
                pass

        # Initialize Claude
        if ClaudeAdapter and self._is_enabled(ModelProvider.CLAUDE):
            try:
                adapter = ClaudeAdapter()
                if adapter.health_check():
                    self.adapters[ModelProvider.CLAUDE] = adapter
            except Exception:
                pass

        # Initialize Antigrav
        if AntigravAdapter and self._is_enabled(ModelProvider.ANTIGRAV):
            try:
                config = self.provider_configs.get(ModelProvider.ANTIGRAV)
                endpoint = config.endpoint if config else "http://localhost:8080"
                adapter = AntigravAdapter(endpoint=endpoint)
                if adapter.health_check():
                    self.adapters[ModelProvider.ANTIGRAV] = adapter
            except Exception:
                pass

        # Initialize Kiro
        if KiroAdapter and self._is_enabled(ModelProvider.KIRO):
            try:
                config = self.provider_configs.get(ModelProvider.KIRO)
                endpoint = config.endpoint if config else "http://localhost:9000"
                adapter = KiroAdapter(endpoint=endpoint)
                if adapter.health_check():
                    self.adapters[ModelProvider.KIRO] = adapter
            except Exception:
                pass

        # Initialize cost tracker
        if CostTracker:
            self.cost_tracker = CostTracker()

    def _is_enabled(self, provider: ModelProvider) -> bool:
        """Check if provider is enabled."""
        config = self.provider_configs.get(provider)
        return config.enabled if config else False

    def assess_complexity(self, task: str) -> ComplexityLevel:
        """Assess task complexity."""
        task_lower = task.lower()

        for indicator in COMPLEXITY_INDICATORS["complex"]:
            if indicator in task_lower:
                return ComplexityLevel.COMPLEX

        for indicator in COMPLEXITY_INDICATORS["medium"]:
            if indicator in task_lower:
                return ComplexityLevel.MEDIUM

        for indicator in COMPLEXITY_INDICATORS["simple"]:
            if indicator in task_lower:
                return ComplexityLevel.SIMPLE

        for indicator in COMPLEXITY_INDICATORS["trivial"]:
            if indicator in task_lower:
                return ComplexityLevel.TRIVIAL

        # Default based on length
        if len(task) < 50:
            return ComplexityLevel.TRIVIAL
        elif len(task) < 200:
            return ComplexityLevel.SIMPLE
        elif len(task) < 500:
            return ComplexityLevel.MEDIUM
        else:
            return ComplexityLevel.COMPLEX

    def _get_allowed_providers(self, sensitivity: SensitivityLevel) -> List[ModelProvider]:
        """Get providers allowed for sensitivity level."""
        if sensitivity in [SensitivityLevel.CONFIDENTIAL, SensitivityLevel.RESTRICTED]:
            # Local only
            return [ModelProvider.OLLAMA, ModelProvider.ANTIGRAV, ModelProvider.KIRO]
        return list(ModelProvider)

    def route(
        self,
        task: str,
        sensitivity: str = "internal",
        agent_type: str = "implementer",
        include_mode: bool = True,
    ) -> RoutingResult:
        """
        Route to optimal provider/model with optional mode selection.

        Args:
            task: Task description
            sensitivity: Data sensitivity level
            agent_type: Type of agent (researcher, implementer, reviewer, debugger)
            include_mode: Whether to include reasoning mode selection

        Returns:
            RoutingResult with provider, model, and optional mode
        """
        # Parse sensitivity
        try:
            sens_level = SensitivityLevel(sensitivity.lower())
        except ValueError:
            sens_level = SensitivityLevel.INTERNAL

        # Assess complexity
        complexity = self.assess_complexity(task)

        # Get allowed providers
        allowed = self._get_allowed_providers(sens_level)
        available = [p for p in allowed if p in self.adapters]

        if not available:
            if sens_level in [SensitivityLevel.CONFIDENTIAL, SensitivityLevel.RESTRICTED]:
                raise RuntimeError(
                    f"Sensitivity {sensitivity} requires local model, but none available"
                )
            raise RuntimeError("No providers available")

        # Select provider and model based on complexity
        provider, model = self._select_for_complexity(complexity, available)

        # Calculate estimated cost
        config = self.provider_configs.get(provider)
        model_config = config.models.get(model, {}) if config else {}
        cost_per_1k = model_config.get("cost_per_1k", 0.0)
        estimated_tokens = len(task) // 4 * 2  # Input + output estimate
        estimated_cost = (estimated_tokens / 1000) * cost_per_1k

        # Select reasoning mode if requested
        mode_id = None
        mode_preamble = None
        if include_mode and self.skill_tree:
            mode_id = self.skill_tree.suggest_mode(agent_type, {"task": task})
            mode = self.skill_tree.get(mode_id)
            if mode:
                mode_preamble = mode.preamble

        return RoutingResult(
            provider=provider,
            model=model,
            mode_id=mode_id,
            mode_preamble=mode_preamble,
            complexity=complexity,
            estimated_cost=estimated_cost,
            is_local=provider in [ModelProvider.OLLAMA, ModelProvider.ANTIGRAV, ModelProvider.KIRO],
        )

    def _select_for_complexity(
        self,
        complexity: ComplexityLevel,
        available: List[ModelProvider],
    ) -> tuple[ModelProvider, str]:
        """Select provider/model based on complexity."""

        # Prefer local for all but complex
        local_providers = [p for p in available if p in [
            ModelProvider.OLLAMA, ModelProvider.ANTIGRAV, ModelProvider.KIRO
        ]]

        if complexity == ComplexityLevel.TRIVIAL:
            # Use fastest local model
            if ModelProvider.OLLAMA in local_providers:
                return (ModelProvider.OLLAMA, "llama3.2:3b")
            if ModelProvider.GEMINI in available:
                return (ModelProvider.GEMINI, "gemini-flash")

        elif complexity == ComplexityLevel.SIMPLE:
            # Local is fine
            if ModelProvider.OLLAMA in local_providers:
                return (ModelProvider.OLLAMA, "codellama:7b")
            if ModelProvider.GEMINI in available:
                return (ModelProvider.GEMINI, "gemini-flash")

        elif complexity == ComplexityLevel.MEDIUM:
            # Local for reasoning, cloud for speed
            if ModelProvider.OLLAMA in local_providers:
                return (ModelProvider.OLLAMA, "nemotron-3-nano")
            if ModelProvider.CLAUDE in available:
                return (ModelProvider.CLAUDE, "claude-haiku")
            if ModelProvider.GEMINI in available:
                return (ModelProvider.GEMINI, "gemini-pro")

        else:  # COMPLEX
            # Best reasoning model available
            if ModelProvider.CLAUDE in available:
                return (ModelProvider.CLAUDE, "claude-sonnet")
            if ModelProvider.OLLAMA in local_providers:
                return (ModelProvider.OLLAMA, "nemotron-3-nano")
            if ModelProvider.GEMINI in available:
                return (ModelProvider.GEMINI, "gemini-pro")

        # Fallback: first available
        provider = available[0]
        config = self.provider_configs.get(provider)
        model = list(config.models.keys())[0] if config and config.models else "default"
        return (provider, model)

    def execute(
        self,
        task: str,
        sensitivity: str = "internal",
    ) -> str:
        """Route and execute task."""
        result = self.route(task, sensitivity, include_mode=False)

        adapter = self.adapters.get(result.provider)
        if not adapter:
            raise RuntimeError(f"Provider {result.provider.value} not available")

        # Execute based on provider type
        if result.provider == ModelProvider.OLLAMA:
            response = adapter.query(task, model=result.model)
        else:
            response = adapter.execute({"prompt": task, "model": result.model})
            if isinstance(response, dict):
                response = response.get("response", response.get("output", str(response)))

        return response

    def build_agent(
        self,
        agent_type: str,
        building: str,
        task_context: Optional[dict] = None,
    ) -> dict:
        """
        Build a complete agent configuration.

        Combines mode + model selection into ready-to-spawn config.
        """
        if not self.agent_builder:
            raise RuntimeError("AgentBuilder not available")

        # Build via AgentBuilder
        config = self.agent_builder.build(
            agent_type=agent_type,
            building=building,
            task_context=task_context,
        )

        # Get Task tool arguments
        return self.agent_builder.to_task_args(config)

    def status(self) -> dict:
        """Get router status."""
        provider_status = {}
        for provider in ModelProvider:
            config = self.provider_configs.get(provider)
            available = provider in self.adapters
            provider_status[provider.value] = {
                "enabled": config.enabled if config else False,
                "available": available,
                "models": list(config.models.keys()) if config else [],
                "privacy_safe": config.privacy_safe if config else False,
            }

        return {
            "providers": provider_status,
            "available_count": len(self.adapters),
            "local_available": any(
                p in self.adapters for p in
                [ModelProvider.OLLAMA, ModelProvider.ANTIGRAV, ModelProvider.KIRO]
            ),
            "modes_available": self.skill_tree is not None,
        }


# Backwards compatibility alias
ModelRouter = AcademyRouter


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Academy Router - Unified Mode + Model Selection",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python router.py route --task "debug auth failure"
    python router.py route --task "process data" --sensitivity confidential
    python router.py execute --task "what is python"
    python router.py status
    python router.py build --type researcher --building library
        """,
    )

    subparsers = parser.add_subparsers(dest="command")

    # Route command
    route_parser = subparsers.add_parser("route", help="Route to optimal provider")
    route_parser.add_argument("--task", "-t", required=True, help="Task description")
    route_parser.add_argument("--sensitivity", "-s", default="internal",
                             choices=["public", "internal", "confidential", "restricted"])
    route_parser.add_argument("--agent-type", "-a", default="implementer",
                             choices=["researcher", "implementer", "reviewer", "debugger"])
    route_parser.add_argument("--no-mode", action="store_true", help="Skip mode selection")
    route_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # Execute command
    exec_parser = subparsers.add_parser("execute", help="Route and execute")
    exec_parser.add_argument("--task", "-t", required=True, help="Task/prompt")
    exec_parser.add_argument("--sensitivity", "-s", default="internal",
                            choices=["public", "internal", "confidential", "restricted"])

    # Status command
    subparsers.add_parser("status", help="Show router status")

    # Build command
    build_parser = subparsers.add_parser("build", help="Build agent configuration")
    build_parser.add_argument("--type", "-t", required=True,
                             choices=["researcher", "implementer", "reviewer", "debugger"])
    build_parser.add_argument("--building", "-b", required=True)
    build_parser.add_argument("--context", "-c", help="Task context as JSON")
    build_parser.add_argument("--json", action="store_true")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    router = AcademyRouter()

    if args.command == "route":
        try:
            result = router.route(
                args.task,
                sensitivity=args.sensitivity,
                agent_type=args.agent_type,
                include_mode=not args.no_mode,
            )
            if args.json:
                print(json.dumps({
                    "provider": result.provider.value,
                    "model": result.model,
                    "mode_id": result.mode_id,
                    "complexity": result.complexity.value,
                    "estimated_cost": result.estimated_cost,
                    "is_local": result.is_local,
                }, indent=2))
            else:
                print(f"Provider: {result.provider.value}")
                print(f"Model: {result.model}")
                print(f"Complexity: {result.complexity.value}")
                if result.mode_id:
                    print(f"Mode: #{result.mode_id}")
                print(f"Estimated cost: ${result.estimated_cost:.4f}")
                print(f"Local: {result.is_local}")
        except RuntimeError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "execute":
        try:
            response = router.execute(args.task, sensitivity=args.sensitivity)
            print(response)
        except RuntimeError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "status":
        status = router.status()
        print(json.dumps(status, indent=2))

    elif args.command == "build":
        try:
            context = json.loads(args.context) if args.context else None
            config = router.build_agent(args.type, args.building, context)
            if args.json:
                print(json.dumps(config, indent=2))
            else:
                print(f"Subagent Type: {config['subagent_type']}")
                print(f"Model: {config['model']}")
                print(f"Prompt length: {len(config['prompt'])} chars")
        except RuntimeError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
