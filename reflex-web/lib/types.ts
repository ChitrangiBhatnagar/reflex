export type IncidentSummary = {
  id: string;
  status: string;
  severity: string;
  affected_services: string[];
  root_cause_signature?: string | null;
  scenario_id?: string | null;
  created_at?: string | null;
  resolved_at?: string | null;
};

export type AgentEvent = {
  id: string;
  incident_id?: string | null;
  agent_name: string;
  step_type: string;
  reasoning?: string | null;
  confidence?: number | null;
  evidence?: unknown;
  output?: unknown;
  created_at?: string | null;
};

export type ActionRow = {
  id: string;
  action_type: string;
  target_service: string;
  risk_tier: number;
  status: string;
  is_chosen: boolean;
  outcome?: string | null;
  predicted_effectiveness?: number | null;
};

export type IncidentDetail = IncidentSummary & {
  root_cause_summary?: string | null;
  time_to_detect_ms?: number | null;
  time_to_resolve_ms?: number | null;
  signals: Array<{
    id: string;
    service: string;
    metric: string;
    value: number;
    baseline?: number | null;
    z_score?: number | null;
  }>;
  agent_events: AgentEvent[];
  actions: ActionRow[];
};

export type SystemGraphResponse = {
  topology: {
    nodes: Array<{ id: string; role: string }>;
    edges: Array<{ from: string; to: string }>;
  };
  health: Record<
    string,
    {
      ok?: boolean;
      state?: string;
      active_faults?: Array<{ fault_type: string; params?: Record<string, unknown> }>;
      error?: string;
    }
  >;
};

export type WsEnvelope = {
  type: string;
  payload: Record<string, unknown>;
  ts?: string;
};
