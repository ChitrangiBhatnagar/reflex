"""Apply a unified diff in a sandbox copy and run service tests. Never invent a passing result."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from app.code_context import repo_root, service_relpath

_ALLOWED_PREFIX = "target-system/"


def _assert_safe_path(rel: str) -> str:
    cleaned = rel.replace("\\", "/").lstrip("./")
    if cleaned.startswith("/") or ".." in Path(cleaned).parts:
        raise ValueError(f"refusing path {rel!r}")
    if not cleaned.startswith(_ALLOWED_PREFIX):
        raise ValueError(f"patches are limited to {_ALLOWED_PREFIX}: {rel}")
    return cleaned


def parse_diff_paths(diff: str) -> list[str]:
    paths: list[str] = []
    for line in (diff or "").splitlines():
        if line.startswith("+++ b/"):
            paths.append(_assert_safe_path(line[6:].strip()))
        elif line.startswith("+++ ") and not line.startswith("+++ /dev/null"):
            token = line[4:].strip()
            if token.startswith("b/"):
                token = token[2:]
            paths.append(_assert_safe_path(token))
    return list(dict.fromkeys(paths))


def diff_from_replacements(replacements: list[dict[str, Any]]) -> str:
    """Build an applyable unified diff from exact file replacements. Does not invent edits."""
    if not replacements:
        raise ValueError("no replacements")
    root = repo_root()
    tmp = Path(tempfile.mkdtemp(prefix="reflex-repl-"))
    try:
        subprocess.run(["git", "init", "-q"], cwd=str(tmp), check=True, capture_output=True)
        subprocess.run(
            ["git", "config", "core.fileMode", "false"],
            cwd=str(tmp),
            check=False,
            capture_output=True,
        )
        paths: list[str] = []
        for item in replacements:
            rel = _assert_safe_path(str(item.get("path") or ""))
            old = str(item.get("old") or item.get("search") or "")
            new = str(item.get("new") or item.get("replace") or "")
            if not old:
                raise ValueError(f"replacement for {rel} is missing old/search text")
            src = root / rel
            if not src.is_file():
                raise ValueError(f"missing file {rel}")
            text = src.read_text(encoding="utf-8")
            if old not in text:
                raise ValueError(f"search text not found in {rel}")
            dest = tmp / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
            paths.append(rel)
        subprocess.run(["git", "add", "-A"], cwd=str(tmp), check=True, capture_output=True)
        subprocess.run(
            ["git", "-c", "user.name=reflex", "-c", "user.email=reflex@local", "commit", "-qm", "seed"],
            cwd=str(tmp),
            check=True,
            capture_output=True,
        )
        for item in replacements:
            rel = _assert_safe_path(str(item.get("path") or ""))
            old = str(item.get("old") or item.get("search") or "")
            new = str(item.get("new") or item.get("replace") or "")
            dest = tmp / rel
            dest.write_text(dest.read_text(encoding="utf-8").replace(old, new, 1), encoding="utf-8")
        proc = subprocess.run(
            ["git", "diff", "--", *paths],
            cwd=str(tmp),
            capture_output=True,
            text=True,
            check=True,
        )
        diff = proc.stdout or ""
        if not diff.strip():
            raise ValueError("replacements produced an empty diff")
        return diff
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def apply_unified_diff(diff: str, *, dest: Path) -> None:
    if not (diff or "").strip():
        raise ValueError("empty diff")
    parse_diff_paths(diff)
    proc = subprocess.run(
        [
            "git",
            "-c",
            "core.fileMode=false",
            "apply",
            "--ignore-whitespace",
            "--whitespace=nowarn",
            "-p1",
        ],
        cwd=str(dest),
        input=diff,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "git apply failed").strip())


def run_service_tests(service: str, *, worktree: Path) -> dict[str, Any]:
    rel = service_relpath(service)
    if not rel:
        return {"ok": False, "stdout": "", "stderr": f"unknown service {service}"}
    test_file = worktree / rel / "test_products.py"
    if not test_file.is_file():
        return {"ok": False, "stdout": "", "stderr": f"no tests at {test_file}"}
    env = os.environ.copy()
    service_dir = str(worktree / rel)
    common_dir = str(worktree / "target-system")
    env["PYTHONPATH"] = os.pathsep.join([service_dir, common_dir, env.get("PYTHONPATH", "")])
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(
        ["python", "-m", "pytest", str(test_file), "-q", "--tb=short"],
        cwd=str(worktree),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        env=env,
    )
    stdout = (proc.stdout or "")[-4000:]
    stderr = (proc.stderr or "")[-4000:]
    return {
        "ok": proc.returncode == 0,
        "returncode": proc.returncode,
        "stdout": stdout,
        "stderr": stderr,
    }


def evaluate_patch(service: str, diff: str) -> dict[str, Any]:
    """Copy the repo files we need, apply `diff`, run tests. Reports real pytest output."""
    root = repo_root()
    rel = service_relpath(service)
    if not rel:
        return {"ok": False, "error": f"unknown service {service}", "diff": diff}
    try:
        paths = parse_diff_paths(diff)
    except ValueError as exc:
        return {"ok": False, "error": str(exc), "diff": diff}

    tmp = Path(tempfile.mkdtemp(prefix="reflex-patch-"))
    try:
        dest_svc = tmp / rel
        dest_svc.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(root / rel, dest_svc, dirs_exist_ok=True)
        common_src = root / "target-system" / "common"
        if common_src.is_dir():
            shutil.copytree(common_src, tmp / "target-system" / "common", dirs_exist_ok=True)
        subprocess.run(["git", "init", "-q"], cwd=str(tmp), check=False, capture_output=True)
        subprocess.run(
            ["git", "config", "core.fileMode", "false"],
            cwd=str(tmp),
            check=False,
            capture_output=True,
        )
        subprocess.run(["git", "add", "-A"], cwd=str(tmp), check=False, capture_output=True)
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=reflex",
                "-c",
                "user.email=reflex@local",
                "commit",
                "-qm",
                "seed",
            ],
            cwd=str(tmp),
            check=False,
            capture_output=True,
        )
        try:
            apply_unified_diff(diff, dest=tmp)
        except Exception as exc:  # noqa: BLE001
            return {
                "ok": False,
                "error": f"apply failed: {exc}",
                "diff": diff,
                "paths": paths,
            }
        test = run_service_tests(service, worktree=tmp)
        return {
            "ok": bool(test.get("ok")),
            "diff": diff,
            "paths": paths,
            "test": test,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
