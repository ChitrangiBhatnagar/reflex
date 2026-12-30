# 02 — Product audit

## Phase 1 — What Reflex actually is

### Direct answers

1. **What it does today:** Runs a local microservice sandbox, injects or observes failures, executes a LangGraph incident loop, shows the loop in an Ops Console, and can pause for human approval.
2. **Problem it solves:** Makes an SRE-style detect→diagnose→approve→verify loop inspectable on a laptop. It does not operate a customer production system.
3. **Intended user:** Recruiter/reviewer running a demo; secondarily a developer reading the control-loop code. Not yet an on-call engineer with a real repo.
4. **Core value proposition (implemented):** “Watch a broken demo mesh get investigated with an explainable, gated agent loop.”
5. **What a developer would use it for today:** Portfolio demo, learning LangGraph HITL, experimenting with sandbox chaos. Not daily debugging of their app.
6. **Startup:** `docker compose up --build` → Console at `:3000`. Header goes Live when WebSocket connects. Seed incident may appear.
7. **Tangible output:** Incident rows, agent_events, optional sandbox recovery, optional (unproven live) GitHub PR, memory/learning tables.
8. **End-to-end capabilities:** Chaos Game Day loop; Tier-1 auto remediation; Tier-2 approval; UI timeline; MCP read/approve/inject.
9. **Simulated/hardcoded:** Demo mode UI; failover; rollback-as-chaos-clear; scenario→service map; deterministic embeddings; eval MockMesh; chaos status leakage.
10. **Intended vs implemented:** Brief asked for “connect any codebase, observe traces/metrics, reproduce, chaos, patch, PR, learn.” Implemented: sandbox mesh + partial code-fix slice.
11. **Maturity:** **Portfolio proof-of-concept / local demo platform.** Closer to a teaching Game Day than an MVP others can adopt.
12. **Realistic evolution:** A reproducible investigator for one sample app that proposes tested PRs, with honest evals. Later: adapters. Not a Datadog competitor.

### Four explanation levels

**Recruiter:** A laptop demo where a fake shop breaks and an AI-assisted ops loop investigates, asks for approval, and tries to fix it.

**Hiring manager (30s):** Full-stack sandbox: Docker mesh, FastAPI, LangGraph with a real approval interrupt, Next.js console, tests. Scope is a demo mesh, not production SRE.

**Technical interviewer (2 min):** Compose brings up gateway + five services, chaos hooks, Postgres incident store, Qdrant memory, Redis events. Chaos inject starts a nine-node graph. Sentinel is statistical but currently chaos-aware. Pathologist/Strategist/Correlator call an LLM with heuristic fallbacks. Warden is policy code and uses `interrupt()`. Medic mutates the sandbox or attempts a PR. Auditor re-probes. The interesting engineering is the control loop and safety gates; the weak engineering is detection honesty and unused telemetry.

**Senior engineer:** See architecture and AI audits. The graph is real. The “multi-agent system” is a linear workflow with retries. Detection is not independent of the fault injector. Code-fix is the only path that resembles the broader product vision, and live evidence shows empty patches.

### Feature matrix

| Feature | Intended behavior | Actual behavior | Status | Code evidence | Missing work | Priority |
|---------|-------------------|-----------------|--------|---------------|--------------|----------|
| Connect existing codebase | Point Reflex at any repo | Hardcoded `target-system/*` paths | Missing | `code_context.py` `_SERVICE_RELPATH` | Repo adapter | P2 |
| User API keys | Developer brings keys | NVIDIA/OpenAI env keys; local sandbox API key | Partial | `.env.example`, `auth.py` | Per-user secret UX | P3 |
| Understand structure | Discover services/deps | Static `SERVICE_TOPOLOGY` | Simulated | `topology.py` | Discovery | P2 |
| Observe logs/traces/metrics | Use telemetry backends | HTTP health + optional docker logs; Prometheus unused | Partial | `helpers.py`; no Prometheus client in API | Real telemetry tools | P0 |
| Reproduce failures | Isolated repro | Chaos inject + catalog bug script | Partial | `chaos.py`, `scripts/break_demo.py` | Isolated worktree repro | P1 |
| Chaos experiments | Controlled Game Days | In-process faults + redis SHUTDOWN | Partial | `common/chaos.py`, scenarios.json | Steady-state probes, blast radius | P1 |
| Detect anomalies | Independent detection | Probe + chaos boost + demo continuity outliers | Partial | `sentinel.py` 19–28, `helpers.py` 76–87 | Honest probes | P0 |
| Investigate RCA | Evidence-backed diagnosis | Heuristic + optional LLM; can cite chaos faults | Partial | `pathologist.py` | Trace/log tools, no spoilers | P0 |
| Coordinate agents | Specialized agents | Sequential graph nodes | Partial | `graph.py` | Merge roles | P1 |
| Evidence-backed remediation | Plan from evidence + history | Signature heuristics + Laplace scores + LLM | Partial | `helpers.pick_plan_for_signature` | Stronger planning | P1 |
| Generate code changes | Patch from diagnosis | LLM diff + pytest in temp copy | Partial | `strategist.py`, `code_patch.py` | Reliable diffs | P0 |
| Validate with tests | Real tests | Catalog `test_products.py` only | Partial | `code_patch.run_service_tests` | Broader tests | P1 |
| Human approval | Pause consequential actions | Real `interrupt()` + timeout reject | Implemented | `warden.py`, `grace.py` | Stale pending inbox | P1 |
| Create PRs | PR with evidence | `github_pr.open_fix_pr`; live demo showed empty diff | Partial | `medic.py`, Demo UI | Prove 3× live | P0 |
| Learn from incidents | Improve later plans | Frequency counts + hash memory | Partial | `tutor.py`, `embeddings.py` | Real embeddings, eval | P2 |
| MCP server | Assistant integration | REST wrapper tools | Implemented | `reflex-mcp/.../server.py` | Not the core product | P3 |
| Continuous detection | Watch without inject | No background detector | Missing | chaos router starts graph | Poller | P0 |

## Phase 2 — Product thinking

**Is this a meaningful problem?** Yes. Incident investigation and gated remediation are real, expensive engineering problems. Reflex currently demonstrates the *shape* of that problem on a toy mesh.

**Why install it?** Today: to watch a demo. A working engineer would not install it to operate their service.

**Why trust it with a codebase?** They should not yet. The API container mounts the repo, docker.sock, and a GitHub token file (`docker-compose.yml` lines 280–284). Patch application is limited to `target-system/`, which is good, but the process still has host-level Docker access.

**Why keep using it?** Only if each run produces a correct, cited diagnosis and a patch that tests actually validate.

**Too many problems?** Yes. Chaos platform, AIOps console, shop demo, MCP, memory map, learning dashboard, and code-fix PR compete for attention.

**Essential:** honest detection, diagnosis with evidence, approval gate, verification, one recovery path.  
**Unnecessary now:** Memory Map geometry from hash vectors, Learning leaderboard as a product surface, MCP as a headline, simulated failover.  
**Impressive-sounding:** “nine agents,” Qdrant, Prometheus, OTel, without the matching telemetry use.

**Smallest undeniable value:** One command breaks catalog `/products`. Reflex detects the HTTP 500 from traffic, cites the log line and source, proposes a tested one-line fix, waits for approval, opens a PR, and does not claim the shop is healed until the service actually recovers.

**Primary experience:** `/demo` — shop + map + timeline + approval. That page exists and was exercised in the browser.

### Direction comparison

Scores 1–5. Higher is better except effort/friction/security risk (those columns: higher = harder/riskier).

| Direction | User value | Feasibility | Reuse | Effort | Adoption friction | Security risk | Differentiation | Demo | Recruiter | Long-term |
|-----------|:----------:|:-----------:|:-----:|:------:|:-----------------:|:-------------:|:---------------:|:----:|:---------:|:---------:|
| 1 MCP server | 2 | 4 | 5 | 2 | 3 | 3 | 2 | 3 | 4 | 3 |
| 2 CLI debugger | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 4 | 3 |
| 3 GitHub App PR investigator | 4 | 3 | 3 | 4 | 3 | 4 | 3 | 4 | 5 | 4 |
| 4 Local AI SRE platform | 3 | 4 | 5 | 3 | 4 | 3 | 2 | 5 | 4 | 3 |
| 5 Chaos + auto-remediation | 3 | 4 | 5 | 2 | 4 | 4 | 2 | 4 | 3 | 2 |
| 6 Prod incident assistant | 5 | 1 | 2 | 5 | 5 | 5 | 2 | 2 | 4 | 5 |
| 7 Developer SDK | 2 | 3 | 2 | 4 | 4 | 3 | 2 | 2 | 3 | 3 |
| 8 Hybrid sandbox + code-fix | 4 | 4 | 5 | 3 | 3 | 3 | 4 | 5 | 5 | 4 |

**Recommendation:** Direction 8, with the **code-fix investigation** as the story and the sandbox as the safe gym. MCP stays a thin extra. Do not pivot to production incident response until detection is honest and evals exist.

**Product scores (0–10):** Problem selection 7, clarity 5, product knowledge 6, thinking 5, depth 5, user value 5, innovation 5, differentiation 4, commercial potential 2, defensibility 2.
