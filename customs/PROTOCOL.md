# Customs Building Protocol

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

## CLI

```bash
python -m customs.policy check <request>   # Validate request against policies
python -m customs.router route <request>   # Get routing decision
python -m customs.stats                    # Show throughput statistics
```
