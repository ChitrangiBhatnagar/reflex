# 14 — Portfolio positioning

**Do not claim** production usage, users, MTTR improvements, or accuracy percentages that were not measured.

## Positioning

Reflex is a local, inspectable incident-response sandbox: inject or trigger a failure in a sample mesh, watch a gated investigation loop, and review evidence before any risky action.

## Title
**Reflex — Local incident investigation sandbox with human-gated remediation**

## One line
A Dockerized demo that breaks a sample shop, investigates with an explainable control loop, and requires approval before risky fixes.

## GitHub description
Local SRE Game Day sandbox: sample microservices, LangGraph investigation loop, approval gates, and an Ops Console. Not a production monitoring product.

## README structure
1. What it is / is not  
2. 5-minute demo  
3. Architecture diagram (honest: probes, not “Prometheus detects”)  
4. Safety model  
5. What is simulated  
6. Eval results (mocked vs live, labeled)  
7. Development  
8. Roadmap  

## Resume bullets — existing accomplishments only
Use these only if you can demo them:

- Built a Docker Compose sandbox with a sample microservice mesh, chaos injection, FastAPI control plane, and Next.js Ops Console for local incident demos.  
- Implemented a LangGraph workflow with conditional retries and `interrupt()`-based human approval, persisted incident events, and scoped API-key auth.  
- Added a deterministic evaluation harness with adversarial fixtures (tool failure, false success) that grades graph stages without an LLM judge.

## Resume bullets — future, after the work exists
- Removed injector spoilers from detection and published live diagnosis accuracy on N scripted faults.  
- Demonstrated a code-regression flow that proposes a tested patch and opens a pull request without auto-merge.

## LinkedIn
I built Reflex, a laptop demo of incident response: a sample shop, injectable failures, an investigation timeline, and approval gates. The repo is a sandbox for learning and demonstration, not a hosted SRE product.

## Case study structure
Problem → sandbox design → control loop → safety → what failed (chaos leakage, empty patches) → what I changed → eval method → limits.

## Architecture visualization
One diagram: mesh, injector, probes, graph, stores, UI. A second: approval sequence. Do not draw unused Prometheus as the detector.

## Three-minute demo script
1. Healthy shop.  
2. Break catalog or inject bad_deploy — pick one story.  
3. Timeline: detect, diagnose, plan.  
4. Approval.  
5. Recovery or honest failure.  
6. One sentence on limits.

## Five-minute technical walkthrough
`graph.py` → Warden interrupt → probe honesty → eval fixture false_success → what you would not trust in production.

## Screenshots
Demo stage, approval with diff/tests, incident timeline, system map, failing empty-patch state (shows fail-closed).

## Benchmark presentation
Table: scenario, detector inputs, predicted cause, action, recovered?, notes. Separate mocked vs live.

## Blog ideas
- Why my detector must not read the chaos API  
- Implementing LangGraph interrupt without auto-approve  
- Evaluating agents with false-success tools  

## Role-specific positioning

**AI engineering:** Emphasize graph, HITL, evals, fallbacks. Do not say “nine autonomous agents.”  
**Backend:** Emphasize FastAPI, auth, Postgres, Compose, tests.  
**AI product:** Emphasize Demo job-to-be-done and fail-closed patch UI.  
**TPM:** Emphasize scope cuts, phased safety fixes, honest roadmap.

## Existing vs future
Existing: sandbox loop, tests, console, MCP wrapper.  
Future: honest detection metrics, reliable PRs, live evals.
