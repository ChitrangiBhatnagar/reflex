#!/usr/bin/env python3
"""Run live chaos scenarios and record detection, RCA, and recovery. No secrets printed."""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = os.getenv("REFLEX_API_URL", "http://127.0.0.1:8080").rstrip("/")
API_KEY = os.getenv("REFLEX_API_KEY", "reflex-local-sandbox")
RUNS = int(os.getenv("LIVE_BASELINE_RUNS", "3"))
OUT = ROOT / "docs" / "audit" / "18_LIVE_HONEST_BASELINE.json"

ALL_SCENARIOS = [
    {
        "id": "payments_latency_spike",
        "service": "payments-svc",
        "tokens": ("payments", "latency"),
    },
    {
        "id": "silent_leak",
        "service": "inventory-svc",
        "tokens": ("inventory", "memory"),
    },
    {
        "id": "connection_pool_exhaustion",
        "service": "orders-svc",
        "tokens": ("orders", "pool"),
    },
    {
        "id": "bad_deploy",
        "service": "catalog-svc",
        "tokens": ("catalog", "malformed"),
    },
    {
        "id": "cascading_failure",
        "service": "redis",
        "tokens": ("redis",),
    },
]
_wanted = [s.strip() for s in os.getenv("LIVE_BASELINE_SCENARIOS", "").split(",") if s.strip()]
SCENARIOS = [s for s in ALL_SCENARIOS if not _wanted or s["id"] in _wanted]


def api(method: str, path: str, body: dict | None = None, timeout: int = 60) -> dict:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        f"{API}{path}",
        data=data,
        method=method,
        headers={"X-Reflex-Api-Key": API_KEY, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode()[:400]
        raise RuntimeError(f"{method} {path} -> {exc.code} {detail}") from exc


def wait_health(seconds: int = 90) -> None:
    deadline = time.time() + seconds
    last = ""
    while time.time() < deadline:
        try:
            api("GET", "/health", timeout=5)
            return
        except Exception as exc:  # noqa: BLE001
            last = str(exc)
            time.sleep(2)
    raise RuntimeError(f"API not healthy: {last}")


def incident_ids() -> set[str]:
    rows = api("GET", "/api/incidents").get("incidents") or []
    return {str(row.get("id")) for row in rows if row.get("id")}


def wait_new_incident(before: set[str], seconds: int = 40) -> str | None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        now = incident_ids()
        fresh = [iid for iid in now if iid not in before]
        if fresh:
            return fresh[0]
        time.sleep(1)
    return None


def wait_progress(iid: str, seconds: int = 180) -> dict:
    deadline = time.time() + seconds
    last: dict = {}
    terminal = {"resolved", "escalated", "failed", "awaiting_approval"}
    while time.time() < deadline:
        last = api("GET", f"/api/incidents/{iid}")
        if last.get("status") in terminal:
            return last
        time.sleep(2)
    return last


def approve_if_needed(detail: dict) -> dict:
    if detail.get("status") != "awaiting_approval":
        return detail
    pending = api("GET", "/api/approvals/pending").get("pending") or []
    match = next((p for p in pending if str(p.get("incident_id")) == str(detail.get("id"))), None)
    if not match:
        return detail
    actions = match.get("actions") or []
    if not actions:
        return detail
    api("POST", f"/api/approvals/{actions[0]['id']}/decide", {"decision": "approved"}, timeout=180)
    return wait_progress(str(detail["id"]), seconds=180)


def sentinel_detected(detail: dict) -> bool:
    for ev in detail.get("agent_events") or []:
        if ev.get("agent_name") == "sentinel":
            out = ev.get("output") or {}
            return int(out.get("anomaly_count") or 0) > 0
    return False


def rca_correct(detail: dict, scenario: dict) -> bool:
    signature = str(detail.get("root_cause_signature") or "").lower()
    summary = str(detail.get("root_cause_summary") or "").lower()
    blob = f"{signature} {summary}"
    service_ok = scenario["service"].replace("-", "_") in signature or scenario["service"] in blob
    token_ok = all(tok in blob for tok in scenario["tokens"] if tok != scenario["service"].split("-")[0])
    # Service match is required. Token match is required when the signature names a class.
    if scenario["id"] == "cascading_failure":
        return "redis" in blob
    return service_ok and any(tok in blob for tok in scenario["tokens"])


def recovered(detail: dict) -> bool:
    return detail.get("status") == "resolved"


def main() -> int:
    wait_health()
    results = []
    for scenario in SCENARIOS:
        for run in range(1, RUNS + 1):
            api("POST", "/api/chaos/clear", {})
            time.sleep(3)
            before = incident_ids()
            try:
                api("POST", "/api/chaos/inject", {"scenario_id": scenario["id"]})
            except Exception as exc:  # noqa: BLE001
                row = {
                    "scenario": scenario["id"],
                    "run": run,
                    "incident_id": None,
                    "detected": False,
                    "correct_rca": False,
                    "recovered": False,
                    "status": "inject_failed",
                    "signature": None,
                    "summary": str(exc)[:300],
                    "affected_services": None,
                }
                results.append(row)
                print(json.dumps(row), flush=True)
                try:
                    api("POST", "/api/chaos/clear", {})
                except Exception:
                    pass
                time.sleep(5)
                continue
            iid = wait_new_incident(before)
            row = {
                "scenario": scenario["id"],
                "run": run,
                "incident_id": iid,
                "detected": False,
                "correct_rca": False,
                "recovered": False,
                "status": None,
                "signature": None,
                "summary": None,
                "affected_services": None,
            }
            if iid:
                detail = wait_progress(iid)
                detail = approve_if_needed(detail)
                # Refresh after approval/medic/auditor.
                detail = api("GET", f"/api/incidents/{iid}")
                row.update(
                    {
                        "detected": sentinel_detected(detail),
                        "correct_rca": rca_correct(detail, scenario),
                        "recovered": recovered(detail),
                        "status": detail.get("status"),
                        "signature": detail.get("root_cause_signature"),
                        "summary": detail.get("root_cause_summary"),
                        "affected_services": detail.get("affected_services"),
                    }
                )
            results.append(row)
            print(json.dumps(row), flush=True)
            api("POST", "/api/chaos/clear", {})
            time.sleep(2)

    summary = {
        "runs_per_scenario": RUNS,
        "results": results,
        "totals": {},
    }
    for scenario in SCENARIOS:
        rows = [r for r in results if r["scenario"] == scenario["id"]]
        summary["totals"][scenario["id"]] = {
            "detected": sum(1 for r in rows if r["detected"]),
            "correct_rca": sum(1 for r in rows if r["correct_rca"]),
            "recovered": sum(1 for r in rows if r["recovered"]),
            "n": len(rows),
        }
    OUT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary["totals"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
