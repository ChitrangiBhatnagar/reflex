# 15 — Interview preparation

Answers reflect **current code**, including weaknesses. If you later fix an issue, update the answer.

## 25 questions and evidence-based answers

1. **What does Reflex do?** Local sandbox Game Day + investigation loop. Not production SRE.  
2. **Why LangGraph?** Conditionals, retry cycle, `interrupt()` + checkpointer. A plain pipeline could run nodes, but pause/resume is the reason.  
3. **Are there nine agents?** Nine node functions. Most are deterministic. LLM is optional JSON on three nodes plus patch generation.  
4. **How does approval work?** Warden computes policy tier; ≥2 calls `interrupt()`; API `Command(resume=)`; non-`approved` rejects.  
5. **Can Tier 2 auto-approve?** Current code rejects on timeout (`grace.py`). Tests cover this.  
6. **How is risk tier chosen?** `ACTION_RISK_TIERS` via `plan_validation`; LLM `risk_tier` ignored.  
7. **How does Sentinel detect?** Rolling z-score, health, HTTP traffic — and currently chaos status boosts. Admit this.  
8. **Does it use Prometheus?** Services export OTel; Prometheus scrapes the collector. Agents do not query Prometheus.  
9. **How does Pathologist cite evidence?** Heuristic metrics/HTTP; LLM asked to cite; empty evidence falls back. Chaos faults can appear in heuristic evidence.  
10. **What if the LLM is down?** `chat_json` returns fallback and `_llm_meta.source=fallback`.  
11. **How does Medic remediate?** kill_query SQL, Redis flush, chaos-engine restart/rollback, simulated failover, optional PR.  
12. **Is rollback real?** It clears chaos faults.  
13. **How does Auditor verify?** Re-probe; code-patch path currently treats PR URL as resolved. Admit this.  
14. **How does memory work?** Qdrant upsert; default embeddings are SHA-derived hash vectors.  
15. **How does Tutor learn?** Increment success/failure counts; Laplace score in planner. Not a bandit.  
16. **What do evals prove?** Graph + heuristics on MockMesh with LLM offline. 10/10 stage pass ≠ live accuracy. Outcome achievement was 60% on the last report.  
17. **What happens on reject?** Graph routes to Archivist; Tutor skips learning.  
18. **What if two incidents run?** No global lock; overlapping graphs possible.  
19. **How is the UI authenticated?** Browser talks to Next proxy; proxy adds API key; WS uses short-lived HMAC token.  
20. **Proxy bug?** Allow-list omitted `/api/system/services/*` and `/api/chaos/clear`; live 403 observed.  
21. **Security of docker.sock?** chaos-engine and reflex-api mount it. Too broad for a code-processing tool.  
22. **How would you add a real app?** Adapters for topology, probes, logs, deploy; keep policy/HITL. Not implemented.  
23. **Biggest bug?** Detection reading the injector.  
24. **What would you cut?** Agent marketing, unused telemetry claims, Memory Map, simulated failover.  
25. **What next?** Honest probes + one catalog bug → tested PR, measured live.

## Questions you must answer personally
- Walk through one live incident ID from your database.  
- Show Warden interrupt in code and UI.  
- Show a test that would fail if timeout auto-approved.  
- Explain eval_suite vs live mesh.  
- Explain every P0 in the executive summary.

## Decisions to defend
- Sandbox instead of real cluster (safety).  
- Warden without LLM (auditability).  
- Deterministic eval judges.  
- API keys + proxy.  
- Why Qdrant exists if embeddings are hashes (weak defense unless you switch embeddings).  
- Why Prometheus is in Compose if unused (weak defense).
