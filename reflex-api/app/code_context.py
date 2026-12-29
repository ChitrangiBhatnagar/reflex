"""Gather logs, git history, and source for a blamed service — no spoiler text."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

_SERVICE_RELPATH = {
    "catalog-svc": "target-system/catalog-svc",
    "orders-svc": "target-system/orders-svc",
    "payments-svc": "target-system/payments-svc",
    "inventory-svc": "target-system/inventory-svc",
    "auth-svc": "target-system/auth-svc",
    "gateway": "target-system/gateway",
}

_SOURCE_FILES = ("main.py", "test_products.py")


def repo_root() -> Path:
    raw = os.getenv("REFLEX_REPO_ROOT", "").strip()
    if raw:
        return Path(raw)
    return Path(__file__).resolve().parents[2]


def service_relpath(service: str) -> str | None:
    return _SERVICE_RELPATH.get(service)


def _run_git(args: list[str], *, cwd: Path) -> str:
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(cwd),
            check=False,
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"(git unavailable: {exc})"
    out = (proc.stdout or "").strip()
    err = (proc.stderr or "").strip()
    if proc.returncode != 0 and not out:
        return err or f"(git exit {proc.returncode})"
    return out


def _container_logs(service: str, tail: int = 120) -> str:
    try:
        import docker  # type: ignore
    except Exception as exc:  # noqa: BLE001
        return f"(docker sdk unavailable: {exc})"
    try:
        client = docker.from_env()
        found = None
        for container in client.containers.list(all=True):
            labels = container.labels or {}
            if labels.get("com.docker.compose.service") == service:
                found = container
                break
            if service in (container.name or ""):
                found = container
        if found is None:
            return f"(no container for {service})"
        raw = found.logs(tail=tail, timestamps=True)
        text = raw.decode("utf-8", errors="replace") if isinstance(raw, (bytes, bytearray)) else str(raw)
        return text[-8000:]
    except Exception as exc:  # noqa: BLE001
        return f"(could not read logs: {type(exc).__name__})"


def gather_code_context(service: str) -> dict[str, Any]:
    """Return logs, recent commits, and source files. Does not name a root cause."""
    root = repo_root()
    rel = service_relpath(service) or f"target-system/{service}"
    service_dir = root / rel
    files: list[dict[str, str]] = []
    for name in _SOURCE_FILES:
        path = service_dir / name
        if path.is_file():
            files.append(
                {
                    "path": str(Path(rel) / name).replace("\\", "/"),
                    "content": path.read_text(encoding="utf-8")[:12000],
                }
            )
    log_path = rel.replace("\\", "/")
    commits = _run_git(
        ["log", "-8", "--format=%h %ad %s", "--date=short", "--", log_path],
        cwd=root,
    )
    recent_patch = _run_git(
        ["log", "-3", "-p", "--", str(Path(rel) / "main.py").replace("\\", "/")],
        cwd=root,
    )
    if len(recent_patch) > 12000:
        recent_patch = recent_patch[-12000:]
    return {
        "service": service,
        "repo_root": str(root),
        "logs": _container_logs(service),
        "commits": commits,
        "recent_patch": recent_patch,
        "files": files,
    }
