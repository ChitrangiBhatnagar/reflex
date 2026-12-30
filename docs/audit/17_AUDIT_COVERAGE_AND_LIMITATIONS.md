# 17 — Audit coverage and limitations

## Checklist

| Phase | Status |
|-------|--------|
| 0 Discovery | Done |
| 1 What Reflex is | Done |
| 2 Product | Done |
| 3 Code quality | Done |
| 4 Architecture | Done |
| 5 AI/agents | Done |
| 6 SRE/chaos | Done |
| 7 Production readiness | Done |
| 8 Testing/eval | Done |
| 9 DX/UI | Done |
| 10 Competitive | Done (vendor docs; marketing metrics not adopted) |
| 11 Recruiter | Done |
| 12 Scoring | Done |
| 13 Roadmap | Done |
| 14 Portfolio | Done |
| 15 Interview | Done |
| Docs written | Done |

## Observed / tested / inferred / unverified

**Tested:** pytest unit/graph; eval_suite; ruff; compose ps; API health; incidents list; proxy allow/deny; shop-api products; browser Demo and System pages.

**Observed in code:** all P0 findings cited in other docs.

**Inferred:** overlapping incidents can race; API container may lack NVIDIA key (Demo said model unavailable while host `.env` key is non-empty).

**Unverified:** fresh `docker compose up --build` duration; `scripts/demo_check.sh`; live chaos inject during this audit; npm build this session; CPU/RAM/tokens/latency; coverage %; GitHub Actions latest run; MCP client session; Vercel demo site behavior; whether System map empty screenshot was a timing/CSS issue.

## Failed or blocked verification

| Attempt | Result |
|---------|--------|
| `graphify explain "incident investigation workflow"` | Failed: WSL/network timeout |
| First pytest using relative `.venv` path from wrong cwd | Failed; rerun with absolute venv Python succeeded |
| `GET /shop-api/api/products` | 404 because shop client uses `/shop-api/products`; retried correctly → 200 |
| Browser click Catalog | Stale ref after navigation; System page capture showed no boxes |
| Live chaos / demo_check | Intentionally not run (mutating) |
| Read `.env` / `.github_token` values | Intentionally not done |

## Limits

- Working tree is dirty; audit describes **working tree + running containers**, which may differ from GitHub `main`.
- Prior `docs/AUDIT.md` (2026-12-17) is historical; some of its findings were later fixed (auth defaults, timeout auto-approve, tutor-on-reject).
- Competitive section uses public docs as of search date; products change.
- No claim about candidate identity or authorship.

## Secrets

No secret values are included in these documents. Default sandbox key name appears because it is already in Compose/README as a local default.
