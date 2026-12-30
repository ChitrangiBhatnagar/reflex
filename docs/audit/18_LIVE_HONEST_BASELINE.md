# Live honest baseline

**Date:** 2026-12-30  
**Branch:** `honest-loop`  
**Stack:** local Docker Compose mesh  
**Method:** After removing chaos-status leakage, each live scenario was injected and the agent loop was allowed to run. Detection means Sentinel reported at least one anomaly. Correct RCA means the stored signature/summary named the true service and fault class. Recovery means the incident reached `resolved`.

Chaos `/__chaos__/status` was not used by Sentinel, Auditor, or Pathologist. Inject no longer hardcodes `affected_services`.

## Results (3 runs each)

| Scenario | Detected | Correct RCA | Recovered | Notes |
|----------|----------|-------------|-----------|-------|
| `payments_latency_spike` | 3/3 | 3/3 | 3/3 | Business `/ready` latency ~3000ms on payments-svc |
| `silent_leak` | 0/3 | 0/3 | 0/3 | Memory leak does not change HTTP `/health` or `/stock` during the probe window |
| `connection_pool_exhaustion` | 0/3 | 0/3 | 0/3 | orders-svc request path does not use Postgres; held connections are invisible to HTTP probes |
| `bad_deploy` | 3/3 | 3/3 | 3/3 | Catalog `/products` sampled 10 times; malformed JSON is visible. Run 2 reached approval after the 180s poll and resolved after rollback approval |
| `cascading_failure` | 0/3 | 0/3 | 0/3 | Redis is restarted by Compose in about 1s; Sentinel probes after 2s and sees Redis up |

First `bad_deploy` pass with 3 catalog samples missed 3/3 because 20% malformed responses can be absent from a short sample. That pass is not the recorded baseline.

## What this baseline is

This is the first live score after the answer key was removed. Payments latency and catalog malformed responses are observable on business HTTP. Silent leak, pool exhaustion, and Redis crash are not reliably observable with the current probes and restart timing.

Raw rows: [18_LIVE_HONEST_BASELINE.json](./18_LIVE_HONEST_BASELINE.json)
