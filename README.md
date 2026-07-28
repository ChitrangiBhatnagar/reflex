# Reflex

Autonomous SRE platform: nine specialized agents observe a sandboxed microservice mesh, diagnose root cause with cited evidence, remediate within a risk-tier governance model, and learn from every incident.

> **Build status:** Phase 0 scaffolding complete. See [PLANNING.md](./PLANNING.md) for the full spec and build order.

## Quickstart (Phase 0)

```bash
cp .env.example .env
docker compose up --build
```

Then:

| Service        | URL                    |
|----------------|------------------------|
| Ops Console    | http://localhost:3000  |
| Reflex API     | http://localhost:8080/health |
| Gateway        | http://localhost:8000/health |
| Chaos Engine   | http://localhost:8100/health |
| Prometheus     | http://localhost:9090  |
| Qdrant         | http://localhost:6333  |

Reachability check (from host, after compose is up):

```bash
curl http://localhost:8080/health
curl http://localhost:8080/reachability
```

## Architecture (preview)

See `PLANNING.md` §5.2 (agent graph) and §3 (service topology). Full diagrams land in Phase 7.

## Risk-tier governance (preview)

Actions are gated by risk tier: Tier 1 runs autonomously; Tier 2/3 pause via LangGraph `interrupt()` until a human approves. Details in Phase 4+.
