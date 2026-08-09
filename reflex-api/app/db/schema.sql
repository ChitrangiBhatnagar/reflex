-- Reflex Phase 3 schema (reference; ORM also creates these via SQLAlchemy)
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE IF NOT EXISTS incidents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved_at TIMESTAMPTZ,
    status TEXT NOT NULL CHECK (status IN
        ('detected','correlating','diagnosing','planning','awaiting_approval',
         'executing','verifying','resolved','escalated','failed')),
    severity TEXT NOT NULL CHECK (severity IN ('low','medium','high','critical')),
    affected_services TEXT[] NOT NULL,
    root_cause_signature TEXT,
    root_cause_summary TEXT,
    time_to_detect_ms INT,
    time_to_resolve_ms INT,
    scenario_id TEXT
);

CREATE TABLE IF NOT EXISTS signals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    service TEXT NOT NULL,
    metric TEXT NOT NULL,
    value FLOAT NOT NULL,
    baseline FLOAT,
    z_score FLOAT,
    detected_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    incident_id UUID REFERENCES incidents(id)
);

CREATE TABLE IF NOT EXISTS agent_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id UUID REFERENCES incidents(id),
    agent_name TEXT NOT NULL,
    step_type TEXT NOT NULL,
    input_summary JSONB,
    output JSONB NOT NULL,
    reasoning TEXT,
    confidence FLOAT,
    evidence JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS actions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id UUID REFERENCES incidents(id),
    action_type TEXT NOT NULL,
    target_service TEXT NOT NULL,
    params JSONB,
    risk_tier INT NOT NULL CHECK (risk_tier IN (1,2,3)),
    predicted_effectiveness FLOAT,
    status TEXT NOT NULL CHECK (status IN ('proposed','rejected','approved','executing','succeeded','failed')),
    is_chosen BOOLEAN NOT NULL DEFAULT false,
    executed_at TIMESTAMPTZ,
    outcome TEXT
);

CREATE TABLE IF NOT EXISTS approvals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    action_id UUID REFERENCES actions(id),
    requested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at TIMESTAMPTZ,
    decision TEXT CHECK (decision IN ('approved','rejected','auto_approved_grace_period')),
    decided_by TEXT,
    reasoning_snapshot JSONB
);

CREATE TABLE IF NOT EXISTS action_effectiveness (
    root_cause_signature TEXT NOT NULL,
    action_type TEXT NOT NULL,
    success_count INT NOT NULL DEFAULT 0,
    failure_count INT NOT NULL DEFAULT 0,
    avg_time_to_resolve_ms INT,
    last_updated TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (root_cause_signature, action_type)
);
