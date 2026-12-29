# Reflex sandbox demo

Exact steps to start, run, and reset the laptop demo.

Keep `REFLEX_ENV` as `sandbox` (or any non-production value) and leave API auth enabled (`REFLEX_AUTH_DISABLED=false`). Do not print API keys.

## Prerequisites

- Docker Desktop running
- Git Bash (Windows) or another bash shell for `scripts/demo_check.sh`
- Python 3.12 with `reflex-api/requirements-dev.txt` installed if you will run pytest

From the repo root, install test deps once:

```powershell
.\.venv\Scripts\python.exe -m pip install -r reflex-api\requirements-dev.txt
```

If `.venv` does not exist:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r reflex-api\requirements-dev.txt
```

## Start

From the repo root:

```powershell
docker compose up --build
```

Wait until every service is healthy:

```powershell
docker compose ps
```

All 14 services should show `(healthy)`: gateway, auth-svc, catalog-svc, orders-svc, payments-svc, inventory-svc, chaos-engine, postgres, qdrant, redis, otel-collector, prometheus, reflex-api, reflex-web.

Open the Ops Console: http://127.0.0.1:3000

The header should say **live**. If it briefly says **offline**, wait a few seconds for the WebSocket to connect.

Default URLs:

| Service | URL |
|---------|-----|
| Ops Console | http://127.0.0.1:3000 |
| Reflex API | http://127.0.0.1:8080/health |
| Gateway | http://127.0.0.1:8000/health |
| Chaos Engine | http://127.0.0.1:8100/health |

If this laptop already has another process on host port 8000, keep the local `docker-compose.override.yml` that publishes gateway on `127.0.0.1:18000`. Internal mesh traffic still uses `gateway:8000`.

Detached start (same stack):

```powershell
docker compose up --build -d
```

## Demo

### Console walkthrough

1. Open http://127.0.0.1:3000 and confirm the header is **live**.
2. Go to **Chaos** and inject `connection_pool_exhaustion`.
3. Return to **Console**. An incident should appear. Open it and read the Reasoning Viewer timeline through auditor verification.
4. Go to **Chaos** and inject `bad_deploy`.
5. Open **Approvals**. Confirm the pending item targets `catalog-svc` with `rollback_deploy`. Click **Approve** or **Reject**.
6. Open the incident again. Approve should show medic + auditor and `resolved`. Reject should show `failed` and leave the catalog fault in place until it expires or you reset.

### Automated live check

From Git Bash, with the stack already healthy:

```bash
bash scripts/demo_check.sh
```

The script:

1. Injects `bad_deploy`, waits for approval, **rejects**, and asserts `catalog-svc` is still faulted.
2. Resets catalog, injects `bad_deploy` again, **approves**, and asserts `catalog-svc` recovered.
3. Injects `connection_pool_exhaustion`, waits for the automatic Tier-1 fix, and asserts `orders-svc` was targeted and recovered.

A passing run ends with:

```text
PASS: live demo check succeeded
```

### Unit tests

```powershell
cd reflex-api
..\.venv\Scripts\python.exe -m pytest -m "not eval_suite"
```

## Reset

Clear a leftover chaos fault without wiping history:

```powershell
docker compose restart catalog-svc orders-svc payments-svc inventory-svc auth-svc gateway
```

Full stack restart, keeping Postgres data:

```powershell
docker compose down
docker compose up --build
```

Clean start used by the reliability loop:

```powershell
docker compose down
docker compose up --build -d
# wait until docker compose ps shows every service healthy
bash scripts/demo_check.sh
```

Do not run global Docker cleanup (`docker system prune`, deleting unrelated containers or volumes).

To wipe this project's database volume as well (optional, slower next start):

```powershell
docker compose down -v
docker compose up --build
```
