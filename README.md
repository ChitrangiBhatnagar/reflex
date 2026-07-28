# Reflex

Reflex is an autonomous SRE (Site Reliability Engineering) platform. It watches a live, sandboxed microservice mesh, detects anomalies, diagnoses root cause with cited evidence, proposes and executes remediations under a risk-tier governance model, and improves from every incident through persisted memory.

This repository is currently at **Phase 0 scaffolding**: Docker Compose wiring, health endpoints, and project structure. Agent logic, full Ops Console UI, and learning loops land in later phases. The full build order is in [PLANNING.md](./PLANNING.md).

## What this project achieves

When complete, Reflex can:

- Detect metric deviations on a sandboxed e-commerce-style service mesh
- Correlate related signals into incidents using service topology
- Diagnose root cause with evidence (traces, logs, similar past incidents)
- Plan remediations scored by historical effectiveness
- Auto-execute low-risk actions; pause for human approval on higher-risk ones
- Verify that a fix actually restored health
- Store incident memory in a vector database and update action effectiveness over time

The design target is a demo-ready, explainable multi-agent system: every agent step writes reasoning and evidence you can inspect in the Ops Console.

## Main components

| Component | Path | Role |
|-----------|------|------|
| Ops Console | `reflex-web/` | Next.js UI for incidents, approvals, chaos, memory, and learning |
| Reflex API | `reflex-api/` | FastAPI backend + LangGraph agent graph, WebSockets, REST |
| Target system | `target-system/` | Sandboxed mesh Reflex heals (gateway, auth, catalog, orders, payments, inventory, chaos-engine) |
| Data stores | Compose services | PostgreSQL (state), Redis (events), Qdrant (incident memory) |
| Observability | `otel-collector/`, `prometheus/` | OpenTelemetry collection and Prometheus metrics |

### Agent graph (planned)

Nine specialized agents form a cyclical LangGraph `StateGraph`:

1. **Sentinel** – statistical anomaly detection (no LLM)
2. **Correlator** – groups signals into incidents
3. **Pathologist** – root-cause diagnosis with cited evidence
4. **Strategist** – remediation plan using historical effectiveness
5. **Warden** – risk-tier policy; may `interrupt()` for human approval
6. **Medic** – executes approved actions against the target system
7. **Auditor** – verifies the fix worked
8. **Archivist** – persists incident memory (Postgres + Qdrant)
9. **Tutor** – updates action effectiveness for future plans

Risk tiers: Tier 1 runs autonomously; Tier 2/3 pause until a human approves.

## Repository layout

```
reflex/
├── docker-compose.yml          # Full local stack
├── .env.example
├── PLANNING.md                 # Spec and phase-by-phase build plan
├── reflex-web/                 # Next.js Ops Console
├── reflex-api/                 # FastAPI + agents
├── target-system/              # Sandboxed microservices + chaos-engine
├── otel-collector/
└── prometheus/
```

## Local quickstart (full stack)

Requires Docker Desktop (or equivalent) with Compose.

```bash
cp .env.example .env
# Optional: set OPENAI_API_KEY in .env when you reach LLM-backed phases
docker compose up --build
```

| Service | URL |
|---------|-----|
| Ops Console | http://localhost:3000 |
| Reflex API | http://localhost:8080/health |
| Gateway | http://localhost:8000/health |
| Chaos Engine | http://localhost:8100/health |
| Prometheus | http://localhost:9090 |
| Qdrant | http://localhost:6333 |

Reachability check after Compose is up:

```bash
curl http://localhost:8080/health
curl http://localhost:8080/reachability
```

## Hosting on Vercel

Vercel is a good fit for the **Ops Console only** (`reflex-web`, Next.js). It is **not** a host for the full Reflex stack. Postgres, Redis, Qdrant, Prometheus, the FastAPI agent API, and the target microservices need Docker Compose locally, or another backend host (Railway, Fly.io, Render, ECS, a VM, etc.).

### What Vercel gives you

- Public HTTPS URL for the Next.js Ops Console
- Automatic deploys from GitHub on push
- Preview deployments per pull request
- Edge/CDN delivery for the frontend

### What still must run elsewhere

- `reflex-api` (agents, approvals, WebSockets)
- `target-system/*` (the mesh and chaos engine)
- PostgreSQL, Redis, Qdrant, OTel Collector, Prometheus

Until the API is deployed somewhere reachable, a Vercel-hosted console can show static UI but cannot drive live incidents end-to-end.

### Deploy the Ops Console to Vercel

1. Push this repo to GitHub (already at https://github.com/ChitrangiBhatnagar/reflex).
2. Go to [vercel.com/new](https://vercel.com/new) and import the `reflex` repository.
3. Set **Root Directory** to `reflex-web` (important: monorepo root is not the Next.js app).
4. Framework Preset: Next.js. Build command `next build`, output as detected. Leave env vars empty for Phase 0.
5. Deploy. You get a URL like `https://reflex-xxxx.vercel.app`.

Later, when the API is hosted, add something like `NEXT_PUBLIC_API_URL=https://your-api.example.com` in the Vercel project settings and wire the console to that base URL.

### CLI alternative

```bash
cd reflex-web
npx vercel
```

Follow the prompts; link the project and deploy. Use `npx vercel --prod` for production.

## Tech stack

- Frontend: Next.js 15, React 19, TypeScript
- Backend: Python 3.12, FastAPI, LangGraph
- Data: PostgreSQL 16, Redis 7, Qdrant
- Observability: OpenTelemetry, Prometheus
- Runtime: Docker Compose for the full system

## Documentation

- [PLANNING.md](./PLANNING.md) – mission, schema, agent contracts, API surface, and phase order
- This README – product overview, local run, and hosting notes

## Status

Phase 0 complete: compose stack, health checks, and scaffolded packages. Next phases add real agents, persistence, Ops Console pages, chaos scenarios, and learning loops as defined in PLANNING.md.
