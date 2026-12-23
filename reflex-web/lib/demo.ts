import type {
  ActionRow,
  AgentEvent,
  IncidentDetail,
  IncidentSummary,
  SystemGraphResponse,
  WsEnvelope,
} from "@/lib/types";

// Browser-only simulation of reflex-api so the Ops Console is explorable without Docker.
// Enabled on any non-localhost host unless NEXT_PUBLIC_API_URL or NEXT_PUBLIC_DEMO_MODE says otherwise.
export function isDemoMode(): boolean {
  const flag = process.env.NEXT_PUBLIC_DEMO_MODE;
  if (flag === "true") return true;
  if (flag === "false") return false;
  if (process.env.NEXT_PUBLIC_API_URL) return false;
  if (typeof window === "undefined") return false;
  return !["localhost", "127.0.0.1", "[::1]"].includes(window.location.hostname);
}

type Signal = IncidentDetail["signals"][number];
type Decision = "approved" | "rejected";
type Fault = { fault_type: string; params?: Record<string, unknown> };

type Candidate = {
  action_type: string;
  target: string;
  tier: number;
  score: number;
  chosen?: boolean;
};

type Playbook = {
  target: string;
  fault: Fault;
  severity: string;
  affected: string[];
  signature: string;
  signals: Array<Omit<Signal, "id">>;
  detect: string;
  correlate: string;
  diagnose: string;
  plan: string;
  execute: string;
  verify: string;
  candidates: Candidate[];
};

type MemoryPoint = {
  id: string;
  x: number;
  y: number;
  payload: { incident_id: string; root_cause_signature: string; outcome: string };
};

type LearningRow = {
  root_cause_signature: string;
  action_type: string;
  success_count: number;
  failure_count: number;
  avg_time_to_resolve_ms: number | null;
};

const TIER2_TIMEOUT_MS = 60_000;

const TOPOLOGY: SystemGraphResponse["topology"] = {
  nodes: [
    { id: "gateway", role: "edge" },
    { id: "auth-svc", role: "service" },
    { id: "catalog-svc", role: "service" },
    { id: "orders-svc", role: "service" },
    { id: "payments-svc", role: "service" },
    { id: "inventory-svc", role: "service" },
    { id: "postgres", role: "data" },
    { id: "redis", role: "data" },
  ],
  edges: [
    { from: "gateway", to: "auth-svc" },
    { from: "gateway", to: "catalog-svc" },
    { from: "gateway", to: "orders-svc" },
    { from: "orders-svc", to: "payments-svc" },
    { from: "orders-svc", to: "inventory-svc" },
    { from: "orders-svc", to: "auth-svc" },
    { from: "orders-svc", to: "catalog-svc" },
    { from: "auth-svc", to: "redis" },
    { from: "inventory-svc", to: "redis" },
    { from: "payments-svc", to: "redis" },
    { from: "orders-svc", to: "postgres" },
    { from: "orders-svc", to: "redis" },
  ],
};

const SCENARIOS = [
  {
    id: "payments_latency_spike",
    name: "Payments latency spike",
    description:
      "Inject +3000ms latency into payments-svc for 60s. Orders should time out or slow; root cause is payments, not orders.",
  },
  {
    id: "silent_leak",
    name: "Silent memory leak",
    description:
      "Ramp a memory leak on inventory-svc over 90s so detection must catch the slope.",
  },
  {
    id: "connection_pool_exhaustion",
    name: "Connection pool exhaustion",
    description: "Hold DB connections open from orders-svc to simulate a stuck pool.",
  },
  {
    id: "bad_deploy",
    name: "Bad catalog deploy",
    description:
      "20% malformed JSON from catalog-svc, tagged as a bad deploy. Rollback is a Tier-2 action later.",
  },
  {
    id: "cascading_failure",
    name: "Cascading failure (Redis crash)",
    description:
      "Crash Redis so dependent services degrade together; correlator should form one incident.",
  },
];

const PLAYBOOKS: Record<string, Playbook> = {
  payments_latency_spike: {
    target: "payments-svc",
    fault: { fault_type: "latency", params: { latency_ms: 3000 } },
    severity: "high",
    affected: ["payments-svc", "orders-svc"],
    signature: "payments-svc:latency_p99",
    signals: [
      { service: "payments-svc", metric: "p99_latency_ms", value: 3120, baseline: 180, z_score: 14.2 },
      { service: "orders-svc", metric: "p99_latency_ms", value: 3350, baseline: 210, z_score: 11.8 },
      { service: "orders-svc", metric: "error_rate", value: 0.18, baseline: 0.01, z_score: 7.4 },
    ],
    detect:
      "p99 latency on orders-svc and payments-svc jumped >10σ above the 15-minute baseline; orders error rate rising (timeouts).",
    correlate:
      "orders-svc calls payments-svc synchronously. Both anomalies started within 4s of each other, so they form one incident; orders is a symptom, payments is upstream.",
    diagnose:
      "Root cause is payments-svc latency, not orders-svc. Payments CPU and error counts are flat while latency is constant +3s, which points to a stalled dependency or injected delay rather than load.",
    plan:
      "restart_service on payments-svc has the best history for this signature (0.78). scale_service would not help: latency is constant, not load-driven.",
    execute: "Restarted payments-svc (rolling, 1 replica). Health check green after 3.2s.",
    verify:
      "payments-svc p99 back to 190ms and orders-svc error rate 0.01 for 3 consecutive probes. Incident resolved.",
    candidates: [
      { action_type: "restart_service", target: "payments-svc", tier: 1, score: 0.78, chosen: true },
      { action_type: "scale_service", target: "payments-svc", tier: 2, score: 0.41 },
      { action_type: "flush_cache", target: "redis", tier: 1, score: 0.12 },
    ],
  },
  silent_leak: {
    target: "inventory-svc",
    fault: { fault_type: "memory_leak", params: { mb_per_tick: 10, tick_seconds: 2 } },
    severity: "medium",
    affected: ["inventory-svc"],
    signature: "inventory-svc:memory_leak",
    signals: [
      { service: "inventory-svc", metric: "memory_rss_mb", value: 780, baseline: 210, z_score: 9.4 },
      { service: "inventory-svc", metric: "memory_slope_mb_per_min", value: 290, baseline: 2, z_score: 12.1 },
    ],
    detect:
      "inventory-svc RSS is still under its limit, but the memory slope (+290 MB/min) is a 12σ anomaly. It will OOM in about 4 minutes at this rate.",
    correlate:
      "No other service is anomalous and there were no recent deploys. Single-service incident scoped to inventory-svc.",
    diagnose:
      "Monotonic heap growth with steady traffic points to a memory leak in inventory-svc and not a traffic spike.",
    plan:
      "restart_service on inventory-svc reclaims memory immediately (history 0.86). Also flag for a code-level fix, since a restart only buys time.",
    execute: "Restarted inventory-svc. RSS dropped from 780 MB to 204 MB.",
    verify: "Memory slope flat (+1 MB/min) over the 60s verification window. Incident resolved.",
    candidates: [
      { action_type: "restart_service", target: "inventory-svc", tier: 1, score: 0.86, chosen: true },
      { action_type: "scale_service", target: "inventory-svc", tier: 2, score: 0.33 },
    ],
  },
  connection_pool_exhaustion: {
    target: "orders-svc",
    fault: { fault_type: "db_pool_exhaustion", params: { hold_count: 12 } },
    severity: "high",
    affected: ["orders-svc", "gateway"],
    signature: "orders-svc:db_pool_exhaustion",
    signals: [
      { service: "orders-svc", metric: "db_pool_in_use", value: 12, baseline: 3, z_score: 8.1 },
      { service: "orders-svc", metric: "p99_latency_ms", value: 2400, baseline: 210, z_score: 10.3 },
      { service: "gateway", metric: "error_rate_5xx", value: 0.32, baseline: 0.005, z_score: 9.7 },
    ],
    detect:
      "orders-svc DB pool is 12/12 in use and p99 latency is 2.4s. The gateway sees 32% 5xx on /orders.",
    correlate:
      "gateway 5xx errors are all on routes that go through orders-svc, and postgres itself is healthy. One incident, rooted at orders-svc.",
    diagnose:
      "Connections are held open by long-idle queries, so orders-svc is starving its own pool. postgres CPU is low, which rules out database overload.",
    plan:
      "kill_query on the idle-in-transaction sessions scores 0.81 in memory and has been faster than a restart in past Game Days.",
    execute: "Terminated 12 idle-in-transaction sessions from orders-svc. Pool usage dropped to 2/12.",
    verify: "gateway 5xx back to 0.4% and orders p99 at 220ms. Incident resolved.",
    candidates: [
      { action_type: "kill_query", target: "orders-svc", tier: 1, score: 0.81, chosen: true },
      { action_type: "restart_service", target: "orders-svc", tier: 1, score: 0.52 },
      { action_type: "scale_service", target: "orders-svc", tier: 2, score: 0.28 },
    ],
  },
  bad_deploy: {
    target: "catalog-svc",
    fault: {
      fault_type: "malformed_response",
      params: { rate: 0.2, deploy_id: "catalog-bad-2026-08-09" },
    },
    severity: "high",
    affected: ["catalog-svc", "gateway", "orders-svc"],
    signature: "catalog-svc:bad_deploy",
    signals: [
      { service: "catalog-svc", metric: "malformed_response_rate", value: 0.21, baseline: 0, z_score: 18.0 },
      { service: "gateway", metric: "error_rate_5xx", value: 0.19, baseline: 0.005, z_score: 8.8 },
      { service: "orders-svc", metric: "catalog_parse_errors", value: 41, baseline: 0, z_score: 15.2 },
    ],
    detect:
      "21% of catalog-svc responses fail JSON validation. gateway and orders-svc report parse errors that started 38s ago.",
    correlate:
      "The anomaly began right after deploy catalog-bad-2026-08-09. All errors trace back to catalog-svc payloads, so this is one incident.",
    diagnose:
      "Bad deploy: the new catalog-svc build emits truncated JSON under load. The previous build ran clean for 6 days.",
    plan:
      "rollback_deploy of catalog-svc to the previous build is the only action that fixes the cause (0.91). A restart would redeploy the same bad build.",
    execute: "Rolled catalog-svc back to the previous build. New pods passed readiness.",
    verify: "Malformed responses at 0% and gateway 5xx at 0.3% over the verification window. Incident resolved.",
    candidates: [
      { action_type: "rollback_deploy", target: "catalog-svc", tier: 2, score: 0.91, chosen: true },
      { action_type: "toggle_feature_flag", target: "catalog-svc", tier: 2, score: 0.37 },
      { action_type: "restart_service", target: "catalog-svc", tier: 1, score: 0.08 },
    ],
  },
  cascading_failure: {
    target: "redis",
    fault: { fault_type: "crash", params: {} },
    severity: "critical",
    affected: ["redis", "auth-svc", "payments-svc", "inventory-svc", "orders-svc"],
    signature: "redis:crash",
    signals: [
      { service: "redis", metric: "up", value: 0, baseline: 1, z_score: null },
      { service: "auth-svc", metric: "error_rate", value: 0.61, baseline: 0.01, z_score: 16.4 },
      { service: "inventory-svc", metric: "error_rate", value: 0.44, baseline: 0.01, z_score: 12.9 },
      { service: "payments-svc", metric: "error_rate", value: 0.38, baseline: 0.01, z_score: 11.2 },
    ],
    detect:
      "Four services started failing within 2s: auth, inventory, payments and orders. The redis health probe is down.",
    correlate:
      "Every degraded service has an edge to redis in the topology. Folding 4 alerts into 1 incident with redis as the shared dependency, instead of paging 4 teams.",
    diagnose: "redis crashed, and every other failure is a downstream cache or session lookup error.",
    plan:
      "restart_service on redis (tier 1, 0.88). Failover would also work but is tier 3 and unnecessary while a restart is available.",
    execute: "Restarted redis. PING responds and replication is caught up.",
    verify: "All dependent services report error rate under 1%. The cascade is cleared with one action.",
    candidates: [
      { action_type: "restart_service", target: "redis", tier: 1, score: 0.88, chosen: true },
      { action_type: "failover", target: "redis", tier: 3, score: 0.7 },
      { action_type: "restart_service", target: "auth-svc", tier: 1, score: 0.15 },
    ],
  },
};

const MANUAL_ACTIONS: Record<string, { action_type: string; tier: number }> = {
  latency: { action_type: "restart_service", tier: 1 },
  error_rate: { action_type: "restart_service", tier: 1 },
  crash: { action_type: "restart_service", tier: 1 },
  memory_leak: { action_type: "restart_service", tier: 1 },
  malformed_response: { action_type: "rollback_deploy", tier: 2 },
  db_pool_exhaustion: { action_type: "kill_query", tier: 1 },
};

const MANUAL_SIGNALS: Record<string, { metric: string; value: number; baseline: number; z: number | null }> = {
  latency: { metric: "p99_latency_ms", value: 2000, baseline: 180, z: 11.5 },
  error_rate: { metric: "error_rate", value: 0.4, baseline: 0.01, z: 13.2 },
  crash: { metric: "up", value: 0, baseline: 1, z: null },
  memory_leak: { metric: "memory_rss_mb", value: 720, baseline: 200, z: 8.7 },
  malformed_response: { metric: "malformed_response_rate", value: 0.4, baseline: 0, z: 17.1 },
  db_pool_exhaustion: { metric: "db_pool_in_use", value: 12, baseline: 3, z: 8.1 },
};

function manualPlaybook(service: string, faultType: string, params: Record<string, unknown>): Playbook {
  const dependents = TOPOLOGY.edges.filter((e) => e.to === service).map((e) => e.from);
  const affected = [...new Set([service, ...dependents])];
  const action = MANUAL_ACTIONS[faultType] ?? { action_type: "restart_service", tier: 1 };
  const sig = MANUAL_SIGNALS[faultType] ?? MANUAL_SIGNALS.error_rate;
  const value =
    faultType === "latency" && typeof params.latency_ms === "number" ? params.latency_ms : sig.value;
  const alternative =
    action.action_type === "restart_service"
      ? { action_type: "scale_service", target: service, tier: 2, score: 0.39 }
      : { action_type: "restart_service", target: service, tier: 1, score: 0.24 };
  return {
    target: service,
    fault: { fault_type: faultType, params },
    severity: faultType === "crash" ? "critical" : "high",
    affected,
    signature: `${service}:${faultType}`,
    signals: [{ service, metric: sig.metric, value, baseline: sig.baseline, z_score: sig.z }],
    detect: `${sig.metric} on ${service} deviated sharply from baseline (${value} vs ${sig.baseline}).`,
    correlate: dependents.length
      ? `${dependents.join(", ")} depend on ${service}. Their degradation is downstream, so this is grouped as one incident.`
      : `No dependents are affected. Single-service incident on ${service}.`,
    diagnose: `Fault isolated to ${service} (${faultType}). The upstream dependencies of ${service} are healthy.`,
    plan: `${action.action_type} on ${service} is the highest-scoring remediation for ${faultType} in memory.`,
    execute: `Executed ${action.action_type} on ${service}.`,
    verify: `${sig.metric} on ${service} returned to baseline. Incident resolved.`,
    candidates: [
      { action_type: action.action_type, target: service, tier: action.tier, score: 0.8, chosen: true },
      alternative,
    ],
  };
}

const incidents = new Map<string, IncidentDetail>();
const events: AgentEvent[] = [];
const faults = new Map<string, Fault[]>();
const degraded = new Map<string, number>();
const learning = new Map<string, LearningRow>();
const memory: MemoryPoint[] = [];
const pending = new Map<
  string,
  { maxTier: number; deadline: string | null; decide: (d: Decision, auto?: boolean) => void }
>();
const listeners = new Set<(ev: WsEnvelope) => void>();
let seeded = false;

function uid(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `${Date.now().toString(16)}-${Math.random().toString(16).slice(2, 14)}`;
}

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

function emit(type: string, payload: Record<string, unknown>) {
  const ev: WsEnvelope = { type, payload, ts: new Date().toISOString() };
  listeners.forEach((fn) => fn(ev));
}

function applyFault(pb: Playbook): Fault {
  const fault: Fault = { ...pb.fault };
  faults.set(pb.target, [...(faults.get(pb.target) ?? []), fault]);
  for (const svc of pb.affected) {
    if (svc !== pb.target) degraded.set(svc, (degraded.get(svc) ?? 0) + 1);
  }
  return fault;
}

function clearFault(pb: Playbook, fault: Fault) {
  faults.set(pb.target, (faults.get(pb.target) ?? []).filter((f) => f !== fault));
  for (const svc of pb.affected) {
    if (svc !== pb.target) degraded.set(svc, Math.max(0, (degraded.get(svc) ?? 0) - 1));
  }
}

function health(): SystemGraphResponse["health"] {
  const out: SystemGraphResponse["health"] = {};
  for (const node of TOPOLOGY.nodes) {
    const active = faults.get(node.id) ?? [];
    const crashed = active.some((f) => f.fault_type === "crash");
    const state = crashed
      ? "critical"
      : active.length || (degraded.get(node.id) ?? 0) > 0
        ? "degraded"
        : "healthy";
    out[node.id] = { ok: !crashed, state, active_faults: active };
  }
  return out;
}

function record(
  inc: IncidentDetail,
  agent: string,
  step: string,
  reasoning: string,
  confidence: number | null,
  evidence: unknown,
  output: unknown,
  at?: number,
) {
  const ev: AgentEvent = {
    id: uid(),
    incident_id: inc.id,
    agent_name: agent,
    step_type: step,
    reasoning,
    confidence,
    evidence,
    output,
    created_at: new Date(at ?? Date.now()).toISOString(),
  };
  inc.agent_events.push(ev);
  events.push(ev);
  if (at === undefined) emit("agent_event", { ...ev });
}

function setStatus(inc: IncidentDetail, status: string, live: boolean) {
  inc.status = status;
  if (live) emit("incident_status", { incident_id: inc.id, status });
}

function createIncident(pb: Playbook, scenarioId: string | null, at: number): IncidentDetail {
  const inc: IncidentDetail = {
    id: uid(),
    status: "detected",
    severity: pb.severity,
    affected_services: pb.affected,
    root_cause_signature: null,
    root_cause_summary: null,
    scenario_id: scenarioId,
    created_at: new Date(at).toISOString(),
    resolved_at: null,
    time_to_detect_ms: 2500,
    time_to_resolve_ms: null,
    signals: pb.signals.map((s) => ({ ...s, id: uid() })),
    agent_events: [],
    actions: [],
  };
  incidents.set(inc.id, inc);
  return inc;
}

function chosenActions(inc: IncidentDetail): ActionRow[] {
  return inc.actions.filter((a) => a.is_chosen);
}

function stepDetect(inc: IncidentDetail, pb: Playbook, at?: number) {
  record(
    inc,
    "sentinel",
    "detect",
    pb.detect,
    0.93,
    { anomalies: pb.signals.map((s) => `${s.service}.${s.metric} z=${s.z_score ?? "n/a"}`) },
    { anomaly_count: pb.signals.length },
    at,
  );
}

function stepCorrelate(inc: IncidentDetail, pb: Playbook, at?: number) {
  record(
    inc,
    "correlator",
    "correlate",
    pb.correlate,
    0.88,
    { topology_edges: TOPOLOGY.edges.filter((e) => pb.affected.includes(e.to)).length },
    { grouped_services: pb.affected },
    at,
  );
}

function stepDiagnose(inc: IncidentDetail, pb: Playbook, at?: number) {
  inc.root_cause_signature = pb.signature;
  inc.root_cause_summary = pb.diagnose;
  record(
    inc,
    "pathologist",
    "diagnose",
    pb.diagnose,
    0.87,
    { suspect: pb.target, fault: pb.fault.fault_type },
    { root_cause_signature: pb.signature },
    at,
  );
}

function stepPlan(inc: IncidentDetail, pb: Playbook, at?: number) {
  inc.actions = pb.candidates.map((c) => ({
    id: uid(),
    action_type: c.action_type,
    target_service: c.target,
    risk_tier: c.tier,
    status: c.chosen ? "planned" : "not_chosen",
    is_chosen: Boolean(c.chosen),
    outcome: null,
    predicted_effectiveness: c.score,
  }));
  record(
    inc,
    "strategist",
    "plan",
    pb.plan,
    0.84,
    {
      candidates: pb.candidates.map((c) => `${c.action_type}@${c.target} t${c.tier} ${c.score}`),
    },
    { chosen: pb.candidates.filter((c) => c.chosen).map((c) => c.action_type) },
    at,
  );
}

function stepGate(inc: IncidentDetail, at?: number): number {
  const chosen = chosenActions(inc);
  const maxTier = Math.max(1, ...chosen.map((a) => a.risk_tier));
  const names = chosen.map((a) => `${a.action_type} on ${a.target_service}`).join(", ");
  const reasoning =
    maxTier === 1
      ? `Max risk tier 1 (${names}). Policy tier1_autonomous: executing without human approval.`
      : maxTier === 2
        ? `Max risk tier 2 (${names}). Pausing the graph with interrupt(). Rejects after ${TIER2_TIMEOUT_MS / 1000}s without an explicit Approve/Reject.`
        : `Max risk tier 3 (${names}). Pausing the graph with interrupt(). Explicit human approval required.`;
  record(
    inc,
    "warden",
    "gate",
    reasoning,
    1,
    { max_risk_tier: maxTier, tiers: chosen.map((a) => a.risk_tier) },
    { needs_approval: maxTier >= 2 },
    at,
  );
  return maxTier;
}

function stepDecision(inc: IncidentDetail, decision: Decision, auto: boolean, at?: number) {
  const names = chosenActions(inc)
    .map((a) => a.action_type)
    .join(", ");
  const reasoning = auto
    ? `Approval timeout elapsed with no decision. Rejected ${names}; escalating without execution.`
    : decision === "approved"
      ? `Human approved ${names}. Resuming graph.`
      : `Human rejected ${names}. Escalating to on-call instead of acting.`;
  record(inc, "warden", "decision", reasoning, 1, { decision, auto }, { resumed: decision === "approved" }, at);
}

function stepExecute(inc: IncidentDetail, pb: Playbook, at?: number) {
  chosenActions(inc).forEach((a) => (a.status = "executed"));
  record(
    inc,
    "medic",
    "execute",
    pb.execute,
    0.9,
    { actions: chosenActions(inc).map((a) => `${a.action_type}@${a.target_service}`) },
    { executed: true },
    at,
  );
}

function stepVerify(inc: IncidentDetail, pb: Playbook, resolvedAt: number, at?: number) {
  chosenActions(inc).forEach((a) => {
    a.status = "succeeded";
    a.outcome = "success";
  });
  inc.resolved_at = new Date(resolvedAt).toISOString();
  inc.time_to_resolve_ms = resolvedAt - new Date(inc.created_at ?? resolvedAt).getTime();
  record(
    inc,
    "auditor",
    "verify",
    pb.verify,
    0.95,
    { recovered: pb.signals.map((s) => `${s.service}.${s.metric}=${s.baseline}`) },
    { outcome: "success" },
    at,
  );
}

function memoryCoords(signature: string): { x: number; y: number } {
  let h = 0;
  for (const ch of signature) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  const cx = ((h % 1000) / 1000) * 16 - 8;
  const cy = (((h >>> 10) % 1000) / 1000) * 16 - 8;
  return {
    x: Number((cx + (Math.random() - 0.5) * 1.6).toFixed(2)),
    y: Number((cy + (Math.random() - 0.5) * 1.6).toFixed(2)),
  };
}

function stepArchive(inc: IncidentDetail, outcome: string, at?: number) {
  const sig = inc.root_cause_signature ?? "unknown";
  const similar = memory.filter((m) => m.payload.root_cause_signature === sig).length;
  memory.push({
    id: inc.id,
    ...memoryCoords(sig),
    payload: { incident_id: inc.id, root_cause_signature: sig, outcome },
  });
  record(
    inc,
    "archivist",
    "remember",
    `Stored incident embedding in incident_memory (signature ${sig}, outcome ${outcome}). ${similar} similar past incident${similar === 1 ? "" : "s"} on record.`,
    null,
    { collection: "incident_memory", similar_count: similar },
    { stored: true },
    at,
  );
}

function stepLearn(inc: IncidentDetail, increment: boolean, at?: number) {
  const sig = inc.root_cause_signature ?? "unknown";
  for (const a of chosenActions(inc)) {
    const key = `${sig}|${a.action_type}`;
    const row = learning.get(key) ?? {
      root_cause_signature: sig,
      action_type: a.action_type,
      success_count: 0,
      failure_count: 0,
      avg_time_to_resolve_ms: null,
    };
    if (increment) {
      const n = row.success_count + row.failure_count;
      const ttr = inc.time_to_resolve_ms ?? 0;
      row.avg_time_to_resolve_ms =
        row.avg_time_to_resolve_ms == null ? ttr : Math.round((row.avg_time_to_resolve_ms * n + ttr) / (n + 1));
      row.success_count += 1;
      learning.set(key, row);
    }
    const rate = row.success_count / Math.max(1, row.success_count + row.failure_count);
    record(
      inc,
      "tutor",
      "learn",
      `Updated action_effectiveness for ${sig} / ${a.action_type}: ${row.success_count} successes, ${row.failure_count} failures. Future plans weight this action at ${rate.toFixed(2)}.`,
      null,
      { key },
      { success_rate: Number(rate.toFixed(2)) },
      at,
    );
  }
}

function waitForDecision(inc: IncidentDetail, maxTier: number): Promise<{ decision: Decision; auto: boolean }> {
  return new Promise((resolve) => {
    let timer: ReturnType<typeof setTimeout> | null = null;
    const deadline = maxTier === 2 ? new Date(Date.now() + TIER2_TIMEOUT_MS).toISOString() : null;
    const decide = (decision: Decision, auto = false) => {
      if (timer) clearTimeout(timer);
      pending.delete(inc.id);
      resolve({ decision, auto });
    };
    pending.set(inc.id, { maxTier, deadline, decide });
    if (maxTier === 2) timer = setTimeout(() => decide("rejected", true), TIER2_TIMEOUT_MS);
  });
}

async function runIncident(pb: Playbook, scenarioId: string | null) {
  const fault = applyFault(pb);
  emit("chaos_injected", {
    service: pb.target,
    fault_type: pb.fault.fault_type,
    scenario_id: scenarioId,
  });

  await sleep(2500);
  const inc = createIncident(pb, scenarioId, Date.now());
  setStatus(inc, "detected", true);
  stepDetect(inc, pb);

  await sleep(2000);
  setStatus(inc, "correlating", true);
  stepCorrelate(inc, pb);

  await sleep(2500);
  setStatus(inc, "diagnosing", true);
  stepDiagnose(inc, pb);

  await sleep(2500);
  setStatus(inc, "planning", true);
  stepPlan(inc, pb);

  await sleep(2000);
  const maxTier = stepGate(inc);

  if (maxTier >= 2) {
    chosenActions(inc).forEach((a) => (a.status = "pending_approval"));
    setStatus(inc, "awaiting_approval", false);
    const waiting = waitForDecision(inc, maxTier);
    emit("incident_status", { incident_id: inc.id, status: inc.status });
    emit("approval_pending", { incident_id: inc.id, max_risk_tier: maxTier });
    const { decision, auto } = await waiting;
    stepDecision(inc, decision, auto);
    if (decision === "rejected") {
      chosenActions(inc).forEach((a) => (a.status = "rejected"));
      setStatus(inc, "escalated", true);
      stepArchive(inc, "escalated");
      await sleep(8000);
      clearFault(pb, fault);
      emit("incident_status", { incident_id: inc.id, status: inc.status });
      return;
    }
    await sleep(1000);
  }

  setStatus(inc, "executing", true);
  await sleep(1500);
  stepExecute(inc, pb);

  await sleep(2000);
  setStatus(inc, "verifying", true);
  clearFault(pb, fault);

  await sleep(2000);
  stepVerify(inc, pb, Date.now());
  setStatus(inc, "resolved", true);

  await sleep(1500);
  stepArchive(inc, "success");

  await sleep(1500);
  stepLearn(inc, true);
}

function seedHistory() {
  const baseline: LearningRow[] = [
    { root_cause_signature: "orders-svc:db_pool_exhaustion", action_type: "kill_query", success_count: 7, failure_count: 1, avg_time_to_resolve_ms: 21000 },
    { root_cause_signature: "orders-svc:db_pool_exhaustion", action_type: "restart_service", success_count: 1, failure_count: 2, avg_time_to_resolve_ms: 44000 },
    { root_cause_signature: "payments-svc:latency_p99", action_type: "restart_service", success_count: 5, failure_count: 2, avg_time_to_resolve_ms: 26000 },
    { root_cause_signature: "inventory-svc:memory_leak", action_type: "restart_service", success_count: 4, failure_count: 0, avg_time_to_resolve_ms: 19000 },
    { root_cause_signature: "catalog-svc:bad_deploy", action_type: "rollback_deploy", success_count: 3, failure_count: 0, avg_time_to_resolve_ms: 48000 },
    { root_cause_signature: "redis:crash", action_type: "restart_service", success_count: 2, failure_count: 1, avg_time_to_resolve_ms: 31000 },
  ];
  baseline.forEach((row) => learning.set(`${row.root_cause_signature}|${row.action_type}`, row));

  const history: Array<{ id: string; hoursAgo: number }> = [
    { id: "connection_pool_exhaustion", hoursAgo: 30 },
    { id: "payments_latency_spike", hoursAgo: 22 },
    { id: "bad_deploy", hoursAgo: 9 },
    { id: "silent_leak", hoursAgo: 4 },
  ];
  for (const { id, hoursAgo } of history) {
    const pb = PLAYBOOKS[id];
    const t0 = Date.now() - hoursAgo * 3_600_000;
    const inc = createIncident(pb, id, t0);
    stepDetect(inc, pb, t0);
    stepCorrelate(inc, pb, t0 + 2000);
    stepDiagnose(inc, pb, t0 + 4500);
    stepPlan(inc, pb, t0 + 7000);
    const maxTier = stepGate(inc, t0 + 9000);
    let t = t0 + 9000;
    if (maxTier >= 2) {
      t += 34_000;
      stepDecision(inc, "approved", false, t);
    }
    stepExecute(inc, pb, t + 3000);
    stepVerify(inc, pb, t + 7000, t + 7000);
    inc.status = "resolved";
    stepArchive(inc, "success", t + 8500);
    stepLearn(inc, false, t + 10000);
  }
}

function ensureSeeded() {
  if (seeded) return;
  seeded = true;
  seedHistory();
}

function summary(inc: IncidentDetail): IncidentSummary {
  return {
    id: inc.id,
    status: inc.status,
    severity: inc.severity,
    affected_services: inc.affected_services,
    root_cause_signature: inc.root_cause_signature,
    scenario_id: inc.scenario_id,
    created_at: inc.created_at,
    resolved_at: inc.resolved_at,
  };
}

function notFound(path: string): never {
  throw new Error(`${path} failed: 404`);
}

function route(path: string): unknown {
  const url = new URL(path, "http://demo.local");
  const p = url.pathname;
  if (p === "/health") return { status: "ok", mode: "demo" };
  if (p === "/api/incidents") {
    const list = [...incidents.values()]
      .sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)))
      .map(summary);
    return { incidents: list };
  }
  const incidentMatch = p.match(/^\/api\/incidents\/([^/]+)$/);
  if (incidentMatch) return incidents.get(incidentMatch[1]) ?? notFound(path);
  if (p === "/api/events/recent") {
    const limit = Number(url.searchParams.get("limit") ?? 50);
    const sorted = [...events].sort((a, b) =>
      String(a.created_at).localeCompare(String(b.created_at)),
    );
    return { events: sorted.slice(-limit) };
  }
  if (p === "/api/system/graph") return { topology: TOPOLOGY, health: health() };
  if (p === "/api/chaos/scenarios") return { scenarios: SCENARIOS };
  if (p === "/api/approvals/pending") {
    const items = [...pending.entries()].flatMap(([incidentId, entry]) => {
      const inc = incidents.get(incidentId);
      if (!inc) return [];
      return [
        {
          incident_id: inc.id,
          severity: inc.severity,
          affected_services: inc.affected_services,
          root_cause_signature: inc.root_cause_signature ?? undefined,
          root_cause_summary: inc.root_cause_summary ?? undefined,
          max_risk_tier: entry.maxTier,
          approval_deadline: entry.deadline,
          approval_seconds_remaining: entry.deadline
            ? Math.max(0, Math.floor((new Date(entry.deadline).getTime() - Date.now()) / 1000))
            : null,
          tier2_approval_timeout_seconds: TIER2_TIMEOUT_MS / 1000,
          actions: chosenActions(inc).map((a) => ({
            id: a.id,
            action_type: a.action_type,
            target_service: a.target_service,
            risk_tier: a.risk_tier,
            predicted_effectiveness: a.predicted_effectiveness ?? 0,
            status: a.status,
          })),
        },
      ];
    });
    return { pending: items };
  }
  if (p === "/api/learning/effectiveness") return { rows: [...learning.values()] };
  if (p === "/api/memory/map") return { points: memory };
  return notFound(path);
}

export async function demoGet<T>(path: string): Promise<T> {
  ensureSeeded();
  await sleep(60);
  return structuredClone(route(path)) as T;
}

export async function demoPost<T>(path: string, body?: unknown): Promise<T> {
  ensureSeeded();
  await sleep(120);
  const data = (body ?? {}) as Record<string, unknown>;

  if (path === "/api/chaos/inject") {
    const scenarioId = typeof data.scenario_id === "string" ? data.scenario_id : null;
    let pb: Playbook;
    if (scenarioId) {
      pb = PLAYBOOKS[scenarioId] ?? notFound(path);
    } else {
      const service = String(data.service ?? "");
      const faultType = String(data.fault_type ?? "");
      if (!TOPOLOGY.nodes.some((n) => n.id === service) || !faultType) {
        throw new Error(`${path} failed: 422 service and fault_type are required`);
      }
      pb = manualPlaybook(service, faultType, (data.params as Record<string, unknown>) ?? {});
    }
    void runIncident(pb, scenarioId);
    return { status: "scheduled", scenario_id: scenarioId, target: pb.target } as T;
  }

  const decideMatch = path.match(/^\/api\/approvals\/([^/]+)\/decide$/);
  if (decideMatch) {
    const actionId = decideMatch[1];
    const decision: Decision = data.decision === "rejected" ? "rejected" : "approved";
    for (const [incidentId, entry] of pending) {
      const inc = incidents.get(incidentId);
      if (inc?.actions.some((a) => a.id === actionId && a.is_chosen)) {
        entry.decide(decision);
        return { status: "resumed", incident_id: incidentId, decision } as T;
      }
    }
    throw new Error(`${path} failed: 409 action is not awaiting approval`);
  }

  return notFound(path);
}

export function subscribeDemo(fn: (ev: WsEnvelope) => void): () => void {
  ensureSeeded();
  listeners.add(fn);
  return () => {
    listeners.delete(fn);
  };
}
