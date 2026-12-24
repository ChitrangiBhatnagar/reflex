"""Keep proxy allowlist in sync with reflex-web/lib/proxyPolicy.ts (console paths only)."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
POLICY_TS = REPO_ROOT / "reflex-web" / "lib" / "proxyPolicy.ts"


def _load_allowed_exact_from_ts() -> set[str]:
    text = POLICY_TS.read_text(encoding="utf-8")
    block = re.search(r"ALLOWED_EXACT = new Set\(\[(.*?)\]\)", text, re.S)
    assert block, "ALLOWED_EXACT block not found in proxyPolicy.ts"
    return set(re.findall(r'"([^"]+)"', block.group(1)))


def test_proxy_blocks_arbitrary_upstream_paths() -> None:
    allowed_exact = _load_allowed_exact_from_ts()
    assert "api/incidents" in allowed_exact
    assert "health" not in allowed_exact
    assert "reachability" not in allowed_exact


def test_proxy_policy_strips_hop_by_hop_headers() -> None:
    text = POLICY_TS.read_text(encoding="utf-8")
    assert '"transfer-encoding"' in text
    assert "filterUpstreamResponseHeaders" in text
