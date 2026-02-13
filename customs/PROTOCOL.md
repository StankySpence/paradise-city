# Customs Building Protocol

## Status

| Field | Value |
|-------|-------|
| **Operational State** | Active |
| **Completion** | 95% |
| **Last Updated** | 2026-02-13 |
| **Known Issues** | None |

## Purpose

Customs is the entry checkpoint for all requests entering Paradise City. Every external request passes through Customs for validation, policy enforcement, and routing decisions before reaching other buildings.

## Responsibilities

### Request Validation
- Schema validation for incoming requests
- Input sanitization and safety checks
- Required field verification
- Type coercion and normalization

### Policy Enforcement
- Rate limiting per agent/user/project
- Permission verification
- Content filtering (PII, sensitive data)
- Budget threshold checks

### Tier Routing
- Classify request complexity (fast/balanced/powerful)
- Estimate token costs
- Match request to appropriate model tier
- Consider current load and availability

### Request Classification
- Intent detection
- Priority assignment
- Domain tagging (code, research, creative, etc.)
- Sensitivity level determination

## Interfaces

### Inbound
- Raw requests from external sources
- Messages from Grid for internal routing updates

### Outbound
- Validated requests to Factory (for execution)
- Routing decisions to Immigration (for agent selection)
- Policy violations to Control Tower (for logging)

## Data Paths

- Policy rules: `customs/config/policies.yaml`
- Rate limit state: `~/.autonomous/paradise-city/customs/rate_limits.db`
- Routing config: `customs/config/routing.yaml`

## Integration Points

| Building | Integration |
|----------|-------------|
| Control Tower | Policy updates, violation reports |
| Immigration | Agent capability queries for routing |
| Factory | Forwards validated requests |
| Governor | Budget checks before routing |

## Swarm Integration

After each swarm agent completes, Customs receives routing outcome data for learning:

```python
from customs.integration import CustomsIntegration

customs = CustomsIntegration()
customs.store_routing_outcome(
    task_type="code-audit",
    tier="balanced",
    model="claude-sonnet-4-5-20250929",
    success=True,
    duration_ms=5200,
    provider="claude"
)
```

This feeds the routing memory so Customs can recommend better tier/model combinations for future tasks.

## CLI

```bash
python -m customs.policy check <request>   # Validate request against policies
python -m customs.router route <request>   # Get routing decision
python -m customs.stats                    # Show throughput statistics
python -m customs.integration test         # Test Customs integration
```
