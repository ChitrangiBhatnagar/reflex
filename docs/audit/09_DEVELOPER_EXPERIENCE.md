# 09 — Developer experience and UI/UX

Perspective: a developer who found the GitHub repo and tried the local stack.

## Installation

README quickstart is `docker compose up --build`. That is the right shape. This machine already had the stack running. Fresh-clone time was **not** remeasured.

Friction:

- NVIDIA key optional; without it, LLM nodes fall back. Live Demo still showed “model unavailable” for a patch even though `.env` contains a non-empty `NVIDIA_API_KEY` (value not printed). The running API container may not have received the key, or the model call failed. **Unverified which.**
- GitHub PR needs token/`gh` inside the API container.
- Windows port 8000 conflict documented only in DEMO.md / override file.
- MCP install is a second step, correctly optional.

## README

Better than typical portfolio READMEs: states sandbox limits, demo script, auth, MCP. Still long, mixes recruiter and operator audiences, and claims phases 0–7 complete while code-fix and detection honesty remain open. `DEMO_STATUS.md` is an internal scratchpad, not user docs.

## First successful run (observed)

- Console loaded at `http://127.0.0.1:3000/demo`.
- Initial screenshot: header **Offline**, shop iframe “Loading products…”.
- Later: header **Live**.
- Demo showed a pending proposed PR with empty diff and blocked approve — honest failure UI.
- Timeline listed many historical events across incidents, newest mixed with older ones; hard to follow one investigation.
- `/system` heading rendered; topology boxes were **not visible** in the captured screenshot. API `/api/system/graph` returned healthy nodes. Cause unverified (layout/SVG vs load). Clicking System from Demo did not show boxes in that capture.
- Service detail drawer depends on `/api/system/services/{id}`, which the proxy **403s**.

## CLI / API

curl examples in README work in principle. Auth header required. No first-party CLI.

## Dashboard

Visual design is coherent (nav groups, Live badge, Demo stage). Workflow visibility is the product’s best UX idea. Problems: global event dump, stale approvals (7 pending), Reset likely broken via proxy, LLM vs Rules labels help.

## Can a new developer demo without the author?

**Partially.** Compose + README Game Day is documented. Honest caveats (chaos leakage, Reset 403, empty patches, DEMO_STATUS contradictions) will confuse a careful reviewer. DEMO.md still describes the chaos console path; Demo Break injects `bad_deploy`.

## Five-minute onboarding (recommended)

1. `docker compose up --build`  
2. Open `/demo`, confirm Live and products visible.  
3. Click Break (`bad_deploy`) **or** the catalog bug, not both.  
4. Read one incident timeline.  
5. Approve or Reject.  
6. Confirm shop recovery or honest failure.  
7. Open Memory only after explaining hash embeddings.

## Ideal journey

Install → healthy shop → one injected failure → incident with cited evidence → plan → approval if risky → verified recovery or explicit escalation → optional PR. No Memory Map required for first value.

## DX score drivers

Strengths: Compose, healthchecks, demo page, scoped proxy intent, DEMO.md.  
Weaknesses: proxy drift, stale DEMO_STATUS, uncommitted slice, Offline flash, no CLI, GitHub default branch may not match demo-ready.
