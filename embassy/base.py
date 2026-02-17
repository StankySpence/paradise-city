#!/usr/bin/env python3
from __future__ import annotations

"""
Embassy Base Adapter - Abstract base class for all AI provider adapters.

All embassy adapters MUST implement this interface to ensure consistent
behavior across providers in the Port district.

Version: 3.0 - Port Integration
Supports: Streaming, Tools, Multimodal, Batch operations
Embassy -> Port -> Provider flow with Governor tracking

Architecture:
    Embassies are thin wrappers that delegate to Port for actual LLM calls.
    Port handles tier routing, fallbacks, and Governor cost tracking.
    Embassies add provider-specific prompt formatting if needed.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Iterator, Optional

if TYPE_CHECKING:
    from port.client import PortClient, PortResponse


class CapabilityNotSupportedError(Exception):
    """
    Raised when a requested capability is not supported by the provider.

    Unlike NotImplementedError (which indicates missing implementation),
    this exception indicates the provider fundamentally cannot support
    the requested operation.

    Attributes:
        capability: The capability that was requested
        provider: The provider that doesn't support it
        message: Human-readable explanation
    """

    def __init__(
        self,
        capability: str,
        provider: str,
        message: str | None = None,
    ):
        self.capability = capability
        self.provider = provider
        self.message = message or f"{provider} does not support {capability}"
        super().__init__(self.message)

    def __str__(self) -> str:
        return self.message

    def __repr__(self) -> str:
        return f"CapabilityNotSupportedError(capability={self.capability!r}, provider={self.provider!r})"


class ProviderType(Enum):
    """Types of AI providers."""

    LOCAL = "local"  # Ollama, Antigrav
    CLOUD = "cloud"  # Gemini, Claude
    PLATFORM = "platform"  # Kiro
    HYBRID = "hybrid"  # Future providers


class Capability(Enum):
    """Provider capabilities."""

    TEXT = "text"
    CODE = "code"
    STREAMING = "streaming"
    TOOLS = "tools"
    MULTIMODAL = "multimodal"
    EMBEDDINGS = "embeddings"
    BATCH = "batch"
    AGENTS = "agents"


@dataclass
class ExecutionRequest:
    """
    Request to execute a task via an AI provider.

    Attributes:
        task: The prompt or task description
        model: Specific model to use (provider selects if None)
        max_tokens: Maximum tokens in response
        temperature: Sampling temperature (0.0-1.0)
        stream: Whether to stream the response
        tools: Tool definitions for function calling
        images: Image data for multimodal requests
        metadata: Additional provider-specific options
    """

    task: str
    model: Optional[str] = None
    max_tokens: int = 4096
    temperature: float = 0.7
    stream: bool = False
    tools: Optional[list[dict]] = None
    images: Optional[list[bytes]] = None
    metadata: Optional[dict] = field(default_factory=dict)

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class ExecutionResponse:
    """
    Response from task execution.

    Attributes:
        content: The generated text response
        model: Model that was used
        provider: Provider name
        input_tokens: Tokens in the request
        output_tokens: Tokens in the response
        cost: Actual cost in USD
        latency_ms: Response time in milliseconds
        tool_calls: Any tool calls made by the model
        metadata: Additional response metadata
    """

    content: str
    model: str
    provider: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0
    latency_ms: int = 0
    tool_calls: Optional[list[dict]] = None
    metadata: Optional[dict] = field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        """Total tokens used."""
        return self.input_tokens + self.output_tokens

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class StreamChunk:
    """
    A chunk of streamed response.

    Attributes:
        content: Text content of this chunk
        done: Whether this is the final chunk
        model: Model being used
        metadata: Chunk-specific metadata
    """

    content: str
    done: bool = False
    model: Optional[str] = None
    metadata: Optional[dict] = None


@dataclass
class HealthStatus:
    """
    Provider health status.

    Attributes:
        available: Whether the provider is available
        latency_ms: Health check latency
        models: List of available models
        version: Provider/API version
        error: Error message if unavailable
        last_check: Timestamp of last health check
    """

    available: bool
    latency_ms: int = -1
    models: list[str] = field(default_factory=list)
    version: Optional[str] = None
    error: Optional[str] = None
    last_check: datetime = field(default_factory=datetime.now)

    def __post_init__(self):
        if self.models is None:
            self.models = []


@dataclass
class ModelInfo:
    """
    Information about a specific model.

    Attributes:
        name: Model identifier
        display_name: Human-readable name
        cost_per_1k_tokens: Cost per 1000 tokens
        max_context: Maximum context length
        capabilities: List of model capabilities
        description: Model description
    """

    name: str
    display_name: Optional[str] = None
    cost_per_1k_tokens: float = 0.0
    max_context: int = 8192
    capabilities: list[Capability] = field(default_factory=list)
    description: Optional[str] = None

    def __post_init__(self):
        if self.display_name is None:
            self.display_name = self.name
        if self.capabilities is None:
            self.capabilities = []


@dataclass
class CostEstimate:
    """
    Cost estimate for a request.

    Attributes:
        provider: Provider name
        model: Model name
        input_tokens: Estimated input tokens
        output_tokens: Estimated output tokens
        estimated_cost: Estimated cost in USD
        is_free: Whether this is a free provider
    """

    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    estimated_cost: float
    is_free: bool = False

    @property
    def total_tokens(self) -> int:
        """Total estimated tokens."""
        return self.input_tokens + self.output_tokens


@dataclass
class ProviderCapabilities:
    """
    Provider capability flags.

    Attributes:
        streaming: Supports streaming responses
        tools: Supports function/tool calling
        multimodal: Supports images/audio/video
        batch: Supports batch requests
        embeddings: Supports embedding generation
        max_context: Maximum context length
        privacy_safe: Data stays local/private
        offline: Works without internet
    """

    streaming: bool = False
    tools: bool = False
    multimodal: bool = False
    batch: bool = False
    embeddings: bool = False
    max_context: int = 8192
    privacy_safe: bool = False
    offline: bool = False

    def has_capability(self, cap: Capability) -> bool:
        """Check if provider has a specific capability."""
        mapping = {
            Capability.STREAMING: self.streaming,
            Capability.TOOLS: self.tools,
            Capability.MULTIMODAL: self.multimodal,
            Capability.BATCH: self.batch,
            Capability.EMBEDDINGS: self.embeddings,
        }
        return mapping.get(cap, False)


class EmbassyAdapter(ABC):
    """
    Abstract base class for AI provider adapters.

    All embassy adapters in the Port district MUST implement this interface
    to ensure consistent behavior and enable the router to work with any provider.

    Port Integration (v3.0):
        Embassies can delegate to Port for actual LLM calls. This provides:
        - Automatic tier routing (fast/balanced/powerful)
        - Governor cost tracking
        - Fallback handling
        - Unified interface

        To use Port delegation:
            adapter = MyAdapter(use_port=True)
            # Calls go through Port -> Provider

        To use direct API calls:
            adapter = MyAdapter(use_port=False)
            # Calls go directly to provider API

    Required Methods:
        - execute(): Execute a task and return response
        - health_check(): Check provider availability
        - get_models(): List available models
        - estimate_cost(): Estimate cost before execution

    Optional Methods (override to enable):
        - execute_stream(): Stream response chunks
        - execute_with_tools(): Execute with function calling
        - execute_multimodal(): Execute with images/audio
        - execute_batch(): Execute multiple requests
        - generate_embedding(): Generate text embeddings

    Example:
        class MyAdapter(EmbassyAdapter):
            def execute(self, request: ExecutionRequest) -> ExecutionResponse:
                # Implementation here
                pass
    """

    # Provider identification
    provider_name: str = "unknown"
    provider_type: ProviderType = ProviderType.LOCAL

    # Port integration
    _port_client: Optional["PortClient"] = None
    _use_port: bool = False

    def __init__(self, use_port: bool = False):
        """
        Initialize the adapter.

        Args:
            use_port: If True, delegate LLM calls to Port client.
                     Port handles tier routing and Governor tracking.
        """
        self._use_port = use_port
        self._port_client = None

    def _get_port_client(self) -> "PortClient":
        """Get or create the Port client singleton."""
        if self._port_client is None:
            from port.client import get_client

            self._port_client = get_client()
        return self._port_client

    def _port_response_to_execution_response(
        self,
        port_response: "PortResponse",
    ) -> ExecutionResponse:
        """Convert a PortResponse to an ExecutionResponse."""
        return ExecutionResponse(
            content=port_response.content,
            model=port_response.model,
            provider=port_response.provider,
            input_tokens=port_response.tokens_in,
            output_tokens=port_response.tokens_out,
            cost=port_response.cost_estimate,
            latency_ms=int(port_response.latency_ms),
            metadata={
                "tier": port_response.tier,
                "is_fallback": port_response.is_fallback,
            },
        )

    async def execute_via_port(
        self,
        request: ExecutionRequest,
        tier: str = "balanced",
    ) -> ExecutionResponse:
        """
        Execute a request via the Port client.

        This is the recommended way to execute LLM calls - it provides:
        - Automatic tier routing
        - Governor cost tracking
        - Fallback handling

        Args:
            request: The execution request
            tier: Capability tier (fast, balanced, powerful)

        Returns:
            ExecutionResponse with the result
        """
        client = self._get_port_client()

        # Build messages for chat or use prompt for completion
        if request.metadata and request.metadata.get("messages"):
            messages = request.metadata["messages"]
            port_response = await client.chat(
                messages=messages,
                tier=tier,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
            )
        else:
            port_response = await client.complete(
                prompt=request.task,
                tier=tier,
                system=request.metadata.get("system") if request.metadata else None,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
            )

        return self._port_response_to_execution_response(port_response)

    @abstractmethod
    def execute(self, request: ExecutionRequest) -> ExecutionResponse:
        """
        Execute a task and return the response.

        This is the primary method for interacting with the AI provider.

        Args:
            request: The execution request with task and parameters

        Returns:
            ExecutionResponse with the generated content and metadata

        Raises:
            RuntimeError: If execution fails
            ValueError: If request is invalid
        """
        pass

    @abstractmethod
    def health_check(self) -> HealthStatus:
        """
        Check provider availability and health.

        Should be fast (< 5 seconds) and not consume significant resources.

        Returns:
            HealthStatus with availability and diagnostic info
        """
        pass

    @abstractmethod
    def get_models(self) -> list[ModelInfo]:
        """
        List available models with their capabilities.

        Returns:
            List of ModelInfo objects describing available models
        """
        pass

    @abstractmethod
    def estimate_cost(self, request: ExecutionRequest) -> CostEstimate:
        """
        Estimate cost before execution.

        Args:
            request: The execution request to estimate

        Returns:
            CostEstimate with token and cost projections
        """
        pass

    # Optional methods - override to enable functionality

    def execute_stream(self, request: ExecutionRequest) -> Iterator[StreamChunk]:
        """
        Stream response chunks.

        Override this method to enable streaming support.
        Default implementation checks capability and raises CapabilityNotSupportedError.

        Args:
            request: The execution request (stream flag ignored)

        Yields:
            StreamChunk objects with partial responses

        Raises:
            CapabilityNotSupportedError: If streaming not supported by this provider
        """
        self._check_capability("streaming", self.supports_streaming)
        # If we get here, subclass should have overridden this method
        raise CapabilityNotSupportedError(
            capability="streaming",
            provider=self.provider_name,
            message=f"{self.provider_name} reports streaming support but has not implemented execute_stream()",
        )

    def execute_with_tools(self, request: ExecutionRequest, tools: list[dict]) -> ExecutionResponse:
        """
        Execute with tool/function calling.

        Override this method to enable tool support.
        Default implementation checks capability and raises CapabilityNotSupportedError.

        Args:
            request: The execution request
            tools: List of tool definitions

        Returns:
            ExecutionResponse with potential tool_calls

        Raises:
            CapabilityNotSupportedError: If tools not supported by this provider
        """
        self._check_capability("tools", self.supports_tools)
        # If we get here, subclass should have overridden this method
        raise CapabilityNotSupportedError(
            capability="tools",
            provider=self.provider_name,
            message=f"{self.provider_name} reports tool support but has not implemented execute_with_tools()",
        )

    def execute_multimodal(
        self, request: ExecutionRequest, images: list[bytes]
    ) -> ExecutionResponse:
        """
        Execute with images/audio/video.

        Override this method to enable multimodal support.
        Default implementation checks capability and raises CapabilityNotSupportedError.

        Args:
            request: The execution request
            images: List of image data (bytes)

        Returns:
            ExecutionResponse with generated content

        Raises:
            CapabilityNotSupportedError: If multimodal not supported by this provider
        """
        self._check_capability("multimodal", self.supports_multimodal)
        # If we get here, subclass should have overridden this method
        raise CapabilityNotSupportedError(
            capability="multimodal",
            provider=self.provider_name,
            message=f"{self.provider_name} reports multimodal support but has not implemented execute_multimodal()",
        )

    def execute_batch(self, requests: list[ExecutionRequest]) -> list[ExecutionResponse]:
        """
        Execute multiple requests efficiently.

        Default implementation executes sequentially.
        Override for parallel/batch execution.

        Args:
            requests: List of execution requests

        Returns:
            List of ExecutionResponse objects
        """
        return [self.execute(r) for r in requests]

    def generate_embedding(self, text: str, model: str = None) -> list[float]:
        """
        Generate embedding vector for text.

        Override this method to enable embedding support.
        Default implementation checks capability and raises CapabilityNotSupportedError.

        Args:
            text: Text to embed
            model: Embedding model to use

        Returns:
            Embedding vector as list of floats

        Raises:
            CapabilityNotSupportedError: If embeddings not supported by this provider
        """
        self._check_capability("embeddings", self.supports_embeddings)
        # If we get here, subclass should have overridden this method
        raise CapabilityNotSupportedError(
            capability="embeddings",
            provider=self.provider_name,
            message=f"{self.provider_name} reports embedding support but has not implemented generate_embedding()",
        )

    @property
    def capabilities(self) -> ProviderCapabilities:
        """
        Return provider capabilities.

        Override to accurately report provider capabilities.

        Returns:
            ProviderCapabilities with feature flags
        """
        return ProviderCapabilities(
            streaming=False,
            tools=False,
            multimodal=False,
            batch=False,
            embeddings=False,
            max_context=8192,
            privacy_safe=False,
            offline=False,
        )

    # Convenience properties for capability checking
    @property
    def supports_streaming(self) -> bool:
        """Check if provider supports streaming responses."""
        return self.capabilities.streaming

    @property
    def supports_tools(self) -> bool:
        """Check if provider supports tool/function calling."""
        return self.capabilities.tools

    @property
    def supports_multimodal(self) -> bool:
        """Check if provider supports multimodal input (images, audio, etc)."""
        return self.capabilities.multimodal

    @property
    def supports_embeddings(self) -> bool:
        """Check if provider supports embedding generation."""
        return self.capabilities.embeddings

    @property
    def supports_batch(self) -> bool:
        """Check if provider supports batch request processing."""
        return self.capabilities.batch

    def _check_capability(self, capability: str, supported: bool) -> None:
        """
        Check if a capability is supported, raise if not.

        Args:
            capability: Name of the capability being checked
            supported: Whether the capability is supported

        Raises:
            CapabilityNotSupportedError: If capability is not supported
        """
        if not supported:
            raise CapabilityNotSupportedError(
                capability=capability,
                provider=self.provider_name,
            )

    def select_model(self, task: str, complexity: str = None) -> str:
        """
        Select optimal model for a task.

        Default implementation returns first available model.
        Override for intelligent model selection.

        Args:
            task: Task description
            complexity: Optional complexity hint (low/medium/high)

        Returns:
            Model name to use
        """
        models = self.get_models()
        if models:
            return models[0].name
        raise RuntimeError(f"No models available for {self.provider_name}")

    # Utility methods

    def _estimate_tokens(self, text: str) -> int:
        """
        Estimate token count for text.

        Simple heuristic: ~4 characters per token.
        Override for more accurate estimation.

        Args:
            text: Text to estimate

        Returns:
            Estimated token count
        """
        return len(text) // 4

    def _calculate_cost(self, input_tokens: int, output_tokens: int, model: str) -> float:
        """
        Calculate cost for token usage.

        Args:
            input_tokens: Number of input tokens
            output_tokens: Number of output tokens
            model: Model used

        Returns:
            Cost in USD
        """
        models = {m.name: m for m in self.get_models()}
        model_info = models.get(model)
        if model_info:
            total_tokens = input_tokens + output_tokens
            return (total_tokens / 1000) * model_info.cost_per_1k_tokens
        return 0.0

    # Context manager support

    def __enter__(self):
        """Enter context manager."""
        return self

    def __exit__(self, *args):
        """Exit context manager - override for cleanup."""
        pass

    def __repr__(self) -> str:
        """String representation."""
        return f"{self.__class__.__name__}(provider={self.provider_name})"
