/** Human-readable labels so the console does not dump snake_case IDs. */

const STATUS: Record<string, string> = {
  detected: "Detected",
  correlating: "Grouping",
  diagnosing: "Diagnosing",
  planning: "Planning",
  awaiting_approval: "Needs approval",
  executing: "Fixing",
  verifying: "Checking",
  resolved: "Recovered",
  escalated: "Escalated",
  failed: "Rejected",
  proposed: "Proposed",
  succeeded: "Succeeded",
  rejected: "Rejected",
  healthy: "Healthy",
  degraded: "Degraded",
  critical: "Critical",
};

const SIGNATURE: Record<string, string> = {
  payments_svc_latency: "Payments latency",
  payments_svc_latency_cascade: "Payments latency",
  catalog_svc_malformed_response: "Bad catalog deploy",
  catalog_svc_http_error: "Catalog HTTP errors",
  orders_svc_db_pool_exhaustion: "Orders connection pool",
  inventory_svc_memory_leak: "Inventory memory leak",
  redis_crash: "Redis crash",
  auth_svc_error_rate: "Auth errors",
};

const ACTION: Record<string, string> = {
  restart_service: "Restart service",
  rollback_deploy: "Roll back deploy",
  kill_query: "Kill stuck query",
  flush_cache: "Flush cache",
  failover: "Fail over",
  apply_code_patch: "Open a fix PR",
};

const AGENT: Record<string, string> = {
  sentinel: "Sentinel",
  correlator: "Correlator",
  pathologist: "Pathologist",
  strategist: "Strategist",
  warden: "Warden",
  medic: "Medic",
  auditor: "Auditor",
  archivist: "Archivist",
  tutor: "Tutor",
};

const STEP: Record<string, string> = {
  signal: "Detected",
  correlation: "Grouped",
  diagnosis: "Diagnosed",
  plan: "Chose a plan",
  approval_request: "Asked for approval",
  approval_decided: "Decision",
  action: "Acted",
  verification: "Verified",
  memory_write: "Remembered",
  learning_update: "Learned",
  patch_proposal: "Proposed a patch",
};

const SERVICE: Record<string, string> = {
  gateway: "Gateway",
  "auth-svc": "Auth",
  "catalog-svc": "Catalog",
  "orders-svc": "Orders",
  "payments-svc": "Payments",
  "inventory-svc": "Inventory",
  postgres: "Postgres",
  redis: "Redis",
};

const SCENARIO: Record<string, string> = {
  payments_latency_spike: "Payments latency",
  silent_leak: "Memory leak",
  connection_pool_exhaustion: "Connection pool",
  bad_deploy: "Bad catalog deploy",
  cascading_failure: "Redis crash",
  http_error: "Catalog HTTP errors",
};

function titleCaseToken(value: string): string {
  return value
    .replace(/[_-]+/g, " ")
    .replace(/\bsvc\b/gi, "")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export function labelStatus(value?: string | null): string {
  if (!value) return "Unknown";
  return STATUS[value] || titleCaseToken(value);
}

export function labelSignature(value?: string | null): string {
  if (!value) return "Investigating";
  return SIGNATURE[value] || titleCaseToken(value);
}

export function labelAction(value?: string | null): string {
  if (!value) return "Action";
  return ACTION[value] || titleCaseToken(value);
}

export function labelAgent(value?: string | null): string {
  if (!value) return "Agent";
  return AGENT[value] || titleCaseToken(value);
}

export function labelStep(value?: string | null): string {
  if (!value) return "Step";
  return STEP[value] || titleCaseToken(value);
}

export function labelService(value?: string | null): string {
  if (!value) return "";
  return SERVICE[value] || titleCaseToken(value);
}

export function labelServices(values?: string[] | null): string {
  if (!values?.length) return "";
  return values.map(labelService).join(", ");
}

export function labelScenario(value?: string | null): string {
  if (!value) return "";
  return SCENARIO[value] || titleCaseToken(value);
}

export function incidentTitle(inc: {
  root_cause_signature?: string | null;
  scenario_id?: string | null;
}): string {
  if (inc.root_cause_signature) return labelSignature(inc.root_cause_signature);
  if (inc.scenario_id) return labelScenario(inc.scenario_id);
  return "Investigating";
}

const FAULT: Record<string, string> = {
  latency: "Latency",
  error_rate: "Error rate",
  crash: "Crash",
  memory_leak: "Memory leak",
  malformed_response: "Bad responses",
  db_pool_exhaustion: "Pool exhaustion",
};

export function labelFault(value?: string | null): string {
  if (!value) return "";
  return FAULT[value] || titleCaseToken(value);
}

export function firstSentence(text?: string | null, max = 140): string {
  if (!text) return "";
  const cleaned = text.replace(/\s+/g, " ").trim();
  const cut = cleaned.split(/(?<=[.!?])\s/)[0] || cleaned;
  if (cut.length <= max) return cut;
  return `${cut.slice(0, max - 1)}…`;
}

export function formatClock(iso?: string | null): string {
  if (!iso) return "";
  try {
    return new Intl.DateTimeFormat(undefined, {
      hour: "numeric",
      minute: "2-digit",
      second: "2-digit",
    }).format(new Date(iso));
  } catch {
    return "";
  }
}

export function formatSeconds(ms?: number | null): string {
  if (ms == null) return "";
  return `${Math.round(ms / 1000)}s`;
}
