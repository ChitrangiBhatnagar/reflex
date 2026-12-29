#!/usr/bin/env bash
# Live-stack demo check: bad_deploy (reject + approve) and one automatic fix.
# Confirms the chosen action targeted the right service and that recovery is real.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

API_URL="${REFLEX_API_URL:-http://127.0.0.1:8080}"
API_KEY="${REFLEX_API_KEY:-reflex-local-sandbox}"
PYTHON_BIN="${PYTHON_BIN:-python}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  PYTHON_BIN=python3
fi

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || fail "missing command: $1"
}

need_cmd curl
need_cmd docker
need_cmd "$PYTHON_BIN"

api() {
  local method="$1"
  local path="$2"
  local body="${3:-}"
  if [[ -n "$body" ]]; then
    curl -fsS -X "$method" \
      -H "X-Reflex-Api-Key: ${API_KEY}" \
      -H "Content-Type: application/json" \
      -d "$body" \
      "${API_URL}${path}"
  else
    curl -fsS -X "$method" \
      -H "X-Reflex-Api-Key: ${API_KEY}" \
      "${API_URL}${path}"
  fi
}

json_get() {
  "$PYTHON_BIN" -c 'import json,sys
data=json.load(sys.stdin)
path=sys.argv[1].split(".")
cur=data
for part in path:
    if part.isdigit():
        cur=cur[int(part)]
    else:
        cur=cur[part]
if isinstance(cur, (dict, list)):
    json.dump(cur, sys.stdout)
else:
    sys.stdout.write("" if cur is None else str(cur))
' "$1"
}

chaos_status() {
  local service="$1"
  local port="$2"
  docker compose exec -T "$service" python -c \
    "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:${port}/__chaos__/status').read().decode())"
}

active_fault_count() {
  local service="$1"
  local port="$2"
  chaos_status "$service" "$port" | "$PYTHON_BIN" -c \
    'import json,sys; print(len(json.load(sys.stdin).get("active_faults") or []))'
}

wait_http() {
  local url="$1"
  local timeout="${2:-60}"
  local i
  for ((i = 0; i < timeout; i++)); do
    if curl -fsS "$url" >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  fail "timed out waiting for ${url}"
}

wait_service_healthy() {
  local service="$1"
  local timeout="${2:-60}"
  local i status
  for ((i = 0; i < timeout; i++)); do
    status="$(docker compose ps --format '{{.Service}} {{.Status}}' | awk -v s="$service" '$1==s {print}')"
    if [[ "$status" == *"(healthy)"* ]]; then
      return 0
    fi
    sleep 1
  done
  fail "timed out waiting for ${service} to become healthy"
}

reset_mesh_service() {
  local service="$1"
  echo "Resetting ${service}..."
  docker compose restart "$service" >/dev/null
  wait_service_healthy "$service" 90
}

incident_ids() {
  api GET /api/incidents | "$PYTHON_BIN" -c \
    'import json,sys; print("\n".join(i["id"] for i in json.load(sys.stdin).get("incidents") or []))'
}

wait_new_incident() {
  local scenario="$1"
  local before_file="$2"
  local timeout="${3:-90}"
  local i payload
  for ((i = 0; i < timeout; i++)); do
    payload="$(api GET /api/incidents)"
    local found
    found="$("$PYTHON_BIN" -c '
import json,sys
before=set(open(sys.argv[1], encoding="utf-8").read().split())
scenario=sys.argv[2]
data=json.load(sys.stdin)
for inc in data.get("incidents") or []:
    if inc.get("id") not in before and inc.get("scenario_id")==scenario:
        json.dump(inc, sys.stdout)
        break
' "$before_file" "$scenario" <<<"$payload")"
    if [[ -n "$found" ]]; then
      printf '%s' "$found"
      return 0
    fi
    sleep 1
  done
  fail "no new incident for scenario ${scenario}"
}

wait_incident_status() {
  local incident_id="$1"
  local want="$2"
  local timeout="${3:-90}"
  local i status
  for ((i = 0; i < timeout; i++)); do
    status="$(api GET "/api/incidents/${incident_id}" | json_get status)"
    if [[ "$status" == "$want" ]]; then
      return 0
    fi
    if [[ "$status" == "escalated" || "$status" == "failed" ]]; then
      if [[ "$want" != "$status" ]]; then
        fail "incident ${incident_id} reached ${status}, expected ${want}"
      fi
    fi
    sleep 1
  done
  fail "incident ${incident_id} did not reach ${want} (last=${status:-unknown})"
}

wait_pending_for_incident() {
  local incident_id="$1"
  local timeout="${2:-90}"
  local i payload
  for ((i = 0; i < timeout; i++)); do
    payload="$(api GET /api/approvals/pending)"
    local found
    found="$("$PYTHON_BIN" -c '
import json,sys
want=sys.argv[1]
data=json.load(sys.stdin)
for item in data.get("pending") or []:
    if item.get("incident_id")==want:
        json.dump(item, sys.stdout)
        break
' "$incident_id" <<<"$payload")"
    if [[ -n "$found" ]]; then
      printf '%s' "$found"
      return 0
    fi
    sleep 1
  done
  fail "incident ${incident_id} never appeared in pending approvals"
}

chosen_action() {
  local incident_id="$1"
  api GET "/api/incidents/${incident_id}" | "$PYTHON_BIN" -c '
import json,sys
data=json.load(sys.stdin)
chosen=[a for a in data.get("actions") or [] if a.get("is_chosen")]
if not chosen:
    raise SystemExit("no chosen action")
json.dump(chosen[0], sys.stdout)
'
}

assert_target() {
  local incident_id="$1"
  local expected="$2"
  local action
  action="$(chosen_action "$incident_id")"
  local target
  target="$(printf '%s' "$action" | json_get target_service)"
  [[ "$target" == "$expected" ]] || fail "incident ${incident_id} targeted ${target}, expected ${expected}"
  echo "  targeted ${target}"
}

inject_scenario() {
  local scenario="$1"
  api POST /api/chaos/inject "{\"scenario_id\":\"${scenario}\"}" >/dev/null
}

echo "Checking live stack at ${API_URL}"
wait_http "${API_URL}/health" 60
api GET /api/chaos/scenarios >/dev/null || fail "API auth or chaos scenarios failed"

echo
echo "== bad_deploy reject =="
reset_mesh_service catalog-svc
before_file="$(mktemp)"
incident_ids >"$before_file"
inject_scenario bad_deploy
reject_incident="$(wait_new_incident bad_deploy "$before_file" 90)"
reject_id="$(printf '%s' "$reject_incident" | json_get id)"
echo "  incident ${reject_id}"
pending="$(wait_pending_for_incident "$reject_id" 90)"
reject_action_id="$(printf '%s' "$pending" | json_get actions.0.id)"
reject_target="$(printf '%s' "$pending" | json_get actions.0.target_service)"
[[ "$reject_target" == "catalog-svc" ]] || fail "pending bad_deploy targeted ${reject_target}, expected catalog-svc"
faults_before_reject="$(active_fault_count catalog-svc 8002)"
[[ "$faults_before_reject" -ge 1 ]] || fail "catalog-svc had no active fault before reject"
api POST "/api/approvals/${reject_action_id}/decide" '{"decision":"rejected"}' >/dev/null
wait_incident_status "$reject_id" failed 60
assert_target "$reject_id" catalog-svc
faults_after_reject="$(active_fault_count catalog-svc 8002)"
[[ "$faults_after_reject" -ge 1 ]] || fail "reject cleared catalog-svc faults; recovery must not be faked"
reject_status="$(api GET "/api/incidents/${reject_id}" | json_get status)"
[[ "$reject_status" == "failed" ]] || fail "rejected incident status is ${reject_status}, expected failed"
echo "  reject left catalog-svc faulted and incident failed"

echo
echo "== bad_deploy approve =="
reset_mesh_service catalog-svc
incident_ids >"$before_file"
inject_scenario bad_deploy
approve_incident="$(wait_new_incident bad_deploy "$before_file" 90)"
approve_id="$(printf '%s' "$approve_incident" | json_get id)"
echo "  incident ${approve_id}"
pending="$(wait_pending_for_incident "$approve_id" 90)"
approve_action_id="$(printf '%s' "$pending" | json_get actions.0.id)"
approve_target="$(printf '%s' "$pending" | json_get actions.0.target_service)"
[[ "$approve_target" == "catalog-svc" ]] || fail "pending bad_deploy targeted ${approve_target}, expected catalog-svc"
faults_before_approve="$(active_fault_count catalog-svc 8002)"
[[ "$faults_before_approve" -ge 1 ]] || fail "catalog-svc had no active fault before approve"
api POST "/api/approvals/${approve_action_id}/decide" '{"decision":"approved"}' >/dev/null
wait_incident_status "$approve_id" resolved 90
assert_target "$approve_id" catalog-svc
faults_after_approve="$(active_fault_count catalog-svc 8002)"
[[ "$faults_after_approve" -eq 0 ]] || fail "catalog-svc still has ${faults_after_approve} fault(s) after approve"
echo "  approve recovered catalog-svc"

echo
echo "== automatic fix: connection_pool_exhaustion =="
reset_mesh_service orders-svc
incident_ids >"$before_file"
inject_scenario connection_pool_exhaustion
auto_incident="$(wait_new_incident connection_pool_exhaustion "$before_file" 90)"
auto_id="$(printf '%s' "$auto_incident" | json_get id)"
echo "  incident ${auto_id}"
faults_before_auto="$(active_fault_count orders-svc 8003)"
[[ "$faults_before_auto" -ge 1 ]] || fail "orders-svc had no active fault after inject"
wait_incident_status "$auto_id" resolved 90
assert_target "$auto_id" orders-svc
pending_after_auto="$(api GET /api/approvals/pending | json_get count)"
# Auto path must not wait on a human.
# (A leftover pending item from another incident would also be a demo failure.)
[[ "$pending_after_auto" == "0" ]] || fail "automatic fix left ${pending_after_auto} pending approval(s)"
faults_after_auto="$(active_fault_count orders-svc 8003)"
[[ "$faults_after_auto" -eq 0 ]] || fail "orders-svc still has ${faults_after_auto} fault(s) after automatic fix"
echo "  automatic fix recovered orders-svc"

rm -f "$before_file"
echo
echo "PASS: live demo check succeeded"
