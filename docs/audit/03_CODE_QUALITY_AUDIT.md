# 03 — Code quality audit

Review standard: professional team merge review. Findings cite current working tree files.

## Summary

The backend is a compact FastAPI app (~module sizes mostly under 250 lines) with readable names and a consistent “write `agent_events` then return state” pattern. Quality is **functional student-to-junior production**, not staff-level. The strongest code is policy/validation (`plan_validation.py`, `warden.py`, `auth.py`). The weakest is detection honesty (`helpers.probe_mesh_signals`) and the unfinished code-fix/git path (`github_pr.py`, Strategist patch loop).

Frontend is a coherent Next.js console. Error handling often swallows failures (`catch { // ignore }`), which hides proxy 403s.

## Engineering principles

| Principle | Assessment |
|-----------|------------|
| SOLID | Nodes are small; several still mix I/O, policy, persistence, and prompting (Strategist). |
| DRY | Agent event writing is shared. Probe logic is reused by Sentinel and Auditor — good — but that shared probe is the leak. |
| KISS | Graph is understandable. Nine named agents add vocabulary without independent agency. |
| YAGNI | Qdrant + hash embeddings, Prometheus sidecar, Memory Map, MCP, shop, chaos, code-fix all landed before one honest loop. |
| Clean Architecture | No domain layer. Routers, agents, and infra are mixed but navigable for this size. |
| Dependency inversion | LLM and embeddings have thin wrappers. Agents import SessionLocal and httpx directly. |
| Testability | Graph tests use fakes. Live I/O is harder to test; eval harness exists. |

Do not add repositories/interfaces just to look architectural.

## Strongest modules

- `reflex-api/app/plan_validation.py` — allow-lists actions/services; ignores spoofed `risk_tier`.
- `reflex-api/app/agents/warden.py` — deterministic tiers, interrupt, timeout reject.
- `reflex-api/app/auth.py` + `ws_auth.py` — scoped keys, fail closed, short-lived WS tokens.
- `reflex-api/evals/checks.py` — deterministic stage judges; false-success is not treated as recovery.
- `reflex-api/app/code_patch.py` — refuses path escape; does not invent passing tests.

## Weakest modules

- `reflex-api/app/agents/helpers.py` — chaos oracle + artificial metric boosts.
- `reflex-api/app/agents/strategist.py` — 245 lines: DB, heuristics, two LLM calls, patch retry, PR body, persistence.
- `reflex-api/app/github_pr.py` — mutates the real workspace branch, `git config --global safe.directory`.
- `reflex-web/lib/proxyPolicy.ts` — allow-list drifted from UI.
- `reflex-web/app/page.tsx` and several pages — empty `catch`.

## Significant findings

### F1 — Chaos oracle in detection
- **File:** `reflex-api/app/agents/helpers.py` `probe_mesh_signals`
- **Lines:** 65–87
- **Current:** Reads `/__chaos__/status` and adds latency or forces `ok=False` from fault type.
- **Problem:** Detector is told the injected fault.
- **Why it matters:** Invalidates SRE and eval claims.
- **Fix:** Probe health, traffic, logs, Prometheus. Keep chaos status for the Chaos UI only.
- **Severity:** Critical · **Effort:** 1–2 days

### F2 — Sentinel demo continuity
- **File:** `reflex-api/app/agents/sentinel.py` `sentinel`
- **Lines:** 27–28
- **Current:** If no anomalies, keep top 4 z-score outliers anyway.
- **Problem:** Healthy systems can still form incidents.
- **Fix:** Return empty anomalies; let Correlator decline to form an incident.
- **Severity:** High · **Effort:** hours

### F3 — Strategist does too much
- **File:** `reflex-api/app/agents/strategist.py` `strategist`
- **Lines:** 21–258
- **Problem:** Planning, patch generation, test execution, PR copy, and SQL writes in one node.
- **Fix:** Keep plan selection in Strategist; move patch generation to a dedicated tool function with its own tests.
- **Severity:** Medium · **Effort:** 1 day

### F4 — GitHub PR mutates developer workspace
- **File:** `reflex-api/app/github_pr.py` `open_fix_pr`
- **Lines:** 209–257
- **Current:** `checkout -B`, apply diff, commit, push on `repo_root()` (Compose mounts `.` at `/workspace`).
- **Problem:** Agent run can switch branches under the developer. Failure path attempts checkout back.
- **Fix:** Use a dedicated worktree; never operate on the user’s current checkout.
- **Severity:** High · **Effort:** 1 day

### F5 — Failover always succeeds
- **File:** `reflex-api/app/agents/medic.py` `_failover`
- **Lines:** 87–94
- **Severity:** High for honesty · **Effort:** hours (remove or implement)

### F6 — Auditor treats PR URL as recovery
- **File:** `reflex-api/app/agents/auditor.py`
- **Lines:** 41–46
- **Current:** `resolved = bool(pr_url)` for code patches; clears `still_anomalous`.
- **Problem:** Opening a PR is not recovery. Tutor can learn success while the shop is still broken.
- **Fix:** Keep incident `awaiting_merge` / unresolved until traffic recovers.
- **Severity:** High · **Effort:** hours

### F7 — Console proxy allow-list drift
- **File:** `reflex-web/lib/proxyPolicy.ts`
- **Lines:** 3–13
- **Live check:** `GET /api/reflex/api/system/services/catalog-svc` → **403**. `GET /api/reflex/api/chaos/clear` → **403**. Demo Reset posts `/api/chaos/clear`. ArchitectureMap fetches `/api/system/services/${id}`.
- **Severity:** High · **Effort:** minutes

### F8 — Sync work on async path
- **Files:** `llm_client.chat_json_async` uses `asyncio.to_thread`; Qdrant client is sync; `github_pr` / `code_patch` use blocking subprocess.
- **Severity:** Medium · **Effort:** 1–2 days

### F9 — In-process baselines
- **File:** `helpers.py` `_BASELINES`
- **Lines:** 19–37
- **Problem:** Restart wipes z-score history; first samples are unstable.
- **Severity:** Medium · **Effort:** 1 day if Prometheus is adopted

### F10 — list_incidents loads all rows
- **File:** `routers/data.py` lines 50–69
- **Problem:** No pagination; service filter in Python. Fine at 41 rows; not a design for growth.
- **Severity:** Low · **Effort:** hours

### F11 — Health endpoint still says phase 5
- **File:** `main.py` line 75
- **Severity:** Low

### F12 — Uncommitted ruff failure
- **File:** `tests/test_code_fix_slice.py` line 104 unused `diff`
- **Local ruff:** failed. CI would fail if this file is committed as-is.
- **Severity:** Medium for CI hygiene

### F13 — Broad exception swallowing
- Agents, probes, seed, LLM client: `except Exception`. Some log; UI often ignores.
- **Severity:** Medium

### F14 — `github_pr` global git config
- Line 209: `git config --global --add safe.directory`
- **Severity:** Medium (surprising side effect)

## Consistency and AI-assisted patterns

Repeated structure across agents (event write, status update, dict return) is consistent. Prompt strings are short and generic (“Return JSON only”). That is a maintainability issue, not proof of who typed the code.

`DEMO_STATUS.md` contradicts itself (missing routes vs later “Next: /system”), which is a documentation quality issue.

## Dead / unused

- Prometheus query path: absent.
- `ACTION_RISK_TIERS` entries without library actions.
- `schema.sql` is reference-only; runtime uses `create_all`.
- Compatibility aliases in `grace.py` (`tier2_grace_*`).

## Recommended incremental refactors (not a rewrite)

1. Honest probes.
2. Split Strategist patch I/O.
3. Worktree for PRs.
4. Align proxy allow-list.
5. Stop marking PR creation as resolved.

A full rewrite is not justified. The graph, auth, and eval harness are worth keeping.
