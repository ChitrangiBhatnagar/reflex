# Demo status

Branch: `demo-ready`

Read this file at the start of every session. Update it after every step.

## Criteria

| # | Criterion | Status |
|---|-----------|--------|
| 1 | `docker compose up --build` starts with every service healthy | met |
| 2 | `pytest -m "not eval_suite"` passes in reflex-api | met |
| 3 | `scripts/demo_check.sh` runs `bad_deploy` (approve and reject) and one automatic fix against the live stack; confirms the right service was targeted and actually recovered | met |
| 4 | That script passes 3 times in a row from a clean start | met |
| 5 | Web console shows the timeline and approval for both | met |
| 6 | `DEMO.md` gives the exact start, demo and reset steps | met |
| 7 | After 1-6: fix wrong-target failures in `pytest -m eval_suite` (`pick_plan_for_signature` in helpers.py), then rerun 2-4 | met |

## Session log

- 2026-12-29: Created branch `demo-ready` and this file. Working tree already had uncommitted targeting edits (`helpers.py`, `pathologist.py`, `strategist.py`, `chaos.py`, `test_plan_targeting.py`) and a local `docker-compose.override.yml` (host port 8000 busy). Those targeting edits are deferred until after criteria 1-6.
- 2026-12-29: Criterion 1 probe: `docker compose up --build` started containers, but only gateway/postgres/qdrant/redis reported healthy. Root cause: remaining services had no Compose healthchecks; otel-collector image is distroless. Adding healthchecks next.
- 2026-12-29: Added Compose healthchecks for every service and a static wget in the otel-collector image. After `docker compose up --build`, all 14 services reported healthy. Criterion 1 met.
- 2026-12-29: Criterion 2 first run: `pytest -m "not eval_suite"` reported 43 passed, 8 skipped. The 8 skips are async tests that pytest skipped because `pytest-asyncio` is missing from `.venv`. That is not a real pass. Installing `reflex-api/requirements-dev.txt` and rerunning.
- 2026-12-29: Installed `pytest-asyncio` from `reflex-api/requirements-dev.txt`. Reran `pytest -m "not eval_suite"`: 51 passed, 1 deselected. Criterion 2 met. (Working tree still has uncommitted targeting tests; they are not required for this criterion.)
- 2026-12-29: Live probe: `connection_pool_exhaustion` auto-resolved on `orders-svc` and cleared chaos. `bad_deploy` paused for approval targeting `catalog-svc`; reject left the fault in place; approve rolled back and recovered. Next: add `scripts/demo_check.sh` and run it.
- 2026-12-29: Added `scripts/demo_check.sh`. First live run passed: reject left `catalog-svc` faulted, approve recovered `catalog-svc`, automatic `connection_pool_exhaustion` recovered `orders-svc`. Criterion 3 met. Next: three clean-start runs.
- 2026-12-29: Clean start 1/3 (`docker compose down`, `up --build`, wait healthy, `scripts/demo_check.sh`) passed.
- 2026-12-29: Clean starts 2/3 and 3/3 also passed. Criterion 4 met. Next: web console timeline and approval.
- 2026-12-29: Browser check at http://127.0.0.1:3000: Console went **live**, Event Timeline filled, Approvals showed `bad_deploy` targeting `catalog-svc`. UI Approve resolved the incident and recovered catalog. UI Reject marked the incident failed and left the catalog fault. Automatic `connection_pool_exhaustion` incident showed the full timeline and `orders-svc`. Criterion 5 met.
- 2026-12-29: Wrote `DEMO.md` with start, demo, and reset steps. Criterion 6 met. Next: eval_suite wrong-target failures.
- 2026-12-29: Criteria 1-6 met. Reproducing `pytest -m eval_suite` on committed `pick_plan_for_signature` (`primary = affected[0]`).
- 2026-12-29: Committed eval_suite failed: payments_latency_spike and misleading_log targeted `orders-svc` instead of `payments-svc`; cascading_failure targeted `auth-svc` instead of `redis`. Root cause: correlator stores blast radius alphabetically and strategist used `affected[0]`.
- 2026-12-29: `pick_plan_for_signature` now targets the diagnosed service / signature topology node. `pytest -m eval_suite` passed. `pytest -m "not eval_suite"`: 51 passed. Next: rebuild live stack and rerun criteria 3-4.
- 2026-12-29: After the targeting fix, three more clean-start `scripts/demo_check.sh` runs passed. Criteria 2-4 still hold. All done criteria met.

## Known blockers

- None yet.

## Repeated failures

- None yet.
