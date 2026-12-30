# 07 — Production readiness, performance, security

**No offensive testing was performed.** Secret values were not printed.

## Verdict

Production readiness: **2 / 10**. Suitable as a localhost demo. Unsuitable for shared hosts, customer code, or internet exposure without a redesign of auth, isolation, and detection.

## Runtime observations (this audit)

- Compose stack healthy.
- API `/health` public and OK.
- Authenticated `/api/incidents` returned 41 incidents.
- Console proxy minted WS tokens.
- Browser Demo eventually showed **Live**.
- Catalog products 200 via gateway and `/shop-api/products`.
- Seven incidents stuck `awaiting_approval`, including failed code-fix patches.

Performance, CPU, memory, token usage, and p95 latency were **not measured**. Marked unverified.

## Performance and reliability

| Topic | Finding |
|-------|---------|
| Startup | Compose healthchecks; API `start_period` 20s |
| Agent latency | Sequential probes + optional LLM; auditor sleeps 3s; unverified timings |
| Parallelism | Mesh probes are sequential per service |
| Blocking | LLM, Qdrant, git, pytest, docker SDK |
| DB | `pool_pre_ping`; no query metrics |
| LLM cost | No token counters |
| Rate limits | None beyond provider errors → fallback |
| Caching | None |
| Connections | New Redis client per publish; closed in `finally` |
| Degradation | LLM fallback to heuristics; Qdrant failure recorded |
| Recovery | Approval timeout recovery on startup |
| Portability | Compose-centric; Windows override for port 8000 |
| Monitoring | No Reflex self-metrics or alerts |

## Security and defensive engineering

| Control | Status | Evidence |
|---------|--------|----------|
| Secret management | Local `.env`; Compose default sandbox key `reflex-local-sandbox` | `docker-compose.yml` 271–272; `.env.example` |
| Authn | API keys, on by default | `auth.py` |
| Authz | Scopes read/approve/chaos/write/admin | routers |
| Least privilege | Console key in Compose has **admin** | compose `REFLEX_API_KEYS` default |
| Repo boundary | Patches limited to `target-system/` | `code_patch.py` |
| Tool permissions | docker.sock on chaos-engine **and** reflex-api | compose 154, 282 |
| Input validation | Plan allow-list; chaos body loosely typed dict | `plan_validation.py`, `chaos.py` |
| Sensitive data | Audit logger writes action detail JSON | `audit.py` |
| Isolation | Patch tests in temp dir | `evaluate_patch` |
| Human approval | Enforced for tier ≥ 2 | Warden |
| Audit logging | Structured log line, not durable store | `audit.py` |

Additional issues:

- Default credentials `reflex/reflex` for Postgres.
- Host ports bound to `127.0.0.1` (improvement vs 2026-12-17 audit).
- CORS limited to localhost defaults.
- `REFLEX_AUTH_DISABLED` bypass exists.
- GitHub token file mounted read-only into API.
- API image runs as whatever the base image user is; workspace is writable.
- `open_fix_pr` can push branches if token/`gh` exists.
- MCP README still says “no shipped default secret,” but Compose ships `reflex-local-sandbox`.

## Safeguards required before processing private application code

1. No docker.sock in the API process.  
2. Worktree isolation; never checkout the user’s branch.  
3. Read-only clone by default; write only on a Reflex bot branch.  
4. Secret scanning / redaction before logs and prompts.  
5. Per-user auth, not a shared sandbox key.  
6. Network policy: tools cannot call arbitrary URLs.  
7. Human approval for any git push.  
8. Durable audit log.  
9. Prompt injection defenses: treat repo files and logs as untrusted.  
10. Timeouts and cancellation.

Until those exist, keep Reflex on the sample mesh only.
