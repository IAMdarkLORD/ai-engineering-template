# Observability, SLOs and incident response

## Telemetry with OpenTelemetry
- **Traces:** auto-instrument HTTP, JDBC, messaging; propagate W3C `traceparent` through HTTP and
  message headers; sample head-based in high volume, tail-based for errors/slow traces (collector).
- **Metrics:** RED per endpoint & dependency (`http.server.request.duration` histograms), USE for
  resources, pool metrics (Hikari active/pending), JVM (GC, heap), consumer lag, business KPIs.
  Use histograms (not averages) so percentiles can be computed; keep label cardinality bounded (no user IDs).
- **Logs:** JSON, include `trace_id`/`span_id`, request ID, tenant; never secrets/tokens/full PII.
- **Pipeline:** app → OTel Collector → Prometheus (metrics) / Tempo or Jaeger or X-Ray (traces) /
  Loki or CloudWatch (logs) → Grafana dashboards and alerting.
Docs: https://opentelemetry.io/docs/ · https://prometheus.io/docs/ · https://grafana.com/docs/

## SLIs and SLOs
| Journey | SLI (good events / valid events) | Example SLO |
|---|---|---|
| API availability | non-5xx responses / all responses | 99.9% over 28 days |
| Latency | requests < 300 ms / all requests | 95% over 28 days |
| Freshness (async) | messages processed < 60 s / all | 99% |
| Correctness | reconciled payments / all payments | 99.99% |

Error budget = `1 − SLO`. Burn-rate alerting (Google SRE Workbook ch. 5): page when the 1 h *and*
5 m burn rate > 14.4 (2% of a 30-day budget in 1 h); ticket on 6 h & 30 m > 6; and so on.

Example PromQL (availability burn rate, 1h window):
```
(
  sum(rate(http_server_requests_seconds_count{status=~"5.."}[1h]))
  /
  sum(rate(http_server_requests_seconds_count[1h]))
) / (1 - 0.999)
```

## Alerting rules
- Alert on symptoms users feel (SLO burn), not causes (CPU) — causes go on dashboards.
- Every alert: severity, owner, runbook link, dashboard link; tested; reviewed quarterly.

## Incident response
1. Detect (alert) → acknowledge → declare severity & incident commander.
2. Mitigate first (rollback, feature flag off, scale, failover) — root cause later.
3. Communicate on a fixed cadence (status page/internal channel).
4. Resolve → blameless post-incident review within 5 working days: timeline, impact, contributing
   factors, what went well, action items with owners and dates.

## Backup and DR
- PITR enabled (RDS: retention 7–35 days); periodic snapshot copies to another account/region if
  required by RPO or ransomware threat model.
- Quarterly restore drill: restore to an isolated environment, run integrity checks, record time
  (actual RTO) and data point (actual RPO).
- DR tiers: backup/restore (hours) → pilot light (tens of minutes) → warm standby (minutes) →
  multi-site active/active (near zero, highest cost/complexity).
