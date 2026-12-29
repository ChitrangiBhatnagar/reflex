# Demo status

Branch: `demo-ready`

Read this file at the start of every session. Update it after every step.

## Criteria

| # | Criterion | Status |
|---|-----------|--------|
| 1 | `docker compose up --build` starts with every service healthy | met |
| 2 | `pytest -m "not eval_suite"` passes in reflex-api | unmet |
| 3 | `scripts/demo_check.sh` runs `bad_deploy` (approve and reject) and one automatic fix against the live stack; confirms the right service was targeted and actually recovered | unmet |
| 4 | That script passes 3 times in a row from a clean start | unmet |
| 5 | Web console shows the timeline and approval for both | unmet |
| 6 | `DEMO.md` gives the exact start, demo and reset steps | unmet |
| 7 | After 1-6: fix wrong-target failures in `pytest -m eval_suite` (`pick_plan_for_signature` in helpers.py), then rerun 2-4 | blocked until 1-6 |

## Session log

- 2026-12-29: Created branch `demo-ready` and this file. Working tree already had uncommitted targeting edits (`helpers.py`, `pathologist.py`, `strategist.py`, `chaos.py`, `test_plan_targeting.py`) and a local `docker-compose.override.yml` (host port 8000 busy). Those targeting edits are deferred until after criteria 1-6.
- 2026-12-29: Criterion 1 probe: `docker compose up --build` started containers, but only gateway/postgres/qdrant/redis reported healthy. Root cause: remaining services had no Compose healthchecks; otel-collector image is distroless. Adding healthchecks next.
- 2026-12-29: Added Compose healthchecks for every service and a static wget in the otel-collector image. After `docker compose up --build`, all 14 services reported healthy. Criterion 1 met.

## Known blockers

- None yet.

## Repeated failures

- None yet.
