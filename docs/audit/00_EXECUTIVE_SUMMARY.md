# 00 — Executive summary

**Audit date:** 2026-12-30  
**Overall weighted score (current implementation):** **51 / 100**  
**Classification:** Portfolio / research sandbox with a working local demo loop. Not an MVP for other codebases. Not production-ready.

## What Reflex actually is

Reflex today is a **laptop Game Day sandbox**. Docker Compose starts a fake e-commerce mesh, a chaos engine, Postgres/Redis/Qdrant, a FastAPI + LangGraph control loop, a Next.js Ops Console, and an MCP wrapper. A human (or chaos inject) starts an incident. Nine named graph nodes detect, correlate, diagnose, plan, gate, execute, verify, remember, and score actions against that mesh.

It does **not** connect to an arbitrary developer codebase, ingest Prometheus/OTel as the detection source of truth, or operate as a general AI SRE platform.

The README is more honest than the original product vision in the audit brief. The brief’s “connect to an existing codebase” workflow is mostly unimplemented. A partial code-fix slice exists in the working tree (`detect`, `code_context`, `code_patch`, `github_pr`) and is not proven end-to-end.

## Scores at a glance

| Lens | Score | Notes |
|------|------:|-------|
| Overall weighted | 51 / 100 | See [12_SCORECARD.md](./12_SCORECARD.md) |
| Product | 5.0 / 10 | Clear sandbox story; weak as a developer tool |
| Engineering | 5.5 / 10 | Real graph, auth, tests; demo shortcuts remain |
| AI engineering | 4.8 / 10 | Sequential LLM-in-the-loop pipeline, not nine agents |
| Code quality | 5.7 / 10 | Readable modules; mixed async, leakage, uncommitted slice |
| Production readiness | 2 / 10 | Local sandbox only |
| Recruiter readiness | 6 / 10 | Memorable if claims stay honest |

Projected score after the recommended 30-day simplification and honesty work: **~72 / 100**. That projection is not a current score.

## What works end-to-end (verified)

- Compose stack was **up and healthy** during this audit (14 services).
- `GET /health`, authenticated incident list (41 incidents), Ops Console proxy for allow-listed paths.
- Chaos inject → hardcoded `affected_services` → LangGraph run (`reflex-api/app/routers/chaos.py` lines 58–83).
- Tier-1 auto-approve and Tier-2/3 `interrupt()` with reject-on-timeout (`warden.py`, `grace.py`).
- Unit/graph tests: **59 passed, 1 skipped**, 1 eval_suite deselected.
- Mocked eval suite: **1 passed**; report shows 10/10 stage completion on fixtures with **offline LLM**.
- Live Demo UI showed a real investigation timeline, LLM vs Rules labels, and a blocked empty patch.

## What is simulated, leaked, or missing

- Detection still reads `/__chaos__/status` and **boosts latency/errors from chaos metadata** (`helpers.py` lines 76–87).
- Pathologist heuristics still cite `chaos_fault` when HTTP errors are absent (`pathologist.py` lines 51–76).
- Prometheus and OTel run, but **no Python code queries Prometheus**.
- Medic `failover` returns `ok: True` with `mode: simulated` (`medic.py` lines 87–94).
- `rollback_deploy` clears chaos faults; it does not roll back a real deploy (`chaos-engine/main.py` lines 139–148).
- Default embeddings are hash vectors, not semantic (`embeddings.py`).
- Code-fix live path produced **empty diffs** and “model unavailable” in the Demo UI during this audit.
- Console proxy **403s** `/api/system/services/*` and `/api/chaos/clear` (`proxyPolicy.ts`).
- No adapters for a user’s repo, metrics backend, or cluster.

## Top 10 issues

1. Chaos-aware probes undermine “honest detection.”
2. Chaos inject bypasses detection and hard-maps scenario → services.
3. Nine “agents” are mostly a deterministic pipeline with optional JSON LLM calls.
4. Observability stack is decorative relative to the control loop.
5. Code-fix / PR path is incomplete and currently fails closed on empty diffs.
6. Console proxy allow-list is stale versus `/system` and Demo Reset.
7. Eval suite proves graph contracts against MockMesh, not live diagnosis quality.
8. Docker socket + host workspace mount give Medic/API broad local power.
9. README/DEMO_STATUS/working tree disagree; GitHub `main` is behind `demo-ready`.
10. Product tries to be chaos platform + AI SRE + code fixer + MCP + shop demo at once.

## Top 10 improvements

1. Stop reading chaos status in Sentinel/Auditor; probe only health, traffic, logs, metrics.
2. Make `/api/detect/scan` (or a poller) the incident start path; chaos only injects faults.
3. Collapse to 3–4 meaningful roles: detect/correlate (deterministic), diagnose (LLM), plan/act/verify (policy + tools).
4. Wire Prometheus or drop the unused collector story from claims.
5. Finish one code-bug demo: failing `/products` → cited logs → tested patch → approval → PR, three times.
6. Fix proxy allow-list and Demo Reset.
7. Add live-mesh evals separate from MockMesh.
8. Remove docker.sock from `reflex-api` unless a narrowly scoped remediator needs it.
9. Align README, DEMO.md, and GitHub default branch with the working demo.
10. Publish honest eval numbers; do not quote mocked 100% as live accuracy.

## Recommended product direction

**Hybrid: local sandbox SRE demo + GitHub-oriented code-fix slice**, presented as a developer tool that investigates a **known sample mesh**, not as a general MCP SRE platform.

Primary experience: break the shop, watch evidence-backed investigation, approve a tested patch or sandbox remediation, see recovery or an honest failure.

## Recommended next milestone

**Honest closed loop on one catalog bug:** detection without chaos spoilers, Pathologist cites logs/source, Strategist emits an applyable tested diff, Warden pauses, Medic opens a PR only after tests pass, Auditor does **not** mark the incident resolved merely because a PR URL exists.

## Hiring verdict

**Maybe, not a strong yes, based on this repository alone.** The project shows unusual ambition, a real LangGraph interrupt, safety fixes after an earlier audit, and a runnable sandbox. A senior interviewer will immediately challenge chaos leakage, unused Prometheus, simulated failover, and “nine agents.” Shortlist if the candidate can demo the live loop and explain those gaps without spin. Do not infer personal ownership from git history alone.
