"""Push a fix branch and open a GitHub PR. Never push main or merge."""

from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from app.code_context import repo_root
from app.code_patch import apply_unified_diff, parse_diff_paths

logger = logging.getLogger(__name__)

_PROTECTED = frozenset({"main", "master"})


def _github_token() -> str:
    token = (
        os.getenv("GH_TOKEN")
        or os.getenv("GITHUB_TOKEN")
        or os.getenv("GITHUB_PAT")
        or ""
    ).strip()
    if token:
        return token
    path = os.getenv("GH_TOKEN_FILE", "/run/github_token")
    try:
        return Path(path).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _git(args: list[str], *, cwd: str, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        env=env,
    )


def current_branch(cwd: str) -> str:
    proc = _git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=cwd)
    return (proc.stdout or "").strip() or "HEAD"


def github_owner_repo(cwd: str) -> tuple[str, str]:
    override = os.getenv("GITHUB_REPOSITORY", "").strip()
    if override and "/" in override:
        owner, name = override.split("/", 1)
        return owner, name
    proc = _git(["remote", "get-url", "origin"], cwd=cwd)
    url = (proc.stdout or "").strip()
    if url.endswith(".git"):
        url = url[:-4]
    if url.startswith("git@"):
        path = url.split(":", 1)[-1]
        owner, name = path.split("/", 1)
        return owner, name
    parsed = urlparse(url)
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) < 2:
        raise RuntimeError("cannot parse origin remote")
    return parts[-2], parts[-1]


def _gh(args: list[str], *, cwd: str, token: str = "") -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["GH_PROMPT_DISABLED"] = "1"
    if token:
        env["GH_TOKEN"] = token
        env["GITHUB_TOKEN"] = token
    return subprocess.run(
        ["gh", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        env=env,
    )


def _push_fix_branch(cwd: str, branch: str, token: str) -> None:
    if branch in _PROTECTED:
        raise RuntimeError(f"refusing to push protected branch {branch}")
    if shutil.which("gh"):
        _gh(["auth", "setup-git"], cwd=cwd, token=token)
        extra_env = {"GH_TOKEN": token, "GITHUB_TOKEN": token} if token else None
        proc = _git(
            ["push", "-u", "origin", f"HEAD:refs/heads/{branch}"],
            cwd=cwd,
            extra_env=extra_env,
        )
        if proc.returncode == 0:
            return
        err = (proc.stderr or proc.stdout or "git push failed").strip()
        raise RuntimeError(re.sub(r"bearer\s+\S+", "bearer [redacted]", err, flags=re.I))
    if not token:
        raise RuntimeError("no GitHub credentials")
    header = f"AUTHORIZATION: bearer {token}"
    proc = _git(
        ["-c", f"http.extraHeader={header}", "push", "-u", "origin", f"HEAD:refs/heads/{branch}"],
        cwd=cwd,
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "git push failed").strip()
        err = re.sub(r"bearer\s+\S+", "bearer [redacted]", err, flags=re.I)
        raise RuntimeError(err)


def _create_pull_request(
    *,
    owner: str,
    repo: str,
    head: str,
    base: str,
    title: str,
    body: str,
    token: str,
) -> dict[str, Any]:
    if head in _PROTECTED:
        raise RuntimeError("refusing to open a PR from a protected branch")
    if shutil.which("gh"):
        proc = _gh(
            [
                "pr",
                "create",
                "--head",
                head,
                "--base",
                base,
                "--title",
                title,
                "--body",
                body,
            ],
            cwd=str(repo_root()),
            token=token,
        )
        if proc.returncode != 0:
            raise RuntimeError("github PR create failed")
        url = (proc.stdout or "").strip().splitlines()[-1] if proc.stdout else ""
        return {"pr_url": url, "head": head, "base": base}
    if not token:
        raise RuntimeError("no GitHub credentials")
    api = os.getenv("GITHUB_API_URL", "https://api.github.com").rstrip("/")
    with httpx.Client(timeout=30.0) as client:
        r = client.post(
            f"{api}/repos/{owner}/{repo}/pulls",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            json={
                "title": title,
                "head": head,
                "base": base,
                "body": body,
                "draft": False,
            },
        )
    if r.status_code >= 400:
        raise RuntimeError(f"github PR create failed ({r.status_code})")
    data = r.json()
    return {
        "pr_url": data.get("html_url"),
        "pr_number": data.get("number"),
        "head": head,
        "base": data.get("base", {}).get("ref") or base,
    }


def open_fix_pr(
    *,
    incident_id: str,
    service: str,
    diff: str,
    test: dict[str, Any] | None,
    branch: str,
    title: str | None = None,
    body: str | None = None,
) -> dict[str, Any]:
    if not (test or {}).get("ok"):
        return {"ok": False, "error": "refusing to open a PR for a patch that failed tests"}
    if branch in _PROTECTED:
        return {"ok": False, "error": "refusing to push a protected branch"}

    token = _github_token()
    if not token and not shutil.which("gh"):
        return {"ok": False, "error": "GitHub CLI or GH_TOKEN is required"}

    root = str(repo_root())
    _git(["config", "--global", "--add", "safe.directory", root], cwd=root)
    base = current_branch(root)
    try:
        parse_diff_paths(diff)
        paths = parse_diff_paths(diff)
        checkout = _git(["checkout", "-B", branch], cwd=root)
        if checkout.returncode != 0:
            raise RuntimeError((checkout.stderr or checkout.stdout).strip())
        apply_unified_diff(diff, dest=repo_root())
        add = _git(["add", "--", *paths], cwd=root)
        if add.returncode != 0:
            raise RuntimeError((add.stderr or add.stdout).strip())
        commit = _git(
            [
                "-c",
                "user.name=reflex-medic",
                "-c",
                "user.email=reflex-medic@users.noreply.github.com",
                "commit",
                "-m",
                f"Fix {service} HTTP errors (incident {incident_id[:8]})",
            ],
            cwd=root,
        )
        if commit.returncode != 0:
            raise RuntimeError((commit.stderr or commit.stdout).strip())
        _push_fix_branch(root, branch, token)
        owner, repo = github_owner_repo(root)
        pr = _create_pull_request(
            owner=owner,
            repo=repo,
            head=branch,
            base=base,
            title=title or f"Fix {service} HTTP errors",
            body=body
            or (
                f"Opened by Reflex Medic for incident `{incident_id}`.\n\n"
                f"Service: `{service}`\n"
                "Tests were run on the proposed patch before this PR.\n"
                "This PR is not merged automatically."
            ),
            token=token,
        )
        _git(["checkout", base], cwd=root)
        return {"ok": True, "branch": branch, **pr, "base": base, "paths": paths}
    except Exception as exc:  # noqa: BLE001
        logger.warning("open_fix_pr failed: %s", type(exc).__name__)
        _git(["checkout", base], cwd=root)
        return {"ok": False, "error": str(exc), "branch": branch}
