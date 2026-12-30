#!/usr/bin/env python3
"""Pull the current branch, rebuild catalog-svc, verify /products recovers."""

from __future__ import annotations

import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _products_status() -> tuple[int, str]:
    proc = subprocess.run(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "catalog-svc",
            "python",
            "-c",
            "import urllib.request; r=urllib.request.urlopen('http://127.0.0.1:8002/products'); print(r.status)",
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    out = (proc.stdout or "").strip()
    if proc.returncode == 0 and out.isdigit():
        return int(out), out
    return 0, (proc.stderr or proc.stdout or "probe failed").strip()[-300:]


def main() -> int:
    branch = subprocess.check_output(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=str(ROOT), text=True
    ).strip()
    subprocess.run(["git", "fetch", "origin"], cwd=str(ROOT), check=True)
    subprocess.run(
        ["git", "checkout", f"origin/{branch}", "--", "target-system/catalog-svc/main.py"],
        cwd=str(ROOT),
        check=True,
    )
    subprocess.run(
        ["docker", "compose", "up", "-d", "--build", "catalog-svc"],
        cwd=str(ROOT),
        check=True,
    )
    deadline = time.time() + 90
    last = ""
    while time.time() < deadline:
        status, last = _products_status()
        if status == 200:
            print("catalog /products recovered")
            return 0
        time.sleep(2)
    print(f"catalog /products did not recover: {last}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
