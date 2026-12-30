# Demo status

Branch: `honest-loop` (baseline `baseline/pre-honest-loop` at `e95f4a2`)

Read this file at the start of every session. Update it after every step.
Do not push `main`, merge PRs, fake recovery, or print secrets.

## Viewer goal

A viewer must **see** a shop break, see which component is affected, watch agents
investigate, approve a fix, and see the shop recover.

## Criteria (this pass)

| # | Criterion | Status |
|---|-----------|--------|
| 1 | `docker compose up --build` starts healthy; existing tests pass | met |
| 2 | `/shop`: products, cart, checkout via real gateway/services; failures visible | met |
| 3 | `/system`: topology from real graph; green/red/amber; click for purpose/errors/logs | met |
| 4 | Incident view: plain-English per-agent timeline; LLM vs rule labels; highlight component | met |
| 5 | `/demo`: shop + map + timeline; Break, Approve, Reset | met (Break currently injects `bad_deploy` chaos; code-fix Break is criterion 6) |
| 6 | Code-fix: Break real bug → detect from HTTP/logs → patch+tests → review → GitHub PR vs demo branch; stop before merge | slice code exists uncommitted; live 3× PR not proven |
| 7 | `DEMO.md` start / click / say / reset; what-when-where-how-why per component | stale (chaos-console walkthrough only) |
| Done | Whole flow 3× in a real browser with screenshots; stop at open PR | missing |

## What exists

- Compose stack with healthchecks (14 services). Ops Console at `:3000`.
- Target mesh: gateway → auth, catalog, orders; orders → payments, inventory, redis/postgres.
- Gateway: `POST /api/login`, `GET /api/products`, `POST /api/orders` (auth required). Shop users: `demo` / `demo`.
- Agents: sentinel → correlator → pathologist → strategist → warden (interrupt) → medic → auditor.
- Code-fix slice (working tree, not on `demo-ready` HEAD): HTTP traffic probes, `gather_code_context`, `evaluate_patch`, `open_fix_pr`, `scripts/break_demo.py`, detect scan. Medic never pushes `main` or auto-merges.
- Catalog currently has a **listing helper bug** on `code-bug-pr-slice` (`product["price"]`). Demo must start **healthy** with `price_cents`.

## What's missing

- No `/shop`, `/system`, or `/demo` routes.
- System graph is a compact console widget, not a labelled clickable architecture page.
- Timeline is not viewer-facing English; does not always label LLM vs rules.
- Shop does not call the mesh (console talks to reflex-api only).
- Live code-fix 3× blocked previously: retired Nemotron nano model (switched to lightning); model JSON diffs flaky; Windows `gh` keyring not visible in the API container (gitignored `.github_token` used instead).

## Plan

1. Land on `demo-ready`, restore catalog to a working listing, verify compose + pytest, commit.
2. Add `/shop` (Next rewrite to gateway). Products, cart, checkout. Surface catalog/payment errors in the UI. Commit.
3. Add `/system` from `/api/system/graph` + health; click drawer with purpose, recent errors, logs. Commit.
4. Rewrite incident timeline copy; highlight blamed service; tag LLM vs rules. Commit.
5. `/demo` three-pane + Break / Approve / Reset. Commit.
6. Wire Break → `break_demo` + detect scan; Approve → existing approvals + Medic PR against **current demo branch**. Do not merge. Commit.
7. Rewrite `DEMO.md`. Browser-verify 3×; screenshots; stop at open PR.

## Choices (no questions)

- Shop uses same-origin `/shop-api/*` Next rewrite to the gateway (not browser CORS, not fake products).
- Demo **Break** injects the catalog listing KeyError (`price` vs `price_cents`) via `scripts/break_demo.py`, not chaos, so the code-fix path is what the viewer sees. Chaos remains on `/chaos` for the older walkthrough.
- `NEXT_PUBLIC_DEMO_MODE` stays off. No simulated incidents on `/demo`.
- Do not commit `docker-compose.override.yml` (local port 18000).
- LLM model default: `nvidia/nemotron-3.5-lightning-30b-a3b` (nano 30b retired 2026-09-01).
- GitHub PRs target the **current branch** (`demo-ready`), never `main`.

## Session log

- 2026-12-30: New visual-demo brief. Rewrote this file. Next: checkout `demo-ready`, restore healthy catalog, criterion 1.
- 2026-12-30: On `demo-ready`. Rebuilt catalog from this branch (`GET /products` 200). All 14 compose services healthy. `pytest -m "not eval_suite"`: 59 passed, 1 skipped (venv + pytest-asyncio). API image now installs `requirements-dev.txt` so async tests run in-container. Criterion 1 met. Next: `/shop`.
- 2026-12-30: `/shop` storefront proxies `/shop-api/*` to the real gateway. Browser: products from catalog, cart, checkout of Latency Mug returned Order confirmed. Next: `/system`.
- 2026-12-30: `/system` labelled boxes from `/api/system/graph`; click loads purpose + docker logs. `/demo` three-pane with Break (bad_deploy), Approve, Reset (`POST /api/chaos/clear`). Incident page uses plain-English InvestigationTimeline with LLM vs Rules tags. Shop iframe on `/demo` uses `?embed=1` to hide nested chrome. Next: code-fix Break.
- 2026-12-30: Preserved dirty tree on `baseline/pre-honest-loop`. Confirmed API `:8080` and console `:3000` listen on localhost only. Removed chaos answer leakage from Sentinel, Auditor, Pathologist, and inject `affected_services`. Live baseline recorded in `docs/audit/18_LIVE_HONEST_BASELINE.md`. Code-fix: catalog `/products` 500 → detect scan → applyable diff → tests passed → approved → open PR https://github.com/ChitrangiBhatnagar/reflex/pull/2 against `honest-loop`. Not merged.

## Known blockers

- NVIDIA nano model is gone; lightning works for short JSON, still weak at emitting applyable diffs (invalid JSON / empty fallback / wrong file). Retry + `diff_lines` + fence extract in `llm_client`.
- API container cannot use host GitHub CLI keyring; `.github_token` (gitignored) is required for Medic push.

## Repeated failures

- Live code-fix 3×: empty LLM diff / 410 on retired model / scan timeout (420s). Logged; continue independent UI work, then retry PR flow.
