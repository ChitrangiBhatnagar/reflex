# 16 — Implementation backlog

Solo-developer order. Estimates are engineering guesses, not measurements.

| ID | Pri | Problem | Evidence | Solution | Files | Effort | Verify |
|----|-----|---------|----------|----------|-------|--------|--------|
| B1 | P0 | Proxy blocks System drawer and Demo Reset | `proxyPolicy.ts`; live 403 | Allow `api/system/services/`, `api/chaos/clear`, `api/detect/scan` | `proxyPolicy.ts`, tests | 1h | Browser Reset + click Catalog |
| B2 | P0 | Ruff fail | `test_code_fix_slice.py:104` | Use or delete `diff` | that test | 5m | `ruff check` |
| B3 | P0 | Chaos oracle | `helpers.py` 76–87 | Stop reading chaos in agent probes | helpers, sentinel, auditor, tests | 1–2d | Live inject without status leak |
| B4 | P0 | Chaos inject starts graph with mapped services | `chaos.py` 58–83 | Inject only; detector opens incidents | chaos.py, detect, UI | 1d | Inject without immediate mapped incident |
| B5 | P0 | Sentinel invents outliers | `sentinel.py` 27–28 | No incident if healthy | sentinel, correlator | 2h | Healthy window creates 0 incidents |
| B6 | P0 | Empty live patches | Demo UI; strategist fallback | Surface LLM error; fix container key/model; retry policy | llm_client, compose, strategist | 1–2d | Known bug produces applyable diff |
| B7 | P0 | PR URL = resolved | `auditor.py` 41–46 | New status awaiting_merge | auditor, graph, UI | 4h | PR open, shop still failing, not resolved |
| B8 | P1 | Pathologist chaos evidence | `pathologist.py` 51–76 | HTTP/logs/metrics only | pathologist | 4h | Diagnosis JSON has no chaos_fault |
| B9 | P1 | PR mutates workspace | `github_pr.py` | git worktree | github_pr | 1d | User branch unchanged |
| B10 | P1 | Detect unused by UI | no frontend refs | Demo Break uses detect | demo page, detect | 4h | UI network call |
| B11 | P1 | Timeline shows all incidents | demo page recent events | Filter by active incident | demo, events API | 4h | One incident story |
| B12 | P1 | Stale approvals | live count 7 | Expire/cleanup UX | approvals, grace | 4h | Inbox matches live pauses |
| B13 | P1 | Docs contradict | README, DEMO, DEMO_STATUS | Rewrite DEMO.md | docs | 4h | New reader demo |
| B14 | P2 | Prometheus unused | no API queries | Query or drop from architecture claims | helpers or README | 1–2d | Detection uses query or docs updated |
| B15 | P2 | Hash embeddings | `embeddings.py` | Local model or stop calling it semantic memory | embeddings, README | 1d | Similar incidents share meaning |
| B16 | P2 | No migrations | `init.py` create_all | Alembic | db | 1d | migrate up/down |
| B17 | P2 | Failover simulated | medic.py | Remove action | medic, library | 1h | Plan cannot choose it |
| B18 | P2 | docker.sock on API | compose | Remove unless required | compose, code_context logs via API | 4h | API cannot restart random containers |
| B19 | P3 | GitHub main vs demo-ready | git branch | Make demo branch default or merge | git/GitHub | 1h | Clone matches demo |
| B20 | P3 | No demo recording | — | Record 3 min | — | 3h | Link in README |
| B21 | P4 | Bandits, Grafana, multi-tenant | PLANNING stretch | Postpone | — | — | — |

**Single most valuable next feature:** B3+B6+B7 together as the honest catalog-bug loop. If only one ticket: **B3 honest detection**.
