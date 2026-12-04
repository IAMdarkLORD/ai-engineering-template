#!/usr/bin/env python3
"""Back-of-the-envelope capacity calculator.

Prints every formula with its substituted values so results are auditable.
Standard library only. Example:

  python3 capacity.py --dau 10000000 --reads-per-user 50 --writes-per-user 2 \
      --peak-factor 3 --write-size-kb 2 --read-size-kb 10 --retention-years 5 \
      --replication 3 --latency-ms 120
"""
from __future__ import annotations

import argparse
import json
import sys

SECONDS_PER_DAY = 86_400


def human_bytes(n: float) -> str:
    units = ["B", "KB", "MB", "GB", "TB", "PB", "EB"]
    i = 0
    while abs(n) >= 1000 and i < len(units) - 1:
        n /= 1000.0
        i += 1
    return f"{n:,.2f} {units[i]}"


def human_bits(n: float) -> str:
    units = ["bps", "Kbps", "Mbps", "Gbps", "Tbps"]
    i = 0
    while abs(n) >= 1000 and i < len(units) - 1:
        n /= 1000.0
        i += 1
    return f"{n:,.2f} {units[i]}"


def compute(a: argparse.Namespace) -> dict:
    if a.dau <= 0:
        raise ValueError("--dau must be positive")
    if a.peak_factor < 1:
        raise ValueError("--peak-factor must be >= 1")

    reads_day = a.dau * a.reads_per_user
    writes_day = a.dau * a.writes_per_user
    r_avg = reads_day / SECONDS_PER_DAY
    w_avg = writes_day / SECONDS_PER_DAY
    r_peak = r_avg * a.peak_factor
    w_peak = w_avg * a.peak_factor
    total_peak = r_peak + w_peak

    write_bytes = a.write_size_kb * 1000
    read_bytes = a.read_size_kb * 1000
    storage_day = writes_day * write_bytes
    storage_year = storage_day * 365
    storage_retention_raw = storage_year * a.retention_years
    provisioned = storage_retention_raw * a.replication * (1 + a.index_overhead) * (1 + a.headroom)

    ingress_bps = w_peak * write_bytes * 8
    egress_bps = r_peak * read_bytes * 8
    concurrency = total_peak * (a.latency_ms / 1000.0)

    instances = None
    if a.rps_per_instance:
        raw = total_peak / a.rps_per_instance * (1 + a.headroom)
        instances = max(int(-(-raw // 1)), a.min_instances)

    lines = [
        f"Reads/day        = DAU × reads/user  = {a.dau:,} × {a.reads_per_user} = {reads_day:,.0f}",
        f"Writes/day       = DAU × writes/user = {a.dau:,} × {a.writes_per_user} = {writes_day:,.0f}",
        f"Avg read QPS     = {reads_day:,.0f} / 86,400 = {r_avg:,.1f}",
        f"Avg write QPS    = {writes_day:,.0f} / 86,400 = {w_avg:,.1f}",
        f"Peak read QPS    = {r_avg:,.1f} × {a.peak_factor} = {r_peak:,.1f}",
        f"Peak write QPS   = {w_avg:,.1f} × {a.peak_factor} = {w_peak:,.1f}",
        f"Read:write ratio = {(r_avg / w_avg) if w_avg else float('inf'):,.1f}:1",
        f"Storage/day      = {writes_day:,.0f} × {a.write_size_kb} KB = {human_bytes(storage_day)}",
        f"Storage/year     = {human_bytes(storage_day)} × 365 = {human_bytes(storage_year)}",
        f"Raw ({a.retention_years}y)       = {human_bytes(storage_year)} × {a.retention_years} = {human_bytes(storage_retention_raw)}",
        f"Provisioned      = raw × {a.replication} replicas × (1+{a.index_overhead}) index × (1+{a.headroom}) headroom = {human_bytes(provisioned)}",
        f"Peak ingress     = {w_peak:,.1f} × {a.write_size_kb} KB × 8 = {human_bits(ingress_bps)}",
        f"Peak egress      = {r_peak:,.1f} × {a.read_size_kb} KB × 8 = {human_bits(egress_bps)}",
        f"In-flight reqs   = peak QPS × latency (Little) = {total_peak:,.1f} × {a.latency_ms / 1000:.3f}s = {concurrency:,.1f}",
    ]
    if instances is not None:
        lines.append(
            f"Instances        = ceil({total_peak:,.1f} / {a.rps_per_instance} × (1+{a.headroom})), min {a.min_instances} = {instances}"
        )

    return {
        "inputs": vars(a),
        "results": {
            "avg_read_qps": r_avg,
            "avg_write_qps": w_avg,
            "peak_read_qps": r_peak,
            "peak_write_qps": w_peak,
            "storage_per_day_bytes": storage_day,
            "storage_per_year_bytes": storage_year,
            "provisioned_storage_bytes": provisioned,
            "peak_ingress_bps": ingress_bps,
            "peak_egress_bps": egress_bps,
            "in_flight_requests": concurrency,
            "instances": instances,
        },
        "lines": lines,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Capacity estimation with shown arithmetic")
    p.add_argument("--dau", type=float, required=True, help="daily active users")
    p.add_argument("--reads-per-user", type=float, default=10)
    p.add_argument("--writes-per-user", type=float, default=1)
    p.add_argument("--peak-factor", type=float, default=3)
    p.add_argument("--write-size-kb", type=float, default=1, help="avg stored bytes per write (KB)")
    p.add_argument("--read-size-kb", type=float, default=5, help="avg response size per read (KB)")
    p.add_argument("--retention-years", type=float, default=1)
    p.add_argument("--replication", type=float, default=3)
    p.add_argument("--index-overhead", type=float, default=0.3)
    p.add_argument("--headroom", type=float, default=0.3)
    p.add_argument("--latency-ms", type=float, default=100, help="avg request latency for Little's law")
    p.add_argument("--rps-per-instance", type=float, default=0, help="measured sustainable RPS per instance")
    p.add_argument("--min-instances", type=int, default=2)
    p.add_argument("--json", action="store_true", help="emit JSON instead of text")
    a = p.parse_args(argv)
    try:
        out = compute(a)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps({k: v for k, v in out.items() if k != "lines"}, indent=2, default=str))
    else:
        print("\n".join(out["lines"]))
        print("\nNOTE: estimates for sizing decisions; validate with load tests.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
