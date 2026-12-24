# Reflex

Reflex is an autonomous SRE platform you can run on your laptop. It does not manage your real production cloud. It runs a small fake e-commerce microservice mesh in Docker, breaks that mesh on purpose (chaos), then uses nine specialized agents to detect, diagnose, remediate, verify, and remember what happened — with a human in the loop when risk is high.

Think of it as a **live ops sandbox with an explainable AI on-call team**, not as a ChatGPT wrapper and not as a finished commercial product yet.

**Current status:** Phases 0–7 complete for the sandbox demo: mesh, chaos, data layer, LangGraph agents, REST/WebSocket API, and Ops Console UI. See [PLANNING.md](./PLANNING.md) for the original build order.

---

## How to look at this project

Pick the lens that matches why you opened the repo.

### If you are using the demo (visitor, reviewer, recruiter)

Treat Reflex as a **live Game Day you can run on a laptop**, not as a chatbot and not as a product you point at AWS.

1. `docker compose up --build`, then open http://localhost:3000
2. Confirm the Live System Graph is green and the header says **live**
3. Go to **Chaos** → Inject Failure on `connection_pool_exhaustion` (autonomous Tier-1 path)
4. Return to **Console** — watch vitals spike, the graph pulse, and an incident appear
5. Open the incident — read the **Reasoning Viewer** (why each agent acted) and the **Decision Graph**
6. Inject `bad_deploy` — open **Approvals**, click **Approve** or **Reject** (this is a real LangGraph pause)
7. Check **Memory** (similar past incidents) and **Learning** (which actions worked)

You should leave with: *it observed a broken mesh, explained itself, gated risky actions, verified the fix, and remembered the lesson.*

### If you are a developer reading the code

Do not start in the UI. The UI is a window onto a real control loop.

| Look here first | Why it matters |
|-----------------|----------------|
| `reflex-api/app/graph.py` | Cyclical LangGraph `StateGraph` — not a linear prompt chain |
| `reflex-api/app/agents/warden.py` | Risk tiers; Tier 2/3 call `interrupt()` |
| `target-system/` | The sandboxed “body” Reflex heals (chaos lives here, not in the LLM) |
| `reflex-web/` | Ops Console — Next.js + shadcn/ui (preset `b3HZjKMc76`); WebSocket-driven, not decorative charts |
| `PLANNING.md` | Contracts, schemas, Game Day scenarios, definition of done |

Judge the work by: topology-aware correlation, cited evidence on every agent step, a real interrupt for human approval, and a write-back to Postgres + Qdrant after resolution. A pretty dashboard without those pieces is not this project.

---

## How to perceive this project

| Perception | Reality |
|------------|---------|
| "Another AI chatbot for ops" | No. Agents run as a real LangGraph state machine with cycles, evidence writes, and hard risk gates. |
| "It will fix my AWS / K8s cluster" | No (not yet). It heals a **sandboxed** mesh inside Docker so demos and learning are safe and repeatable. |
| "Magic auto-remediation with no oversight" | No. Tier 1 actions can auto-run; Tier 2/3 **pause** until a human approves. |
| "Dashboard with fake animations" | Target design: Live System Graph, timeline, and reasoning viewer are driven by real `agent_events`, WebSocket fan-out, and metrics — not decorative sine waves. |
| "Portfolio / recruiting demo" | Yes. The README and demo flow are meant to show systems thinking: topology, governance, explainability, and a learning loop. |

**What a visitor should feel after a full demo:** inject a failure, watch the mesh degrade on the live graph, read why each agent decided what it decided, approve or let a safe fix run, see recovery verify, then see that incident land in memory so the next similar case is smarter.

---

## What a user should expect

### Today (Phases 0–7)

- Full Docker Compose sandbox (mesh + chaos + data + API + Ops Console)
- Nine-agent LangGraph loop with Tier 2/3 `interrupt()` approvals
- Ops Console at http://localhost:3000 — Live System Graph, vitals, incidents, approvals, chaos, memory, learning
- WebSocket `/ws/events` drives live updates

### When the project is "done" (definition in PLANNING.md)

From the Ops Console a person can:

1. Open a **Live System Graph** of the mesh (healthy / degraded / critical)
2. Go to **Chaos** and inject a Game Day scenario (or a manual fault)
3. Watch an **incident** open and an **Event Timeline** fill as agents work
4. Open an incident and read the **Reasoning Viewer** (why + evidence for each step)
5. If the plan is risky, get an item in **Approvals**; Approve or Reject
6. See Medic act, Auditor verify, and the graph return to healthy
7. Browse **Memory** (similar past incidents) and **Learning** (which actions worked for which root causes)

Five canned Game Day scenarios are the demo script and the integration test harness: payments latency, memory leak, connection pool exhaustion, bad deploy, cascading failure.

---

## What this project should do

In one sentence: **observe a broken system, form an incident, prove a root cause, choose a plan, act only within policy, prove the fix, and store the lesson.**

Capabilities when complete:

- Detect metric deviations (statistical baselines, not hard-coded magic thresholds)
- Correlate related symptoms into one incident using service topology
- Diagnose with cited evidence (traces, logs, similar past incidents)
- Score remediation options using historical effectiveness
- Auto-execute Tier 1; interrupt for Tier 2/3 human approval
- Re-check health after remediation (same rigor as detection)
- Persist structured history (Postgres) and semantic memory (Qdrant)
- Stream live updates to the UI over WebSockets

---

## Start-to-end flow (how a demo / incident runs)

This is the intended journey from a quiet system to a closed loop.

```text
[You] open Ops Console (localhost:3000)
        |
        v
[Quiet mesh] gateway, auth, catalog, orders, payments, inventory
        |  metrics/traces -> OTel Collector -> Prometheus
        v
[You] Chaos Console -> Inject scenario (e.g. payments latency)
        |
        v
[Chaos Engine] POST /__chaos__ to the target service(s)
        |
        v
[Mesh degrades] latency / errors / crash / pool exhaustion / etc.
        |  Live System Graph pulses; vitals line spikes
        v
[Sentinel] statistical anomaly -> raw_signals
        |
        v
[Correlator] topology + concurrent signals -> one incident (or noise discard)
        |
        v
[Pathologist] traces/logs + Qdrant similar cases -> diagnosis + evidence
        |
        v
[Strategist] action library + action_effectiveness -> scored plan
        |
        v
[Warden] risk-tier policy
        |-- Tier 1 only ----------> [Medic] execute
        |-- any Tier 2/3 ---------> interrupt() -> [Approvals UI]
        |                                Approve/Reject
        |                                   |
        +-----------------------------------+
        v
[Medic] restart / kill query / scale / rollback / flush / etc. on the mesh
        |
        v
[Auditor] re-sample metrics -> resolved? 
        |-- no, retries left --> back to Strategist (exclude failed action)
        |-- no, retries exhausted --> escalate + archive
        |-- yes -----------------+
                                 v
[Archivist] write Postgres + embed into Qdrant incident_memory
        |
        v
[Tutor] update action_effectiveness for this root_cause_signature
        |
        v
[You] see Memory Map + Learning dashboard reflect the new lesson
```

### Risk-tier governance (how to trust the "auto" part)

- **Tier 1** — low blast radius (e.g. kill a stuck query within bounds). Runs without waiting.
- **Tier 2** — reversible but consequential (e.g. rollback a deploy). Needs explicit Approve/Reject; if no decision before the timeout, the plan is **rejected** (never auto-approved).
- **Tier 3** — high impact. Must wait for an explicit human decision.

Warden is policy code, not an LLM. Approval uses LangGraph `interrupt()` plus a checkpointer so the graph actually pauses and resumes; it is not a fake modal over a still-running script.

---

## How data flows

```text
Target services
    |  OTel traces + metrics
    v
OTel Collector -----> Prometheus (time series for graphs / Sentinel inputs)
    |
    +---- (signals / health) ----> Reflex API / agents

Chaos Console / API
    |  inject request
    v
Chaos Engine -----> target service /__chaos__

Agent graph (LangGraph)
    |  every step writes reasoning + evidence
    v
PostgreSQL
    - incidents, signals, agent_events, actions, approvals
    - action_effectiveness (learning scores)
    - LangGraph checkpointer (paused graphs survive restarts)

Archivist
    |  embed symptom + root cause summary
    v
Qdrant (incident_memory)  <--- Pathologist queries "have we seen this?"

Redis
    - event bus / pub-sub
    |
    v
WebSocket /ws/events -----> Ops Console (timeline, graph, status live)

Ops Console (Next.js)
    |  REST for lists, detail, approve, chaos, memory, learning
    v
Reflex API (FastAPI)
```

**Mental model of the stores:**

| Store | Holds | Used for |
|-------|--------|----------|
| PostgreSQL | Incidents, agent steps, actions, approvals, effectiveness | Source of truth, audit trail, Reasoning Viewer |
| Redis | Live event fan-out | WebSocket push to the UI |
| Qdrant | Vector memory of past incidents | Similarity search for Pathologist + Memory Map |
| Prometheus | Metrics from the mesh | Detection, sparklines, verification |

Every agent step should leave a row in `agent_events` with human-readable `reasoning` and an `evidence` payload. If you cannot answer "why did it do that?", the requirement is not met.

---

## Main components

| Component | Path | Role |
|-----------|------|------|
| Ops Console | `reflex-web/` | Next.js UI: graph, incidents, approvals, chaos, memory, learning |
| Reflex API | `reflex-api/` | FastAPI + LangGraph agents, REST, WebSockets |
| Reflex MCP | `reflex-mcp/` | MCP server exposing incidents, approvals, chaos, memory to AI clients |
| Target system | `target-system/` | Sandboxed mesh + chaos-engine ("the body" Reflex heals) |
| Data | Compose | PostgreSQL, Redis, Qdrant |
| Observability | `otel-collector/`, `prometheus/` | Traces and metrics from the mesh |

### Agents (LangGraph nodes)

1. **Sentinel** — anomaly detection (statistics, no LLM)
2. **Correlator** — signal grouping into incidents
3. **Pathologist** — root cause with cited evidence
4. **Strategist** — remediation plan using history
5. **Warden** — risk policy; may interrupt for humans
6. **Medic** — execute approved actions
7. **Auditor** — verify recovery
8. **Archivist** — persist structured + vector memory
9. **Tutor** — update what worked / failed for next time

---

## Repository layout

```
reflex/
├── docker-compose.yml
├── .env.example
├── .cursor/mcp.json            # Example Cursor MCP config
├── PLANNING.md                 # Full spec and build phases
├── reflex-web/                 # Ops Console (Next.js + shadcn/ui)
├── reflex-api/                 # API + agents (FastAPI / LangGraph)
├── reflex-mcp/                 # MCP server for Cursor / Claude Desktop
├── target-system/              # Sandboxed microservices + chaos-engine
├── otel-collector/
└── prometheus/
```

---

## Local quickstart

Requires Docker Desktop (or equivalent) with Compose.

```bash
git clone https://github.com/ChitrangiBhatnagar/reflex.git
cd reflex
# Optional: copy defaults and add NVIDIA_API_KEY for Nemotron-backed reasoning
# cp .env.example .env
docker compose up --build
```

Compose starts without a copied `.env`. Local defaults include a sandbox API key (`reflex-local-sandbox`) so the console proxy can talk to the API. Copy `.env.example` when you want to override secrets, CORS, or the public WebSocket URL.

| Service | URL |
|---------|-----|
| Ops Console | http://localhost:3000 |
| Reflex API | http://localhost:8080/health |
| Gateway | http://localhost:8000/health |
| Chaos Engine | http://localhost:8100/health |
| Prometheus | http://localhost:9090 |
| Qdrant | http://localhost:6333 |

```bash
curl http://localhost:8080/health
curl -H 'X-Reflex-Api-Key: reflex-local-sandbox' http://localhost:8080/reachability
```

### Configure API keys (fresh clone)

Reflex API auth is **enabled by default**. After `cp .env.example .env`, set secrets before mutating endpoints, chaos inject, or MCP will work.

**Multi-key registry (recommended)** — in `.env` on the API service:

```bash
REFLEX_API_KEYS=console:replace-me-console-secret:read,approve,chaos,write;mcp:replace-me-mcp-secret:read,approve,chaos
REFLEX_AUTH_DISABLED=false
```

Format: `key_id:secret:scope1,scope2` (semicolon-separated entries). Scopes: `read`, `approve`, `chaos`, `write`, `admin`.

**Wire the Ops Console proxy** — same `.env` / Compose file for `reflex-web` (server-side only, never `NEXT_PUBLIC_*`):

```bash
REFLEX_API_KEY=replace-me-console-secret
```

Use the **secret** from the `console:` entry (not the `key_id`). The browser talks to `/api/reflex/*`; Next.js adds `X-Reflex-Api-Key` upstream.

**Legacy single key** (tests or quick local setup):

```bash
REFLEX_API_KEY=replace-me-dev-secret
REFLEX_API_KEY_SCOPES=read,approve,chaos,write,admin
```

**MCP (Cursor / Claude Desktop)** — set `REFLEX_API_KEY` in MCP env to a secret that includes the scopes you need (often `read,approve,chaos`).

Optional: `REFLEX_WS_TOKEN_SECRET` signs short-lived WebSocket tokens (`/api/events/ws-token` → `/ws/events?token=…`). If unset, a derived secret from `REFLEX_API_KEYS` is used.

Local-only bypass (not for shared hosts): `REFLEX_AUTH_DISABLED=true` on `reflex-api`.

### Ops Console API proxy (local development)

With `NEXT_PUBLIC_REFLEX_API_PROXY=true` (default in `.env.example`), the console does **not** embed an API key. Next.js forwards only the REST paths the UI uses and mints **short-lived WebSocket tokens** for the live feed (`/ws/events`).

- Intended for **local Compose** (`localhost:3000` → `reflex-api` on the Docker network).
- Before hosting the proxy on the public internet, add a **real login** (or another edge auth layer) in front of the console — the proxy is not a substitute for tenant authentication.
- Hosted Vercel demo without a backend still runs in **browser demo mode**; do not point a public proxy at a production API without locking down origins and credentials.

---

## MCP (Cursor / Claude Desktop)

Reflex exposes a [Model Context Protocol](https://modelcontextprotocol.io) server so agents in Cursor or Claude Desktop can read incidents, approve remediations, and (in sandbox) inject chaos.

1. Start the stack: `docker compose up --build`
2. Install the MCP package: `cd reflex-mcp && pip install -e .`
3. Copy or merge [`.cursor/mcp.json`](./.cursor/mcp.json) into your project or user MCP settings
4. Set `REFLEX_API_KEY` in MCP env to a secret from `REFLEX_API_KEYS` in `.env` (auth is **on** by default).

The Ops Console uses the Next.js server proxy (`REFLEX_API_KEY` on `reflex-web`, not in the browser) and authenticated WebSockets via short-lived tokens. MCP sends the API key header directly to `reflex-api`. See **Configure API keys** above.

| MCP tool | API scope | Notes |
|----------|-----------|-------|
| `reflex_list_incidents`, `reflex_system_graph`, … | `read` | Topology, incidents, memory, learning |
| `reflex_decide_approval` | `approve` | Resume paused LangGraph runs |
| `reflex_chaos_inject` | `chaos` | Blocked when `REFLEX_ENV=production` |
| `reflex_start_incident_run` | `write` | Manual agent run without chaos |

See [reflex-mcp/README.md](./reflex-mcp/README.md) for the full tool list and configuration.

---

## Hosting on Vercel

Vercel fits the **Ops Console only** (`reflex-web`). The API, mesh, databases, and agents need Docker Compose locally or another backend host (Railway, Fly.io, Render, a VM, etc.).

Live demo: https://reflex-web-sand.vercel.app

1. Import https://github.com/ChitrangiBhatnagar/reflex into [Vercel](https://vercel.com/new)
2. Set **Root Directory** to `reflex-web`
3. For a browser-only walkthrough, set `NEXT_PUBLIC_DEMO_MODE=true`
4. For a live backend, leave demo mode off, set `REFLEX_API_URL` to the public API origin, set `REFLEX_API_KEY` to a key from `REFLEX_API_KEYS`, and set `REFLEX_PUBLIC_WS_URL` to the matching `wss://` URL

Demo mode is opt-in. With `NEXT_PUBLIC_DEMO_MODE=true`, the mesh, chaos scenarios, the nine agents and the approval flow are simulated in the browser (`reflex-web/lib/demo.ts`). The header shows a `demo` badge and a banner saying so.

The default hosted console uses the Next.js `/api/reflex` proxy, so the API key stays on the server. Direct browser calls can still use `NEXT_PUBLIC_API_URL` if you disable the proxy.

```bash
cd reflex-web
npx vercel
```

---

## Tech stack

- Frontend: Next.js 15, React 19, TypeScript, Tailwind CSS v4, [shadcn/ui](https://ui.shadcn.com) (Maia / olive / amber, preset `b3HZjKMc76`)
- Backend: Python 3.12, FastAPI, LangGraph
- Data: PostgreSQL 16, Redis 7, Qdrant
- Observability: OpenTelemetry, Prometheus
- Runtime: Docker Compose for the full system

The Ops Console lives in `reflex-web/`. To re-apply the UI preset after cloning or when adding components:

```bash
cd reflex-web
npx shadcn@latest apply --preset b3HZjKMc76
```

---

## What I'd build next (product direction)

- Point agents at a real cluster or staging environment behind the same risk tiers (Aegis / real-infra roadmap)
- Stronger contextual bandits for Tutor instead of simple frequency scores
- Grafana alongside Prometheus; richer trace drill-down in the Reasoning Viewer
- Multi-tenant auth and audit export for demoing to security-minded reviewers

---

## Documentation

- [PLANNING.md](./PLANNING.md) — schemas, agent contracts, API, UI routes, Game Day scenarios, phase order, definition of done
- This README — how to perceive the product, expect the demo, and follow data from chaos to memory

## How to exercise the mesh (Phases 1–2)

```bash
# Login
curl -s -X POST http://localhost:8000/api/login \
  -H 'content-type: application/json' \
  -d '{"username":"demo","password":"demo"}'

# List products
curl -s http://localhost:8000/api/products

# Place an order (paste token from login)
curl -s -X POST http://localhost:8000/api/orders \
  -H 'content-type: application/json' \
  -H "authorization: Bearer <token>" \
  -d '{"product_id":"sku-100","qty":1}'

# List / run chaos scenarios
curl -s http://localhost:8100/scenarios
curl -s -X POST http://localhost:8100/inject \
  -H 'content-type: application/json' \
  -d '{"scenario_id":"payments_latency_spike"}'
```

Demo users: `demo` / `demo`, `alice` / `wonderland`.

## Data layer checks (Phase 3)

On API startup, tables are created, the Qdrant `incident_memory` collection is ensured, and a demo incident is seeded (set `SEED_ON_STARTUP=false` to skip).

```bash
AUTH='X-Reflex-Api-Key: reflex-local-sandbox'
curl -s http://localhost:8080/health
curl -s -H "$AUTH" http://localhost:8080/api/incidents
curl -s -H "$AUTH" http://localhost:8080/api/incidents/11111111-1111-1111-1111-111111111111
curl -s -H "$AUTH" http://localhost:8080/api/incidents/11111111-1111-1111-1111-111111111111/events
curl -s -H "$AUTH" http://localhost:8080/api/learning/effectiveness
curl -s -H "$AUTH" http://localhost:8080/api/memory/stats
curl -s -H "$AUTH" "http://localhost:8080/api/memory/similar?q=payments%20latency"
```

Re-seed manually inside the API container:

```bash
docker compose exec reflex-api python -m scripts.seed
```

## Agent loop + approvals (Phases 4–5)

```bash
AUTH='X-Reflex-Api-Key: reflex-local-sandbox'
# Inject chaos and schedule an agent run
curl -s -X POST http://localhost:8080/api/chaos/inject \
  -H 'content-type: application/json' \
  -H "$AUTH" \
  -d '{"scenario_id":"connection_pool_exhaustion"}'

# Or start a run without chaos
curl -s -X POST http://localhost:8080/api/incidents/run \
  -H 'content-type: application/json' \
  -H "$AUTH" \
  -d '{"affected_services":["orders-svc"],"severity":"high"}'

# Watch incidents / reasoning
curl -s -H "$AUTH" http://localhost:8080/api/incidents
curl -s -H "$AUTH" http://localhost:8080/api/approvals/pending

# Approve a Tier-2/3 action (use action id from pending)
curl -s -X POST http://localhost:8080/api/approvals/<action_id>/decide \
  -H 'content-type: application/json' \
  -H "$AUTH" \
  -d '{"decision":"approved"}'

# Live events (websocat / browser)
# ws://localhost:8080/ws/events
```

`bad_deploy` is the scenario that typically pauses for human approval (rollback is Tier 2).

## Ops Console demo walkthrough (Phases 6–7)

1. Open http://localhost:3000 — confirm vitals + Live System Graph render.
2. Go to **Chaos** → Inject Failure on `connection_pool_exhaustion` (Tier-1 autonomous path).
3. Return to **Console** — watch graph pulse, vitals spike, incident appear in the feed.
4. Open the incident — Reasoning Viewer + Decision Graph should fill via WebSocket refreshes.
5. Inject `bad_deploy` — open **Approvals**, click Approve or Reject.
6. Check **Memory** map + history, then **Learning** effectiveness table.

```bash
# Optional API-only smoke (auth is on by default)
curl -s -H 'X-Reflex-Api-Key: reflex-local-sandbox' http://localhost:8080/api/system/graph | head
curl -s -X POST http://localhost:8080/api/chaos/inject \
  -H 'content-type: application/json' \
  -H 'X-Reflex-Api-Key: reflex-local-sandbox' \
  -d '{"scenario_id":"bad_deploy"}'
```

Frontend env: Compose builds the console with the `/api/reflex` proxy enabled, so the browser does not need a baked-in `http://localhost:8080` API URL. Set `REFLEX_PUBLIC_WS_URL` (and `REFLEX_CORS_ORIGINS`) when the console is served from a public host.

## Status

Phases 0–7 complete for the sandbox demo loop (mesh → chaos → agents → API → Ops Console). Stretch goals remain: real-infra adapters, richer bandits for Tutor, Grafana.
