#!/usr/bin/env python3
"""Inject a realistic catalog field-name bug, commit it, rebuild the service."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "scripts" / ".break-demo-state.json"
CATALOG = ROOT / "target-system" / "catalog-svc" / "main.py"
GOOD = 'return min(int(product["price_cents"]) for product in products)'
BAD = 'return min(int(product["price"]) for product in products)'


def run(args: list[str], **kwargs) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=str(ROOT), text=True, check=True, **kwargs)


def main() -> int:
    if os.getenv("REFLEX_ENV", "sandbox").lower() == "production":
        print("refusing to break a production env", file=sys.stderr)
        return 2
    text = CATALOG.read_text(encoding="utf-8")
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True).strip()
    branch = subprocess.check_output(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=str(ROOT), text=True
    ).strip()
    if GOOD in text:
        CATALOG.write_text(text.replace(GOOD, BAD, 1), encoding="utf-8")
        run(["git", "add", "--", "target-system/catalog-svc/main.py"])
        staged = subprocess.run(
            ["git", "diff", "--cached", "--quiet", "--", "target-system/catalog-svc/main.py"],
            cwd=str(ROOT),
            check=False,
        )
        if staged.returncode != 0:
            run(
                [
                    "git",
                    "-c",
                    "user.name=reflex-demo",
                    "-c",
                    "user.email=reflex-demo@local",
                    "commit",
                    "-m",
                    "Adjust catalog product listing summary",
                ]
            )
        else:
            print("listing bug already committed; rebuilding catalog-svc")
    elif BAD not in text:
        print("catalog-svc/main.py does not contain the expected listing helper", file=sys.stderr)
        return 1
    else:
        print("listing bug already present; rebuilding catalog-svc")
    bug_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True).strip()
    STATE.write_text(
        json.dumps({"restore_sha": sha, "bug_sha": bug_sha, "branch": branch}, indent=2),
        encoding="utf-8",
    )
    if branch.lower() in {"main", "master"}:
        print("refusing to push a protected branch; stay on a demo branch", file=sys.stderr)
        return 2
    run(["git", "push", "-u", "origin", f"HEAD:refs/heads/{branch}"])
    run(["docker", "compose", "up", "-d", "--build", "catalog-svc"])
    print("catalog-svc rebuilt with the demo listing change")
    print(f"restore point {sha[:12]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
