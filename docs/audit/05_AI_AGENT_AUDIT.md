# 05 — AI and multi-agent engineering audit

## Verdict

Nine named nodes exist. They are **not** nine independently meaningful agents. The system is a **deterministic LangGraph workflow with optional JSON LLM calls** and heuristic fallbacks. LangGraph is used for real control flow: conditionals, retry cycle, and `interrupt()`. That is worthwhile. Calling it a multi-agent society is not.

Eval suite forces `LLM_PROVIDER=offline` (`harness.py` 149–156). Passing evals therefore measure heuristics + graph contracts, not model quality.

## Agent responsibility matrix

| Node | LLM? | Tools / I/O | Decision type | Maturity |
|------|------|-------------|---------------|----------|
| Sentinel | No | `probe_mesh_signals` | Threshold rules | Partial; chaos leak |
| Correlator | Optional JSON | Topology dict in prompt | LLM may set `incident_formed`; signals passed through unchanged | Thin |
| Pathologist | Optional JSON | Qdrant similar, optional code context | Heuristic RCA; LLM if evidence non-empty | Partial |
| Strategist | Optional JSON + patch LLM | effectiveness table, `evaluate_patch` | Signature playbooks; LLM plan normalized | Partial |
| Warden | No | interrupt, approvals table | Policy | Strongest “agent” |
| Medic | No | SQL, Redis, chaos-engine, GitHub | Dispatcher | Partial; simulated failover |
| Auditor | No | same probes as Sentinel | Threshold re-check; PR URL shortcut | Partial |
| Archivist | No | Postgres + Qdrant upsert | Persistence | Works; hash embeddings |
| Tutor | No | effectiveness counters | Frequency update | Simple, honest if README says so |

### Per-node notes

**Sentinel** — Purpose matches PLANNING (no LLM). Inputs: seeded signals + probes. Output: `raw_signals`. Failure: probe exceptions become `ok=False`. Necessity: yes, as a function.

**Correlator** — Prompt asks for grouping; implementation sets `correlated = raw` always (line 41). Topology is prompt text, not a graph algorithm. If LLM says `incident_formed=false`, path goes to Archivist. Fallback forms an incident if any service is present.

**Pathologist** — Best LLM use: diagnosis narrative. HTTP errors override signature to `*_http_error` (lines 134–139). Without HTTP errors, chaos fault type becomes the signature (`payments_svc_latency`). Similar incidents appended as evidence. No trace query tools. Live Demo events showed Pathologist citing `malformed_response` chaos faults.

**Strategist** — Playbooks in `pick_plan_for_signature` do the real work. LLM can replace the plan after `normalize_plan_steps`. HTTP signatures force `apply_code_patch`. Patch loop retries twice. Live Demo showed `No patch generated (model unavailable)` and `apply failed: empty diff`.

**Warden** — Not an LLM. Correct. Resume re-enters the node; writes after interrupt are guarded with `already_waiting`.

**Medic** — Executes. Does not plan. Failover simulated. Code patch requires `patch_ok` and `test.ok`.

**Auditor** — Same leaky probes. Code-patch success = PR URL.

**Archivist** — Best-effort Qdrant; failure recorded, incident still finalized.

**Tutor** — Updates first plan action only. Skips reject / no execution.

## Critical questions

**Do nine independently meaningful agents exist?** No. Files exist. Independence does not.

**Decisions or predefined functions?** Mostly predefined functions. LLM can rewrite correlator/pathologist/strategist JSON when a key is present.

**Genuinely agentic?** Weakly. There is a loop, tools, and HITL. There is no planner that chooses tools dynamically, no parallel hypothesis search, no tool-using diagnose loop.

**Why nine?** PLANNING.md required nine names. Several should be functions: Sentinel, Warden, Medic, Auditor, Archivist, Tutor.

**Fewer agents?** Yes. Recommended: Detector (Sentinel+Correlator), Diagnoser (Pathologist), Controller (Strategist+Warden+Medic+Auditor), Recorder (Archivist+Tutor).

**Where LLM helps:** diagnosis text, patch synthesis, correlating messy multi-signal incidents. **Where it does not:** tier policy, execution, verification thresholds, counting successes.

**LangGraph effective?** Yes for interrupt, retry, and explicit routing. The graph is not unnecessarily large; the **naming** is.

**AI engineering depth:** Moderate. Structured JSON, fallbacks, provenance `_llm_meta` on events, eval harness. Weak context windows (signals dumped into prompts), no tool-calling loop, no token accounting, no live model eval.

## Cross-cutting AI topics

| Topic | Finding |
|-------|---------|
| Graph construction | Clear `build_graph` |
| Conditional routing | Correlator, Warden, Auditor |
| Shared state | `ReflexState` TypedDict |
| Structured outputs | JSON parse + regex extract; OpenAI `json_object` only on OpenAI path |
| Tool calling | No model tool-calling API; Python calls tools |
| Coordination | Shared state only |
| Context | Truncation (`signals[:15]`, logs 4000 chars) |
| Prompts | Short, generic |
| Memory | Qdrant; default deterministic hash vectors |
| Checkpointing | Postgres preferred |
| HITL | Real interrupt |
| Grounding | Pathologist requires non-empty evidence else fallback |
| Hallucination | Fallbacks help; live events still showed chaos-spoiler diagnoses |
| Model | Default `nvidia/nemotron-3.5-lightning-30b-a3b` |
| Cost/latency | Unmeasured in repo; sequential LLM calls per incident |
| Eval | Deterministic, offline, MockMesh |
| Reproducibility | Heuristic path is reproducible; live LLM path is not evaluated |

## Simplest architecture that keeps intelligence

1. Deterministic detect + correlate.  
2. One diagnose LLM with tools: traffic, logs, source, similar incidents.  
3. Deterministic planner + policy.  
4. LLM only for code patches.  
5. Deterministic verify.  
6. Record outcomes.

Keep LangGraph if interrupt/retry remain. Drop unused agent personas from the product story.
