#!/usr/bin/env python3
"""
Port Router - Multi-model routing based on task, sensitivity, and cost.

USAGE:
    python router.py route --task "simple question" --sensitivity public
    python router.py route --task "analyze code" --sensitivity internal
    python router.py execute --task "what is python"

Routes to optimal provider:
    - OLLAMA: Local, free, private
    - GEMINI: Cloud, fast, cost-effective
    - CLAUDE: Cloud, best reasoning, expensive
    - ANTIGRAV: Local/custom, configurable
    - KIRO: Local/custom, configurable

Sensitivity levels:
    - PUBLIC: Any provider OK
    - INTERNAL: Prefer local, cloud OK
    - CONFIDENTIAL: Local only
    - RESTRICTED: Local only + audit trail
"""

import argparse
import json
import os
import sys
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional, Dict, Any, List

# Add parent paths for imports
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "core"))

# Import adapters with graceful fallback
try:
    from embassies.ollama.adapter import OllamaAdapter
except ImportError:
    OllamaAdapter = None

try:
    from embassies.gemini.adapter import GeminiAdapter
except ImportError:
    GeminiAdapter = None

try:
    from embassies.claude.adapter import ClaudeAdapter
except ImportError:
    ClaudeAdapter = None

try:
    from embassies.antigrav.adapter import AntigravAdapter
except ImportError:
    AntigravAdapter = None

try:
    from embassies.kiro.adapter import KiroAdapter
except ImportError:
    KiroAdapter = None

try:
    from security import audit_log
except ImportError:
    def audit_log(event: str, details: dict, level: str = "INFO"):
        pass

try:
    from cost_tracker import CostTracker
except ImportError:
    CostTracker = None


class ModelProvider(Enum):
    """Available model providers."""
    OLLAMA = "ollama"
    GEMINI = "gemini"
    CLAUDE = "claude"
    ANTIGRAV = "antigrav"
    KIRO = "kiro"


class SensitivityLevel(Enum):
    """Data sensitivity levels for routing decisions."""
    PUBLIC = "public"          # Any provider OK
    INTERNAL = "internal"      # Prefer local, cloud OK
    CONFIDENTIAL = "confidential"  # Local only
    RESTRICTED = "restricted"  # Local only + audit trail


@dataclass
class ProviderConfig:
    """Configuration for a model provider."""
    provider: ModelProvider
    models: dict[str, dict]  # model_name -> model config
    max_tokens: int
    supports_streaming: bool
    privacy_safe: bool
    enabled: bool = True
    endpoint: Optional[str] = None
    api_key_env: Optional[str] = None


@dataclass
class RoutingConfig:
    """Configuration loaded from providers.json."""
    providers: Dict[str, ProviderConfig] = field(default_factory=dict)
    routing_strategy: str = "cost_optimized"
    fallback_provider: str = "ollama"
    fallback_chain: List[str] = field(default_factory=lambda: ["ollama", "gemini", "claude"])
    sensitivity_rules: Dict[str, dict] = field(default_factory=dict)
    complexity_routing: Dict[str, dict] = field(default_factory=dict)


# Complexity indicators in prompts
COMPLEXITY_INDICATORS = {
    "high": [
        "architect", "design system", "complex", "multiple", "integrate",
        "strategy", "comprehensive", "full implementation", "refactor entire",
    ],
    "medium": [
        "analyze", "explain", "implement", "review", "compare", "debug",
    ],
    "low": [
        "what is", "define", "simple", "quick", "brief", "format", "fix",
    ],
}

# Default provider configurations (used if providers.json not found)
DEFAULT_PROVIDER_CONFIGS = {
    ModelProvider.OLLAMA: ProviderConfig(
        provider=ModelProvider.OLLAMA,
        models={
            "nemotron-3-nano": {"cost_per_1k": 0.0, "speed": "medium"},
            "llama3.2:3b": {"cost_per_1k": 0.0, "speed": "fast"},
            "codellama:7b": {"cost_per_1k": 0.0, "speed": "medium"},
            "deepseek-r1:1.5b": {"cost_per_1k": 0.0, "speed": "fast"},
        },
        max_tokens=8192,
        supports_streaming=True,
        privacy_safe=True,
    ),
    ModelProvider.GEMINI: ProviderConfig(
        provider=ModelProvider.GEMINI,
        models={
            "gemini-flash": {"cost_per_1k": 0.0001, "speed": "fast"},
            "gemini-pro": {"cost_per_1k": 0.0005, "speed": "medium"},
        },
        max_tokens=32768,
        supports_streaming=True,
        privacy_safe=False,
        api_key_env="GEMINI_API_KEY",
    ),
    ModelProvider.CLAUDE: ProviderConfig(
        provider=ModelProvider.CLAUDE,
        models={
            "claude-haiku": {"cost_per_1k": 0.00025, "speed": "fast"},
            "claude-sonnet": {"cost_per_1k": 0.003, "speed": "medium"},
            "claude-opus": {"cost_per_1k": 0.015, "speed": "slow"},
        },
        max_tokens=200000,
        supports_streaming=True,
        privacy_safe=False,
        api_key_env="ANTHROPIC_API_KEY",
    ),
    ModelProvider.ANTIGRAV: ProviderConfig(
        provider=ModelProvider.ANTIGRAV,
        models={
            "antigrav-default": {"cost_per_1k": 0.0, "speed": "medium"},
        },
        max_tokens=8192,
        supports_streaming=False,
        privacy_safe=True,
        enabled=False,
        endpoint="http://localhost:8080",
    ),
    ModelProvider.KIRO: ProviderConfig(
        provider=ModelProvider.KIRO,
        models={
            "kiro-default": {"cost_per_1k": 0.0, "speed": "medium"},
        },
        max_tokens=8192,
        supports_streaming=False,
        privacy_safe=True,
        enabled=False,
        endpoint="http://localhost:9000",
    ),
}


class ModelRouter:
    """
    Routes requests to optimal model provider based on:
    - Task complexity
    - Data sensitivity
    - Cost optimization
    - Provider availability
    
    Integrates all providers: Ollama, Gemini, Claude, Antigrav, Kiro
    """

    def __init__(self, prefer_local: bool = True, config_path: Path = None):
        """
        Initialize the model router.

        Args:
            prefer_local: Prefer local (Ollama) models when possible
            config_path: Path to providers.json config file
        """
        self.prefer_local = prefer_local
        self.config_path = config_path or Path(__file__).parent / "config" / "providers.json"
        
        # Provider adapters
        self.adapters: Dict[ModelProvider, Any] = {}
        self.cost_tracker: Optional[CostTracker] = None
        
        # Load configuration
        self.routing_config = self._load_config()
        self.provider_configs = self._build_provider_configs()
        
        # Initialize providers
        self._init_providers()

    def _load_config(self) -> RoutingConfig:
        """Load configuration from providers.json."""
        config = RoutingConfig()
        
        if self.config_path.exists():
            try:
                with open(self.config_path) as f:
                    data = json.load(f)
                
                config.routing_strategy = data.get("routing_strategy", "cost_optimized")
                config.fallback_provider = data.get("fallback_provider", "ollama")
                config.fallback_chain = data.get("fallback_chain", ["ollama", "gemini", "claude"])
                config.sensitivity_rules = data.get("sensitivity_rules", {})
                config.complexity_routing = data.get("complexity_routing", {})
                
                # Parse provider configs
                for name, pconfig in data.get("providers", {}).items():
                    try:
                        provider = ModelProvider(name)
                        config.providers[name] = ProviderConfig(
                            provider=provider,
                            models=pconfig.get("models", {}),
                            max_tokens=max(
                                m.get("context_length", 8192) 
                                for m in pconfig.get("models", {}).values()
                            ) if pconfig.get("models") else 8192,
                            supports_streaming=pconfig.get("supports_streaming", False),
                            privacy_safe=pconfig.get("privacy_safe", False),
                            enabled=pconfig.get("enabled", True),
                            endpoint=pconfig.get("endpoint"),
                            api_key_env=pconfig.get("api_key_env"),
                        )
                    except ValueError:
                        pass  # Unknown provider
                        
            except (json.JSONDecodeError, IOError) as e:
                audit_log("config_load_error", {"error": str(e)}, level="WARN")
        
        return config

    def _build_provider_configs(self) -> Dict[ModelProvider, ProviderConfig]:
        """Build provider configs from loaded config or defaults."""
        configs = {}
        
        for provider in ModelProvider:
            if provider.value in self.routing_config.providers:
                configs[provider] = self.routing_config.providers[provider.value]
            elif provider in DEFAULT_PROVIDER_CONFIGS:
                configs[provider] = DEFAULT_PROVIDER_CONFIGS[provider]
        
        return configs

    def _init_providers(self):
        """Initialize available providers."""
        # Initialize Ollama
        if OllamaAdapter and self._is_provider_enabled(ModelProvider.OLLAMA):
            try:
                adapter = OllamaAdapter()
                health = adapter.health()
                if health.get("available"):
                    self.adapters[ModelProvider.OLLAMA] = adapter
            except Exception as e:
                audit_log("ollama_init_error", {"error": str(e)}, level="WARN")

        # Initialize Gemini
        if GeminiAdapter and self._is_provider_enabled(ModelProvider.GEMINI):
            try:
                adapter = GeminiAdapter()
                if adapter.health_check():
                    self.adapters[ModelProvider.GEMINI] = adapter
            except Exception as e:
                audit_log("gemini_init_error", {"error": str(e)}, level="WARN")

        # Initialize Claude
        if ClaudeAdapter and self._is_provider_enabled(ModelProvider.CLAUDE):
            try:
                adapter = ClaudeAdapter()
                if adapter.health_check():
                    self.adapters[ModelProvider.CLAUDE] = adapter
            except Exception as e:
                audit_log("claude_init_error", {"error": str(e)}, level="WARN")

        # Initialize Antigrav
        if AntigravAdapter and self._is_provider_enabled(ModelProvider.ANTIGRAV):
            try:
                config = self.provider_configs.get(ModelProvider.ANTIGRAV)
                endpoint = config.endpoint if config else "http://localhost:8080"
                adapter = AntigravAdapter(endpoint=endpoint)
                if adapter.health_check():
                    self.adapters[ModelProvider.ANTIGRAV] = adapter
            except Exception as e:
                audit_log("antigrav_init_error", {"error": str(e)}, level="WARN")

        # Initialize Kiro
        if KiroAdapter and self._is_provider_enabled(ModelProvider.KIRO):
            try:
                config = self.provider_configs.get(ModelProvider.KIRO)
                endpoint = config.endpoint if config else "http://localhost:9000"
                adapter = KiroAdapter(endpoint=endpoint)
                if adapter.health_check():
                    self.adapters[ModelProvider.KIRO] = adapter
            except Exception as e:
                audit_log("kiro_init_error", {"error": str(e)}, level="WARN")

        # Initialize cost tracker
        if CostTracker:
            self.cost_tracker = CostTracker()

    def _is_provider_enabled(self, provider: ModelProvider) -> bool:
        """Check if a provider is enabled in config."""
        config = self.provider_configs.get(provider)
        if config:
            return config.enabled
        return provider in [ModelProvider.OLLAMA, ModelProvider.GEMINI, ModelProvider.CLAUDE]

    def _get_allowed_providers(self, sensitivity: SensitivityLevel) -> List[ModelProvider]:
        """Get providers allowed for a sensitivity level."""
        rules = self.routing_config.sensitivity_rules.get(sensitivity.value, {})
        allowed_names = rules.get("allowed_providers", [])
        
        if allowed_names:
            return [ModelProvider(name) for name in allowed_names if name in [p.value for p in ModelProvider]]
        
        # Default rules
        if sensitivity in [SensitivityLevel.CONFIDENTIAL, SensitivityLevel.RESTRICTED]:
            return [ModelProvider.OLLAMA, ModelProvider.ANTIGRAV, ModelProvider.KIRO]
        return list(ModelProvider)

    def _select_provider_by_strategy(
        self,
        task: str,
        complexity: str,
        allowed_providers: List[ModelProvider],
    ) -> tuple[ModelProvider, str]:
        """Select provider based on routing strategy."""
        strategy = self.routing_config.routing_strategy
        
        if strategy == "cost_optimized":
            return self._select_cost_optimized(task, complexity, allowed_providers)
        elif strategy == "performance":
            return self._select_performance_optimized(task, complexity, allowed_providers)
        elif strategy == "local_first":
            return self._select_local_first(task, complexity, allowed_providers)
        else:
            return self._select_cost_optimized(task, complexity, allowed_providers)

    def _select_cost_optimized(
        self,
        task: str,
        complexity: str,
        allowed_providers: List[ModelProvider],
    ) -> tuple[ModelProvider, str]:
        """Select cheapest available provider/model."""
        best_provider = None
        best_model = None
        best_cost = float('inf')
        
        for provider in allowed_providers:
            if provider not in self.adapters:
                continue
            
            config = self.provider_configs.get(provider)
            if not config:
                continue
            
            for model_name, model_config in config.models.items():
                cost = model_config.get("cost_per_1k", 0.0)
                if cost < best_cost:
                    best_cost = cost
                    best_provider = provider
                    best_model = model_name
        
        if best_provider and best_model:
            return (best_provider, best_model)
        
        # Fallback
        return self._get_fallback_provider(allowed_providers)

    def _select_performance_optimized(
        self,
        task: str,
        complexity: str,
        allowed_providers: List[ModelProvider],
    ) -> tuple[ModelProvider, str]:
        """Select fastest available provider/model."""
        speed_order = {"fast": 0, "medium": 1, "slow": 2}
        best_provider = None
        best_model = None
        best_speed = 3
        
        for provider in allowed_providers:
            if provider not in self.adapters:
                continue
            
            config = self.provider_configs.get(provider)
            if not config:
                continue
            
            for model_name, model_config in config.models.items():
                speed = speed_order.get(model_config.get("speed", "medium"), 1)
                if speed < best_speed:
                    best_speed = speed
                    best_provider = provider
                    best_model = model_name
        
        if best_provider and best_model:
            return (best_provider, best_model)
        
        return self._get_fallback_provider(allowed_providers)

    def _select_local_first(
        self,
        task: str,
        complexity: str,
        allowed_providers: List[ModelProvider],
    ) -> tuple[ModelProvider, str]:
        """Select local providers first, then cloud."""
        local_providers = [ModelProvider.OLLAMA, ModelProvider.ANTIGRAV, ModelProvider.KIRO]
        
        # Try local first
        for provider in local_providers:
            if provider in allowed_providers and provider in self.adapters:
                config = self.provider_configs.get(provider)
                if config and config.models:
                    model = self._select_model_for_task(provider, task, complexity)
                    return (provider, model)
        
        # Fall back to cloud
        cloud_providers = [ModelProvider.GEMINI, ModelProvider.CLAUDE]
        for provider in cloud_providers:
            if provider in allowed_providers and provider in self.adapters:
                config = self.provider_configs.get(provider)
                if config and config.models:
                    model = self._select_model_for_task(provider, task, complexity)
                    return (provider, model)
        
        return self._get_fallback_provider(allowed_providers)

    def _select_model_for_task(
        self,
        provider: ModelProvider,
        task: str,
        complexity: str,
    ) -> str:
        """Select the best model for a task from a provider."""
        config = self.provider_configs.get(provider)
        if not config or not config.models:
            return "default"
        
        # For Ollama, use its built-in selection
        if provider == ModelProvider.OLLAMA and ModelProvider.OLLAMA in self.adapters:
            adapter = self.adapters[ModelProvider.OLLAMA]
            if hasattr(adapter, 'select_model'):
                return adapter.select_model(task, complexity)
        
        # For other providers, select based on complexity
        models = list(config.models.keys())
        if not models:
            return "default"
        
        complexity_routing = self.routing_config.complexity_routing.get(complexity, {})
        preferred = complexity_routing.get("preferred_models", [])
        
        # Find first preferred model available for this provider
        for model in preferred:
            if model in models:
                return model
        
        # Default to first model
        return models[0]

    def _get_fallback_provider(
        self,
        allowed_providers: List[ModelProvider],
    ) -> tuple[ModelProvider, str]:
        """Get fallback provider from chain."""
        for provider_name in self.routing_config.fallback_chain:
            try:
                provider = ModelProvider(provider_name)
                if provider in allowed_providers and provider in self.adapters:
                    config = self.provider_configs.get(provider)
                    if config and config.models:
                        model = list(config.models.keys())[0]
                        return (provider, model)
            except ValueError:
                continue
        
        # Last resort - any available provider
        for provider in allowed_providers:
            if provider in self.adapters:
                config = self.provider_configs.get(provider)
                if config and config.models:
                    return (provider, list(config.models.keys())[0])
        
        raise RuntimeError("No providers available")

    def route(
        self,
        task: str,
        sensitivity: str = "internal",
        prefer_local: bool = None,
    ) -> tuple[ModelProvider, str]:
        """
        Route to optimal provider/model.

        Args:
            task: Task description or prompt
            sensitivity: Data sensitivity level
            prefer_local: Override instance preference

        Returns:
            Tuple of (provider, model_name)
        """
        prefer_local = prefer_local if prefer_local is not None else self.prefer_local

        try:
            sensitivity_level = SensitivityLevel(sensitivity.lower())
        except ValueError:
            sensitivity_level = SensitivityLevel.INTERNAL

        # Get allowed providers for sensitivity level
        allowed_providers = self._get_allowed_providers(sensitivity_level)
        
        # Filter to available providers
        available_providers = [p for p in allowed_providers if p in self.adapters]
        
        if not available_providers:
            # Check if we need local but none available
            if sensitivity_level in [SensitivityLevel.CONFIDENTIAL, SensitivityLevel.RESTRICTED]:
                raise RuntimeError(
                    f"Sensitivity level {sensitivity} requires local model, "
                    "but no local providers (Ollama/Antigrav/Kiro) are available"
                )
            raise RuntimeError("No providers available for routing")

        # Assess complexity
        complexity = self._assess_complexity(task)

        # Apply local preference
        if prefer_local:
            local_available = [
                p for p in available_providers 
                if p in [ModelProvider.OLLAMA, ModelProvider.ANTIGRAV, ModelProvider.KIRO]
            ]
            if local_available and complexity in ["low", "medium"]:
                return self._select_local_first(task, complexity, available_providers)

        # Use routing strategy
        return self._select_provider_by_strategy(task, complexity, available_providers)

    def execute(
        self,
        task: str,
        sensitivity: str = "internal",
        prefer_local: bool = None,
    ) -> str:
        """
        Route and execute in one call.

        Args:
            task: Task/prompt to execute
            sensitivity: Data sensitivity level
            prefer_local: Override instance preference

        Returns:
            Model response
        """
        provider, model = self.route(task, sensitivity, prefer_local)

        try:
            sensitivity_level = SensitivityLevel(sensitivity.lower())
        except ValueError:
            sensitivity_level = SensitivityLevel.INTERNAL

        # Audit if restricted
        if sensitivity_level == SensitivityLevel.RESTRICTED:
            audit_log("restricted_query", {
                "provider": provider.value,
                "model": model,
                "task_length": len(task),
            }, level="WARN")

        # Execute with fallback support
        return self._execute_with_fallback(task, provider, model, sensitivity_level)

    def _execute_with_fallback(
        self,
        task: str,
        provider: ModelProvider,
        model: str,
        sensitivity_level: SensitivityLevel,
    ) -> str:
        """Execute task with fallback to other providers on failure."""
        allowed_providers = self._get_allowed_providers(sensitivity_level)
        tried_providers = set()
        last_error = None
        
        # Try primary provider first
        try:
            result = self._execute_on_provider(task, provider, model)
            return result
        except Exception as e:
            last_error = e
            tried_providers.add(provider)
            audit_log("provider_fallback", {
                "failed_provider": provider.value,
                "error": str(e),
            }, level="WARN")
        
        # Try fallback chain
        for fallback_name in self.routing_config.fallback_chain:
            try:
                fallback_provider = ModelProvider(fallback_name)
                if fallback_provider in tried_providers:
                    continue
                if fallback_provider not in allowed_providers:
                    continue
                if fallback_provider not in self.adapters:
                    continue
                
                config = self.provider_configs.get(fallback_provider)
                if not config or not config.models:
                    continue
                
                fallback_model = list(config.models.keys())[0]
                
                audit_log("trying_fallback", {
                    "provider": fallback_provider.value,
                    "model": fallback_model,
                })
                
                result = self._execute_on_provider(task, fallback_provider, fallback_model)
                return result
                
            except ValueError:
                continue
            except Exception as e:
                last_error = e
                tried_providers.add(fallback_provider)
                continue
        
        raise RuntimeError(f"All providers failed. Last error: {last_error}")

    def _execute_on_provider(
        self,
        task: str,
        provider: ModelProvider,
        model: str,
    ) -> str:
        """Execute task on a specific provider."""
        adapter = self.adapters.get(provider)
        if not adapter:
            raise RuntimeError(f"Provider {provider.value} not available")
        
        start_time = __import__('time').time()
        
        if provider == ModelProvider.OLLAMA:
            result = adapter.query(task, model=model)
        elif provider == ModelProvider.GEMINI:
            result = adapter.execute({"prompt": task, "model": model})
            if isinstance(result, dict):
                result = result.get("response", result.get("output", str(result)))
        elif provider == ModelProvider.CLAUDE:
            result = adapter.execute({"prompt": task, "model": model})
            if isinstance(result, dict):
                result = result.get("response", result.get("output", str(result)))
        elif provider == ModelProvider.ANTIGRAV:
            result = adapter.execute({"prompt": task, "model": model})
            if isinstance(result, dict):
                result = result.get("response", result.get("output", str(result)))
        elif provider == ModelProvider.KIRO:
            result = adapter.execute({"prompt": task, "model": model})
            if isinstance(result, dict):
                result = result.get("response", result.get("output", str(result)))
        else:
            raise RuntimeError(f"Unknown provider: {provider}")
        
        elapsed = __import__('time').time() - start_time
        self._track_cost(provider, model, len(task), len(str(result)))
        
        audit_log("provider_execution", {
            "provider": provider.value,
            "model": model,
            "elapsed_ms": int(elapsed * 1000),
        })
        
        return result

    def _assess_complexity(self, task: str) -> str:
        """
        Assess task complexity from prompt content.

        Args:
            task: Task description

        Returns:
            Complexity level: "low", "medium", or "high"
        """
        task_lower = task.lower()

        # Check for high complexity indicators
        for indicator in COMPLEXITY_INDICATORS["high"]:
            if indicator in task_lower:
                return "high"

        # Check for medium complexity indicators
        for indicator in COMPLEXITY_INDICATORS["medium"]:
            if indicator in task_lower:
                return "medium"

        # Check for low complexity indicators
        for indicator in COMPLEXITY_INDICATORS["low"]:
            if indicator in task_lower:
                return "low"

        # Default based on length
        if len(task) < 100:
            return "low"
        elif len(task) < 500:
            return "medium"
        else:
            return "high"

    def _track_cost(
        self,
        provider: ModelProvider,
        model: str,
        input_tokens: int,
        output_tokens: int,
    ):
        """Track usage cost."""
        if not self.cost_tracker:
            return

        config = self.provider_configs.get(provider)
        if not config:
            return

        model_config = config.models.get(model, {})
        cost_per_1k = model_config.get("cost_per_1k", 0.0)
        total_tokens = (input_tokens + output_tokens) // 4  # Rough char to token
        cost = (total_tokens / 1000) * cost_per_1k

        self.cost_tracker.record(provider.value, model, total_tokens, cost)

    def get_provider_status(self) -> dict:
        """
        Get status of all providers.

        Returns:
            Dict with provider status information
        """
        status = {}

        for provider in ModelProvider:
            config = self.provider_configs.get(provider)
            adapter = self.adapters.get(provider)
            
            if adapter:
                # Provider is initialized
                if provider == ModelProvider.OLLAMA:
                    health = adapter.health()
                    status[provider.value] = {
                        "available": health.get("available", False),
                        "models": health.get("models", []),
                        "latency_ms": health.get("latency_ms"),
                        "enabled": config.enabled if config else True,
                    }
                else:
                    # Other providers
                    try:
                        is_healthy = adapter.health_check() if hasattr(adapter, 'health_check') else True
                        models = list(config.models.keys()) if config else []
                        status[provider.value] = {
                            "available": is_healthy,
                            "models": models,
                            "enabled": config.enabled if config else True,
                        }
                    except Exception:
                        status[provider.value] = {
                            "available": False,
                            "models": [],
                            "enabled": config.enabled if config else False,
                        }
            else:
                # Provider not initialized
                status[provider.value] = {
                    "available": False,
                    "models": list(config.models.keys()) if config else [],
                    "enabled": config.enabled if config else False,
                    "reason": "not_initialized" if config and config.enabled else "disabled",
                }

        return status

    def estimate_cost(
        self,
        task: str,
        provider: ModelProvider = None,
        model: str = None,
    ) -> dict:
        """
        Estimate cost for a task.

        Args:
            task: Task to estimate
            provider: Specific provider (auto-routes if None)
            model: Specific model (auto-selects if None)

        Returns:
            Cost estimate dict
        """
        if provider is None:
            provider, model = self.route(task)

        config = self.provider_configs.get(provider)
        if not config:
            return {"error": f"Unknown provider: {provider}"}

        model_config = config.models.get(model, {})
        
        # Estimate tokens (rough: 4 chars per token)
        input_tokens = len(task) // 4
        # Assume output is similar length
        output_tokens = input_tokens

        cost_per_1k = model_config.get("cost_per_1k", 0.0)
        total_tokens = input_tokens + output_tokens
        estimated_cost = (total_tokens / 1000) * cost_per_1k

        return {
            "provider": provider.value,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_per_1k": cost_per_1k,
            "estimated_cost": estimated_cost,
            "is_free": cost_per_1k == 0.0,
        }

    def get_available_providers(self) -> List[str]:
        """Get list of available (initialized) providers."""
        return [p.value for p in self.adapters.keys()]

    def get_all_models(self) -> Dict[str, List[str]]:
        """Get all models by provider."""
        result = {}
        for provider, config in self.provider_configs.items():
            if config.enabled:
                result[provider.value] = list(config.models.keys())
        return result

    def reload_config(self):
        """Reload configuration from providers.json."""
        self.routing_config = self._load_config()
        self.provider_configs = self._build_provider_configs()
        self._init_providers()


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Port Router - Multi-model routing",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python router.py route --task "what is python"
    python router.py route --task "analyze code" --sensitivity internal
    python router.py route --task "process financial data" --sensitivity restricted
    python router.py execute --task "simple question"
    python router.py status
    python router.py estimate --task "complex analysis"
    python router.py models
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Route command
    route_parser = subparsers.add_parser("route", help="Route to optimal provider")
    route_parser.add_argument("--task", "-t", required=True, help="Task description")
    route_parser.add_argument(
        "--sensitivity", "-s",
        default="internal",
        choices=["public", "internal", "confidential", "restricted"],
        help="Data sensitivity level",
    )
    route_parser.add_argument("--no-local", action="store_true", help="Don't prefer local")
    route_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # Execute command
    exec_parser = subparsers.add_parser("execute", help="Route and execute")
    exec_parser.add_argument("--task", "-t", required=True, help="Task/prompt")
    exec_parser.add_argument(
        "--sensitivity", "-s",
        default="internal",
        choices=["public", "internal", "confidential", "restricted"],
        help="Data sensitivity level",
    )
    exec_parser.add_argument("--no-local", action="store_true", help="Don't prefer local")

    # Status command
    subparsers.add_parser("status", help="Show provider status")

    # Estimate command
    estimate_parser = subparsers.add_parser("estimate", help="Estimate task cost")
    estimate_parser.add_argument("--task", "-t", required=True, help="Task description")

    # Models command
    subparsers.add_parser("models", help="List all available models")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    router = ModelRouter(prefer_local=not getattr(args, "no_local", False))

    if args.command == "route":
        try:
            provider, model = router.route(
                args.task,
                sensitivity=args.sensitivity,
            )
            if args.json:
                estimate = router.estimate_cost(args.task, provider, model)
                print(json.dumps({
                    "provider": provider.value,
                    "model": model,
                    "sensitivity": args.sensitivity,
                    **estimate,
                }, indent=2))
            else:
                print(f"Provider: {provider.value}")
                print(f"Model: {model}")
                print(f"Sensitivity: {args.sensitivity}")
        except RuntimeError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "execute":
        try:
            result = router.execute(
                args.task,
                sensitivity=args.sensitivity,
            )
            print(result)
        except (RuntimeError, NotImplementedError) as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "status":
        status = router.get_provider_status()
        print(json.dumps(status, indent=2))

    elif args.command == "estimate":
        estimate = router.estimate_cost(args.task)
        print(json.dumps(estimate, indent=2))

    elif args.command == "models":
        models = router.get_all_models()
        print(json.dumps(models, indent=2))


if __name__ == "__main__":
    main()
