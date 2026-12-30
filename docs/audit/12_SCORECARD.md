# 12 — Scorecard

Rubric: 0 absent · 1–2 conceptual · 3–4 basic with gaps · 5–6 functional limited · 7–8 strong with evidence · 9 exceptional · 10 independently validated.

**Evidence coverage:** high for backend/control loop/tests; medium for UI; low for performance.  
**Confidence in overall score:** medium-high.

Unassessable / unverified: CPU, memory, token cost, p95 latency, test coverage %, live Game Day pass this session, npm build this session.

## Category scores

| Category | Score | Evidence | Key weakness | Improvement | Realistic target |
|----------|------:|----------|--------------|-------------|-----------------:|
| Problem selection | 7 | Incident loop is real work | Solved only on toy mesh | Keep problem, shrink scope | 8 |
| Product clarity | 5 | README sandbox honesty | Brief vs repo vs DEMO_STATUS | One job story | 7 |
| Product knowledge demonstrated | 6 | Tiers, HITL, Game Days | Telemetry unused | Use real signals | 7 |
| Product thinking | 5 | Demo page, approval UX | Too many surfaces | Cut Memory/MCP from headline | 7 |
| Product depth | 5 | Lifecycle exists | Detection/RCA shallow | Honest RCA | 7 |
| User value | 5 | Local demo works | Not useful on real repos | Code-fix slice | 7 |
| Innovation | 5 | Eval false-success, interrupt | Crowded category | Inspectable sandbox | 6 |
| Differentiation | 4 | Local explainable Game Day | Easy to copy | Honesty + evals | 6 |
| Technical depth | 6 | Graph, auth, compose, tests | Demo shortcuts | Remove spoilers | 7 |
| CS fundamentals | 6 | State machine, z-score, queues-as-pubsub | Weak stats, no tracing | Real baselines | 7 |
| Code quality | 6 | Small modules, ruff in CI | Strategist blob, leaks | Split I/O | 7 |
| Code consistency | 5 | Shared event pattern | UI catch ignore; dirty tree | Align proxy/UI | 7 |
| Codebase organization | 7 | Clear folders | Uncommitted slice | Land or delete | 8 |
| Clean architecture | 5 | Layered enough | Agents own infra | Tool modules | 6 |
| System design | 6 | Compose + graph + stores | Start path bypasses detect | Detector service | 7 |
| Backend engineering | 6 | FastAPI async, scopes | Sync LLM/git | Isolate blocking | 7 |
| API design | 6 | REST + WS | Loose dict bodies | Pydantic bodies | 7 |
| Database engineering | 5 | Schema + ORM | No migrations | Alembic | 6 |
| AI engineering | 5 | JSON LLM + fallbacks | No tool loop, offline eval | Diagnose with tools | 7 |
| Multi-agent engineering | 4 | Nine nodes | Not independent agents | Rename/merge | 6 |
| LangGraph implementation | 6 | Cycles + interrupt | Checkpointer fallback silent | Fail loud if PG saver missing | 7 |
| Context engineering | 4 | Truncation, similar incidents | Prompt dumps, hash memory | Tool results not spoilers | 6 |
| SRE knowledge | 5 | Lifecycle, tiers | Spoiler detection | SLIs from traffic | 7 |
| Chaos engineering | 5 | Real fault hooks | No steady-state abort | Probes + halt | 6 |
| Observability | 3 | OTel/Prom present | Agents ignore them | Query Prom or drop claim | 6 |
| Error handling | 5 | Graph fail + LLM fallback | Broad except, UI ignore | Surface errors | 6 |
| Reliability | 4 | Healthchecks, approval recovery | In-process tasks, races | Durable worker | 6 |
| Scalability | 3 | Fine for laptop | Single process | Not needed yet | 4 |
| Performance | 4 | Unmeasured; sequential probes | Unverified | Measure | 5 |
| Cost efficiency | 4 | Fallback without key | No budgets | Token logs | 5 |
| Security engineering practices | 5 | Auth, scopes, WS tokens | docker.sock, default admin key | Least privilege | 7 |
| Testing | 6 | 59 unit/graph passes | No live e2e in pytest | Live smoke in CI optional | 7 |
| AI evaluation | 6 | 10 fixtures, deterministic judges | Offline + MockMesh | Live eval track | 7 |
| CI/CD | 6 | GH Actions | eval_suite excluded; dirty ruff | Include lint of new tests | 7 |
| Deployment readiness | 4 | Compose + Vercel UI | Backend local | Document host limits | 5 |
| Maintainability | 5 | Readable | Dirty tree, stale docs | Land slice | 7 |
| Developer experience | 5 | Compose quickstart | Proxy 403, key confusion | Fix DX P0s | 7 |
| UI/UX | 5 | Demo stage | Timeline soup, system map capture empty | Incident-scoped timeline | 7 |
| Documentation | 6 | README, DEMO, PLANNING | Contradictions | Single source of truth | 8 |
| GitHub presentation | 5 | Public repo | 0 stars; main behind demo | Align default branch | 6 |
| Demo quality | 5 | Live console observed | Empty patch, 7 stale approvals | Scripted honest demo | 7 |
| Real-world applicability | 3 | Patterns transfer | No customer env | Adapters later | 5 |
| Production readiness | 2 | Local sandbox | Unsafe for shared hosts | Stay local | 3 |
| Recruiter appeal | 6 | Memorable stack | Claim risk | Honest positioning | 8 |
| Interview defensibility | 5 | Real mechanisms | Easy gotchas | Candidate prep | 8 |
| Portfolio value | 6 | Full loop visible | Overclaim risk | Case study | 8 |

## Weighted overall (current)

Mapping avoids double-counting by averaging the listed categories inside each group.

| Group | Weight | Categories averaged | Group score | Weighted |
|-------|-------:|---------------------|------------:|---------:|
| Product thinking and user value | 15% | problem, clarity, knowledge, thinking, depth, user value, innovation, differentiation, real-world | 5.00 | 7.50 |
| Code quality and maintainability | 20% | quality, consistency, organization, clean arch, maintainability, error handling | 5.67 | 11.33 |
| Architecture and system design | 15% | system design, backend, API, DB, scalability, reliability | 5.00 | 7.50 |
| AI and agent engineering | 15% | AI eng, multi-agent, LangGraph, context | 4.75 | 7.13 |
| SRE and reliability engineering | 10% | SRE, chaos, observability, production readiness | 3.75 | 3.75 |
| Testing and evaluation | 10% | testing, AI eval, CI/CD | 6.00 | 6.00 |
| DX and documentation | 5% | DX, UI, docs, GitHub, demo | 5.20 | 2.60 |
| Recruiter and portfolio readiness | 10% | recruiter, interview, portfolio | 5.67 | 5.67 |
| **Total** | 100% | | | **51.5 → 51** |

## Separate scores (current vs projected)

| Lens | Current | Projected after roadmap |
|------|--------:|------------------------:|
| Implementation | 5.2 / 10 | 7.2 |
| Engineering maturity | 5.5 / 10 | 7.0 |
| Product maturity | 4.5 / 10 | 6.5 |
| Production readiness | 2 / 10 | 3 / 10 (still a sandbox) |
| Portfolio readiness | 6 / 10 | 8 / 10 |
| Recruiter attractiveness | 6 / 10 | 8 / 10 |
| Potential after improvements | — | 7.2 / 10 overall-equivalent |

Projected numbers are planning targets, not measured outcomes.
