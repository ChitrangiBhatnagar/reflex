# REFLEX — Master Build Prompt for Cursor

**How to use this file:** Paste this entire document as your first message to Cursor in an empty repo (Composer/Agent mode), or save it as `PLANNING.md`, commit it, and tell Cursor to "read PLANNING.md and start Phase 0." Either way, **drive it phase by phase** — after each phase, tell Cursor to run/build and show you it works before moving to the next. A single "build all of this now" message will produce something that looks plausible and doesn't run. This document is also standalone: everything needed to build Reflex is here, without needing the companion strategy doc.

---

## 0. Mission & non-negotiables

You are building **Reflex** — an autonomous SRE platform. Nine specialized agents (built as a single cyclical LangGraph `StateGraph`, not a linear chain) observe a live, sandboxed microservice mesh; correlate anomalies into incidents; diagnose root cause with cited evidence; propose a risk-tiered remediation plan; execute what's safe to execute alone; pause for human approval on anything risky; verify the fix actually worked; and get measurably better after every incident via a persisted, queryable memory.

Non-negotiables — do not simplify these away to save time:
1. The agent system is a **real LangGraph `StateGraph`** with conditional edges and cycles (retry loop, escalation branch), not a hardcoded if/else chain wearing a LangGraph costume.
2. Human approval is implemented with LangGraph's **actual `interrupt()` primitive** plus a checkpointer — not a polling hack or a fake modal that doesn't actually pause execution.
3. Every agent decision is **explainable**: every node writes a `reasoning` string and an `evidence` payload to the database before moving on. If you can't show *why* an action was chosen, the requirement isn't met.
4. There is a real, working **risk-tier system** (below) gating which actions execute automatically vs. require a human.
5. The whole thing runs with `docker compose up`. No step requires a cloud account.

---

## 1. Tech stack (pin these)

- **Frontend:** Next.js 15 (App Router), React 19, Tailwind CSS, Framer Motion, Recharts (or D3 for the system graph if you want more control), TypeScript throughout.
- **Backend:** Python 3.12, FastAPI, Uvicorn, Pydantic v2.
- **Agents:** LangGraph (latest — **check current docs for the exact human-in-the-loop API before implementing Section 8**, it evolves quickly; as of writing, the pattern is a `checkpointer` + calling `interrupt(payload)` inside a node, which raises `GraphInterrupt`, persists state, and resumes via `Command(resume=...)` from outside the graph).
- **LLM:** OpenAI SDK by default (a fast/cheap model for classification-heavy agents like Correlator, a stronger model for Pathologist/Strategist reasoning). Put every call behind a thin `llm_client.py` so swapping to a local model via Ollama, or another provider, is a one-file change — don't hardcode the SDK call into every agent.
- **Embeddings:** `text-embedding-3-small` (OpenAI) by default; support a local fallback (`BAAI/bge-small-en-v1.5` via `sentence-transformers` or `fastembed`) behind the same abstraction, since dimensions differ (1536 vs. 384) and the Qdrant collection needs to match whichever is active.
- **Vector DB:** Qdrant (docker image `qdrant/qdrant`), not pgvector — this is a deliberate choice: a dedicated vector service is a stronger, more legible signal of intent than a Postgres extension, and it's one extra Compose service, not meaningfully more setup.
- **Data:** PostgreSQL 16, Redis 7 (event bus via Redis Streams + pub/sub for WebSocket fan-out).
- **Observability:** OpenTelemetry SDK in every sandbox service, OTel Collector, Prometheus. Grafana is a stretch goal, not core.
- **Infra:** Docker + Docker Compose. One `docker-compose.yml` for the whole system.

---

## 2. Monorepo structure

```
reflex/
├── docker-compose.yml
├── .env.example
├── README.md
├── target-system/                 # "the body" — sandboxed mesh Reflex heals
│   ├── gateway/
│   ├── auth-svc/
│   ├── catalog-svc/
│   ├── orders-svc/
│   ├── payments-svc/
│   ├── inventory-svc/
│   └── chaos-engine/               # fault injection controller
├── reflex-api/                    # FastAPI + LangGraph
│   ├── app/
│   │   ├── main.py
│   │   ├── agents/                 # one file per agent
│   │   │   ├── sentinel.py
│   │   │   ├── correlator.py
│   │   │   ├── pathologist.py
│   │   │   ├── strategist.py
│   │   │   ├── warden.py
│   │   │   ├── medic.py
│   │   │   ├── auditor.py
│   │   │   ├── archivist.py
│   │   │   └── tutor.py
│   │   ├── graph.py                # StateGraph assembly
│   │   ├── state.py                # ReflexState schema
│   │   ├── llm_client.py           # provider-agnostic LLM wrapper
│   │   ├── embeddings.py
│   │   ├── db/                     # SQLAlchemy models + migrations
│   │   ├── routers/                # one file per API resource
│   │   └── ws.py                   # WebSocket event fan-out
│   └── requirements.txt
├── reflex-web/                    # Next.js
│   ├── app/
│   │   ├── page.tsx                 # Ops Console home
│   │   ├── incidents/[id]/page.tsx
│   │   ├── approvals/page.tsx
│   │   ├── memory/page.tsx
│   │   ├── chaos/page.tsx
│   │   └── learning/page.tsx
│   ├── components/
│   └── lib/
└── otel-collector/
    └── otel-collector-config.yaml
```

---

## 3. The target system ("the body")

Eight components, each a minimal FastAPI service (a handful of real endpoints, not stubs that only exist to crash):

`gateway` → `auth-svc`, `catalog-svc`, `orders-svc` → `payments-svc`, `inventory-svc` → `postgres`, `redis`. Model a plausible e-commerce call graph: gateway routes to the others; orders-svc calls payments-svc and inventory-svc; everything reads/writes through shared postgres and redis.

Every service:
- Is instrumented with the OpenTelemetry Python SDK (traces + metrics), exporting to the OTel Collector.
- Exposes a hidden **`POST /__chaos__`** endpoint accepting `{"fault_type": str, "params": dict, "duration_seconds": int}`. Fault types to support: `latency` (add N ms to every response), `error_rate` (fail X% of requests with 500), `crash` (process exits, container restarts — use this to prove Medic's restart action really does something), `memory_leak` (steadily climbing memory usage over the injection window), `malformed_response` (return invalid JSON for X% of requests), `db_pool_exhaustion` (hold N connections open, simulating a stuck query).
- The `chaos-engine` service is the single control point the frontend's Chaos Console talks to — it fans out `/__chaos__` calls to the right target service(s) so the frontend never needs to know service topology directly.

---

## 4. Data model

### 4.1 Postgres schema

```sql
CREATE EXTENSION IF NOT EXISTS "pgcrypto"; -- for gen_random_uuid()

CREATE TABLE incidents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved_at TIMESTAMPTZ,
    status TEXT NOT NULL CHECK (status IN
        ('detected','correlating','diagnosing','planning','awaiting_approval',
         'executing','verifying','resolved','escalated','failed')),
    severity TEXT NOT NULL CHECK (severity IN ('low','medium','high','critical')),
    affected_services TEXT[] NOT NULL,
    root_cause_signature TEXT,      -- stable label used for learning lookups, e.g. "payments_svc_latency_cascade"
    root_cause_summary TEXT,
    time_to_detect_ms INT,
    time_to_resolve_ms INT,
    scenario_id TEXT                -- which chaos scenario triggered this, if any
);

CREATE TABLE signals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    service TEXT NOT NULL,
    metric TEXT NOT NULL,
    value FLOAT NOT NULL,
    baseline FLOAT,
    z_score FLOAT,
    detected_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    incident_id UUID REFERENCES incidents(id)
);

-- Every agent step. This table IS the Event Timeline and the Reasoning Viewer.
CREATE TABLE agent_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id UUID REFERENCES incidents(id),
    agent_name TEXT NOT NULL,        -- sentinel | correlator | pathologist | strategist | warden | medic | auditor | archivist | tutor
    step_type TEXT NOT NULL,         -- signal | correlation | diagnosis | plan | approval_request | approval_decided | action | verification | memory_write | learning_update
    input_summary JSONB,
    output JSONB NOT NULL,
    reasoning TEXT,                  -- natural-language explanation, rendered directly in the Reasoning Viewer
    confidence FLOAT,
    evidence JSONB,                  -- trace ids / log lines / metric snapshots / matched historical incident ids
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE actions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id UUID REFERENCES incidents(id),
    action_type TEXT NOT NULL,       -- restart_service | rollback_deploy | scale_service | kill_query | flush_cache | toggle_feature_flag | failover
    target_service TEXT NOT NULL,
    params JSONB,
    risk_tier INT NOT NULL CHECK (risk_tier IN (1,2,3)),
    predicted_effectiveness FLOAT,
    status TEXT NOT NULL CHECK (status IN ('proposed','rejected','approved','executing','succeeded','failed')),
    is_chosen BOOLEAN NOT NULL DEFAULT false,
    executed_at TIMESTAMPTZ,
    outcome TEXT                     -- resolved | partial | no_effect | made_worse
);

CREATE TABLE approvals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    action_id UUID REFERENCES actions(id),
    requested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at TIMESTAMPTZ,
    decision TEXT CHECK (decision IN ('approved','rejected','auto_approved_grace_period')),
    decided_by TEXT,
    reasoning_snapshot JSONB         -- freeze exactly what evidence the approver saw
);

-- What Strategist reads, what Tutor writes. This table IS the Learning Dashboard.
CREATE TABLE action_effectiveness (
    root_cause_signature TEXT NOT NULL,
    action_type TEXT NOT NULL,
    success_count INT NOT NULL DEFAULT 0,
    failure_count INT NOT NULL DEFAULT 0,
    avg_time_to_resolve_ms INT,
    last_updated TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (root_cause_signature, action_type)
);
```

### 4.2 Qdrant collection

```
Collection: incident_memory
Vector size: 1536 (text-embedding-3-small) — or 384 if using the local fallback; must match embeddings.py
Distance: Cosine

Payload:
{
  incident_id: str,
  embedding_text: str,        // what was actually embedded: symptom + root_cause_summary, concatenated
  root_cause_signature: str,
  affected_services: string[],
  action_taken: str,
  outcome: str,                // resolved | escalated | failed
  severity: str,
  resolved_in_ms: int,
  created_at: str (ISO)
}
```

This collection is what the Memory Map visualizes (2D projection, e.g. UMAP over the stored vectors, computed on demand or cached) and what Pathologist queries for "have we seen this before."

---

## 5. Agent system (LangGraph)

### 5.1 State schema (`state.py`)

```python
from typing import TypedDict, Optional, Literal

class ReflexState(TypedDict):
    incident_id: str
    raw_signals: list[dict]
    correlated_signals: list[dict]
    service_topology: dict
    diagnosis: Optional[dict]          # {root_cause, confidence, evidence, alternatives, root_cause_signature}
    candidate_actions: list[dict]
    chosen_plan: list[dict]
    approval_status: Optional[Literal["pending", "approved", "rejected", "auto_approved"]]
    execution_results: list[dict]
    verification_result: Optional[dict]
    retries: int
    max_retries: int
```

### 5.2 Graph topology

```
Sentinel ──(signal batch)──▶ Correlator ──(incident formed)──▶ Pathologist
Pathologist ──(diagnosis)──▶ Strategist ──(plan)──▶ Warden

Warden ──(all actions Tier 1)────────────────▶ Medic
Warden ──(any action Tier 2/3)──▶ interrupt() ──(human resumes via Command)──▶ Medic

Medic ──(executed)──▶ Auditor
Auditor ──(verified resolved)────────────▶ Archivist ──▶ Tutor ──▶ END
Auditor ──(not resolved, retries < max)──▶ Strategist   (re-plan with the failed action excluded)
Auditor ──(not resolved, retries ≥ max)──▶ Archivist (logged as escalated) ──▶ END
```

Build this with `StateGraph(ReflexState)`, `add_conditional_edges` out of Warden (routing on whether the pending plan contains any Tier-2/3 action) and out of Auditor (routing on `verification_result.resolved` and `retries` vs. `max_retries`). This cyclical, conditional structure is the entire point of using LangGraph instead of a plain function pipeline — don't flatten it.

**Human-in-the-loop, concretely:** inside Warden's node function, once you've determined the plan needs approval, call `interrupt({"incident_id": ..., "plan": ..., "reasoning": ..., "evidence": ...})`. This raises `GraphInterrupt`, and — because the graph is compiled with a checkpointer — persists the full state at that point. Your FastAPI approval endpoint resumes the graph by invoking it again with `Command(resume={"decision": "approved" | "rejected"})` against the same `thread_id`. **Important, verified gotcha:** on resume, LangGraph re-executes the *entire* Warden node from the top, not just the line after `interrupt()` — so keep everything before the `interrupt()` call in that node side-effect-free/idempotent (e.g., don't write the `agent_events` row for "plan drafted" inside Warden before the interrupt; write it in Strategist instead, or guard it so it doesn't double-write on resume).

Use a **Postgres-backed checkpointer** (the official LangGraph Postgres checkpoint package) so interrupted incidents survive an API restart — verify the current package/class name against LangGraph's docs since it's a fast-moving library, but the shape is: create the checkpointer against your Postgres connection, pass it to `.compile(checkpointer=...)`, and use the incident's `id` as the `thread_id` in every `config`.

### 5.3 Per-agent contract

Each agent node is a Python function `(state: ReflexState) -> dict` (a partial state update). Each one, before returning, writes one row to `agent_events` with a populated `reasoning` field — this is not optional instrumentation, it's the mechanism the whole explainability requirement depends on.

| Agent | Input | Output | Prompting notes |
|---|---|---|---|
| **Sentinel** | Rolling metric windows per service | `raw_signals: list[dict]` when a metric deviates from its rolling baseline (z-score or EWMA — not a hardcoded threshold) | No LLM needed here — pure statistics. Keep it that way; it's more credible, not less, that the cheapest layer is the fastest one. |
| **Correlator** | `raw_signals` across services in a short time window + `service_topology` | `correlated_signals`, a formed incident (or a decision that these are unrelated) | LLM call: given topology + concurrent signals, group into incidents and estimate blast radius. Structured JSON output. |
| **Pathologist** | Correlated incident, traces/logs, `service_topology`, top-k similar past incidents from Qdrant | `diagnosis: {root_cause, confidence, evidence[], alternatives[], root_cause_signature}` | This is the agent that must cite evidence, not assert. Prompt it to ground every hypothesis in a specific trace span, log line, or matched historical incident id — reject ungrounded output in code (validate `evidence` is non-empty before accepting). |
| **Strategist** | `diagnosis`, runbook/action library, `action_effectiveness` table (joined via `root_cause_signature`, falling back to vector similarity for signatures never seen before) | `candidate_actions[]` scored, `chosen_plan[]` | The scoring should visibly use `action_effectiveness` — this is what makes "learns from every failure" true rather than aspirational copy. |
| **Warden** | `chosen_plan` | `approval_status`, may call `interrupt()` | Pure policy logic — risk-tier classification table (see Part 3 in the strategy doc / restated below), not an LLM call. Deterministic and auditable is the correct choice here, not "more AI." |
| **Medic** | Approved plan | `execution_results[]` | Executes against the target system: Docker control (via the Docker SDK or `docker compose` CLI wrapped) for restarts/scaling, direct SQL for `kill_query`, HTTP calls to the target services for flag toggles. |
| **Auditor** | `execution_results`, re-sampled signals for the affected services | `verification_result: {resolved: bool, still_anomalous: list[str]}` | Re-run Sentinel's statistical check on the same services/metrics after a defined wait window (e.g. 30s of sandbox time) — verification uses the same rigor as detection, not a vibe check. |
| **Archivist** | Full incident record | Writes to Postgres `incidents`/`actions` + embeds and upserts to Qdrant `incident_memory` | Embed `symptom_summary + root_cause_summary`, not the raw logs — the embedding should represent *what happened*, not noise. |
| **Tutor** | Verified outcome | Updates `action_effectiveness` (increment success/failure count, update rolling avg resolve time) | Simple frequency-weighted scoring for the MVP is fine and honest; note Thompson Sampling / UCB as the stretch-goal upgrade to a true contextual bandit — don't claim the MVP does more than it does. |

---

## 6. Backend API (FastAPI)

```
GET  /api/incidents                      list incidents (filter: status, service, severity)
GET  /api/incidents/{id}                 full detail incl. agent_events + actions
GET  /api/incidents/{id}/events          agent_events for one incident, ordered — powers the Reasoning Viewer
GET  /api/system/graph                   current service topology + live health state per node
GET  /api/system/metrics/{service}       recent metric series (for graph-node sparklines)
GET  /api/approvals/pending              approval inbox
POST /api/approvals/{action_id}/decide   {"decision": "approved" | "rejected"} → resumes the interrupted graph via Command
POST /api/chaos/inject                   {"scenario_id": str} OR {"service": str, "fault_type": str, "params": {}}
GET  /api/chaos/scenarios                the 5 canned Game Day scenarios (id, name, description)
GET  /api/memory/map                     2D projection of incident_memory vectors, for the Memory Map
GET  /api/memory/similar/{incident_id}   nearest historical incidents by vector similarity
GET  /api/learning/effectiveness         action_effectiveness table — powers the Learning Dashboard
WS   /ws/events                          live stream of every new agent_events row + incident status change
```

The WebSocket is what makes the Event Timeline and Live System Graph feel alive rather than polled — every `agent_events` insert and every `incidents.status` change should publish to a Redis pub/sub channel that `ws.py` fans out to connected clients. Message shape: `{"type": "agent_event" | "incident_status" | "chaos_injected", "payload": {...}}`.

---

## 7. Frontend (Next.js)

| Route | Purpose | Key components |
|---|---|---|
| `/` | Ops Console home | **Live System Graph** (hero — force-directed node/edge diagram of the 8-service mesh; node color = health state; pulse animation on anomaly), incident feed sidebar, headline stats (MTTR, autonomous resolution rate, open incidents) |
| `/incidents/[id]` | Incident detail | **Agent Reasoning Viewer** (chronological, expandable `agent_events` trace), **Decision Graph** (Strategist's candidate actions as a small tree/graph with the chosen path highlighted and scores annotated), evidence panel, outcome |
| `/approvals` | Human approval inbox | Pending Tier-2/3 actions with full reasoning bundle, Approve/Reject, grace-period countdown for Tier 2, decision audit log |
| `/memory` | Institutional memory | **Memory Map** (2D scatter of `incident_memory`, new incidents animate in live, click a point to see that incident), **Recovery History** table (filterable: time, service, root cause, action, tier, outcome, MTTR) |
| `/chaos` | Game Day console | Buttons for the 5 scenarios + a manual fault-injection form, with the Live System Graph reacting in real time underneath |
| `/learning` | "What Reflex has learned" | `action_effectiveness` leaderboard per root-cause signature, autonomous-resolution-rate trend over time — this page is what proves the learning loop is real, not asserted |

### Design system (derive every visual choice from this — don't default to a generic dark dashboard)

Grounded in a "vitals" metaphor, not a generic hacker-terminal look:

- **Color:** background `#0B1220` (deep slate-ink, not pure black), surface/panel `#131B2E`, healthy/live pulse `#4FD1C5` (teal), anomaly `#F5A362` (amber), critical `#E4574C` (coral, reserved — don't overuse or it stops reading as urgent), text primary `#E8EDF6`, text muted `#7C8AA5`.
- **Type:** display face **Space Grotesk** (used with restraint — headers, key numbers), body face **Inter**, monospace face **IBM Plex Mono** for the Reasoning Viewer, logs, and any raw JSON/evidence — this is a tool that shows a lot of structured evidence, and a real monospace choice for that content is a small, deliberate signal, not a default.
- **Signature element:** a live "vitals line" — an EKG-style waveform built from actual aggregate health-signal data, running as a persistent strip (e.g. above the Live System Graph). Calm and steady when healthy, spikes the instant Sentinel detects an anomaly, visibly settles back to baseline the moment Auditor verifies recovery, with a small marker annotating exactly when Medic acted. This must be driven by real data, not a decorative sine wave.
- **Motion (Framer Motion), spent deliberately in exactly three places, not scattered:** (1) a ripple/pulse on the affected node in the Live System Graph the instant an anomaly is detected, (2) the vitals-line spike-and-settle described above, (3) a morph animation in the Decision Graph when Strategist's candidate actions collapse down to the chosen plan. Skip decorative hover animations everywhere else — restraint here is a design choice, not a shortcut.
- **Copy voice:** name buttons by what they do — "Approve," "Reject," "Inject Failure" — not "Submit." Empty states invite action: e.g. the incidents list, when empty, should read something like "No open incidents — try the Chaos Console" with a direct link, not a bare "No data."

---

## 8. Docker Compose (skeleton — fill in build contexts/env)

```yaml
services:
  # --- the body ---
  gateway: { build: ./target-system/gateway, ports: ["8000:8000"] }
  auth-svc: { build: ./target-system/auth-svc }
  catalog-svc: { build: ./target-system/catalog-svc }
  orders-svc: { build: ./target-system/orders-svc }
  payments-svc: { build: ./target-system/payments-svc }
  inventory-svc: { build: ./target-system/inventory-svc }
  chaos-engine: { build: ./target-system/chaos-engine, ports: ["8100:8100"] }

  # --- data ---
  postgres:
    image: postgres:16
    environment: { POSTGRES_DB: reflex, POSTGRES_PASSWORD: reflex }
    volumes: ["pgdata:/var/lib/postgresql/data"]
    ports: ["5432:5432"]
  qdrant:
    image: qdrant/qdrant
    ports: ["6333:6333"]
  redis:
    image: redis:7
    ports: ["6379:6379"]

  # --- observability ---
  otel-collector:
    image: otel/opentelemetry-collector:latest
    volumes: ["./otel-collector/otel-collector-config.yaml:/etc/otelcol/config.yaml"]
  prometheus:
    image: prom/prometheus
    ports: ["9090:9090"]

  # --- app ---
  reflex-api:
    build: ./reflex-api
    ports: ["8080:8080"]
    depends_on: [postgres, qdrant, redis]
    env_file: .env
  reflex-web:
    build: ./reflex-web
    ports: ["3000:3000"]
    depends_on: [reflex-api]

volumes:
  pgdata:
```

`.env.example` should list: `OPENAI_API_KEY`, `LLM_PROVIDER` (openai|local), `EMBEDDING_PROVIDER` (openai|local), `DATABASE_URL`, `QDRANT_URL`, `REDIS_URL`.

---

## 9. Seed / demo data — the five Game Day scenarios

Implement each as a JSON scenario definition the `chaos-engine` and frontend both read from (`target-system/chaos-engine/scenarios.json`), not hardcoded per-button logic:

1. **`payments_latency_spike`** — inject `latency` (+3000ms) into `payments-svc` for 60s. Expected: orders-svc timeouts cascade; Pathologist must name `payments-svc` as root cause, not `orders-svc`.
2. **`silent_leak`** — inject `memory_leak` into `inventory-svc`, ramping over 90s. Expected: Sentinel catches the slope, not a static threshold.
3. **`connection_pool_exhaustion`** — inject `db_pool_exhaustion` affecting `orders-svc`'s pool. Expected: Tier-1 autonomous resolution (kill query + bump pool within pre-approved bounds), no human needed.
4. **`bad_deploy`** — inject `malformed_response` (20% rate) into `catalog-svc`, tagged with a fake `deploy_id`. Expected: Correlator ties the error spike to the deploy timestamp; plan includes a rollback, which is Tier 2 and must hit the Approval Inbox live.
5. **`cascading_failure`** — inject `crash` on `redis`. Expected: multiple dependent services degrade simultaneously; Correlator must collapse this into one incident, not five.

Each scenario is both your demo script and, wired into a test harness (`pytest` hitting `/api/chaos/inject` then polling `/api/incidents` until `resolved`/`escalated`), your integration test suite. Reuse it for both — that's a real engineering decision worth calling out in the README, not just a time-saver.

---

## 10. Build phases — do these in order, verify each before moving on

**Phase 0 — Scaffolding.** Monorepo structure, Docker Compose with empty/hello-world services, confirm `docker compose up` brings up all containers and they can reach each other.

**Phase 1 — The body.** Implement all 6 target services with real (if simple) business logic and inter-service calls, OTel instrumentation exporting to the collector, and the `/__chaos__` hook on each. Confirm you can see traces flowing before touching any agent code.

**Phase 2 — Chaos engine.** Implement all 5 scenarios, confirm each one visibly breaks the mesh (check via logs/Prometheus) with no agents running yet.

**Phase 3 — Data layer.** Postgres schema (Section 4.1), Qdrant collection (Section 4.2), SQLAlchemy models, a seed script.

**Phase 4 — Agent graph.** Build `state.py`, each agent in `agents/`, assemble `graph.py` per Section 5.2. Get the full loop working end-to-end against one scenario (`connection_pool_exhaustion` is the simplest — start there) with print statements before wiring the API.

**Phase 5 — API + WebSocket.** All endpoints in Section 6, the interrupt/resume approval flow working via `curl` before touching the frontend.

**Phase 6 — Frontend.** Pages in Section 7, wired to the real API and WebSocket — build the Live System Graph and Event Timeline first (they're the emotional core of the demo), Reasoning Viewer and Decision Graph second, Memory Map and Learning Dashboard last.

**Phase 7 — Polish for the demo.** Run all 5 scenarios end to end, fix anything that doesn't visibly work live, write the README (Section 11).

---

## 11. README requirements

The README is doing recruiting work — treat it that way:
- 15-second gif at the top: clicking "Inject: Cascading Failure" on `/chaos` and watching the Live System Graph, Event Timeline, and an auto-resolution happen.
- One architecture diagram (the agent graph from Section 5.2, and the service topology from Section 3).
- A one-paragraph explanation of the risk-tier governance model — this is the detail that makes reviewers trust the project is thought through, not just AI-flavored.
- Quickstart: literally `git clone`, `cp .env.example .env`, `docker compose up`, open `localhost:3000`.
- A short "what I'd build next" section (point at the Aegis/real-infrastructure roadmap) — shows product thinking, not just code.

---

## 12. Definition of done

Every one of these must be true and demonstrable, not just present in code:

- [ ] Modern UI — Next.js + Tailwind + Framer Motion, real design tokens from Section 7, not default component-library styling.
- [ ] Live System Graph — reacts in real time to chaos injection via the WebSocket, not on a polling timer.
- [ ] Event Timeline — every agent action across the system, live.
- [ ] Decision Graph — Strategist's candidate actions visualized with the chosen path highlighted.
- [ ] Memory visualization — the Memory Map renders real vectors from Qdrant, not mock points.
- [ ] Recovery history — filterable, real data from the `incidents`/`actions` tables.
- [ ] Agent reasoning viewer — every `agent_events.reasoning` value is human-readable, not a JSON dump.
- [ ] Explainable AI decisions — Pathologist and Strategist outputs always include cited evidence.
- [ ] Human approval mode — a real LangGraph `interrupt()`/`Command(resume=...)` round trip, provably pausing execution.
- [ ] Fully deployable / Dockerized — `docker compose up` and nothing else, from a clean clone.
- [ ] Production-minded — risk tiers enforced in code (not just documented), OTel instrumentation real, audit trail on every approval.
- [ ] All 5 Game Day scenarios run end-to-end and resolve (or correctly escalate) within a demo-reasonable time window.

Build in this order, verify each phase, and don't let Cursor skip ahead — the whole value of this spec is that every requirement traces back to a mechanism, not a UI decoration.
