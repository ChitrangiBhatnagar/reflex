#!/usr/bin/env python3
"""Run the code-bug → PR slice. Never prints tokens."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = os.getenv("REFLEX_API_URL", "http://127.0.0.1:8080").rstrip("/")
API_KEY = os.getenv("REFLEX_API_KEY", "reflex-local-sandbox")
LOOPS = int(os.getenv("CODE_FIX_LOOPS", "3"))


def fail(msg: str) -> None:
    print(f"FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def api(method: str, path: str, body: dict | None = None, timeout: int = 180) -> dict:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        f"{API}{path}",
        data=data,
        method=method,
        headers={
            "X-Reflex-Api-Key": API_KEY,
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode()[:400]
        fail(f"{method} {path} -> {exc.code} {detail}")
        return {}


def products_status() -> int:
    proc = subprocess.run(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "catalog-svc",
            "python",
            "-c",
            "import urllib.request\n"
            "try:\n"
            " r=urllib.request.urlopen('http://127.0.0.1:8002/products')\n"
            " print(r.status)\n"
            "except Exception as e:\n"
            " print(getattr(e,'code',500))\n",
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    line = (proc.stdout or "").strip().splitlines()[-1] if proc.stdout else "0"
    try:
        return int(line)
    except ValueError:
        return 0


def wait_products(expect: int, seconds: int = 90) -> None:
    deadline = time.time() + seconds
    last = 0
    while time.time() < deadline:
        last = products_status()
        if last == expect:
            return
        time.sleep(2)
    fail(f"catalog /products expected {expect}, last {last}")


def run_py(name: str) -> None:
    subprocess.run([sys.executable, str(ROOT / "scripts" / name)], cwd=str(ROOT), check=True)


def gh(*args: str) -> str:
    env = os.environ.copy()
    proc = subprocess.run(
        ["gh", *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    if proc.returncode != 0:
        fail(f"gh {' '.join(args)} failed")
    return (proc.stdout or "").strip()


def one_pass(n: int) -> None:
    print(f"--- pass {n}/{LOOPS} ---")
    run_py("break_demo.py")
    wait_products(500)
    scan = api("POST", "/api/detect/scan", {}, timeout=420)
    if not scan.get("ok"):
        fail(f"detect scan did not start an incident: {scan}")
    iid = scan["incident_id"]
    print(f"incident {iid}")
    pending = api("GET", "/api/approvals/pending")
    items = pending.get("pending") or []
    match = None
    for it in items:
        if str(it.get("incident_id") or "") == str(iid):
            match = it
            break
    if not match:
        fail("warden did not wait for approval on this incident")
    action = (match.get("actions") or [None])[0]
    if not action:
        fail("pending approval has no actions")
    params = action.get("params") or {}
    if action.get("action_type") != "apply_code_patch":
        fail(f"expected apply_code_patch, got {action.get('action_type')}")
    if not params.get("diff"):
        fail("approval payload missing diff")
    if params.get("patch_ok") is not True:
        fail("patch tests did not pass; not faking a PR")
    api("POST", f"/api/approvals/{action['id']}/decide", {"decision": "approved"}, timeout=180)
    deadline = time.time() + 120
    pr_url = None
    while time.time() < deadline:
        events = api("GET", f"/api/incidents/{iid}/events")
        for ev in events.get("events") or events.get("agent_events") or []:
            evidence = ev.get("evidence") or {}
            output = ev.get("output") or {}
            results = output.get("execution_results") or evidence.get("results") or []
            for row in results if isinstance(results, list) else []:
                if isinstance(row, dict) and row.get("pr_url"):
                    pr_url = row["pr_url"]
            if evidence.get("pr_url"):
                pr_url = evidence["pr_url"]
        if pr_url:
            break
        time.sleep(3)
    if not pr_url:
        fail("medic did not open a GitHub PR")
    if "/main" in (pr_url or "") and False:
        pass
    print(f"PR {pr_url}")
    gh("pr", "merge", pr_url, "--squash", "--delete-branch")
    run_py("redeploy_demo.py")
    wait_products(200)
    print(f"pass {n} recovered")


def main() -> int:
    if os.getenv("REFLEX_ENV", "sandbox").lower() == "production":
        fail("refusing production")
    for i in range(1, LOOPS + 1):
        one_pass(i)
    print(f"OK {LOOPS}/{LOOPS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
