# 04 — Architecture audit

Architecture was reverse-engineered from code and the running Compose stack.

## 1. Current system architecture

```mermaid
flowchart LR
  Browser[Ops Console Next.js :3000]
  Proxy["/api/reflex proxy"]
  ShopProxy["/shop-api proxy"]
  API[reflex-api FastAPI :8080]
  Graph[LangGraph 9 nodes]
  PG[(Postgres)]
  RD[(Redis pub/sub)]
  QD[(Qdrant)]
  Mesh[target-system mesh]
  Chaos[chaos-engine]
  OTEL[OTel collector]
  Prom[Prometheus]
  MCP[reflex-mcp]

  Browser --> Proxy --> API
  Browser --> ShopProxy --> Mesh
  MCP --> API
  API --> Graph
  Graph --> PG
  Graph --> QD
  API --> RD
  API --> Mesh
  API --> Chaos
  Chaos --> Mesh
  Mesh --> OTEL --> Prom
```

Prometheus is not on the agent path.

## 2. End-to-end execution flow

```mermaid
sequenceDiagram
  participant U as User
  participant C as Chaos API
  participant E as chaos-engine
  participant G as LangGraph
  participant M as Mesh
  U->>C: POST /api/chaos/inject
  C->>E: inject scenario
  C->>G: start_incident_graph after 1s
  G->>M: Sentinel probes health/chaos/traffic
  G->>G: correlator pathologist strategist warden
  alt Tier 2/3
    G-->>U: interrupt awaiting_approval
    U->>G: approve or reject
  end
  G->>M: Medic actions
  G->>M: Auditor re-probe
  G->>G: retry strategist or archive
```

## 3. Agent communication

Nodes do not message each other. They share `ReflexState` and write Postgres `agent_events`. Redis fans events to WebSocket clients.

```mermaid
flowchart TD
  S[sentinel] --> C[correlator]
  C -->|incident_formed| P[pathologist]
  C -->|no incident| A[archivist]
  P --> ST[strategist]
  ST --> W[warden]
  W -->|rejected| A
  W -->|approved or auto| MD[medic]
  MD --> AU[auditor]
  AU -->|resolved or exhausted| A
  AU -->|retry| ST
  A --> T[tutor]
```

## 4. Data flow

Signals: HTTP probes → graph state → optional `signals` rows at incident create.  
Decisions: `agent_events`.  
Plans: `actions` + `approvals`.  
Learning: `action_effectiveness`.  
Memory: Qdrant `incident_memory`.  
Live UI: Redis channel `reflex:events`.

## 5. State transitions

Incident statuses in `models.py`: `detected → correlating → diagnosing → planning → awaiting_approval → executing → verifying → resolved | escalated | failed`.

Correlator can jump to `failed` if `incident_formed` is false. Reject sets `failed`. Timeout reject uses `via=approval_timeout`.

## 6. Incident investigation lifecycle

Chaos path **creates the incident before Sentinel runs**, with `affected_services` taken from a scenario map (`chaos.py` 58–71), not from detection. Detect path (`detect.py`) is the only start that uses HTTP error signals as the trigger. UI does not call detect.

## 7. Remediation and approval lifecycle

Warden computes `policy_max_tier` from action types, not LLM labels. Tier ≥ 2 interrupts. Resume requires explicit `approved`; anything else rejects (`test_warden_non_explicit_approved_decision_is_rejected`). Timeout rejects. Medic skips on reject. Code patch refuses PR if tests failed.

## 8. Recommended future architecture

```mermaid
flowchart TB
  Probe[Honest probes: traffic logs Prometheus]
  Det[Deterministic detector/correlator]
  Dx[Diagnoser LLM with tools]
  Pol[Policy + planner]
  HITL[Approval]
  Act[Sandboxed actuators]
  Ver[Verifier independent of actuator]
  Mem[Incident store]
  Probe --> Det --> Dx --> Pol --> HITL --> Act --> Ver --> Mem
  Ver -->|not recovered| Pol
```

## Evaluation

| Topic | Finding |
|-------|---------|
| Consistency | Graph matches README loop. Detection start does not. |
| Boundaries | API vs mesh vs UI is clear. Agents vs infra is not. |
| API contracts | REST is simple and scoped. UI proxy contract drifted. |
| DB | Adequate schema. No migrations. `create_all` only. |
| Persistence | Incidents in Postgres. Checkpointer prefers Postgres, falls back to MemorySaver (`graph.py` 84–91). |
| Events | Redis pub/sub, not streams, despite PLANNING. |
| Workers | In-process `asyncio` tasks (`background.py`). Lost on restart except approval recovery. |
| Failure isolation | Graph exception marks incident failed. Background failures logged. |
| Scalability | Single API process, in-memory baselines, unbounded incident list. |
| Retries | Auditor → Strategist while `retries < max_retries`. |
| Idempotency | Approval decide returns 409 if not awaiting / not proposed. |
| Timeouts | HTTP 3–30s; approval timeout ≥ 60s; auditor sleep default 3s. |
| Cancellation | No user cancel API for a running investigation. |
| Observability | Agent events are the real observability. Mesh OTel is unused by Reflex. |

Justified for this size: Compose, FastAPI, Postgres, Redis fan-out, LangGraph checkpointer, scoped API keys.  
Unnecessary now: Qdrant with hash vectors, Prometheus without queries, nine agent brands, MCP as architecture center.

## Failure scenarios

| Scenario | Verified behavior | Hypothetical / unverified |
|----------|-------------------|---------------------------|
| Agent crash midway | `start_incident_graph` catches, marks failed, re-raises (`runner.py` 106–120) | Partial side effects already committed |
| LLM timeout | `chat_json` catches and returns fallback + `_llm_meta` (`llm_client.py` 45–49) | Live NVIDIA timeout not induced in this audit |
| Malformed tool output | Medic treats JSON failure as error body; unknown action `ok: False` | Live garbage from chaos-engine not injected |
| DB unavailable | API startup `init_db` would fail; not tested live | In-flight graph would throw and mark failed if session works enough to write |
| Two incidents at once | No lock; two graphs can run. Live DB had 7 awaiting approval | Race on Tutor counters unverified |
| Workflow interrupted | Warden interrupt + checkpointer; tests cover resume | |
| App restart | `recover_awaiting_approval_timeouts` on startup (`main.py` 43–44); tests exist | In-flight non-approval graphs: unverified |
| Remediation fails validation | Code patch: Medic refuses PR; Auditor retries | Chaos path retries then escalates (graph tests) |
| Human rejects | Routes to Archivist; Tutor skips (`tutor.py` 27–29); tests | |
| User cancel | **No cancel endpoint** | Investigation runs to completion or timeout |

## Coupling

Chaos inject is coupled to agent start. Sentinel is coupled to chaos status. System graph marks degraded from chaos faults (`system.py` 39–40). Demo UX is coupled to `bad_deploy` rollback, while Demo copy also talks about code-fix PRs.
