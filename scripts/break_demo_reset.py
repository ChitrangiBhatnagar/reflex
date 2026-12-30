#!/usr/bin/env python3
"""Restore catalog-svc to the pre-break commit and rebuild."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "scripts" / ".break-demo-state.json"
CATALOG = ROOT / "target-system" / "catalog-svc" / "main.py"
GOOD = 'return min(int(product["price_cents"]) for product in products)'
BAD = 'return min(int(product["price"]) for product in products)'


def main() -> int:
    restore = None
    if STATE.is_file():
        restore = json.loads(STATE.read_text(encoding="utf-8")).get("restore_sha")
    if restore:
        subprocess.run(
            ["git", "checkout", restore, "--", "target-system/catalog-svc/main.py"],
            cwd=str(ROOT),
            check=True,
        )
    else:
        text = CATALOG.read_text(encoding="utf-8")
        if BAD in text:
            CATALOG.write_text(text.replace(BAD, GOOD, 1), encoding="utf-8")
    subprocess.run(
        ["docker", "compose", "up", "-d", "--build", "catalog-svc"],
        cwd=str(ROOT),
        check=True,
    )
    print("catalog-svc restored and rebuilt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
