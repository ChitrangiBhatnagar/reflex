# 06 — SRE and chaos engineering audit

## Verdict

Reflex **simulates an SRE control loop** on a purpose-built mesh. It demonstrates incident records, Game Day buttons, risk tiers, and verification theater. It does **not** yet demonstrate independent detection, telemetry-based RCA, or production chaos engineering.

Chaos engineering here means: HTTP hooks mutate in-process behavior (`latency`, `error_rate`, `crash`, `memory_leak`, `malformed_response`, `db_pool_exhaustion`) for a duration. Redis “crash” is `SHUTDOWN NOSAVE`. That is a valid **sandbox fault injector**. It is not Gremlin/Litmus-grade experiment control.

## Capability inspection

| SRE practice | Status | Evidence |
|--------------|--------|----------|
| Failure detection | Partial / compromised | Probes + chaos boosts |
| Metrics collection | Sidecar only | OTel → Prometheus; agents unused |
| Log analysis | Partial | Docker logs for code-fix / system drawer; drawer blocked by proxy 403 |
| Distributed tracing | Missing for agents | Collector traces exporter is `debug` only |
| Incident correlation | Weak | Static topology; correlator passes signals through |
| RCA | Partial | Heuristics + LLM; chaos spoilers |
| Hypothesis generation | Weak | Alternatives list in heuristic; no test-of-hypothesis loop |
| Evidence collection | Partial | Metrics snapshots, HTTP excerpts, optional logs |
| Failure reproduction | Partial | Chaos + `break_demo.py` |
| Fault injection | Implemented in sandbox | `common/chaos.py`, scenarios.json |
| Experiment isolation | Local Compose only | Not a customer cluster |
| Blast radius | Weak | Duration on fault; no abort SLO |
| Steady-state definition | Weak | z-score window of 20 in process memory |
| Recovery validation | Partial | Re-probe; chaos-aware; PR URL shortcut |
| Rollback | Simulated | `rollback_deploy` clears chaos |
| Incident lifecycle | Implemented | Status enum + UI |
| Post-incident learning | Toy | Counts + hash memory |
| Remediation verification | Partial | Graph tests + mocked eval false_success |

## Honest vs simulated remediations

| Action | Reality |
|--------|---------|
| `kill_query` | Terminates `pg_sleep` backends on Reflex DB, not necessarily orders-svc pool holders |
| `flush_cache` | Deletes `inventory:*` Redis keys |
| `restart_service` | Docker restart if socket works; else chaos crash bounce |
| `rollback_deploy` | Clears chaos faults |
| `failover` | Returns success without changing Redis topology |
| `apply_code_patch` | Tests in temp copy; PR mutates workspace |

`kill_query` matching `pg_sleep` is a demo hook, not general stuck-query remediation.

## Safe demonstration design (do not run against production)

Use only the Compose mesh.

Controlled failures that already exist or are close:

| Failure | How to induce safely | Honest signal |
|---------|----------------------|---------------|
| DB pool exhaustion | scenario `connection_pool_exhaustion` | orders latency / errors on checkout, **not** chaos status |
| Slow API | `payments_latency_spike` | gateway/orders duration |
| Dependency timeout | payments latency | orders error body |
| Memory pressure | `silent_leak` | container stats or RSS if exported |
| Config / code error | `scripts/break_demo.py` `price` vs `price_cents` | catalog `/products` 500 + traceback |
| Worker failure | none real | would need a worker process |
| Queue backlog | none | Redis lists unused as a queue demo |
| Regression | catalog bug commit | tests fail + HTTP 500 |

## Compelling end-to-end demo (recommended)

**Name:** Catalog listing regression.

1. Start healthy stack. Shop lists products.  
2. Run `break_demo` (or equivalent) so `/products` raises `KeyError: price`.  
3. Detector polls business traffic only. Incident opens with HTTP 500 evidence.  
4. Pathologist cites traceback and `catalog-svc/main.py`, not chaos metadata.  
5. Strategist proposes restoring `price_cents`. `evaluate_patch` runs pytest and must pass.  
6. Warden pauses (Tier 2). UI shows diff + test output.  
7. Approve. Medic opens PR against current branch, never merges.  
8. Auditor keeps incident unresolved until `/products` is 200 after redeploy.  
9. Show the failed-patch path: empty diff must not be approvable (UI already blocks this).

This demo proves product value better than five chaos scenarios that the detector can read from `/__chaos__/status`.

## What to learn from real SRE

Gremlin documents health checks, halt/rollback, and blast radius. Litmus documents steady-state probes. Reflex should copy those ideas inside the sandbox: define steady state as shop checkout success, abort inject if gateway health dies, and never let the investigator read the injector’s answer key.
