# Reflex README / product claims audit (Phase 0)

**Audit date:** 2026-12-17  
**Method:** Read `README.md` + `PLANNING.md`, trace mechanisms in code, run automated checks where possible.

**Phase 1 policy note (approved direction):** Tier 2 must **not** auto-approve after a grace timeout. Only explicit human approval may run Tier 2/3 actions; timeouts may escalate or reject.

**Regression tests:** `reflex-api/tests/test_audit_regressions.py` reproduces findings; known bugs use `pytest.mark.xfail(strict=True)`.

**Baseline commands run on this machine**

| Command | Result |
|---------|--------|
| `docker compose up --build` | **Failed (again 2026-12-17)** — agent shell cannot reach `npipe://./pipe/dockerDesktopLinuxEngine` even after Docker Desktop reported running on the host. **Five-scenario Game Day results below are not recorded** — re-run locally when compose works. |
| `py -3.12 -m pytest -m "not eval_suite"` (in `reflex-api/`) | **24 passed**, 1 deselected (`eval_suite`) |
| `npm run build` (in `reflex-web/`) | **Passed** (exit 0, ~348s) — WASM SWC fallback because Application Control blocked native `@next/swc` binary. All 7 app routes built. |

**Legend:** ✅ working as claimed · ⚠️ partial / demo caveats · ❌ not implemented or contradicts “honest signals” goals · 🔬 needs Docker to verify end-to-end

---

## Docker Game Day (five README scenarios)

**Not run** — `docker compose up --build` failed from the automation environment (Docker API pipe unavailable). When the stack is up, inject via:

`curl -s -X POST http://localhost:8080/api/chaos/inject -H 'content-type: application/json' -d '{"scenario_id":"<id>"}'`

| Scenario | Recorded outcome |
|----------|------------------|
| `payments_latency_spike` | *(pending)* |
| `silent_leak` | *(pending)* |
| `connection_pool_exhaustion` | *(pending)* |
| `bad_deploy` | *(pending)* |
| `cascading_failure` | *(pending)* |

---

## Infrastructure & quickstart

| Claim | Status | Evidence / repro |
|-------|--------|----------|
| `docker compose up --build` runs full sandbox | 🔬 | `docker-compose.yml` defines mesh, data, observability, API, web — not verified live here. |
| Ops Console `localhost:3000`, API `8080`, gateway `8000`, chaos `8100`, Prometheus `9090`, Qdrant `6333` | 🔬 | Ports published in compose; not smoke-tested without Docker. |
| `cp .env.example .env` + optional `NVIDIA_API_KEY` | ✅ | `.env.example` documents Nemotron, data URLs, `REFLEX_AUTH_DISABLED=true` for local demo. |
| Phases 0–7 “complete” for sandbox demo | ⚠️ | UI + graph loop exist; several README mechanics rely on chaos leakage and simulated remediations (see agents/observability). |

---

## Target system (“the body”)

| Claim | Status | Evidence |
|-------|--------|----------|
| Eight-service e-commerce mesh with real endpoints | ✅ | `target-system/*` services + `gateway` routing. |
| `POST /__chaos__` fault hooks per service | ✅ | `target-system/common/chaos.py` pattern used across services. |
| OTel traces/metrics → collector | ⚠️ | SDK wired via compose env; **Prometheus only scrapes otel-collector:8889** (`prometheus/prometheus.yml`). Agent detection does **not** query Prometheus. |
| Five Game Day scenarios in chaos-engine | ✅ | Scenarios JSON + `chaos-engine` routes (README curl examples). |
| Exercise mesh via login / products / orders curls | 🔬 | Documented in README; requires running stack. |

---

## Data layer

| Claim | Status | Evidence |
|-------|--------|----------|
| Postgres schema (incidents, signals, agent_events, actions, approvals, action_effectiveness) | ✅ | `reflex-api/app/db/schema.sql`, SQLAlchemy models. |
| LangGraph Postgres checkpointer | ✅ | `graph.py` `AsyncPostgresSaver` + incident `thread_id`. |
| Qdrant `incident_memory` collection | ✅ | `memory.py`, startup init in `db/init.py`. |
| Redis event bus → WebSocket fan-out | ⚠️ | `events.publish_event` + `ws.py` — 🔬 not verified without Redis. |
| Startup seed demo incident (`SEED_ON_STARTUP`) | ✅ | `scripts/seed.py`, env in `.env.example`. |
| Deterministic embeddings default | ✅ | `embeddings.py` `EMBEDDING_PROVIDER=deterministic` — README does not yet warn similarity is not semantic (Phase 4/5 scope). |

---

## Agent system (LangGraph)

| Claim | Status | Evidence |
|-------|--------|----------|
| Real `StateGraph` with cycles (retry, escalation) | ✅ | `graph.py`; tests in `tests/test_graph_routes.py`, `tests/test_graph_flows.py`. |
| Nine agents as documented | ✅ | `app/agents/*.py` wired in `graph.py`. |
| Warden risk tiers; Tier 2/3 `interrupt()` | ✅ | `warden.py` + `Command(resume=...)` in `runner.py`; graph tests cover approve/reject/grace/Tier1. |
| Every step writes `agent_events` with reasoning | ⚠️ | Implemented per agent; **quality** varies (LLM fallback = heuristic JSON). |
| Sentinel: statistics, no LLM | ⚠️ | No LLM, but probes **`/__chaos__/status`** and applies artificial latency/error boosts (`helpers.probe_mesh_signals`). Keeps top outliers when no anomaly (“demo continuity”) — `sentinel.py`. |
| Correlator uses topology + optional LLM | ✅ | `correlator.py`. |
| Pathologist cites traces/logs/metrics | ❌ / ⚠️ | Heuristic/LLM uses **chaos_fault** in evidence (`pathologist._heuristic_diagnosis`); no trace/log query tools. Gives away injected fault type. |
| Strategist uses `action_effectiveness` | ⚠️ | Heuristic path does; **LLM `chosen_plan` accepted including `risk_tier`** without validation (`strategist.py` lines 61–79). |
| Medic executes real remediations | ⚠️ | `kill_query` / `flush_cache` hit real PG/Redis; restarts/rollback via chaos-engine; **`failover` returns simulated `ok: True`** (`medic.py`). |
| Auditor re-probes same way as Sentinel | ⚠️ | Same `probe_mesh_signals` (chaos-aware), fixed sleep `AUDITOR_WAIT_SECONDS`. |
| Tutor updates learning scores | ⚠️ | Frequency counts in `tutor.py`; increments failure even when no action executed (e.g. rejection) — Phase 1 fix. |
| Incidents open from detection, not chaos router | ❌ | `routers/chaos.py` hard-maps `scenario_id` → `affected_services` and **`asyncio.create_task(start_incident_graph)`** without waiting; not deduplicated. |
| `time_to_detect` recorded | ❌ | `Incident.time_to_detect_ms` exists but stays `0` on create (`runner.create_incident`). |

---

## API & governance

| Claim | Status | Evidence |
|-------|--------|----------|
| REST endpoints listed in README / PLANNING | ✅ | Routers under `reflex-api/app/routers/`. |
| WebSocket `/ws/events` live timeline | ⚠️ | Implemented in `ws.py` — 🔬 needs running stack. |
| Approval resume via `POST /api/approvals/{id}/decide` | ✅ | `approvals.py` → `resume_incident_graph`. |
| API token for mutating endpoints | ⚠️ | `auth.py` scopes + `X-Reflex-Api-Key`; **default `REFLEX_AUTH_DISABLED=true`** in `.env.example` (open local demo). |
| Chaos blocked when `REFLEX_ENV=production` | ✅ | `routers/chaos.py`. |
| CORS restricted / ports on 127.0.0.1 | ❌ | Compose binds `0.0.0.0` (e.g. `8080:8080`); CORS not tightened — Phase 1. |
| MCP server tools | ⚠️ | `reflex-mcp/` present — not exercised in Phase 0. |

---

## Ops Console (`reflex-web`)

| Claim | Status | Evidence |
|-------|--------|----------|
| Next.js 15 + shadcn, routes (/, incidents, approvals, chaos, memory, learning) | ✅ | `app/` pages; `npm run build` compiles. |
| Live System Graph driven by real API/WebSocket | ⚠️ | Wired when `NEXT_PUBLIC_API_URL` set; **hosted demo uses browser simulation** (`README` → `lib/demo.ts`). |
| Vercel demo mode without backend | ✅ | Documented; badge + banner behavior. |
| Vitals line from real health signals | ⚠️ | Consumes API metrics when live; demo mode simulated — 🔬 UI review not done here. |
| Memory Map from real Qdrant vectors | ⚠️ | API `memory` routes; deterministic embeddings ⇒ geometric layout not semantic. |
| Decision Graph / Reasoning Viewer | ⚠️ | UI components exist — 🔬 needs live incident to validate data binding. |
| README 15-second gif / architecture diagram | ❌ | Not in repo (PLANNING “definition of done” item). |

---

## Observability (README flow diagram)

| Claim | Status | Evidence |
|-------|--------|----------|
| OTel Collector → Prometheus for Sentinel | ❌ | Collector + Prometheus run, but **Sentinel never queries Prometheus**; uses HTTP health + chaos status. |
| Grafana | ❌ | Stretch goal; not in compose. |
| Trace backend for Pathologist | ❌ | No Jaeger/Tempo; no trace-id tools. |

---

## Evaluation & testing

| Claim | Status | Evidence |
|-------|--------|----------|
| Scenarios double as integration harness | ⚠️ | `reflex-api/evals/` with JSON fixtures + `test_eval_suite` (marked `eval_suite`). **Run:** `pytest -m eval_suite`. **Last run:** failed remediation stage on 3/10 scenarios (`payments_latency_spike`, `cascading_failure`, `misleading_log` — wrong action target vs `expected_fix`); 7/10 scenarios pass all stages. Needs mocked mesh + offline LLM only (no Docker). |
| `make eval` multi-run report | ❌ | No `Makefile`; Phase 4. |
| Pytest graph tests (mocked LLM/external) | ✅ | Phase 0: `tests/test_graph_*.py` + existing eval unit tests; CI runs `-m "not eval_suite"`. |
| GitHub Actions CI | ✅ | `.github/workflows/ci.yml` — ruff on tests, pytest, `reflex-web` build. |

---

## Finding → reproduction

| Finding | Reproduction |
|---------|--------------|
| Warden trusts LLM `risk_tier` | `tests/test_audit_regressions.py::test_warden_derives_risk_from_policy_table_not_plan_tiers` (xfail) |
| Tutor learns on rejected plan | `tests/test_audit_regressions.py::test_rejected_plan_must_not_increment_action_effectiveness` (xfail) |
| Tier 2 grace auto-approves | `tests/test_audit_regressions.py::test_tier2_grace_must_not_auto_approve` (xfail); `test_grace_scheduler_currently_auto_approves_on_timeout` (pass, documents today) |
| Sentinel reads chaos status | `test_sentinel_probe_reads_chaos_status_endpoint` |
| Pathologist cites chaos fault | `test_pathologist_heuristic_cites_chaos_fault_type` |
| Chaos router starts graph + maps services | `test_chaos_inject_maps_scenario_id_to_affected_services` |
| `time_to_detect_ms` always 0 | `test_time_to_detect_left_at_zero_on_run_start` |
| Sentinel not using Prometheus | `test_sentinel_probe_does_not_query_prometheus` |
| Ports not bound to localhost | `test_compose_publishes_api_on_all_interfaces` |
| Simulated failover `ok: True` | `test_medic_failover_is_simulated_success` |
| Sentinel demo continuity outliers | `test_sentinel_keeps_top_outliers_for_demo_continuity` |
| LLM errors not logged | `test_llm_client_swallows_exceptions_without_logging` |
| Strategist stores LLM tiers | `test_strategist_persists_llm_risk_tier_on_actions` |
| LangGraph routing / retries | `tests/test_graph_routes.py`, `tests/test_graph_flows.py` |
| Full fixture suite | `pytest -m eval_suite` (see Evaluation below) |

---

## Known gaps aligned with Phases 1–4 plan (not bugs in Phase 0)

These are **confirmed in code** and scheduled for later phases; listed so README “honest remediation” work is scoped:

1. Agents read chaos state (`probe_mesh_signals`, Pathologist `chaos_fault` evidence).  
2. Chaos inject path bypasses detection (`chaos.py` scenario → `affected_services` mapping).  
3. Strategist/Warden trust LLM `risk_tier` / plan shape.  
4. Medic `failover` / some chaos remediations simulated.  
5. `MAX_RETRIES=2` semantics vs retry loop (`auditor.py` / `graph.py`).  
6. Approval endpoint idempotency / stale 409 — not implemented.  
7. `llm_client` silent fallback without provenance on events.  
8. Sync LLM/Qdrant inside async nodes.  
9. `asyncio.create_task` for graph runs without task tracking (`chaos.py`, `grace.py`).  
10. Deterministic embeddings for memory similarity.

---

## Phase 0 deliverables checklist

| Item | Done |
|------|------|
| Baseline attempted (compose + tests + web build) | Yes (compose blocked by Docker) |
| `reflex-api/tests` pytest suite + graph flow coverage | Yes |
| GitHub Actions workflow | Yes |
| This audit document | Yes |

**Next:** Phase 1 — safety and correctness (Pydantic plan validation, Tutor/action accounting, retries, approvals 409, LLM provenance, async I/O, background task logging, auth/CORS/localhost bind) after your approval.