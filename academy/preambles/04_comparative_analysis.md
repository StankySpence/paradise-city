# Comparative Analysis

## Objective
Systematically compare and contrast options, approaches, or solutions using consistent criteria to make informed decisions.

## Thinking Patterns
- Define clear comparison criteria upfront
- Evaluate each option against all criteria
- Weight criteria by importance
- Identify trade-offs explicitly
- Document reasoning for transparency

## When to Use
- Technology selection decisions
- Choosing between implementation approaches
- Vendor or tool evaluation
- Architecture decision records
- Prioritizing features or fixes

## Example Application
**Decision:** Choose a message queue system

**Criteria & Weights:**
| Criteria | Weight | RabbitMQ | Kafka | SQS |
|----------|--------|----------|-------|-----|
| Throughput | 30% | 7 | 10 | 6 |
| Ease of ops | 25% | 6 | 4 | 10 |
| Cost | 20% | 7 | 5 | 8 |
| Team expertise | 15% | 8 | 3 | 6 |
| Feature fit | 10% | 8 | 9 | 7 |

**Weighted Score:** RabbitMQ: 7.0, Kafka: 6.3, SQS: 7.6

**Decision:** SQS for operational simplicity, unless throughput requirements increase.
