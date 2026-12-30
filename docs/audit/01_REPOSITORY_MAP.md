# 01 — Repository map

**Evidence class:** observed from filesystem, git, graphify orientation, and source reads.

## Top-level layout

| Path | Role | Status |
|------|------|--------|
| `reflex-api/` | FastAPI, LangGraph, evals, tests | Active |
| `reflex-web/` | Next.js Ops Console + shop | Active |
| `reflex-mcp/` | MCP stdio server over HTTP API | Active, thin wrapper |
| `target-system/` | Mesh + chaos-engine | Active sandbox “body” |
| `otel-collector/`, `prometheus/` | Observability sidecars | Running; unused by agents |
| `scripts/` | Demo break/reset, live demo check | Partially uncommitted |
| `docs/AUDIT.md` | 2026-12-17 claims audit | Historical; some findings later fixed |
| `PLANNING.md` | Original build prompt | Spec, not proof |
| `DEMO_STATUS.md` | Session log | Partially stale vs current UI |
| `.env` | Local secrets | Present; not audited for values |
| `.github_token` | Gitignored token file | Present on disk; contents not read |
| `graphify-out/` | Knowledge graph | Local tooling, gitignored |

Python application + tests + evals ≈ **6,235 lines** (excluding `.venv`).

## Entry points

| Entry | File | Notes |
|-------|------|-------|
| API | `reflex-api/app/main.py` | FastAPI lifespan: DB init, Qdrant, seed, graph, approval recovery |
| Graph | `reflex-api/app/graph.py` | `StateGraph` of 9 nodes |
| Runner | `reflex-api/app/runner.py` | create incident, `ainvoke`, resume |
| UI | `reflex-web/app/*` | `/demo`, `/shop`, `/system`, `/`, `/approvals`, `/chaos`, `/memory`, `/learning` |
| MCP | `reflex-mcp/src/reflex_mcp/server.py` | Tools map 1:1 to REST |
| Compose | `docker-compose.yml` | 14 services |
| Chaos | `target-system/chaos-engine/main.py` | inject / remediate |

## Backend modules

**Active control plane:** `graph.py`, `state.py`, `runner.py`, `agents/*`, `helpers.py`, `llm_client.py`, `plan_validation.py`, `grace.py`, `auth.py`, `ws.py`, `ws_auth.py`, `events.py`, `memory.py`, `embeddings.py`, `topology.py`, `background.py`, `audit.py`.

**Routers:** `data.py`, `system.py`, `approvals.py`, `chaos.py`, `detect.py` (untracked).

**Code-fix slice (working tree, largely uncommitted):** `code_context.py`, `code_patch.py`, `github_pr.py`, `routers/detect.py`, agent edits in pathologist/strategist/medic/auditor/warden.

**Data:** `db/models.py`, `db/schema.sql`, `db/init.py` (`create_all`, no Alembic), `db/session.py`.

## Agents (files)

`sentinel.py`, `correlator.py`, `pathologist.py`, `strategist.py`, `warden.py`, `medic.py`, `auditor.py`, `archivist.py`, `tutor.py`. Shared helpers in `agents/helpers.py`. Package `__init__.py` re-exports all nine.

## Frontend

Active pages exist for shop, system, demo. `lib/demo.ts` is a **browser simulation** gated by `NEXT_PUBLIC_DEMO_MODE`. `lib/proxyPolicy.ts` is the console allow-list. No first-party frontend unit tests; Playwright appears only transitively in the lockfile.

## Tests and evals

18 test modules under `reflex-api/tests/`. Eval fixtures: `evals/scenarios/01`–`10`. Harness mocks mesh, DB, and forces `LLM_PROVIDER=offline`.

## Git

- 34 commits on current history walk.
- Current branch: `demo-ready` tracking `origin/demo-ready`, **ahead 6**.
- `main` is at `9866157` (“Target remediations at the diagnosed service…”).
- Large dirty tree: agent/UI edits plus untracked code-fix files.
- Commit messages are specific and sequential (demo readiness, safety, MCP). Ownership of each commit is **not inferred**.

## Disconnected / leftover / experimental

| Item | Why |
|------|-----|
| Prometheus + OTel collector | Scraped/exported; agents never query them |
| `lib/demo.ts` | Hosted/offline simulation path |
| `docs/AUDIT.md` | Old findings; auth defaults and xfails later changed |
| `DEMO_STATUS.md` “What’s missing” | Still says no `/shop` `/system` `/demo`; later session log contradicts this |
| `scale_service`, `toggle_feature_flag` in `ACTION_RISK_TIERS` | In policy table; not in `action_library()` |
| Approval CHECK still allows `auto_approved_grace_period` | Policy now rejects on timeout |
| `reflex-api` Dockerfile installs `requirements-dev.txt` | Dev deps in runtime image |
| `code_patch` / `github_pr` / `detect` | Experimental slice, not fully landed |

## Execution paths (actual)

1. **Chaos demo:** UI/MCP `POST /api/chaos/inject` → chaos-engine → sleep 1s → `start_incident_graph` with mapped services → Sentinel probes mesh **including chaos status** → … → Medic remediates via chaos-engine/SQL/Redis → Auditor re-probes.
2. **Manual run:** `POST /api/incidents/run` starts graph without chaos.
3. **HTTP detect:** `POST /api/detect/scan` probes catalog `/products` only; **not linked from the UI**.
4. **Approval:** Warden `interrupt()` → `/approvals` → `Command(resume=...)`.
5. **Code patch:** HTTP-error signature → Strategist asks LLM for diff → `evaluate_patch` → Tier 2 interrupt → Medic `open_fix_pr` if tests passed.
6. **MCP:** stdio tools call the same REST API with `REFLEX_API_KEY`.

## Live stack during audit

`docker compose ps`: all listed services healthy. API health `phase: 5`. Gateway published on host `18000` via uncommitted `docker-compose.override.yml`. Catalog `/products` returned 200. Incident store held 41 incidents. Seven incidents were `awaiting_approval`.
