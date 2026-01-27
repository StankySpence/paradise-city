# Embassy Building Protocol

## Purpose

Embassy manages all connections to external AI providers. It provides a unified interface for communicating with different LLM providers while handling the complexity of provider-specific protocols, authentication, and error handling.

## Responsibilities

### Provider Adapters
- Implement provider-specific communication protocols
- Handle authentication and credential refresh
- Translate between internal and provider formats
- Manage streaming vs batch responses

### Connection Management
- Connection pooling for efficiency
- Health monitoring and availability tracking
- Automatic failover between providers
- Load balancing across provider instances

### Request/Response Translation
- Convert internal request format to provider-specific
- Parse provider responses into internal format
- Handle provider-specific error codes
- Normalize token counting across providers

### Fallback Logic
- Define fallback chains (Ollama -> Claude -> OpenAI)
- Implement retry with exponential backoff
- Handle rate limiting gracefully
- Circuit breaker for failing providers

## Supported Providers

| Provider | Adapter | Status |
|----------|---------|--------|
| Ollama | `ollama_adapter.py` | Primary (local, FREE) |
| Claude | `claude_adapter.py` | Secondary (cloud) |
| OpenAI | `openai_adapter.py` | Tertiary (cloud) |

## Interfaces

### Inbound
- Completion requests from Factory
- Health check requests from Street Sweeper
- Configuration updates from Control Tower

### Outbound
- Completions to requesting buildings
- Health status to Control Tower
- Cost metrics to Governor

## Data Paths

- Provider config: `embassy/config/providers.yaml`
- Health state: `~/.autonomous/paradise-city/embassy/health.json`
- Credentials: Via Locksmith integration

## Integration Points

| Building | Integration |
|----------|-------------|
| Factory | Receives completion requests |
| Locksmith | Retrieves provider credentials |
| Governor | Reports costs, receives budget limits |
| Street Sweeper | Responds to health probes |

## CLI

```bash
python -m embassy.health                    # Check all provider health
python -m embassy.adapters list             # List available adapters
python -m embassy.test <provider> <prompt>  # Test provider connection
```
