# 11 — Recruiter and hiring manager evaluation

This evaluates the **repository as a flagship project artifact**. It does not prove who wrote the code.

## Role relevance

| Role | Score /10 | Demonstrated | Missing | Talking points | Concerns | To raise appeal |
|------|----------:|--------------|---------|----------------|----------|-----------------|
| AI Engineer | 6 | LLM JSON, fallbacks, eval harness | Tool-using agents, live model evals | Graph + evals | Offline evals sold as AI | Live diagnosis eval |
| Agentic AI Engineer | 5 | LangGraph interrupt, cycles | Autonomy, tools, planning | HITL | Nine names vs pipeline | Honest architecture story |
| ML Engineer | 3 | Hash embeddings, counts | Training, metrics, data | Weak fit | Not an ML system | Don’t position as ML |
| Python Backend | 7 | FastAPI, SQLAlchemy, auth, tests | Migrations, pagination | Safety fixes | Chaos leak | Clean detection PR |
| Software Engineer | 6 | Full stack demo | Product focus | End-to-end | Scope sprawl | One polished path |
| Platform Engineer | 6 | Compose, healthchecks | K8s, IaC depth | 14-service sandbox | docker.sock | Hardening |
| DevOps | 5 | Compose, CI | CD, envs, secrets rotation | CI ruff/pytest/build | Local only | Real CD story |
| SRE | 5 | Incident lifecycle, chaos | Honest SLIs, telemetry | Game Day | Spoiler detection | Honest probes |
| AI Product Engineer | 6 | Demo UX, approvals | ICP, metrics | `/demo` | Unfinished code-fix | Ship one job |
| Technical PM | 4 | PLANNING, phased delivery | User research | Scope narrative | Claims vs code | Rewrite README |
| AI Solutions Engineer | 5 | MCP + sandbox | Customer integration | MCP tools | Thin wrapper | Adapter demo |
| Founding Engineer | 5 | Breadth, shipping impulse | Focus, reliability | Built a lot | Too many surfaces | Cut scope |

## Hiring stages

### 30-second recruiter review
Understandable: SRE + AI + Docker + dashboard.  
Attracts: live demo, nine agents, GitHub.  
Confuses: MCP, shop, chaos, Qdrant all at once; GitHub stars 0.  
Further consideration: **yes**, if the README’s first screen stays honest and a demo video exists.

### 5-minute hiring manager review
Ownership signals: phased safety fixes, tests for previous audit bugs, demo scripts.  
Differentiator: LangGraph interrupt + eval harness is rarer than a chatbot.  
Superficial: Memory Map, unused Prometheus, agent count.  
Must validate: live detection without chaos status; live PR; whether candidate can explain fallbacks.

### 30-minute senior engineer review
Challenges: chaos oracle, inject starts incident, unused telemetry, simulated failover, hash “memory,” evals offline.  
Maturity: plan validation, timeout reject, 409 approvals, proxy allow-list intent, false-success eval.  
Doubt: if candidate claims production SRE or true multi-agent.  
Memorable: if they show a failed empty patch being blocked, and a successful honest recovery.

## Direct answers

| Question | Answer |
|----------|--------|
| Tutorial project? | No. Broader than a tutorial. Still a guided PLANNING.md build. |
| Overengineered? | Yes, relative to the working demo. |
| Original thinking? | Moderate: sandbox body + gated loop + eval fixtures. |
| Engineering ownership? | Repo shows iteration after audit; personal ownership unverified. |
| Product ownership? | Partial; demo-first, ICP unclear. |
| Ability to ship? | Yes, a local stack ships. |
| Complexity justified? | Graph + HITL yes; nine agents + unused telemetry no. |
| Shortlist on this project alone? | **Maybe.** |
| Maybe → strong yes | Honest detection, one code-fix demo 3×, live eval numbers, README that matches code, candidate defends gaps. |

Candidate must personally demo the stack and explain every P0 finding in this audit.
