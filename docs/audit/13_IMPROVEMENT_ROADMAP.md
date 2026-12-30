# 13 — Gap analysis and improvement roadmap

Assumes a **solo developer**.

## Four states

| State | Description |
|-------|-------------|
| Currently is | Local Game Day sandbox with LangGraph HITL, console, MCP, partial uncommitted code-fix |
| Claims to be | README: autonomous SRE sandbox, phases 0–7 complete. Brief: general AI SRE for any codebase |
| Intended to be | PLANNING: nine-agent cyclical graph on a mesh, honest evidence, compose demo |
| Should become | Honest sandbox investigator + one code-regression → tested PR loop, with published evals |

## Keep / remove / simplify / rebuild

**Keep:** Compose mesh, LangGraph interrupt, Warden policy, plan validation, eval fixtures, Ops Console demo, auth scopes, tests.

**Remove from the story (code can stay unused):** Memory Map as a headline, simulated failover, “nine agents” marketing, Prometheus-as-detection claim.

**Simplify:** Merge agent personas in docs; one demo path.

**Refactor:** Honest probes; Strategist split; PR worktree; proxy allow-list.

**Rebuild:** Detection start path (small rebuild, not whole app).

**Implement:** Live eval track; detect poller; catalog bug demo 3×.

**Postpone:** Real cluster adapters, contextual bandits, Grafana, multi-tenant SaaS.

**Stop:** Adding more agents, more dashboards, more chaos scenarios.

## Prioritized gaps

### P0
1. Chaos oracle in probes.  
2. Incident start bypasses detection.  
3. Proxy 403 on system detail + chaos clear.  
4. Code-fix empty diff / model unavailable on live demo.  
5. Auditor treats PR as recovery.  
6. Ruff failure on new test.

### P1
Honest Pathologist (no chaos evidence), detect UI, stale approval cleanup, worktree PRs, README/DEMO alignment, live smoke script in docs.

### P2
Prometheus queries or remove, real embeddings, durable audit log, pagination, Alembic.

### P3
Onboarding copy, screenshots, GitHub default branch, five-minute demo video.

### P4
MCP polish, bandits, multi-tenant, real infra.

## Timed plan

### First 24 hours
- Fix `proxyPolicy.ts` allow-list.  
- Fix ruff unused variable.  
- Stop Sentinel demo-continuity outliers.  
- Document that eval 100% is mocked.  
- Clear or reject stale pending approvals in the demo DB (operational, not a code change required for audit).

### Next 3 days
- Remove chaos status from Sentinel/Auditor probes.  
- Start incidents from traffic/health only.  
- Pathologist: never cite chaos faults.  
- Auditor: PR ≠ resolved.

### Next 7 days
- Wire `/demo` Break to catalog code bug + `/api/detect/scan`.  
- Make patch generation succeed on the known `price` bug **or** fail with a clear model error.  
- Worktree for `open_fix_pr`.  
- Incident-scoped timeline.

### Next 14 days
- Live eval: 5 chaos scenarios + 1 code bug + healthy window, chaos oracle off.  
- Record traces. Publish numbers even if poor.  
- Align README, DEMO.md, GitHub branch.

### Next 30 days
- Optional Prometheus for latency SLIs.  
- Token/cost logging.  
- Portfolio case study + 3-minute demo recording.  
- Only then consider a second sample service.

## Recommendation records (abbreviated)

Each P0 item’s acceptance: a test or live check that fails today and passes after the change. Verification methods are listed in [16_IMPLEMENTATION_BACKLOG.md](./16_IMPLEMENTATION_BACKLOG.md).
