# SLIs and SLOs: <Service>

## User journeys covered
1. …

## SLO table
| Journey | SLI definition (good / valid) | Measurement source | SLO | Window | Error budget |
|---|---|---|---|---|---|
| API availability | non-5xx / all requests (excluding health checks) | LB / Prometheus | 99.9% | 28 d rolling | 40.3 min |
| API latency | requests < 300 ms / all | histogram | 95% | 28 d | |
| Async freshness | events processed < 60 s / all | consumer metrics | 99% | 28 d | |

## Alerting (multi-window burn rate)
| Severity | Long window | Short window | Burn rate | Budget consumed | Action |
|---|---|---|---|---|---|
| Page | 1 h | 5 m | 14.4 | 2% | page on-call |
| Page | 6 h | 30 m | 6 | 5% | page on-call |
| Ticket | 3 d | 6 h | 1 | 10% | ticket |

## Error budget policy
What happens when the budget is exhausted (feature freeze, reliability work), who decides.

## Review cadence
Monthly SLO review; quarterly target review.
